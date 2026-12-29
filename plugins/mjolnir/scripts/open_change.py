#!/usr/bin/env python3
"""The finishing role's open: the one command a change is opened through.

The rule is `plugins/mjolnir/config/schema.md § 7 -> A change opened outside the finishing role's
command, held at the call`, cited and not restated. This module makes the host's create call inside
its own process, as `land.py` makes the merge, so the guard sees this command and never the client
call it makes, and refuses the same create typed by hand.

Usage:
    open_change.py --repo OWNER/REPO --branch BRANCH --title TEXT --body-file FILE \
        --repo-root DIR --source-root DIR [--remote NAME] \
        [--grouping-value VALUE [--grouping NAME]] [--skills-root DIR] [--item ID]... [--no-item]

A change carries the base, the head, the title and the body, and nothing else (§ 6 -> The pull
request title and body). The base is derived here, by `claim.change_base`, from the claim's branch
and the grouping value the item carries, so it is the branch the claim was cut from and never one
typed per pass. The title is held to the project's form and the title and body to the outward check
before anything is written; a refusal opens nothing. So are the kept test plan of each item the branch
carries, or `--item` names, and its written scenarios as the branch has them: a change to either
that neither the person's recorded go nor a stated repair settles is refused with what changed
(§ 47). And so is the reading of the documents that describe the product: an item's change with none
kept, or one that no longer matches the pushed commit, is refused (§ 62). No word sets any other
field: a milestone, a label, an assignee, a reviewer, a project or a draft state is refused on the
command line, since no step states when a change carries one.

The change is read back from the host after the create and never from the call's exit status, and
the create is never retried: a call that died after the host opened the change is read back by its
head. The output is one JSON document naming the change, the five fields no step sets, and under
`unstated` each one the host reads as set.

Exit status: 0 the change is read back as open; 4 it is read back as not opened, the call's own
output named; 2 whether it opened could not be read back; 1 the command line, the base, the title
or the body was refused.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime
import json
import re
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, NoReturn, Optional

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import boundary  # noqa: E402 -- the outward check on what the change carries
import claim  # noqa: E402 -- the one derivation of a change's base
import config  # noqa: E402 -- the one typing of a parsed document
import frozen  # noqa: E402
import holder  # noqa: E402
import leads  # noqa: E402
import test_plan  # noqa: E402
import title_form  # noqa: E402 -- what a title opens with

if TYPE_CHECKING:
    import corrections

OPENED = 0
REFUSED = 1
UNREAD = 2
NOT_OPENED = 4

CITATION = "schema § 7 → A change opened outside the finishing role's command, held at the call"
# The file name the guard and the finishing role's step 5 know this command by.
NAME = "open_change.py"
SLUG = re.compile(r"^[^/\s#]+/[^/\s#]+$")
ADDRESS = re.compile(r"https?://\S+/pull/(?P<number>\d+)")
# ⚠️ Generous, since a host's create can be slow; a call cut short is read back by its head.
CREATE_TIMEOUT = 120
READ_TIMEOUT = 60
# What the read-back asks the host for: the change, and every field no step sets.
FIELDS = ("number,url,state,baseRefName,headRefName,title,isDraft,milestone,labels,assignees,"
          "reviewRequests")
SURFACE = "the change"

# A runner: the argument list, the timeout, and back the exit status and the combined output.
Runner = Callable[[Sequence[str], int], tuple[int, str]]


class _Arguments(argparse.Namespace):
    repo: Optional[str] = None
    branch: Optional[str] = None
    title: Optional[str] = None
    body_file: Optional[str] = None
    repo_root: Optional[str] = None
    source_root: Optional[str] = None
    remote: str = "origin"
    grouping_value: Optional[str] = None
    grouping: Optional[str] = None
    skills_root: str = "."
    item: list[str] = []
    no_item: bool = False


class Refused(Exception):
    """The command line, the base, the title or the body is not one this command opens."""


class _Parser(argparse.ArgumentParser):
    """A parser that raises rather than exits, so a refused word is this command's refusal."""

    def error(self, message: str) -> NoReturn:
        raise Refused(message)


