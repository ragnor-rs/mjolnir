#!/usr/bin/env python3
"""Compose the one offer to merge that also carries the check a person makes, and record its answer.

The rule is `schema.md § 7 -> A done check a person answers holds the merge before the ask does`,
and none of it is restated here. What this module holds of it:

- **the question** (`compose`): its options, its closing lines and the facts above them, put only
  where the merge ask itself may be put (`qa.asked`) and carried by the offer;
- **the answer** (`record`): the option the person picked, read off the session's own transcript
  under the question this module composed, and written as two records in one comment;
- **the waiver** (`waiver_unproved`), which the merge guard asks about before it passes one;
- **the question hook's reading** (`question_refusal`), through `named_work.py`.

⛔ **The session passes no verdict and no words.** A pick is told from typed words, a timeout and an
answer a hook supplied by the harness's record of it, through `found_work.results`. ⚠️ Where that
record's mark is one nobody measured, nothing is recorded and the offer is put again.

⚠️ The offer is told by equality with what `read_offer` composes again from its own lines, the facts
among them through a digest. The digest shows a rewording; it is no signature.

Usage:
    merge_offer.py compose --change O/R#N --head SHA --item I --body F --facts F --root T [--run F]
                                      print the question tool's whole input under `question`. `--body`
                                      is the change's body as the host holds it, `--facts` the grouped
                                      facts the ask carries, `--run` the try-it run record where
                                      `try_it.target` names a target
    merge_offer.py record --change O/R#N --head SHA --by WHO
                                      write the last answer to that offer onto the change
    merge_offer.py --self-test

Exit status: 0 composed or recorded, 1 refused or the host did not take the record, 2 something could
not be read, the session's transcript included, 3 no pick stands, so nothing was recorded and the
offer is put again.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

# ⛔ `enforce` and `named_work` import this module inside their functions, and it imports them inside
# its own: the guard runs on every shell call, and none of this is loaded for one that is no merge.
if TYPE_CHECKING:
    import config as reader

    HostRun = Callable[[list[str], int], tuple[int, str]]

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all.
CARRIER_CLASS = "guard"

CITATION = "schema § 7 → A done check a person answers holds the merge before the ask does"
CHECK = "human_verification"

# --- the question -------------------------------------------------------------

QUESTION_TOOL = "AskUserQuestion"
HEADER = "Merge offer"
THE_ASK = "Did you check this change yourself, and does it merge now?"
CHECKED_IT = "Checked it, merge"
UNCHECKED = "Merge without checking"
LATER = "Later"
OPTIONS = (
    (CHECKED_IT, "Records that you made the check on this change, and approves the merge of this "
                 "commit."),
    (UNCHECKED, "Approves the merge of this commit. The change and the reply say that the check was "
                "not made and that you waived it."),
    (LATER, "Approves neither. The change stays open."),
)
_CLOSING = ("\n\nChange: {change}\nCommit: {head}\nOffer: {digest}\n\n" + THE_ASK)
_ITS_TEXT = re.compile(
    r"(?P<facts>.+)\n\nChange: (?P<change>[\w.-]+/[\w.-]+#\d+)\nCommit: (?P<head>[0-9a-f]{40})\n"
    r"Offer: (?P<digest>[0-9a-f]{12})\n\n" + re.escape(THE_ASK), re.DOTALL)

# What a pick comes to, by the option's label.
CHECKED, WAIVED, PUT_OFF = "checked", "waived", "later"
PICKS = {CHECKED_IT: CHECKED, UNCHECKED: WAIVED, LATER: PUT_OFF}


class OfferError(Exception):
    """An offer that may not be put or an answer that may not be recorded, with what to do."""


class Unreadable(Exception):
    """Something the offer rests on that could not be read, which is never a pass."""


@dataclass(frozen=True)
class Offer:
    """What one composed offer is about."""

    change: str
    head: str
    digest: str


def _block(value: object) -> dict[str, object]:
    if isinstance(value, dict):
        pairs: dict[str, object] = value
        return pairs
    return {}


def _items(value: object) -> list[object]:
    if isinstance(value, list):
        listed: list[object] = value
        return listed
    return []


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _digest(change: str, head: str, facts: str) -> str:
    return hashlib.sha256(f"{change}\n{head}\n{facts}".encode("utf-8")).hexdigest()[:12]


def its_question(change: str, head: str, facts: str) -> dict[str, object]:
    """The question tool's whole input: the facts, then the closing lines, the ask last and alone."""
    told = facts.strip()
    closing = _CLOSING.format(change=change, head=head, digest=_digest(change, head, told))
    options: list[object] = [{"label": label, "description": said} for label, said in OPTIONS]
    one: dict[str, object] = {"question": told + closing, "header": HEADER, "options": options,
                              "multiSelect": False}
    return {"questions": [one]}


