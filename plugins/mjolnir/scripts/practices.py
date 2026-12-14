#!/usr/bin/env python3
"""Hold the practices an item's design is read against, and the record a correction goes into.

The rule is `plugins/mjolnir/config/schema.md § 57`, which states it and the
argument behind it. Neither is restated here.

⛔ **This module never reads a practice and sends no query.** Whether a document
covers a topic, what to ask and what a finding means for a design are readings
only the role can take. What is here is the part a carrier can hold: whether the
step runs, which files the sources resolve to, whether a note answers each topic
once and points at something real, and the one append a correction is.

Usage:
    practices.py decide                 whether the step runs, the files to read and
                                        whether a lookup may run (exit 3 where it does not)
    practices.py form                   the note's format and fields
    practices.py check --file F         read a note and refuse a shape § 57 refuses
    practices.py keep --item N --file F hold a note the same way, then keep it in the store
    practices.py read --item N          the kept note, or that there is none (exit 3)
    practices.py record --rule R --case C --given-on G
                                        append one rule to the project's record in the tree
                                        (exit 3 where the project keeps none)
    practices.py --self-test            plant each refused shape and assert the refusal

Exit status: 0 the answer was produced, 1 a note, a source or a rule was refused,
2 the configuration or a file could not be read, 3 the step does not run, no note
is kept, or the project keeps no record.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader, never a second parser

CITATION = "§ 57"
WEB, NEVER = "web", "never"
SUBDIR = "practices"
NOTE_FILE = "note.json"
ANSWERS = ("stated", "looked_up", "unstated")
RECORD_TITLE = "# Practices this project's changes are held to"

# The note's form. ⛔ Each field's meaning is § 57's; what is written here is
# only the spelling a role writes and this module reads.
FORM = {
    "item": "the item's identifier",
    "read": "every project document read, repository-relative; `[]` where the project names none",
    "topics": "a list, one entry per thing the item touches that a practice could govern",
    "no_topics": "only where `topics` is empty: why the item touches nothing a practice governs",
    "design": "how the practices read shape this item's design, in a sentence or two",
}
TOPIC_FORM = {
    "topic": "the technology and the problem, in a few words",
    "stated": "{practice, path}: the practice as the project's document states it, and that file",
    "looked_up": "{question, finding, source}: the general question sent, what was found, and "
    "the address it was read at",
    "unstated": "why no practice was established",
}
REQUIRED = ("item", "read", "topics", "design")
ITEM_SHAPE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
ADDRESS = re.compile(r"^https?://\S+$")
# What a question may not carry that a pattern can recognise: an item reference
# and an address. ⚠️ The repository's own name is held beside these, read off the
# configuration rather than written here.
ITEM_REFERENCE = re.compile(r"(?<![A-Za-z0-9])#\d+\b|\b[A-Z][A-Z0-9_]+-\d+\b")
ANY_ADDRESS = re.compile(r"https?://")


class PracticeError(Exception):
    """A note, a source or a rule § 57 refuses, named so the role can fix it."""


class Unreadable(Exception):
    """A file or a store that could not be read, which is not a refusal."""


# --- where the step runs ----------------------------------------------------


def _inside(root: str, path: str, what: str) -> str:
    """`path` as a repository-relative file path, or a refusal naming what it is for."""
    if os.path.isabs(path) or os.path.normpath(path).split(os.sep)[0] == "..":
        raise PracticeError(
            f"{what} `{path}` is not inside the tree; it is repository-relative ({CITATION})."
        )
    if os.path.isdir(os.path.join(root, path)):
        raise PracticeError(f"{what} `{path}` is a directory, and a file is named ({CITATION}).")
    return os.path.normpath(path)


def decide(resolved: reader.Config, root: str) -> reader.Block:
    """Whether the step runs, the files to read, and whether a lookup may run."""
    lookup = reader.as_text(resolved.get(reader.PRACTICES_LOOKUP) or WEB)
    patterns = reader.as_texts(resolved.get(reader.PRACTICES_SOURCES) or [])
    stated_record = resolved.get(reader.PRACTICES_RECORD)
    record = _inside(root, stated_record, "the record") if isinstance(stated_record, str) else None
    if not patterns and record is None and lookup == NEVER:
        return {
            "runs": False,
            "sources": [],
            "record": None,
            "files": [],
            "lookup": False,
            "reason": "`practices` names no source and no record and states `lookup: never`, "
            f"so no role reads a practice and no reply mentions one ({CITATION}).",
        }
    resolved_sources: list[reader.Block] = []
    files: list[str] = []
    for pattern in patterns:
        matched = sorted(
            os.path.relpath(path, root)
            for path in glob.glob(os.path.join(root, pattern), recursive=True)
            if os.path.isfile(path)
        )
        if not matched:
            raise PracticeError(
                f"the source `{pattern}` matches no file under {root}, so the step would read "
                f"nothing for it ({CITATION}). Correct the glob or take it out."
            )
        resolved_sources.append({"glob": pattern, "files": [*matched]})
        files += [name for name in matched if name not in files]
    record_exists = record is not None and os.path.isfile(os.path.join(root, record))
    if record is not None and record_exists and record not in files:
        files.append(record)
    return {
        "runs": True,
        "sources": [*resolved_sources],
        "record": record,
        "record_exists": record_exists,
        "files": [*files],
        "lookup": lookup == WEB,
        "reason": (
            f"{len(files)} project document(s) state this project's practices and are read "
            "before the first edit"
            if files
            else "the project names no document that states a practice"
        )
        + (
            "; what they do not cover for this item is looked up, as a general question"
            if lookup == WEB
            else "; `lookup: never`, so nothing is looked up"
        )
        + f" ({CITATION}).",
    }


# --- the note ---------------------------------------------------------------


def _words(value: reader.Value, what: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PracticeError(f"{what} is not stated ({CITATION}).")
    return value.strip()


def _check_question(question: str, where: str, names: list[str]) -> None:
    """Refuse what a pattern can recognise in a question; the rest is the role's to hold."""
    if ITEM_REFERENCE.search(question):
        raise PracticeError(
            f"{where}: the question carries an item reference. A lookup asks the general "
            f"question and never names the item ({CITATION})."
        )
    if ANY_ADDRESS.search(question):
        raise PracticeError(
            f"{where}: the question carries an address. A lookup asks the general question "
            f"({CITATION})."
        )
    lowered = question.lower()
    for name in names:
        if name and re.search(rf"(?<![a-z0-9]){re.escape(name.lower())}(?![a-z0-9])", lowered):
            raise PracticeError(
                f"{where}: the question names `{name}`, which is this project's own. A lookup "
                f"asks the general question and never names the project ({CITATION})."
            )


