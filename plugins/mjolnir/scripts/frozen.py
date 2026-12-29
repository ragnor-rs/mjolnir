from __future__ import annotations

import datetime
import difflib
import hashlib
import json
import os
import re
import tempfile
import textwrap
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

import config as reader
import test_plan

if TYPE_CHECKING:
    import corrections

CITATION = "§ 47 → A kept test plan and a written scenario change only on the person's go"
FORMAT = 1
RECORD = "frozen.json"
TEXTS = "texts"
PLAN, SCENARIO = "plan", "scenario"
APPROVED, KEPT, REJECTED = "approved", "kept", "rejected"
ANSWERS: tuple[str, ...] = (APPROVED, KEPT, REJECTED)
MARKER = "<!-- mjolnir:test-change -->"
CHANGE_LINE = re.compile(r"^- change: (?P<change>[0-9a-f]{16})\s*$", re.MULTILINE)
ANSWER_LINE = re.compile(r"^- answer: (?P<answer>\S+)\s*$", re.MULTILINE)
HEADER = "Design: test"
ASK = "Should this change be made?"
TEXTS_BEFORE = "Both texts are in the message before this question."
COMMENT_LINES = 400
ELSEWHERE = (f"This project bars some of this from its items. What is not shown here is whole in "
             f"`{RECORD}`, in the clone the answer was recorded in, in the directory "
             f"`research.py path` prints for the item.")
NAMES = {"scenarios": "scenario", "units": "unit test", "checks": "check the repository runs",
         "readings": "person's reading", "reason": "nothing can show it",
         "no_scenario": "no scenario is planned"}
OPTIONS: tuple[tuple[str, str], ...] = (
    ("Approve the change", "The proposed text takes the place of what stands. The answer is "
                           "recorded on the item with both texts, or with a digest of each "
                           "the project bars from its items, and covers this version only."),
    ("Keep what stands", "The proposed text is dropped, what stands is put back, and the work is "
                         "made to meet it."),
    ("None of these: propose another", "Neither text is right. What stands is still held, the "
                                       "work waits, and the session comes back with another "
                                       "proposal. No search is started."),
)


class FrozenError(Exception):
    pass


Unreadable = test_plan.Unreadable


def digest_of(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _folded(text: str) -> str:
    return " ".join(text.split())


class Files(Protocol):
    def read(self, path: str) -> bytes | None: ...

    def moved_from(self, base: str) -> set[str]: ...


class TreeFiles:
    def __init__(self, root: str) -> None:
        self.top = test_plan._git(root, "rev-parse", "--show-toplevel").strip()

    def read(self, path: str) -> bytes | None:
        full = os.path.join(self.top, path)
        if not os.path.isfile(full):
            return None
        try:
            with open(full, "rb") as handle:
                return handle.read()
        except OSError as error:
            raise Unreadable(f"{path} could not be read: {error}") from error

    def moved_from(self, base: str) -> set[str]:
        return test_plan._names(test_plan._git(
            self.top, "diff", "--name-only", "--no-renames", "-z", base))


class CommitFiles:
    def __init__(self, root: str, commit: str) -> None:
        self.top = test_plan._git(root, "rev-parse", "--show-toplevel").strip()
        self.commit = test_plan._git(self.top, "rev-parse", "--verify",
                                     f"{commit}^{{commit}}").strip()

    def read(self, path: str) -> bytes | None:
        for _ in range(8):
            listed = test_plan._git(self.top, "ls-tree", "-z", "--full-tree", self.commit, "--",
                                    path).rstrip("\0")
            if not listed or listed.split("\t", 1)[-1] != path:
                return None
            mode, kind = listed.split()[:2]
            if kind != "blob":
                return None
            held = test_plan._git(self.top, "cat-file", "--filters",
                                  f"{self.commit}:{path}").encode("utf-8", "surrogateescape")
            if mode != "120000":
                return held
            path = os.path.normpath(os.path.join(os.path.dirname(path),
                                                 held.decode("utf-8", "surrogateescape")))
        return None

    def moved_from(self, base: str) -> set[str]:
        return test_plan._names(test_plan._git(
            self.top, "diff", "--name-only", "--no-renames", "-z", base, self.commit))


@dataclass
class Change:
    kind: str
    subject: str
    old: list[str]
    new: list[str]
    seed: list[str]
    corrected: bool = False
    stands: reader.Block | None = None
    criterion: reader.Block | None = None
    planned: reader.Block | None = None
    files: dict[str, str | None] = field(default_factory=dict[str, str | None])
    old_digest: str | None = None
    new_digest: str | None = None

    @property
    def ident(self) -> str:
        named: list[object] = [self.kind, self.subject, self.corrected, self.seed]
        return digest_of(json.dumps(named).encode("utf-8"))[:16]

    def shown(self) -> reader.Block:
        old: list[reader.Value] = [*self.old]
        new: list[reader.Value] = [*self.new]
        return {"id": self.ident, "kind": self.kind, "subject": self.subject,
                "corrected": self.corrected, "old": old, "new": new}


@dataclass
class Reading:
    record: reader.Block
    waiting: list[Change]
    repairs: list[reader.Block]
    notes: list[str]
    plan: reader.Block | None
    condition: reader.Block | None


def empty(item: str) -> reader.Block:
    return {"format": FORMAT, "item": item, "criteria": [], "files": [], "answers": [],
            "repairs": []}


def _copy(value: reader.Block) -> reader.Block:
    loaded: object = json.loads(json.dumps(value))
    return reader.as_block(reader.as_value(loaded))


def load(directory: str, item: str) -> reader.Block | None:
    held = test_plan._load(os.path.join(directory, RECORD))
    if held is None:
        return None
    if held.get("format") != FORMAT or held.get("item") != item \
            or any(not isinstance(held.get(part), list)
                   for part in ("criteria", "files", "answers", "repairs")):
        raise Unreadable(f"{os.path.join(directory, RECORD)} is not a record of item {item}'s "
                         f"test plan this carrier wrote ({CITATION})")
    return held


def _replace(path: str, content: bytes) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=os.path.dirname(path))
    with os.fdopen(handle, "wb") as out:
        out.write(content)
    os.replace(temporary, path)