def read_offer(tool_input: Mapping[str, object]) -> Offer | None:
    """What the offer is about where the input is exactly one this module composes, or None."""
    listed = _items(tool_input.get("questions"))
    one = _block(listed[0]) if len(listed) == 1 else {}
    found = _ITS_TEXT.fullmatch(_text(one.get("question")))
    if found is None:
        return None
    whole: dict[str, object] = {**tool_input, "questions": [{"multiSelect": False, **one}]}
    if whole != its_question(found["change"], found["head"], found["facts"]):
        return None
    return Offer(_text(found["change"]).lower(), found["head"], found["digest"])


def compose(resolved: reader.Config, change: str, head: str, item: str, root: str, body: str,
            facts: str, run: object = None, *, host: HostRun | None = None) -> dict[str, object]:
    """The offer for `change` at `head`, or `OfferError` naming why it is not put.

    ⛔ Put only where the merge ask is (`qa.asked`): evidence read at another head, a head the host
    does not report, a try-it run not on the change and another person check unanswered each
    withdraw it, by the reading the merge guard makes.
    """
    import config as reader  # noqa: PLC0415 -- see the note at the imports
    import load  # noqa: PLC0415
    import named_work  # noqa: PLC0415
    import qa  # noqa: PLC0415
    import try_it  # noqa: PLC0415

    verdict = qa.asked(resolved, item, root, body, change, head, host)
    if not verdict["put"]:
        raise OfferError("the merge ask is withdrawn, so no offer is composed: "
                         + "; ".join(reader.as_texts(verdict["withdrawn"])))
    if not verdict["offer"]:
        raise OfferError(f"`{CHECK}` does not wait on the offer here: it is answered at {head}, "
                         "no such check stands before the merge, or the merge is a person's on the "
                         f"host. Put the plain merge ask, or the check alone ({CITATION}).")
    told = facts.strip()
    if not re.search(_address(change), told):
        raise OfferError(f"the facts carry no address of {change} on the host; the ask names the "
                         "change by its full address (schema § The loop → The ask names the change "
                         "by its address on the host).")
    bare = named_work.unnamed(told, load.project_key(resolved.skills_root))
    if bare:
        raise OfferError(named_work.refusal(bare, "The facts file"))
    decided = try_it.decide(resolved, try_it.FINISH, root, change)
    if decided["configured"]:
        if run is None:
            raise OfferError("`try_it.target` names a target, so the offer carries its run: pass "
                             "the run record `try_it.py check` held as `--run`.")
        checked = try_it.check(reader.as_value(run), decided, root)
        if _block(run).get("head") != head:
            raise OfferError(f"the run record is of {_block(run).get('head')} and the offer is for "
                             f"{head}.")
        running = reader.as_text(checked["facts"])
    else:
        running = reader.as_text(decided["facts"])
    shown = "\n\n".join([told, f"Evidence at this commit:\n- {verdict['summary']}",
                         f"The running change:\n{running}"])
    return its_question(change, head, shown)


# --- the answer ---------------------------------------------------------------


@dataclass(frozen=True)
class Put:
    """The last thing the person was asked about a change, and what came back."""

    offer: Offer | None
    kind: str


def _address(change: str) -> str:
    """The pattern of the change's full address on the host, its own repository and number."""
    slug, _, number = change.rpartition("#")
    return rf"(?i:https?://[^\s/]+/{re.escape(slug)}/pull/{number}(?!\d))"


def _named_by(change: str) -> re.Pattern[str]:
    slug, _, number = change.rpartition("#")
    return re.compile(rf"{_address(change)}|(?i:(?<![\w./-]){re.escape(slug)}#{number}(?!\d))")


