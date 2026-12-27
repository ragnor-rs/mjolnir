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
    open_change.py --self-test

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
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest.mock
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, NoReturn, Optional

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _git_refs as git_refs  # noqa: E402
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
    self_test: bool = False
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
    made.add_argument("--self-test", action="store_true")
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
    if args.self_test:
        return args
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


def hold_what_was_shown(args: _Arguments, resolved: config.Config) -> str:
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
    return qa.section(answers, proven)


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

    apart = qa.differs(body, shown)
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


# --- self-test ---------------------------------------------------------------


def _view(**over: object) -> str:
    """What the host's read of a change prints, in the fields this command reads."""
    shown: dict[str, object] = {
        "number": 7, "url": "https://example.test/an-owner/a-repo/pull/7", "state": "OPEN",
        "baseRefName": "release/x", "headRefName": "feature/7-x", "title": "T", "isDraft": False,
        "milestone": None, "labels": [], "assignees": [], "reviewRequests": [],
    }
    shown.update(over)
    return json.dumps(shown)


def _world(tmp: str) -> tuple[str, tempfile.TemporaryDirectory[str]]:
    """A clone whose claim `feature/7-x` was cut from `release/x`, the grouping value `x`'s branch.

    Built as `claim.py`'s own suite builds it, with a shipped example as the configuration, so the
    base is derived the way a role's call derives it and not handed in. The directory is handed
    back with the clone, since the world is removed once nothing holds it.
    """
    import _test_fixtures as fixtures  # noqa: PLC0415
    stack = tempfile.TemporaryDirectory(dir=tmp)
    origin, one, _two = fixtures._bare_world(stack)
    del origin
    claim.git(one, "config", "user.email", "one")
    claim.git(one, "config", "user.name", "One")
    claim.git(one, "checkout", "--quiet", "-b", "release/x")
    (Path(one) / "release.txt").write_text("x\n")
    claim.git(one, "add", "release.txt")
    claim.git(one, "commit", "--quiet", "-m", "release x")
    claim.git(one, "push", "--quiet", "origin", "release/x")
    claim.git(one, "checkout", "--quiet", "-b", "feature/7-x")
    claim.record_base(one, "feature/7-x", "release/x")
    stated = Path(one) / ".claude" / "mjolnir.yaml"
    stated.parent.mkdir()
    shipped = HERE.parent / "config" / "examples" / "github-issues.yaml"
    stated.write_text(shipped.read_text())
    claim.git(one, "add", "-f", ".claude/mjolnir.yaml")
    claim.git(one, "commit", "--quiet", "-m", "the configuration")
    claim.git(one, "push", "--quiet", "origin", "feature/7-x")
    return one, stack


def _write_section(args: _Arguments, resolved: config.Config) -> None:
    import qa  # noqa: PLC0415

    body = Path(str(args.body_file))
    body.write_text(qa.into(body.read_text(), qa.section(*qa.proven_at(
        resolved, args.item, str(args.repo_root), args.no_item))))


