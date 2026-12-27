#!/usr/bin/env python3
"""Compose the one offer to merge that also carries the check a person makes, and record its answer.

Usage:
    merge_offer.py compose --change O/R#N --head SHA [--item I... | --no-item] --body F --facts F --root T
                           [--run F]
                                      print the question tool's whole input under `question`, and under
                                      `before` the run, owed first where it did not fit. `--body`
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
import contextlib
import functools
import hashlib
import io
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

if TYPE_CHECKING:
    import config as reader

    HostRun = Callable[[list[str], int], tuple[int, str]]

CARRIER_CLASS = "guard"

CITATION = "schema § 7 → A done check a person answers holds the merge before the ask does"
CHECK = "human_verification"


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

CHECKED, WAIVED, PUT_OFF = "checked", "waived", "later"
PICKS = {CHECKED_IT: CHECKED, UNCHECKED: WAIVED, LATER: PUT_OFF}


class OfferError(Exception):
    pass


class Unreadable(Exception):
    pass


@dataclass(frozen=True)
class Offer:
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
    told = facts.strip()
    closing = _CLOSING.format(change=change, head=head, digest=_digest(change, head, told))
    options: list[object] = [{"label": label, "description": said} for label, said in OPTIONS]
    one: dict[str, object] = {"question": told + closing, "header": HEADER, "options": options,
                              "multiSelect": False}
    return {"questions": [one]}


def read_offer(tool_input: Mapping[str, object]) -> Offer | None:
    listed = _items(tool_input.get("questions"))
    one = _block(listed[0]) if len(listed) == 1 else {}
    found = _ITS_TEXT.fullmatch(_text(one.get("question")))
    if found is None:
        return None
    whole: dict[str, object] = {**tool_input, "questions": [{"multiSelect": False, **one}]}
    if whole != its_question(found["change"], found["head"], found["facts"]):
        return None
    return Offer(_text(found["change"]).lower(), found["head"], found["digest"])


def compose(resolved: reader.Config, change: str, head: str, items: list[str], root: str, body: str,
            facts: str, run: object = None, *,
            host: HostRun | None = None, no_item: bool = False) -> tuple[dict[str, object], str]:
    import config as reader  # noqa: PLC0415
    import load  # noqa: PLC0415
    import named_work  # noqa: PLC0415
    import qa  # noqa: PLC0415
    import try_it  # noqa: PLC0415

    verdict = qa.asked(resolved, items, root, body, change, head, host, no_item)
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
        running, line = reader.as_text(checked["facts"]), reader.as_text(checked["pointed"])
    else:
        running, line = reader.as_text(decided["facts"]), try_it.RUNNING_BEFORE
    lead = "\n\n".join([told, f"Evidence at this commit:\n- {verdict['summary']}",
                        "The running change:\n"])
    ending = _CLOSING.format(change=change, head=head, digest="0" * 12)
    room = try_it.DIALOG_CHARS - try_it.dialog_length(lead + ending)
    over = min(try_it.dialog_length(running), try_it.dialog_length(line)) - room
    if over > 0:
        raise OfferError(f"the question tool refuses a question over about 2,000 characters, and "
                         f"these facts leave no room even for the line that points at the run: "
                         f"shorten the facts file by {over} characters, name each design decision in one line, and point at the "
                         f"change for the rest ({CITATION}).")
    shown = try_it.whole_or(running, line, room)
    return its_question(change, head, lead + shown), "" if shown == running else running


@dataclass(frozen=True)
class Put:
    offer: Offer | None
    kind: str


def _address(change: str) -> str:
    slug, _, number = change.rpartition("#")
    return rf"(?i:https?://[^\s/]+/{re.escape(slug)}/pull/{number}(?!\d))"


def _named_by(change: str) -> re.Pattern[str]:
    slug, _, number = change.rpartition("#")
    return re.compile(rf"{_address(change)}|(?i:(?<![\w./-]){re.escape(slug)}#{number}(?!\d))")


def last_put(records: Iterable[Mapping[str, object]], change: str) -> Put | None:
    import found_work  # noqa: PLC0415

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
    import found_work  # noqa: PLC0415

    kinds = [kind for offer, kind, _, _ in found_work.results(records, read_offer, PICKS)
             if offer.change == change.lower() and offer.head == head]
    return kinds[-1] if kinds else None


def waiver_unproved(transcript: str, change: str, head: str) -> str:
    import found_work  # noqa: PLC0415

    records = found_work.read_transcript(Path(transcript)) if transcript else None
    if records is None:
        return "this session's transcript could not be read, so no pick of the person's is shown"
    if offer_answer(records, change, head) != WAIVED:
        return (f"this session's transcript holds no pick of `{UNCHECKED}` as the last answer to an "
                f"offer for {change} at {head}")
    return ""


def approval_contradicted(records: Iterable[Mapping[str, object]] | None, change: str) -> str:
    last = last_put(records, change) if records is not None else None
    if last is None or last.offer is None or last.kind == CHECKED:
        return ""
    return (f"the last question put on {change} was the merge offer, and its answer was not "
            f"`{CHECKED_IT}`, so no check was made by it. Record that answer with "
            f"`merge_offer.py record`, or put the offer again ({CITATION}).")


def session_records(session: str = "") -> list[dict[str, object]] | None:
    import found_work  # noqa: PLC0415
    import holder  # noqa: PLC0415

    who = session or holder.identity()
    return found_work.read_transcript(found_work.transcript_of(who)) if who else None


AGAIN = (f"Nothing was recorded, and neither the check nor the merge is approved: put the offer "
         f"again, as `merge_offer.py compose` prints it ({CITATION}).")


def record(change: str, head: str, by: str, records: Iterable[Mapping[str, object]] | None,
           at: str, *, host: HostRun | None = None) -> tuple[str, int]:
    import enforce  # noqa: PLC0415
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
    return said, 1 if code == enforce.WRITE_UNKNOWN else code


_MERGE_ACT = re.compile(r"(?i)\bmerges?\b")
_NOT_MERGING = re.compile(r"(?i)\b(?:not|don'?t|don’t|never|no|before)\s+(?:\w+\s+){0,2}?merges?\b")
_OPENS_MERGING = re.compile(r"(?i)\s*(?:approves and )?merges?\b")


def _puts_the_check(question: Mapping[str, object]) -> bool:
    import try_it  # noqa: PLC0415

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


class _Arguments(argparse.Namespace):
    self_test: bool = False
    operation: str | None = None
    skills_root: str = "."
    change: str = ""
    head: str = ""
    item: list[str] | None = None
    no_item: bool = False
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


def _composed(args: _Arguments) -> tuple[dict[str, object], str]:
    import config as reader  # noqa: PLC0415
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
        return compose(reader.load(args.skills_root), args.change, args.head, args.item or [],
                       os.path.abspath(args.root), _file(args.body), _file(args.facts), run,
                       no_item=args.no_item)
    except (qa.Unreadable, ledger.Unreadable, critic.Unreadable, reader.ConfigError) as error:
        raise Unreadable(str(error)) from error
    except (qa.QAError, ledger.LedgerError, critic.CriticError, try_it.TryItError) as error:
        raise OfferError(str(error)) from error


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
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
        command.add_argument("--item", action="append", default=None,
                             help="an item the change carries, where the branch names none")
        command.add_argument("--no-item", action="store_true", help="no item is behind the change")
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
        put, before = _composed(args)
    except Unreadable as error:
        print(str(error), file=sys.stderr)
        return 2
    except OfferError as error:
        refused: dict[str, object] = {"put": False, "refused": str(error)}
        print(json.dumps(refused, indent=2, ensure_ascii=False))
        return 1
    printed: dict[str, object] = {"put": True, "question": put}
    if before:
        printed["before"] = before
    print(json.dumps(printed, indent=2, ensure_ascii=False))
    return 0


_CHANGE = "an-owner/a-repository#7"
_ADDRESS = "https://a-host/an-owner/a-repository/pull/7"
_FACTS = (f'Merge PR {_ADDRESS} "A change", for #5 "An item".\n\nRuns:\n- all concluded green')
_HEAD = "a" * 40
_LATER_HEAD = "b" * 40


def picked(put: Mapping[str, object], value: str, **more: object) -> list[dict[str, object]]:
    import _test_transcripts as shapes  # noqa: PLC0415

    decision, source = _text(more.pop("decision", "accept")), _text(more.pop("source",
                                                                             "user_temporary"))
    return [shapes.put_question(put, "o1"),
            shapes.answered(put, value, "o1", decision=decision, source=source, **more)]


def reworded(put: Mapping[str, object], said: str, instead: str) -> dict[str, object]:
    loaded: object = json.loads(json.dumps(put).replace(said, instead))
    return _block(loaded)


def _hold_the_answer(check: Callable[[str, bool, str], None]) -> None:
    import enforce  # noqa: PLC0415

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
    import _test_transcripts as shapes  # noqa: PLC0415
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
            return waiver_unproved(str(shapes.write_transcript(path, records)), _CHANGE, head)

        check("a waiver the transcript shows picked is proved",
              proof(picked(offer, UNCHECKED)) == "", proof(picked(offer, UNCHECKED)))
        for label, said in (
            ("another option picked", proof(picked(offer, CHECKED_IT))),
            ("no offer put", proof(picked(shapes.question("Merge now"), "Merge now"))),
            ("the pick at another head", proof(picked(offer, UNCHECKED), _LATER_HEAD)),
            ("a transcript that is not there", waiver_unproved(str(path) + "x", _CHANGE, _HEAD)),
            ("no transcript named", waiver_unproved("", _CHANGE, _HEAD)),
        ):
            check(f"⛔ {label}: the waiver is not proved", bool(said), said)
    alone = shapes.question("It works", "It does not", text=f"{_CHANGE}: {try_it.RUN_ASK}")
    by_address = shapes.question("It works", "It does not", text=f"{_ADDRESS}: does it work?")
    other = shapes.question("It works", "It does not", text=f"{_ADDRESS}1: does it work?")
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


def _a_run(steps: int) -> str:
    return "\n".join([f"The change: {_ADDRESS}.", "Running at:", "- app: http://localhost:18080", "",
                      *(f"{one}. a step at http://localhost:18080/{one} -- observed: 200"
                        for one in range(1, steps + 1))])


def _hold_the_run(check: Callable[[str, bool, str], None],
                  composed: Callable[[str], tuple[dict[str, object] | None, str]],
                  held: dict[str, object]) -> None:
    import config as reader  # noqa: PLC0415
    import try_it  # noqa: PLC0415

    def offered(facts: str = _FACTS) -> tuple[dict[str, object], str, str]:
        put, before = composed(facts)
        listed = _items((put or {}).get("questions"))
        return put or {}, _text(_block(listed[0]).get("question")) if listed else "", before

    held["facts"] = _a_run(3)
    put, said, before = offered()
    check("a run that fits is in the offer whole, and nothing is owed before it",
          _a_run(3) in said and before == "" and try_it.STEPS_BEFORE not in said, said)
    long = held["facts"] = _a_run(200)
    put, said, before = offered()
    lines = said.split("\n")
    check("⛔ a run longer than the tool shows leaves no line of it in the offer, neither a step nor an "
          "address, and is handed over whole for the message before it",
          bool(said) and not {one for one in _a_run(200).split("\n") if one} & set(lines)
          and "localhost" not in said and before == long, said or before)
    check("⛔ and the offer is no longer than the tool shows",
          0 < try_it.dialog_length(said) <= try_it.DIALOG_CHARS, str(try_it.dialog_length(said)))
    held["pointed"] = f"{try_it.STEPS_BEFORE}\nNot every step was run."
    check("⛔ an offer over a run with a step left out says so",
          "Not every step was run." in offered()[1].split("\n"), said)
    held["pointed"] = try_it.STEPS_BEFORE
    held["facts"] = "x" * (try_it.DIALOG_CHARS - try_it.dialog_length(said)
                            + try_it.dialog_length(try_it.STEPS_BEFORE))
    _, full, owed = offered()
    held["facts"] = f"{held['facts']}x"
    _, over_full, over_owed = offered()
    check("⛔ a run that fills the question to its limit is in it, and one character more is not",
          try_it.dialog_length(full) == try_it.DIALOG_CHARS and owed == ""
          and "xx" not in over_full and over_owed == held["facts"], full)
    check("⛔ the offer says once, alone on its line, that the steps are in the message before it",
          lines.count(try_it.STEPS_BEFORE) == 1 and said.count(try_it.STEPS_BEFORE) == 1, said)
    check("⛔ and that offer is the one the hook and the recorder recognise",
          read_offer(put) is not None and question_refusal(put) is None, said)
    check("⛔ the same offer with that line reworded is refused",
          bool(question_refusal(reworded(put, try_it.STEPS_BEFORE, "The steps are above."))), said)
    crowded = _FACTS + "\n- a decision" * 130
    _, _, why = offered(crowded)
    count = re.search(r"by (\d+) characters", why)
    over = int(count[1]) if count else 0
    fits, _, _ = offered(crowded[:-over] if over else crowded)
    short, _, _ = offered(crowded[:1 - over] if over > 1 else crowded)
    check("facts shortened by exactly the count the refusal gives are composed, and by one less are "
          "not", bool(fits) and not short, why)
    with reader.open_surface() as surface:
        rule = " ".join(surface.read().split())
    check("⛔ § 7 quotes the line the offer carries, and no longer says a run is cut at a line",
          f"`{try_it.STEPS_BEFORE}`" in rule and "run is cut at a line" not in rule,
          try_it.STEPS_BEFORE)
    listing = "What is running:\n" + "\n".join(f"- stack-{one}" for one in range(300))
    from unittest import mock  # noqa: PLC0415

    unset: dict[str, object] = {"configured": False, "facts": listing}
    with mock.patch.object(try_it, "decide", return_value=unset):
        _, said, before = offered()
    check("a long listing under no target is pointed at as what is running, and not as steps",
          try_it.RUNNING_BEFORE in said.split("\n") and "stack-" not in said
          and try_it.STEPS_BEFORE not in said and before == listing, said or before)


def _hold_the_composing(check: Callable[[str, bool, str], None]) -> None:
    import _product_documents_suite  # noqa: PLC0415
    import config as reader  # noqa: PLC0415
    import enforce  # noqa: PLC0415
    import _planted_ledgers as plants  # noqa: PLC0415
    import ledger  # noqa: PLC0415
    import qa  # noqa: PLC0415
    import try_it  # noqa: PLC0415

    from unittest import mock  # noqa: PLC0415

    with tempfile.TemporaryDirectory() as made:
        where = os.path.realpath(made)
        repo = plants._scratch_repository(where)  # noqa: SLF001
        project = plants._scratch_project(where, repo, os.path.join(where, "store"))  # noqa: SLF001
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
        section = qa.section(*qa.proven_at(reader.load(project), ["7"], repo, False))
        body = qa.into("# A change\n", section)

        def composed(resolved: reader.Config, facts: str = _FACTS, at: str = head,
                     comments: list[str] | None = None, on_host: str = head,
                     code: int = 0, run: object = None) -> tuple[dict[str, object] | None, str]:
            host = enforce._a_host(comments=comments, head=on_host, code=code)  # noqa: SLF001
            try:
                return compose(resolved, _CHANGE, at, ["7"], repo, body, facts, run, host=host)
            except (OfferError, qa.Unreadable) as error:
                return None, f"{type(error).__name__}: {error}"

        resolved = with_done(CHECK)
        put, why = composed(resolved)
        check("⛔ no offer is composed where nobody read the documents that describe the product",
              put is None and "§ 62" in why, why)
        for shape, fragment in ((None, "no review"), ("open", "left open")):
            _product_documents_suite.plant(resolved, repo, "7", review=shape)
            put, why = composed(resolved)
            check(f"⛔ nor where the reading of them has {fragment}", put is None and fragment in why, why)
        _product_documents_suite.plant(resolved, repo, "7")
        put, why = composed(resolved)
        said = _text(_block(_items((put or {}).get("questions"))[0]).get("question")) if put else ""
        check("the offer carries the change's address, the evidence summary, what runs and the ask",
              _ADDRESS in said and section.splitlines()[0] in said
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
            ("⛔ facts leaving the run no room in the question the tool shows",
             composed(with_done(CHECK), _FACTS + "\n- a decision" * 130), "shorten the facts"),
            ("facts naming no address", composed(with_done(CHECK), "Merge it."), "no address"),
            ("facts whose one address is another page's",
             composed(with_done(CHECK), "See https://a-host/another/page/7 for it."), "no address"),
            ("facts naming work by number alone",
             composed(with_done(CHECK), f"Merge {_ADDRESS}, for #5."), "number alone"),
            ("a host that does not answer", composed(with_done(CHECK), code=1), "Unreadable"),
        ):
            check(f"{label}: no offer is composed, saying why",
                  attempt[0] is None and fragment in attempt[1], f"{attempt}")

        none_behind = qa.into("# A change\n", qa.section(
            *qa.proven_at(reader.load(project), [], repo, True)))
        put, _before = compose(with_done(CHECK), _CHANGE, head, [], repo, none_behind, _FACTS,
                               host=enforce._a_host(head=head), no_item=True)  # noqa: SLF001
        check("a change with no item behind it is offered over the section that says so",
              read_offer(put) is not None, str(put))
        body_file, facts_file = Path(where) / "body.md", Path(where) / "facts.md"
        body_file.write_text(none_behind, encoding="utf-8")
        facts_file.write_text(_FACTS, encoding="utf-8")
        handed: list[tuple[list[str], bool]] = []

        def noting(_resolved: reader.Config, _change: str, _head: str, items: list[str], _root: str,
                   _body: str, _facts: str, _run: object = None, *,
                   no_item: bool = False) -> tuple[dict[str, object], str]:
            handed.append((items, no_item))
            return {}, ""

        with (mock.patch.object(sys.modules[__name__], "compose", noting),
              contextlib.redirect_stdout(io.StringIO())):
            main(["--skills-root", project, "compose", "--change", _CHANGE, "--head", head,
                  "--no-item", "--root", repo, "--body", str(body_file), "--facts",
                  str(facts_file)])
        check("and `compose --no-item` hands that over, with no item named",
              handed == [([], True)], str(handed))

        ran: dict[str, object] = {"head": head}
        named: dict[str, object] = {"configured": True}
        held: dict[str, object] = {"facts": "1. health: a command -- expected 200; observed: 200",
                                   "pointed": try_it.STEPS_BEFORE}
        with (mock.patch.object(try_it, "decide", return_value=named),
              mock.patch.object(try_it, "check", return_value=held)):
            resolved = with_done(CHECK)
            put, why = composed(resolved, run=ran)
            said = json.dumps(put)
            check("where a target is named the offer carries what the run observed and its steps",
                  "observed: 200" in said and "a command" in said, why)
            _hold_the_run(check, lambda facts: composed(resolved, facts, run=ran), held)
            host = enforce._a_host(head=head)  # noqa: SLF001
            over_a_host = functools.partial(compose, host=host)
            body_file.write_text(body, encoding="utf-8")
            run_file = Path(where) / "run.json"
            run_file.write_text(json.dumps(ran), encoding="utf-8")
            for label, steps, owed in (("a run that fits prints no `before`", 2, False),
                                       ("a run that does not prints it whole", 200, True)):
                held["facts"] = _a_run(steps)
                out = io.StringIO()
                with (mock.patch.object(sys.modules[__name__], "compose", over_a_host),
                      contextlib.redirect_stdout(out)):
                    main(["--skills-root", project, "compose", "--change", _CHANGE, "--head", head,
                          "--item", "7", "--root", repo, "--body", str(body_file), "--facts",
                          str(facts_file), "--run", str(run_file)])
                loaded: object = json.loads(out.getvalue())
                printed = _block(loaded)
                check(label, printed.get("put") is True and ("before" in printed) is owed
                      and printed.get("before", held["facts"]) == held["facts"], out.getvalue())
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
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