def save(directory: str, record: reader.Block) -> None:
    _replace(os.path.join(directory, RECORD),
             json.dumps(record, indent=2).encode("utf-8"))


def text_path(directory: str, digest: str) -> str:
    return os.path.join(directory, TEXTS, digest)


def _keep_text(directory: str, content: bytes) -> str:
    digest = digest_of(content)
    path = text_path(directory, digest)
    if not os.path.exists(path):
        _replace(path, content)
    return digest


def _kept_text(directory: str, digest: str) -> bytes | None:
    try:
        with open(text_path(directory, digest), "rb") as handle:
            content = handle.read()
    except OSError:
        return None
    return content if digest_of(content) == digest else None


def _lines(entry: reader.Block) -> dict[str, str]:
    found: dict[str, str] = {}
    for kind, fields in test_plan.LINES.items():
        for line in reader.as_blocks(entry.get(kind)):
            said = {name: _folded(reader.as_text(line.get(name))) for name in (*fields, "critical")
                    if name in line}
            named: dict[str, str] = {"kind": kind, **said}
            key = json.dumps(named, sort_keys=True, ensure_ascii=False)
            found[key] = f"{NAMES[kind]}: " + "; ".join(f"{name}: {text}"
                                                       for name, text in said.items())
    for kind in test_plan.REASONS:
        text = _folded(reader.as_text(entry.get(kind)))
        if text:
            reasoned: dict[str, str] = {"kind": kind, "why": text}
            key = json.dumps(reasoned, sort_keys=True, ensure_ascii=False)
            found[key] = f"{NAMES[kind]}: {text}"
    return found


def _missing(stands: reader.Block, planned: reader.Block | None) -> list[str]:
    has = _lines(planned or {})
    lined = any(reader.as_list((planned or {}).get(kind)) for kind in test_plan.LINES)
    scenarios = bool(reader.as_list((planned or {}).get("scenarios")))
    missing: list[str] = []
    for key in _lines(stands):
        loaded: object = json.loads(key)
        kind = reader.as_block(reader.as_value(loaded)).get("kind")
        freed = (kind == "reason" and lined) or (kind == "no_scenario" and scenarios)
        if key not in has and not freed:
            missing.append(key)
    return missing


def _paths(entry: reader.Block | None) -> set[str]:
    return set(test_plan.planned_paths({"criteria": [entry]})) if entry else set()


def _matched(record: reader.Block, condition: reader.Block | None) \
        -> list[tuple[reader.Block, reader.Block | None, bool]]:
    standing = reader.as_blocks(record.get("criteria"))
    criteria = reader.as_blocks((condition or {}).get("criteria"))
    free = list(criteria)
    exact: dict[int, reader.Block] = {}
    for at, one in enumerate(standing):
        for criterion in free:
            if test_plan._same(reader.as_text(one.get("text")),
                               reader.as_text(criterion.get("text"))):
                exact[at] = criterion
                free = [other for other in free if other is not criterion]
                break
    found: list[tuple[reader.Block, reader.Block | None, bool]] = []
    for at, one in enumerate(standing):
        if at in exact:
            found.append((one, exact[at], False))
            continue
        by_id = next((other for other in free if other.get("id") == one.get("id")), None)
        free = [other for other in free if other is not by_id]
        found.append((one, by_id, True))
    return found


def _planned_for(plan: reader.Block | None, criterion: reader.Block | None,
                 corrected: bool) -> reader.Block | None:
    entries = reader.as_blocks((plan or {}).get("criteria"))
    if criterion is None:
        return None
    text = reader.as_text(criterion.get("text"))
    exact = next((one for one in entries
                  if test_plan._same(reader.as_text(one.get("text")), text)), None)
    if exact is not None or not corrected:
        return exact
    return next((one for one in entries if one.get("id") == criterion.get("id")), None)


