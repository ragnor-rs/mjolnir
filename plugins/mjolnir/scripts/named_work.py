#!/usr/bin/env python3
"""Hold what a role puts to the person to naming work by its number and its title.

The rule is `schema.md § 8 -> What a reply says below the opening, and where the rest goes`: an
item, a change or a branch put to the person is never named by its number alone, and the forms
that tell a change from an item are stated there too. Both are cited and not restated here. What
this module adds is the grammar that reads those forms in prose, which the surface does not carry,
stated at the functions that use it.

Two readers of it:

- **The question, before it is put.** A `PreToolUse` hook on the harness's question tool refuses a
  question naming work by number with no title anywhere in it. The question is where the person
  chooses the work, and a refusal there reaches the writer before the person sees anything, at no
  cost of a further reply -- the opposite of a check after a reply, whose cost § 8's record
  measured.
- **Anything else a role is about to pass on** -- a carrier's output, a reply drafted to a file --
  through `check --file`, which exits 1 naming each bare reference.

⛔ **A reference counts as named where any occurrence of it in the same text carries its title**,
since a question names an item once in its text and again in a short option label, and a reply
names it once and then by number. ⚠️ So a reference titled once and later meant as another item
is missed; the person reading it covers that. A change is read by the three forms § 8 states, and
a refusal names each reference under the part of its naming it misses: its title, or, for a change
whose title is present, the item it is for or § 8's words that it has none. Those words are held
against the change's body and branch, read on the host at the address the question gives.

Measured on 2026-12-15 over every question this repository's sessions had put: 302 of 330 named
work by number alone, nearly all a change offered for merge by its number with no title of its
own. The false shapes found there and by the review's critic are excluded below: a version or a
time after an act (*finish 0.2.0*, *start 10:30*), a count after one (*start 2 agents*, though
never a number written with `#`), and a colour in an option's preview. A position in a list
written as an item (*item 8 is blocked by 1 and 2*) cannot be told from a tracker's item by
grammar, so it is refused, and the refusal tells the role to reword it.

**A second reading, on the question alone: a design question carries its rejection.** The rule is
`schema.md § The loop -> A design question carries an option rejecting every proposal, and a closed
question none`, cited and not restated: it fixes the kind's mark and the rejection's, and the hook
reads those two declarations where it puts them and no wording. A declared design question without
its rejection is refused, named. ⚠️ A question that declares no kind is admitted, however its
wording reads, and so is one whose options or last label the hook cannot read: the kind is never
guessed, a question can be asked again, and a role that forgets to declare is not caught here. The
refusals are independent, and one answer names each that stands.

**A third reading, on the question alone: no option offers to file found work.** The rule is
`schema.md § Nothing is deferred -> What holds found work to its item`, and the reading is
`found_work.question_refusal`'s: while the session holds an item, or has landed one, a question
offering to file work as an item of its own, or to leave it, is refused, named.

**A fourth reading, across a call's questions: one that can end the work is put alone.** The rule is
`schema.md § The loop -> A question that can end the work is put alone, and before the rest`, cited
and not restated: it fixes the mark a header ends with, and a call putting a question so marked
beside any other is refused, naming it. ⚠️ An unmarked question is admitted, whatever its options
offer: a false match on wording would refuse a live question.

**A fifth reading, on the question alone: no question offers the merge beside a check a person
answers.** The rule is `schema.md § 7 -> A done check a person answers holds the merge before the ask
does`, and the reading is `merge_offer.question_refusal`'s. The one question that carries both is the
merge offer that module composes, and it passes all five unread, its facts held to the first reading
when it was composed.

⛔ **One more question passes all five unread: the one the filing check writes itself**, over words the
person typed (`found_work.is_its_question`). Its options offer to file by design, and it quotes a
request's titles and a message as they stand, a bare number in them included. It is told by equality with what
the check composes, so a role's own menu shaped like it is read as any other.

⛔ **And so does the one a release's announcement is put by** (`announce.is_its_question`). It shows
the changelog entry as it stands, an item's bare number in it included, and is told by equality
with the question `announce.py compose` kept.

Usage:
    named_work.py hook                 read a PreToolUse payload on stdin, answer on stdout
    named_work.py check --file PATH [--root DIR]
                                       name each bare reference; exit 1 where there is one
    named_work.py --self-test
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
import tempfile
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Optional, Protocol

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from _item_names import (  # noqa: E402
    CITATION, NO_ISSUE, UNREAD, bare, misplaced, named, occurrences, project_key, refusal,
    title_part, titled_text, unnamed, without_issue,
)

if TYPE_CHECKING:
    from _leases import HostRun

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all.
CARRIER_CLASS = "guard"

ANCHOR = "what-a-reply-says-below-the-opening-and-where-the-rest-goes"
DESIGN_CITATION = ("schema § The loop → A design question carries an option rejecting every "
                   "proposal, and a closed question none")
DESIGN_ANCHOR = ("a-design-question-carries-an-option-rejecting-every-proposal-and-a-closed-"
                 "question-none")
ENDING_CITATION = ("schema § The loop → A question that can end the work is put alone, and before "
                   "the rest")
ENDING_ANCHOR = "a-question-that-can-end-the-work-is-put-alone-and-before-the-rest"
SURFACE = HERE.parent / "config" / "schema.md"
CARRIER = HERE.parent / "hooks" / "hooks.json"

# The harness's question tool, the one act by which a person is asked to choose.
QUESTION_TOOL = "AskUserQuestion"


def _block(value: object) -> dict[str, object]:
    """`value` where it is a mapping, else an empty one."""
    if isinstance(value, dict):
        pairs: dict[str, object] = value
        return pairs
    return {}


def _items(value: object) -> list[object]:
    """`value` where it is a list, else an empty one."""
    if isinstance(value, list):
        listed: list[object] = value
        return listed
    return []


def references(text: str, key: Optional[str] = None) -> dict[str, bool]:
    """Each work reference the text makes, in order, and whether it is named as § 8 asks."""
    missing = {one.identifier for one in unnamed(text, key)}
    return {one.identifier: one.identifier not in missing for one in occurrences(text, key)}


# ---- the question --------------------------------------------------------------------------


def question_text(tool_input: Mapping[str, object]) -> str:
    """Every string the question tool shows the person as prose, one to a line.

    ⚠️ An option's `preview` is left out: it carries a mockup or a code snippet, where `#333` is a
    colour rather than work, and code is not read anywhere else here either.
    """
    said: list[str] = []
    for asked in _items(tool_input.get("questions")):
        question = _block(asked)
        fields = [question.get("question"), question.get("header")]
        for offered in _items(question.get("options")):
            option = _block(offered)
            fields.extend(option.get(name) for name in ("label", "description"))
        said.extend(value for value in fields if isinstance(value, str))
    return "\n".join(said)


# The two marks the design question's subsection fixes, each read where it puts it (DESIGN_ANCHOR).
_DESIGN_KIND = re.compile(r"Design\b")
_REJECTION = re.compile(r"(?i)none\b")


def declared_design(question: Mapping[str, object]) -> bool:
    """Whether the question's `header` carries the design question's mark (DESIGN_ANCHOR).

    ⚠️ A header that is absent or not a string declares nothing, so the question reads as closed.
    """
    header = question.get("header")
    return isinstance(header, str) and bool(_DESIGN_KIND.match(header.strip()))


def carries_rejection(question: Mapping[str, object]) -> Optional[bool]:
    """Whether the question's last option carries the rejection's mark (DESIGN_ANCHOR).

    ⚠️ None where the options or the last label cannot be read -- not a list, empty, or a label
    that is no string -- which the hook admits, as it admits any payload it cannot read.
    """
    offered = _items(question.get("options"))
    label = _block(offered[-1]).get("label") if offered else None
    if not isinstance(label, str):
        return None
    return bool(_REJECTION.match(label.strip()))


def missing_rejection(tool_input: Mapping[str, object]) -> list[str]:
    """Each declared design question without its rejection, named by its header and its text."""
    found: list[str] = []
    for asked in _items(tool_input.get("questions")):
        question = _block(asked)
        if declared_design(question) and carries_rejection(question) is False:
            text = question.get("question")
            found.append(f'"{question.get("header")}"'
                         + (f' ("{text}")' if isinstance(text, str) and text else ""))
    return found


# The mark an ending question's subsection fixes, at the end of the header (ENDING_ANCHOR).
_ENDING_MARK = re.compile(r"(?i)(?:^|\W)go\?$")


def declared_ending(question: Mapping[str, object]) -> bool:
    """Whether the question's `header` ends with the ending question's mark (ENDING_ANCHOR).

    ⚠️ A header that is absent or not a string declares nothing, and the options are never read.
    """
    header = question.get("header")
    return isinstance(header, str) and bool(_ENDING_MARK.search(header.strip()))


def joined_ending(tool_input: Mapping[str, object]) -> list[str]:
    """Each declared ending question that shares its call, named by its header and its text."""
    questions = [_block(asked) for asked in _items(tool_input.get("questions"))]
    if len(questions) < 2:
        return []
    found: list[str] = []
    for question in questions:
        if declared_ending(question):
            text = question.get("question")
            found.append(f'"{question.get("header")}"'
                         + (f' ("{text}")' if isinstance(text, str) and text else ""))
    return found


def _project_root(cwd: Optional[str]) -> Optional[str]:
    """The root the event's configuration is stated at (§ 7), or None where it states none.

    ⛔ One root for both readings the hook takes, whether a configuration is stated and which key
    the tracker writes, so a question asked from a subdirectory reads the project's key too.
    """
    try:
        import config  # noqa: PLC0415 -- the path is set at the top
        root = config.hook_root(cwd)
        return root if config.configured(root) else None
    except Exception:  # noqa: BLE001 -- an unreachable reader answers none, the silent direction
        return None


def _deny(reason: str) -> dict[str, object]:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                   "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


def _filing_refusal(payload: Mapping[str, object]) -> Optional[str]:
    """What `found_work` refuses the question for, or None. ⚠️ A reading that fails lets the
    question through, as an unreadable payload does: the port still holds the filing itself."""
    try:
        import found_work  # noqa: PLC0415 -- the path is set at the top
        return found_work.question_refusal(payload)
    except Exception:  # noqa: BLE001 -- a hook that raises would stop every question
        return None


def _is_the_checks_own(payload: Mapping[str, object]) -> bool:
    """Whether the question is the filing check's own. ⚠️ A reading that fails says no, so the
    question is read as any other."""
    try:
        import found_work  # noqa: PLC0415 -- the path is set at the top
        return found_work.is_its_question(payload)
    except Exception:  # noqa: BLE001 -- a hook that raises would stop every question
        return False


def _offer_reading(tool_input: Mapping[str, object]) -> tuple[bool, Optional[str]]:
    try:
        import merge_offer  # noqa: PLC0415 -- the path is set at the top
        return (merge_offer.read_offer(tool_input) is not None,
                merge_offer.question_refusal(tool_input))
    except Exception:  # noqa: BLE001 -- a hook that raises would stop every question
        return False, None


def _is_the_coverage_question(tool_input: Mapping[str, object]) -> bool:
    if "\nReading: " not in question_text(tool_input):
        return False
    try:
        import covers  # noqa: PLC0415 -- the path is set at the top
        return covers.read_question(tool_input) is not None
    except Exception:  # noqa: BLE001 -- a hook that raises would stop every question
        return False


def _is_the_announcements_own(tool_input: Mapping[str, object], root: Optional[str]) -> bool:
    if root is None or "\nApproval: " not in question_text(tool_input):
        return False
    try:
        import announce  # noqa: PLC0415 -- the path is set at the top
        return announce.is_its_question(tool_input, root)
    except Exception:  # noqa: BLE001 -- a hook that raises would stop every question
        return False


def _is_the_mjolnir_bugs_own(tool_input: Mapping[str, object], root: Optional[str]) -> bool:
    if "\nApproval: " not in question_text(tool_input):
        return False
    try:
        import leads  # noqa: PLC0415 -- the path is set at the top
        return leads.is_its_question(tool_input, root or ".")
    except Exception:  # noqa: BLE001 -- a hook that raises would stop every question
        return False


def _held_against_the_change(text: str, key: Optional[str], host: Optional[HostRun],
                             clock: Callable[[], float]) -> tuple[list[str], list[str]]:
    refused: list[str] = []
    notes: list[str] = []
    said = without_issue(text, key)
    if not said:
        return refused, notes
    import _change_issue as change_issue  # noqa: PLC0415 -- the path is set at the top
    from _leases import HOST_TIMEOUT  # noqa: PLC0415

    until = clock() + HOST_TIMEOUT
    for identifier in said:
        pages = change_issue.pages_of(text, identifier)
        if not pages:
            notes.append(change_issue.unread(identifier, "the question gives no address of it that "
                                             "this hook can read"))
        for page in pages:
            left = int(until - clock())
            try:
                found, why = (change_issue.read(page, left, key, host) if left > 0
                              else ([], "no time was left to read it"))
            except Exception as error:  # noqa: BLE001 -- a hook that raises would stop every question
                found, why = [], f"{type(error).__name__} while reading it"
            if why:
                notes.append(change_issue.unread(identifier, why))
            if found:
                refused.append(change_issue.contradiction(identifier, found, "This question"))
    return refused, notes


def answer(payload: Mapping[str, object], key: Optional[str] = None,
           configured: Optional[bool] = None, host: Optional[HostRun] = None,
           clock: Callable[[], float] = time.monotonic) -> dict[str, object]:
    """The `PreToolUse` answer: a refusal where the question names work by number alone, where a
    declared design question carries no option rejecting every proposal, where a question declared
    able to end the work shares its call, where an option offers to file work found under the
    session's item, or where one offers the merge beside a check a person answers.

    ⛔ Silent in a project that states no configuration (§ 7), and on any other tool. ⚠️ A
    payload it cannot read lets the question through: the question is not a safety boundary,
    and refusing every question over an unreadable payload would stop the person being asked.
    """
    if payload.get("tool_name") != QUESTION_TOOL:
        return {}
    cwd = payload.get("cwd")
    root = _project_root(cwd if isinstance(cwd, str) else None)
    if not (configured if configured is not None else root is not None):
        return {}
    if _is_the_checks_own(payload):
        return {}
    tool_input = _block(payload.get("tool_input"))
    composed, bundled = _offer_reading(tool_input)
    if (composed or _is_the_coverage_question(tool_input)
            or _is_the_announcements_own(tool_input, root)
            or _is_the_mjolnir_bugs_own(tool_input, root)):
        return {}
    text = question_text(tool_input)
    key = key if key is not None else project_key(root)
    found = unnamed(text, key)
    unrejected = missing_rejection(tool_input)
    reasons: list[str] = []
    if found:
        reasons.append(refusal(found, "This question"))
    stray = misplaced(text, "This question", key)
    if stray:
        reasons.append(stray)
    contradicted, unread = _held_against_the_change(text, key, host, clock)
    reasons.extend(contradicted)
    if unrejected:
        reasons.append(
            f"A design question carries no option rejecting every proposal: "
            f"{', '.join(unrejected)}. Its header declares it a design question, and its last "
            f"option's label does not open with `None` ({DESIGN_CITATION}). Add the rejection as "
            "the last option, worded for the question -- `None of these: look further` -- with "
            "its cost."
        )
    joined = joined_ending(tool_input)
    if joined:
        reasons.append(
            f"A question that can end the work shares its call: {', '.join(joined)}. Its header "
            f"declares that one of its answers ends the work ({ENDING_CITATION}). Put it alone "
            "first, and the others only after an answer that carries the work on."
        )
    filing = _filing_refusal(payload)
    if filing:
        reasons.append(filing)
    if bundled:
        reasons.append(bundled)
    if not reasons:
        return {"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                       "additionalContext": " ".join(unread)}} if unread else {}
    return _deny(" ".join(reasons) + " Then ask the question again.")


class Readable(Protocol):
    def read(self) -> str: ...


def hook(source: Readable) -> str:
    try:
        loaded: object = json.loads(source.read())
    except ValueError:
        return ""
    said = answer(_block(loaded))
    return json.dumps(said) if said else ""


# ---- the suite. Each rule is first shown a planted violation it must redden on. ----


def _payload(*options: str, question: str = "Which work does this start take?",
             tool: str = QUESTION_TOOL, preview: str = "") -> dict[str, object]:
    listed: list[object] = [{"label": one, "description": "", "preview": preview}
                            for one in options]
    asked: dict[str, object] = {"question": question, "header": "Item", "options": listed,
                                "multiSelect": False}
    return {"tool_name": tool, "cwd": "/nowhere", "tool_input": {"questions": [asked]}}


def _reason(said: Mapping[str, object]) -> str:
    reason = _block(said.get("hookSpecificOutput")).get("permissionDecisionReason")
    return reason if isinstance(reason, str) else ""


def _refused(said: Mapping[str, object]) -> bool:
    return _block(said.get("hookSpecificOutput")).get("permissionDecision") == "deny"


def _registered(carrier: Path) -> bool:
    """Whether the carrier registers `named_work.py hook` on PreToolUse matched on the question."""
    try:
        loaded: object = json.loads(carrier.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    for listed in _items(_block(_block(loaded).get("hooks")).get("PreToolUse")):
        entry = _block(listed)
        if entry.get("matcher") != QUESTION_TOOL:
            continue
        for one in _items(entry.get("hooks")):
            args = [str(arg) for arg in _items(_block(one).get("args"))]
            if len(args) == 2 and args[0].endswith("/named_work.py") and args[1] == "hook":
                return True
    return False


def _unit(surface: str, anchor: str) -> str:
    """The surface's unit under the heading whose anchor is `anchor`, or empty."""
    lines = surface.splitlines()
    starts = [at for at, line in enumerate(lines) if line.startswith("#")]
    for at, end in zip(starts, starts[1:] + [len(lines)]):
        slug = re.sub(r"[^\w\s-]", "", lines[at].lstrip("#").strip().lower().replace("`", ""))
        if slug.replace(" ", "-") == anchor:
            return "\n".join(lines[at:end])
    return ""


