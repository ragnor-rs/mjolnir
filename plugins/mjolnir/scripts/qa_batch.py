#!/usr/bin/env python3
"""Say when landed work closes a batch, build its QA checklist, and record the person's verdict.

The rule is `plugins/mjolnir/config/schema.md § 58`, which states it and the
argument behind it. Neither is restated here.

⛔ **This module never gives a verdict and never judges an item.** What it holds
is the part a carrier can: which landed items carry no verdict yet, whether they
close a batch by what the project states, the checklist read off each item and
its change, that a verdict names a person and covers the batch whole, and that a
failed item is stepped back or answered by a filed item. Everything it knows about
a batch it reads from the repository and the tracker each time, so it keeps no
record of its own.

Usage:
    qa_batch.py decide [--root R] [--grouping-done V]
                                    whether a batch is closed and its QA is owed
    qa_batch.py checklist [--root R] [--evidence N=FILE]... [--grouping-qa FILE]
                                    the ask: every item of the batch with its criteria,
                                    what its change's evidence shows and what is left to try
    qa_batch.py asked --batch B [--root R]
                                    mark the batch as asked, on its newest item
    qa_batch.py form                the verdict file's format and fields
    qa_batch.py record --file F [--root R]
                                    hold a verdict file to § 58 and write it onto each item
    qa_batch.py follow --item N (--step-back | --reopened | --filed M) [--root R]
                                    step a failed item back, record that the person reopened
                                    it, or name the item filed for it
    qa_batch.py --self-test         plant each refused shape and assert the refusal

Exit status: 0 the answer was produced (for `decide`: a batch closed and its ask
is owed now), 1 a verdict, a follow-up or a batch was refused, 2 the
configuration, the repository, a file or the tracker could not be read, 3 the
project asks for no batch QA, 4 `decide` found no closed batch, 5 `decide` found
a closed batch already asked and waiting on the person.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from typing import Protocol

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import _git_refs as git_refs  # noqa: E402 -- § 10's derivation of the integration branch, not a second one
import config as reader  # noqa: E402 -- the one reader, never a second parser
import item_sections  # noqa: E402 -- which heading carries the acceptance condition (§ 4.4)
import title_form  # noqa: E402 -- the references a title opens with (§ 2)

CITATION = "§ 58"
KEY = reader.QA_BATCH_KEY
ON_CLOSE = reader.QA_BATCH_ON_CLOSE
TRIGGER = "qa_rejected"
# The edge a landed item's found work is reopened on (§ Nothing is deferred), which a failed verdict
# is too: a project ruling it alone has already said a landed item goes back rather than being
# answered by a new one.
REOPEN_TRIGGER = "work_added_under_a_finished_item"
REMOTE = "origin"
PASSED, FAILED, NOT_CHECKED = "passed", "failed", "not_checked"
VERDICTS = (PASSED, FAILED, NOT_CHECKED)
STEP_BACK, FILE, RECORD = "step_back", "file", "record"
STEPPED_BACK, REOPENED, FILED = "stepped_back", "reopened", "filed"
CLOSED, OPEN, PENDING, EMPTY = "closed", "open", "pending", "empty"
EXITS = {CLOSED: 0, OPEN: 4, EMPTY: 4, PENDING: 5}
FIELD, RECORD = "\x1f", "\x1e"
EVIDENCE = "evidence"
LEDGER_COLUMN = "reading"
PASSING = "passing"
PROBE = "987654321"

# The three comments this carrier writes. The first line is what a read keys on,
# so a comment anybody writes about a batch in prose is never read as a record.
VERDICT_MARK = "<!-- mjolnir:qa-batch-verdict -->"
ASK_MARK = "<!-- mjolnir:qa-batch-ask -->"
FOLLOW_MARK = "<!-- mjolnir:qa-batch-follow-up -->"
LINE = re.compile(r"^- (?P<key>[a-z_]+): (?P<value>.*?)\s*$", re.MULTILINE)

FORM: reader.Block = {
    "batch": "the batch the verdicts are for, as `checklist` named it",
    "by": "the person who gave the verdicts",
    "verdicts": "a list, one entry per item of the batch, every item and no other",
}
VERDICT_FORM: reader.Block = {
    "item": "the item, by identifier",
    "verdict": " | ".join(VERDICTS),
    "words": "what the person said about this item, in their own words",
}


class BatchError(Exception):
    """A batch, a verdict or a follow-up § 58 refuses, named so the role can fix it."""


class NotAsked(BatchError):
    """The project asks for no batch QA, which every subcommand answers with exit 3."""


class Unreadable(Exception):
    """The repository or the tracker could not be read: never an empty batch (§ 2)."""


class Answered(Protocol):
    """What a tracker's operation came back with, as this module reads it."""

    @property
    def performed(self) -> bool: ...

    @property
    def result(self) -> object: ...

    @property
    def detail(self) -> str: ...


class Tracker(Protocol):
    """The one door this module asks a tracker through: the port, or the suite's double."""

    def invoke(self, operation: str, *args: str) -> Answered: ...

    def revert_to(self, trigger: str, *args: object) -> Answered: ...

    def standing(self, role: str, item: reader.Value) -> reader.Block: ...


# --- what the project states ------------------------------------------------


def _count(resolved: reader.Config, path: str) -> int | None:
    value = resolved.get(path)
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def settings(resolved: reader.Config) -> reader.Block:
    """Whether a batch is asked about, and what closes one."""
    asked = resolved.get(reader.QA_BATCH_ASKED) or reader.QA_BATCH_NEVER
    return {
        "asked": asked,
        "runs": asked == ON_CLOSE,
        "since": resolved.get(reader.QA_BATCH_SINCE),
        "alone_labels": [*reader.as_texts(resolved.get(reader.QA_BATCH_ALONE_LABELS) or [])],
        "alone_lines": _count(resolved, reader.QA_BATCH_ALONE_LINES),
        "bound_items": _count(resolved, reader.QA_BATCH_BOUND_ITEMS),
        "bound_lines": _count(resolved, reader.QA_BATCH_BOUND_LINES),
    }


def _must_run(stated: reader.Block) -> None:
    if not stated["runs"]:
        raise NotAsked(
            f"`{reader.QA_BATCH_ASKED}` is `{stated['asked']}`, so no batch is formed, nobody is "
            f"asked for QA and no reply mentions one ({CITATION})."
        )


# --- what landed ------------------------------------------------------------


def _git(root: str, *args: str) -> str:
    done = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, check=False)
    if done.returncode != 0:
        raise Unreadable(
            f"`git {' '.join(args)}` failed in `{root}`: {done.stderr.strip() or done.returncode}"
        )
    return done.stdout


def _size(root: str, parent: str | None, commit: str) -> tuple[int, list[str]]:
    """Lines added plus lines deleted by one landed change, and the files git counts no lines of."""
    against = parent or _git(root, "hash-object", "-t", "tree", os.devnull).strip()
    lines, uncounted = 0, []
    for row in _git(root, "diff", "--numstat", against, commit).splitlines():
        added, deleted, path = (row.split("\t", 2) + ["", ""])[:3]
        if added.isdecimal() and deleted.isdecimal():
            lines += int(added) + int(deleted)
        else:
            uncounted.append(path)
    return lines, uncounted


def landings(resolved: reader.Config, root: str, since: str,
             pattern: re.Pattern[str] | None) -> reader.Block:
    """Every change the integration branch took after `since`, newest first, and what was read.

    ⚠️ The remote's copy of the branch where there is one, and ⛔ nothing is fetched: the ref read
    and the commit it stood at are reported, so a clone that was not fetched reads as what it is.
    """
    try:
        branch = git_refs.integration_branch(root, REMOTE, timeout=30)
    except git_refs.ClaimError as error:
        raise Unreadable(str(error)) from error
    remote_ref = f"refs/remotes/{REMOTE}/{branch}"
    known = subprocess.run(["git", "-C", root, "rev-parse", "--verify", "-q", remote_ref],
                           capture_output=True, text=True, check=False).returncode == 0
    ref = remote_ref if known else branch
    start = subprocess.run(["git", "-C", root, "rev-parse", "--verify", "-q", f"{since}^{{commit}}"],
                           capture_output=True, text=True, check=False)
    if start.returncode != 0:
        raise Unreadable(
            f"`{reader.QA_BATCH_SINCE}` is {since!r}, which names no commit in `{root}`. Landings "
            f"are counted from it, so nothing was read ({CITATION})."
        )
    if subprocess.run(["git", "-C", root, "merge-base", "--is-ancestor", start.stdout.strip(), ref],
                      capture_output=True, text=True, check=False).returncode != 0:
        raise Unreadable(
            f"`{reader.QA_BATCH_SINCE}` is {since!r}, which is not on `{ref}`, so no landing is "
            f"after it ({CITATION})."
        )
    try:
        titled = resolved.pull_request_title()
    except reader.ConfigError as error:
        raise Unreadable(str(error)) from error
    if pattern is None and titled is None:
        raise Unreadable(
            "which item a landed change names could not be read: the tracker composes no closing "
            "reference and the project states no title form (§ 2), so no landed message can be "
            f"read for its item. ⛔ That is not an empty batch ({CITATION})."
        )
    method = resolved.get("host.landing.method")
    log = _git(root, "log", "--first-parent", f"--format=%H{FIELD}%P{FIELD}%s{FIELD}%B{RECORD}",
               f"{start.stdout.strip()}..{ref}")
    changes: list[reader.Value] = []
    for record in log.split(RECORD):
        if not record.strip("\n"):
            continue
        commit, parents_field, subject, message = record.strip("\n").split(FIELD, 3)
        parents = parents_field.split()
        read = message
        if method == "merge_commit" and len(parents) > 1:
            read += "\n" + _git(root, "log", "--format=%B", f"{parents[0]}..{commit}")
        found: set[int] | None = None
        if pattern is not None:
            found = {int(match.group("item")) for match in pattern.finditer(read)}
        if titled is not None:
            found = (found or set()) | {
                int(number) for line in read.splitlines()
                for number in title_form.items_in(resolved, line.strip()) or ()}
        lines, uncounted = _size(root, parents[0] if parents else None, commit)
        changes.append({
            "commit": commit, "subject": subject, "changed_lines": lines, "uncounted": [*uncounted],
            # ⛔ None is unread and [] is a change naming no item: two answers, never one.
            "items": None if found is None else [str(number) for number in sorted(found)],
        })
    return {"ref": ref, "at": _git(root, "rev-parse", ref).strip(), "remote_copy": known,
            "since": since, "changes": changes}