def last_put(records: Iterable[Mapping[str, object]], change: str) -> Put | None:
    """The last question on `change` that reached the person, an offer or any other, or None."""
    import found_work  # noqa: PLC0415 -- see the note at the imports

    named = _named_by(change)

    def about(tool_input: Mapping[str, object]) -> Offer | str | None:
        offer = read_offer(tool_input)
        if offer is not None:
            return offer if offer.change == change.lower() else None
        said = "\n".join(_text(_block(one).get("question"))
                         for one in _items(tool_input.get("questions")))
        return said if named.search(said) else None

    found = found_work.results(records, about, PICKS)
    if not found:
        return None
    asked, kind, _, _ = found[-1]
    return Put(asked if isinstance(asked, Offer) else None, kind)


def offer_answer(records: Iterable[Mapping[str, object]], change: str, head: str) -> str | None:
    """The kind of the last answer to an offer for `change` at `head`, or None where none is."""
    import found_work  # noqa: PLC0415 -- see the note at the imports

    kinds = [kind for offer, kind, _, _ in found_work.results(records, read_offer, PICKS)
             if offer.change == change.lower() and offer.head == head]
    return kinds[-1] if kinds else None


def waiver_unproved(transcript: str, change: str, head: str) -> str:
    """Why this session's transcript does not show the person waiving the check; empty where it does.

    ⛔ An unreadable transcript is no pick, so it refuses the waiver and nothing else.
    """
    import found_work  # noqa: PLC0415 -- see the note at the imports

    records = found_work.read_transcript(Path(transcript)) if transcript else None
    if records is None:
        return "this session's transcript could not be read, so no pick of the person's is shown"
    if offer_answer(records, change, head) != WAIVED:
        return (f"this session's transcript holds no pick of `{UNCHECKED}` as the last answer to an "
                f"offer for {change} at {head}")
    return ""


def approval_contradicted(records: Iterable[Mapping[str, object]] | None, change: str) -> str:
    """Why an `approved` for the check, written by hand, is refused; empty where it is not.

    ⛔ Only where the last question put on the change was the offer and its answer was no pick of the
    checked option. ⚠️ A transcript that cannot be read refuses nothing, as before the offer.
    """
    last = last_put(records, change) if records is not None else None
    if last is None or last.offer is None or last.kind == CHECKED:
        return ""
    return (f"the last question put on {change} was the merge offer, and its answer was not "
            f"`{CHECKED_IT}`, so no check was made by it. Record that answer with "
            f"`merge_offer.py record`, or put the offer again ({CITATION}).")


def session_records(session: str = "") -> list[dict[str, object]] | None:
    """This session's transcript records, or None where the session or its transcript is unread."""
    import found_work  # noqa: PLC0415 -- see the note at the imports
    import holder  # noqa: PLC0415

    who = session or holder.identity()
    return found_work.read_transcript(found_work.transcript_of(who)) if who else None


AGAIN = (f"Nothing was recorded, and neither the check nor the merge is approved: put the offer "
         f"again, as `merge_offer.py compose` prints it ({CITATION}).")


def record(change: str, head: str, by: str, records: Iterable[Mapping[str, object]] | None,
           at: str, *, host: HostRun | None = None) -> tuple[str, int]:
    """Write the last answer to the offer for `change` at `head` as two records in one comment."""
    import enforce  # noqa: PLC0415 -- see the note at the imports
    import found_work  # noqa: PLC0415

    if records is None:
        return ("⛔ Not established: this session's transcript could not be read, so whether the "
                "person picked an option is unknown. Nothing was recorded, and putting the offer "
                f"again would not be read either ({CITATION}).", 2)
    kind = offer_answer(records, change, head)
    written = {
        CHECKED: (enforce.APPROVED, enforce.APPROVED, CHECKED_IT, by, ""),
        WAIVED: (enforce.WAIVED, enforce.APPROVED, UNCHECKED, by,
                 f"⚠️ `{CHECK}` was not made on this change: {by} waived it and approved the merge "
                 "without it."),
        PUT_OFF: ("later", "later", LATER, by, ""),
        found_work.NOBODY: ("unanswered", "unanswered", "the offer closed with nobody answering",
                            "nobody", ""),
    }.get(kind or "")
    if written is None:
        why = {
            None: f"No offer for {change} at {head} was answered in this session.",
            found_work.OWN_WORDS: "The person answered the offer in words of their own, which pick "
                                  "none of its options: act on them first.",
            found_work.DISMISSED: "The person closed the offer without an answer.",
        }.get(kind, "The harness's record does not show that a person picked the answer.")
        return f"{why} {AGAIN}", 3
    checked, merged, given, who, note = written
    said, code = enforce.write_offer(change, checked, merged, given, who, at, head, note, run=host)
    # ⚠️ 3 is this command's *put the offer again*, and an unknown write is not that.
    return said, 1 if code == enforce.WRITE_UNKNOWN else code