def parser() -> _Parser:
    """The one grammar of this command. ⛔ It takes no word that sets another field."""
    made = _Parser(prog=NAME, add_help=False, allow_abbrev=False,
                   description=(__doc__ or "").splitlines()[0])
    made.add_argument("--repo", default=None, help="OWNER/REPO, the repository the change is in")
    made.add_argument("--branch", default=None, help="the claim's branch, the change's head")
    made.add_argument("--title", default=None, help="the title `title_form.py render` produced")
    made.add_argument("--body-file", default=None, help="the body file step 5 wrote")
    made.add_argument("--repo-root", default=None, help="the code root, stated and never inherited")
    made.add_argument("--source-root", default=None,
                      help="the session's opening directory, for the outward check")
    made.add_argument("--remote", default="origin")
    made.add_argument("--grouping-value", default=None,
                      help="the value the item carries for a grouping the project plans in")
    made.add_argument("--grouping", default=None, help="that grouping's name, where several")
    made.add_argument("--skills-root", default=".",
                      help="the root the configuration is resolved relative to")
    made.add_argument("--item", action="append", default=list[str](),
                      help="an item the change carries whose identifier the branch does not name")
    made.add_argument("--no-item", action="store_true", help="no item is behind the change")
    return made


def read(argv: Sequence[str]) -> _Arguments:
    """The arguments, or `Refused` naming what is wrong."""
    args = parser().parse_args(list(argv), namespace=_Arguments())
    for flag, value in (("--repo", args.repo), ("--branch", args.branch),
                        ("--title", args.title), ("--body-file", args.body_file),
                        ("--repo-root", args.repo_root), ("--source-root", args.source_root)):
        if value is None or not value.strip():
            raise Refused(f"{flag} is required")
    if not SLUG.match(str(args.repo)):
        raise Refused(f"--repo {args.repo!r} is not OWNER/REPO")
    if str(args.branch).startswith("-"):
        raise Refused("--branch names no branch")
    if args.grouping is not None and args.grouping_value is None:
        raise Refused("--grouping names the grouping a --grouping-value belongs to")
    return args


# --- before the write: the base, the title and the body ---------------------


def _published(root: str, remote: str, branch: str) -> str:
    for ref in (f"refs/remotes/{remote}/{branch}", f"refs/heads/{branch}"):
        with contextlib.suppress(test_plan.Unreadable):
            return test_plan._git(root, "rev-parse", "--verify", "--quiet",
                                  f"{ref}^{{commit}}").strip()
    raise test_plan.Unreadable(f"no commit of `{branch}` is here to read")


def hold_what_was_shown(args: _Arguments, resolved: config.Config) -> dict[str, str]:
    import _record_store as record_store  # noqa: PLC0415
    import proof  # noqa: PLC0415
    import qa  # noqa: PLC0415

    root, branch = str(args.repo_root), str(args.branch)
    try:
        commit = _published(root, args.remote, branch)
        tree = proof.tree_of(root, branch)
        if tree is None:
            raise Refused(proof.refused(proof.read(resolved, root, branch, commit, [])))
        answers, proven = qa.proven_at(resolved, args.item, tree, args.no_item, commit)
    except (qa.QAError, qa.Unreadable, record_store.Unreadable, record_store.LedgerError,
            test_plan.Unreadable, OSError) as error:
        raise Refused(f"what the change's tests showed: {error}") from None
    if proven.refusals:
        raise Refused(proof.refused(proven))
    return qa.sections(answers, proven)


def hold_what_stands(args: _Arguments, resolved: config.Config, base: str,
                     tracker: Optional[corrections.Tracker] = None) -> list[str]:
    import _record_store as record_store  # noqa: PLC0415
    import _ports as port  # noqa: PLC0415

    root, branch = str(args.repo_root), str(args.branch)
    notes: list[str] = []
    refused: list[str] = []
    try:
        store = Path(record_store.record_store(resolved, root)) / test_plan.SUBDIR \
            / record_store.repository_key(root)
        kept = sorted(each.name for each in store.iterdir()) if store.is_dir() else []
        items = [name for name in kept if name in args.item or claim.ref_is_for_item(branch, name)]
        items = [name for name in items if (store / name / test_plan.TESTS).exists()
                 or (store / name / frozen.RECORD).exists()]
        for name in sorted({*args.item} - {*items}) or ([] if items else [branch]):
            notes.append(f"no test plan is kept for {name}, so there is none to hold (§ 47)")
        for name in items:
            commit = _published(root, args.remote, branch)
            read_back = frozen.report(name, frozen.reading(
                str(store / name), root, name, test_plan.suite_of(resolved),
                frozen.CommitFiles(root, commit), base, commit,
                tracker if tracker is not None else port.Port(resolved)))
            if read_back.get("holds") is not True:
                refused.append(frozen.refusal(read_back))
            notes.extend(config.as_texts(read_back.get("notes")))
            notes.extend(
                "\n".join([f"a repair is stated for {config.as_text(one.get('subject'))}: "
                           f"{config.as_text(one.get('why'))}", *frozen.differences(one)])
                for one in config.as_blocks(read_back.get("repairs")))
    except (test_plan.Unreadable, test_plan.PlanError, record_store.Unreadable, OSError) as error:
        raise Refused(f"what stands of the item's test plan is unread, so nothing is opened: "
                      f"{error}") from None
    if refused:
        raise Refused("the kept test plan or a written scenario changed with neither the person's "
                      "go nor a stated repair (§ 47):\n" + "\n".join(refused))
    return notes