def _hold_what_was_shown(check: Callable[[str, bool, str], None]) -> None:
    import _proof_suite as planted  # noqa: PLC0415
    import corrections  # noqa: PLC0415
    import qa  # noqa: PLC0415

    print("\nA change opens only once every test result it owes has passed at its commit:")

    class Unasked:
        def invoke(self, operation: str, *_args: object) -> corrections.Answered:
            raise AssertionError(f"the tracker was asked for {operation}")

    with tempfile.TemporaryDirectory() as made:
        where = Path(made).resolve()
        flow: config.Block = {"does": "signs in", "expects": "is in", "path": planted.FLOW}

        def a_change(name: str, *tiers: config.Block) -> planted.Change:
            return planted.Change(str(where / name), *tiers)

        def attempt(one: planted.Change, *more: str, body: Optional[str] = None,
                    tracker: Optional[corrections.Tracker] = None) -> tuple[int, str, int]:
            file = where / "body.md"
            branch = claim.git(one.root, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
            claim.git(one.root, "push", "--quiet", "origin", branch)
            if body is None:
                body = qa.into("A summary.\n", one.section(no_item="--no-item" in more))
            file.write_text(body)
            if "--no-item" not in more:
                one.documents("main")
            calls: list[Sequence[str]] = []

            def host(argv: Sequence[str], _timeout: int) -> tuple[int, str]:
                calls.append(argv)
                return ((0, "https://example.test/o/r/pull/7") if argv[2] == "create"
                        else (0, _view(baseRefName="main", headRefName=branch)))

            said = io.StringIO()
            with (unittest.mock.patch.object(sys.modules[__name__], "_run", host),
                  contextlib.redirect_stdout(said), contextlib.redirect_stderr(said)):
                code = main(["--repo", "an-owner/a-repo", "--branch", branch, "--title", "T",
                             "--body-file", str(file), "--repo-root", one.root,
                             "--source-root", one.root, "--skills-root", one.root, *more], tracker)
            return code, said.getvalue(), len(calls)

        one = a_change("one", planted.AFFECTED, planted.END_TO_END)
        one.plan(planted.a_line(scenarios=[flow]))
        code, said, asked = attempt(one, tracker=Unasked())
        check("⛔ two owed results nobody took: one refusal names both and what takes each, with "
              "neither the host nor the tracker asked",
              code == REFUSED and asked == 0 and planted.UNIT in said and planted.FLOW in said
              and "local_tests.py run" in said and "scenarios.py run" in said, said)
        git = claim.git
        seen: list[str] = []

        def noting(root: str | Path, *args: str, check: bool = True,
                   timeout: float | None = None) -> subprocess.CompletedProcess[str]:
            seen.append(args[0])
            return git(root, *args, check=check, timeout=timeout)

        with (unittest.mock.patch.object(claim, "git", noting),
              unittest.mock.patch.object(git_refs, "git", noting)):
            code, said, asked = attempt(one, "--grouping-value", "x", tracker=Unasked())
        check("⛔ and with a grouping value the remote is not asked for the base first",
              code == REFUSED and asked == 0 and planted.UNIT in said
              and not {"fetch", "ls-remote"} & {*seen}, repr(seen))
        for label, script, status, count, fragment in (
                ("a failed unit run", "exit 1\n", 0, 5, "failing"),
                ("a unit run that executed nothing", "echo executed 0\n", 0, 5,
                 "executed nothing"),
                ("a failed scenario", "echo executed 3\n", 1, 5, "failed at"),
                ("a scenario that executed nothing", "echo executed 3\n", 0, 0,
                 "executed nothing")):
            one.write("affected.sh", script)
            one.commit()
            one.tests()
            one.flows(status, count)
            code, said, asked = attempt(one, tracker=Unasked())
            check(f"⛔ {label} is refused, nothing asked",
                  code == REFUSED and asked == 0 and fragment in said, said)
        one.flows()
        one.write("later.txt", "x\n")
        one.commit()
        code, said, asked = attempt(one, tracker=Unasked())
        check("⛔ results taken at another commit are refused, nothing asked",
              code == REFUSED and asked == 0 and said.count("taken at another commit") == 2, said)
        one.tests()
        one.flows()
        fake = corrections.FakeTracker("the item")
        code, said, asked = attempt(one, tracker=fake)
        check("with each passed at the published commit, it opens",
              code == OPENED and asked == 2, said)
        by_hand = qa.into("A summary.\n", one.section()).replace("| 5 |", "| 50 |", 1)
        code, said, asked = attempt(one, body=by_hand, tracker=fake)
        check("⛔ a figure of the section changed by hand is refused",
              code == REFUSED and asked == 0 and "written by hand" in said, said)
        code, said, asked = attempt(one, body="A summary.\n", tracker=fake)
        check("⛔ and so is a body with no section",
              code == REFUSED and asked == 0 and "carries no `Evidence`" in said, said)
        code, said, _asked = attempt(one, "--no-item", body="A summary.\n", tracker=fake)
        check("⛔ stated to have no issue, on the branch of one that keeps a plan, is refused",
              code == REFUSED and "issue 1's" in said, said)

        two = a_change("two", planted.AFFECTED)
        two.plan(planted.a_line(readings=[{"who": "the designer", "at": "the spacing"}]),
                 {**planted.a_line(reason="nothing can show it"), "id": "c2"})
        two.tests()
        code, said, _asked = attempt(two, tracker=fake)
        check("a criterion left to a person and one with a reason hold nothing back",
              code == OPENED, said)
        three = a_change("three", planted.AFFECTED)
        code, said, asked = attempt(three, tracker=fake)
        check("⛔ an issue with no kept plan owes its unit tests all the same",
              code == REFUSED and asked == 0 and planted.UNIT in said, said)
        three.tests()
        check("and opens once they passed", attempt(three, tracker=fake)[0] == OPENED, "")
        claim.git(three.root, "checkout", "--quiet", "--no-track", "-b", "version-notes")
        code, said, _asked = attempt(three, "--no-item", tracker=fake)
        check("⛔ a change with no issue behind it is refused without them",
              code == REFUSED and planted.UNIT in said, said)
        three.tests()
        code, said, _asked = attempt(three, "--no-item", tracker=fake)
        check("and opens with them", code == OPENED, said)
        code, said, _asked = attempt(three, body="A summary.\n", tracker=fake)
        check("⛔ a branch naming no issue is refused where nothing says whether one is behind it",
              code == REFUSED and "--no-item" in said, said)

        wide = planted.Change(str(where / "wide"), planted.AFFECTED, planted.PAID, follows=True)
        wide.plan(planted.a_line(scenarios=[flow]))
        wide.was_read("medium")
        wide.tests()
        wide.declines()
        code, said, asked = attempt(wide, tracker=Unasked())
        check("⛔ after a no to the scenarios the radius adds, the change still waits for its own",
              code == REFUSED and asked == 0 and planted.FLOW in said
              and f"`{planted.OTHER}`:" not in said, said)
        wide.flows()
        code, said, _asked = attempt(wide, tracker=fake)
        check("and opens once they passed", code == OPENED, said)

        def lets_through(_args: _Arguments, _resolved: config.Config) -> str:
            return one.section()

        one.write("affected.sh", "exit 1\n")
        one.commit()
        one.tests()
        one.flows()
        caught = attempt(one, tracker=fake)[0] == REFUSED
        with unittest.mock.patch.object(sys.modules[__name__], "hold_what_was_shown",
                                        lets_through):
            check("⛔ planted: with the refusal left out, that change would have opened",
                  caught and attempt(one, tracker=fake)[0] == OPENED, "")


def _hold_the_test_plan(check: Callable[[str, bool, str], None]) -> None:
    import _product_documents_suite  # noqa: PLC0415
    import corrections  # noqa: PLC0415
    import _record_store as record_store  # noqa: PLC0415
    import product_documents  # noqa: PLC0415
    import qa  # noqa: PLC0415
    import _planted_ledgers as plants  # noqa: PLC0415

    print("\nA test plan or a scenario changed with no go is refused before the host is called:")
    unit: config.Block = {"checks": "a half is rounded down", "critical": "it moves money"}
    soft: config.Block = {**unit, "checks": "a half is rounded somehow"}

    def planned(line: config.Block) -> config.Block:
        return {"format": 1, "item": "7", "criteria": [{
            "id": "c1", "text": "it rounds", "units": [line],
            "scenarios": [{"does": "pays", "expects": "a receipt", "path": "e2e/test_new.py"}]}]}

    with tempfile.TemporaryDirectory() as tmp:
        root = plants._a_repository(tmp)
        body = Path(tmp) / "body.md"
        body.write_text("A summary.\n")
        resolved = config.load(plants._a_project(tmp, root, str(Path(tmp) / "store"),
                                                 register_carried=True, e2e_needs=""))
        claim.git(root, "branch", "-m", "feature", "feature/7-x")
        args = read(["--repo", "an-owner/a-repo", "--branch", "feature/7-x", "--title", "T",
                     "--body-file", str(body), "--repo-root", root, "--source-root", root])
        tracker = corrections.FakeTracker("the item")
        directory = Path(record_store.record_store(resolved, root)) / test_plan.SUBDIR \
            / record_store.repository_key(root) / "7"
        scenario = Path(root) / "e2e" / "test_new.py"
        suite = test_plan.suite_of(resolved)

        def keep(line: config.Block) -> None:
            directory.mkdir(parents=True, exist_ok=True)
            (directory / "condition.json").write_text(json.dumps(
                test_plan.condition_of("7", "acceptance", ["it rounds"])))
            frozen.freeze(str(directory), "7", None, planned(line))
            (directory / test_plan.TESTS).write_text(json.dumps(planned(line)))

        def commit(text: str) -> None:
            scenario.write_text(text)
            claim.git(root, "add", "-A")
            claim.git(root, "commit", "--quiet", "--allow-empty", "-m", "the work")

        def opens() -> tuple[bool, str]:
            try:
                return True, "\n".join(hold_what_stands(args, resolved, "main", tracker))
            except Refused as error:
                return False, str(error)

        def reading() -> frozen.Reading:
            return frozen.reading(str(directory), root, "7", suite, frozen.TreeFiles(root),
                                  "main", tracker=tracker)

        def approve() -> None:
            held = reading()
            frozen.answer(str(directory), root, "7", held, suite, tracker, held.waiting[0].ident,
                          frozen.APPROVED, "yes", "A. Person", "main")

        opened_so, said = opens()
        check("an item with no kept test plan opens as before, with a note",
              opened_so and "no test plan is kept" in said, said)
        keep(unit)
        commit("def test_new():\n    assert paid() == 1\n")
        frozen.record_texts(str(directory), root, reading(), suite, "main")
        opened_so, said = opens()
        check("a plan and a scenario as they stand open", opened_so, said)
        keep(soft)
        opened_so, said = opens()
        check("⛔ a reworded line is refused, with the old line and the new one",
              not opened_so and "- unit test: checks: a half is rounded down" in said
              and "+ unit test: checks: a half is rounded somehow" in said, said)
        approve()
        opened_so, said = opens()
        check("with the person's go it opens", opened_so, said)
        tracker.answers = "failed"
        opened_so, said = opens()
        check("⛔ where the answers cannot be read it is refused as unread",
              not opened_so and "unread" in said, said)
        tracker.answers = "as sent"
        stood = scenario.read_text()
        commit("def test_new():\n    assert paid()\n")
        scenario.write_text(stood)
        opened_so, said = opens()
        check("⛔ a changed scenario the branch committed is refused by its name, though the work "
              "tree hides it", not opened_so and "the scenario file e2e/test_new.py" in said, said)
        claim.git(root, "checkout", "--", "e2e/test_new.py")
        frozen.repair(str(directory), root, "7", reading(), "e2e/test_new.py", "a renamed page")
        opened_so, said = opens()
        check("with a repair stated for that edit it opens, and the repair is named with what it "
              "changed", opened_so and "a renamed page" in said
              and "  - " in said and "  +     assert paid()" in said, said)
        commit("def test_new():\n    pass\n")
        opened_so, said = opens()
        check("⛔ and an edit after the repair is refused", not opened_so, said)
        approve()
        opened_so, said = opens()
        check("until the person approves it", opened_so, said)

        def nothing(*_given: object) -> list[frozen.Change]:
            return []

        commit("def test_new():\n    return\n")
        caught = not opens()[0]
        with unittest.mock.patch.object(frozen, "file_changes", nothing):
            check("⛔ planted: with the comparison left out, that edit would have opened",
                  caught and opens()[0], "")

        def made(skills_root: str) -> tuple[bool, str]:
            args.skills_root = skills_root
            body.write_text(qa.into("A summary.\n", "what the tests showed"))
            try:
                with unittest.mock.patch.object(sys.modules[__name__], "hold_what_was_shown",
                                                return_value="what the tests showed"):
                    return True, "\n".join(prepared(args, tracker)[2])
            except Refused as error:
                return False, str(error)

        origin = str(Path(tmp) / "origin.git")
        claim.git(root, "init", "--quiet", "--bare", "-b", "main", origin)
        claim.git(root, "remote", "add", "origin", origin)
        claim.git(root, "push", "--quiet", "origin", "main")
        opened_so, said = made(resolved.skills_root)
        check("⛔ the command itself refuses that edit before it makes any call",
              not opened_so and "the scenario file e2e/test_new.py" in said, said)
        empty = Path(tmp) / "empty"
        empty.mkdir()
        opened_so, said = made(str(empty))
        check("⛔ and refuses as unread where no configuration is named",
              not opened_so and "unread" in said, said)
        approve()
        opened_so, said = made(resolved.skills_root)
        check("⛔ once the person approved it, an item with no reading of its documents is refused, "
              "and never as none affected", not opened_so and "no result says" in said
              and "product_documents.py keep" in said, said)
        _product_documents_suite.plant(resolved, root, "7", "main")
        opened_so, said = made(resolved.skills_root)
        check("and with a reading that matches the pushed commit it goes on", opened_so, said)
        with unittest.mock.patch.object(product_documents, "result_missing", return_value=None):
            commit("def test_new():\n    return 2\n")
            planted = hold_the_documents(args, resolved, "main")
        try:
            hold_the_documents(args, resolved, "main")
            said = "it was not refused"
        except Refused as error:
            said = str(error)
        check("⛔ content committed after the reading is refused, naming what moved, and with that "
              "comparison left out it would have opened",
              planted == [] and "e2e/test_new.py" in said and "changed" in said, said)
        args.item = ["8"]
        try:
            hold_the_documents(args, resolved, "main")
            said = "it was not refused"
        except Refused as error:
            said = str(error)
        check("⛔ an item the branch does not name is held by `--item`", "item 8" in said, said)


def self_test() -> int:
    import _product_documents_suite  # noqa: PLC0415

    failures = 0

    def check(label: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'} {label}" + ("" if ok else f" -- {detail}"))
        if not ok:
            failures += 1

    def refused(words: list[str]) -> bool:
        try:
            read(words)
        except Refused:
            return True
        return False

    def host(create: tuple[int, str], listed: tuple[int, str] = (0, "[]"),
             viewed: Optional[tuple[int, str]] = None) -> tuple[Runner, list[list[str]]]:
        calls: list[list[str]] = []

        def run(argv: Sequence[str], _timeout: int) -> tuple[int, str]:
            calls.append(list(argv))
            if list(argv[:3]) == ["gh", "pr", "create"]:
                return create
            if list(argv[:3]) == ["gh", "pr", "list"]:
                return listed
            if list(argv[:3]) == ["gh", "api", "rate_limit"]:
                return 0, "1798416000"
            return viewed or (0, _view())

        return run, calls

    print("The command line states the change and no other field:")
    with tempfile.TemporaryDirectory() as tmp:
        body = Path(tmp) / "body.md"
        body.write_text("A summary.\n")
        words = ["--repo", "an-owner/a-repo", "--branch", "feature/7-x", "--title", "T",
                 "--body-file", str(body), "--repo-root", tmp, "--source-root", tmp]
        check("a full command line reads", not refused(words))
        for label, extra in (("a milestone", ["--milestone", "0.2.0"]),
                             ("a label", ["--label", "x"]),
                             ("an assignee", ["--assignee", "x"]),
                             ("a reviewer", ["--reviewer", "x"]),
                             ("a project", ["--project", "x"]),
                             ("a draft state", ["--draft"]),
                             ("a base typed per pass", ["--base", "main"])):
            check(f"refused: {label}", refused([*words, *extra]))
        for flag in ("--repo", "--branch", "--title", "--body-file", "--repo-root",
                     "--source-root"):
            at = words.index(flag)
            check(f"refused: no {flag}", refused(words[:at] + words[at + 2:]))
        check("refused: a repository that is not OWNER/REPO",
              refused(["--repo", "a-repo", *words[2:]]))

    print("\n⛔ The base is the branch the claim was cut from, never the host's default:")
    with tempfile.TemporaryDirectory() as tmp:
        one, _kept = _world(tmp)
        body = Path(tmp) / "body.md"
        body.write_text("A summary of the change.\n")
        args = read(["--repo", "an-owner/a-repo", "--branch", "feature/7-x", "--title", "T",
                     "--body-file", str(body), "--repo-root", one, "--source-root", one,
                     "--grouping-value", "x", "--skills-root", one])
        _write_section(args, config.load(one))
        _product_documents_suite.plant(config.load(one), one, "7", "release/x")
        try:
            base, _body, _notes = prepared(args)
        except Refused as error:
            base = f"refused: {error}"
        check("the base derived from the claim and the grouping value is `release/x`",
              base == "release/x", base)
        run, calls = host((0, "https://example.test/an-owner/a-repo/pull/7"))
        report = opened(args, base, run)
        # ⛔ The exact call: a create carrying any other field reads as not this one.
        check("⛔ the recorded create carries the base, the head, the title and the body file, "
              "and no other field",
              calls[0] == ["gh", "pr", "create", "--repo", "an-owner/a-repo", "--base",
                           "release/x", "--head", "feature/7-x", "--title", "T",
                           "--body-file", str(body)], repr(calls[0]))
        check("the change is read back as opened, with nothing unstated",
              report["exit"] == OPENED and report["unstated"] == [] and report["differs"] == []
              and report["number"] == 7, repr(report))
        exact = calls[0]
        this_module = sys.modules[__name__]
        kept_call = create_call

        def with_milestone(*given: str) -> list[str]:
            return [*kept_call(*given), "--milestone", "x"]

        setattr(this_module, "create_call", with_milestone)
        try:
            run, planted_calls = host((0, "https://example.test/an-owner/a-repo/pull/7"))
            opened(args, base, run)
        finally:
            setattr(this_module, "create_call", kept_call)
        check("planted: a create carrying a milestone besides is read as not that call",
              planted_calls[0] != exact and planted_calls[0][-2:] == ["--milestone", "x"],
              repr(planted_calls[0]))
        missing = read(["--repo", "an-owner/a-repo", "--branch", "feature/7-x", "--title", "T",
                        "--body-file", str(body), "--repo-root", one, "--source-root", one,
                        "--skills-root", one])
        try:
            prepared(missing)
            check("with no grouping value, the recorded base refuses rather than the default",
                  False, "it was not refused")
        except Refused as error:
            check("with no grouping value, the recorded base refuses rather than the default",
                  "release/x" in str(error) and "person's call" in str(error), str(error))
        secret = Path(tmp) / "secret.md"
        secret.write_text("token ghp_" + "a" * 36 + "\n")
        leaking = read(["--repo", "an-owner/a-repo", "--branch", "feature/7-x", "--title", "T",
                        "--body-file", str(secret), "--repo-root", one, "--source-root", one,
                        "--grouping-value", "x", "--skills-root", one])
        _write_section(leaking, config.load(one))
        try:
            prepared(leaking)
            check("a body carrying a credential is refused before any host call", False,
                  "it was not refused")
        except Refused as error:
            check("a body carrying a credential is refused before any host call",
                  "outward check" in str(error), str(error))

        secret.write_text("A plain body.\n")
        _write_section(leaking, config.load(one))

        def elsewhere(*_given: object) -> str:
            return "this session was opened elsewhere"

        with unittest.mock.patch.object(leads, "sent_refusal", elsewhere):
            try:
                prepared(leaking)
                said = ""
            except Refused as error:
                said = str(error)
        check("⛔ a session that may not write to Mjolnir's tracker opens no change",
              "opened elsewhere" in said, said)


        (Path(one) / "plugins/mjolnir/.claude-plugin").mkdir(parents=True)
        (Path(one) / "plugins/mjolnir/.claude-plugin/plugin.json").write_text('{"name": "mjolnir"}')
        secret.write_text("`claim.py take` took 8,437 ms.\n")
        _write_section(leaking, config.load(one))
        held = os.environ.get("CLAUDE_CONFIG_DIR")
        os.environ["CLAUDE_CONFIG_DIR"] = str(Path(tmp) / "settings")
        try:
            leads.keep({"kind": "length", "name": "claim.py take", "reason": "",
                        "versions": ["0.2.1"], "figure": 8437})
            prepared(leaking)
            check("⛔ a body carrying a figure kept from another project is refused", False,
                  "it was not refused")
        except Refused as error:
            check("⛔ a body carrying a figure kept from another project is refused",
                  "beside a figure" in str(error) and "437" not in str(error), str(error))
        finally:
            if held is None:
                os.environ.pop("CLAUDE_CONFIG_DIR")
            else:
                os.environ["CLAUDE_CONFIG_DIR"] = held

    _hold_the_test_plan(check)
    _hold_what_was_shown(check)

    print("\nThe change is read back from the host, never from the call's exit status:")
    with tempfile.TemporaryDirectory() as tmp:
        args = read(["--repo", "an-owner/a-repo", "--branch", "feature/7-x", "--title", "T",
                     "--body-file", str(Path(tmp) / "b.md"), "--repo-root", tmp,
                     "--source-root", tmp])
        one_open: list[dict[str, object]] = [{"number": 7,
                                               "url": "https://example.test/p/pull/7"}]
        run, calls = host((1, "a client's own words"), (0, json.dumps(one_open)))
        report = opened(args, "release/x", run)
        check("a create that failed with a change open on the head reads as opened, not retried",
              report["exit"] == OPENED and report.get("read_by_head") is True
              and sum(c[:3] == ["gh", "pr", "create"] for c in calls) == 1, repr(report))
        run, calls = host((124, "stopped at its 120 s bound"), (0, "[]"))
        report = opened(args, "release/x", run)
        check("a create cut short with nothing open on the head is not opened, and not retried",
              report["exit"] == NOT_OPENED
              and sum(c[:3] == ["gh", "pr", "create"] for c in calls) == 1, repr(report))
        run, _ = host((124, ""), (1, "API rate limit exceeded"))
        report = opened(args, "release/x", run)
        check("a throttled read-back is unread, naming the wait the host states",
              report["exit"] == UNREAD and "2026-12-28 00:00 UTC" in str(report["read_back"]),
              repr(report))
        run, _ = host((0, "https://example.test/p/pull/7"), viewed=(1, "Bad gateway"))
        check("a read-back the host did not answer is unread, never opened",
              opened(args, "release/x", run)["exit"] == UNREAD)
        run, _ = host((0, "https://example.test/p/pull/7"), viewed=(0, _view(
            milestone={"title": "0.2.0"}, labels=[{"name": "x"}], assignees=[{"login": "x"}],
            reviewRequests=[{"login": "y"}], isDraft=True)))
        report = opened(args, "release/x", run)
        check("each of the five fields the host reads as set is named under `unstated`",
              report["unstated"] == ["milestone", "labels", "assignees", "requested reviewers",
                                     "draft"], repr(report))


    print("\nA client's hint on stderr is not read as its answer:")
    hinted = [sys.executable, "-c", "import json, sys; print(json.dumps({'state': 'OPEN'})); "
              "print('hint: a banner', file=sys.stderr)"]
    code, said = _run(hinted, READ_TIMEOUT)
    check("a clean exit's answer is stdout alone, and parses",
          code == 0 and said == '{"state": "OPEN"}', repr(said))
    failed = [sys.executable, "-c", "import sys; print('a reason', file=sys.stderr); sys.exit(3)"]
    code, said = _run(failed, READ_TIMEOUT)
    check("a failed call still carries what it printed on stderr",
          code == 3 and "a reason" in said, repr(said))
    print(f"\n{'FAILED' if failures else 'passed'}: {failures} failure(s).")
    return 1 if failures else 0


def main(argv: list[str], tracker: Optional[corrections.Tracker] = None) -> int:
    try:
        args = read(argv)
    except Refused as error:
        print(f"refused: {error} ({CITATION})", file=sys.stderr)
        return REFUSED
    if args.self_test:
        # ⚠️ The fixtures' git chatter is the suite's, not the reader's.
        with contextlib.redirect_stderr(io.StringIO()):
            return self_test()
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