def plan_changes(record: reader.Block, plan: reader.Block | None,
                 condition: reader.Block | None) -> list[Change]:
    found: list[Change] = []
    for stands, criterion, corrected in _matched(record, condition):
        planned = _planned_for(plan, criterion, corrected)
        old, new = _lines(stands), _lines(planned or {})
        missing = _missing(stands, planned)
        if not missing and not corrected:
            continue
        was = _folded(reader.as_text(stands.get("text")))
        now = _folded(reader.as_text((criterion or {}).get("text")))
        subject = was if criterion is None else now
        if corrected:
            found.append(Change(
                PLAN, subject, [f"criterion: {was}", *old.values()],
                [f"criterion: {now}" if criterion else "the criterion is no longer on the item",
                 *new.values()],
                [was, *sorted(old), "->", now, *sorted(new)], corrected=True, stands=stands,
                criterion=criterion, planned=planned))
            continue
        added = [key for key in new if key not in old]
        found.append(Change(PLAN, subject, [old[key] for key in missing],
                            [new[key] for key in added],
                            [*sorted(missing), "->", *sorted(added)], stands=stands,
                            criterion=criterion, planned=planned))
    return found


def _split(old: bytes | None, new: bytes | None) -> tuple[list[str], list[str]]:
    if new is None:
        return (["the file as it was written"], ["the file is removed"])
    now = new.decode("utf-8", "replace").splitlines()
    if old is None:
        return (["what the file said was not kept, only its digest"], now)
    was = old.decode("utf-8", "replace").splitlines()
    removed: list[str] = []
    added: list[str] = []
    for line in list(difflib.unified_diff(was, now, n=0, lineterm=""))[2:]:
        if line.startswith("-"):
            removed.append(line[1:])
        elif line.startswith("+"):
            added.append(line[1:])
    if not removed and not added:
        return (["the same lines, with other line ends"], ["the same lines, with other line ends"])
    return (removed or ["nothing is taken out"], added or ["nothing is put in"])


def _entries(record: reader.Block) -> dict[str, reader.Block]:
    return {reader.as_text(one.get("path")): one for one in reader.as_blocks(record.get("files"))}


def _held_digest(entry: reader.Block) -> str | None:
    return reader.as_text(entry.get("digest")) or None


def file_changes(directory: str, root: str, record: reader.Block, files: Files, base: str | None,
                 suite: reader.Block, planned: set[str], notes: list[str]) -> list[Change]:
    found: list[Change] = []
    entries = _entries(record)
    at_base = CommitFiles(root, base) if base is not None else None

    def change(path: str, old: bytes | None, was: str | None, new: bytes | None) -> None:
        now = digest_of(new) if new is not None else None
        removed, added = _split(old, new) if was is not None \
            else (["no such file stands"], new.decode("utf-8", "replace").splitlines()
                  if new is not None else [])
        found.append(Change(SCENARIO, path, removed, added, [was or "", "->", now or ""],
                            old_digest=was, new_digest=now))

    for path, entry in sorted(entries.items()):
        new, was = files.read(path), _held_digest(entry)
        now = digest_of(new) if new is not None else None
        if now == was:
            continue
        since = reader.as_text(entry.get("base"))
        if at_base is not None and base and since and since != base:
            brought = at_base.read(path)
            if brought == new and CommitFiles(root, since).read(path) != brought:
                notes.append(f"{path} is as the base branch now has it, so this branch did not "
                             f"change it")
                continue
        change(path, _kept_text(directory, was) if was else None, was, new)
    if at_base is not None and base:
        moved = files.moved_from(base)
        for path in sorted({*test_plan.suite_files(root, base, suite), *planned}):
            if path in entries or path not in moved:
                continue
            old, new = at_base.read(path), files.read(path)
            if old is not None and old != new:
                change(path, old, digest_of(old), new)
    return found


def _repaired(record: reader.Block, change: Change) -> reader.Block | None:
    return next((one for one in reader.as_blocks(record.get("repairs"))
                 if one.get("path") == change.subject and one.get("old") == change.old_digest
                 and one.get("new") == change.new_digest), None)


def turned_down(record: reader.Block, ident: str) -> str | None:
    last = next((reader.as_text(one.get("as")) for one in
                 reversed(reader.as_blocks(record.get("answers"))) if one.get("change") == ident),
                None)
    return last if last in (KEPT, REJECTED) else None