def check(note: reader.Value, root: str, decided: reader.Block,
          names: list[str] | None = None) -> reader.Block:
    """Refuse a shape § 57 refuses; otherwise what the note established.

    `decided` is what `decide` answered for this project, so a stated practice is
    held to the files this project names rather than to any file at all. `names`
    is what a question may not carry: the repository's own name and its owner's.
    """
    if not decided.get("runs"):
        raise PracticeError(
            f"the project runs no practices step, so a note nobody configured is not kept ({CITATION})."
        )
    if not isinstance(note, dict):
        raise PracticeError(f"the note is not a mapping of the form's fields ({CITATION}).")
    extra = set(note) - set(FORM)
    if extra:
        raise PracticeError(f"the note carries {sorted(extra)}, which the form does not ({CITATION}).")
    missing = [field for field in REQUIRED if field not in note]
    if missing:
        raise PracticeError(f"the note does not carry {missing} ({CITATION}).")
    item = _words(note["item"], "the item")
    if not ITEM_SHAPE.fullmatch(item):
        raise PracticeError(f"the item {item!r} is not an identifier ({CITATION}).")
    design = _words(note["design"], "`design`")

    read = note["read"]
    if not isinstance(read, list):
        raise PracticeError(f"`read` is not a list of paths ({CITATION}).")
    named = {reader.as_text(name) for name in reader.as_texts(decided.get("files") or [])}
    paths: set[str] = set()
    for index, path in enumerate(read):
        if not isinstance(path, str) or not path.strip():
            raise PracticeError(f"read entry {index + 1} is not a path ({CITATION}).")
        normal = _inside(root, path, f"read entry {index + 1}")
        if not os.path.isfile(os.path.join(root, normal)):
            raise PracticeError(
                f"read entry {index + 1}, `{path}`, does not exist in the tree ({CITATION})."
            )
        paths.add(normal)
    if named and not paths & named:
        raise PracticeError(
            "the note read none of the documents this project states its practices in, so the "
            f"design was shaped with them unread; it reads at least one of {sorted(named)} "
            f"({CITATION})."
        )

    topics = note["topics"]
    if not isinstance(topics, list):
        raise PracticeError(f"`topics` is not a list ({CITATION}).")
    if not topics:
        _words(note.get("no_topics"), "a note with no topic, and why it has none (`no_topics`),")
    elif "no_topics" in note:
        raise PracticeError(
            f"the note lists topics and also says why it has none ({CITATION})."
        )
    lookup_allowed = decided.get("lookup") is True
    established: list[reader.Value] = []
    seen: set[str] = set()
    for index, entry in enumerate(topics):
        where = f"topic {index + 1}"
        if not isinstance(entry, dict):
            raise PracticeError(f"{where} is not a mapping ({CITATION}).")
        stray = set(entry) - set(TOPIC_FORM)
        if stray:
            raise PracticeError(f"{where} carries {sorted(stray)}, which the form does not ({CITATION}).")
        topic = _words(entry.get("topic"), f"{where}'s `topic`")
        if topic.lower() in seen:
            raise PracticeError(f"{where}, `{topic}`, is listed twice ({CITATION}).")
        seen.add(topic.lower())
        answers = [answer for answer in ANSWERS if answer in entry]
        if not answers:
            raise PracticeError(
                f"{where}, `{topic}`, carries no answer; it is one of {' | '.join(ANSWERS)} "
                f"({CITATION})."
            )
        if len(answers) > 1:
            raise PracticeError(
                f"{where}, `{topic}`, carries {answers}. A practice the project states is not "
                f"looked up as well, and a topic is answered once ({CITATION})."
            )
        answer = answers[0]
        if answer == "unstated":
            _words(entry["unstated"], f"{where}: why no practice was established")
            established.append({"topic": topic, "answer": answer})
            continue
        body = entry[answer]
        if not isinstance(body, dict):
            raise PracticeError(f"{where}: `{answer}` is not a mapping ({CITATION}).")
        if answer == "stated":
            if set(body) != {"practice", "path"}:
                raise PracticeError(
                    f"{where}: `stated` carries {sorted(body)}; it is `practice` and `path` ({CITATION})."
                )
            _words(body["practice"], f"{where}: the practice")
            path = _inside(root, _words(body["path"], f"{where}: the path"), f"{where}: the path")
            if path not in named:
                raise PracticeError(
                    f"{where}: `{path}` is none of the documents this project states its "
                    f"practices in ({sorted(named)}), so it cites a practice the project does "
                    f"not state ({CITATION})."
                )
            if path not in paths:
                raise PracticeError(
                    f"{where}: `{path}` is cited and is not among the files the note read ({CITATION})."
                )
            established.append({"topic": topic, "answer": answer, "path": path})
            continue
        if not lookup_allowed:
            raise PracticeError(
                f"{where}: a practice was looked up, and this project states `lookup: never` "
                f"({CITATION})."
            )
        if set(body) != {"question", "finding", "source"}:
            raise PracticeError(
                f"{where}: `looked_up` carries {sorted(body)}; it is `question`, `finding` and "
                f"`source` ({CITATION})."
            )
        question = _words(body["question"], f"{where}: the question")
        _check_question(question, where, names or [])
        _words(body["finding"], f"{where}: the finding")
        source = _words(body["source"], f"{where}: the source")
        if not ADDRESS.match(source):
            raise PracticeError(
                f"{where}: the source `{source}` is not an address. A practice with no source "
                f"is the role's own opinion and is not written as a lookup ({CITATION})."
            )
        established.append({"topic": topic, "answer": answer, "source": source})

    return {
        "holds": True,
        "item": item,
        "read": [*sorted(paths)],
        "topics": [*established],
        "design": design,
        "stated": sum(1 for e in reader.as_blocks(established) if e["answer"] == "stated"),
        "looked_up": sum(1 for e in reader.as_blocks(established) if e["answer"] == "looked_up"),
        "unstated": sum(1 for e in reader.as_blocks(established) if e["answer"] == "unstated"),
    }