def _listed_after(reason: str, opening: str) -> list[str]:
    """The references a refusal lists after `opening`, up to the full stop closing the list."""
    at = reason.find(opening)
    if at < 0:
        return []
    return [one.strip() for one in reason[at + len(opening):].split(".", 1)[0].split(",")]


def _under_title(reason: str) -> list[str]:
    return _listed_after(reason, "names work by number alone: ")


def _under_item(reason: str) -> list[str]:
    return (_listed_after(reason, "whose item is missing: ")
            or _listed_after(reason, "whose item is missing or untitled: "))


def _names_missing_item(reason: str, identifier: str) -> bool:
    """Whether the refusal names `#identifier` as a change missing its item, and only so."""
    shown = f"#{identifier}"
    return (shown in _under_item(reason) and shown not in _under_title(reason)
            and f'PR {shown} "Its title", for #' in reason and CITATION in reason)


def _states_change_forms(unit: str) -> bool:
    """Whether § 8's unit states the three forms that tell a change from an item."""
    return all(phrase in unit for phrase in ("change noun", "merge act", "address on the host"))


def _states_rejection(unit: str) -> bool:
    """Whether the design question's unit states the rejection's mark and names this carrier."""
    return "opens with the word `None`" in unit and "named_work.py" in unit


def _states_ending(unit: str) -> bool:
    """Whether the ending question's unit states the mark and names this carrier."""
    return "ends with `go?`" in unit and "named_work.py" in unit