# --- the question hook's reading ----------------------------------------------

# ⛔ Closed constants and one act, never a reading of how a question is worded: what tells a question
# about the check is one of its two closing questions, or its name in the header or in the line that
# asks. A line reporting the check as answered names it and asks nothing, so a plain merge ask passes.
# What offers the merge is the act in a label, in the line that asks, or opening a description.
_MERGE_ACT = re.compile(r"(?i)\bmerges?\b")
_NOT_MERGING = re.compile(r"(?i)\b(?:not|don'?t|don’t|never|no|before)\s+(?:\w+\s+){0,2}?merges?\b")
_OPENS_MERGING = re.compile(r"(?i)\s*(?:approves and )?merges?\b")


def _puts_the_check(question: Mapping[str, object]) -> bool:
    import try_it  # noqa: PLC0415 -- see the note at the imports

    text = _text(question.get("question"))
    if try_it.RUN_ASK in text or try_it.UNSTARTED_ASK in text:
        return True
    return CHECK in _text(question.get("header")) or any(
        CHECK in line for line in _asking(question))


def _asking(question: Mapping[str, object]) -> list[str]:
    return [line for line in _text(question.get("question")).splitlines()
            if line.rstrip().endswith("?")]


def _merges(said: str) -> bool:
    return bool(_MERGE_ACT.search(_NOT_MERGING.sub("", said)))


def question_refusal(tool_input: Mapping[str, object]) -> str | None:
    """Why a question is refused for offering the merge beside the check, or None where it goes on."""
    if read_offer(tool_input) is not None:
        return None
    listed = [_block(one) for one in _items(tool_input.get("questions"))]
    options = [_block(option) for one in listed for option in _items(one.get("options"))]
    labels = [_text(option.get("label")) for option in options]
    if (any(THE_ASK in _text(one.get("question")) for one in listed)
            or CHECKED_IT in labels or UNCHECKED in labels):
        return ("This is the merge offer reworded, or put beside another question. Put `question` "
                f"exactly as `merge_offer.py compose` printed it, alone in its call ({CITATION}).")
    merging = [*(label for label in labels if _merges(label)),
               *(line.strip() for one in listed for line in _asking(one) if _merges(line)),
               *(said for said in (_text(option.get("description")) for option in options)
                 if _OPENS_MERGING.match(said))]
    if not merging or not any(_puts_the_check(one) for one in listed):
        return None
    return (f"This question offers the merge ({', '.join(merging)}) beside `{CHECK}`, and no option "
            "tells a check that was made from one that was not, so one answer would stand for both. "
            "Put the offer `merge_offer.py compose` prints, or the check on its own "
            f"({CITATION}).")


# --- the command line ---------------------------------------------------------


class _Arguments(argparse.Namespace):
    self_test: bool = False
    operation: str | None = None
    skills_root: str = "."
    change: str = ""
    head: str = ""
    item: str = ""
    root: str = "."
    body: str = ""
    facts: str = ""
    run: str | None = None
    by: str = ""


def _file(path: str) -> str:
    try:
        return Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise Unreadable(f"{path} could not be read: {error}") from error