def _undo(record: reader.Block, answer: reader.Block) -> None:
    after, before = reader.as_block(answer.get("after")), reader.as_block(answer.get("before"))
    criteria: list[reader.Value] = []
    placed = False
    was = before.get("criterion")
    now = reader.as_text(reader.as_block(after.get("criterion")).get("text"))
    for one in reader.as_blocks(record.get("criteria")):
        if was is not None and not placed and test_plan._same(reader.as_text(one.get("text")), now):
            criteria.append(was)
            placed = True
        else:
            criteria.append(one)
    if was is not None and not placed:
        criteria.append(was)
    record["criteria"] = criteria
    entries: dict[str, reader.Value] = {**_entries(record)}
    for path, entry in reader.as_block(before.get("files")).items():
        if entry is None:
            entries.pop(path, None)
        else:
            entries[path] = entry
    record["files"] = [*entries.values()]


def _on_the_item(tracker: corrections.Tracker, item: str) -> set[tuple[str, str]] | None:
    outcome = tracker.invoke("read_comments", item)
    if not outcome.performed and not outcome.failed:
        return None
    if not outcome.performed:
        raise Unreadable(f"the answers to changes of the test plan are recorded on item {item}, "
                         f"and its comments could not be read ({outcome.detail}), so whether they "
                         f"stand is unread ({CITATION})")
    held: set[tuple[str, str]] = set()
    listed = reader.as_block(reader.as_value(outcome.result)).get("comments")
    for one in reader.as_blocks(listed):
        body = reader.as_text(one.get("body"))
        change, answer = CHANGE_LINE.search(body), ANSWER_LINE.search(body)
        if body.startswith(MARKER) and not one.get("edited") and change and answer:
            held.add((str(change.group("change")), str(answer.group("answer"))))
    return held


def held_to_the_item(record: reader.Block, tracker: corrections.Tracker | None, item: str,
                     notes: list[str]) -> reader.Block:
    moving = [one for one in reader.as_blocks(record.get("answers")) if one.get("moves") is True]
    if not moving:
        return record
    if tracker is None:
        raise Unreadable(f"the answers recorded on item {item} were not read ({CITATION})")
    shown = _on_the_item(tracker, item)
    if shown is None:
        notes.append("the tracker holds no comments, so the person's answers are read from the "
                     "clone's own record alone")
        return record
    lost = [one for one in moving
            if (reader.as_text(one.get("change")), reader.as_text(one.get("as"))) not in shown]
    if not lost:
        return record
    settled = _copy(record)
    answers = reader.as_blocks(settled.get("answers"))
    first = next(at for at, one in enumerate(answers)
                 if any(one.get("change") == gone.get("change") and one.get("at") == gone.get("at")
                        for gone in lost))
    undone = [one for one in answers[first:] if one.get("moves") is True]
    for one in reversed(undone):
        _undo(settled, one)
    settled["answers"] = [one for one in answers if not any(one is gone for gone in undone)]
    notes.extend(f"the answer to change {reader.as_text(one.get('change'))} is not on item {item} "
                 f"as it was given, so it is not relied on, nor is any given after it"
                 for one in lost)
    return settled


def base_branch(root: str) -> str:
    import _git_refs as git_refs

    try:
        named = test_plan._git(root, "rev-parse", "--abbrev-ref", "HEAD").strip()
        base = git_refs.base_branch(root, "origin", named)[0]
    except git_refs.ClaimError as error:
        raise Unreadable(f"the branch this one was cut from is unread: {error}") from error
    if base == named:
        raise Unreadable(f"`{named}` is its own base here, so what it was cut from is not known "
                         f"and its scenarios cannot be compared: work on the branch the item's "
                         f"claim cut ({CITATION})")
    return base


def _first_record(directory: str, item: str, plan: reader.Block | None) -> reader.Block:
    record = empty(item)
    if plan is not None:
        record["criteria"] = [*reader.as_list(plan.get("criteria"))]
    earlier = test_plan._load(os.path.join(directory, "scenarios.json"))
    record["files"] = [{"path": one.get("path"), "digest": one.get("digest"), "base": None}
                       for one in reader.as_blocks((earlier or {}).get("files"))]
    return _copy(record)


def _text_lines(content: bytes) -> list[str]:
    return content.decode("utf-8", "replace").splitlines()


def _with_scenarios(directory: str, record: reader.Block, change: Change, files: Files,
                    at_base: CommitFiles | None, moved: list[Change]) -> None:
    held = _entries(record)
    stood, planned = _paths(change.stands), _paths(change.planned)
    others = {path for one in reader.as_blocks(record.get("criteria")) if one is not change.stands
              for path in _paths(one)}

    def branches_own(path: str) -> bool:
        return at_base is None or at_base.read(path) is None

    let_go = {path for path in stood - planned - others if path in held and branches_own(path)}
    taken_in = {path for path in (planned if change.corrected else planned - stood)
                if path not in held and branches_own(path)}
    for path in sorted(stood | planned if change.corrected else let_go | taken_in):
        content = files.read(path)
        change.files[path] = digest_of(content) if content is not None else None
        change.seed.append(f"{path} {change.files[path]}")
        if path in let_go:
            digest = _held_digest(held[path])
            text = _kept_text(directory, digest) if digest else None
            change.old.extend([f"{path}, as it stands:", *(
                _text_lines(text) if text is not None
                else ["what the file said was not kept, only its digest"])])
            change.new.append(f"{path} is no longer held to what it says")
        elif path in taken_in:
            change.new.extend([f"{path}, as it is now:", *_text_lines(content)]
                              if content is not None else [f"{path} is not written yet"])
        for one in moved:
            if one.subject == path and path not in let_go:
                change.old.extend([f"{path}, as it stands:", *one.old])
                change.new.extend([f"{path}, as it is now:", *one.new])