def _hold_filing(check: Callable[[str, bool, str], None], key: str) -> None:
    """The measured questions offering to file found work, put while an item is held and after it
    landed; and the questions about the work itself, which must still reach the person."""
    import subprocess  # noqa: PLC0415 -- the suite alone builds a repository

    import _test_transcripts as shapes  # noqa: PLC0415
    import _test_fixtures as fixtures  # noqa: PLC0415
    import holder  # noqa: PLC0415

    scratch = Path(tempfile.mkdtemp())
    checkout, tree = fixtures.plant_repository(scratch)
    holder.record(tree, "session-a")
    typed = "file an issue for the export bug"
    transcript = shapes.write_transcript(scratch / "t.jsonl", [shapes.prompt(typed)])

    def put(tool_input: dict[str, object], session: str = "session-a") -> dict[str, object]:
        return answer({"tool_name": QUESTION_TOOL, "cwd": str(checkout), "session_id": session,
                       "transcript_path": str(transcript), "tool_input": tool_input},
                      key=key, configured=True)

    module = sys.modules[__name__]
    for state in ("held", "landed"):
        print(f"\nQuestions offering to file found work, the session's item {state}:")
        for options in shapes.MEASURED:
            said = put(shapes.question(*options))
            check(f"{' / '.join(options)}: refused, naming the item",
                  _refused(said) and "belongs to item 7" in _reason(said), json.dumps(said))
            check("and admitted for a session that took no item",
                  put(shapes.question(*options), "session-b") == {}, "refused")
        for label, tool_input in (
            ("ways of doing the work under the item",
             shapes.question("Fix it in the reader", "Fix it in the writer")),
            ("a merge ask", shapes.question("Merge now", "Later: leave the PR open")),
            ("the filing the person typed a request for, quoted", shapes.question(
                "File it as one item", "File it as two", text=f'You asked to "{typed}". Which?')),
        ):
            said = put(tool_input)
            check(f"{label}: admitted", said == {}, json.dumps(said))
        kept: object = getattr(module, "_filing_refusal")
        setattr(module, "_filing_refusal", _no_refusal)
        planted = put(shapes.question(*shapes.MEASURED[0]))
        setattr(module, "_filing_refusal", kept)
        check("with the reading planted away the measured question passes (so it is what refuses)",
              planted == {}, json.dumps(planted))
        if state == "held":
            subprocess.run(["git", "-C", str(checkout), "worktree", "remove", "--force", str(tree)],
                           check=True, capture_output=True)