def _composed(args: _Arguments) -> dict[str, object]:
    import config as reader  # noqa: PLC0415 -- see the note at the imports
    import critic  # noqa: PLC0415
    import ledger  # noqa: PLC0415
    import qa  # noqa: PLC0415
    import try_it  # noqa: PLC0415

    run: object = None
    try:
        if args.run:
            run = json.loads(_file(args.run))
    except ValueError as error:
        raise Unreadable(f"{args.run} is not JSON: {error}") from error
    try:
        return compose(reader.load(args.skills_root), args.change, args.head, args.item,
                       os.path.abspath(args.root), _file(args.body), _file(args.facts), run)
    except (qa.Unreadable, ledger.Unreadable, critic.Unreadable, reader.ConfigError) as error:
        raise Unreadable(str(error)) from error
    except (qa.QAError, ledger.LedgerError, critic.CriticError, try_it.TryItError) as error:
        raise OfferError(str(error)) from error


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="operation")
    for name in ("compose", "record"):
        command = sub.add_parser(name)
        command.add_argument("--change", required=True, help="<owner>/<repo>#<number>")
        command.add_argument("--head", required=True, help="the change's head commit, whole")
        if name == "record":
            command.add_argument("--by", required=True, help="the person who answered")
            continue
        command.add_argument("--item", required=True)
        command.add_argument("--root", default=".", help="the tree the item's work is in")
        command.add_argument("--body", required=True, help="the change's body, as the host holds it")
        command.add_argument("--facts", required=True, help="the grouped facts the ask carries")
        command.add_argument("--run", default=None, help="the try-it run record")
    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        return self_test()
    if args.operation is None:
        parser.print_usage(sys.stderr)
        return 2
    if args.operation == "record":
        stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        said, code = record(args.change, args.head, args.by, session_records(), stamp)
        print(said)
        return code
    try:
        put = _composed(args)
    except Unreadable as error:
        print(str(error), file=sys.stderr)
        return 2
    except OfferError as error:
        refused: dict[str, object] = {"put": False, "refused": str(error)}
        print(json.dumps(refused, indent=2, ensure_ascii=False))
        return 1
    printed: dict[str, object] = {"put": True, "question": put}
    print(json.dumps(printed, indent=2, ensure_ascii=False))
    return 0


# --- the suite ----------------------------------------------------------------

_CHANGE = "an-owner/a-repository#7"
_ADDRESS = "https://a-host/an-owner/a-repository/pull/7"
_FACTS = (f'Merge PR {_ADDRESS} "A change", for #5 "An item".\n\nRuns:\n- all concluded green')
_HEAD = "a" * 40
_LATER_HEAD = "b" * 40


def picked(put: Mapping[str, object], value: str, **more: object) -> list[dict[str, object]]:
    """A transcript's records of `put` asked and answered with `value`, for a suite."""
    import found_work  # noqa: PLC0415 -- the harness's record shapes are its suite's

    decision, source = _text(more.pop("decision", "accept")), _text(more.pop("source",
                                                                             "user_temporary"))
    return [found_work.put_question(put, "o1"),
            found_work.answered(put, value, "o1", decision=decision, source=source, **more)]


def reworded(put: Mapping[str, object], said: str, instead: str) -> dict[str, object]:
    """`put` with one wording exchanged throughout, for a suite."""
    loaded: object = json.loads(json.dumps(put).replace(said, instead))
    return _block(loaded)