# --- what the tracker holds about each landed item --------------------------


def _fields(body: str) -> dict[str, str]:
    found: dict[str, str] = {}
    for match in LINE.finditer(body):
        # ⛔ The first line of a key is the record's: a later one is text somebody's value carried.
        found.setdefault(match.group("key"), match.group("value"))
    return found


def _listed(value: str | None) -> list[str]:
    return [one.strip() for one in (value or "").split(",") if one.strip()]


class Items:
    """Each landed item's own facts and this carrier's comments on it, read once per run."""

    def __init__(self, tracker: Tracker) -> None:
        self.tracker = tracker
        self.items: dict[str, reader.Block] = {}
        self.marks: dict[str, list[reader.Block]] = {}

    def item(self, number: str) -> reader.Block:
        if number not in self.items:
            outcome = self.tracker.invoke("read_item", number)
            if not outcome.performed:
                raise Unreadable(
                    f"item {number} could not be read ({outcome.detail}), so whether it awaits a "
                    f"verdict is unanswered ({CITATION})."
                )
            self.items[number] = reader.as_block(reader.as_value(outcome.result or {}))
        return self.items[number]

    def labels(self, number: str) -> list[str]:
        held: list[str] = []
        for label in reader.as_list(self.item(number).get("labels") or []):
            name = label.get("name") if isinstance(label, dict) else label
            if isinstance(name, str):
                held.append(name)
        return held

    def comments(self, number: str) -> list[reader.Block]:
        """This carrier's comments on the item, oldest first, each with its fields parsed."""
        if number not in self.marks:
            outcome = self.tracker.invoke("read_comments", number)
            if not outcome.performed:
                raise Unreadable(
                    f"the comments of item {number} could not be read ({outcome.detail}). ⛔ An "
                    f"unread verdict is not an absent one, so no batch is formed ({CITATION})."
                )
            answered = reader.as_block(reader.as_value(outcome.result or {}))
            mine: list[reader.Block] = []
            for entry in reader.as_blocks(answered.get("comments") or []):
                body = reader.as_text(entry.get("body") or "")
                mark = next((m for m in (VERDICT_MARK, ASK_MARK, FOLLOW_MARK)
                             if body.startswith(m)), None)
                if mark is None:
                    continue
                if entry.get("edited"):
                    raise Unreadable(
                        f"a batch QA record on item {number} was edited after it was written, so "
                        f"what it says is not what was recorded. ⛔ It is not read ({CITATION})."
                    )
                fields: reader.Block = {**_fields(body)}
                mine.append({"mark": mark, "fields": fields, "created": entry.get("created")})
            self.marks[number] = mine
        return self.marks[number]

    def forget(self, number: str) -> None:
        self.marks.pop(number, None)

    def _of(self, number: str, mark: str, commit: str) -> reader.Block | None:
        """The latest comment of one kind naming this landing of the item."""
        found: reader.Block | None = None
        for entry in self.comments(number):
            fields = reader.as_block(entry["fields"])
            named = _listed(reader.as_text(fields.get("changes") or ""))
            if entry["mark"] == mark and commit in named:
                found = fields
        return found

    def verdict(self, number: str, commit: str) -> reader.Block | None:
        return self._of(number, VERDICT_MARK, commit)

    def follow_up(self, number: str, commit: str) -> reader.Block | None:
        return self._of(number, FOLLOW_MARK, commit)

    def asked(self, number: str) -> list[str]:
        """Every batch an ask was marked for on this item."""
        return [reader.as_text(reader.as_block(entry["fields"]).get("batch") or "")
                for entry in self.comments(number) if entry["mark"] == ASK_MARK]


# --- the batch --------------------------------------------------------------


def reference_pattern(tracker: Tracker) -> re.Pattern[str] | None:
    """What a landed message naming an item looks like, composed by the tracker's own port.

    ⛔ None where the port composes no reference, which a landing's items then read as unread
    rather than as none.
    """
    outcome = tracker.invoke("link_for_close", PROBE)
    text = outcome.result if outcome.performed else None
    if not isinstance(text, str) or text.count(PROBE) != 1:
        return None
    before, after = text.split(PROBE)
    return re.compile(
        r"(?<![\w])" + re.escape(before) + r"(?P<item>[0-9]+)" + re.escape(after) + r"(?![\w])",
        re.IGNORECASE,
    )


def batch_id(changes: list[reader.Block]) -> str:
    """A batch is named by the item-naming landings it runs between, oldest then newest."""
    return (f"{reader.as_text(changes[-1]['commit'])[:12]}.."
            f"{reader.as_text(changes[0]['commit'])[:12]}")


def _ruled(resolved: reader.Config) -> str | None:
    """The reverse edge a failed item is stepped back on: the first of the two the project rules."""
    ruled = {reader.as_text(entry.get("trigger") or "")
             for entry in reader.as_blocks(resolved.get("reversals") or [])}
    return next((one for one in (TRIGGER, REOPEN_TRIGGER) if one in ruled), None)