def hold_the_documents(args: _Arguments, resolved: config.Config, base: str) -> list[str]:
    import _record_store as record_store  # noqa: PLC0415
    import product_documents  # noqa: PLC0415
    import proof  # noqa: PLC0415

    root, branch = str(args.repo_root), str(args.branch)
    try:
        top = record_store.top(root)
        items = proof.items_of(resolved, top, branch, args.item, args.no_item)
        commit = _published(root, args.remote, branch) if items else ""
        refused = [why for why in (product_documents.result_missing(resolved, top, one, commit, base)
                                   for one in items) if why]
    except (test_plan.Unreadable, product_documents.Unreadable, record_store.Unreadable,
            record_store.LedgerError, proof.ProofError, OSError) as error:
        raise Refused("which documents the change made wrong is unread, so nothing is opened: "
                      f"{error}") from None
    if refused:
        raise Refused("\n".join(refused))
    return [] if items else ["no item is behind this change, so no reading of the documents that "
                             "describe the product is held (§ 62); its review reads them"]


def prepared(args: _Arguments,
             tracker: Optional[corrections.Tracker] = None) -> tuple[str, str, list[str]]:
    """`(the base, the body's text, notes)`, or `Refused` before anything is sent to the host."""
    if not config.configured(args.skills_root):
        raise Refused(f"`{args.skills_root}` states no configuration, so the title's form and what "
                      "stands of the item's test plan are unread: name the project with "
                      "`--skills-root` (§ 2, § 47)")
    try:
        loaded = config.load(args.skills_root)
    except (config.ConfigError, OSError) as error:
        raise Refused(f"the configuration did not resolve, so the title's form is "
                      f"unread: {error}") from None
    verdict, why = title_form.holds(loaded, str(args.title))
    if verdict is False:
        raise Refused(f"the title: {why}")
    shown = hold_what_was_shown(args, loaded)
    try:
        body = Path(str(args.body_file)).read_text(encoding="utf-8")
    except OSError as error:
        raise Refused(f"the body file could not be read: {error}") from None
    import qa  # noqa: PLC0415

    apart = qa.apart(body, shown)
    if apart:
        raise Refused(apart)
    try:
        base, note = claim.change_base(
            str(args.repo_root), args.remote, branch=args.branch,
            grouping_value=args.grouping_value, grouping=args.grouping,
            skills_root=args.skills_root,
        )
    except claim.ClaimError as error:
        raise Refused(f"the base: {error}") from None
    notes = [*([note] if note else []), f"the title: {why}",
             *hold_what_stands(args, loaded, base, tracker),
             *hold_the_documents(args, loaded, base)]
    said, code = boundary.write_report(f"{args.title}\n\n{body}", SURFACE,
                                       args.skills_root, args.source_root)
    if code != 0:
        raise Refused(f"the outward check refused the title or the body:\n{said}")
    private = leads.sent_refusal([f"{args.title}\n\n{body}"], boundary.side_of_repo(str(args.repo)),
                                 holder.identity())
    if private:
        raise Refused(private)
    return base, body, notes


# --- the create, and reading it back ------------------------------------------