def _hold_the_answer(check: Callable[[str, bool, str], None]) -> None:
    """Each answer an offer can come back with, through the recorder, on a stand-in host."""
    import enforce  # noqa: PLC0415 -- see the note at the imports

    offer = its_question(_CHANGE, _HEAD, _FACTS)

    def recorded(records: list[dict[str, object]] | None, change: str = _CHANGE,
                 head: str = _HEAD, code: int = 0) -> tuple[int, list[str], str]:
        sent: list[str] = []

        def host(args: list[str], _timeout: int) -> tuple[int, str]:
            sent.append(Path(args[args.index("--body-file") + 1]).read_text(encoding="utf-8"))
            return code, "an-address"

        said, status = record(change, head, "a-person", records, "2026-01-01T00:00:00Z", host=host)
        return status, sent, said

    def rows(sent: list[str]) -> list[tuple[str, str, str]]:
        return [(row["question"], row["verdict"], row["at commit"])
                for one in sent for row in enforce.answers_in(one)]

    for label, value, checked, merged in (
        ("checked", CHECKED_IT, "approved", "approved"),
        ("waived", UNCHECKED, "waived", "approved"),
        ("later", LATER, "later", "later"),
    ):
        status, sent, said = recorded(picked(offer, value))
        check(f"{label}: one comment holds both records, at the one commit the offer named",
              status == 0 and len(sent) == 1
              and rows(sent) == [(CHECK, checked, _HEAD), ("merge_now", merged, _HEAD)],
              f"{said} {sent}")
    _, sent, said = recorded(picked(offer, UNCHECKED))
    check("⛔ the waived record says on the change that the check was not made, and who waived it",
          "was not made on this change: a-person waived it" in sent[0]
          and "`waived`" in said and "a-person" in said, sent[0])
    _, sent, _ = recorded(picked(offer, CHECKED_IT))
    check("and a check that was made carries no such line", "waived" not in sent[0], sent[0])
    status, sent, said = recorded(picked(offer, LATER, afkTimeoutMs=60000))
    check("an offer nobody answered is recorded unanswered twice, by nobody",
          status == 0 and [one[1] for one in rows(sent)] == ["unanswered", "unanswered"]
          and "| nobody |" in sent[0], f"{said} {sent}")
    stale = its_question(_CHANGE, _LATER_HEAD, _FACTS)
    elsewhere = its_question("an-owner/a-repository#8", _HEAD, _FACTS)
    changed = reworded(offer, "Records that you made", "Says you made")
    for label, records in (
        ("⛔ a bare typed yes", picked(offer, "yes")),
        ("typed words beside a pick", picked(offer, CHECKED_IT, response="go on")),
        ("a dismissed offer", picked(offer, "", decision="reject", source="user_reject")),
        ("an answer a classifier supplied", picked(offer, CHECKED_IT, source="config")),
        ("a hook's refusal", picked(offer, CHECKED_IT, decision="reject", source="hook")),
        ("a reworded offer", picked(changed, CHECKED_IT)),
        ("an offer at another head", picked(stale, CHECKED_IT)),
        ("an offer on another change", picked(elsewhere, CHECKED_IT)),
        ("a pick a typed answer followed", [*picked(offer, UNCHECKED), *picked(offer, "wait")]),
        ("a transcript with no offer", []),
    ):
        status, sent, said = recorded(records)
        check(f"{label}: nothing is recorded, and the offer is put again",
              status == 3 and not sent and "put the offer again" in said, f"{status} {said}")
    status, sent, said = recorded(None)
    check("⛔ a transcript that cannot be read is unread, never an offer to put again",
          status == 2 and not sent and "could not be read" in said, f"{status} {said}")
    status, _, said = recorded(picked(offer, CHECKED_IT), code=1)
    check("a host that takes no record exits 1, saying neither stands",
          status == 1 and "Nothing was recorded" in said, said)