def read_batch(resolved: reader.Config, tracker: Tracker, root: str,
               grouping_done: str | None = None, items: Items | None = None) -> reader.Block:
    """The landed changes that carry no verdict, whether they close a batch, and what is owed.

    ⛔ Read newest first, through the newest batch that carries a verdict and no further. That
    batch is read to its oldest landing, so a landing in it with no verdict (a write that failed
    part-way) is reported as owed its record. `record` refuses a new batch while anything is
    owed, which is what makes every older batch settled without being read.
    """
    stated = settings(resolved)
    _must_run(stated)
    held = items or Items(tracker)
    pattern = reference_pattern(tracker)
    landed = landings(resolved, root, reader.as_text(stated["since"]), pattern)
    open_changes: list[reader.Block] = []
    entries: list[reader.Block] = []
    last: list[reader.Block] = []
    last_batch: str | None = None
    oldest_of_last = ""
    for change in reader.as_blocks(landed["changes"]):
        commit = reader.as_text(change["commit"])
        named = change.get("items")
        numbers = reader.as_texts(named) if isinstance(named, list) else []
        verdicts = {number: held.verdict(number, commit) for number in numbers}
        answered = [number for number in numbers if verdicts[number] is not None]
        if last_batch is None and not answered:
            open_changes.append(change)
            entries += [{"item": number, "commit": commit} for number in numbers]
            continue
        if last_batch is None:
            last_batch = reader.as_text(reader.as_block(verdicts[answered[0]]).get("batch") or "")
            oldest_of_last = last_batch.partition("..")[0]
            if ".." not in last_batch or not oldest_of_last:
                raise Unreadable(
                    f"the verdict on item {answered[0]} names the batch {last_batch!r}, which is "
                    f"no batch name, so where that batch ends is unread ({CITATION})."
                )
        for number in numbers:
            verdict = verdicts[number]
            if verdict is None:
                last.append({"item": number, "commit": commit, "verdict": None})
            elif verdict.get("batch") == last_batch:
                last.append({"item": number, "commit": commit, "verdict": verdict.get("verdict")})
        if commit.startswith(oldest_of_last):
            break
    owed: list[reader.Value] = []

    def owe(number: str, what: str) -> None:
        if not any(reader.as_block(one).get("item") == number for one in owed):
            owed.append({"item": number, "batch": last_batch, "owes": what})

    for entry in last:
        number, commit = reader.as_text(entry["item"]), reader.as_text(entry["commit"])
        if entry["verdict"] is None:
            owe(number, RECORD)
        elif entry["verdict"] == FAILED and held.follow_up(number, commit) is None:
            owe(number, STEP_BACK if _ruled(resolved) else FILE)
    rows: list[reader.Value] = []
    closed_by: list[reader.Value] = []
    alone_labels = reader.as_texts(stated["alone_labels"])
    alone_lines = stated["alone_lines"]
    sizes = {reader.as_text(change["commit"]): change for change in open_changes}
    for entry in entries:
        number, commit = reader.as_text(entry["item"]), reader.as_text(entry["commit"])
        change = sizes[commit]
        lines = change["changed_lines"]
        labels = held.labels(number)
        why: str | None = None
        carried = [label for label in labels if label in alone_labels]
        if carried:
            why = f"item {number} carries `{carried[0]}`, which closes a batch on its own"
        elif isinstance(alone_lines, int) and isinstance(lines, int) and lines >= alone_lines:
            why = (f"item {number}'s change is {lines} changed line(s), at or over the "
                   f"{alone_lines} that close a batch on their own")
        if why:
            closed_by.append(why)
        rows.append({"item": number, "title": held.item(number).get("title"), "commit": commit,
                     "changed_lines": lines, "uncounted": change["uncounted"], "labels": [*labels],
                     "closes_alone": why})
    distinct = sorted({reader.as_text(reader.as_block(row)["item"]) for row in rows}, key=int)
    total = sum(lines for change in open_changes
                if isinstance(lines := change["changed_lines"], int))
    bound_items, bound_lines = stated["bound_items"], stated["bound_lines"]
    if isinstance(bound_items, int) and len(distinct) >= bound_items:
        closed_by.append(f"{len(distinct)} item(s) landed, at or over the bound of {bound_items}")
    if isinstance(bound_lines, int) and total >= bound_lines:
        closed_by.append(f"{total} changed line(s) landed, at or over the bound of {bound_lines}")
    if grouping_done:
        closed_by.append(f"the run over `{grouping_done}` read done, which closes the batch of "
                         "what it landed (§ 51)")
    unitemed: list[reader.Value] = [
        {"commit": change["commit"], "subject": change["subject"],
         "changed_lines": change["changed_lines"], "items_unread": change.get("items") is None}
        for change in open_changes if not change.get("items")]
    ident = batch_id(entries) if entries else None
    commits = [reader.as_text(change["commit"]) for change in open_changes]
    asked_for = sorted({named for number in distinct for named in held.asked(number)
                        if any(commit.startswith(named.split("..")[-1]) for commit in commits)})
    if not distinct:
        state = EMPTY
        reason = ("no landed item awaits a verdict" if not open_changes else
                  f"{len(open_changes)} landed change(s) name no item, and a verdict is recorded "
                  "on an item, so there is no batch to ask about")
    elif asked_for:
        state = PENDING
        reason = (f"the batch was asked about as `{asked_for[-1]}` and no verdict is recorded. "
                  "It blocks nothing; it is named, and asked again only where the person asks")
    elif closed_by:
        state = CLOSED
        reason = "the batch is closed, so the person is asked for QA once, in the reply"
    else:
        state = OPEN
        reason = (f"{len(distinct)} item(s) and {total} changed line(s) have landed, short of "
                  "what closes a batch, so nobody is asked yet")
    return {
        "state": state, "batch": ident, "reason": f"{reason} ({CITATION}).",
        "closed_by": closed_by, "asked_as": [*asked_for], "items": rows, "unitemed": unitemed,
        "changed_lines": total, "owed": owed,
        "last": {"batch": last_batch, "rows": [*last]},
        "read": {key: landed[key] for key in ("ref", "at", "remote_copy", "since")},
    }


# --- the checklist ----------------------------------------------------------


def criteria(resolved: reader.Config, body: str) -> list[str] | None:
    """The item's acceptance bullets, or None where the project maps no heading to read them at."""
    heading = item_sections.semantic_headings(resolved).get("acceptance")
    if not heading:
        return None
    return item_sections.criteria_under(body, heading)


def _cells(line: str) -> list[str]:
    """One table row's cells, with the backslash and the pipe escapes of `qa.py`'s render undone."""
    cells: list[str] = []
    current: list[str] = []
    escaped = False
    for char in line.strip():
        if escaped:
            current.append(char if char in "|\\" else "\\" + char)
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == "|":
            cells.append("".join(current).strip())
            current = []
        else:
            current.append(char)
    cells.append("".join(current).strip())
    return cells[1:-1]


def evidence(body: str | None) -> reader.Block:
    """What the merged change's `Evidence` section shows (§ 48), read and never judged."""
    if body is None:
        return {"state": "unread", "rows": [],
                "why": "the merged change's body was not handed over, so its evidence is unread"}
    lines = item_sections.sections_of(body).get(EVIDENCE)
    if lines is None:
        return {"state": "no_section", "rows": [],
                "why": "the merged change's body carries no `Evidence` section"}
    rows: list[reader.Value] = []
    header: list[str] = []
    for line in lines:
        if not line.lstrip().startswith("|"):
            header = []
            continue
        cells = _cells(line)
        if not header:
            header = [cell.casefold() for cell in cells]
        elif LEDGER_COLUMN in header and not all(set(cell) <= set("-: ") for cell in cells):
            row: reader.Block = {}
            for name, cell in zip(header, cells):
                row[name] = cell
            rows.append(row)
    if not rows:
        said = next((line.strip() for line in lines if line.strip()), "")
        return {"state": "no_ledger", "rows": [], "why": said or "the section is empty"}
    return {"state": "read", "rows": rows, "why": ""}


def _file(given: str, what: str) -> str:
    try:
        with open(given, encoding="utf-8") as handle:
            return handle.read()
    except OSError as error:
        raise Unreadable(f"{what} `{given}` could not be read: {error}") from error


def checklist(resolved: reader.Config, tracker: Tracker, root: str,
              bodies: dict[str, str], grouping_qa: reader.Block | None = None,
              grouping_done: str | None = None) -> reader.Block:
    """The ask: the batch named, and per item its criteria, its evidence and what is left to try."""
    held = Items(tracker)
    batch = read_batch(resolved, tracker, root, grouping_done, held)
    rows = reader.as_blocks(batch["items"])
    if not rows:
        raise BatchError(f"there is no batch to ask about: {batch['reason']}")
    known = sorted({reader.as_text(row["item"]) for row in rows}, key=int)
    strangers = sorted(set(bodies) - set(known))
    if strangers:
        raise BatchError(
            f"a change's body was handed over for {', '.join(strangers)}, which the batch does not "
            f"hold. It holds item(s) {', '.join(known)}, each named by the number its landed "
            f"message carries. ⛔ Nothing is read as unread on a name that matched nothing "
            f"({CITATION})."
        )
    read = reader.as_block(batch["read"])
    text = [f"QA is asked for batch `{batch['batch']}`: what landed on `{read['ref']}` after "
            f"`{read['since']}` and carries no verdict."]
    if batch["closed_by"]:
        text.append("Closed by: " + "; ".join(reader.as_texts(batch["closed_by"])) + ".")
    listed: list[reader.Value] = []
    seen: set[str] = set()
    for row in rows:
        number = reader.as_text(row["item"])
        if number in seen:
            continue
        seen.add(number)
        commits = [reader.as_text(one["commit"]) for one in rows if one["item"] == number]
        lines = sum(lines for one in rows if one["item"] == number
                    and isinstance(lines := one["changed_lines"], int))
        bullets = criteria(resolved, reader.as_text(held.item(number).get("body") or ""))
        shown = evidence(bodies.get(number))
        to_try: list[str] = []
        text += ["", f"### {number} \"{row['title']}\"", "",
                 f"Landed as {', '.join(commit[:12] for commit in commits)}, {lines} changed "
                 "line(s)."]
        proven = reader.as_blocks(shown["rows"])
        if proven:
            text += ["", "| Criterion | Evidence at the merge | Left to try |", "|---|---|---|"]
            for one in proven:
                criterion = reader.as_text(one.get("criterion") or "")
                reading = reader.as_text(one.get("reading") or "")
                by = " ".join(part for part in (
                    reader.as_text(one.get("command") or ""),
                    f"executed {one['executed']}" if one.get("executed") not in (None, "", "—", "-")
                    else "",
                    f"tests: {one['tests']}" if one.get("tests") not in (None, "", "—", "-") else "",
                ) if part and part not in ("—", "-"))
                left = "" if reading.startswith(PASSING) else "try it: nothing read it passing"
                if left:
                    to_try.append(criterion)
                text.append(f"| {_cell(criterion)} | {_cell(reading + (': ' + by if by else ''))} "
                            f"| {left or 'a look, where the behaviour is visible'} |")
        else:
            text += ["", f"No evidence is shown for this item: {shown['why']}."]
            if bullets is None:
                text.append("Its acceptance condition is not at a heading this project maps "
                            "(§ 4.4), so it is read off the item itself; all of it is left to try.")
            elif not bullets:
                text.append("Its acceptance section states no bullet; all of it is left to try.")
            else:
                text += ["", "Left to try, every criterion:", ""]
                text += [f"- {bullet}" for bullet in bullets]
                to_try = [*bullets]
        listed.append({"item": number, "title": row["title"], "commits": [*commits],
                       "changed_lines": lines, "criteria": None if bullets is None else [*bullets],
                       "evidence": shown, "left_to_try": [*to_try]})
    unitemed = reader.as_blocks(batch["unitemed"])
    if unitemed:
        text += ["", "Landed in the same span and naming no item, so no verdict is recorded "
                 "for them:", ""]
        text += [f"- {reader.as_text(one['commit'])[:12]} {one['subject']}"
                 + (" (its items could not be read)" if one["items_unread"] else "")
                 for one in unitemed]
    if grouping_qa is not None:
        cited = ", ".join(f"{one.get('id')} {one.get('reading')}"
                          for one in reader.as_blocks(grouping_qa.get("criteria") or []))
        text += ["", f"The grouping's own QA for `{grouping_qa.get('value')}` (§ 51), by "
                 f"criterion: {cited or 'no criterion read'}. Its wording and evidence are "
                 "`milestone.py qa-read`'s and are not restated here."]
    text += ["", "Answer per item: passed, failed or not checked, in your own words."]
    return {"batch": batch["batch"], "state": batch["state"], "items": listed,
            "unitemed": batch["unitemed"], "ask": "\n".join(text)}


