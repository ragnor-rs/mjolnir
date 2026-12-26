#!/usr/bin/env python3
"""Hold the reading of the documents that describe what a project does, for one item's change.

The rule is `plugins/mjolnir/config/schema.md § 62`, which states it and its reasons.

Usage:
    product_documents.py [--skills-root S] decide [--root R]
                                    the documents the project lists, or where to search with no list
    product_documents.py form       the fields of the result and of the review's reading
    product_documents.py [--skills-root S] check --item N --file F [--root R] [--base B]
    product_documents.py [--skills-root S] keep --item N --file F [--root R] [--base B]
                                    hold the implementing role's result, and for `keep` store it
    product_documents.py [--skills-root S] review --item N --file F [--root R]
                                    hold the reviewing role's reading of it, and store it
    product_documents.py [--skills-root S] read --item N [--root R]
                                    what is kept, and whether it still holds
                                    each of the four reads that commit in place of the work tree
                                    with `--commit C`
    product_documents.py --self-test

Exit status: 0 the answer was produced, or what is kept holds; 1 a result was refused, a listed
pattern matches no file, or what is kept no longer holds; 2 the configuration, the repository or a
file could not be read; 3 no result is kept.
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import claim  # noqa: E402
import config as reader  # noqa: E402
import documents  # noqa: E402
import ledger  # noqa: E402

CITATION = "§ 62"
SUBDIR = "product-documents"
RESULT, REVIEW = "result.json", "review.json"
REMOTE = "origin"
OPEN, SETTLED = "open", ("fixed", "dismissed")
FOLDERS = ("doc", "docs", "documentation", "guide", "guides", "manual")
TEXTS = (".md", ".mdx", ".markdown", ".rst", ".adoc", ".asciidoc", ".txt")
AT_ONCE = 200
LINKS = 40
LINK_MODE = "120000"
SUBMODULE_MODE = "160000"

FORM: dict[str, str] = {
    "item": "the item's identifier",
    "searched": "only where the project states no list, and required there: {where, for}, the places "
    "searched as a list and the behaviour looked for",
    "read": "every document read against the change, repository-relative; `[]` where none was",
    "updated": "every document the change made wrong and this branch corrects: {document, was, now}",
    "new_behaviour": "every behaviour the change adds that no document described: {behaviour, and "
    "either `document`, which now describes it, or `reason`, why none needs to}. `[]` says there is "
    "none; it is never left out",
    "none_affected": "`true` where documents were read and none is wrong or incomplete",
    "found_none": "`true` where the project states no list and the search found no document",
    "unread": "every document that no text can be read from: {document, why}. One that can be read is "
    "refused here",
    "parts": "one entry for each listed document `decide` names under `indexes`, and only there: {index, "
    "read, why}, the parts of it the change concerns and what they were chosen by. Those parts are "
    "read whole and need no place in `read`. An empty `read` says that none is concerned",
}
REVIEW_FORM: dict[str, str] = {
    "item": "the item's identifier",
    "read": "every document read again: each one the result names, and each listed one",
    "unread": "every one of those that no text can be read from: {document, why}",
    "parts": "the same as in the result, chosen again by the reviewing role: a part the result left "
    "out and the change concerns is a finding",
    "findings": "each document still wrong and each new behaviour the result leaves out: {what, "
    "document where there is one, state: open | fixed | dismissed, answer}. `[]` says there is none. "
    "`answer` is how it was fixed or why it is none. A finding once kept stays in every later reading, "
    "with its state",
}


class Refused(Exception):
    pass


class Unreadable(Exception):
    pass


def _git(root: str, *args: str) -> str:
    done = subprocess.run(["git", "-C", root, *args], capture_output=True, check=False)
    if done.returncode != 0:
        raise Unreadable(f"`git {' '.join(args[:3])}` failed in {root}: "
                         f"{done.stderr.decode('utf-8', 'replace').strip() or done.returncode}")
    return done.stdout.decode("utf-8", "surrogateescape")


def _split(listed: str) -> list[str]:
    return [one for one in listed.split("\0") if one]


@dataclass(frozen=True)
class Files:
    root: str
    commit: str | None = None

    def names(self) -> list[str]:
        if self.commit is not None:
            return sorted(_split(_git(self.root, "ls-tree", "-r", "-z", "--name-only", self.commit)))
        listed = _split(_git(self.root, "ls-files", "-z", "-c", "-o", "--exclude-standard"))
        return sorted({one for one in listed if os.path.lexists(os.path.join(self.root, one))})

    @functools.cached_property
    def _links(self) -> dict[str, str]:
        found: dict[str, str] = {}
        for line in _split(_git(self.root, "ls-tree", "-r", "-z", self.commit or "HEAD")):
            said, _, name = line.partition("\t")
            if said.startswith(LINK_MODE):
                found[name] = said.split()[2]
        return found

    def _link(self, path: str) -> str | None:
        if self.commit is None:
            full = os.path.join(self.root, path)
            return os.readlink(full) if os.path.islink(full) else None
        return _git(self.root, "cat-file", "blob", self._links[path]) if path in self._links else None

    def trail(self, path: str) -> list[str]:
        passed: list[str] = []
        at: list[str] = []
        left = path.split("/")[::-1]
        while left:
            part = left.pop()
            if part in ("", "."):
                continue
            if part == "..":
                if not at:
                    return []
                at.pop()
                continue
            here = "/".join([*at, part])
            led = self._link(here)
            if led is None:
                at.append(part)
                continue
            passed.append(here)
            if os.path.isabs(led) or len(passed) > LINKS:
                return []
            left += led.split("/")[::-1]
        return [*passed, "/".join(at)]

    def _in_the_tree(self, path: str) -> bool:
        full = os.path.join(self.root, path)
        return self.commit is None or (
            os.path.isfile(full) and not os.path.islink(full)
            and Files(self.root).blobs([path]) == self.blobs([path]))

    def unreadable(self, path: str) -> str | None:
        return self._read(path)[1]

    def text(self, path: str) -> str:
        return self._read(path)[0]

    def _read(self, path: str) -> tuple[str, str | None]:
        trail = self.trail(path)
        if not trail:
            return "", "it is a link that leads out of the project"
        path = trail[-1]
        try:
            if self._in_the_tree(path):
                with open(os.path.join(self.root, path), "rb") as handle:
                    held = handle.read()
            else:
                shown = subprocess.run(["git", "-C", self.root, "cat-file", "--filters",
                                        f"{self.commit}:{path}"], capture_output=True, check=False)
                if shown.returncode != 0:
                    return "", "it is not a file at that commit"
                held = shown.stdout
            if b"\0" in held:
                return "", "it is not a text file"
            return held.decode("utf-8"), None
        except OSError as error:
            return "", error.strerror or "it could not be opened"
        except UnicodeDecodeError:
            return "", "it is not a text file"

    def blobs(self, paths: list[str]) -> dict[str, str | None]:
        found: dict[str, str | None] = dict.fromkeys(paths)
        if self.commit is not None:
            for at in range(0, len(paths), AT_ONCE):
                for line in _split(_git(self.root, "ls-tree", "-z", self.commit, "--",
                                        *paths[at:at + AT_ONCE])):
                    said, _, name = line.partition("\t")
                    if name in found and said.split()[1] != "tree":
                        found[name] = said.split()[2]
            return found
        plain: list[str] = []
        for path in paths:
            full = os.path.join(self.root, path)
            if os.path.islink(full):
                target = subprocess.run(["git", "-C", self.root, "hash-object", "--stdin"],
                                        input=os.fsencode(os.readlink(full)),
                                        capture_output=True, check=False)
                found[path] = target.stdout.decode("ascii").strip()
            elif os.path.lexists(os.path.join(full, ".git")):
                found[path] = _git(full, "rev-parse", "HEAD").strip()
            elif os.path.isdir(full):
                for line in _split(_git(self.root, "ls-files", "-s", "-z", "--", path)):
                    if line.startswith(SUBMODULE_MODE):
                        found[path] = line.split()[1]
            elif os.path.isfile(full):
                plain.append(path)
        for at in range(0, len(plain), AT_ONCE):
            some = plain[at:at + AT_ONCE]
            found.update(zip(some, _git(self.root, "hash-object", "--", *some).split(),
                             strict=True))
        return found

    def changed(self, base: str) -> dict[str, str | None]:
        start = self._start(base)
        listed = _split(_git(self.root, "diff", "--name-only", "--no-renames", "-z", start,
                             *([self.commit] if self.commit is not None else [])))
        if self.commit is None:
            listed += _split(_git(self.root, "ls-files", "-z", "-o", "--exclude-standard"))
        return self.blobs(sorted(set(listed)))

    def _start(self, base: str) -> str:
        for ref in (f"refs/remotes/{REMOTE}/{base}", f"refs/heads/{base}", base):
            try:
                _git(self.root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
                return _git(self.root, "merge-base", ref, self.commit or "HEAD").strip()
            except Unreadable:
                continue
        raise Unreadable(f"no merge base with `{base}` was found in {self.root}, so what the change "
                         f"touches is unread. Fetch it, or name it with `--base` ({CITATION})")


def stated(resolved: reader.Config) -> list[str]:
    return reader.as_texts(resolved.get(reader.PRODUCT_DOCUMENTS_FILES))


def places(names: list[str]) -> tuple[list[str], dict[str, int]]:
    readmes: list[str] = []
    folders: dict[str, int] = {}
    for name in names:
        parts = name.split("/")
        stem, extension = os.path.splitext(parts[-1].lower())
        if stem == "readme" and extension in ("", *TEXTS):
            readmes.append(name)
        at = next((index for index, part in enumerate(parts[:-1]) if part.lower() in FOLDERS), None)
        if at is not None and extension in TEXTS:
            folder = "/".join(parts[:at + 1])
            folders[folder] = folders.get(folder, 0) + 1
    return readmes, folders


def patterns(names: list[str]) -> list[str]:
    readmes, folders = places(names)
    found = [one for one in readmes if "/" not in one]
    for folder in folders:
        if "/" not in folder:
            found += sorted({f"{folder}/**/*{ending}" for name in names if name.startswith(f"{folder}/")
                             for ending in (os.path.splitext(name)[1],) if ending.lower() in TEXTS})
    return found


def parts_of(index: str, names: list[str], files: Files) -> list[str]:
    stem, extension = os.path.splitext(index)
    held = [name for name in names if name.startswith(f"{stem}/") and name.endswith(extension)]
    if not extension or not held:
        return []
    linked = {os.path.normpath(os.path.join(os.path.dirname(index), target.partition("#")[0]))
              for _line, target in documents.links(files.text(index))}
    return held if linked & {*held} else []


def decide(resolved: reader.Config, files: Files) -> reader.Block:
    listed, names = stated(resolved), files.names()
    if not listed:
        readmes, folders = places(names)
        return {
            "listed": False, "files": [], "unreadable": [],
            "search": {"readmes": [*readmes], "folders": {**folders}},
            "reason": f"the project states no `{reader.PRODUCT_DOCUMENTS_FILES}`, so the role searches "
            "the project for the documents that describe the changed behaviour, these places first, "
            f"and says that no list is stated and what it searched ({CITATION}).",
        }
    matched: list[str] = []
    for pattern in listed:
        held = [name for name in names if documents.governed(name, [pattern])]
        if not held:
            raise Refused(f"the pattern `{pattern}` in `{reader.PRODUCT_DOCUMENTS_FILES}` matches no "
                          f"file, so nothing would be read for it. Correct it or take it out "
                          f"({CITATION}).")
        matched += [name for name in held if name not in matched]
    unreadable: list[reader.Value] = [
        {"document": name, "why": why} for name in matched
        if (why := files.unreadable(name)) is not None]
    indexes: reader.Block = {}
    for name in matched:
        parts = [part for part in parts_of(name, names, files) if part not in matched]
        if parts:
            indexes[name] = [*parts]
    return {"listed": True, "files": [*matched], "indexes": indexes, "unreadable": unreadable,
            "reason": f"every file is read against the change, and one that is unreadable is named. "
            f"One under `indexes` is a list of parts: it is read whole, then each part the change "
            f"concerns ({CITATION})."}


def _words(value: reader.Value, what: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise Refused(f"{what} is not stated ({CITATION}).")
    return value.strip()


def _paths(value: reader.Value, what: str) -> list[str]:
    if not isinstance(value, list):
        raise Refused(f"{what} is not a list ({CITATION}).")
    return [_words(one, f"an entry of {what}") for one in value]


def _entries(block: reader.Block, field: str, *fields: str) -> list[reader.Block]:
    listed = block.get(field, [])
    if not isinstance(listed, list) or not all(isinstance(one, dict) for one in listed):
        raise Refused(f"`{field}` is not a list of entries ({CITATION}).")
    for one in reader.as_blocks(listed):
        extra = sorted(set(one) - set(fields))
        if extra:
            raise Refused(f"an entry of `{field}` carries {extra}, which the form does not "
                          f"({CITATION}).")
    return reader.as_blocks(listed)


def _shaped(given: reader.Value, form: dict[str, str], item: str,
            required: tuple[str, ...]) -> reader.Block:
    if not isinstance(given, dict):
        raise Refused(f"what was handed over is not a mapping of the form's fields ({CITATION}).")
    extra = sorted(set(given) - set(form))
    if extra:
        raise Refused(f"it carries {extra}, which the form does not ({CITATION}).")
    missing = [field for field in required if field not in given]
    if missing:
        raise Refused(f"it does not state {missing}. A missing answer is never read as `none` "
                      f"({CITATION}).")
    if _words(given["item"], "`item`") != item:
        raise Refused(f"it is about item {given['item']!r} and was handed over for {item!r} "
                      f"({CITATION}).")
    return given


def _once(names: list[str]) -> list[str]:
    return [one for at, one in enumerate(names) if one not in names[:at]]


def _unread(given: reader.Block, files: Files, names: list[str]) -> list[str]:
    found: list[str] = []
    for one in _entries(given, "unread", "document", "why"):
        found.append(_words(one.get("document"), "the `document` of an `unread` entry"))
        _words(one.get("why"), f"why `{found[-1]}` could not be read")
        if found[-1] not in names:
            raise Refused(f"`{found[-1]}` is given as unread and is no file of the project "
                          f"({CITATION}).")
        if files.unreadable(found[-1]) is None:
            raise Refused(f"`{found[-1]}` is given as unread and is a text that can be read. Read it "
                          f"and name it under `read` ({CITATION}).")
    return found


def _flag(given: reader.Block, field: str) -> bool:
    if field not in given:
        return False
    if given[field] is not True:
        raise Refused(f"`{field}` is `true` or is left out ({CITATION}).")
    return True


def _held_as_read(files: Files, names: list[str], read: list[str]) -> None:
    for path in read:
        if path not in names:
            raise Refused(f"`{path}` is given as read and is no file of the project ({CITATION}).")
        why = files.unreadable(path)
        if why is not None:
            raise Refused(f"`{path}` is given as read and cannot be: {why}. Name it under `unread` "
                          f"({CITATION}).")


def _parts(given: reader.Block, indexes: reader.Block, changed: list[str],
           unread: list[str]) -> list[str]:
    chosen: dict[str, list[str]] = {}
    for one in _entries(given, "parts", "index", "read", "why"):
        index = _words(one.get("index"), "the `index` of a `parts` entry")
        if index not in indexes or index in chosen:
            raise Refused(f"`parts` names `{index}`, which is "
                          f"{'named twice' if index in chosen else 'no listed index'} ({CITATION}).")
        chosen[index] = _paths(one.get("read"), f"the parts read of `{index}`")
        _words(one.get("why"), f"how the parts of `{index}` were chosen")
        strange = [part for part in chosen[index] if part not in reader.as_texts(indexes[index])]
        if strange:
            raise Refused(f"{strange} are no parts of `{index}` ({CITATION}).")
    left = [index for index in indexes if index not in chosen]
    if left:
        raise Refused(f"{left} are indexes, and `parts` does not say which of their parts the change "
                      f"concerns. A missing answer is never read as none ({CITATION}).")
    read = _once([part for parts in chosen.values() for part in parts])
    missed = [part for index in indexes for part in reader.as_texts(indexes[index])
              if part in changed and part not in {*read, *unread}]
    if missed:
        raise Refused(f"this branch changes {missed} and `parts` does not name them as read "
                      f"({CITATION}).")
    return read


def check(given: reader.Value, item: str, decided: reader.Block, files: Files,
          changed: dict[str, str | None]) -> reader.Block:
    result = _shaped(given, FORM, item, ("item", "read", "updated", "new_behaviour"))
    listed, names = decided.get("listed") is True, files.names()
    if listed and "searched" in result:
        raise Refused(f"`searched` is for a project that states no list, and this one states one "
                      f"({CITATION}).")
    if not listed:
        searched = result.get("searched")
        if not isinstance(searched, dict) or set(searched) != {"where", "for"}:
            raise Refused(f"the project states no list, so `searched` states where the documents were "
                          f"looked for and for what ({CITATION}).")
        if not _paths(searched["where"], "`searched.where`"):
            raise Refused(f"`searched.where` names no place ({CITATION}).")
        _words(searched["for"], "`searched.for`")
    read, unread = _paths(result["read"], "`read`"), _unread(result, files, names)

    written: list[str] = []
    for one in _entries(result, "updated", "document", "was", "now"):
        written.append(_words(one.get("document"), "the `document` of an `updated` entry"))
        _words(one.get("was"), f"what was wrong in `{written[-1]}`")
        _words(one.get("now"), f"what `{written[-1]}` says now")
    updated = len(written)
    for one in _entries(result, "new_behaviour", "behaviour", "document", "reason"):
        named = _words(one.get("behaviour"), "the `behaviour` of a `new_behaviour` entry")
        if ("document" in one) == ("reason" in one):
            raise Refused(f"the new behaviour {named!r} carries either the document that now describes "
                          f"it or the reason none needs to, and exactly one of them ({CITATION}).")
        if "document" in one:
            written.append(_words(one["document"], f"the document that describes {named!r}"))
        else:
            _words(one["reason"], f"the reason no document describes {named!r}")
    for path in written:
        if path not in changed:
            raise Refused(f"`{path}` is given as updated and this branch does not change it. Correct "
                          f"the document, or the result ({CITATION}).")
    parts = _parts(result, reader.as_block(decided.get("indexes")), [*changed], unread)
    covered = _once([*read, *parts, *written])
    _held_as_read(files, names, covered)
    left = [path for path in reader.as_texts(decided.get("files")) if path not in {*covered, *unread}]
    if left:
        raise Refused(f"the listed documents {left} are neither read nor named as unread ({CITATION}).")

    none, nowhere = _flag(result, "none_affected"), _flag(result, "found_none")
    if nowhere and (listed or covered or unread):
        raise Refused(f"`found_none` says that a search found no document, and this result states "
                      f"{'a list' if listed else 'documents'} ({CITATION}).")
    if none and written:
        raise Refused(f"`none_affected` stands beside {written}, which this change updated "
                      f"({CITATION}).")
    if none and not read:
        raise Refused(f"`none_affected` names no document that was read. "
                      + ("A document that could not be read agrees with nothing" if unread else
                         "A search that found none is `found_none`") + f" ({CITATION}).")
    if not (written or none or nowhere or (unread and not read)):
        raise Refused(f"it says neither that a document was updated, nor `none_affected`"
                      f"{'' if listed else ', nor `found_none`'}, so the step is unanswered "
                      f"({CITATION}).")
    outcome = ("updated" if updated else "described" if written else "none_affected" if none
               else "found_none" if nowhere else "unread")
    return {"item": item, "listed": listed, "outcome": outcome, "covers": [*covered],
            "unread": [*unread]}


def check_review(given: reader.Value, item: str, covers: list[str], decided: reader.Block,
                 changed: list[str], earlier: reader.Block | None, files: Files) -> reader.Block:
    review = _shaped(given, REVIEW_FORM, item, ("item", "read", "findings"))
    names = files.names()
    unread, listed = _unread(review, files, names), reader.as_texts(decided.get("files"))
    chosen = _parts(review, reader.as_block(decided.get("indexes")), changed, unread)
    read = _once([*_paths(review["read"], "`read`"), *chosen])
    _held_as_read(files, names, read)
    left = [path for path in _once([*covers, *listed]) if path not in {*read, *unread}]
    if left:
        raise Refused(f"the review read neither {left} nor named them as unread ({CITATION}).")
    named: list[str] = []
    still: list[reader.Value] = []
    for one in _entries(review, "findings", "what", "document", "state", "answer"):
        named.append(_words(one.get("what"), "the `what` of a finding"))
        if one.get("state") == OPEN:
            still.append(named[-1])
        elif one.get("state") in SETTLED:
            _words(one.get("answer"), f"the `answer` to the finding {named[-1]!r}")
        else:
            raise Refused(f"the finding {named[-1]!r} is in no state of {[OPEN, *SETTLED]} "
                          f"({CITATION}).")
    before = [reader.as_text(one.get("what")).strip()
              for one in reader.as_blocks((earlier or {}).get("findings"))]
    dropped = [what for what in before if what not in named]
    if dropped:
        raise Refused(f"an earlier reading found {dropped} and this one leaves them out. Carry each "
                      f"with its state and its answer ({CITATION}).")
    return {"item": item, "covers": [*read], "unread": [*unread], "open": still}


def _directory(resolved: reader.Config, root: str, item: str) -> str:
    path = ledger.item_file(ledger.record_store(resolved, root), ledger.repository_key(root), item)
    store = os.path.dirname(os.path.dirname(os.path.dirname(path)))
    return os.path.join(store, SUBDIR, ledger.repository_key(root), item)


def _load(path: str) -> reader.Value:
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except (OSError, ValueError) as error:
        raise Unreadable(f"{path} could not be read: {error}") from error
    return reader.as_value(loaded)


def _kept(resolved: reader.Config, root: str, item: str, name: str) -> reader.Block | None:
    path = os.path.join(_directory(resolved, root, item), name)
    if not os.path.isfile(path):
        return None
    held = _load(path)
    if not isinstance(held, dict) or not isinstance(held.get("bound"), dict):
        raise Unreadable(f"{path} is not a record this carrier wrote ({CITATION}).")
    return held


def _write(resolved: reader.Config, root: str, item: str, name: str, record: reader.Block) -> str:
    path = os.path.join(_directory(resolved, root, item), name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    handle, scratch = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(record, out, indent=2)
        out.write("\n")
    os.replace(scratch, path)
    return path


def _bound(files: Files, base: str, covered: list[str]) -> reader.Block:
    followed = _once([one for path in covered for one in files.trail(path) or [path]])
    return {"base": base, "changed": {**files.changed(base)}, "documents": {**files.blobs(followed)}}


def _digest(result: reader.Value) -> str:
    said = json.dumps(result, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(said.encode("utf-8", "surrogatepass")).hexdigest()


def branch_named(base: str) -> str:
    for before in (f"refs/remotes/{REMOTE}/", "refs/heads/", f"{REMOTE}/"):
        if base.startswith(before):
            return base[len(before):]
    return base


def _moved(bound: reader.Block, files: Files) -> list[str]:
    was = {**reader.as_block(bound.get("changed")), **reader.as_block(bound.get("documents"))}
    now: reader.Block = {**files.changed(reader.as_text(bound.get("base")))}
    now.update(files.blobs(sorted(reader.as_block(bound.get("documents")))))
    return sorted(path for path in {*was, *now}
                  if path not in was or path not in now or was[path] != now[path])


def base_of(root: str, given: str | None) -> str:
    if given:
        return branch_named(given)
    branch = _git(root, "rev-parse", "--abbrev-ref", "HEAD").strip()
    try:
        return claim.base_branch(root, REMOTE, branch)[0]
    except claim.ClaimError as error:
        raise Unreadable(f"the branch this change is against could not be read: {error}. Name it with "
                         f"`--base` ({CITATION}).") from error


def _said(value: reader.Value) -> str:
    return _plain(json.dumps(value, indent=2, ensure_ascii=False))


def _plain(text: str) -> str:
    return text.encode("utf-8", "backslashreplace").decode("utf-8")


def _shown(paths: list[str]) -> str:
    paths = [_plain(one) for one in paths]
    return ", ".join(paths[:5]) + (f" and {len(paths) - 5} more" if len(paths) > 5 else "")


def _left_out(commit: str | None) -> str:
    return (f", and `--commit {commit or '<the commit>'}` where one of them stays uncommitted in the "
            "tree")


def result_missing(resolved: reader.Config, root: str, item: str, commit: str | None = None,
                   base: str | None = None) -> str | None:
    held = _kept(resolved, root, item, RESULT)
    again = (f"Read the documents against the change as it is now and keep the result with "
             f"`product_documents.py keep --item {item} --file <the result> --root <the tree>`")
    if held is None:
        return (f"no result says which documents item {item}'s change made wrong ({CITATION}), and "
                f"that is not `none affected`. {again}.")
    bound = reader.as_block(held["bound"])
    if base is not None and bound.get("base") != branch_named(base):
        return (f"the result for item {item} was read against `{bound.get('base')}`, and the change is "
                f"against `{base}` ({CITATION}). {again}, with `--base {base}`.")
    files = Files(root, commit)
    moved = _moved(bound, files)
    if moved:
        return (f"the documents were read for item {item} before {_shown(moved)} changed ({CITATION}). "
                f"{again}{_left_out(commit)}.")
    try:
        check(held.get("result"), item, decide(resolved, files), files,
              files.changed(reader.as_text(bound.get("base"))))
    except Refused as error:
        return f"the result kept for item {item} does not hold: {error} {again}."
    return None


def review_missing(resolved: reader.Config, root: str, item: str,
                   commit: str | None = None) -> str | None:
    held = _kept(resolved, root, item, REVIEW)
    again = (f"The reviewing role reads them again and keeps its reading with `product_documents.py "
             f"review --item {item} --file <the reading> --root <the tree>`")
    if held is None:
        return f"no review of item {item}'s documents is recorded ({CITATION}). {again}."
    moved = _moved(reader.as_block(held["bound"]), Files(root, commit))
    if moved:
        return (f"the review read item {item}'s documents before {_shown(moved)} changed "
                f"({CITATION}). {again}{_left_out(commit)}.")
    result = _kept(resolved, root, item, RESULT)
    if result is None or held.get("of") != _digest(result.get("result")):
        return (f"the result for item {item} was kept again after the review read it ({CITATION}). "
                f"{again}.")
    read, kept = (reader.as_block(one["bound"]).get("base") for one in (held, result))
    if read != kept:
        return (f"the review read item {item}'s documents against `{read}`, and the result is against "
                f"`{kept}` ({CITATION}). {again}.")
    still = [reader.as_text(one.get("what"))
             for one in reader.as_blocks(reader.as_block(held.get("review")).get("findings"))
             if one.get("state") == OPEN]
    if still:
        return (f"the review of item {item}'s documents left open: {'; '.join(still)} ({CITATION}). Fix "
                f"each on the branch. {again}.")
    return None


def withheld(resolved: reader.Config, root: str, item: str, commit: str, base: str) -> list[str]:
    top = ledger.top(root)
    missing = result_missing(resolved, top, item, commit, base)
    return [missing] if missing else [
        why for why in (review_missing(resolved, top, item, commit),) if why]


def _arg(args: argparse.Namespace, name: str) -> str | None:
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="operation")
    sub.add_parser("form")
    for name in ("decide", "check", "keep", "review", "read"):
        command = sub.add_parser(name, allow_abbrev=False)
        command.add_argument("--root", default=None, help="the tree the change is in")
        if name != "decide":
            command.add_argument("--item", required=True)
        if name in ("check", "keep", "review"):
            command.add_argument("--file", required=True)
        if name in ("check", "keep"):
            command.add_argument("--base", default=None,
                                 help="the branch the change is against, where the claim records none")
        if name != "decide":
            command.add_argument("--commit", default=None,
                                 help="read this commit, where a file of the tree stays uncommitted")
    return parser


def _run(chosen: str, args: argparse.Namespace) -> tuple[reader.Block, int]:
    resolved = reader.load(_arg(args, "skills_root") or ".")
    root = ledger.top(os.path.abspath(_arg(args, "root") or resolved.code_root))
    files, item = Files(root, _arg(args, "commit")), _arg(args, "item") or ""
    if chosen == "decide":
        return decide(resolved, files), 0
    if chosen == "read":
        held = _kept(resolved, root, item, RESULT)
        if held is None:
            return {"kept": False, "item": item,
                    "why": result_missing(resolved, root, item, files.commit)}, 3
        result = result_missing(resolved, root, item, files.commit)
        reading = _kept(resolved, root, item, REVIEW)
        return {"kept": True, "item": item, "holds": result is None, "why": result,
                "result": held.get("result"),
                "review": None if reading is None else reading.get("review"),
                "review_holds": None if reading is None
                else review_missing(resolved, root, item, files.commit) is None}, int(result is not None)
    if chosen in ("keep", "review"):
        import holder  # noqa: PLC0415

        try:
            holder.guard_write(root, item, f"`product_documents.py {chosen}`")
        except holder.HolderError as error:
            raise Refused(str(error)) from error
    given = _load(_arg(args, "file") or "")
    if chosen == "review":
        missing = result_missing(resolved, root, item, files.commit)
        kept = _kept(resolved, root, item, RESULT)
        if missing or kept is None:
            raise Refused(f"there is no standing result to review, which is a finding: {missing}")
        before = _kept(resolved, root, item, REVIEW)
        base = reader.as_text(reader.as_block(kept["bound"]).get("base"))
        answer = check_review(given, item, reader.as_texts(kept.get("covers")),
                              decide(resolved, files), [*files.changed(base)],
                              None if before is None else reader.as_block(before.get("review")), files)
        bound = _bound(files, base, reader.as_texts(answer["covers"]))
        path = _write(resolved, root, item, REVIEW, {
            "review": given, "of": _digest(kept.get("result")), "bound": bound})
        return {**answer, "kept": path}, 0
    base = base_of(root, _arg(args, "base"))
    answer = check(given, item, decide(resolved, files), files, files.changed(base))
    if chosen == "check":
        return {**answer, "holds": True}, 0
    covers = reader.as_texts(answer["covers"])
    path = _write(resolved, root, item, RESULT,
                  {"result": given, "covers": [*covers], "bound": _bound(files, base, covers)})
    return {**answer, "kept": path}, 0


def main(argv: list[str]) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    self_testing: object = args.self_test
    if self_testing:
        import _product_documents_suite  # noqa: PLC0415

        return _product_documents_suite.self_test()
    chosen = _arg(args, "operation")
    if chosen is None:
        parser.print_usage(sys.stderr)
        return 2
    if chosen == "form":
        forms: reader.Block = {"result": {**FORM}, "review": {**REVIEW_FORM}}
        print(_said(forms))
        return 0
    try:
        answer, status = _run(chosen, args)
    except (Refused, ledger.LedgerError) as error:
        refusal: reader.Block = {"holds": False, "refused": str(error)}
        print(_said(refusal))
        return 1
    except (Unreadable, ledger.Unreadable, reader.ConfigError, OSError) as error:
        print(_plain(str(error)), file=sys.stderr)
        return 2
    print(_said(answer))
    return status


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