def reading(directory: str, root: str, item: str, suite: reader.Block, files: Files | None,
            branch: str | None = None, head: str = "HEAD",
            tracker: corrections.Tracker | None = None, answered: bool = True) -> Reading:
    notes: list[str] = []
    plan = test_plan._load(os.path.join(directory, test_plan.TESTS))
    condition = test_plan._load(os.path.join(directory, "condition.json"))
    kept = load(directory, item)
    if plan is None and kept is None:
        notes.append(f"no test plan is kept for {item}, so there is none to hold")
        return Reading(empty(item), [], [], notes, None, condition)
    record = kept or _first_record(directory, item, plan)
    if condition is None and reader.as_list(record.get("criteria")):
        raise Unreadable(f"no condition is kept for item {item}, so whether a criterion was "
                         f"corrected is unread ({CITATION})")
    if answered:
        record = held_to_the_item(record, tracker, item, notes)
    changes = plan_changes(record, plan, condition)
    repairs: list[reader.Block] = []
    if files is not None:
        planned = {path for one in [*reader.as_blocks(record.get("criteria")),
                                    *reader.as_blocks((plan or {}).get("criteria"))]
                   for path in _paths(one)}
        based = bool(planned) or test_plan.patterned(suite) or any(
            reader.as_text(one.get("base")) for one in reader.as_blocks(record.get("files")))
        base = test_plan._base_of(root, branch or base_branch(root), head) if based else None
        if suite.get("stated") is True and not test_plan.patterned(suite):
            notes.append("the project states no pattern for its scenario files, so those the "
                         "suite already had and the test plan does not name were not compared")
        moved = file_changes(directory, root, record, files, base, suite, planned, notes)
        at_base = CommitFiles(root, base) if base is not None else None
        for change in changes:
            _with_scenarios(directory, record, change, files, at_base, moved)
        taken = {path for change in changes for path in change.files}
        for change in moved:
            if change.subject in taken:
                continue
            repair = _repaired(record, change)
            if repair is not None and turned_down(record, change.ident) is None:
                repairs.append({**change.shown(), "why": repair.get("why")})
            else:
                changes.append(change)
    return Reading(record, changes, repairs, notes, plan, condition)


def report(item: str, read: Reading) -> reader.Block:
    waiting: list[reader.Value] = []
    for change in read.waiting:
        said = change.shown()
        said["answered"] = turned_down(read.record, change.ident)
        waiting.append(said)
    repairs: list[reader.Value] = [*read.repairs]
    notes: list[reader.Value] = [*read.notes]
    return {"item": item, "holds": not waiting, "waiting": waiting, "repairs": repairs,
            "notes": notes}


def differences(one: reader.Block) -> list[str]:
    return [*(f"  - {line}" for line in reader.as_texts(one.get("old"))),
            *(f"  + {line}" for line in reader.as_texts(one.get("new")))]


def refusal(said: reader.Block) -> str:
    parts: list[str] = []
    for one in reader.as_blocks(said.get("waiting")):
        name = f"the scenario file {one.get('subject')}" if one.get("kind") == SCENARIO \
            else f"the test plan's lines for {reader.as_text(one.get('subject'))!r}"
        parts.append("\n".join([
            f"{name} ({'the criterion was corrected' if one.get('corrected') else 'changed'}, "
            f"change {one.get('id')}):", *differences(one)]))
    return "\n".join(parts)


def freeze(directory: str, item: str, old: reader.Block | None,
           new: reader.Block | None) -> reader.Block:
    record = load(directory, item)
    if record is None:
        record = _first_record(directory, item, old if old is not None else new)
    condition = test_plan._load(os.path.join(directory, "condition.json"))
    if new is not None and condition is not None:
        criteria: list[reader.Value] = []
        seen: list[reader.Block] = []
        for stands, criterion, corrected in _matched(record, condition):
            planned = _planned_for(new, criterion, corrected)
            if criterion is not None:
                seen.append(criterion)
            if corrected or planned is None or _missing(stands, planned):
                criteria.append(stands)
            else:
                criteria.append(planned)
        for criterion in reader.as_blocks(condition.get("criteria")):
            planned = _planned_for(new, criterion, False)
            if planned is not None and not any(criterion is one for one in seen):
                criteria.append(planned)
        record["criteria"] = criteria
        record = _copy(record)
    save(directory, record)
    return record