def _cell(value: str) -> str:
    """One table cell: a line break or a pipe would end the cell or the row it is in."""
    return " ".join(value.split()).replace("|", "\\|")


# --- the records ------------------------------------------------------------


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _comment(mark: str, said: str, fields: list[tuple[str, str]]) -> str:
    return "\n".join([mark, said, "", *(f"- {key}: {value}" for key, value in fields)])


def _write(tracker: Tracker, item: str, body: str) -> None:
    outcome = tracker.invoke("comment", item, body)
    if not outcome.performed:
        raise Unreadable(f"the record could not be written onto item {item}: {outcome.detail}")


def _span(batch: reader.Block, ident: str) -> list[reader.Block]:
    """The rows of the open landings `ident` names: from its newest landing back to the oldest.

    ⛔ What landed after the ask stays open for the next batch, so a batch named before a later
    landing still reads as itself. A name that is no span of what is open is refused.
    """
    rows = reader.as_blocks(batch["items"])
    current = reader.as_text(batch.get("batch") or "")
    oldest, _, newest = ident.partition("..")
    if not newest or not current or oldest != current.partition("..")[0]:
        raise BatchError(
            f"`{ident}` is not a batch of what awaits a verdict now (`{current or 'nothing'}`), "
            f"so nothing was written. Read `checklist` again ({CITATION})."
        )
    commits = [reader.as_text(row["commit"]) for row in rows]
    hits = [index for index, commit in enumerate(commits) if commit.startswith(newest)]
    if not hits:
        raise BatchError(
            f"`{ident}` ends at a landing that names no item awaiting a verdict "
            f"(`{current}` is what awaits one), so nothing was written ({CITATION})."
        )
    return rows[hits[0]:]


def mark_asked(resolved: reader.Config, tracker: Tracker, root: str, ident: str) -> reader.Block:
    """Mark the batch as asked, on its newest item, so a later landing does not ask again."""
    span = _span(read_batch(resolved, tracker, root), ident)
    newest = reader.as_text(span[0]["item"])
    _write(tracker, newest, _comment(
        ASK_MARK, f"**A person was asked to QA this batch of landed work** (schema {CITATION}).",
        [("batch", ident), ("items", ", ".join(sorted({reader.as_text(r["item"]) for r in span},
                                                      key=int))), ("at", _now())]))
    return {"asked": True, "batch": ident, "marked_on": newest}


def form() -> reader.Block:
    return {"format": "JSON, one mapping of the fields below", "fields": dict(FORM),
            "verdict": dict(VERDICT_FORM)}


def record(resolved: reader.Config, tracker: Tracker, root: str,
           given: reader.Value) -> reader.Block:
    """Hold a verdict file to § 58, then write each item's verdict onto that item.

    ⛔ Everything is held before anything is written, so a refused file leaves no item carrying
    half a batch's verdicts.
    """
    import approach  # noqa: PLC0415 -- the one statement of which words name the route

    _must_run(settings(resolved))
    if not isinstance(given, dict):
        raise BatchError(f"the verdict file is not a mapping of the fields `form` prints ({CITATION}).")
    extra = set(given) - set(FORM)
    if extra:
        raise BatchError(f"the verdict file carries {sorted(extra)}, which the form does not.")
    ident, by = given.get("batch"), given.get("by")
    if not isinstance(ident, str) or not ident.strip():
        raise BatchError(f"the verdict file names no batch ({CITATION}).")
    if not isinstance(by, str) or not by.strip():
        raise BatchError(f"the verdict file does not say who gave the verdicts ({CITATION}).")
    if any(mark in value for value in (ident, by) for mark in ("\n", "\r")):
        raise BatchError(
            "the batch or the giver's name carries a line break, and a record is one line per "
            f"field. ⛔ Nothing was written ({CITATION})."
        )
    route = approach.names_the_route(by)
    if route:
        raise BatchError(
            f"the verdicts are recorded as given by {by!r}, and `{route}` names the route rather "
            "than a person. ⛔ Nothing was written: a batch's verdict is the person's, and a run "
            f"that cannot reach one stops rather than recording one for itself ({CITATION})."
        )
    verdicts = given.get("verdicts")
    if not isinstance(verdicts, list) or not verdicts:
        raise BatchError(f"the verdict file carries no verdict ({CITATION}).")
    stated: dict[str, reader.Block] = {}
    for index, entry in enumerate(verdicts):
        where = f"verdicts[{index}]"
        if not isinstance(entry, dict) or set(entry) != set(VERDICT_FORM):
            raise BatchError(f"{where} does not carry exactly {', '.join(VERDICT_FORM)} ({CITATION}).")
        item = str(entry["item"]).strip()
        if entry["verdict"] not in VERDICTS:
            raise BatchError(f"{where}.verdict is {entry['verdict']!r}; it is "
                             f"{' | '.join(VERDICTS)} ({CITATION}).")
        words = entry["words"]
        if not isinstance(words, str) or not words.strip():
            raise BatchError(
                f"{where}.words is empty. A verdict is recorded with what the person said about "
                f"the item, and one with no words is the route's own reading ({CITATION})."
            )
        if item in stated:
            raise BatchError(f"{where} answers for item {item} a second time ({CITATION}).")
        stated[item] = entry
    held = Items(tracker)
    batch = read_batch(resolved, tracker, root, items=held)
    owed_now = [reader.as_block(one) for one in reader.as_list(batch["owed"])]
    last = reader.as_block(batch["last"])
    resumed = last.get("batch") == ident.strip() and any(one["owes"] == RECORD for one in owed_now)
    already: dict[str, str] = {}
    if resumed:
        # ⛔ A batch whose record a failed write left part-way is finished under its own name:
        # the same file is held whole again, and only the verdicts not yet on an item are written.
        span = reader.as_blocks(last["rows"])
        already = {reader.as_text(row["item"]): reader.as_text(row["verdict"])
                   for row in span if row["verdict"] is not None}
    elif owed_now:
        raise BatchError(
            f"the batch `{owed_now[0]['batch']}` is not finished: "
            + "; ".join(f"item {one['item']} owes `{one['owes']}`" for one in owed_now)
            + f". ⛔ Nothing was written: an owed `{RECORD}` is that batch's own verdict file "
            f"handed over again, and a failed item is followed up with `follow`, before a later "
            f"batch is recorded ({CITATION})."
        )
    else:
        span = _span(batch, ident.strip())
    # Newest landing first, so a write that fails leaves the batch's newest item answered and
    # the read above finds the batch and every item of it still owed.
    wanted: list[str] = []
    for row_of in span:
        if reader.as_text(row_of["item"]) not in wanted:
            wanted.append(reader.as_text(row_of["item"]))
    missing = [item for item in wanted if item not in stated]
    beyond = [item for item in stated if item not in wanted]
    if missing or beyond:
        raise BatchError(
            f"the batch `{ident}` is item(s) {', '.join(sorted(wanted, key=int))}"
            + (f"; no verdict is given for {', '.join(missing)}" if missing else "")
            + (f"; {', '.join(beyond)} is not in it" if beyond else "")
            + f". ⛔ Nothing was written: a verdict covers its batch whole, and an item the person "
            f"did not look at is recorded as `{NOT_CHECKED}` in their words ({CITATION})."
        )
    differing = [item for item, verdict in already.items() if stated[item]["verdict"] != verdict]
    if differing:
        raise BatchError(
            f"item(s) {', '.join(differing)} already carry a verdict of this batch that the file "
            f"states differently. ⛔ Nothing was written: a recorded verdict is not rewritten "
            f"({CITATION})."
        )
    at = _now()
    written: list[reader.Value] = []
    for item in wanted:
        entry = stated[item]
        if item in already:
            continue
        commits = [reader.as_text(row["commit"]) for row in span if row["item"] == item]
        _write(tracker, item, _comment(
            VERDICT_MARK, f"**A person's QA verdict on this item, given for a batch of landed "
            f"work** (schema {CITATION}).",
            [("batch", ident.strip()), ("changes", ", ".join(commits)),
             ("verdict", reader.as_text(entry["verdict"])),
             ("words", json.dumps(entry["words"], ensure_ascii=False)),
             ("by", by.strip()), ("at", at)]))
        row: reader.Block = {"item": item, "verdict": entry["verdict"]}
        if entry["verdict"] == FAILED:
            row["owes"] = STEP_BACK if _ruled(resolved) else FILE
        written.append(row)
    failed = [reader.as_block(row) for row in written if reader.as_block(row).get("owes")]
    return {
        "recorded": True, "batch": ident.strip(), "by": by.strip(), "at": at, "items": written,
        "owed": [*failed],
        "reason": (
            "every verdict is on its item." if not failed else
            f"{len(failed)} item(s) failed. ⛔ Each is stepped back (`follow --step-back`) where "
            f"`reversals` rules `{TRIGGER}` or `{REOPEN_TRIGGER}`; where it rules neither, the "
            f"person is asked to reopen it, which `follow --reopened` records, or types the "
            f"request an item is filed on, which `follow --filed` names. A failure is never left as a remark ({CITATION})."
        ),
    }