def _hold_offer(check: Callable[[str, bool, str], None], key: str) -> None:
    import merge_offer  # noqa: PLC0415 -- the path is set at the top
    import try_it  # noqa: PLC0415

    def put(tool_input: Mapping[str, object]) -> dict[str, object]:
        return answer({"tool_name": QUESTION_TOOL, "cwd": "/nowhere", "tool_input": {**tool_input}},
                      key=key, configured=True)

    print("\nThe merge beside a check a person answers:")
    planted = _block(_payload("Merge now", "Later", question=try_it.RUN_ASK)["tool_input"])
    said = put(planted)
    check("refused, naming the offer", _refused(said) and "merge_offer.py" in _reason(said),
          json.dumps(said))
    offer = merge_offer.its_question("an-owner/a-repository#7", "a" * 40,
                                     "Observed: take 4 answered 201.")
    said = put(offer)
    check("the composed offer: admitted, a run's own numbers in it included", said == {},
          json.dumps(said))
    said = put(merge_offer.reworded(offer, merge_offer.LATER, "Not yet"))
    check("and refused once reworded", _refused(said) and "reworded" in _reason(said),
          json.dumps(said))
    for label, tool_input in (
        ("the check put alone", _payload("It works", "It does not", question=try_it.RUN_ASK)),
        ("a plain merge ask", _payload("Merge now", "Later", question="Merge it?")),
    ):
        said = put(_block(tool_input["tool_input"]))
        check(f"{label}: admitted", said == {}, json.dumps(said))


def _states_no_issue(unit: str) -> bool:
    return (f"`{NO_ISSUE}`" in unit and "merge_offer.py compose" in unit
            and "the statement went unread" in unit)


