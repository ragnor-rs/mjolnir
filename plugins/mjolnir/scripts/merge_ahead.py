#!/usr/bin/env python3
"""Merge a session's changes on the approval its person typed in advance, one record to a commit.

Usage:
    merge_ahead.py read               whether such an approval stands in this session, what it
                                      covers, what it needs and when it ends
    merge_ahead.py admit --change O/R#N (--item I... | --no-item) --head SHA --body F --root T
                         (--criteria-met | --criterion-failing TEXT...) [--undecided TEXT...]
                                      read the change at that commit, and write its `merge_now`
                                      record where the approval covers it

`--undecided` is a design decision nobody settled, once for each: the person answers it with the
merge. `--body` is the change's body as the host holds it. `--skills-root` names where the configuration is
read, the working directory by default.

Exit status: 0 `read` answered, or the record is written and the change merges; 1 the merge is asked,
for the `reasons` printed; 2 the call or the configuration is wrong; 3 no approval in advance covers
the change, so the merge is asked as ever, or a person merges on the host; 4 the person's wording
leaves it open, so the merge is asked with the `options` printed; 5 the change is not ready, so
nothing is written and nothing is asked.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _done_checks as done_checks  # noqa: E402
import _merge_ahead as ahead  # noqa: E402
import _merge_record as merge_record  # noqa: E402
import choices  # noqa: E402
import config as reader  # noqa: E402
import critic  # noqa: E402
import host_checks  # noqa: E402
import ledger  # noqa: E402
import merge_policy  # noqa: E402
import performance  # noqa: E402
import qa  # noqa: E402
from _host_reads import COMMIT, _run_host  # noqa: E402
from _leases import HOST_TIMEOUT  # noqa: E402
from _offer import session_records  # noqa: E402

HostRun = Callable[[list[str], int], tuple[int, str]]
Records = list[dict[str, object]]

ADMITTED, ASKED, WRONG, NOT_COVERED, LEFT_OPEN, NOT_READY = 0, 1, 2, 3, 4, 5
REFUSED = 2
NEEDS = "every check the host reports at the commit being merged has finished and none has failed"
ENDS = ("it ends with this session, when the person says they want to be asked or that nothing "
        "merges, or when they stop the work")


class _Arguments(argparse.Namespace):
    operation: str | None = None
    skills_root: str = "."
    change: str = ""
    item: list[str] | None = None
    no_item: bool = False
    head: str = ""
    body: str = ""
    root: str = "."
    criteria_met: bool = False
    criterion_failing: list[str] | None = None
    undecided: list[str] | None = None


def _covered(approval: ahead.Standing) -> str:
    if not approval.named:
        return "every pull request this session merges"
    return "only " + ", ".join(
        {ahead.CHANGE: "pull request ", ahead.ISSUE: "the pull requests of issue ",
         ahead.EITHER: "pull request or issue "}[one.kind]
        + (f"{one.slug}#{one.number}" if one.slug else one.number) for one in approval.named)


def told(records: Records | None) -> reader.Block:
    if records is None:
        return {"state": "unread",
                "detail": "this session's own record of what was typed could not be read, so the "
                          f"merge is asked ({ahead.CITATION})"}
    approval = ahead.standing(records)
    said: reader.Block = {"state": approval.state}
    if approval.state == ahead.STANDS:
        said.update({"words": approval.words, "typed": approval.at, "covers": _covered(approval),
                     "needs": NEEDS, "ends": ENDS})
    elif approval.state == ahead.OPEN:
        said.update({"detail": "the person's wording leaves open whether merges are approved in "
                               "advance, so the next merge is asked with these options",
                     "options": _options()})
    return said


def _options() -> list[reader.Value]:
    return [{"label": label, "description": said} for label, said in ahead.OPTIONS]


def _reported(change: reader.Block) -> set[str]:
    return {reader.as_text(one.get("workflowName")) or reader.as_text(one.get("name"))
            or reader.as_text(one.get("context"))
            for one in reader.as_blocks(change.get("statusCheckRollup"))}


def _filtered(resolved: reader.Config, change: reader.Block) -> set[str]:
    return {name for one in reader.as_blocks(resolved.get("host.checks"))
            if one.get("paths") and (name := reader.as_text(one.get("workflow")))
            not in _reported(change)}


def _kept_off(resolved: reader.Config, base: str, touched: Sequence[str]) -> set[str]:
    placed = host_checks.reaching(resolved, "pull_request", base, "synchronize", [*touched])
    return {reader.as_text(one.get("workflow")) for one in reader.as_blocks(placed["not_reached"])
            if one.get("answer") == host_checks.OUT_OF_SCOPE}


def _touched(slug: str, number: str, host: Callable[[list[str]], tuple[int, str]],
             counted: reader.Value = None) -> list[str]:
    files, unread = merge_policy.read_files(slug, number, host)
    if unread or counted not in (None, len(files)):
        return []
    return [path for one in files for key in ("filename", "previous_filename")
            if (path := reader.as_text(one.get(key)))]


def checks_unready(resolved: reader.Config, slug: str, change: reader.Block,
                   touched: Sequence[str] = ()) -> tuple[list[str], list[str]]:
    reported = reader.as_blocks(change.get("statusCheckRollup"))
    read_again = done_checks._body_readers(resolved, slug)
    names = _reported(change)
    kept_off = _filtered(resolved, change)
    base = reader.as_text(change.get("baseRefName"))
    if kept_off:
        kept_off &= _kept_off(resolved, base, touched)
    left_out = ({*host_checks.workflows_kept_off(resolved, base, [*touched])}
                if touched else set[str]())
    unready: list[str] = []
    notes: list[str] = []
    for name in merge_policy._expected(resolved):
        if name in names:
            continue
        if name in kept_off:
            notes.append(f"`{name}` is not reported at this commit, and the `paths` its entry "
                         "states keep it off this change")
        elif name in left_out:
            notes.append(f"`{name}` was not run on this change, and is not counted as passed: the "
                         "change touches no file it watches")
        else:
            unready.append(f"`{name}` is stated in `host.checks` and the host reports no run of it")
    notes += [f"`{one['check']}` is not expected on this change, and is not counted as passed: "
              f"{one['because']}" for one in (host_checks.kept_off(resolved, base, [*touched])
                                              if touched else [])
              if one["step"] is not None and one["workflow"] in names]
    for one in reported:
        label = reader.as_text(one.get("name")) or reader.as_text(one.get("context"))
        if reader.as_text(one.get("workflowName")) in read_again:
            continue
        if "context" in one:
            state = reader.as_text(one.get("state"))
            if state != "SUCCESS":
                unready.append(f"`{label}` is {state.lower() or 'unread'}")
        elif reader.as_text(one.get("status")) != merge_policy.FINISHED:
            unready.append(f"`{label}` has not finished")
        elif reader.as_text(one.get("conclusion")) not in merge_policy.NOT_FAILING:
            unready.append(f"`{label}` ended "
                           f"{reader.as_text(one.get('conclusion')).lower() or 'with no verdict'}")
    if not reported and not unready:
        notes.append("the project states no check of the host's and the host reports none")
    return unready, notes


def performance_reasons(resolved: reader.Config, root: str, base: str) -> list[str]:
    try:
        change = performance.change_at(root, f"origin/{base}")
        if not performance.states_any(resolved, change):
            return []
        answer = performance.verdict(resolved, change)
    except (performance.PerformanceError, reader.ConfigError, ledger.LedgerError,
            ledger.Unreadable) as error:
        return [f"the performance targets are unread: {error}"]
    missed = [reader.as_text(one.get("line")).removeprefix("- ")
              for one in reader.as_blocks(answer.get("targets"))
              if one.get("state") != performance.MET]
    return [f"performance target {one}" for one in missed] + [
        f"the change loosens a performance target: {one.removeprefix('- ')}"
        for one in reader.as_texts(answer.get("loosened"))]


def admit(resolved: reader.Config, records: Records | None, change: str, head: str,
          items: list[str], no_item: bool, body: str, root: str, failing: list[str], at: str, *,
          undecided: Sequence[str] = (), host: HostRun = _run_host) -> tuple[reader.Block, int]:
    if merge_policy.mode_of(resolved) == merge_policy.PERSON_ON_HOST:
        return {"detail": f"`{merge_policy.MODE_KEY}` is `{merge_policy.PERSON_ON_HOST}`: the "
                          "person merges on the host and no session does, whatever was approved "
                          "in advance"}, NOT_COVERED
    said = told(records)
    if records is None:
        return said, NOT_COVERED
    approval = ahead.standing(records)
    if approval.state == ahead.OPEN:
        return said, LEFT_OPEN
    if approval.state != ahead.STANDS:
        return {**said, "detail": "no approval in advance stands in this session, so the merge is "
                                  "asked"}, NOT_COVERED
    covered, issue = ahead.covers(approval, change, items)
    if not covered:
        return {**said, "detail": f"the words name another change or issue than {change}, so its "
                                  "merge is asked"}, NOT_COVERED
    slug, _, number = change.rpartition("#")

    def bounded(args: list[str]) -> tuple[int, str]:
        try:
            return host(args, HOST_TIMEOUT)
        except subprocess.TimeoutExpired:
            return 1, f"the host's client did not answer within {HOST_TIMEOUT} s"
        except OSError as error:
            return 1, f"the host's client could not be run: {error}"

    read, unread = merge_policy.read_change(slug, number, bounded)
    unready: list[reader.Value] = []
    if unread:
        return {**said, "unready": [unread]}, NOT_READY
    if read.get("state") != "OPEN" or read.get("isDraft") is not False:
        unready.append(f"{change} is not an open change ready to merge")
    if read.get("headRefOid") != head:
        unready.append(f"{change} is at {read.get('headRefOid')} on the host, not at {head}")
    if unready:
        return {**said, "unready": unready}, NOT_READY
    closes = [str(one.get("number"))
              for one in reader.as_blocks(read.get("closingIssuesReferences"))]
    if issue.isdigit() and closes and issue not in closes:
        return {**said, "detail": f"the words name issue {issue}, and the host reports that "
                                  f"{change} closes {', '.join(closes)}, so its merge is "
                                  "asked"}, NOT_COVERED
    selecting = resolved.selection()["holds"] is True
    touched = (_touched(slug, number, bounded, read.get("changedFiles") if selecting else None)
               if _filtered(resolved, read) or selecting else [])
    pending, notes = checks_unready(resolved, slug, read, touched)
    if pending:
        waiting: list[reader.Value] = [*pending]
        return {**said, "unready": waiting}, NOT_READY
    try:
        verdict = qa.asked(resolved, items, root, body, change, head, host, no_item,
                           question=False)
    except (qa.Unreadable, ledger.Unreadable, critic.Unreadable, choices.Unreadable,
            subprocess.TimeoutExpired) as error:
        return {**said, "unready": [str(error)]}, NOT_READY
    if not verdict["put"]:
        return {**said, "unready": verdict["withdrawn"]}, NOT_READY
    reasons = [f"a criterion of its issue is read as failing: {one}" for one in failing]
    reasons += [f"criterion {reader.as_text(one.get('id'))} of its issue is read as failing"
                for one in reader.as_blocks(verdict.get("criteria"))
                if one.get("reading") == ledger.FAILING]
    reasons += [f"a design decision nobody settled: {one}" for one in undecided]
    taken = reader.as_blocks(verdict.get("choices"))
    reasons += [f"a choice the review found to be the person's: {reader.as_text(one.get('line'))}"
                for one in taken if one.get("decide") is True]
    reasons += performance_reasons(resolved, root, reader.as_text(read.get("baseRefName")))
    if verdict["offer"]:
        reasons.append("the project has a person check the change before it merges, and no such "
                       "check is recorded at this commit: put the offer `merge_offer.py compose` "
                       "prints")
    noted: list[reader.Value] = [*notes]
    if taken:
        said["choices"] = [one.get("line") for one in taken]
    if reasons:
        named: list[reader.Value] = [*reasons]
        return {**said, "reasons": named, "notes": noted}, ASKED
    given = ahead.answer(approval, issue)
    recorded, status = merge_record.write_record(
        change, merge_record.MERGE_QUESTION, given, merge_record.AHEAD_BY, at, head, host,
        verdict=merge_record.APPROVED, ahead=True)
    if status == REFUSED:
        refused: list[reader.Value] = [f"the record could not be written, and running this again "
                                       f"does not change that: {recorded}"]
        return {**said, "reasons": refused, "notes": noted}, ASKED
    if status:
        return {**said, "unready": [recorded]}, NOT_READY
    return {**said, "record": recorded, "notes": noted, "reply": [
        f"{change} was merged at {head} on the approval given in advance, typed {approval.at}: "
        f'"{approval.words}".',
        "Say with it what the merge question would have carried: the change's address, the issue "
        "and its title, the runs, each design decision, every line under `choices`, each "
        "criterion held or unread, and what the project's merge policy did not find proven, where "
        "it states one."]}, ADMITTED


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--skills-root", default=".")
    sub = parser.add_subparsers(dest="operation")
    sub.add_parser("read")
    command = sub.add_parser("admit")
    command.add_argument("--change", required=True, help="<owner>/<repo>#<number>")
    carried = command.add_mutually_exclusive_group(required=True)
    carried.add_argument("--item", action="append", default=None, help="an item it carries")
    carried.add_argument("--no-item", action="store_true", help="no item is behind the change")
    command.add_argument("--head", required=True, help="the change's head commit, whole")
    command.add_argument("--body", required=True, help="the change's body, as the host holds it")
    command.add_argument("--root", default=".", help="the tree the change's work is in")
    stated = command.add_mutually_exclusive_group(required=True)
    stated.add_argument("--criteria-met", action="store_true",
                        help="this pass read no criterion of the item as failing")
    stated.add_argument("--criterion-failing", action="append", default=None,
                        help="a criterion read as failing, once for each")
    command.add_argument("--undecided", action="append", default=None,
                         help="a design decision nobody settled, once for each")
    return parser


def _print(said: Mapping[str, reader.Value]) -> None:
    print(json.dumps(said, indent=2, ensure_ascii=False))


def main(argv: list[str]) -> int:
    parser = _parser()
    args = parser.parse_args(argv, namespace=_Arguments())
    if args.operation is None:
        parser.print_usage(sys.stderr)
        return WRONG
    records = session_records()
    if args.operation == "read":
        _print(told(records))
        return ADMITTED
    if not merge_record.CHANGE_ADDRESS.match(args.change) or not COMMIT.match(args.head):
        print("`--change` is `<owner>/<repo>#<number>` and `--head` the whole commit.",
              file=sys.stderr)
        return WRONG
    try:
        body = Path(args.body).read_text(encoding="utf-8")
        said, code = admit(
            reader.load(args.skills_root), records, args.change, args.head, args.item or [],
            args.no_item, body, os.path.abspath(args.root), args.criterion_failing or [],
            time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), undecided=args.undecided or [])
    except (OSError, UnicodeDecodeError, reader.ConfigError, qa.QAError, ledger.LedgerError,
            critic.CriticError) as error:
        print(str(error), file=sys.stderr)
        return WRONG
    _print({"admitted": code == ADMITTED, **said})
    return code


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