def _with_file(directory: str, record: reader.Block, path: str, content: bytes | None,
               base: str | None) -> None:
    entries: dict[str, reader.Value] = {**_entries(record)}
    entries[path] = {"path": path, "base": base,
                     "digest": _keep_text(directory, content) if content is not None else None}
    record["files"] = [*entries.values()]


def _base_for(root: str, suite: reader.Block, branch: str | None) -> str | None:
    if suite.get("stated") is not True:
        return None
    return test_plan._base_of(root, branch or base_branch(root))


def hold_recording(directory: str, root: str, item: str, suite: reader.Block, branch: str,
                   tracker: corrections.Tracker | None) -> Reading:
    read = reading(directory, root, item, suite, TreeFiles(root), branch, tracker=tracker)
    waiting = [one for one in read.waiting if one.kind == SCENARIO or one.corrected]
    if waiting:
        said = report(item, Reading(read.record, waiting, [], [], read.plan, read.condition))
        raise FrozenError(f"a scenario that stands was changed with neither the person's go nor a "
                          f"stated repair, so nothing is recorded over it ({CITATION}):\n"
                          f"{refusal(said)}")
    return read


def record_texts(directory: str, root: str, read: Reading, suite: reader.Block,
                 branch: str) -> None:
    files, base = TreeFiles(root), _base_for(root, suite, branch)
    at_base = CommitFiles(root, base) if base is not None else None
    held = _entries(read.record)
    for path in test_plan.planned_paths(read.plan or {}):
        content = files.read(path)
        if content is None or (path not in held and at_base is not None
                               and at_base.read(path) is not None):
            continue
        entry = held.get(path)
        if entry is None or (_held_digest(entry) == digest_of(content)):
            _with_file(directory, read.record, path, content, base)
    save(directory, read.record)


def _find(read: Reading, ident: str) -> Change:
    change = next((one for one in read.waiting if one.ident == ident), None)
    if change is None:
        raise FrozenError(f"no change {ident!r} waits for an answer. Either nothing waits, or the "
                          f"text moved since the question was put, which makes it another change: "
                          f"run `research.py changed` again ({CITATION}).")
    if read.plan is None:
        raise FrozenError(f"no test plan is kept now, so there is no proposed text to put: keep "
                          f"one first ({CITATION}).")
    if test_plan.differs(read.condition or {}, read.plan):
        raise FrozenError(f"the kept test plan does not state the item's criteria as they are now, "
                          f"so what is proposed for them is not written yet: keep the plan again "
                          f"first ({CITATION}).")
    return change


def _wrapped(line: str) -> list[str]:
    return textwrap.wrap(line, 100, subsequent_indent="    ") if len(line) > 100 else [line]


def _fenced(lines: list[str]) -> list[str]:
    text = "\n".join(part for line in lines for part in _wrapped(line)).replace("```", "'''")
    return ["```", text, "```"]


def ask(read: Reading, ident: str, why: str) -> reader.Block:
    import try_it

    change = _find(read, ident)
    turned = turned_down(read.record, ident)
    if turned:
        raise FrozenError(f"the person already answered this very change with `{turned}`, so it is "
                          f"not put again: propose another text, or put back what stands "
                          f"({CITATION}).")
    if not why.strip():
        raise FrozenError(f"the question says why the change is needed, and no reason is given "
                          f"({CITATION}).")
    what = "One criterion of the item was corrected, so what shows it works is put to you again." \
        if change.corrected else "A line of the kept test plan would change." \
        if change.kind == PLAN else "A scenario already written would change."
    subject = f"`{change.subject}`" if change.kind == SCENARIO else ""

    texts = "\n".join(["What stands:", *_fenced(change.old), "", "What is proposed:",
                       *_fenced(change.new)])

    def said(shown: str) -> str:
        return "\n".join([
            what, *([f"File: {subject}"] if subject else [f"Criterion: `{_plain(change.subject)}`"]),
            f"Why: {why.strip()}", "", shown, "", ASK])

    question = try_it.whole_or(said(texts), said(TEXTS_BEFORE), try_it.DIALOG_CHARS)
    over = try_it.dialog_length(question) - try_it.DIALOG_CHARS
    if over > 0:
        raise FrozenError(f"the reason and what the change is about are too long for the question "
                          f"together, by {over} characters: state whichever is long more shortly "
                          f"({CITATION}).")
    options: list[reader.Value] = [{"label": label, "description": about}
                                   for label, about in OPTIONS]
    questions: list[reader.Value] = [{"question": question, "header": HEADER, "options": options,
                                      "multiSelect": False}]
    answers: reader.Block = {label: chosen for (label, _), chosen in zip(OPTIONS, ANSWERS)}
    answer: reader.Block = {"change": ident, "question": {"questions": questions},
                            "answers": answers}
    if question != said(texts):
        answer["message"] = texts
    return answer


def _plain(text: str) -> str:
    return _folded(text.replace("`", "'"))