def _hold_no_issue(check: Callable[[str, bool, str], None], key: str) -> None:
    import subprocess  # noqa: PLC0415

    import _change_issue as change_issue  # noqa: PLC0415 -- the path is set at the top
    from _leases import HOST_TIMEOUT  # noqa: PLC0415
    from unittest import mock  # noqa: PLC0415

    pages = f"https://{change_issue.GITHUB}/o/r/pull"
    page = f"{pages}/108"
    titled = f'PR #108 "Version 1" ({page})'
    words = f"{titled}, {NO_ISSUE}"
    module = sys.modules[__name__]

    def changed(body: object = "Notes.", branch: object = "release/1.0") -> str:
        head: dict[str, object] = {"ref": branch, "sha": "a" * 40}
        held: dict[str, object] = {"body": body, "head": head}
        return json.dumps(held)

    def says_nothing(_text: str, _key: Optional[str] = None) -> list[str]:
        return []

    def reads_nothing(_text: str, _key: Optional[str], _host: Optional[HostRun],
                      _clock: Callable[[], float]) -> tuple[list[str], list[str]]:
        return [], []

    def put(text: str, out: str = changed(), code: int = 0,
            host: Optional[HostRun] = None) -> dict[str, object]:
        return answer(_payload("Merge now", "Later", question=text), key=key, configured=True,
                      host=host or (lambda _args, _seconds: (code, out)))

    def context(said: Mapping[str, object]) -> str:
        block = _block(said.get("hookSpecificOutput"))
        noted = block.get("additionalContext")
        return noted if isinstance(noted, str) and "permissionDecision" not in block else ""

    print("\nA change with no issue behind it, said in the words § 8 states:")
    grouped = f"Change:\n- {titled}\n- No issue is\n  behind this change\n\nMerge it?"
    other = f'PR #109 "Fix the reader" ({pages}/109)'
    two = f'{words}. {other}, for #100 "The reader fails"'
    for label, text in (("on one line", f"{words}: merge it?"), ("laid out in groups", grouped),
                        ("beside a change with its item titled", two),
                        ("with another change quoted in its title",
                         f'PR #108 "Revert PR 99" ({page}), {NO_ISSUE}')):
        said = put(text)
        check(f"{label}: admitted", said == {}, json.dumps(said))
    with mock.patch.object(sys.modules["_item_names"], "without_issue", says_nothing):
        said = put(f"{words}: merge it?")
    check("with the reading of the words planted away the same question is refused",
          _names_missing_item(_reason(said), "108"), json.dumps(said))
    for label, text in (
        ("without the words", f"{titled}: merge it?"),
        ("the words before the change is named", f"Since {NO_ISSUE}: {titled}, merge it?"),
        ("the words inside a quoted title", f'PR #108 "Say {NO_ISSUE}" ({page}): merge it?'),
        ("the words in a title that wraps", f'PR #108 "Say\n{NO_ISSUE}" ({page}): merge it?'),
        ("the words quoted within a title",
         f'PR #108 "The form "{NO_ISSUE}" is refused" ({page}): merge it?'),
        ("the words in a title with an apostrophe",
         f"PR #108 'Don't say {NO_ISSUE} twice' ({page}): merge it?"),
        ("the words in code", f"{titled}, `{NO_ISSUE}`: merge it?"),
        ("a change named only in quotes, with none beside it", 'Merge "PR #108"?'),
        ("the words after another titled change", f"{titled}, then {other}, {NO_ISSUE}: merge both?"),
    ):
        said = put(text)
        check(f"{label}: refused for its item", _under_item(_reason(said)) == ["#108"],
              json.dumps(said))
    said = put(f"{words}. {other}: merge both?")
    check("a change that says it has none is no item for the one beside it",
          _under_item(_reason(said)) == ["#109"], json.dumps(said))
    said = put(f'No issue is behind this change:\n- {titled}\n- follows #100 "The reader fails"')
    check("the words before any change, beside a titled item: refused, saying where they go",
          _refused(said) and "before it names any change" in _reason(said), json.dumps(said))
    said = put(f'Take #100 "The reader fails", where {NO_ISSUE}?')
    check("and in a question that names no change they are read as prose", said == {},
          json.dumps(said))

    print("\nThe words over a change that names an issue:")
    for label, out, fragments in (
        ("a closing reference in its body", changed("It works.\n\nCloses #12"),
         ("`Closes #12`", 'for #12 "')),
        ("a branch cut for an item", changed(branch="feature/12-x"), ("`feature/12-x`", "for #12")),
        ("a branch cut for a keyed item", changed(None, "feature/KEY-7-x"), ("for KEY-7",)),
        ("a closing reference to a keyed item", changed("Closes KEY-7"), ("`Closes KEY-7`",)),
        ("a closing reference after code", changed("```\nx\n```\n`y`\nCloses #12"),
         ("`Closes #12`",)),
        ("both", changed("Fixes o/other#3", "feature/12-x"),
         ("`Fixes o/other#3`", "`feature/12-x`", "correct its body, and rename its branch")),
    ):
        said = put(words, out)
        check(f"{label}: refused, naming it", _refused(said)
              and "no issue is behind #108, and the change names one" in _reason(said)
              and all(one in _reason(said) for one in fragments), json.dumps(said))
        with mock.patch.object(module, "_held_against_the_change", reads_nothing):
            check("and admitted with the reading of the change planted away", put(words, out) == {},
                  "refused")
    for body in ("It quotes `Closes #12`.", "<!-- Closes #12 -->", "```\nCloses #12\n```",
                 "~~~\nCloses #12\n~~~", "``Closes #12``", "A `span\ncloses #12` here."):
        said = put(words, changed(body))
        check(f"a body that closes nothing, {json.dumps(body)}: admitted", said == {},
              json.dumps(said))
    for branch in ("docs/2026-12-28-notes", "release/2026-12", "docs/UTF-8-names", "release/0.2.1",
                   "main"):
        said = put(words, changed(None, branch))
        check(f"a branch `{branch}` and no body: admitted", said == {}, json.dumps(said))

    print("\nA change with no title, and the refusal of a titled one:")
    untitled = f"Merge PR #108 ({page})"
    for label, text, told in (
        ("alone", untitled, True), ("with a titled item", f'{untitled}, for #100 "An item"', True),
        ("with the words", f"{untitled}, {NO_ISSUE}", False),
    ):
        reason = _reason(put(text))
        check(f"{label}: refused for its title" + ("" if told else ", and not told to name an item"),
              _under_title(reason) == ["#108"] and _under_item(reason) == []
              and ("for #<m>" in reason) is told, reason)
    both = ('`PR #108 "Its title", for #<m> "The item\'s title"`',
            f'`PR #108 "Its title", {NO_ISSUE}`')

    def shows_both(reason: str) -> bool:
        return all(one in reason for one in both)

    reason = _reason(put(f"{titled}: merge it?"))
    check("a titled change with no item: both repairs are shown", shows_both(reason), reason)
    check("and a planted refusal showing the first alone does not pass",
          not shows_both(reason.replace(both[1], "")), reason)

    print("\nThe words over a change that could not be read:")

    def times_out(_args: list[str], seconds: int) -> tuple[int, str]:
        raise subprocess.TimeoutExpired("gh", seconds)

    def raises(_args: list[str], _seconds: int) -> tuple[int, str]:
        raise OSError("no client")

    for label, said in (
        ("no address", put(f'PR #108 "Version 1", {NO_ISSUE}')),
        ("a time-out", put(words, host=times_out)), ("a failed call", put(words, code=1)),
        ("an answer that does not parse", put(words, "{")),
        ("an answer with no branch name", put(words, changed(branch=None))),
        ("a reader that raises", put(words, host=raises)),
    ):
        noted = context(said)
        check(f"{label}: admitted, and the session is told that it went unread",
              "#108 went unread" in noted and CITATION in noted, json.dumps(said))

    calls: list[tuple[list[str], int]] = []
    now = [0.0]

    def counting(args: list[str], seconds: int) -> tuple[int, str]:
        calls.append((args, seconds))
        now[0] += 3
        return 0, changed()

    def timed(text: str) -> dict[str, object]:
        return answer(_payload("Merge now", question=text), key=key, configured=True,
                      host=counting, clock=lambda: now[0])

    timed(f'{titled}, for #100 "An item"')
    check("a question without the words reads nothing on the host", not calls, str(calls))
    several = "\n".join(f'PR #{one} "Version {one}" (https://a-host/o/r/pull/{one}), {NO_ISSUE}'
                        for one in (1, 2, 3))
    noted = context(timed(several))
    check("several reads share one time limit, and one with no time left is said to be unread",
          [one[1] for one in calls] == [HOST_TIMEOUT, HOST_TIMEOUT - 3] and "#3 went unread" in noted
          and "#1 went" not in noted, f"{calls} {noted}")
    check("a host other than github.com is named to the client",
          calls[0][0] == ["api", "--hostname", "a-host", "repos/o/r/pulls/1"], str(calls))
    loaded: object = json.loads(CARRIER.read_text(encoding="utf-8"))
    limits = [_block(one).get("timeout")
              for entry in _items(_block(_block(loaded).get("hooks")).get("PreToolUse"))
              if _block(entry).get("matcher") == QUESTION_TOOL
              for one in _items(_block(entry).get("hooks"))]
    check("that limit is below the one hooks.json gives this hook",
          bool(limits) and all(isinstance(one, int) and HOST_TIMEOUT < one for one in limits),
          str(limits))
    check("a page is told from one whose number only opens the same way",
          change_issue.pages_of(f"{page}9 and {page}", "108")
          == [change_issue.Page("github.com", "o/r", "108")], "")