# --- the store --------------------------------------------------------------


def note_path(store: str, repository: str, item: str) -> str:
    """Where one item's note is kept, outside every tree."""
    if not ITEM_SHAPE.fullmatch(item):
        raise PracticeError(
            f"the item {item!r} is not an identifier a directory can be named for ({CITATION})."
        )
    return os.path.join(store, SUBDIR, repository, item, NOTE_FILE)


def keep(path: str, note: reader.Value) -> None:
    """Write the note whole, replacing an earlier one for the same item."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=os.path.dirname(path))
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(note, out, indent=2, ensure_ascii=False)
        out.write("\n")
    os.replace(temporary, path)


def kept(path: str) -> reader.Value | None:
    """The kept note, or None where there is none."""
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except (OSError, ValueError) as error:
        raise Unreadable(f"{path} could not be read: {error}") from error
    return reader.as_value(loaded)


# --- the record -------------------------------------------------------------


def _one_line(value: str, what: str) -> str:
    text = " ".join(value.split())
    if not text:
        raise PracticeError(f"{what} is empty ({CITATION}).")
    return text


def record(root: str, decided: reader.Block, rule: str, case: str, given_on: str) -> reader.Block:
    """Append one rule to the project's record, in the form § 57 states."""
    path = decided.get("record")
    if not isinstance(path, str):
        return {
            "recorded": False,
            "record": None,
            "reason": "`practices.record` is unwritten, so the project keeps no record and the "
            f"rule is written nowhere: the reply names it instead ({CITATION}).",
        }
    heading = "## " + _one_line(rule, "the rule").rstrip(".")
    body = _one_line(case, "the case the rule came from")
    origin = _one_line(given_on, "what the correction was given on")
    full = os.path.join(root, path)
    existing = ""
    if os.path.isfile(full):
        try:
            with open(full, encoding="utf-8") as handle:
                existing = handle.read()
        except OSError as error:
            raise Unreadable(f"{full} could not be read: {error}") from error
    for number, line in enumerate(existing.splitlines(), 1):
        if line.strip().lower() == heading.lower():
            raise PracticeError(
                f"`{path}` already carries this rule, at line {number}; a rule is not written "
                f"twice ({CITATION})."
            )
    entry = f"{heading}\n\n{body}\n\nGiven on: {origin}\n"
    if not existing.strip():
        text = f"{RECORD_TITLE}\n\n{entry}"
    else:
        text = existing.rstrip("\n") + "\n\n" + entry
    os.makedirs(os.path.dirname(full) or root, exist_ok=True)
    with open(full, "w", encoding="utf-8") as out:
        out.write(text)
    return {
        "recorded": True,
        "record": path,
        "heading": heading,
        "reason": f"the rule is appended to `{path}` in this tree, and is committed with the "
        f"fix it came from ({CITATION}).",
    }


