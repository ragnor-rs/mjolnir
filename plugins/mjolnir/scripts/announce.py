#!/usr/bin/env python3
"""Announce a tagged release to a visitor: a "What's new" section, images and a release page.

Usage:
    announce.py capture --version V     read the tag and the changelog entry, and make the images
                                        from the tagged code
    announce.py compose --version V [--section FILE] [--captions FILE]
                                        put the texts together and print the one question to ask;
                                        `--captions` is a JSON object, an image's file name to its
                                        text alternative
    announce.py record  --version V --by WHO
                                        keep the person's answer to that question
    announce.py apply   --version V --root TREE
                                        write the approved section and images into a branch's tree
    announce.py held    --version V --commit SHA
                                        whether a commit carries exactly what was approved
    announce.py page    --version V [--commit SHA]
                                        publish the release page; SHA is the merged commit that
                                        carries the section or the images
    announce.py --self-test

`--skills-root` names where the configuration is read, the working directory by default.

Exit status: 0 the step was performed or has nothing left to do, 1 stopped and the answer names
why, 2 something could not be read, 3 nothing is owed, or `record` found no approval.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import hashlib
import json
import os
import posixpath
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import urllib.parse
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _git_refs as git_refs  # noqa: E402
import config as reader  # noqa: E402

CITATION = "schema § 34 → A release announced to a visitor"
SUBDIR = "announcements"
REMOTE = "origin"
PAGED_KIND = "github"
DONE, STOPPED, UNREAD, NOTHING = 0, 1, 2, 3

OUT = "MJOLNIR_OUT"
CODE_ROOT = "MJOLNIR_CODE_ROOT"
IMAGE_SECONDS = 900.0
TAIL = 2000
HOST_SECONDS = 120
TIMED_OUT = 124

VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]*")
CAPTURED = re.compile(r"^captured: (\S+)[ \t]*$", re.MULTILINE)
SHA = re.compile(r"[0-9a-f]{40}")
IMAGE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
OPENS = re.compile(r"^<!-- mjolnir:whats-new(?: (?P<version>\S+))? -->$")
CLOSES = "<!-- /mjolnir:whats-new -->"
SHOWN = re.compile(r"!\[[^\]\n]*\]\(([^)\s]+)\)")
MARKED = "mjolnir:whats-new"
MERGED = "MERGED-COMMIT"
SVG = re.compile(r"\s*(?:<\?xml[^>]*\?>\s*)?(?:<!--.*?-->\s*|<!DOCTYPE[^>]*>\s*)*<svg[\s>]", re.DOTALL)
KINDS: tuple[tuple[bytes, tuple[str, ...]], ...] = (
    (b"\x89PNG\r\n\x1a\n", (".png",)),
    (b"\xff\xd8\xff", (".jpg", ".jpeg")),
    (b"GIF87a", (".gif",)),
    (b"GIF89a", (".gif",)),
)

SUFFIXES = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg")

HEADER = "Public: go?"
THE_ASK = "Is all of this right to make public?"
PUBLISH = "Make it public"
KEEP_PAGE = "Public, keep the page"
REPLACE = "Public, replace the page"
PRIVATE = "Keep it private"
NOT_LATEST = ("The page is not marked as the latest release, because the readme's section is left to "
              "another version.")
APPROVED, REPLACING, DECLINED = "approved", "replacing", "declined"
PICKS = {PUBLISH: APPROVED, KEEP_PAGE: APPROVED, REPLACE: REPLACING, PRIVATE: DECLINED}

HostRun = Callable[[list[str], int], tuple[int, str]]
Records = Iterable[Mapping[str, object]]


class Stop(Exception):
    pass


class Unread(Exception):
    pass


class NothingOwed(Exception):
    pass


@dataclass(frozen=True)
class Release:
    resolved: reader.Config
    root: str
    version: str
    stated: reader.Block
    tag: str
    changelog: str
    ci_owned: bool
    store: str

    @property
    def images(self) -> reader.Block:
        return reader.as_block(self.stated.get("images"))

    @property
    def readme(self) -> str:
        return reader.as_text(self.stated["readme"]) if "readme" in self.stated else ""


@dataclass(frozen=True)
class Page:
    title: str
    body: str
    address: str
    draft: bool = False

    @property
    def digest(self) -> str:
        lines = [line.rstrip() for line in self.body.strip().splitlines()]
        return _sha("\n".join([str(self.draft), self.title.strip(), *lines]).encode("utf-8"))


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _parsed(text: str) -> reader.Value:
    try:
        loaded: object = json.loads(text)
    except ValueError:
        return None
    return reader.as_value(loaded)


def _shown(answer: Mapping[str, object]) -> str:
    return json.dumps(answer, indent=2, ensure_ascii=False)


def release_of(resolved: reader.Config, version: str) -> Release:
    import _record_store as record_store  # noqa: PLC0415

    facet = resolved.release()
    stated = reader.as_block(facet.get("announce")) if facet is not None else {}
    if facet is None or not stated:
        raise NothingOwed("`release.announce` is not stated, so a release is announced to nobody.")
    if not VERSION.fullmatch(version) or ".." in version:
        raise Stop(f"{version!r} is not a version a directory can be named for.")
    named = [reader.as_text(entry.get("path")) for entry in reader.as_blocks(facet["files"])
             if entry.get("kind") == "changelog"]
    root = str(resolved.code_root)
    try:
        store = os.path.join(record_store.record_store(resolved, root), SUBDIR,
                             record_store.repository_key(root), version)
    except (record_store.LedgerError, record_store.Unreadable) as error:
        raise Unread(f"the store the release is kept in could not be resolved: {error}") from None
    return Release(
        resolved=resolved, root=root, version=version, stated=stated,
        tag=reader.as_text(stated["tag"]).replace("{version}", version),
        changelog=named[0] if named else reader.as_text(stated["changelog"]),
        ci_owned=facet.get("changelog_ci_owned") is True, store=store)


def _keep(release: Release, name: str, value: Mapping[str, object]) -> None:
    os.makedirs(release.store, exist_ok=True)
    path = os.path.join(release.store, name)
    Path(path + ".new").write_text(_shown(value) + "\n", encoding="utf-8")
    os.replace(path + ".new", path)


def _kept(release: Release, name: str) -> reader.Block:
    try:
        text = Path(release.store, name).read_text(encoding="utf-8")
    except OSError:
        return {}
    return reader.as_block(_parsed(text))


def _forget(release: Release, *names: str) -> None:
    for name in names:
        with contextlib.suppress(FileNotFoundError):
            os.remove(os.path.join(release.store, name))


CAPTURE, BUNDLE, APPROVAL, PICTURES = "capture.json", "bundle.json", "approval.json", "images"


def _git(root: str, *args: str) -> str:
    done = git_refs.git(root, *args, check=False)
    if done.returncode != 0:
        raise Unread(f"`git {' '.join(args)}` failed: {done.stderr.strip() or done.returncode}")
    return done.stdout


def _bytes_at(root: str, commit: str, path: str) -> bytes | None:
    done = subprocess.run(["git", "-C", root, "show", f"{commit}:./{path}"], capture_output=True,
                          check=False)
    return done.stdout if done.returncode == 0 else None


def _text_at(root: str, commit: str, path: str) -> str | None:
    found = _bytes_at(root, commit, path)
    return found.decode("utf-8", "replace") if found is not None else None


def tag_commit(release: Release) -> str:
    ref = f"refs/tags/{release.tag}"
    listed = _git(release.root, "ls-remote", REMOTE, ref, ref + "^{}")
    found = {name: sha for sha, _, name in (line.partition("\t") for line in listed.splitlines())}
    commit = found.get(ref + "^{}") or found.get(ref)
    if commit is None:
        raise Stop(f"the tag `{release.tag}` is missing on `{REMOTE}`. The tag is the project's own "
                   "act and nothing here creates it: push it, then run this again.")
    local = git_refs.git(release.root, "rev-parse", "--quiet", "--verify", ref + "^{commit}",
                      check=False).stdout.strip()
    if local and local != commit:
        raise Stop(f"the tag `{release.tag}` is on {local} here and on {commit} on `{REMOTE}`.")
    _git(release.root, "fetch", "--quiet", "--no-tags", REMOTE, ref)
    return commit


def default_tip(release: Release) -> str:
    try:
        branch = git_refs.integration_branch(release.root, REMOTE)
    except git_refs.ClaimError as error:
        raise Unread(f"the default branch could not be read: {error}") from None
    tracking = f"refs/remotes/{REMOTE}/{branch}"
    _git(release.root, "fetch", "--quiet", "--no-tags", REMOTE,
         f"+{git_refs.REFS_PREFIX}{branch}:{tracking}")
    return _git(release.root, "rev-parse", tracking).strip()


def entry_of(text: str, version: str) -> str:
    heading = re.compile(rf"(#+)\s+\[?v?{re.escape(version)}(?![\w+-]|\.\w)")
    level = 0
    fenced = False
    kept: list[str] = []
    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            fenced = not fenced
        opened = re.match(r"(#+)\s", line) if not fenced else None
        if level and opened and len(opened[1]) <= level:
            break
        if level:
            kept.append(line)
        elif not fenced and (found := heading.match(line)):
            level = len(found[1])
    return "\n".join(kept).strip()


def _entry(release: Release, commit: str) -> str:
    where = default_tip(release) if release.ci_owned else commit
    entry = entry_of(_text_at(release.root, where, release.changelog) or "", release.version)
    if not entry:
        at = "the default branch" if release.ci_owned else f"`{release.tag}`"
        raise Stop(f"{release.changelog} carries no entry for {release.version} on {at}"
                   + (", where CI writes it. None is written here: run this again once it is there."
                      if release.ci_owned else "."))
    return entry


def image_suffixes(data: bytes) -> tuple[str, ...]:
    for opening, suffixes in KINDS:
        if data.startswith(opening):
            return suffixes
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return (".webp",)
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return ()
    return (".svg",) if SVG.match(text) else ()


@contextlib.contextmanager
def _clean_copy(release: Release, commit: str) -> Iterator[str]:
    where = os.path.realpath(tempfile.mkdtemp(prefix="mjolnir-announce-"))
    tree = os.path.join(where, "tree")
    try:
        _git(release.root, "worktree", "add", "--quiet", "--detach", tree, commit)
        inner = os.path.join(tree, _git(release.root, "rev-parse", "--show-prefix").strip())
        if not os.path.isdir(inner):
            raise Stop(f"the code root is not in the code tagged `{release.tag}`.")
        yield inner
    finally:
        git_refs.git(release.root, "worktree", "remove", "--force", tree, check=False)
        shutil.rmtree(where, ignore_errors=True)
        git_refs.git(release.root, "worktree", "prune", check=False)


def _run_images(command: str, cwd: str, env: Mapping[str, str],
                seconds: float) -> tuple[int | None, str, str]:
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        process = subprocess.Popen(command, shell=True, cwd=cwd, env=dict(env), stdout=out,
                                   stderr=err, stdin=subprocess.DEVNULL, start_new_session=True)
        code: int | None = None
        try:
            code = process.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            pass
        finally:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(process.pid, signal.SIGKILL)
            process.wait()
        out.seek(0)
        err.seek(0)
        return (code, out.read().decode("utf-8", "replace"), err.read().decode("utf-8", "replace"))


def _allowed(release: Release, command: str) -> None:
    import _test_results as test_results  # noqa: PLC0415
    import spend  # noqa: PLC0415

    if spend.matches(command, spend.entries(release.resolved), spend.launchers_of(release.resolved)):
        raise Stop(f"the images' command `{command}` spends money (§ 19), so it was not run.")
    try:
        test_results.refuse_live(release.resolved, command)
    except test_results.QAError as error:
        raise Stop(f"the images' command `{command}` was not run: {error}") from None


def _make_images(release: Release, commit: str, seconds: float) -> list[object]:
    import _test_results as test_results  # noqa: PLC0415

    command = reader.as_text(release.images["command"])
    _allowed(release, command)
    pictures = os.path.join(release.store, PICTURES)
    with tempfile.TemporaryDirectory(prefix="mjolnir-images-") as out:
        with _clean_copy(release, commit) as tree:
            env = {**test_results.handed(release.resolved, dict(os.environ)), OUT: out,
                   CODE_ROOT: os.path.abspath(release.root)}
            code, printed, said = _run_images(command, tree, env, seconds)
        told = f"\nIt printed:\n{(printed + said).strip()[-TAIL:] or '(nothing)'}"
        if code is None:
            raise Stop(f"the images' command `{command}` was ended after {seconds:g} s.{told}")
        if code != 0:
            raise Stop(f"the images' command `{command}` exited {code}.{told}")
        reported = [str(found[1]) for found in CAPTURED.finditer(printed)]
        if reported != [release.version]:
            raise Stop(f"the release is {release.version} and the images' command `{command}` "
                       f"reported {', '.join(reported) or 'no version'}, so its images are "
                       f"not used.{told}")
        made: list[object] = []
        data: dict[str, bytes] = {}
        for one in sorted(Path(out).iterdir()):
            content = one.read_bytes() if one.is_file() and not one.is_symlink() else b""
            suffixes = image_suffixes(content)
            if not suffixes and one.suffix.lower() in SUFFIXES:
                raise Stop(f"the images' command `{command}` left {one.name!r}, which holds no image."
                           f"{told}")
            if not suffixes:
                continue
            if one.suffix not in suffixes or not IMAGE_NAME.fullmatch(one.name):
                raise Stop(f"the image {one.name!r} is refused: a name holds letters, digits, dots, "
                           f"dashes and underscores, and ends in {' or '.join(suffixes)}.")
            data[one.name] = content
            made.append({"name": one.name, "sha256": _sha(content), "bytes": len(content)})
        if not made:
            raise Stop(f"the images' command `{command}` left no image in `{OUT}`.{told}")
    os.makedirs(pictures)
    for name, content in data.items():
        Path(pictures, name).write_bytes(content)
    return made


def capture(release: Release, seconds: float = IMAGE_SECONDS) -> dict[str, object]:
    shutil.rmtree(release.store, ignore_errors=True)
    commit = tag_commit(release)
    entry = _entry(release, commit)
    made = _make_images(release, commit, seconds) if release.images else []
    captured: dict[str, object] = {"version": release.version, "tag": release.tag,
                                   "tag_commit": commit, "entry": entry, "images": made}
    _keep(release, CAPTURE, captured)
    return {**captured, "pictures": os.path.join(release.store, PICTURES) if made else None}


def _images_on_disk(release: Release, listed: reader.Value) -> list[str]:
    wrong: list[str] = []
    for one in reader.as_blocks(listed):
        name = reader.as_text(one.get("name"))
        try:
            same = _sha(Path(release.store, PICTURES, name).read_bytes()) == one.get("sha256")
        except OSError:
            same = False
        if not same:
            wrong.append(name)
    return wrong


@dataclass(frozen=True)
class Place:
    first: int
    last: int
    version: str


def place_in(text: str, path: str) -> Place:
    lines = text.splitlines()
    opens = [(at, found) for at, line in enumerate(lines) if (found := OPENS.match(line))]
    closes = [at for at, line in enumerate(lines) if line == CLOSES]
    if len(opens) != 1 or len(closes) != 1 or closes[0] < opens[0][0]:
        at = ", ".join(str(one + 1) for one in sorted([*(one for one, _ in opens), *closes]))
        raise Stop(f"{path} needs one `<!-- {MARKED} -->` line and one `{CLOSES}` line after it, "
                   f"where the section should stand; it has {len(opens)} and {len(closes)}"
                   + (f", at line {at}." if at else "."))
    named: str | None = opens[0][1]["version"]
    return Place(opens[0][0], closes[0], named or "")


def _numbers(version: str) -> tuple[int, ...] | None:
    parts = version.split(".")
    if len(parts) != 3 or not all(part.isascii() and part.isdigit() for part in parts):
        return None
    return tuple(int(part) for part in parts)


def left_alone(standing: str, version: str) -> str:
    if standing in ("", version):
        return ""
    there, ours = _numbers(standing), _numbers(version)
    if there is None or ours is None:
        return (f"it announces {standing}, and whether {version} is newer is not established: only "
                "versions of three dotted numbers are compared")
    return f"it announces {standing}, which is newer than {version}" if there > ours else ""


def _host(args: list[str], seconds: int) -> tuple[int, str]:
    import open_change  # noqa: PLC0415

    return open_change._run(args, seconds)


def _slug(release: Release) -> str:
    return reader.as_text(release.resolved.get("host.repo"))


def read_page(release: Release, host: HostRun) -> Page | None:
    code, said = host(["gh", "release", "view", release.tag, "--repo", _slug(release), "--json",
                       "name,body,url,isDraft"], HOST_SECONDS)
    if code != 0 and "release not found" in said.lower():
        return None
    read = reader.as_block(_parsed(said)) if code == 0 else {}
    if not read:
        raise Unread(f"whether `{release.tag}` has a release page could not be read: {said[-TAIL:]}")
    return Page(reader.as_text(read.get("name") or ""), reader.as_text(read.get("body") or ""),
                reader.as_text(read.get("url") or ""), read.get("isDraft") is True)


def no_page(release: Release) -> str:
    if release.stated.get("page") is not True:
        return "No release page is asked for (`release.announce.page`)."
    kind = release.resolved.get("host.kind")
    return "" if kind == PAGED_KIND else (
        f"No release page was published: a code host of kind `{kind}` has none this step can make.")


def _repository_address(release: Release, host: HostRun) -> str:
    code, said = host(["gh", "repo", "view", _slug(release), "--json", "url"], HOST_SECONDS)
    address = reader.as_block(_parsed(said)).get("url") if code == 0 else None
    if not isinstance(address, str) or not address:
        raise Unread(f"the repository's address could not be read: {said[-TAIL:]}")
    return address


def _within(release: Release, name: str) -> str:
    return posixpath.join(reader.as_text(release.images["dir"]), release.version, name)


def _pictures(release: Release, captions: Mapping[str, str], address: Callable[[str], str]) -> str:
    return "\n\n".join(f"![{said}]({urllib.parse.quote(address(_within(release, name)), safe=':/.')})"
                       for name, said in captions.items())


def _captions(captured: reader.Block, given: reader.Block) -> dict[str, str]:
    names = [reader.as_text(one.get("name")) for one in reader.as_blocks(captured.get("images"))]
    found: dict[str, str] = {}
    for name in names:
        said = given.get(name)
        if not isinstance(said, str) or not said.strip():
            raise Stop(f"the image {name} has no text alternative in the captions: say in a few "
                       "words what it shows.")
        if re.search(r"[\[\]\n]", said):
            raise Stop(f"the text alternative of {name} holds a bracket or a line break.")
        found[name] = said.strip()
    if unknown := sorted(set(given) - set(names)):
        raise Stop(f"the captions name {', '.join(unknown)}, which the capture did not make.")
    return found


def _hold_outward(release: Release, text: str, surface: str) -> None:
    import boundary  # noqa: PLC0415

    root = str(release.resolved.skills_root)
    said, code = boundary.write_report(text, surface, target_root=root, source_root=root)
    if code != 0:
        raise Stop(said)


def _digest(bundle: Mapping[str, object]) -> str:
    return _sha(json.dumps(bundle, sort_keys=True, ensure_ascii=False).encode("utf-8"))


def compose(release: Release, section: str, captions: reader.Block,
            host: HostRun = _host) -> dict[str, object]:
    _forget(release, BUNDLE, APPROVAL)
    captured = _kept(release, CAPTURE)
    if not captured:
        raise Stop(f"nothing is captured for {release.version}: run `capture` first.")
    commit = tag_commit(release)
    if commit != captured.get("tag_commit"):
        raise Stop(f"`{release.tag}` moved since the capture: run `capture` again.")
    if wrong := _images_on_disk(release, captured.get("images")):
        raise Stop(f"changed since the capture: {', '.join(wrong)}. Run `capture` again.")
    said = _captions(captured, captions)
    report: list[str] = []
    written: reader.Block | None = None
    if release.readme:
        written, note = _section(release, section, said)
        report += [note] if note else []
    page: reader.Block | None = None
    if none := no_page(release):
        report.append(none)
    else:
        latest = written is not None or not release.readme
        page = _page(release, reader.as_text(captured["entry"]), said, latest, host)
        if not latest and page["found"] is None:
            report.append(NOT_LATEST)
    if written is None and page is None:
        raise NothingOwed(" ".join(report))
    for one in reader.as_blocks(captured.get("images")):
        name = reader.as_text(one.get("name"))
        if name.endswith(".svg"):
            _hold_outward(release, Path(release.store, PICTURES, name).read_text(encoding="utf-8"),
                          f"the image {name}")
    bundle: reader.Block = {
        "version": release.version, "tag": release.tag, "tag_commit": commit,
        "repository": _slug(release), "section": written, "page": page,
        "images": [{"path": _within(release, reader.as_text(one.get("name"))), **one}
                   for one in reader.as_blocks(captured.get("images"))],
    }
    question, before = _question(release, bundle)
    _keep(release, BUNDLE, {"bundle": bundle, "question": question})
    answer: dict[str, object] = {"put": True, "question": question, "report": report}
    if before:
        answer["before"] = before
    return answer


def _section(release: Release, given: str,
             captions: Mapping[str, str]) -> tuple[reader.Block | None, str]:
    text = _text_at(release.root, default_tip(release), release.readme)
    if text is None:
        raise Stop(f"{release.readme} is not on the default branch.")
    if why := left_alone(place_in(text, release.readme).version, release.version):
        return None, f"The section in {release.readme} is left as it is: {why}."
    if not given.strip():
        raise Stop(f"the section for {release.readme} has no text: hand it over with `--section`.")
    if MARKED in given:
        raise Stop(f"the section's text holds `{MARKED}`, which marks where a section ends.")
    here = posixpath.dirname(release.readme)
    pictures = _pictures(release, captions, lambda path: posixpath.relpath(path, here or "."))
    whole = "\n\n".join(one for one in (f"## What's new in {release.version}", given.strip(),
                                        pictures) if one)
    _hold_outward(release, whole, release.readme)
    block = f"<!-- {MARKED} {release.version} -->\n\n{whole}\n\n{CLOSES}"
    return {"path": release.readme, "text": block}, ""


def _page(release: Release, entry: str, captions: Mapping[str, str], latest: bool,
          host: HostRun) -> reader.Block:
    pictures = ""
    if captions:
        prefix = _git(release.root, "rev-parse", "--show-prefix").strip()
        base = f"{_repository_address(release, host)}/raw/{MERGED}/{prefix}"
        pictures = _pictures(release, captions, lambda path: base + path)
    text = "\n\n".join(one for one in (entry, pictures) if one)
    _hold_outward(release, text, "the release page")
    found = read_page(release, host)
    return {"title": release.tag, "text": text,
            "latest": latest,
            "found": {"address": found.address, "digest": found.digest, "draft": found.draft}
            if found else None}


STAYS, WRITTEN, PICTURED = "stays", "written", "pictured"
REST_BEFORE = "The rest is in the message before this question."


def _lead(release: Release) -> str:
    return f"Release {release.version} of {_slug(release)}: what becomes public."


def _question(release: Release, bundle: reader.Block) -> tuple[dict[str, object], str]:
    import try_it  # noqa: PLC0415

    section, page = reader.as_block(bundle["section"]), reader.as_block(bundle["page"])
    found = reader.as_block(page.get("found"))
    lead = _lead(release)
    listed = [f"- {os.path.join(release.store, PICTURES, reader.as_text(one['name']))} "
              f"({one['bytes']} bytes)" for one in reader.as_blocks(bundle["images"])]
    look = "Images. No check reads a picture: open each one and look for private names, paths and data."
    pictures = "\n".join(listed)
    parts: list[tuple[str, str]] = [(STAYS, lead)]
    if listed:
        parts.append((PICTURED, f"{look}\n{pictures}"))
    if found:
        kind = "a draft of a release page, which no visitor sees" if found["draft"] else "a release page"
        parts.append((STAYS, f"`{release.tag}` already has {kind}: {found['address']}"))
    if section:
        parts.append((WRITTEN, f"The section in {section['path']}:\n\n{section['text']}"))
    if page:
        parts.append((WRITTEN, f"The release page `{page['title']}`:\n\n{page['text']}"))
        if page["latest"] is not True and not found:
            parts.append((STAYS, NOT_LATEST))
    closing = f"\n\nApproval: {_digest(bundle)[:16]}\n\n{THE_ASK}"
    room = try_it.DIALOG_CHARS - try_it.dialog_length(closing)
    told, before = "\n\n".join(text for _, text in parts), ""
    for moved in ((WRITTEN,), (PICTURED,), (WRITTEN, PICTURED)):
        if try_it.dialog_length(told) <= room:
            break
        told = "\n\n".join([*(look if kind == PICTURED and kind in moved else text
                              for kind, text in parts if kind != WRITTEN or kind not in moved),
                            REST_BEFORE])
        before = "\n\n".join(f"The images:\n{pictures}" if kind == PICTURED else text
                             for kind, text in parts if kind in moved)
    lands = "A pull request carries the section and images" if section or listed else ""
    after = "; the page is published after its merge" if lands and page else ""
    approves = "Approves exactly these texts and images. " + (
        f"{lands}{after}." if lands else "The page is published now.")
    options: list[tuple[str, str]] = []
    if found:
        options.append((REPLACE, f"{approves} The page already there is replaced."))
        if section:
            options.append((KEEP_PAGE, f"{approves.split(';')[0].rstrip('.')}. The page already "
                                       "there stays as it is."))
    else:
        options.append((PUBLISH, approves))
    options.append((PRIVATE, "Nothing is pushed, changed or published. The release stands."))
    shown: list[object] = [{"label": label, "description": said} for label, said in options]
    one: dict[str, object] = {"question": told + closing, "header": HEADER, "options": shown,
                              "multiSelect": False}
    return {"questions": [one]}, before


def _the_same(put: Mapping[str, object], question: reader.Value) -> bool:
    asked = put.get("questions")
    if not isinstance(asked, list) or len(asked) != 1:
        return False
    one = reader.as_block(reader.as_value(asked[0]))
    return {"questions": [{"multiSelect": False, **one}]} == question


def is_its_question(put: Mapping[str, object], root: str) -> bool:
    import _record_store as record_store  # noqa: PLC0415

    if f'"{HEADER}"' not in json.dumps(put, default=str):
        return False
    resolved = reader.load(root)
    code_root = str(resolved.code_root)
    kept = Path(record_store.record_store(resolved, code_root), SUBDIR,
                record_store.repository_key(code_root))
    return any(_the_same(put, reader.as_block(_parsed(one.read_text(encoding="utf-8"))).get("question"))
               for one in kept.glob(f"*/{BUNDLE}"))


def record(release: Release, by: str, records: Records | None) -> dict[str, object]:
    import found_work  # noqa: PLC0415

    kept = _kept(release, BUNDLE)
    bundle = reader.as_block(kept.get("bundle"))
    if not bundle:
        raise Stop(f"no question is composed for {release.version}: run `compose` first.")
    _forget(release, APPROVAL)
    if records is None:
        raise Unread("this session's transcript could not be read, so whether the person picked an "
                     "option is unknown. Nothing was recorded.")
    question = kept.get("question")

    def ours(put: Mapping[str, object]) -> str | None:
        if _the_same(put, question):
            return "this"
        return "another" if _lead(release) in json.dumps(put, ensure_ascii=False) else None

    answered = [(about, kind) for about, kind, _, _ in found_work.results(records, ours, PICKS)]
    about, pick = answered[-1] if answered else ("this", "")
    if about == "another":
        pick = ""
    if pick not in (APPROVED, REPLACING):
        why = {DECLINED: "The person keeps it private.",
               "": "The newest question about this release is not the composed one, or was not answered "
                   "in this session.",
               found_work.OWN_WORDS: "The person answered in words of their own: act on them first.",
               found_work.DISMISSED: "The person closed the question.",
               found_work.NOBODY: "Nobody answered the question."}.get(
                   pick, "The record does not show that a person picked the answer.")
        raise NothingOwed(f"{why} No approval is recorded, and nothing becomes public.")
    approval: dict[str, object] = {
        "digest": _digest(bundle), "replace": pick == REPLACING, "by": by,
        "at": datetime.datetime.now(tz=datetime.timezone.utc).isoformat(timespec="seconds")}
    _keep(release, APPROVAL, approval)
    return {"recorded": True, **approval}


AGAIN = "Compose it and ask the person again."


def approved(release: Release) -> tuple[reader.Block, bool]:
    bundle = reader.as_block(_kept(release, BUNDLE).get("bundle"))
    approval = _kept(release, APPROVAL)
    if not bundle or not approval:
        raise Stop(f"no approval is recorded for {release.version}, so nothing becomes public.")
    if (bundle.get("repository"), bundle.get("tag")) != (_slug(release), release.tag):
        raise Stop(f"the approval is for `{bundle.get('tag')}` of {bundle.get('repository')}, and the "
                   f"configuration now names `{release.tag}` of {_slug(release)}. {AGAIN}")
    if approval.get("digest") != _digest(bundle):
        raise Stop(f"the text changed after the person approved it. {AGAIN}")
    if wrong := _images_on_disk(release, bundle.get("images")):
        raise Stop(f"changed after the person approved it: {', '.join(wrong)}. {AGAIN}")
    return bundle, approval.get("replace") is True


def apply(release: Release, tree: str) -> dict[str, object]:
    import _record_store as record_store  # noqa: PLC0415

    bundle, _ = approved(release)
    try:
        same = record_store.repository_key(tree) == record_store.repository_key(release.root)
        branch = git_refs.git(tree, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
        default = git_refs.integration_branch(release.root, REMOTE)
    except (record_store.LedgerError, record_store.Unreadable, git_refs.ClaimError) as error:
        raise Unread(f"{tree} could not be read as a tree of this repository: {error}") from None
    if not same or branch in ("HEAD", default):
        raise Stop(f"{tree} has to be a tree of this repository on a branch of its own, and it is on "
                   f"`{branch}`: the change lands through a pull request.")
    prefix = _git(release.root, "rev-parse", "--show-prefix").strip()
    tree = os.path.join(_git(tree, "rev-parse", "--show-toplevel").strip(), prefix)
    section = reader.as_block(bundle.get("section"))
    images = reader.as_blocks(bundle.get("images"))
    wrote: list[object] = []
    old: list[str] = []
    if section:
        path = reader.as_text(section["path"])
        with open(os.path.join(tree, path), encoding="utf-8", newline="") as handle:
            text = handle.read()
        place = place_in(text, path)
        if why := left_alone(place.version, release.version):
            raise Stop(f"the section in {path} moved on since the approval: {why}. {AGAIN}")
        lines = text.splitlines(keepends=True)
        old = _shown_before(release, path, "".join(lines[place.first:place.last + 1]), place.version)
        ending = "\r\n" if lines[place.first].endswith("\r\n") else "\n"
        last = ending if lines[place.last].endswith("\n") else ""
        lines[place.first:place.last + 1] = [
            reader.as_text(section["text"]).replace("\n", ending) + last]
        with open(os.path.join(tree, path), "w", encoding="utf-8", newline="") as handle:
            handle.write("".join(lines))
        wrote.append(path)
    for one in images:
        name = reader.as_text(one["path"])
        os.makedirs(os.path.dirname(os.path.join(tree, name)), exist_ok=True)
        shutil.copyfile(os.path.join(release.store, PICTURES, reader.as_text(one["name"])),
                        os.path.join(tree, name))
        wrote.append(name)
    removed = [name for name in old if name not in wrote and os.path.isfile(os.path.join(tree, name))]
    for name in removed:
        os.remove(os.path.join(tree, name))
        with contextlib.suppress(OSError):
            os.rmdir(os.path.dirname(os.path.join(tree, name)))
    if not wrote:
        raise NothingOwed("The page alone was approved, so there is no change to land: run `page`.")
    return {"wrote": wrote, "removed": removed}


def _shown_before(release: Release, path: str, section: str, version: str) -> list[str]:
    if not release.images or not VERSION.fullmatch(version) or ".." in version:
        return []
    kept = posixpath.join(posixpath.normpath(reader.as_text(release.images["dir"])), version)
    named = [posixpath.normpath(posixpath.join(posixpath.dirname(path), urllib.parse.unquote(str(one[1]))))
             for one in SHOWN.finditer(section)]
    return [name for name in named if posixpath.dirname(name) == kept]


def differences(release: Release, bundle: reader.Block, commit: str) -> list[str]:
    if not SHA.fullmatch(commit):
        raise Stop(f"{commit!r} is not a whole commit: a branch or a short name can move.")
    wrong: list[str] = []
    section = reader.as_block(bundle.get("section"))
    if section:
        path = reader.as_text(section["path"])
        text = _text_at(release.root, commit, path) or ""
        place = place_in(text, path)
        if "\n".join(text.splitlines()[place.first:place.last + 1]) != section["text"]:
            wrong.append(path)
    for one in reader.as_blocks(bundle.get("images")):
        data = _bytes_at(release.root, commit, reader.as_text(one["path"]))
        if data is None or _sha(data) != one["sha256"]:
            wrong.append(reader.as_text(one["path"]))
    return wrong


def held(release: Release, commit: str) -> dict[str, object]:
    bundle, _ = approved(release)
    if wrong := differences(release, bundle, commit):
        raise Stop(f"{commit} does not carry what the person approved: {', '.join(wrong)}. {AGAIN}")
    return {"held": True, "commit": commit}


def page(release: Release, commit: str, host: HostRun = _host) -> dict[str, object]:
    if none := no_page(release):
        return {"published": False, "why": none}
    bundle, replace = approved(release)
    stated = reader.as_block(bundle.get("page"))
    if not stated:
        raise Stop(f"the approval covers no release page. {AGAIN}")
    if tag_commit(release) != bundle["tag_commit"]:
        raise Stop(f"`{release.tag}` moved after the approval. {AGAIN}")
    if bundle.get("section") or bundle.get("images"):
        if not commit:
            raise Stop("name the merged commit that carries the section and images with `--commit`.")
        tip = default_tip(release)
        if wrong := differences(release, bundle, commit):
            raise Stop(f"{commit} does not carry what the person approved: {', '.join(wrong)}. "
                       f"{AGAIN}")
        if git_refs.git(release.root, "merge-base", "--is-ancestor", commit, tip,
                     check=False).returncode != 0:
            raise Stop(f"{commit} is not on the default branch, so its images could disappear. Merge "
                       "the pull request first.")
    ours = Page(reader.as_text(stated["title"]),
                reader.as_text(stated["text"]).replace(f"/raw/{MERGED}/", f"/raw/{commit}/"), "")
    was = reader.as_block(stated.get("found"))
    now = read_page(release, host)
    if now is not None and now.digest == ours.digest:
        return {"published": True, "address": now.address, "why": "It was already there."}
    if was and not replace:
        return {"published": False, "address": was["address"],
                "why": "The page already there stays as it is, as the person picked."}
    if (now.digest if now else None) != was.get("digest"):
        raise Stop(f"the release page of `{release.tag}` changed on the host after the approval, so "
                   f"it is not overwritten. {AGAIN}")
    return _publish(release, ours, was, stated["latest"] is True, host)


def _publish(release: Release, ours: Page, was: reader.Block, latest: bool,
             host: HostRun) -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="mjolnir-page-") as where:
        notes = os.path.join(where, "notes.md")
        Path(notes).write_text(ours.body + "\n", encoding="utf-8")
        call = ["gh", "release", "edit" if was else "create", release.tag, "--repo", _slug(release),
                "--verify-tag", "--title", ours.title, "--notes-file", notes]
        if was:
            call.append("--draft=false")
        elif not latest:
            call.append("--latest=false")
        code, said = host(call, HOST_SECONDS)
    try:
        now = read_page(release, host)
    except Unread as error:
        raise Unread(f"the page was sent (exit {code}: {said[-TAIL:]}) and whether it is there is "
                     f"unknown: {error}. Run `page` again, which reads it first.") from None
    if now is not None and now.digest == ours.digest:
        return {"published": True, "address": now.address}
    if code == TIMED_OUT:
        raise Unread(f"the page was sent and the call was ended before it answered, so whether it "
                     f"will appear is unknown: {said[-TAIL:]}. Run `page` again, which reads it first.")
    raise Stop(f"the host does not show the approved page for `{release.tag}` (exit {code}): "
               f"{said[-TAIL:]}")


class _Arguments(argparse.Namespace):
    self_test: bool = False
    skills_root: str = "."
    operation: str | None = None
    version: str = ""
    section: str = ""
    captions: str = ""
    by: str = ""
    root: str = ""
    commit: str = ""


def _file(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8") if path else ""
    except (OSError, UnicodeDecodeError) as error:
        raise Unread(f"{path} could not be read: {error}") from None


def _captions_in(path: str) -> reader.Block:
    given = _parsed(_file(path)) if path else {}
    if not isinstance(given, dict):
        raise Stop(f"{path} is not a JSON object of file names to text alternatives.")
    return given


def _performed(args: _Arguments) -> dict[str, object]:
    import merge_offer  # noqa: PLC0415

    release = release_of(reader.load(args.skills_root), args.version)
    acts: dict[str, Callable[[], dict[str, object]]] = {
        "capture": lambda: capture(release),
        "compose": lambda: compose(release, _file(args.section), _captions_in(args.captions)),
        "record": lambda: record(release, args.by, merge_offer.session_records()),
        "apply": lambda: apply(release, os.path.abspath(args.root)),
        "held": lambda: held(release, args.commit),
        "page": lambda: page(release, args.commit),
    }
    return acts[str(args.operation)]()


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="operation")
    wanted: dict[str, tuple[tuple[str, bool], ...]] = {
        "capture": (), "compose": (("--section", False), ("--captions", False)),
        "record": (("--by", True),), "apply": (("--root", True),),
        "held": (("--commit", True),), "page": (("--commit", False),)}
    for name, flags in wanted.items():
        command = sub.add_parser(name)
        command.add_argument("--version", required=True)
        for flag, required in flags:
            command.add_argument(flag, required=required, default="")
    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        import _announce_suite  # noqa: PLC0415

        return _announce_suite.self_test()
    if args.operation is None:
        parser.print_usage(sys.stderr)
        return UNREAD
    try:
        print(_shown(_performed(args)))
        return DONE
    except NothingOwed as nothing:
        print(_shown({"done": False, "why": str(nothing)}))
        return NOTHING
    except Stop as stopped:
        print(_shown({"done": False, "stopped": f"{stopped} ({CITATION})"}))
        return STOPPED
    except (Unread, reader.ConfigError, git_refs.ClaimError, OSError) as error:
        print(f"{error} ({CITATION})", file=sys.stderr)
        return UNREAD


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