def _run(argv: Sequence[str], timeout: int) -> tuple[int, str]:
    try:
        proc = subprocess.run(list(argv), capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return 124, f"stopped at its {timeout} s bound"
    except OSError as error:
        return 127, f"{type(error).__name__}: {error}"
    # ⛔ On a clean exit the answer is stdout alone: the host's client prints hints on stderr,
    # a banner read with the answer leaves a JSON read-back unparsed and a landing unread.
    if proc.returncode == 0:
        return 0, proc.stdout.strip()
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def create_call(slug: str, base: str, head: str, title: str, body_file: str) -> list[str]:
    """⛔ The one create this command makes: the base, the head, the title, the body, no more."""
    return ["gh", "pr", "create", "--repo", slug, "--base", base, "--head", head,
            "--title", title, "--body-file", body_file]


def _throttled(said: str) -> bool:
    return "rate limit" in said.lower()


def _wait_named(run: Runner) -> str:
    """The read-back's answer to a throttle: the host's own reset, read from its limit endpoint.

    ⛔ Waited out by the wait the host names, never re-asked at once; the limit endpoint is not
    counted against the limit, so asking it costs the throttled budget nothing.
    """
    back, said = run(["gh", "api", "rate_limit", "--jq",
                      "[.resources.core.reset, .resources.graphql.reset] | max"], READ_TIMEOUT)
    reset = said.strip()
    if back == 0 and reset.isdigit():
        at = datetime.datetime.fromtimestamp(int(reset), tz=datetime.timezone.utc)
        return (f"the host throttled the read; read it again at the host's reset, "
                f"{at:%Y-%m-%d %H:%M} UTC, never at once")
    return ("the host throttled the read, and its reset could not be read; read the limit "
            "endpoint before reading again, never at once")


def _parsed(said: str) -> config.Value:
    try:
        loaded: object = json.loads(said or "null")
        return config.as_value(loaded)
    except (json.JSONDecodeError, ValueError):
        return None


def unstated(change: config.Block) -> list[str]:
    """Each field no step sets that the host reads as set on the change."""
    found: list[str] = []
    if change.get("milestone"):
        found.append("milestone")
    for field, name in (("labels", "labels"), ("assignees", "assignees"),
                        ("reviewRequests", "requested reviewers")):
        if change.get(field):
            found.append(name)
    if change.get("isDraft") is True:
        found.append("draft")
    return found


def opened(args: _Arguments, base: str, run: Runner) -> dict[str, object]:
    """Make the create once, then read the change back from the host."""
    slug, head, title = str(args.repo), str(args.branch), str(args.title)
    code, said = run(create_call(slug, base, head, title, str(args.body_file)), CREATE_TIMEOUT)
    report: dict[str, object] = {"repo": slug, "base": base, "head": head, "call_exit": code,
                                 "call_said": said[-2000:]}
    found = ADDRESS.search(said) if code == 0 else None
    address: Optional[str] = found.group(0) if found else None
    if address is None:
        # ⛔ A failed or timed-out create is read back by its head, never retried: the host may
        # have opened the change before the call died.
        back, listed = run(["gh", "pr", "list", "--repo", slug, "--head", head, "--state",
                            "open", "--json", "number,url"], READ_TIMEOUT)
        parsed = _parsed(listed) if back == 0 else None
        if not isinstance(parsed, list):
            report.update(opened=None, exit=UNREAD, read_back=(
                _wait_named(run) if _throttled(listed) else
                f"the host did not say whether a change is open on the head: {listed[-500:]}"))
            return report
        changes = config.as_list(parsed)
        if not changes:
            report.update(opened=False, exit=NOT_OPENED,
                          read_back="no change is open on the head")
            return report
        if len(changes) > 1:
            report.update(opened=None, exit=UNREAD,
                          read_back=f"{len(changes)} changes are open on the head")
            return report
        address = str(config.as_block(changes[0]).get("url") or "")
        report["read_by_head"] = True
    back, viewed = run(["gh", "pr", "view", address, "--repo", slug, "--json", FIELDS],
                       READ_TIMEOUT)
    shown = _parsed(viewed) if back == 0 else None
    if not isinstance(shown, dict):
        report.update(opened=None, exit=UNREAD, address=address, read_back=(
            _wait_named(run) if _throttled(viewed)
            else f"the host's answer did not parse: {viewed[-500:]}"))
        return report
    change = config.as_block(shown)
    differs = [f"{name}: {change.get(field)!r}, given {given!r}"
               for field, name, given in (("baseRefName", "base", base),
                                          ("headRefName", "head", head),
                                          ("title", "title", title))
               if change.get(field) != given]
    report.update(
        opened=change.get("state") == "OPEN",
        exit=OPENED if change.get("state") == "OPEN" else NOT_OPENED,
        number=change.get("number"), address=change.get("url"), state=change.get("state"),
        fields={"milestone": change.get("milestone"), "labels": change.get("labels"),
                "assignees": change.get("assignees"),
                "requested_reviewers": change.get("reviewRequests"),
                "draft": change.get("isDraft")},
        unstated=unstated(change), differs=differs,
    )
    return report


def main(argv: list[str], tracker: Optional[corrections.Tracker] = None) -> int:
    try:
        args = read(argv)
    except Refused as error:
        print(f"refused: {error} ({CITATION})", file=sys.stderr)
        return REFUSED
    try:
        base, _body, notes = prepared(args, tracker)
    except Refused as error:
        print(f"refused: {error} ({CITATION})", file=sys.stderr)
        return REFUSED
    report = opened(args, base, _run)
    report["notes"] = notes
    print(json.dumps(report, indent=2, ensure_ascii=False))
    code = report.get("exit")
    return code if isinstance(code, int) else UNREAD


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
