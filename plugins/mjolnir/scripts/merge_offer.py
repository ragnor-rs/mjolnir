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

Exit status: 0 composed or recorded, 1 refused or the host did not take the record, 2 something could
not be read, the session's transcript included, 3 no pick stands, so nothing was recorded and the
offer is put again.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from _offer import (  # noqa: E402
    CHECKED, CHECKED_IT, CITATION, LATER as LATER, PUT_OFF, THE_ASK, UNCHECKED, WAIVED, _CLOSING,
    _address, _block, _items, _text, approval_contradicted as approval_contradicted,
    its_question as its_question, offer_answer, read_offer as read_offer,
    session_records as session_records,
)
import _merge_record as merge_record  # noqa: E402

if TYPE_CHECKING:
    import config as reader

    HostRun = Callable[[list[str], int], tuple[int, str]]

CARRIER_CLASS = "guard"

CHECK = "human_verification"


QUESTION_TOOL = "AskUserQuestion"


class OfferError(Exception):
    pass


class Unreadable(Exception):
    pass


def compose(resolved: reader.Config, change: str, head: str, items: list[str], root: str, body: str,
            facts: str, run: object = None, *,
            host: HostRun | None = None, no_item: bool = False) -> tuple[dict[str, object], str]:
    import config as reader  # noqa: PLC0415
    import _change_issue as change_issue  # noqa: PLC0415
    import _item_names as item_names  # noqa: PLC0415
    import local_checks  # noqa: PLC0415
    import qa  # noqa: PLC0415
    import try_it  # noqa: PLC0415

    verdict = qa.asked(resolved, items, root, body, change, head, host, no_item, facts)
    if not verdict["put"]:
        raise OfferError("the merge ask is withdrawn, so no offer is composed: "
                         + "; ".join(reader.as_texts(verdict["withdrawn"])))
    open_choices = [reader.as_text(reader.as_block(one).get("line"))
                    for one in reader.as_list(verdict["choices"])
                    if reader.as_block(one).get("decide") is True]
    if open_choices:
        raise OfferError("a choice is the person's to decide, and the offer has no option for it: put "
                         "it as a question of its own, keep the answer with `research.py "
                         "answer-choice`, and compose the offer again: " + "; ".join(open_choices))
    if not verdict["offer"]:
        raise OfferError(f"`{CHECK}` does not wait on the offer here: it is answered at {head}, "
                         "no such check stands before the merge, or the merge is a person's on the "
                         f"host. Put the plain merge ask, or the check alone ({CITATION}).")
    told = facts.strip()
    if not re.search(_address(change), told):
        raise OfferError(f"the facts carry no address of {change} on the host; the ask names the "
                         "change by its full address (schema § The loop → The ask names the change "
                         "by its address on the host).")
    key = item_names.tracker_key(resolved.skills_root)
    bare = item_names.unnamed(told, key)
    if bare:
        raise OfferError(item_names.refusal(bare, "The facts file"))
    misplaced = item_names.misplaced(told, "The facts file", key)
    if misplaced:
        raise OfferError(misplaced)
    slug, _, number = change.rpartition("#")
    if number in item_names.without_issue(told, key):
        behind = [change_issue.Naming(item, f"`--item {item}` was given",
                                      "pass `--no-item` in its place") for item in items]
        behind += change_issue.named_in(slug, body, local_checks.branch_of(root), key)
        if behind:
            raise OfferError(change_issue.contradiction(number, behind, "The facts file"))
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


AGAIN = (f"Nothing was recorded, and neither the check nor the merge is approved: put the offer "
         f"again, as `merge_offer.py compose` prints it ({CITATION}).")


def record(change: str, head: str, by: str, records: Iterable[Mapping[str, object]] | None,
           at: str, *, host: HostRun | None = None) -> tuple[str, int]:
    import found_work  # noqa: PLC0415

    if records is None:
        return ("⛔ Not established: this session's transcript could not be read, so whether the "
                "person picked an option is unknown. Nothing was recorded, and putting the offer "
                f"again would not be read either ({CITATION}).", 2)
    kind = offer_answer(records, change, head)
    written = {
        CHECKED: (merge_record.APPROVED, merge_record.APPROVED, CHECKED_IT, by, ""),
        WAIVED: (merge_record.WAIVED, merge_record.APPROVED, UNCHECKED, by,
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
    said, code = merge_record.write_offer(change, checked, merged, given, who, at, head, note, run=host)
    return said, 1 if code == merge_record.WRITE_UNKNOWN else code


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


def reworded(put: Mapping[str, object], said: str, instead: str) -> dict[str, object]:
    loaded: object = json.loads(json.dumps(put).replace(said, instead))
    return _block(loaded)


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