def follow(resolved: reader.Config, tracker: Tracker, root: str, item: str,
           step_back: bool, filed: str | None, reopened: bool = False) -> reader.Block:
    """Perform or record what a failed verdict owes, and write it beside the verdict."""
    held = Items(tracker)
    batch = read_batch(resolved, tracker, root, items=held)
    owed = [reader.as_block(one) for one in reader.as_list(batch["owed"])
            if reader.as_block(one).get("item") == item and reader.as_block(one)["owes"] != RECORD]
    if not owed:
        raise BatchError(
            f"item {item} carries no failed verdict of the last answered batch that is still "
            f"unanswered, so there is nothing to follow up ({CITATION})."
        )
    changes = ", ".join(
        named for entry in held.comments(item) if entry["mark"] == VERDICT_MARK
        and reader.as_block(entry["fields"]).get("batch") == owed[0]["batch"]
        for named in _listed(reader.as_text(reader.as_block(entry["fields"]).get("changes") or "")))
    if step_back:
        outcome = tracker.revert_to(_ruled(resolved) or TRIGGER, item)
        if not outcome.performed:
            raise BatchError(
                f"item {item} was not stepped back: {outcome.detail} Ask the person to reopen it "
                f"on the tracker, and record it with `follow --reopened`; an item is filed for the "
                f"failure, and named with `follow --filed`, only on their own request "
                f"({CITATION})."
            )
        fields = [("changes", changes), ("did", STEPPED_BACK), ("at", _now())]
        answer: reader.Block = {"followed": True, "item": item, "did": STEPPED_BACK}
    elif reopened:
        # ⛔ Read off the tracker, never taken on the word of the pass recording it.
        stands = tracker.standing(reader.TERMINAL_ROLE, held.item(item))
        back = stands.get("reached") is False if stands.get("closed") is None \
            else stands.get("closed") is False and stands.get("reached") is not True
        if not back:
            raise BatchError(
                f"item {item} does not read as reopened on the tracker (status "
                f"{stands.get('status')!r}, closed {stands.get('closed')!r}), so it is not recorded "
                f"as reopened ({CITATION}).")
        fields = [("changes", changes), ("did", REOPENED), ("at", _now())]
        answer = {"followed": True, "item": item, "did": REOPENED}
    else:
        other = (filed or "").strip()
        if not other or other == item:
            raise BatchError(f"`--filed` names {other!r}; it is the item filed for the failure, "
                             f"which is another item ({CITATION}).")
        read = tracker.invoke("read_item", other)
        if not read.performed:
            raise BatchError(f"item {other} could not be read ({read.detail}), so it is not "
                             f"recorded as the item filed for the failure ({CITATION}).")
        fields = [("changes", changes), ("did", FILED), ("item", other), ("at", _now())]
        answer = {"followed": True, "item": item, "did": FILED, "filed": other}
    _write(tracker, item, _comment(
        FOLLOW_MARK, f"**What this item's failed QA verdict led to** (schema {CITATION}).", fields))
    return answer


# --- the invocation ---------------------------------------------------------


def _arg(args: argparse.Namespace, name: str) -> str | None:
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def _json(given: str, what: str) -> reader.Value:
    try:
        loaded: object = json.loads(_file(given, what))
    except ValueError as error:
        raise Unreadable(f"{what} `{given}` is not JSON: {error}") from error
    return reader.as_value(loaded)


def run(resolved: reader.Config, tracker: Tracker, root: str, command: str, *,
        grouping_done: str | None = None, bodies: dict[str, str] | None = None,
        grouping_qa: reader.Block | None = None, ident: str = "",
        verdicts: reader.Value = None, item: str = "", step_back: bool = False,
        filed: str | None = None, reopened: bool = False) -> tuple[int, reader.Block]:
    """One subcommand's answer and the exit status a role branches on."""
    try:
        if command == "decide":
            answer = read_batch(resolved, tracker, root, grouping_done)
            return EXITS[reader.as_text(answer["state"])], answer
        if command == "checklist":
            return 0, checklist(resolved, tracker, root, bodies or {}, grouping_qa, grouping_done)
        if command == "asked":
            return 0, mark_asked(resolved, tracker, root, ident)
        if command == "record":
            return 0, record(resolved, tracker, root, verdicts)
        return 0, follow(resolved, tracker, root, item, step_back, filed, reopened)
    except NotAsked as error:
        return 3, {"runs": False, "reason": str(error)}
    except BatchError as error:
        return 1, {"holds": False, "refused": str(error)}
    except (reader.ConfigError, Unreadable) as error:
        return 2, {"unread": str(error)}


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("command", nargs="?",
                        choices=("decide", "checklist", "asked", "form", "record", "follow"))
    parser.add_argument("--root", help="a checkout of the code root; the code root where omitted")
    parser.add_argument("--grouping-done")
    parser.add_argument("--evidence", action="append", metavar="ITEM=FILE")
    parser.add_argument("--grouping-qa")
    parser.add_argument("--batch")
    parser.add_argument("--file")
    parser.add_argument("--item")
    parser.add_argument("--step-back", action="store_true")
    parser.add_argument("--reopened", action="store_true")
    parser.add_argument("--filed")
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    self_testing: object = args.self_test
    if self_testing:
        return self_test()
    command = _arg(args, "command")
    if command == "form":
        print(json.dumps(form(), indent=2, ensure_ascii=False))
        return 0
    if command is None:
        parser.print_usage(sys.stderr)
        return 2
    stepping: object = args.step_back
    reopening: object = args.reopened
    filed, item, ident, file = (_arg(args, "filed"), _arg(args, "item"), _arg(args, "batch"),
                                _arg(args, "file"))
    if command == "asked" and not ident:
        parser.error("`asked` takes --batch, as `checklist` named it")
    if command == "record" and not file:
        parser.error("`record` takes --file, the verdict file")
    if command == "follow" and (
            not item or [bool(stepping), bool(reopening), bool(filed)].count(True) != 1):
        parser.error("`follow` takes --item and exactly one of --step-back, --reopened and --filed")
    skills_root = _arg(args, "skills_root") or "."
    try:
        resolved = reader.load(skills_root)
        if not settings(resolved)["runs"]:
            # Answered before any port is loaded: a project that asks nobody needs no tracker.
            code, answer = run(resolved, _NoTracker(), "", command)
        else:
            import _ports as ports  # noqa: PLC0415 -- only a project that asks needs the tracker

            bodies: dict[str, str] = {}
            handed: object = args.evidence
            for pair in reader.as_texts(reader.as_value(handed) or []):
                number, _, path = pair.partition("=")
                bodies[number.strip()] = _file(path, "the change's body")
            given_qa = _arg(args, "grouping_qa")
            code, answer = run(
                resolved, ports.load(skills_root),
                os.path.realpath(_arg(args, "root") or resolved.only_root.code_root), command,
                grouping_done=_arg(args, "grouping_done"), bodies=bodies,
                grouping_qa=reader.as_block(_json(given_qa, "the grouping's QA"))
                if given_qa else None,
                ident=ident or "", verdicts=_json(file, "the verdict file") if file else None,
                item=item or "", step_back=bool(stepping), filed=filed,
                reopened=bool(reopening))
    except (reader.ConfigError, Unreadable) as error:
        print(f"{reader.REFUSAL_PREFACE} {error}" if isinstance(error, reader.ConfigError)
              else str(error), file=sys.stderr)
        return 2
    if code == 2:
        print(reader.as_text(answer["unread"]), file=sys.stderr)
        return 2
    print(json.dumps(answer, indent=2, ensure_ascii=False))
    return code


class _NoTracker:
    """The tracker of a project that asks nobody: every subcommand answers before reaching it."""

    def invoke(self, operation: str, *args: str) -> Answered:
        raise NotAsked(f"`{operation}` was asked of a project that states no batch QA ({CITATION}).")

    def revert_to(self, trigger: str, *args: object) -> Answered:
        raise NotAsked(f"`{trigger}` was asked of a project that states no batch QA ({CITATION}).")

    def standing(self, role: str, item: reader.Value) -> reader.Block:
        raise NotAsked(f"`{role}` was asked of a project that states no batch QA ({CITATION}).")