# --- the command ------------------------------------------------------------


def form() -> reader.Block:
    return {
        "format": "one JSON object carrying these fields",
        "fields": {**FORM},
        "required": [*REQUIRED],
        "topic": {**TOPIC_FORM},
        "answers": "each topic carries `topic` and exactly one of " + " | ".join(ANSWERS),
    }


def _arg(args: argparse.Namespace, name: str) -> str | None:
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def _own_names(resolved: reader.Config) -> list[str]:
    """The repository's own name and its owner's, which a question may not carry."""
    slug = resolved.get("host.repo")
    if not isinstance(slug, str) or "/" not in slug:
        return []
    owner, _, name = slug.partition("/")
    return [part for part in (name, owner, slug) if len(part) > 2]


def _store_path(resolved: reader.Config, root: str, item: str) -> str:
    import ledger  # § 44's key for a repository, never a second one

    try:
        repository = ledger.repository_key(root)
    except ledger.Unreadable as error:
        raise Unreadable(str(error)) from error
    return note_path(reader.run_record_store(resolved), repository, item)


def _load(path: str | None) -> reader.Value:
    try:
        with open(path or "", encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except (OSError, ValueError) as error:
        raise Unreadable(f"the note could not be read: {error}") from error
    return reader.as_value(loaded)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="command")
    root_help = "the tree the sources resolve in; the code root where unstated"
    sub.add_parser("decide").add_argument("--root", help=root_help)
    sub.add_parser("form")
    for name in ("check", "keep"):
        one = sub.add_parser(name)
        one.add_argument("--file", required=True)
        one.add_argument("--root", help=root_help)
        if name == "keep":
            one.add_argument("--item", required=True)
    read_parser = sub.add_parser("read")
    read_parser.add_argument("--item", required=True)
    read_parser.add_argument("--root", help=root_help)
    record_parser = sub.add_parser("record")
    record_parser.add_argument("--rule", required=True)
    record_parser.add_argument("--case", required=True)
    record_parser.add_argument("--given-on", required=True)
    record_parser.add_argument("--root", help=root_help)
    args = parser.parse_args(argv)

    self_testing: object = args.self_test
    if self_testing:
        return self_test()
    command: object = args.command
    if command == "form":
        print(json.dumps(form(), indent=2, ensure_ascii=False))
        return 0
    if command not in ("decide", "check", "keep", "read", "record"):
        parser.print_usage(sys.stderr)
        return 2
    try:
        resolved = reader.load(_arg(args, "skills_root") or ".")
    except reader.ConfigError as error:
        print(str(error), file=sys.stderr)
        return 2
    root = _arg(args, "root") or resolved.code_root
    try:
        decided = decide(resolved, root)
        if command == "decide":
            print(json.dumps(decided, indent=2, ensure_ascii=False))
            return 0 if decided["runs"] else 3
        if command == "record":
            answer = record(root, decided, _arg(args, "rule") or "", _arg(args, "case") or "",
                            _arg(args, "given_on") or "")
            print(json.dumps(answer, indent=2, ensure_ascii=False))
            return 0 if answer["recorded"] else 3
        if command == "read":
            if not decided["runs"]:
                print(json.dumps(decided, indent=2, ensure_ascii=False))
                return 3
            item = _arg(args, "item") or ""
            path = _store_path(resolved, root, item)
            note = kept(path)
            if note is None:
                none: reader.Block = {
                    "kept": False,
                    "item": item,
                    "reason": "no practice note is kept for this item: the reviewing role "
                    "says so and reads the project's documents itself, and never reads the "
                    f"absence as a design that departs from nothing ({CITATION}).",
                }
                print(json.dumps(none, indent=2, ensure_ascii=False))
                return 3
            held: reader.Block = {"kept": True, "item": item, "note": note,
                                  "files": decided["files"]}
            print(json.dumps(held, indent=2, ensure_ascii=False))
            return 0
        note = _load(_arg(args, "file"))
        answer = check(note, root, decided, _own_names(resolved))
        if command == "keep":
            item = _arg(args, "item") or ""
            if answer["item"] != item:
                raise PracticeError(
                    f"the note is about item {answer['item']!r} and was handed over for "
                    f"{item!r} ({CITATION})."
                )
            keep(_store_path(resolved, root, item), note)
            answer["kept"] = True
    except PracticeError as error:
        refusal: reader.Block = {"holds": False, "refused": str(error)}
        print(json.dumps(refusal, indent=2, ensure_ascii=False))
        return 1
    except (Unreadable, reader.ConfigError) as error:
        print(str(error), file=sys.stderr)
        return 2
    print(json.dumps(answer, indent=2, ensure_ascii=False))
    return 0