def _withheld(lines: list[str]) -> list[str]:
    import boundary

    kept = ["…" if boundary.credentials(line) else line for line in lines[:COMMENT_LINES]]
    if boundary.credentials("\n".join(kept)):
        kept = ["…"]
    if len(lines) > COMMENT_LINES:
        kept.append(f"… and {len(lines) - COMMENT_LINES} lines more, by the digest above")
    return kept


def _block_of(lines: list[str]) -> str:
    text = "\n".join(_withheld(lines))
    runs: list[str] = re.findall(r"`+", text)
    fence = "`" * max(3, max((len(run) for run in runs), default=0) + 1)
    return f"{fence}\n{text}\n{fence}"


def comment(change: Change, chosen: str, given: str, by: str, at: str,
            configuration: reader.Config | None = None) -> str:
    from adapters import _policy

    replaced = False

    def part(rendered: str, whole: str, also: str = "") -> str:
        nonlocal replaced
        if configuration is None or not any(_policy.barred(text, configuration)
                                            for text in (rendered, also) if text):
            return rendered
        replaced = True
        return f"not shown here, sha256 {digest_of(whole.encode('utf-8', 'surrogateescape'))}"

    lines = [MARKER, f"**A change to what was going to be tested was put to a person** "
                     f"(schema {CITATION}).", "",
             f"- change: {change.ident}", f"- answer: {chosen}",
             f"- given: {part(json.dumps(given, ensure_ascii=False), given, given)}",
             f"- by: {part(' '.join(by.split()), by)}", f"- at: {at}",
             f"- about: {change.kind} {part(f'`{_plain(change.subject)}`', change.subject)}"]
    if change.kind == SCENARIO:
        lines.append(f"- digests: {change.old_digest or 'none'} to {change.new_digest or 'none'}")
    lines += ["", "What stood:", "", part(_block_of(change.old), "\n".join(change.old)), "",
              "What was proposed:", "", part(_block_of(change.new), "\n".join(change.new))]
    return "\n".join([*lines, *(["", ELSEWHERE] if replaced else [])])


def _moved(directory: str, root: str, read: Reading, change: Change, chosen: str,
           base: str | None) -> tuple[reader.Block, reader.Block]:
    record, files = read.record, TreeFiles(root)
    held = _entries(record)
    before: reader.Block = {"criterion": None, "files": {}}
    after: reader.Block = {"criterion": None}
    touched: dict[str, reader.Value] = {}

    def put(path: str, content: bytes | None) -> None:
        entry = held.get(path)
        touched[path] = _copy(entry) if entry is not None else None
        _with_file(directory, record, path, content, base)

    if change.kind == SCENARIO:
        put(change.subject, files.read(change.subject))
        return {**before, "files": touched}, after
    stands, planned = change.stands or {}, change.planned
    stood: reader.Block | None = None
    if change.criterion is not None:
        lines = planned if chosen == APPROVED else stands
        stood = {**(lines or {}), "id": change.criterion.get("id"),
                 "text": change.criterion.get("text")}
    criteria: list[reader.Value] = []
    for one in reader.as_blocks(record.get("criteria")):
        if one is not stands:
            criteria.append(one)
        elif stood is not None:
            criteria.append(stood)
    record["criteria"] = criteria
    if chosen == APPROVED:
        at_base = CommitFiles(root, base) if base is not None else None
        for path, digest in change.files.items():
            if path in _paths(planned):
                content = files.read(path)
                if (digest_of(content) if content is not None else None) == digest \
                        and (content is not None or path in held):
                    put(path, content)
        named = {path for one in reader.as_blocks(record.get("criteria")) for path in _paths(one)}
        for path in sorted(_paths(stands) - named):
            if path in held and (at_base is None or at_base.read(path) is None):
                touched[path] = _copy(held[path])
                record["files"] = [one for one in reader.as_list(record.get("files"))
                                   if reader.as_block(one).get("path") != path]
    return {"criterion": stands, "files": touched}, {"criterion": stood}


def _put_back(directory: str, read: Reading, change: Change) -> reader.Block:
    if change.kind == SCENARIO:
        held = change.old_digest is not None \
            and _kept_text(directory, change.old_digest) is not None
        return {"put_back": change.subject,
                "from": text_path(directory, change.old_digest or "") if held else None}
    if change.criterion is None or read.plan is None:
        return {"put_back": "the criterion, in the item and in the kept condition"}
    criteria: list[reader.Value] = []
    for one in reader.as_blocks(read.plan.get("criteria")):
        if one is change.planned or one.get("id") == change.criterion.get("id"):
            criteria.append({**(change.stands or {}), "id": change.criterion.get("id"),
                             "text": change.criterion.get("text")})
        else:
            criteria.append(one)
    plan: reader.Block = {**read.plan, "criteria": criteria}
    _replace(os.path.join(directory, test_plan.TESTS),
             json.dumps(plan, indent=2, ensure_ascii=False).encode("utf-8"))
    return {"put_back": "the kept test plan's lines for the criterion, done"}