# --- the suite --------------------------------------------------------------


class _Outcome:
    def __init__(self, performed: bool, result: object = None, detail: str = "") -> None:
        self.performed, self.result, self.detail = performed, result, detail


class _FakeTracker:
    """A tracker holding items and their comments in memory, with one reverse edge to refuse."""

    def __init__(self, titles: dict[str, str], labels: dict[str, list[str]] | None = None) -> None:
        self.titles = titles
        self.labels = labels or {}
        self.comments: dict[str, list[reader.Block]] = {}
        self.unreadable: set[str] = set()
        self.reverts: list[str] = []
        self.reopened: set[str] = set()
        self.rules_edge = True
        self.composes = True
        self.refuses_comments_on: set[str] = set()

    def invoke(self, operation: str, *args: str) -> _Outcome:
        if operation == "link_for_close":
            if not self.composes:
                return _Outcome(False, detail="this tracker composes no closing reference")
            return _Outcome(True, f"Closes #{args[0]}")
        number = str(args[0])
        if operation == "read_item":
            if number not in self.titles:
                return _Outcome(False, detail="no such item")
            return _Outcome(True, {
                "number": int(number), "title": self.titles[number],
                "labels": [{"name": name} for name in self.labels.get(number, [])],
                "body": "### Outcome\n\nIt works.\n\n### Acceptance check\n\n"
                        f"- Item {number} does the first thing.\n- And the second,\n  wrapped.\n"})
        if operation == "read_comments":
            if number in self.unreadable:
                return _Outcome(False, detail="the call did not go through")
            return _Outcome(True, {"number": number, "comments": [*self.comments.get(number, [])]})
        if operation == "comment":
            if number in self.refuses_comments_on:
                return _Outcome(False, detail="the write did not go through")
            self.comments.setdefault(number, []).append(
                {"body": args[1], "created": "2026-12-14T00:00:00Z", "edited": None})
            return _Outcome(True, {"commented": True})
        raise AssertionError(operation)

    def revert_to(self, trigger: str, *args: object) -> _Outcome:
        if not self.rules_edge:
            return _Outcome(False, detail=f"Refused: this project rules no reverse edge for "
                                          f"`{trigger}`.")
        self.reverts.append(f"{trigger}:{args[0]}")
        return _Outcome(True, {"moved": True})

    def standing(self, role: str, item: reader.Value) -> reader.Block:
        closed = str(reader.as_block(item).get("number")) not in self.reopened
        return {"status": "Done" if closed else "In Progress", "closed": closed,
                "reached": closed}


def _resolved(root: str, block: reader.Block | None, ruled: bool = False,
              trigger: str = TRIGGER) -> reader.Config:
    """The GitHub Issues example over a scratch root, with § 58's block replaced by `block`, and
    `reversals` stated as the edge on `trigger` where `ruled` or as none, never as the example's."""
    import yaml  # noqa: PLC0415 -- the suite's own fixture writer

    example = os.path.join(HERE, "..", "config", "examples", "github-issues.yaml")
    with open(example, encoding="utf-8") as handle:
        loaded: object = yaml.safe_load(handle)
    data = reader.as_block(reader.as_value(loaded))
    data.pop(KEY, None)
    if block is not None:
        data[KEY] = block
    edge: reader.Block = {"trigger": trigger, "to_role": "initial", "writer": "procedure"}
    data["reversals"] = [edge] if ruled else []
    return reader.load_text(yaml.safe_dump(data), root, check_paths=False)