def _hold_its_question(check: Callable[[str, bool, str], None], key: str) -> None:
    """The filing check's own question, over titles and a message carrying bare numbers."""
    import _test_transcripts as shapes  # noqa: PLC0415
    import found_work  # noqa: PLC0415 -- the path is set at the top
    import _test_fixtures as fixtures  # noqa: PLC0415
    import holder  # noqa: PLC0415

    scratch = Path(tempfile.mkdtemp())
    checkout, tree = fixtures.plant_repository(scratch)
    holder.record(tree, "session-a")
    typed = "do the same for item 9"
    transcript = shapes.write_transcript(scratch / "t.jsonl", [shapes.prompt(typed)])

    def put(tool_input: dict[str, object]) -> dict[str, object]:
        return answer({"tool_name": QUESTION_TOOL, "cwd": str(checkout), "session_id": "session-a",
                       "transcript_path": str(transcript), "tool_input": tool_input},
                      key=key, configured=True)

    print("\nThe filing check's own question:")
    titles = ("Closing item 7 leaves #7 open", "Item 8 loses its label")
    own = found_work.its_question(titles, "a-tracker: OWNER/REPO", typed)
    said = put(own)
    check("admitted, the numbers in its titles and its message included", said == {},
          json.dumps(said))
    module = sys.modules[__name__]
    kept: object = getattr(module, "_is_the_checks_own")
    setattr(module, "_is_the_checks_own", _is_never_its_own)
    try:
        planted = put(own)
    finally:
        setattr(module, "_is_the_checks_own", kept)
    check("with the exemption planted away it is refused (so the exemption is what admits it)",
          _refused(planted), json.dumps(planted))
    one = _block(_items(own["questions"])[0])
    options = _items(one["options"])
    reworded: dict[str, object] = {**one, "options": [
        {**_block(options[0]), "label": "File it now"}, options[1]]}
    dropped = str(one["question"]).replace(f'Title: "{titles[1]}"\n', "")
    changes: tuple[tuple[str, dict[str, object]], ...] = (
        ("with one title of the two removed", {"questions": [{**one, "question": dropped}]}),
        ("with one option reworded", {"questions": [reworded]}),
        ("with a second question beside it", {"questions": [one, one]}),
        ("quoting words nobody typed",
         found_work.its_question(titles, "a-tracker: OWNER/REPO", "file them all")),
    )
    for label, changed in changes:
        check(f"refused {label}", _refused(put(changed)), json.dumps(put(changed)))


def _is_never_its_own(_payload: Mapping[str, object]) -> bool:
    return False


def _no_refusal(_payload: Mapping[str, object]) -> Optional[str]:
    return None