def _hold_the_readings(check: Callable[[str, bool, str], None]) -> None:
    """The waiver's proof, the approval the last offer contradicts, and the question hook's reading."""
    import found_work  # noqa: PLC0415 -- see the note at the imports
    import try_it  # noqa: PLC0415

    offer = its_question(_CHANGE, _HEAD, _FACTS)
    check("the offer is read back as what it was composed for",
          read_offer(offer) == Offer(_CHANGE, _HEAD, _digest(_CHANGE, _HEAD, _FACTS)), "")
    check("the ask stands last and alone, after the change and the commit",
          _text(_block(_items(offer["questions"])[0])["question"]).endswith(
              f"\n\n{THE_ASK}"), "")
    with tempfile.TemporaryDirectory() as where:
        path = Path(where) / "t.jsonl"

        def proof(records: list[dict[str, object]], head: str = _HEAD) -> str:
            return waiver_unproved(str(found_work.write_transcript(path, records)), _CHANGE, head)

        check("a waiver the transcript shows picked is proved",
              proof(picked(offer, UNCHECKED)) == "", proof(picked(offer, UNCHECKED)))
        for label, said in (
            ("another option picked", proof(picked(offer, CHECKED_IT))),
            ("no offer put", proof(picked(found_work.question("Merge now"), "Merge now"))),
            ("the pick at another head", proof(picked(offer, UNCHECKED), _LATER_HEAD)),
            ("a transcript that is not there", waiver_unproved(str(path) + "x", _CHANGE, _HEAD)),
            ("no transcript named", waiver_unproved("", _CHANGE, _HEAD)),
        ):
            check(f"⛔ {label}: the waiver is not proved", bool(said), said)
    alone = found_work.question("It works", "It does not", text=f"{_CHANGE}: {try_it.RUN_ASK}")
    by_address = found_work.question("It works", "It does not", text=f"{_ADDRESS}: does it work?")
    other = found_work.question("It works", "It does not", text=f"{_ADDRESS}1: does it work?")
    for label, records, refused in (
        ("the offer waived", picked(offer, UNCHECKED), True),
        ("the offer put off", picked(offer, LATER), True),
        ("the offer answered yes in words", picked(offer, "yes"), True),
        ("the offer picked as checked", picked(offer, CHECKED_IT), False),
        ("the check put alone since", [*picked(offer, LATER), *picked(alone, "It works")], False),
        ("the check put alone since, by the change's full address",
         [*picked(offer, LATER), *picked(by_address, "It works")], False),
        ("the check put alone since on another change",
         [*picked(offer, LATER), *picked(other, "It works")], True),
        ("no question on the change", [], False),
    ):
        said = approval_contradicted(records, _CHANGE)
        check(f"an approval written by hand after {label}: {'refused' if refused else 'free'}",
              bool(said) is refused, said)
    check("and an unread transcript refuses none", approval_contradicted(None, _CHANGE) == "", "")

    def put(text: str, *labels: str, header: str = "Merge") -> dict[str, object]:
        listed: list[object] = [{"label": one, "description": ""} for one in labels]
        one: dict[str, object] = {"question": text, "header": header, "options": listed,
                                  "multiSelect": False}
        return {"questions": [one]}

    second = _items(put("Merge it?", "Merge now", "Later")["questions"])
    beside: dict[str, object] = {
        "questions": [*_items(put(try_it.RUN_ASK, "It works", "It does not")["questions"]),
                      *second]}
    described = put(try_it.RUN_ASK, "Yes", "Later")
    _block(_items(_block(_items(described["questions"])[0])["options"])[0])["description"] = (
        "Merges the change")
    crowded: dict[str, object] = {"questions": [*_items(offer["questions"]), *second]}
    for label, planted in (
        ("⛔ the check's closing question beside a merge option",
         put(f"The change runs.\n\n{try_it.RUN_ASK}", "Yes, merge", "No")),
        ("the same under no target", put(try_it.UNSTARTED_ASK, "Merge now", "Later")),
        ("the check named in the line that asks",
         put("Is `human_verification` passed, and does it merge?", "Merge now", "Later")),
        ("a bare yes to a line asking for both",
         put("Is `human_verification` passed, and does this merge now?", "Yes", "Later")),
        ("the merge in an option's description alone", described),
        ("the check and the merge as two questions of one group", beside),
        ("the offer beside another question", crowded),
        ("the offer reworded", reworded(offer, LATER, "Not yet")),
        ("the offer's facts reworded", reworded(offer, "concluded green", "passed")),
    ):
        check(f"{label}: refused", bool(question_refusal(planted)), "admitted")
    for label, planted in (
        ("the composed offer", offer),
        ("the check put alone", put(f"The steps.\n\n{try_it.RUN_ASK}", "It works", "It does not")),
        ("the check alone, one option keeping it from merging",
         put(try_it.RUN_ASK, "It works", "It fails, do not merge")),
        ("a plain merge ask reporting the check as answered",
         put("Done checks:\n- `human_verification`: approved by a person\n\nMerge it now?",
             "Merge now", "Later")),
        ("the check alone, asked as standing before the merge",
         put("Does `human_verification` pass before the merge?", "It works", "It does not")),
        ("a plain merge ask headed as the offer is",
         put("All runs are green. Merge it now?", "Merge now", "Later", header=HEADER)),
        ("an unrelated question", put("Which colour?", "Red", "Blue", header="Colour")),
    ):
        refusal = question_refusal(planted)
        check(f"{label}: admitted", refusal is None, str(refusal))