def self_test() -> int:  # noqa: C901 -- one assertion per property, read in order
    failures = 0

    def check_that(name: str, ok: bool, detail: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        if not ok:
            failures += 1

    def refused(call: Callable[[], object], fragment: str,
                kind: type[Exception] = BatchError) -> tuple[bool, str]:
        try:
            answer = call()
        except kind as error:
            return fragment in str(error), str(error)
        return False, f"held: {answer}"

    with tempfile.TemporaryDirectory() as scratch:
        root = os.path.join(os.path.realpath(scratch), "checkout")
        os.makedirs(root)

        def git(*args: str) -> str:
            return subprocess.run(["git", "-C", root, *args], check=True, capture_output=True,
                                  text=True).stdout.strip()

        def land(subject: str, closes: str | None, lines: int) -> str:
            with open(os.path.join(root, "app.txt"), "a", encoding="utf-8") as handle:
                handle.write("".join(f"{subject} {n}\n" for n in range(lines)))
            git("add", "app.txt")
            git("commit", "-q", "-m", subject + (f"\n\nCloses #{closes}" if closes else ""))
            return git("rev-parse", "HEAD")

        git("init", "-q", "-b", "main")
        git("config", "user.email", "t@t")
        git("config", "user.name", "t")
        base = land("the start", None, 1)

        def block(**over: reader.Value) -> reader.Block:
            stated: reader.Block = {"asked": ON_CLOSE, "since": base,
                                    "closes_alone": {"labels": ["feature"], "changed_lines": 50},
                                    "bound": {"items": 3, "changed_lines": 40}}
            stated.update(over)
            return stated

        tracker = _FakeTracker({str(n): f"Item {n}" for n in range(1, 10)}, {"4": ["feature"]})
        asks = _resolved(root, block())

        print("Whether the project asks:")
        ok, detail = refused(lambda: read_batch(_resolved(root, None), tracker, root),
                             "no batch is formed", NotAsked)
        check_that("⛔ a project stating nothing forms no batch and asks nobody", ok, detail)
        ok, detail = refused(
            lambda: read_batch(_resolved(root, {"asked": "never"}), tracker, root),
            "no batch is formed", NotAsked)
        check_that("`never` forms no batch", ok, detail)

        print("\nWhat closes a batch:")
        empty = read_batch(asks, tracker, root)
        check_that("nothing landed is no batch", empty["state"] == EMPTY and empty["batch"] is None,
                   empty)
        first = land("Fix a typo", "1", 2)
        one = read_batch(asks, tracker, root)
        check_that("one small fix accumulates and nobody is asked",
                   one["state"] == OPEN
                   and [r["item"] for r in reader.as_blocks(one["items"])] == ["1"], one)
        check_that("its size is read from its change, added plus deleted lines",
                   reader.as_blocks(one["items"])[0]["changed_lines"] == 2, one)
        land("Tidy the build", None, 1)
        land("Fix another", "2", 2)
        two = read_batch(asks, tracker, root)
        check_that("a change naming no item is shown and counted, and closes nothing by itself",
                   two["state"] == OPEN and two["changed_lines"] == 5
                   and len(reader.as_blocks(two["unitemed"])) == 1, two)
        third = land("Fix a third", "3", 2)
        three = read_batch(asks, tracker, root)
        check_that("⛔ small items close a batch once the stated count is reached",
                   three["state"] == CLOSED and "bound of 3" in str(three["closed_by"]), three)
        check_that("the batch is named by the landings it runs between",
                   three["batch"] == f"{first[:12]}..{third[:12]}", three["batch"])
        lines = read_batch(_resolved(root, block(bound={"changed_lines": 7})), tracker, root)
        check_that("⛔ and once the stated total size is reached",
                   lines["state"] == CLOSED and "7 changed line(s)" in str(lines["closed_by"]), lines)
        roomy = _resolved(root, block(bound={"items": 99}))
        check_that("short of every bound, the same landings ask nobody",
                   read_batch(roomy, tracker, root)["state"] == OPEN)
        done = read_batch(roomy, tracker, root, "Sprint 4")
        check_that("a grouping's run reading done closes the batch of what it landed",
                   done["state"] == CLOSED and "Sprint 4" in str(done["closed_by"]), done)
        solo_root = _resolved(root, block(since=third, bound={"items": 99}))
        check_that("landings at or before `since` are not counted",
                   read_batch(solo_root, tracker, root)["state"] == EMPTY)
        feature = land("Add the export", "4", 3)
        alone = read_batch(solo_root, tracker, root)
        check_that("⛔ an item of a kind the project names closes a batch on its own",
                   alone["state"] == CLOSED and "carries `feature`" in str(alone["closed_by"]), alone)
        big = land("Rework the importer", "5", 60)
        sized = read_batch(_resolved(root, block(since=feature, bound={"items": 99})), tracker, root)
        check_that("⛔ and so does an item whose change is the size the project names",
                   sized["state"] == CLOSED and "60 changed line(s)" in str(sized["closed_by"]),
                   sized)
        ok, detail = refused(lambda: read_batch(_resolved(root, block(since="no-such-ref")),
                                                tracker, root), "names no commit", Unreadable)
        check_that("⛔ a `since` naming no commit is unreadable, never an empty batch", ok, detail)
        tracker.unreadable.add("2")
        ok, detail = refused(lambda: read_batch(asks, tracker, root), "not an absent one",
                             Unreadable)
        check_that("⛔ an item whose comments could not be read forms no batch", ok, detail)
        tracker.unreadable.clear()

        print("\nThe checklist:")
        body = ("## Summary\n\nIt does.\n\n## Evidence\n\nRendered at `abc`.\n\n"
                "| Criterion | Reading | Command | Executed | Artifact |\n|---|---|---|---|---|\n"
                "| C1: Item 1 does the first thing. | passing | `pytest a` | 3 | — |\n"
                "| C2: And the second, wrapped. | uncovered: no fixture | — | — | — |\n\n"
                "## Open items\n\nNone.\n")
        listed = checklist(asks, tracker, root, {"1": body},
                           {"value": "Sprint 4", "criteria": [{"id": "G1", "reading": "passing",
                                                               "text": "the grouping's wording"}]})
        ask = reader.as_text(listed["ask"])
        rows = {reader.as_text(r["item"]): r for r in reader.as_blocks(listed["items"])}
        check_that("the ask names the batch and every item by identifier and title",
                   f"`{listed['batch']}`" in ask and '### 1 "Item 1"' in ask
                   and '### 5 "Item 5"' in ask and sorted(rows) == ["1", "2", "3", "4", "5"], ask)
        check_that("an item's evidence is what its merged change's section shows",
                   "passing: `pytest a` executed 3" in ask
                   and reader.as_block(rows["1"]["evidence"])["state"] == "read", ask)
        check_that("⛔ a criterion nothing read passing is what is left to try",
                   rows["1"]["left_to_try"] == ["C2: And the second, wrapped."], rows["1"])
        check_that("⛔ an item whose change was not handed over reads unread, with every "
                   "criterion left to try",
                   reader.as_block(rows["2"]["evidence"])["state"] == "unread"
                   and rows["2"]["left_to_try"] == ["Item 2 does the first thing.",
                                                   "And the second, wrapped."], rows["2"])
        check_that("a change naming no item is listed as carrying no verdict",
                   "Tidy the build" in ask and "naming no item" in ask, ask)
        check_that("⛔ a grouping's QA is cited by criterion and never restated",
                   "G1 passing" in ask and "the grouping's wording" not in ask, ask)
        no_ledger = evidence("## Evidence\n\nThe item keeps no ledger.\n")
        check_that("a section with no table says what it says",
                   no_ledger["state"] == "no_ledger" and "no ledger" in str(no_ledger["why"]))
        several = evidence(
            "## Evidence\n\nAt `x`, every owed result passed.\n\n"
            "| Criterion | Reading | Command |\n|---|---|---|\n| c1: a | passing | `p` |\n\n"
            "The test plan:\n\n| Criterion | Planned | Test | Result |\n|---|---|---|---|\n"
            "| c1: a | unit test: b | `u` | passing |\n\n"
            "| Tier | Test | Result |\n|---|---|---|\n| unit | `u` | passing |\n")
        check_that("of a section holding several tables, the ledger's rows alone are read as such",
                   several["rows"] == [{"criterion": "c1: a", "reading": "passing",
                                        "command": "`p`"}], several)
        bare = evidence(
            "## Evidence\n\nAt `x`, every owed result passed.\n\nThe test plan:\n\n"
            "| Criterion | Planned | Test | Result |\n|---|---|---|---|\n"
            "| c1: a | unit test: b | `u` | passing |\n")
        check_that("and one with no ledger is read from its first line",
                   bare["state"] == "no_ledger"
                   and bare["why"] == "At `x`, every owed result passed.", bare)
        check_that("a body with no section says so",
                   evidence("## Summary\n\nx\n")["state"] == "no_section")

        print("\nThe ask, made once:")
        whole = reader.as_text(read_batch(asks, tracker, root)["batch"])
        marked = mark_asked(asks, tracker, root, whole)
        check_that("the ask is marked on the batch's newest item",
                   marked["marked_on"] == "5"
                   and reader.as_text(tracker.comments["5"][0]["body"]).startswith(ASK_MARK),
                   marked)
        pending = read_batch(asks, tracker, root)
        check_that("⛔ a batch already asked reads pending, not as an ask owed again",
                   pending["state"] == PENDING
                   and pending["asked_as"] == [whole], pending)
        later = land("Fix a sixth", "6", 1)
        grown = read_batch(asks, tracker, root)
        check_that("a landing after the ask joins what is open and the batch stays pending",
                   grown["state"] == PENDING and grown["batch"] == f"{first[:12]}..{later[:12]}",
                   grown)
        ok, detail = refused(lambda: mark_asked(asks, tracker, root, "0000..1111"),
                             "not a batch of what awaits a verdict")
        check_that("⛔ an ask for a batch that is not what is open is refused", ok, detail)

        print("\nThe verdict:")

        def verdicts(**over: reader.Value) -> reader.Block:
            each: list[reader.Value] = [
                {"item": str(n), "verdict": PASSED, "words": "looks right"} for n in (1, 2, 3, 5)]
            each.append({"item": "4", "verdict": FAILED, "words": "the export drops the last row"})
            given: reader.Block = {"batch": whole, "by": "Ren", "verdicts": each}
            given.update(over)
            return given

        before = sum(len(v) for v in tracker.comments.values())
        for name, planted, fragment in (
            ("a verdict given by the route", verdicts(by="the finishing role"), "names the route"),
            ("a verdict given by nobody", verdicts(by=" "), "who gave"),
            ("a verdict with no words", verdicts(verdicts=[
                {"item": "1", "verdict": PASSED, "words": ""}]), "words is empty"),
            ("a verdict outside the three", verdicts(verdicts=[
                {"item": "1", "verdict": "fine", "words": "ok"}]), "verdict is 'fine'"),
            ("a batch answered in part", verdicts(verdicts=[
                {"item": "1", "verdict": PASSED, "words": "ok"}]), "no verdict is given for"),
            ("a verdict for an item outside the batch", verdicts(verdicts=[
                *reader.as_list(verdicts()["verdicts"]),
                {"item": "9", "verdict": PASSED, "words": "ok"}]), "9 is not in it"),
            ("a verdict for a batch that is not open", verdicts(batch="0000..1111"),
             "not a batch of what awaits a verdict"),
            ("an item answered twice", verdicts(verdicts=[
                {"item": "1", "verdict": PASSED, "words": "ok"},
                {"item": "1", "verdict": FAILED, "words": "no"}]), "a second time"),
            ("a field the form does not carry", verdicts(note="x"), "which the form does not"),
        ):
            def run_record(given: reader.Block = planted) -> reader.Block:
                return record(asks, tracker, root, given)
            ok, detail = refused(run_record, fragment)
            check_that(f"⛔ {name} is refused", ok, detail)
        check_that("⛔ and no refused file wrote anything onto any item",
                   sum(len(v) for v in tracker.comments.values()) == before)
        written = record(asks, tracker, root, verdicts())
        said = tracker.comments["4"][-1]["body"]
        check_that("a whole batch is recorded per item, with the person's words and who gave them",
                   written["recorded"] is True and reader.as_text(said).startswith(VERDICT_MARK)
                   and '"the export drops the last row"' in reader.as_text(said)
                   and "- by: Ren" in reader.as_text(said) and feature in reader.as_text(said),
                   said)
        check_that("⛔ a failed item owes a filed item where the project rules no reverse edge",
                   reader.as_blocks(written["owed"]) == [
                       {"item": "4", "verdict": FAILED, "owes": FILE}], written)
        after = read_batch(asks, tracker, root)
        check_that("⛔ what landed after the ask stays open for the next batch",
                   [r["item"] for r in reader.as_blocks(after["items"])] == ["6"]
                   and after["state"] == OPEN, after)
        check_that("⛔ a failure with nothing done about it is reported as owed",
                   reader.as_blocks(after["owed"]) == [
                       {"item": "4", "batch": whole, "owes": FILE}], after["owed"])

        print("\nWhat a failed verdict leads to:")
        ok, detail = refused(lambda: follow(asks, tracker, root, "1", False, "7"),
                             "nothing to follow up")
        check_that("⛔ a follow-up on an item that did not fail is refused", ok, detail)
        ok, detail = refused(lambda: follow(asks, tracker, root, "4", False, "4"), "another item")
        check_that("⛔ a failure answered by itself is refused", ok, detail)
        ok, detail = refused(lambda: follow(asks, tracker, root, "4", False, "77"),
                             "could not be read")
        check_that("⛔ a filed item the tracker does not hold is refused", ok, detail)
        tracker.rules_edge = False
        ok, detail = refused(lambda: follow(asks, tracker, root, "4", True, None),
                             "was not stepped back")
        check_that("⛔ a step back the project rules no edge for is refused, naming the filing",
                   ok and "follow --filed" in detail and not tracker.reverts, detail)
        tracker.rules_edge = True
        ruled = _resolved(root, block(), ruled=True)
        check_that("where the project rules the edge, the failure owes a step back",
                   reader.as_blocks(read_batch(ruled, tracker, root)["owed"])[0]["owes"] == STEP_BACK)
        reopens = _resolved(root, block(), ruled=True, trigger=REOPEN_TRIGGER)
        check_that("⛔ and where it rules only the edge a landed item is reopened on, the same",
                   reader.as_blocks(read_batch(reopens, tracker, root)["owed"])[0]["owes"]
                   == STEP_BACK and _ruled(reopens) == REOPEN_TRIGGER)

        def followed(under: reader.Config, step: bool, reopened: bool) -> tuple[reader.Block, int]:
            """One follow-up, what it wrote taken back, and how many were owed after it."""
            did = follow(under, tracker, root, "4", step, None, reopened)
            left = len(reader.as_blocks(read_batch(under, tracker, root)["owed"]))
            tracker.comments["4"].pop()
            return did, left

        did, left = followed(reopens, True, False)
        check_that("⛔ and the step back is asked for on that edge, never on the one not ruled",
                   did["did"] == STEPPED_BACK and left == 0
                   and tracker.reverts == [f"{REOPEN_TRIGGER}:4"], tracker.reverts)
        tracker.reverts.clear()
        ok, detail = refused(lambda: follow(asks, tracker, root, "4", False, None, True),
                             "does not read as reopened")
        check_that("⛔ a reopening the tracker does not show is refused", ok, detail)
        tracker.reopened.add("4")
        did, left = followed(asks, False, True)
        check_that("⛔ where the project rules no edge, the person's reopening answers the failure",
                   did["did"] == REOPENED and left == 0, (did, left))
        stepped = follow(ruled, tracker, root, "4", True, None)
        check_that("⛔ the step back is asked for on its own trigger, and written beside the verdict",
                   stepped["did"] == STEPPED_BACK and tracker.reverts == [f"{TRIGGER}:4"]
                   and reader.as_text(tracker.comments["4"][-1]["body"]).startswith(FOLLOW_MARK),
                   stepped)
        check_that("a failure that was followed up is no longer owed",
                   read_batch(asks, tracker, root)["owed"] == [])
        relanded = land("Fix the export's last row", "4", 2)
        again = read_batch(asks, tracker, root)
        check_that("⛔ an item landing again awaits a verdict of its own, its old one notwithstanding",
                   [r["item"] for r in reader.as_blocks(again["items"])] == ["4", "6"]
                   and reader.as_blocks(again["items"])[0]["commit"] == relanded, again)
        tracker.comments["4"][-2]["edited"] = "2026-12-15T00:00:00Z"
        ok, detail = refused(lambda: read_batch(asks, tracker, root), "was edited", Unreadable)
        check_that("⛔ a record edited after it was written is not read", ok, detail)
        check_that("the form names the format `record` reads, and the three verdicts",
                   "JSON" in reader.as_text(form()["format"])
                   and all(v in reader.as_text(reader.as_block(form()["verdict"])["verdict"])
                           for v in VERDICTS))
        _ = big

    with tempfile.TemporaryDirectory() as second:
        repo = os.path.join(os.path.realpath(second), "checkout")
        os.makedirs(repo)

        def git2(*args: str) -> str:
            return subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True,
                                  text=True).stdout.strip()

        def land2(subject: str, closes: str | None) -> str:
            with open(os.path.join(repo, "app.txt"), "a", encoding="utf-8") as handle:
                handle.write(subject + "\n")
            git2("add", "app.txt")
            git2("commit", "-q", "-m", subject + (f"\n\nCloses #{closes}" if closes else ""))
            return git2("rev-parse", "HEAD")

        git2("init", "-q", "-b", "main")
        git2("config", "user.email", "t@t")
        git2("config", "user.name", "t")
        start = land2("the start", None)
        board = _FakeTracker({str(n): f"Item {n}" for n in range(1, 10)})
        wide = _resolved(repo, {"asked": ON_CLOSE, "since": start, "bound": {"items": 3}})

        def given_for(ident: reader.Value, by: str = "Ren", **each: str) -> reader.Block:
            listed: list[reader.Value] = [
                {"item": name.lstrip("i"), "verdict": verdict, "words": "as said"}
                for name, verdict in each.items()]
            return {"batch": reader.as_text(ident), "by": by, "verdicts": listed}

        print("\nThe exit a role reads:")
        code, _answer = run(_resolved(repo, None), _NoTracker(), repo, "decide")
        check_that("⛔ a project stating nothing exits 3, before any tracker is asked", code == 3,
                   code)
        code, _answer = run(wide, board, repo, "decide")
        check_that("nothing landed exits 4", code == 4, code)
        oldest = land2("one", "1")
        land2("two", "2")
        code, _answer = run(wide, board, repo, "decide")
        check_that("a batch still open exits 4", code == 4, code)
        land2("three", "3")
        land2("tidy the build", None)
        code, closed = run(wide, board, repo, "decide")
        check_that("⛔ a closed batch whose ask is owed exits 0", code == 0, (code, closed))
        check_that("⛔ a batch is named by its item-naming landings, whatever landed after them",
                   reader.as_text(closed["batch"]).startswith(oldest[:12])
                   and len(reader.as_blocks(closed["unitemed"])) == 1, closed["batch"])
        code, marked2 = run(wide, board, repo, "asked", ident=reader.as_text(closed["batch"]))
        check_that("⛔ and is marked asked under the name `decide` gave it", code == 0, marked2)
        code, _answer = run(wide, board, repo, "decide")
        check_that("⛔ a batch asked and waiting exits 5", code == 5, code)
        code, refusal = run(wide, board, repo, "asked", ident="0000..1111")
        check_that("⛔ a refusal exits 1", code == 1 and "refused" in refusal, (code, refusal))
        board.composes = False
        code, unread = run(wide, board, repo, "decide")
        check_that("⛔ a tracker composing no reference, with no title form, exits 2 as unread "
                   "and never as an empty batch",
                   code == 2 and "not an empty batch" in reader.as_text(unread["unread"]),
                   (code, unread))
        board.composes = True
        code, stranger = run(wide, board, repo, "checklist", bodies={"item-one": "## Evidence\n"})
        check_that("⛔ a body handed over for an item the batch does not hold is refused",
                   code == 1 and "item-one" in reader.as_text(stranger["refused"]), stranger)

        print("\nA record a failed write left part-way:")
        whole2 = closed["batch"]
        code, broken = run(wide, board, repo, "record",
                           verdicts=given_for(whole2, "Ren\n- verdict: passed", i1=FAILED,
                                              i2=PASSED, i3=PASSED))
        check_that("⛔ a giver's name carrying a line break is refused, nothing written",
                   code == 1 and "line break" in reader.as_text(broken["refused"])
                   and not any(reader.as_text(c["body"]).startswith(VERDICT_MARK)
                               for held_on in board.comments.values() for c in held_on), broken)
        board.refuses_comments_on.add("2")
        code, _answer = run(wide, board, repo, "record",
                            verdicts=given_for(whole2, i1=FAILED, i2=PASSED, i3=PASSED))
        code_after, partway = run(wide, board, repo, "decide")
        check_that("⛔ a write that failed part-way exits 2, and the items it did not reach are "
                   "owed their record, not read as answered",
                   code == 2 and reader.as_blocks(partway["owed"]) == [
                       {"item": "2", "batch": whole2, "owes": RECORD},
                       {"item": "1", "batch": whole2, "owes": RECORD}], (code, partway["owed"]))
        board.refuses_comments_on.clear()
        code, changed = run(wide, board, repo, "record",
                            verdicts=given_for(whole2, i1=FAILED, i2=PASSED, i3=FAILED))
        check_that("⛔ finishing it with a verdict already recorded stated differently is refused",
                   code == 1 and "not rewritten" in reader.as_text(changed["refused"]), changed)
        code, finished = run(wide, board, repo, "record",
                             verdicts=given_for(whole2, i1=FAILED, i2=PASSED, i3=PASSED))
        check_that("⛔ the same file handed over again finishes the batch under its own name, "
                   "writing only what was missing",
                   code == 0 and [r["item"] for r in reader.as_blocks(finished["items"])]
                   == ["2", "1"] and len(board.comments["3"]) == 2, (code, finished))
        land2("four", "4")
        code, later2 = run(wide, board, repo, "decide")
        code, blocked = run(wide, board, repo, "record",
                            verdicts=given_for(later2["batch"], i4=PASSED))
        check_that("⛔ a later batch is not recorded while an earlier failure is owed its follow-up",
                   code == 1 and "item 1 owes `file`" in reader.as_text(blocked["refused"]),
                   blocked)
        code, _answer = run(wide, board, repo, "follow", item="1", filed="9")
        code, unblocked = run(wide, board, repo, "record",
                              verdicts=given_for(later2["batch"], i4=PASSED))
        check_that("and is recorded once it has been", code == 0, unblocked)
        _ = code_after

    escaped_row = evidence("## Evidence\n\n| Criterion | Reading | Command |\n|---|---|---|\n"
                           "| C1: a \\| b | passing | `grep a\\\\.b f` |\n")
    check_that("⛔ a cell is read back with the render's backslash and pipe escapes both undone",
               reader.as_blocks(escaped_row["rows"])[0]
               == {"criterion": "C1: a | b", "reading": "passing", "command": "`grep a\\.b f`"},
               escaped_row)

    print(f"\n{'FAILED' if failures else 'passed'}: {failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