def self_test() -> int:
    failures = 0

    def check(label: str, held: bool, why: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'} {label}" + ("" if held else f" -- {why}"))
        if not held:
            failures += 1

    key = "KEY"
    print("Questions naming work by number alone, each of which must be refused:")
    for label, payload in (
        ("an option naming the ordering's candidate by number", _payload(
            "Take 4, the ordering's first candidate")),
        ("an option naming an item by hash", _payload("Take #4, the ordering's first candidate")),
        ("a question naming a change by number", _payload(
            "Yes", question="Land PR 598 before the release?")),
        ("a plan step echoed by number beside a titled option", _payload(
            'Take #12 "Fix the reader"', question="The plan says doing #59, then #12.")),
        ("a keyed item with no title", _payload(f"Take {key}-7")),
        ("a change named by its repository and number", _payload(
            "Yes", question="Merge owner/repo#472 now?")),
        ("the second of two changes a noun governs", _payload(
            "Yes", question='Land PRs 598 "Pace the waits" and 599?')),
        ("a reference formatted as code and nothing else", _payload("Take `#4` now?")),
        ("a change titled without the item it is for", _payload(
            "Yes", question='Land PR 598 "Pace the waits" before the release?')),
        ("a candidate taken by number and joined to another", _payload("Take 580 or 582")),
    ):
        said = answer(payload, key=key, configured=True)
        check(label, _refused(said), json.dumps(said))
    reason = _reason(answer(_payload("Take #4", "Take #9"), key=key, configured=True))
    check("the refusal names each bare reference and the rule",
          "#4" in reason and "#9" in reason and CITATION in reason, reason)

    print("\nA refusal names each reference under the part of its naming it misses:")
    change = _reason(answer(_payload("Yes", question='Check PR #108 "Title here", head 127a02c: '
                                     "ok?"), key=key, configured=True))
    check("a change titled with no item: named as missing its item, the admitted form shown",
          _names_missing_item(change, "108"), change)
    old = (f"This question names work by number alone: #108. A person reading the question "
           f"cannot tell what they are choosing between ({CITATION}). Put each one's title next "
           f'to it, quoted as the tracker or host holds it -- `#7 "Its title"`.')
    check("and a planted reason asking that change for a title is not read as naming its item",
          not _names_missing_item(old, "108"))
    mixed = _reason(answer(_payload("Yes", question='Take #4, or check PR #108 "Title here"?'),
                           key=key, configured=True))
    check("a payload missing both: #4 under the title, #108 under the item, neither under the "
          "other", _under_title(mixed) == ["#4"] and _names_missing_item(mixed, "108")
          and "#4" not in _under_item(mixed), mixed)
    beside = _reason(answer(_payload("Yes", question='Land PR 598 "Pace the waits" for #591?'),
                            key=key, configured=True))
    check("an untitled item beside a titled change: the item is asked for its title, and the "
          "change is not told its item is simply missing",
          _under_title(beside) == ["#591"] and "#598" in _under_item(beside)
          and "whose item is missing: " not in beside and "title it where it is already named"
          in beside, beside)
    check("the planted no-untitled case keeps the plain wording",
          "whose item is missing: #108" in change and "or untitled" not in change, change)
    listed = _reason(answer(_payload("Yes", question="The first item is ready; item 1 then item "
                                     "2."), key=key, configured=True))
    check("`item 1` is refused, and the refusal says a position in a list is reworded",
          _under_title(listed) == ["#1", "#2"] and "reword it" in listed
          and "`the first`" in listed, listed)
    for label, payload in (
        ("a change named by a merge act, titled, with no item", _payload(
            "Yes", question='Merge #108 "Title" into main now?')),
        ("a number written with # after an act is never a count", _payload(
            "Yes", question="Merge #108 into main now?")),
        ("a change named by its address, titled, with no item", _payload(
            "Yes", question='Review the change at https://host/o/r/pull/108 "Title"?')),
        ("an address beside a titled number, with no item", _payload(
            "Yes", question='Check #108 "Title here" (https://host/o/r/pull/108) ok?')),
    ):
        said = answer(payload, key=key, configured=True)
        check(label, _refused(said), json.dumps(said))
    for label, payload in (
        ("an address with its title and its item titled", _payload(
            "Yes", question='Check #108 "Title here" (https://host/o/r/pull/108), for #100 "The '
            'item" ok?')),
        ("a bare #N after any other word is held to its title alone", _payload(
            "Yes", question='Check #108 "Title here" (head 127a02c): ok?')),
        ("an item's address is no reference", _payload(
            "Yes", question="Read https://host/o/r/issues/108 first?")),
    ):
        said = answer(payload, key=key, configured=True)
        check(label, said == {}, json.dumps(said))
    planted_file = Path(tempfile.mkdtemp()) / "reply.md"
    planted_file.write_text('Opened PR #108 "T".\n', encoding="utf-8")
    printed = io.StringIO()
    saved, sys.stdout = sys.stdout, printed
    try:
        code = main(["check", "--file", str(planted_file), "--root", "/nowhere"])
    finally:
        sys.stdout = saved
    check("`check --file` names a change missing its item the same way, and exits 1",
          code == 1 and _names_missing_item(printed.getvalue(), "108"), printed.getvalue())

    print("\nQuestions naming work by number and title, each of which must pass:")
    for label, payload in (
        ("the title quoted after the number", _payload('Take #4 "Read the plan first"')),
        ("the title in curly quotes after a dash", _payload("Take #4 — “Read the plan first”")),
        ("the title before the number", _payload('Take "Read the plan first" (#4)')),
        ("the title said to be unread", _payload(f"Take #4 ({UNREAD}: the tracker said no)")),
        ("titled in the question, by number in a short label", _payload(
            "Take #4", question='Take #4 "Read the plan first", or other work?')),
        ("a change titled, with the item it is for titled", _payload(
            "Yes", question='Land PR 598 "Pace the waits" (closes #591 "Name the scripts")?')),
        ("the title in single quotes after a space", _payload("Take #4 'Read the plan first'")),
        ("a count after an act", _payload("Start 2 agents in parallel, or review 3 files first?")),
        ("a list of counts after an act", _payload("Start 2 or 3 agents?")),
        ("a time after an act", _payload("Start 10:30 tomorrow, or 14:00?")),
        ("a colour in an option's preview", _payload(
            "Dark", question="Which header style?", preview="h1 { color: #333; }")),
        ("a keyed item titled", _payload(f'Take {key}-7 "Bill per deliverable"')),
        ("numbers that name no work", _payload(
            "Step 2 of the plan", question="§ 12 says 3 things on 2026-12-11; see UTF-8.")),
        ("a release named after an act", _payload("Finish 0.2.0, cut it, then start Codex")),
        ("a number inside code", _payload("Run `gh issue view 4`")),
    ):
        said = answer(payload, key=key, configured=True)
        check(label, said == {}, json.dumps(said))
    check("a tool other than the question is never answered",
          answer(_payload("Take #4", tool="Bash"), key=key, configured=True) == {})
    check("a project that states no configuration is answered with nothing",
          answer(_payload("Take #4"), key=key, configured=False) == {})
    check("a payload that does not parse lets the question through",
          hook(io.StringIO("{not json")) == "")

    def asked(header: object, *labels: str,
              question: str = "Which reader should the cache use?") -> dict[str, object]:
        return {"question": question, "header": header, "multiSelect": False,
                "options": [{"label": one, "description": "", "preview": ""} for one in labels]}

    def put(*questions: dict[str, object]) -> dict[str, object]:
        return {"tool_name": QUESTION_TOOL, "cwd": "/nowhere",
                "tool_input": {"questions": list(questions)}}

    proposals = ("Redis", "In-process LRU", "No cache")
    rejection = "None of these: look further"
    print("\nDesign questions carrying no option rejecting every proposal, each to be refused:")
    alone = answer(put(asked("Design · cache", *proposals)), key=key, configured=True)
    check("a declared design question with no rejection", _refused(alone), json.dumps(alone))
    check("and the refusal names the question and cites the asking form's rule",
          '"Design · cache"' in _reason(alone) and DESIGN_CITATION in _reason(alone),
          _reason(alone))
    misplaced = answer(put(asked("Design · cache", rejection, *proposals)), key=key,
                       configured=True)
    check("a rejection listed first rather than last", _refused(misplaced),
          json.dumps(misplaced))
    second = answer(put(asked("Scope", "Yes", "No", question="Include the docs?"),
                        asked("Design · reader", *proposals, question="Which reader?")),
                    key=key, configured=True)
    check("of two questions, only the second lacking it: the second is named, not the first",
          _refused(second) and '"Design · reader"' in _reason(second)
          and '"Scope"' not in _reason(second), _reason(second))
    both = answer(put(asked("Design · take", "Take #4", "Take #9", question="Which first?")),
                  key=key, configured=True)
    check("a question naming work by number and lacking the rejection: both are named",
          _refused(both) and CITATION in _reason(both) and DESIGN_CITATION in _reason(both)
          and "#4" in _reason(both), _reason(both))

    print("\nQuestions the design reading admits, each of which must pass:")
    for label, payload in (
        ("a declared design question with the rejection last",
         put(asked("Design · cache", *proposals, rejection))),
        ("the rejection's opening word in any case",
         put(asked("Design · plan", "Approve this plan", "NONE: decline this plan"))),
        ("a closed question with no rejection", put(asked("Merge", "Merge now", "Hold"))),
        ("a question declaring no kind, though its wording reads as a design question",
         put(asked("Architecture", "A layered reader", "An event reader", "A plain function",
                   question="Which architecture should the reader use?"))),
        ("a header that is not a string declares nothing", put(asked(7, *proposals))),
        ("a header opening with a longer word is not the kind", put(asked("Designer", "A", "B"))),
        ("a design question whose options are no list cannot be read, so it goes through",
         put({**asked("Design · x"), "options": '[{"label": "A"}, {"label": "B"}]'})),
        ("a design question offering no option cannot be read, so it goes through",
         put(asked("Design · x"))),
        ("a design question whose last label is no string cannot be read, so it goes through",
         put({**asked("Design · x"), "options": [{"label": "A"}, {"label": 7}]})),
    ):
        said = answer(payload, key=key, configured=True)
        check(label, said == {}, json.dumps(said))
    check("a last label opening with a longer word is not the rejection",
          _refused(answer(put(asked("Design · x", "A", "Nonetheless B")), key=key,
                          configured=True)))
    check("a design question on another tool is never answered",
          answer({**put(asked("Design", "A")), "tool_name": "Bash"}, key=key,
                 configured=True) == {})
    check("a design question in a project stating no configuration is answered with nothing",
          answer(put(asked("Design", "A")), key=key, configured=False) == {})

    claim = asked("Claim: go?", "Go on with the item", "Release the claim",
                  question="Go on, or release the claim?")
    scope = asked("Scope", "Both readers", "One reader", question="Which readers change?")
    print("\nQuestions that can end the work sharing a call, each to be refused:")
    for label, payload in (
        ("a marked question before another", put(claim, scope)),
        ("a marked question after another", put(scope, claim)),
    ):
        said = answer(payload, key=key, configured=True)
        check(f"{label}: refused, the marked one named with the rule and not the other",
              _refused(said) and '"Claim: go?"' in _reason(said)
              and ENDING_CITATION in _reason(said) and '"Scope"' not in _reason(said),
              json.dumps(said))
    two = _reason(answer(put(claim, asked("Built: go?", "Stop", "Go on", question="Built?")),
                         key=key, configured=True))
    check("two marked questions in one call: refused, both named",
          '"Claim: go?"' in two and '"Built: go?"' in two, two)
    bare_go = answer(put(asked("Design: go?", "Approve this plan", "Decline")), key=key,
                     configured=True)
    check("a header carrying both marks is still held to the design question's rejection",
          _refused(bare_go) and DESIGN_CITATION in _reason(bare_go)
          and ENDING_CITATION not in _reason(bare_go), _reason(bare_go))

    print("\nCalls the ending reading admits, each of which must pass:")
    for label, payload in (
        ("a marked question alone", put(claim)),
        ("both marks in one header, alone, with the rejection last",
         put(asked("Design: go?", "Approve this plan", "None: decline this plan"))),
        ("two unmarked questions, one offering to release a claim: no wording is read",
         put(asked("Claim", "Go on with the item", "Release the claim"), scope)),
        ("the mark in the middle of a header declares nothing",
         put(asked("go? Claim", "Go on", "Release"), scope)),
        ("a longer word ending the header is not the mark",
         put(asked("Cargo?", "Yes", "No"), scope)),
        ("a header that is not a string declares nothing", put(asked(7, "Go on", "Stop"), scope)),
        ("a question with no header declares nothing",
         put({"question": "Go on?", "options": []}, scope)),
    ):
        said = answer(payload, key=key, configured=True)
        check(label, said == {}, json.dumps(said))
    check("a shared call in a project stating no configuration is answered with nothing",
          answer(put(claim, scope), key=key, configured=False) == {})

    _hold_filing(check, key)
    _hold_offer(check, key)
    _hold_no_issue(check, key)
    _hold_its_question(check, key)

    print("\nThe naming a carrier prints:")
    check("a title read is quoted after the number", named("4", "Read it") == '#4 "Read it"')
    shown = named("4", None, "the tracker said no")
    check("a title unread is said to be unread, and the reference is not bare",
          UNREAD in shown and bare(shown) == [], shown)
    check("a keyed identifier is given no hash", named(f"{key}-7", "X") == f'{key}-7 "X"')
    step = titled_text("land PR 598, then #12 and UTF-8", lambda one: title_part(f"T{one}"))
    check("titled_text titles every form bare reads, and nothing that is no work",
          step == 'land PR 598 "T598", then #12 "T12" and UTF-8' and bare(step) == [], step)
    merged = titled_text("Merge 5 now", lambda one: title_part(f"T{one}"))
    check("titled_text titles a change by a merge act, and bare still names it for its item",
          merged == 'Merge 5 "T5" now' and bare(merged) == ["5"]
          and [one.part for one in unnamed(merged)] == ["item"], merged)
    check("a possessive after a number is no title", bare("#4's owner") == ["4"])
    statement = ('Work: "Read the plan first"\nItem: #4 — open — https://host/o/r/issues/4\n'
                 "PR: #5 — open — https://host/o/r/pull/5\n")
    check("a reply's position statement names its item and change by its own lines",
          bare(statement) == [], str(bare(statement)))
    untitled = statement.replace('"Read the plan first"', "the plan reader").replace(
        "https://host/o/r/pull/5", "")
    check("and one whose Work line carries no title, or whose PR line no address, is bare",
          bare(untitled) == ["4", "5"], str(bare(untitled)))

    print("\nThe carrier and the surface:")
    check("hooks.json registers `named_work.py hook` on PreToolUse matched on the question tool",
          _registered(CARRIER), str(CARRIER))
    planted = Path(tempfile.mkdtemp()) / "hooks.json"
    command: dict[str, object] = {"type": "command", "command": "python3",
                                  "args": ["x/named_work.py", "hook"]}
    entry: dict[str, object] = {"matcher": "Bash", "hooks": [command]}
    events: dict[str, object] = {"PreToolUse": [entry]}
    document: dict[str, object] = {"hooks": events}
    planted.write_text(json.dumps(document), encoding="utf-8")
    check("and the same entry under another matcher is not read as registered",
          not _registered(planted))
    try:
        import config  # noqa: PLC0415 -- the one reader of the surface's parts
        surface = config.read_surface(str(SURFACE))
    except OSError:
        surface = ""
    unit = " ".join(_unit(surface, ANCHOR).split())
    check(f"the surface carries the subsection this carrier cites (#{ANCHOR})", bool(unit))
    check("and that subsection states the rule this carrier holds, naming this carrier",
          "number alone" in unit and "named_work.py" in unit, str(SURFACE))
    check("and it states the three forms that tell a change from an item",
          _states_change_forms(unit), str(SURFACE))
    formless = unit.replace("address on the host", "page")
    check("and a planted surface missing one of the forms is not read as stating them",
          not _states_change_forms(formless))
    check("and it states the words for a change with no issue, and what goes unread",
          _states_no_issue(unit), str(SURFACE))
    wordless = unit.replace(f"`{NO_ISSUE}`", "it has none")
    check("and a planted surface without the words is not read as stating them",
          not _states_no_issue(wordless))
    check(f"the surface carries the design question's subsection (#{DESIGN_ANCHOR})",
          bool(_unit(surface, DESIGN_ANCHOR)))
    check("and it states the rejection's mark and names this carrier as what holds it",
          _states_rejection(_unit(surface, DESIGN_ANCHOR)), str(SURFACE))
    stripped = surface.replace("named_work.py", "a hook")
    check("and a planted surface whose subsection names no carrier is not read as stating it",
          not _states_rejection(_unit(stripped, DESIGN_ANCHOR)))
    unmarked = surface.replace("opens with the word `None`", "is worded for its question")
    check("and a planted surface whose subsection states no mark is not read as stating it",
          not _states_rejection(_unit(unmarked, DESIGN_ANCHOR)))

    check("the surface states the ending question's mark and names this carrier as what holds it",
          _states_ending(_unit(surface, ENDING_ANCHOR)), str(SURFACE))
    markless = surface.replace("ends with `go?`", "says so")
    check("and a planted surface whose subsection states no such mark is not read as stating it",
          not _states_ending(_unit(markless, ENDING_ANCHOR)))

    print(f"\n{'FAILED' if failures else 'passed'}: {failures} failure(s).")
    return 1 if failures else 0


class _Arguments(argparse.Namespace):
    self_test: bool = False
    command: Optional[str] = None
    file: str = ""
    root: str = "."


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("hook", help="the PreToolUse arm, payload on stdin")
    checking = sub.add_parser("check", help="name each bare reference in a file")
    checking.add_argument("--file", required=True)
    checking.add_argument("--root", default=".", help="the skills root, whose tracker key is read")
    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        return self_test()
    if args.command == "hook":
        said = hook(sys.stdin)
        if said:
            print(said)
        return 0
    if args.command == "check":
        try:
            text = Path(args.file).read_text(encoding="utf-8")
        except OSError as error:
            print(f"{args.file} could not be read ({error})", file=sys.stderr)
            return 2
        key = project_key(args.root)
        said = " ".join(one for one in (refusal(unnamed(text, key), args.file),
                                        misplaced(text, args.file, key)) if one)
        if not said:
            print(f"Every work reference in {args.file} is named as {CITATION} asks.")
            return 0
        print(said)
        return 1
    parser.print_help()
    return 2


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