def answer(directory: str, root: str, item: str, read: Reading, suite: reader.Block,
           tracker: corrections.Tracker, ident: str, chosen: str, given: str, by: str,
           branch: str | None = None, now: str | None = None,
           configuration: reader.Config | None = None) -> reader.Block:
    import approach
    import boundary
    import corrections

    if chosen not in ANSWERS:
        raise FrozenError(f"the answer {chosen!r} is none of {', '.join(ANSWERS)} ({CITATION}).")
    if not given.strip() or not by.strip():
        raise FrozenError(f"an answer states the person's words and who gave it, and one of the "
                          f"two is empty. Nothing was recorded ({CITATION}).")
    route = approach.names_the_route(by)
    if route:
        raise FrozenError(
            f"the answer is recorded as given by {by!r}, and `{route}` names the route rather than "
            f"a person. Nothing was recorded: a run that cannot reach a person stops at the "
            f"question ({CITATION}).")
    change = _find(read, ident)
    at = now or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    if boundary.credentials(comment(change, chosen, given, by, at)):
        raise FrozenError(f"the answer carries what reads as a credential, so nothing was recorded "
                          f"(§ 14; {CITATION}).")
    note = comment(change, chosen, given, by, at, configuration)
    old = [_kept_or_base(directory, root, change, suite, branch)] if change.kind == SCENARIO else []
    if _on_the_item(tracker, item) is None:
        noted, why = True, "the tracker holds no comments: kept in the clone's own record alone"
    else:
        noted, why = corrections._noted(tracker, item, note)
        try:
            shown = _on_the_item(tracker, item) if noted else None
        except Unreadable as error:
            raise FrozenError(f"the answer was sent to item {item} and could not be read back, so "
                              f"nothing was recorded and the change still waits: record it again "
                              f"({error})") from error
        noted = shown is not None and (ident, chosen) in shown
    if not noted:
        raise FrozenError(f"the answer did not land on item {item} ({why}), so the change still "
                          f"waits ({CITATION}).")
    for content in old:
        if content is not None:
            _keep_text(directory, content)
    moves = chosen == APPROVED or (chosen == KEPT and change.corrected
                                   and change.criterion is not None)
    entry: reader.Block = {**change.shown(), "change": ident, "as": chosen, "given": given,
                           "by": by, "at": at, "moves": moves, "old_digest": change.old_digest,
                           "new_digest": change.new_digest}
    said: reader.Block = {"item": item, "answered": ident, "as": chosen, "comment": why}
    put_back = _put_back(directory, read, change) if chosen == KEPT else {}
    if moves:
        base = _base_for(root, suite, branch)
        before, after = _moved(directory, root, read, change, chosen, base)
        entry["before"], entry["after"] = before, after
    read.record["answers"] = [*reader.as_list(read.record.get("answers")), entry]
    save(directory, _copy(read.record))
    return {**said, **put_back}


def _kept_or_base(directory: str, root: str, change: Change, suite: reader.Block,
                  branch: str | None) -> bytes | None:
    if change.old_digest is None:
        return None
    held = _kept_text(directory, change.old_digest)
    if held is not None:
        return held
    base = _base_for(root, suite, branch)
    content = CommitFiles(root, base).read(change.subject) if base is not None else None
    return content if content is not None and digest_of(content) == change.old_digest else None


def repair(directory: str, root: str, item: str, read: Reading, path: str,
           why: str, now: str | None = None) -> reader.Block:
    if not why.strip():
        raise FrozenError(f"a repair says what was repaired, and nothing is given ({CITATION}).")
    wanted = os.path.normpath(path)
    if any(one.corrected and wanted in one.files for one in read.waiting):
        raise FrozenError(f"the criterion {path} shows was corrected, so the file is put to the "
                          f"person with it and no repair is stated for it ({CITATION}).")
    change = next((one for one in read.waiting
                   if one.kind == SCENARIO and one.subject == wanted), None)
    if change is None:
        raise FrozenError(f"no scenario file {path} waits with a change, and a line of the test "
                          f"plan is never a repair ({CITATION}).")
    if change.new_digest is None or change.old_digest is None:
        raise FrozenError(f"{path} was removed or put back, which is a change for the person and "
                          f"no repair ({CITATION}).")
    turned = turned_down(read.record, change.ident)
    if turned:
        raise FrozenError(f"the person answered this very change with `{turned}`, so it is no "
                          f"repair ({CITATION}).")
    content = TreeFiles(root).read(wanted)
    if content is None or digest_of(content) != change.new_digest:
        raise Unreadable(f"{path} moved while the repair was being stated: run it again")
    _keep_text(directory, content)
    at = now or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    stated: reader.Block = {"path": wanted, "old": change.old_digest, "new": change.new_digest,
                            "why": why.strip(), "at": at}
    read.record["repairs"] = [*reader.as_list(read.record.get("repairs")), stated]
    save(directory, _copy(read.record))
    return {"item": item, "repair": wanted, **change.shown(), "why": why.strip()}