# --- the suite --------------------------------------------------------------


def _resolved(block: str | None) -> reader.Config:
    """The none example, with § 57's block replaced by `block` where one is given."""
    example = os.path.join(HERE, "..", "config", "examples", "none.yaml")
    with open(example, encoding="utf-8") as handle:
        text = handle.read()
    text = re.sub(r"(?m)^practices:\n(?:  .*\n)*", "", text)
    if block is not None:
        text += "\n" + block
    return reader.load_text(text, os.path.dirname(example), check_paths=False)


def self_test() -> int:
    failures = 0

    def check_that(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        if not ok:
            failures += 1

    def refused(note: reader.Value, root: str, decided: reader.Block,
                fragment: str) -> tuple[bool, str]:
        try:
            answer = check(note, root, decided, ["widgets", "acme"])
        except PracticeError as error:
            return fragment in str(error), str(error)
        return False, f"held: {answer}"

    with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as store:
        os.makedirs(os.path.join(root, "docs"))
        os.makedirs(os.path.join(root, "src"))
        with open(os.path.join(root, "docs", "conventions.md"), "w", encoding="utf-8") as handle:
            handle.write("# Conventions\n\nA message is a function of its language.\n")
        with open(os.path.join(root, "src", "app.py"), "w", encoding="utf-8") as handle:
            handle.write("def app():\n    return 1\n")

        print("Whether the step runs:")
        unstated = decide(_resolved(None), root)
        check_that("an unstated block runs, reads no document and may look a practice up",
                   unstated["runs"] is True and unstated["files"] == []
                   and unstated["lookup"] is True and unstated["record"] is None, f"{unstated}")
        off = decide(_resolved("practices:\n  sources: []\n  lookup: never\n"), root)
        check_that("nothing to read and `lookup: never` runs no step", off["runs"] is False)
        sourced = _resolved("practices:\n  sources: [\"docs/*.md\"]\n  lookup: never\n")
        decided = decide(sourced, root)
        check_that("a stated source runs the step under `lookup: never`, and resolves to its files",
                   decided["runs"] is True and decided["files"] == ["docs/conventions.md"]
                   and decided["lookup"] is False, f"{decided}")
        with_record = decide(_resolved(
            "practices:\n  sources: []\n  record: docs/corrections.md\n  lookup: never\n"), root)
        check_that("a record that does not exist yet runs the step and is no file to read",
                   with_record["runs"] is True and with_record["files"] == []
                   and with_record["record"] == "docs/corrections.md"
                   and with_record["record_exists"] is False, f"{with_record}")
        dead = _resolved("practices:\n  sources: [\"design/*.md\"]\n")
        try:
            decide(dead, root)
            check_that("a source matching no file is refused when the step runs", False, "held")
        except PracticeError as error:
            check_that("a source matching no file is refused when the step runs",
                       "matches no file" in str(error), str(error))
        for name, block in (
            ("sources that are not a list", "practices:\n  sources: \"docs/*.md\"\n"),
            ("a record outside the tree", "practices:\n  record: ../corrections.md\n"),
            ("an absolute record", "practices:\n  record: /tmp/corrections.md\n"),
            ("a lookup outside the alternation", "practices:\n  lookup: always\n"),
        ):
            try:
                _resolved(block)
                check_that(f"the reader refuses {name}", False, "loaded")
            except reader.ConfigError:
                check_that(f"the reader refuses {name}", True)

        web = decide(_resolved("practices:\n  sources: [\"docs/*.md\"]\n  lookup: web\n"), root)

        def note(**over: reader.Value) -> reader.Block:
            base: reader.Block = {
                "item": "12",
                "read": ["docs/conventions.md"],
                "topics": [
                    {"topic": "localised email",
                     "stated": {"practice": "a message is a function of its language",
                                "path": "docs/conventions.md"}},
                    {"topic": "retrying a failed send",
                     "looked_up": {"question": "retry policy for transactional email",
                                   "finding": "retry with backoff, bounded",
                                   "source": "https://example.org/retries"}},
                ],
                "design": "one registry keyed by language, and a bounded retry",
            }
            base.update(over)
            return {k: v for k, v in base.items() if v is not None}

        def topic(**entry: reader.Value) -> list[reader.Value]:
            return [{"topic": "one thing", **entry}]

        check_that("the form names the format `check` reads",
                   "JSON" in reader.as_text(form()["format"]))

        print("\nThe green side:")
        answer = check(note(), root, web, ["widgets", "acme"])
        check_that("a note stating one practice and looking one up holds",
                   answer["stated"] == 1 and answer["looked_up"] == 1, f"{answer}")
        empty = check(note(topics=[], no_topics="a change to prose"), root, web)
        check_that("a note with no topic and a reason holds", empty["topics"] == [], f"{empty}")
        open_topic = check(note(topics=topic(unstated="the search found nothing usable")),
                           root, web)
        check_that("a topic nothing established holds, with why", open_topic["unstated"] == 1)
        none_named = check(note(read=[], topics=topic(unstated="no search was available")),
                           root, unstated)
        check_that("a project naming no document is held to reading none", none_named["read"] == [])

        print("\nEach shape § 57 refuses, planted:")
        stated_practice: reader.Block = {"practice": "p", "path": "docs/conventions.md"}
        looked: reader.Block = {"question": "retry policy for email", "finding": "f",
                                "source": "https://example.org/x"}
        planted: list[tuple[str, reader.Value, reader.Block, str]] = [
            ("a topic answered twice",
             note(topics=topic(stated=stated_practice, looked_up=looked)), web, "answered once"),
            ("a topic with no answer", note(topics=topic()), web, "carries no answer"),
            ("a lookup under `lookup: never`", note(topics=topic(looked_up=looked)), decided,
             "`lookup: never`"),
            ("a lookup naming no source",
             note(topics=topic(looked_up={**looked, "source": "a blog I remember"})), web,
             "is not an address"),
            ("a question naming the item",
             note(topics=topic(looked_up={**looked, "question": "how to fix #12 retries"})), web,
             "item reference"),
            ("a question naming a tracker key",
             note(topics=topic(looked_up={**looked,
                                          "question": "-".join(("retries for ABC", "12"))})),
             web, "item reference"),
            ("a question carrying an address",
             note(topics=topic(looked_up={**looked,
                                          "question": "retries at https://example.org/a"})),
             web, "carries an address"),
            ("a question naming the repository",
             note(topics=topic(looked_up={**looked, "question": "retry policy in widgets"})),
             web, "this project's own"),
            ("a stated practice at a file the project does not name",
             note(read=["docs/conventions.md", "src/app.py"],
                  topics=topic(stated={"practice": "p", "path": "src/app.py"})), web,
             "does not state"),
            ("a stated practice at a file the note did not read",
             note(read=["src/app.py"], topics=topic(stated=stated_practice)), web,
             "read none of the documents"),
            ("a stated practice with no practice",
             note(topics=topic(stated={"practice": " ", "path": "docs/conventions.md"})), web,
             "is not stated"),
            ("a note reading none of the project's documents",
             note(read=[], topics=[], no_topics="prose"), web, "read none of the documents"),
            ("a read path that does not exist", note(read=["docs/gone.md"]), web,
             "does not exist"),
            ("a read path outside the tree", note(read=["../x.md"]), web, "not inside the tree"),
            ("a note with no topic and no reason", note(topics=[]), web, "is not stated"),
            ("topics beside a reason for having none", note(no_topics="prose"), web,
             "also says why it has none"),
            ("a topic listed twice",
             note(topics=[*topic(unstated="x"), *topic(unstated="y")]), web, "listed twice"),
            ("a note stating no design", note(design=" "), web, "is not stated"),
            ("a field outside the form", {**note(), "verdict": "fine"}, web,
             "the form does not"),
            ("a topic field outside the form",
             note(topics=topic(unstated="x", confidence="high")), web, "the form does not"),
            ("a note where the project runs no step", note(), off, "runs no practices step"),
        ]
        for name, planted_note, against, fragment in planted:
            ok, said = refused(planted_note, root, against, fragment)
            check_that(f"{name} is refused", ok, said)

        print("\nThe store:")
        path = note_path(store, "repository-key", "12")
        check_that("no note is kept before one is written", kept(path) is None)
        keep(path, note())
        check_that("a kept note is given back as it was written", kept(path) == note())
        keep(path, note(design="a second design"))
        again = kept(path)
        check_that("a second note for the item replaces the first",
                   isinstance(again, dict) and again["design"] == "a second design", f"{again}")
        try:
            note_path(store, "repository-key", "../12")
            check_that("an item that is no identifier names no directory", False, "held")
        except PracticeError:
            check_that("an item that is no identifier names no directory", True)

        print("\nThe record:")
        nowhere = record(root, web, "A rule", "a case", "change 1")
        check_that("a project keeping no record writes the rule nowhere and says so",
                   nowhere["recorded"] is False
                   and not os.path.exists(os.path.join(root, "docs", "corrections.md")),
                   f"{nowhere}")
        first = record(root, with_record, "A message is a function of its language.",
                       "A second language was added as a branch in every sender.", "change 28")
        full = os.path.join(root, "docs", "corrections.md")
        with open(full, encoding="utf-8") as handle:
            text = handle.read()
        check_that("the first rule creates the record under its title, in the stated form",
                   first["recorded"] is True and text.startswith(RECORD_TITLE + "\n\n## A message")
                   and text.endswith("Given on: change 28\n"), text)
        record(root, with_record, "Retries are bounded", "A send retried without limit.",
               "change 31")
        with open(full, encoding="utf-8") as handle:
            both = handle.read()
        check_that("a second rule is appended and the first is kept byte for byte",
                   both.startswith(text) and both.count("\n## ") == 2, both)
        try:
            record(root, with_record, "a message is a function of its language", "again", "x")
            check_that("a rule the record already carries is refused", False, "written")
        except PracticeError as error:
            check_that("a rule the record already carries is refused",
                       "already carries" in str(error), str(error))
        try:
            record(root, with_record, " ", "a case", "x")
            check_that("an empty rule is refused", False, "written")
        except PracticeError:
            check_that("an empty rule is refused", True)
        now = decide(_resolved(
            "practices:\n  sources: []\n  record: docs/corrections.md\n  lookup: never\n"), root)
        check_that("a record that exists is read as a source",
                   now["files"] == ["docs/corrections.md"], f"{now}")

    if failures:
        print(f"\n{failures} assertion(s) did not hold.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