def _hold_the_composing(check: Callable[[str, bool, str], None]) -> None:
    """`compose` over a scratch project whose done list carries the check, on a stand-in host."""
    import config as reader  # noqa: PLC0415 -- see the note at the imports
    import enforce  # noqa: PLC0415
    import ledger  # noqa: PLC0415
    import qa  # noqa: PLC0415
    import try_it  # noqa: PLC0415

    from unittest import mock  # noqa: PLC0415 -- the suite's stand-in target

    with tempfile.TemporaryDirectory() as made:
        where = os.path.realpath(made)
        repo = ledger._scratch_repository(where)  # noqa: SLF001 -- the ledger suite's own scratch
        project = ledger._scratch_project(where, repo, os.path.join(where, "store"))  # noqa: SLF001
        stated = Path(project) / ".claude" / "mjolnir.yaml"
        text = stated.read_text(encoding="utf-8")

        def with_done(*checks: str) -> reader.Config:
            listed = "".join(f'  - {{ check: {name}, answered_by: {who}, stop: "x" }}\n'
                             for name, who in (*((one, "human") for one in checks),
                                               ("merged", "procedure")))
            stated.write_text(re.sub(r"(?ms)^done:.*?(?=^\S)", f"done:\n{listed}", text, count=1),
                              encoding="utf-8")
            return reader.load(project)

        head = ledger.head(repo)
        body = qa.into("# A change\n", qa.section(None))

        def composed(resolved: reader.Config, facts: str = _FACTS, at: str = head,
                     comments: list[str] | None = None, on_host: str = head,
                     code: int = 0, run: object = None) -> tuple[dict[str, object] | None, str]:
            host = enforce._a_host(comments=comments, head=on_host, code=code)  # noqa: SLF001
            try:
                return compose(resolved, _CHANGE, at, "7", repo, body, facts, run, host=host), ""
            except (OfferError, qa.Unreadable) as error:
                return None, f"{type(error).__name__}: {error}"

        resolved = with_done(CHECK)
        put, why = composed(resolved)
        said = _text(_block(_items((put or {}).get("questions"))[0]).get("question")) if put else ""
        check("the offer carries the change's address, the evidence summary, what runs and the ask",
              _ADDRESS in said and qa.section(None).splitlines()[0] in said
              and "No target is configured" in said and said.endswith(THE_ASK), why or said)
        check("and what it prints is what the hook and the recorder recognise",
              put is not None and read_offer(put) == Offer(_CHANGE, head, _digest(
                  _CHANGE, head, said.split("\n\nChange: ")[0])), why)
        answered = enforce.record_body(CHECK, "it works", "a-person", "x", head, enforce.APPROVED)
        declined = enforce.record_body(CHECK, "it fails", "a-person", "x", head, "declined")
        for label, attempt, fragment in (
            ("a head that is not the change's", composed(resolved, on_host=_LATER_HEAD),
             "withdrawn"),
            ("evidence at another commit", composed(resolved, at=_LATER_HEAD, on_host=_LATER_HEAD),
             "withdrawn"),
            ("a check already answered at the head", composed(resolved, comments=[answered]),
             "plain merge ask"),
            ("a check a person declined at the head", composed(resolved, comments=[declined]),
             "withdrawn"),
            ("a project stating no such check", composed(with_done()), "plain merge ask"),
            ("⛔ another person check still unanswered",
             composed(with_done(CHECK, "checklist_ticked")), "checklist_ticked"),
            ("facts naming no address", composed(with_done(CHECK), "Merge it."), "no address"),
            ("facts whose one address is another page's",
             composed(with_done(CHECK), "See https://a-host/another/page/7 for it."), "no address"),
            ("facts naming work by number alone",
             composed(with_done(CHECK), f"Merge {_ADDRESS}, for #5."), "number alone"),
            ("a host that does not answer", composed(with_done(CHECK), code=1), "Unreadable"),
        ):
            check(f"{label}: no offer is composed, saying why",
                  attempt[0] is None and fragment in attempt[1], f"{attempt}")

        # ⚠️ The target and its run are stand-ins: which record holds is `try_it.py`'s suite's.
        ran: dict[str, object] = {"head": head}
        named: dict[str, object] = {"configured": True}
        held: dict[str, object] = {"facts": "1. health: a command -- expected 200; observed: 200"}
        with (mock.patch.object(try_it, "decide", return_value=named),
              mock.patch.object(try_it, "check", return_value=held)):
            resolved = with_done(CHECK)
            put, why = composed(resolved, run=ran)
            said = json.dumps(put)
            check("where a target is named the offer carries what the run observed and its steps",
                  "observed: 200" in said and "a command" in said, why)
            for label, attempt, fragment in (
                ("⛔ a target and no run record", composed(resolved), "--run"),
                ("a run at another head", composed(resolved, run={"head": _LATER_HEAD}),
                 "the run record is of"),
            ):
                check(f"{label}: no offer is composed, saying why",
                      attempt[0] is None and fragment in attempt[1], f"{attempt}")


def self_test() -> int:
    failures = 0

    def check(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail[:600]}"))
        failures += 0 if ok else 1

    _hold_the_answer(check)
    _hold_the_readings(check)
    _hold_the_composing(check)
    print(f"{'FAILED' if failures else 'passed'}: {failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
