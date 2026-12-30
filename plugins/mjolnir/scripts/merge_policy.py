#!/usr/bin/env python3
"""Admit a proven change to the merge without the ask, where a project states that it may.

The rule is `plugins/mjolnir/config/schema.md § 49`, which states it and the
argument behind it. Neither is restated here.

⛔ **This module never merges, and never asks.** It takes the readings § 49
names about a change at its head, and where every one of them admits, it writes
§ 7's `merge_now` record naming the policy. Where any reading does not admit,
nothing is written and the finishing role asks, as it would with no setting at
all.

⛔ **A project stating `merge.mode: ask`, or nothing, reads none of this.**
`decide` and `admit` exit 3 before anything is read, so such a project's route
is exactly the one § The loop states.

Usage:
    merge_policy.py [--skills-root S] form       the readings, the record and the tier format
    merge_policy.py [--skills-root S] decide --change O/R#N --item I [--root R]
                                                 every reading, and whether the policy admits
    merge_policy.py [--skills-root S] admit --change O/R#N --item I [--root R]
                                                 the same, then the record where it admits
    merge_policy.py critic-ran                   the SubagentStop hook: record a critic's ending

Exit status: 3 the project states no policy, so the merge is asked; 0 the
policy admits (for `admit`: and the record was written); 1 it does not, the
item keeps no ledger, or the record could not be written, so the merge is
asked; 2 the configuration, the tree, a ledger that exists or the bundle could
not be read, so the merge is asked.
`critic-ran` exits 0 whatever it found: a hook that fails here would stop a
subagent for a record nothing has asked for yet.
"""

from __future__ import annotations

import argparse
import datetime
import functools
import json
import os
import re
import subprocess
import sys
import tempfile
from typing import TYPE_CHECKING, Callable, NamedTuple, Protocol

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader, never a second parser
import critic  # noqa: E402 -- the agent id's shape and the findings digest, never a second copy
import host_checks  # noqa: E402
from globs import glob as glob  # noqa: E402, PLC0414
import throttle  # noqa: E402 -- the one reading of a refusal for a rate limit
import _merge_record as merge_record  # noqa: E402
import _qa_dormant as dormancy  # noqa: E402

if TYPE_CHECKING:
    import proof

# The class this hook carrier declares beside itself (§ Whether a project can adopt
# → Which carriers are classified). `critic-ran` refuses nothing: it records what
# the harness reported, for a later reading to hold a pass against.
CARRIER_CLASS = "reading"

CITATION = "§ 49"
MODE_KEY = "merge.mode"
TIERS_KEY = "merge.tiers"
ASK = "ask"
AUTO = merge_record.AUTO
PERSON_ON_HOST = merge_record.PERSON_ON_HOST
CRITIC_TYPE = "mjolnir:critic"
SUBDIR = "critics"
HOST_TIMEOUT = 60
GITHUB = "github"
GATE_GREEN = "gate_green"
MERGED = "merged"
HUMAN = "human"
REGISTER_KEY = "e2e_register.carrier"
SUITES_KEY = "test_tiers.tiers"
END_TO_END = "end_to_end"
SCOPE_KEY = "contract.scope"
UNCOVERED = "uncovered"
THREAD_PAGE = 100

# The host's own spellings of a check that finished and did not fail. ⚠️ GitHub's,
# since the policy reads that host alone; another host's change falls back to the
# ask, named, rather than read in this vocabulary.
FINISHED = "COMPLETED"
PASSED = "SUCCESS"
NOT_FAILING = (PASSED, "NEUTRAL", "SKIPPED")
HOSTED = "host"
QA_USE = "qa"
CHANGE = re.compile(r"^(?P<slug>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)#(?P<number>\d+)$")

KEPT = "kept_bundle"
READINGS = ("tier", "bundle", "critic", END_TO_END, "done", "settings", "threads")
MERGE_SETTINGS = ("merge", SCOPE_KEY, "qa_passes", "done", "host.kind", "host.repo", "host.checks",
                  reader.SELECTION_KEY, reader.TYPE_CHECK_KEY, "e2e_register", "test_tiers", reader.RADIUS_KEY,
                  reader.PRODUCT_DOCUMENTS_KEY)
CHANGE_EVENTS = ("pull_request", "pull_request_review", "pull_request_review_comment")
GUARDED_KEY = f"{reader.RADIUS_KEY}.guarded"
RUN_OF = re.compile(r"/actions/runs/(\d+)(?:/|$)")
SKIPPED = "SKIPPED"

# ⛔ Names and a pointer, never a second statement of § 49's table: what each
# reading admits on is the surface's, and `decide` prints each one's answer.
FORM: reader.Block = {
    "rule": f"schema.md {CITATION}",
    "setting": f"`{MODE_KEY}: {AUTO}`, with `{TIERS_KEY}` as an optional limit; `{ASK}`, or "
               "nothing, reads none of this",
    "readings": list[reader.Value](READINGS),
    "decide": "each reading's `admits`, with what admitted it or `why` it did not, and "
              "`fell_back` naming every reason; a reading that does not apply carries "
              "`applies: false`, and `not_applied` names it",
}


class Reads(Protocol):
    """What the policy needs of a configuration: its root, and one dotted key at a time."""

    @property
    def skills_root(self) -> str: ...

    def get(self, path: str, default: reader.Value = None) -> reader.Value: ...


HostRun = Callable[[list[str]], tuple[int, str]]
Reading = dict[str, reader.Value]


class Unreadable(Exception):
    """The configuration, the tree, the ledger or the bundle could not be read."""


class ItemState(NamedTuple):
    answer: reader.Block
    bundle: reader.Block
    tree_head: str
    store: str
    repository: str
    tied: reader.Block | None = None
    ties_unread: str = ""
    no_ledger: str = ""
    unproven: tuple[str, ...] = ()
    items: tuple[str, ...] = ()
    sections: dict[str, str] = {}
    documents: Callable[[str], list[str]] | None = None
    declined: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()
    choices: tuple[dict[str, object], ...] = ()
    others: tuple[reader.Block, ...] = ()


class Readable(Protocol):
    """What the hook reads its payload from: standard input, or a stand-in in the suite."""

    def read(self) -> str: ...


# --- the tiers ---------------------------------------------------------------


def _whole(value: reader.Value) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def tier_reading(tiers: list[reader.Block], files: list[reader.Block]) -> Reading:
    """The first tier that holds the change, or why none does."""
    if not files:
        return {"admits": False, "why": "the host listed no file the change touches"}
    paths: list[str] = []
    for entry in files:
        paths.append(reader.as_text(entry.get("filename")))
        previous = reader.as_text(entry.get("previous_filename"))
        if previous:
            paths.append(previous)
    # ⛔ A file the host lists with no line added and none deleted is unmeasured
    # rather than zero: a binary or a mode change has a size no line bound reads.
    # A rename is no exception, since the host's `renamed` covers a rename whose
    # content changed too, and nothing in its listing tells the two apart.
    unmeasured = [reader.as_text(entry.get("filename")) for entry in files
                  if not _whole(entry.get("additions")) and not _whole(entry.get("deletions"))]
    if unmeasured:
        return {"admits": False,
                "why": f"{len(unmeasured)} file(s) the host lists with no line changed, first "
                       f"{unmeasured[0]}: a binary, a mode change or a rename has a size no "
                       "bound reads"}
    added = sum(_whole(entry.get("additions")) or 0 for entry in files)
    deleted = sum(_whole(entry.get("deletions")) or 0 for entry in files)
    misses: list[reader.Value] = []
    for tier in tiers:
        name = reader.as_text(tier.get("name"))
        globs = [glob(text) for text in reader.as_texts(tier.get("paths"))]
        outside = [path for path in paths if not any(rule.fullmatch(path) for rule in globs)]
        bound_lines = _whole(tier.get("max_changed_lines"))
        bound_deletions = _whole(tier.get("max_deleted_lines"))
        if outside:
            misses.append(f"{name}: {len(outside)} path(s) outside it, first {outside[0]}")
        elif bound_lines is None or added + deleted > bound_lines:
            misses.append(f"{name}: {added + deleted} lines changed, its bound {bound_lines}")
        elif bound_deletions is None or deleted > bound_deletions:
            misses.append(f"{name}: {deleted} lines deleted, its bound {bound_deletions}")
        else:
            return {"admits": True, "tier": name, "lines": added + deleted, "deletions": deleted}
    return {"admits": False, "lines": added + deleted, "deletions": deleted,
            "why": "no tier holds the change" + (": " + "; ".join(str(m) for m in misses)
                                                 if misses else ", and none is stated")}


# --- the host ----------------------------------------------------------------


def run_host(args: list[str]) -> tuple[int, str]:
    """One call to the host's client; a failure to run it is an exit status, never a raise."""
    # ⛔ An `api` call asks for the response's headers, where the host states how
    # long a refusal for a rate limit lasts; they are taken out of a body that answered.
    included = args[:1] == ["api"]
    sent = ["api", "--include", *args[1:]] if included else args
    try:
        done = subprocess.run(["gh", *sent], capture_output=True, text=True, check=False,
                              timeout=HOST_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as error:
        return 1, f"{type(error).__name__}: {error}"
    # ⛔ Standard error too where the call failed: it is where the client prints
    # the host's own line, a refusal for a rate limit's among them.
    if done.returncode != 0:
        return done.returncode, throttle.refused_text(done.stdout, done.stderr)
    return done.returncode, throttle.body_of(done.stdout) if included else done.stdout


def _unanswered(printed: str, unread: str, what: str) -> str:
    """Why a failed read admits nothing: a refusal for a rate limit named with its wait.

    ⛔ Never read as the host not answering where it refused for a rate limit: the
    reason names the limit and the wait, and the policy is asked again once it has
    passed. The policy admits nothing either way, which is its direction.
    """
    found = throttle.reading(printed)
    if found is None:
        return unread
    return throttle.refusal(what, found, "Ask the policy again")


def _parsed(out: str) -> reader.Value:
    loaded: object = json.loads(out or "null")
    return reader.as_value(loaded)


def read_change(slug: str, number: str, host: HostRun) -> tuple[reader.Block, str | None]:
    """The change's state, head, file count, the items it closes and its checks at its head."""
    code, out = host(["pr", "view", number, "--repo", slug, "--json",
                      "state,isDraft,headRefOid,changedFiles,statusCheckRollup,"
                      "closingIssuesReferences,baseRefName,body"])
    if code != 0:
        return {}, _unanswered(out, "the host did not answer for the change", "the change")
    try:
        return reader.as_block(_parsed(out)), None
    except ValueError:
        return {}, "the host's answer about the change did not parse"


def read_files(slug: str, number: str, host: HostRun) -> tuple[list[reader.Block], str | None]:
    """Every file the change touches, with its lines added and deleted and its old path."""
    code, out = host(["api", "--paginate", f"repos/{slug}/pulls/{number}/files?per_page=100",
                      "--jq", ".[]"])
    if code != 0:
        return [], _unanswered(out, "the host did not list the change's files",
                               "the change's files")
    files: list[reader.Block] = []
    try:
        for line in out.splitlines():
            if line.strip():
                files.append(reader.as_block(_parsed(line)))
    except ValueError:
        return [], "the host's list of the change's files did not parse"
    return files, None


THREADS_QUERY = (
    "query($owner:String!,$name:String!,$number:Int!){repository(owner:$owner,name:$name)"
    "{pullRequest(number:$number){reviewThreads(first:%d){totalCount nodes{isResolved}}}}}"
    % THREAD_PAGE
)


def threads_reading(slug: str, number: str, host: HostRun) -> Reading:
    """Whether every review thread on the change is resolved."""
    owner, name = slug.split("/", 1)
    code, out = host(["api", "graphql", "-f", f"query={THREADS_QUERY}", "-f", f"owner={owner}",
                      "-f", f"name={name}", "-F", f"number={number}"])
    if code != 0:
        return {"admits": False, "why": _unanswered(
            out, "the host did not answer for the change's threads", "the change's threads")}
    try:
        threads = _parsed(out)
    except ValueError:
        return {"admits": False, "why": "the host's answer about the threads did not parse"}
    for key in ("data", "repository", "pullRequest", "reviewThreads"):
        threads = reader.as_block(threads).get(key)
    threads = reader.as_block(threads)
    total = threads.get("totalCount")
    nodes = reader.as_blocks(threads.get("nodes"))
    if not isinstance(total, int) or isinstance(total, bool) or total != len(nodes):
        return {"admits": False,
                "why": f"the host listed {len(nodes)} of {total!r} threads, so the rest are unread"}
    open_threads = sum(1 for node in nodes if node.get("isResolved") is not True)
    if open_threads:
        return {"admits": False, "why": f"{open_threads} review thread(s) unresolved"}
    return {"admits": True, "threads": total}


def _expected(resolved: Reads) -> list[str]:
    """Every `host.checks` workflow a change's own event starts.

    ⚠️ An entry stating no trigger is expected too, and so is one whose `paths`
    keep it off this change: a run the host did not report is unread, so the
    policy falls back rather than reading its absence as a pass. The ones § 2's
    selection keeps off are the caller's to take away.
    """
    import type_check  # noqa: PLC0415

    return sorted({reader.as_text(entry.get("workflow"))
                   for entry in reader.as_blocks(resolved.get("host.checks"))
                   if type_check.on_a_change(reader.as_patterns(entry.get("triggers")))})


def _workflow_of(entry: reader.Block) -> str:
    return (reader.as_text(entry.get("workflowName")) or reader.as_text(entry.get("name"))
            or reader.as_text(entry.get("context")))


def _run_of(entry: reader.Block) -> str:
    found = RUN_OF.search(reader.as_text(entry.get("detailsUrl")))
    return found.group(1) if found else ""


def _replaced(entry: reader.Block, by: reader.Block) -> bool:
    if _run_of(entry) == _run_of(by) or by.get("status") != FINISHED:
        return False
    if SKIPPED in (entry.get("conclusion"), by.get("conclusion")):
        return entry.get("conclusion") == SKIPPED != by.get("conclusion")
    before, after = (reader.as_text(one.get("startedAt")) for one in (entry, by))
    return bool(before) and before < after


def _line_of(event: str | None) -> str | None:
    return CHANGE_EVENTS[0] if event in CHANGE_EVENTS else event


def current_checks(rollup: list[reader.Block],
                   events_of: Callable[[str], dict[str, str]]) -> list[reader.Block]:
    jobs: dict[tuple[str, str], list[reader.Block]] = {}
    for entry in rollup:
        if "context" not in entry:
            jobs.setdefault((_workflow_of(entry), reader.as_text(entry.get("name"))),
                            []).append(entry)
    events: dict[str, dict[str, str]] = {}
    gone: list[reader.Block] = []
    for (workflow, _), entries in jobs.items():
        if len({_run_of(entry) for entry in entries}) < 2:
            continue
        if workflow not in events:
            events[workflow] = events_of(workflow)
        event = events[workflow]
        gone += [entry for entry in entries if entry.get("status") == FINISHED and any(
            _line_of(event.get(_run_of(entry), "")) == _line_of(event.get(_run_of(other)))
            and _replaced(entry, other)
            for other in entries)]
    return [entry for entry in rollup if not any(entry is one for one in gone)]


def _not_passed(workflow: str, rollup: list[reader.Block], jobs: tuple[str, ...] = ()) -> str:
    entries = [entry for entry in rollup if _workflow_of(entry) == workflow]
    if not entries:
        return f"`{workflow}` is not reported at the head"
    named = [entry for entry in entries if any(
        entry.get("name") == job or reader.as_text(entry.get("name")).startswith(f"{job} (")
        for job in jobs)]
    entries = named or entries
    for entry in entries:
        ended = reader.as_text(entry.get("state" if "context" in entry else "conclusion"))
        if "context" not in entry and entry.get("status") != FINISHED:
            return f"`{workflow}` has not finished"
        if ended != PASSED:
            beside = "" if named or len(entries) < 2 else (
                f" in its job `{reader.as_text(entry.get('name'))}`, and `host.checks` names no "
                "job of it that the host reports as the check's")
            return f"`{workflow}` ended {ended or 'with no conclusion'}{beside}"
    return ""


def _unhosted(answer: reader.Block) -> str:
    entries = reader.as_blocks(answer.get("entries"))
    if not entries:
        return "no checker is stated"
    local = [reader.as_text(entry.get("command")) for entry in entries
             if entry.get("answered_by") != HOSTED or not entry.get("workflow")]
    if not local:
        return ""
    held = " under a baseline" if reader.as_list(answer.get("baseline")) else ""
    return f"no workflow answers {', '.join(f'`{command}`' for command in local)}{held}"


def _kept_off(resolved: Reads, base: str,
              paths: Callable[[], list[str]] | None) -> tuple[list[str], list[reader.Block]]:
    if (not isinstance(resolved, reader.Config) or paths is None or not base
            or host_checks.selection_for(resolved, base)["holds"] is not True):
        return [], []
    touched = paths()
    if not touched:
        return [], []
    return (host_checks.workflows_kept_off(resolved, base, touched),
            host_checks.kept_off(resolved, base, touched))


def _shared(resolved: Reads, reported: set[str]) -> dict[str, list[str]]:
    held = {*_expected(resolved), *reported}
    shared: dict[str, list[str]] = {}
    for entry in reader.as_blocks(resolved.get("host.checks")):
        workflow = reader.as_text(entry.get("workflow"))
        steps = [reader.as_text(member.get(reader.STEP))
                 for member in reader.as_blocks(entry.get("jobs")) if reader.STEP in member]
        if steps and workflow in held:
            shared.setdefault(workflow, []).extend(steps)
    return shared


def _shown(resolved: Reads, workflow: str, job: str) -> tuple[str, ...]:
    if not isinstance(resolved, reader.Config):
        return (job,)
    import check_host_checks  # noqa: PLC0415 -- read only where an entry names a job

    return job, check_host_checks.shown_job_name(
        str(resolved.code_root), reader.as_text(resolved.get("host.kind")), workflow, job)


def _unpassed(resolved: Reads, rollup: list[reader.Block],
              paths: Callable[[], list[str]] | None) -> list[str]:
    wrong: list[str] = []
    for index, stated in enumerate(reader.as_blocks(resolved.get("host.checks"))):
        workflow = reader.as_text(stated.get("workflow"))
        ran = [(reader.as_text(one.get("name")), reader.as_text(one.get("conclusion")))
               for one in rollup if "context" not in one and workflow
               == _workflow_of(one)]
        if not ran:
            continue
        if PASSED not in {ended for _name, ended in ran}:
            wrong.append(f"`{workflow}`")
            continue
        jobs = [job for job in reader.as_blocks(stated.get("jobs")) if reader.STEP not in job]
        owned: dict[int, list[str]] = {}
        claimed: set[str] = set()
        for place, job in enumerate(jobs):
            shown = _shown(resolved, workflow, reader.as_text(job.get("job")))
            mine = [(name, ended) for name, ended in ran
                    if name in shown or any(name.startswith(f"{one} (") for one in shown)]
            claimed.update(name for name, _ended in mine)
            owned[place] = [ended for _name, ended in mine]
        unclaimed = [name for name, ended in ran if ended != PASSED and name not in claimed]
        for place, job in enumerate(jobs):
            if PASSED in owned[place] or not owned[place] and not unclaimed:
                continue
            filters = reader._path_filter(job, f"host.checks[{index}].jobs.paths")
            if filters and paths is not None and host_checks.filtered_out(filters, paths()):
                continue
            wrong.append(f"the `{reader.as_text(job.get('job'))}` job of `{workflow}`")
    return wrong


def shared_checks_why(shared: dict[str, list[str]], settled: reader.Block) -> str:
    if settled.get("settled") is not True:
        return ("the checks sharing a job are unread at the head: "
                + (reader.as_text(settled.get("unanswered")) or "the runs have not settled"))
    wrong: list[str] = []
    for workflow, names in sorted(shared.items()):
        runs = [run for run in reader.as_blocks(settled.get("runs"))
                if run.get("workflow") == workflow
                and run.get("reading") != host_checks.SUPERSEDED]
        if not runs:
            wrong.append(f"`{workflow}` has no run at the head")
        for run in runs:
            read = {reader.as_text(check.get("check")): check
                    for check in reader.as_blocks(run.get("checks"))}
            for name in names:
                check = read.get(name, {})
                if check.get("reading") != host_checks.GREEN:
                    wrong.append(f"`{name}` " + (reader.as_text(check.get("because"))
                                                 or "is not reported"))
    if not wrong:
        return ""
    return f"{len(wrong)} check(s) sharing a job did not pass, first {wrong[0]}"


def _skipped(resolved: Reads, rollup: list[reader.Block],
             paths: Callable[[], list[str]] | None) -> list[str]:
    try:
        unpassed = _unpassed(resolved, rollup, paths)
    except Unreadable as error:
        return [f"whether a skipped job was owed is unread: {error}"]
    return [f"{len(unpassed)} check(s) `host.checks` states ran no job that passed, first "
            f"{unpassed[0]}, and a skipped job is not a pass"] if unpassed else []


def _shared_why(shared: dict[str, list[str]], settle: Callable[[], reader.Block] | None) -> str:
    if settle is None:
        return "the checks sharing a job are unread at the head"
    try:
        return shared_checks_why(shared, settle())
    except Unreadable as error:
        return f"the checks sharing a job are unread at the head: {error}"


def done_reading(resolved: Reads, change: reader.Block,
                 performance_why: Callable[[], str] | None = None,
                 settle: Callable[[], reader.Block] | None = None,
                 paths: Callable[[], list[str]] | None = None,
                 type_check: reader.Block | None = None, body_readers: tuple[str, ...] = (),
                 newest_why: Callable[[], str] | None = None,
                 events_of: Callable[[str], dict[str, str]] = lambda _workflow: {}) -> Reading:
    """Whether the host answers every `done:` check before `merged`, and the gate is green there.

    ⛔ The host's checks are read whatever `done` states: the policy admits only
    what the gate has read passing at the head, so a `done` with no `gate_green`
    does not make the gate's verdict unnecessary.
    """
    checks = reader.as_blocks(resolved.get("done"))
    before: list[str] = []
    for entry in checks:
        name = reader.as_text(entry.get("check"))
        if name == MERGED:
            break
        before.append(name)
    by_person = any(entry.get("check") == reader.TYPE_CHECK_DONE
                    and entry.get("answered_by") == HUMAN for entry in checks)
    checked = type_check if reader.TYPE_CHECK_DONE in before and not by_person else None
    unhosted = _unhosted(checked) if checked is not None else ""
    others = [name for name in before if name != GATE_GREEN
              and not (name == reader.PERFORMANCE_DONE and performance_why is not None)
              and not (name == reader.TYPE_CHECK_DONE and checked is not None and not unhosted)]
    persons = [name for name in others if any(
        entry.get("check") == name and entry.get("answered_by") == HUMAN for entry in checks)]
    if others:
        return {"admits": False,
                "why": f"`done` states {', '.join(others)} before `{MERGED}`, which the host "
                       "does not answer" + (f": {unhosted}" if unhosted else "")
                       + (f"; a person answers {', '.join(persons)}, so the "
                          "merge is asked" if persons else "")}
    if not reader.as_list(resolved.get("host.checks")):
        return {"admits": False, "why": "`host.checks` is empty, so the gate's verdict is "
                                       "local and the host answers none of it"}
    rollup = reader.as_blocks(change.get("statusCheckRollup"))
    if not rollup:
        return {"admits": False, "why": "the host reports no check at the head"}
    reported = {_workflow_of(entry) for entry in rollup}
    try:
        away, left_out = _kept_off(resolved, reader.as_text(change.get("baseRefName")), paths)
    except Unreadable as error:
        return {"admits": False, "why": f"which checks the change's paths keep off is unread: "
                                       f"{error}"}
    missing = [name for name in _expected(resolved) if name not in reported and name not in away]
    if missing:
        return {"admits": False,
                "why": f"{len(missing)} workflow(s) `host.checks` states are not reported at the "
                       f"head, first {missing[0]}, so their verdict is unread"}
    pending: list[str] = []
    failing: list[str] = []
    troubled: set[str] = set()
    counted = current_checks(rollup, events_of)
    for entry in counted:
        label = reader.as_text(entry.get("name")) or reader.as_text(entry.get("context"))
        if "context" in entry:
            state = reader.as_text(entry.get("state"))
            waits, passes = state in ("PENDING", "EXPECTED"), state == PASSED
        else:
            waits = entry.get("status") != FINISHED
            passes = entry.get("conclusion") in NOT_FAILING
        if waits or not passes:
            (pending if waits else failing).append(label)
            troubled.add(_workflow_of(entry))
    reasons = [f"{len(pending)} check(s) not finished, first {pending[0]}" if pending else "",
               f"{len(failing)} check(s) did not pass, first {failing[0]}" if failing else ""]
    reasons += _skipped(resolved, [entry for entry in counted
                                   if _workflow_of(entry) not in troubled], paths)
    not_owed = {(one["workflow"], one["step"]) for one in left_out}
    shared = {name: owed for name, steps in _shared(resolved, reported).items()
              if name not in troubled and (name in reported or name not in away)
              and (owed := [step for step in steps if (name, step) not in not_owed])}
    if shared and not pending:
        reasons.append(_shared_why(shared, settle))
    if checked is not None:
        answering = {(reader.as_text(entry.get("workflow")), reader.as_text(entry.get("job")))
                     for entry in reader.as_blocks(checked.get("entries"))}
        reasons += [f"`{reader.TYPE_CHECK_DONE}` did not pass: {why}"
                    for name, job in sorted(answering) if name in reported or name not in away
                    if (why := _not_passed(name, counted,
                                           _shown(resolved, name, job) if job else ()))]
    if body_readers:
        reasons.append(newest_why() if newest_why is not None else
                       f"the newest run of {', '.join(body_readers)} is unread")
    if performance_why is not None:
        reasons.append(performance_why())
    if any(reasons):
        return {"admits": False, "why": "; ".join(why for why in reasons if why)}
    left_out = [one for one in left_out if one["step"] is not None or one["workflow"] not in reported]
    return {"admits": True, "checks": len(rollup),
            **({"left_out": [one["check"] for one in left_out]} if left_out else {})}


# --- the bundle and its critic -----------------------------------------------


def critic_file(store: str, repository: str, agent: str) -> str:
    """Where the harness's record of one critic's ending is kept."""
    return os.path.join(store, SUBDIR, repository, f"{agent}.json")


def closed_by(change: reader.Block, slug: str) -> list[str]:
    """The items in the change's own repository the host says it closes, by number.

    ⛔ A reference naming another repository, or naming none, closes nothing here:
    a number is an item only in the repository it belongs to.
    """
    closes: list[str] = []
    for entry in reader.as_blocks(change.get("closingIssuesReferences")):
        repository = reader.as_block(entry.get("repository"))
        owner = reader.as_text(reader.as_block(repository.get("owner")).get("login"))
        named = f"{owner}/{reader.as_text(repository.get('name'))}"
        if isinstance(entry.get("number"), int) and named.lower() == slug.lower():
            closes.append(str(entry.get("number")))
    return closes


def _unrun(answer: reader.Block, of: str = "") -> list[str]:
    return [f"criterion {reader.as_text(entry.get('id'))}{of} was shown by no run, only by a "
            f"reason: {reader.as_text(entry.get('reason'))}"
            for entry in reader.as_blocks(answer.get("criteria"))
            if entry.get("reading") == UNCOVERED]


def _others_wrong(others: tuple[reader.Block, ...]) -> list[str]:
    said: list[str] = []
    for answer in others:
        item = reader.as_text(answer.get("item"))
        said += _unrun(answer, f" of item {item}")
        if answer.get("holds") is not True:
            still = ", ".join(str(one) for one in reader.as_list(answer.get("open")))
            said.append(reader.as_text(answer.get("why")) or f"item {item}'s bundle does not hold"
                        + (f": criteria {still} open or stale" if still else ""))
        elif KEPT not in answer:
            said.append(f"item {item}'s bundle is unread")
        elif kept_back := _kept_back(reader.as_block(answer.get(KEPT))):
            said.append(f"item {item}: {kept_back}")
    return said


def _critics_of(held: ItemState) -> Reading:
    agents: list[str] = []
    for item, bundle in [("", held.bundle), *(
            (reader.as_text(answer.get("item")), reader.as_block(answer.get(KEPT)))
            for answer in held.others if answer.get("holds") is True)]:
        one = critic_reading(bundle, held.store, held.repository)
        if one.get("admits") is not True:
            return {**one, "why": f"item {item}: {reader.as_text(one.get('why'))}"} if item else one
        agents.append(reader.as_text(one.get("agent")))
    return {"admits": True, "agent": ", ".join(agents)}


def _kept_back(bundle: reader.Block) -> str:
    import qa  # noqa: PLC0415

    passes = qa.passes_of(bundle)
    carried = [reader.as_text(entry.get("id")) for one in passes
               for entry in reader.as_blocks(one.get("carried"))]
    if carried:
        return (f"the QA critic's pass carries open findings {', '.join(carried)} the person "
                f"sent to the merge ask at the pass cap (§ 48), so the merge is asked")
    undecided = [reader.as_text(entry.get("id")) for one in passes
                 for entry in dormancy.undecided(one)]
    if undecided:
        return (f"the QA critic's pass keeps dormant findings {', '.join(undecided)}, neither "
                f"fixed nor left by the person (§ 48), so the merge is asked")
    # A settled answer bound to a finding is a decision the person gave after the first edit, in
    # answer to a QA pass: what it clears is put to them beside the merge, never admitted.
    after = {reader.as_text(entry.get("id")) for entry in reader.as_blocks(bundle.get("settled"))
             if "finding" in entry}
    decided_after = [reader.as_text(entry.get("id"))
                     for one in passes for entry in reader.as_blocks(one.get("answered"))
                     if reader.as_text(entry.get("settled")) in after]
    if decided_after:
        return (f"the QA critic's pass keeps findings {', '.join(decided_after)} answered by "
                f"a decision the person gave after the first edit (§ 48), so the merge is "
                f"asked")
    return ""


def bundle_reading(answer: reader.Block, bundle: reader.Block, host_head: str,
                   tree_head: str, closes: list[str]) -> Reading:
    """Whether the bundle is the closed item's and holds, at a tree standing at the change's head."""
    item = reader.as_text(bundle.get("item"))
    if item not in closes:
        return {"admits": False,
                "why": f"the bundle is item {item or 'none'}'s, and the host says the change "
                       f"closes {', '.join(closes) or 'no item'}"}
    if tree_head != host_head:
        return {"admits": False,
                "why": f"the tree stands at {tree_head[:12]} and the change's head on the host is "
                       f"{host_head[:12]}, so the bundle is read about another commit"}
    unrun = _unrun(answer)
    if answer.get("holds") is not True or unrun:
        open_ids = reader.as_list(answer.get("open"))
        qa_pass = reader.as_block(answer.get("critic"))
        why = [*unrun]
        if open_ids:
            why.append(f"criteria {', '.join(str(i) for i in open_ids)} open or stale")
        if qa_pass.get("confirmed") is not True:
            moved = reader.as_list(qa_pass.get("moved"))
            why.append("no QA critic's pass at this state"
                       + (f" (moved: {', '.join(str(m) for m in moved)})" if moved else ""))
        if answer.get("holds") is True:
            return {"admits": False, "why": "; ".join(why)}
        return {"admits": False, "why": "the bundle does not hold: " + "; ".join(why or ["unread"])}
    import qa  # noqa: PLC0415

    confirmed = reader.as_block(bundle.get("confirmed"))
    kept_back = _kept_back(bundle)
    if kept_back:
        return {"admits": False, "why": kept_back}
    digest = reader.as_text(confirmed.get("bundle"))
    held: list[reader.Value] = [f"{', '.join(idents)} from {commit[:12]}"
                                for commit, idents in qa.held_from(answer)]
    return {"admits": True, "bundle": digest, "head": reader.as_text(confirmed.get("head")),
            **({"held_from": held} if held else {})}


def critic_reading(bundle: reader.Block, store: str, repository: str) -> Reading:
    """Whether each QA pass the bundle rests on names an agent the harness recorded ending as a
    critic, at that pass's head."""
    import qa  # noqa: PLC0415

    agents: list[str] = []
    for confirmed in qa.passes_of(bundle):
        one = _pass_reading(confirmed, store, repository)
        if one.get("admits") is not True:
            return one
        agents.append(reader.as_text(one.get("agent")))
    if not agents:
        return {"admits": False, "why": "the bundle carries no QA critic's pass"}
    return {"admits": True, "agent": ", ".join(agents)}


def _pass_reading(confirmed: reader.Block, store: str, repository: str) -> Reading:
    agent = reader.as_text(confirmed.get("agent"))
    if not critic.AGENT_ID.fullmatch(agent):
        return {"admits": False,
                "why": "the QA pass names no agent, so nothing shows a critic wrote it rather than "
                       "the implementing session"}
    path = critic_file(store, repository, agent)
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
        record = reader.as_block(reader.as_value(loaded))
    except (OSError, ValueError):
        return {"admits": False,
                "why": f"the harness recorded no subagent {agent} ending, so nothing shows a "
                       "critic wrote the pass rather than the implementing session"}
    if record.get("agent_type") != CRITIC_TYPE:
        return {"admits": False,
                "why": f"agent {agent} ended as {record.get('agent_type')!r}, not `{CRITIC_TYPE}`"}
    if record.get("head") != confirmed.get("head"):
        return {"admits": False,
                "why": f"critic {agent} ended at {reader.as_text(record.get('head'))[:12]}, "
                       f"and the pass is at {reader.as_text(confirmed.get('head'))[:12]}"}
    if record.get("use") != QA_USE:
        return {"admits": False,
                "why": f"critic {agent} ended answering in its {record.get('use')!r} use, not "
                       f"`{QA_USE}`, so it did not judge this bundle"}
    if not record.get("claims") or record.get("claims") != confirmed.get("claims"):
        return {"admits": False,
                "why": f"what critic {agent} wrote as it ended is not what the QA pass records, so "
                       "the pass is not that critic's answer"}
    return {"admits": True, "agent": agent}


def has_suite(resolved: Reads) -> bool:
    return (reader.as_text(resolved.get(REGISTER_KEY)) == "file"
            or any(entry.get("tier") == END_TO_END
                   for entry in reader.as_blocks(resolved.get(SUITES_KEY))))


def end_to_end_reading(answer: reader.Block | None, host_head: str) -> Reading:
    import ledger  # noqa: PLC0415

    if answer is None:
        return {"admits": False, "why": "the tests tied to the item's criteria went unread"}
    misses: list[str] = [f"a tie does not hold: {text}"
                         for text in reader.as_texts(answer.get("refused"))]
    runs: list[reader.Value] = []
    uncovered: list[reader.Value] = []
    criteria = reader.as_blocks(answer.get("criteria"))
    if not criteria:
        misses.append("the ledger holds no criterion")
    for criterion in criteria:
        ident = reader.as_text(criterion.get("id"))
        scenarios = [test for test in reader.as_blocks(criterion.get("tests"))
                     if test.get("tier") == END_TO_END]
        if not scenarios:
            if reader.as_text(criterion.get("reason")).strip():
                uncovered.append(ident)
            else:
                misses.append(f"criterion {ident} has no scenario and no written reason for none")
        for scenario in scenarios:
            name = reader.as_text(scenario.get("test"))
            state = reader.as_text(scenario.get("reading"))
            taken = reader.as_block(scenario.get("run"))
            at = reader.as_text(taken.get("head"))
            place = reader.as_text(taken.get("where")).strip()
            named = f"criterion {ident}'s `{name}`"
            if not taken:
                misses.append(f"{named} was not run")
            elif at != host_head:
                misses.append(f"{named} was run at {at[:12]}, and the change's head on the host is "
                              f"{host_head[:12]}")
            elif state != "passing":
                why = reader.as_text(scenario.get("why"))
                misses.append(f"{named} reads {state or 'nothing'}" + (f": {why}" if why else ""))
            elif taken.get("worktree") != ledger.CLEAN_WORKTREE:
                misses.append(f"{named} passed over a tree holding uncommitted work, so not at the "
                              "commit alone")
            elif reader.as_list(taken.get("skipped")):
                misses.append(f"{named} passed in a run that skipped a case, and the run does not "
                              "say which")
            elif not place:
                misses.append(f"{named} passed in a run that does not say where it was made")
            else:
                runs.append({"criterion": ident, "scenario": name, "head": at,
                             "executed": taken.get("executed"), "taken": taken.get("taken"),
                             "where": place})
    if misses:
        return {"admits": False, "why": "; ".join(misses)}
    return {"admits": True, "runs": runs, "uncovered": uncovered}


# --- the decision ------------------------------------------------------------


def mode_of(resolved: Reads) -> str:
    return reader.as_text(resolved.get(MODE_KEY)) or ASK


def _not_applied(resolved: Reads) -> dict[str, Reading]:
    out: dict[str, Reading] = {}
    if not reader.as_blocks(resolved.get(TIERS_KEY)):
        out["tier"] = {"applies": False,
                       "why": f"no `{TIERS_KEY}` is stated, so no path or size limit is read"}
    if not has_suite(resolved):
        out[END_TO_END] = {"applies": False,
                           "why": "the project states no end-to-end suite, so no scenario is read"}
    return out


def _tier_of(resolved: Reads, slug: str, number: str, state: reader.Block, host: HostRun
             ) -> Reading:
    files, files_unread = read_files(slug, number, host)
    listed = state.get("changedFiles")
    if files_unread:
        return {"admits": False, "why": files_unread}
    if listed != len(files):
        return {"admits": False, "why": f"the host listed {len(files)} of {listed!r} files"}
    return tier_reading(reader.as_blocks(resolved.get(TIERS_KEY)), files)


def _not_shown(held: ItemState, closes: list[str], body: str, base: str) -> str:
    import choices  # noqa: PLC0415
    import qa  # noqa: PLC0415

    if held.unproven:
        return "; ".join(held.unproven)
    unread = [one for one in closes if held.items and one not in held.items]
    if unread:
        return (f"the change closes {', '.join(unread)} too, whose test results were not read: "
                "name each item it carries with `--item`")
    wrong = held.documents(base) if held.documents is not None else []
    if wrong:
        return "; ".join(wrong)
    apart = qa.apart(body, held.sections) if held.sections else ""
    return "; ".join([*([apart] if apart else []),
                      *choices.withheld(held.choices, held.tree_head),
                      *(f"the choice {choices.named(one)} is the person's to decide"
                        for one in held.choices if choices.is_the_persons(one))])


def settings_reading(tree_head: str, host_head: str, moved: Callable[[], str] | None) -> Reading:
    if tree_head != host_head:
        return {"admits": False,
                "why": f"the tree stands at {tree_head[:12]} and the change's head on the host is "
                       f"{host_head[:12]}, so the settings are read about another commit"}
    why = "the merge settings were compared with nothing" if moved is None else moved()
    return {"admits": False, "why": why} if why else {"admits": True}


def _newest(resolved: Reads, slug: str, number: str, head: str, host: HostRun) -> str:
    import _done_checks  # noqa: PLC0415

    def asked(args: list[str], _timeout: int) -> tuple[int, str]:
        return host(args)

    held, unread = _done_checks.gate_unread(resolved, slug, number, head, host=asked,
                                            acting="The merge policy would merge")
    return unread or "; ".join(held)


def _events_of(slug: str, head: str, host: HostRun, workflow: str) -> dict[str, str]:
    import _done_checks  # noqa: PLC0415

    runs, _unread = _done_checks._gate_runs(slug, head, workflow, lambda args, _: host(args),
                                            HOST_TIMEOUT)
    return {str(run.get("databaseId")): reader.as_text(run.get("event")) for run in runs}


def _paths_of(resolved: Reads, slug: str, number: str, state: reader.Block,
              host: HostRun) -> list[str]:
    files, unread = read_files(slug, number, host)
    if unread or state.get("changedFiles") != len(files):
        raise Unreadable(unread or "the host listed the change's files in part")
    if not isinstance(resolved, reader.Config):
        return [reader.as_text(entry.get("filename")) for entry in files]
    return [path for entry in files for path in host_checks.names_of(resolved, entry)]


def decide(resolved: Reads, change: str, held: ItemState, host: HostRun,
           performance_why: Callable[[str], str] | None = None,
           settle: Callable[[str, str], reader.Block] | None = None,
           type_check: reader.Block | None = None,
           settings_moved: Callable[[str], str] | None = None) -> reader.Block:
    """Every reading that applies, each one taken, and whether together they admit the change."""
    import _done_checks  # noqa: PLC0415
    import choices  # noqa: PLC0415

    found = CHANGE.match(change.strip())
    if not found:
        raise Unreadable(f"{change!r} is not a change as a record is keyed, `<owner>/<repo>#<n>` "
                         f"({CITATION}).")
    slug, number = found.group("slug"), found.group("number")
    without = _not_applied(resolved)
    taken: dict[str, Reading] = {}
    state, unread = read_change(slug, number, host)
    head = reader.as_text(state.get("headRefOid"))
    if reader.as_text(resolved.get("host.kind")) != GITHUB:
        unread = f"the policy reads a `{GITHUB}` host, and this project's is another"
    elif not unread and (state.get("state") != "OPEN" or state.get("isDraft") is True):
        unread = "the change is not open and ready"
    if unread:
        taken = {name: {"admits": False, "why": unread} for name in READINGS}
    else:
        if "tier" not in without:
            taken["tier"] = _tier_of(resolved, slug, number, state, host)
        if held.no_ledger:
            for name in ("bundle", "critic", END_TO_END):
                taken[name] = {"admits": False, "why": held.no_ledger}
        else:
            taken["bundle"] = bundle_reading(held.answer, held.bundle, head, held.tree_head,
                                             closed_by(state, slug))
            apart = _not_shown(held, closed_by(state, slug), reader.as_text(state.get("body")),
                               reader.as_text(state.get("baseRefName")))
            beside = "; ".join([*_others_wrong(held.others), *([apart] if apart else [])])
            if beside:
                admitted = taken["bundle"].get("admits") is True
                taken["bundle"] = {"admits": False, "why": beside if admitted else
                                   f"{reader.as_text(taken['bundle'].get('why'))}; {beside}"}
            elif held.others:
                taken["bundle"]["beside"] = list[reader.Value](
                    f"{digest} of item {reader.as_text(answer.get('item'))}"
                    for answer in held.others
                    if (digest := reader.as_text(reader.as_block(reader.as_block(
                        answer.get(KEPT)).get("confirmed")).get("bundle"))))
            taken["critic"] = _critics_of(held)
            taken[END_TO_END] = ({"admits": False, "why": held.ties_unread} if held.ties_unread
                                 else end_to_end_reading(held.tied, head))
            if held.notes:
                taken[END_TO_END]["radius"] = list[reader.Value](held.notes)
            if held.declined:
                taken[END_TO_END] = {**taken[END_TO_END], "admits": False, "why": (
                    f"the person declined {', '.join(held.declined)}, which the change's radius "
                    "asks for, so the merge is theirs to decide")}
        base = reader.as_text(state.get("baseRefName"))
        taken["done"] = done_reading(
            resolved, state,
            None if performance_why is None else functools.partial(performance_why, base),
            None if settle is None else functools.partial(settle, head, number),
            functools.partial(_paths_of, resolved, slug, number, state, host),
            type_check, tuple(_done_checks._body_readers(resolved, slug)),
            functools.partial(_newest, resolved, slug, number, head, host),
            functools.partial(_events_of, slug, head, host))
        taken["settings"] = settings_reading(
            held.tree_head, head,
            None if settings_moved is None else functools.partial(settings_moved, base))
        taken["threads"] = threads_reading(slug, number, host)
    taken.update(without)
    fell_back = [f"{name}: {reader.as_text(taken[name].get('why'))}" for name in READINGS
                 if name not in without and taken[name].get("admits") is not True]
    not_applied = [f"{name}: {reader.as_text(taken[name].get('why'))}" for name in READINGS
                   if name in without]
    readings: reader.Block = {name: taken[name] for name in READINGS}
    return {"mode": AUTO, "change": f"{slug}#{number}", "head": head, "readings": readings,
            "admits": not fell_back, "fell_back": list[reader.Value](fell_back),
            "not_applied": list[reader.Value](not_applied),
            **({"choices": [choices.line_of(one) for one in held.choices]} if held.choices else {})}


def record_answer(decision: reader.Block) -> str:
    """The answer the policy's record carries: what admitted the change, by name and digest."""
    readings = reader.as_block(decision.get("readings"))
    tier_read = reader.as_block(readings.get("tier"))
    tier = ("tier not read, none is stated" if tier_read.get("applies") is False
            else f"tier {reader.as_text(tier_read.get('tier'))}")
    bundle = reader.as_text(reader.as_block(readings.get("bundle")).get("bundle"))
    held = reader.as_texts(reader.as_block(readings.get("bundle")).get("held_from"))
    if held:
        bundle += f" (evidence held from an earlier commit: {'; '.join(held)})"
    beside = reader.as_texts(reader.as_block(readings.get("bundle")).get("beside"))
    if beside:
        bundle += f", beside {', '.join(beside)}"
    agent = reader.as_text(reader.as_block(readings.get("critic")).get("agent"))
    scenarios = reader.as_block(readings.get(END_TO_END))
    if scenarios.get("applies") is False:
        ran = "end-to-end not read, the project states no suite"
    else:
        ran = "end-to-end " + (", ".join(
            f"{reader.as_text(one.get('criterion'))} {reader.as_text(one.get('scenario'))} "
            f"(passed at {reader.as_text(one.get('head'))[:12]}, executed {one.get('executed')}, "
            f"{reader.as_text(one.get('taken'))}, on {reader.as_text(one.get('where'))})"
            for one in reader.as_blocks(scenarios.get("runs"))) or "no run")
        noted = reader.as_texts(scenarios.get("radius"))
        if noted:
            ran += f"; {' '.join(noted)}"
        reasoned = reader.as_texts(scenarios.get("uncovered"))
        if reasoned:
            ran += f", no scenario by a written reason: {', '.join(reasoned)}"
    left_out = reader.as_texts(reader.as_block(readings.get("done")).get("left_out"))
    apart = (f"; not expected, the change touches no file they watch: {', '.join(left_out)}"
             if left_out else "")
    return (f"admitted by {MODE_KEY} {AUTO}; {tier}; bundle {bundle}; critic {agent}; {ran}{apart}")


def write(decision: reader.Block, run: Callable[[list[str], int], tuple[int, str]] | None = None
          ) -> tuple[str, int]:
    """Write § 7's record for an admitted decision, through the one writer § 7 has."""
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return merge_record.write_record(reader.as_text(decision.get("change")), merge_record.MERGE_QUESTION,
                                     record_answer(decision), merge_record.POLICY_BY, stamp,
                                     reader.as_text(decision.get("head")), run,
                                     verdict=merge_record.APPROVED, policy=True)


# --- the hook that records a critic's ending ---------------------------------


def _strings(value: reader.Value) -> list[str]:
    """Every string inside a value, depth first: where a tool call's input carries an answer."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [text for item in value for text in _strings(item)]
    if isinstance(value, dict):
        return [text for item in value.values() for text in _strings(item)]
    return []


def _final_entry(payload: reader.Block) -> list[str] | None:
    """The texts of the transcript's final answering entry, in order; None where there is none.

    An answering entry is an assistant line carrying a text part or a tool call,
    blank or not -- a line holding only thinking is skipped, since the harness
    writes each content block as a line of its own. A text part and a string in
    the input of a tool call that is no tool the critic reads with are each one
    text, since a critic may hand its answer back through a tool. ⛔ Only the
    final answering entry: an earlier one is the critic working or drafting, a
    blank ending is an ending with no answer, and a search the critic ran -- its
    read-only tools' inputs -- is never what it ended on.
    """
    path = reader.as_text(payload.get("agent_transcript_path"))
    if not path:
        return None
    final: list[str] | None = None
    try:
        with open(path, encoding="utf-8") as handle:
            for line in handle:
                try:
                    loaded: object = json.loads(line)
                except ValueError:
                    continue
                entry = reader.as_block(reader.as_value(loaded))
                if entry.get("type") != "assistant":
                    continue
                texts: list[str] = []
                answering = False
                for part in reader.as_blocks(reader.as_block(entry.get("message")).get("content")):
                    if part.get("type") == "text":
                        answering = True
                        texts.append(reader.as_text(part.get("text")))
                    elif part.get("type") == "tool_use":
                        answering = True
                        if reader.as_text(part.get("name")) not in critic.READ_ONLY:
                            texts.extend(_strings(part.get("input")))
                if answering:
                    final = [text for text in texts if text.strip()]
    except (OSError, ValueError):
        return None
    return final


def ended_on(payload: reader.Block) -> reader.Block:
    """The use and digest of the findings document the subagent ended on; empty if none.

    ⛔ Read off the transcript's final assistant entry and nothing before it, last
    text first, so a hand-back after a closing line wins. An ending that is no
    findings document yields none, rather than reaching back to a draft or to a
    string the critic searched for. The payload's last message is read only where
    the transcript holds no answering entry at all. ⚠️ Which of the two the
    harness hands a `SubagentStop` hook is unmeasured here; none found is no
    answer, and the record then carries no use and no digest, which admits
    nothing.
    """
    final = _final_entry(payload)
    if final is None:
        stated = payload.get("last_assistant_message")
        return (answered(stated) or kept_answer(stated)) if isinstance(stated, str) else {}
    for text in reversed(final):
        read = answered(text)
        if read:
            return read
    for text in reversed(final):
        read = kept_answer(text)
        if read:
            return read
    return {}


def kept_answer(text: str) -> reader.Block:
    """The use and digest of the report a short ending names as kept, where it still holds (§ 45).

    ⛔ A critic's report is kept by the hand-back hook and the ending names the kept file, so the
    record is read off that file -- and only where it answers the digest recorded when it was
    kept, so a file edited since admits nothing.
    """
    import handback  # noqa: PLC0415

    named = handback.kept_named(text)
    if named is None or not handback.has_record(named) or handback.verify(named) is not None:
        return {}
    try:
        with open(named, encoding="utf-8") as handle:
            return answered(handle.read())
    except OSError:
        return {}


def answered(text: str) -> reader.Block:
    """The critic's use and a digest of what it wrote, read off its final answer; empty if none."""
    import handback  # noqa: PLC0415 -- the one reading of a document out of a report's text

    found = handback.document_in(text)
    if found is None:
        return {}
    try:
        document = critic.validate(found)
    except (ValueError, critic.Malformed):
        return {}
    return {"use": document.get("use"), "claims": critic.claims_digest(document)}


def critic_ran(payload: reader.Block) -> str | None:
    """Record a `mjolnir:critic` subagent's ending; the path written, or None where nothing was.

    ⛔ Never raises: a hook that failed here would stop a subagent over a record
    no role has asked for yet. A payload naming another agent type writes nothing.
    """
    if payload.get("agent_type") != CRITIC_TYPE:
        return None
    agent = reader.as_text(payload.get("agent_id"))
    cwd = reader.as_text(payload.get("cwd")) or os.getcwd()
    if not critic.AGENT_ID.fullmatch(agent):
        return None
    try:
        import ledger  # noqa: PLC0415 -- loaded only where a critic ended

        tree = ledger.top(cwd)
        store = ledger.record_store(reader.load(tree), tree)
        path = critic_file(store, ledger.repository_key(cwd), agent)
        record: reader.Block = {
            "agent_id": agent, "agent_type": CRITIC_TYPE,
            "session_id": reader.as_text(payload.get("session_id")),
            "head": ledger.head(cwd), "tree": tree,
            "ended": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "use": None, "claims": None,
            **ended_on(payload),
        }
        os.makedirs(os.path.dirname(path), exist_ok=True)
        handle, scratch = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".json")
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            json.dump(record, out, indent=2)
            out.write("\n")
        os.replace(scratch, path)
        return path
    except Exception:  # noqa: BLE001 -- any failure records nothing and stops nothing
        return None


def hook(stream: Readable) -> str | None:
    """The `SubagentStop` arm: one payload read, a critic's ending recorded, nothing raised."""
    try:
        text = stream.read()
        loaded: object = json.loads(text or "{}")
        return critic_ran(reader.as_block(reader.as_value(loaded)))
    except Exception:  # noqa: BLE001 -- a payload that cannot be read records nothing
        return None


# --- the command line --------------------------------------------------------


def _arg(args: argparse.Namespace, name: str) -> str | None:
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def _print(answer: reader.Value) -> None:
    print(json.dumps(answer, indent=2, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    """The command line. ⚠️ The subcommand's dest is `operation`, never `command`."""
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--skills-root", default=".")
    sub = parser.add_subparsers(dest="operation")
    sub.add_parser("form")
    sub.add_parser("critic-ran")
    for name in ("decide", "admit"):
        command = sub.add_parser(name)
        command.add_argument("--change", required=True, help="the change, `<owner>/<repo>#<n>`")
        command.add_argument("--item", action="append", required=True,
                             help="an item the change carries, the one whose ledger is read first")
        command.add_argument("--root", default=".", help="the tree the item's work is in")
    return parser


def _documents_wrong(resolved: reader.Config, root: str, items: list[str], head: str,
                     base: str) -> list[str]:
    import ledger  # noqa: PLC0415
    import qa  # noqa: PLC0415

    try:
        return qa.documents_held(resolved, root, items, head, base)
    except (qa.Unreadable, ledger.Unreadable, ledger.LedgerError) as error:
        return [str(error)]


def _beside(resolved: reader.Config, root: str, item: str, carried: list[str],
            proven: proof.Proof) -> tuple[reader.Block, ...]:
    import qa  # noqa: PLC0415

    besides = [other for other in carried if other != item]
    if not besides:
        return ()
    kept = {reader.as_text(one.get("item")): one
            for one in qa.ledgers(resolved, root, carried, proven)}
    for other in {*besides} & {*kept}:
        kept[other] = {**kept[other],
                       KEPT: qa.load(qa.path_for(resolved, root, other), other)}
    return tuple(kept.get(other) or {
        "item": other, "holds": False,
        "why": f"item {other} keeps no criteria ledger, and the evidence is read per criterion of "
               "one"} for other in besides)


def _item_state(resolved: reader.Config, root: str, *items: str) -> ItemState:
    """The bundle and its reading, the ties, and where the tree stands and its records are kept."""
    import ledger  # noqa: PLC0415 -- the carriers § 48 reads through
    import qa  # noqa: PLC0415
    import ties  # noqa: PLC0415

    item = items[0]
    try:
        store, repository = ledger.record_store(resolved, root), ledger.repository_key(root)
        tree_head = ledger.head(root)
        ledger_path = ledger.path_for(resolved, root, item)
        if not os.path.exists(ledger_path):
            scope = reader.as_text(resolved.get(SCOPE_KEY)) or "none"
            why = (f"the project keeps no criteria ledger (`{SCOPE_KEY}: none`)"
                   if scope == "none" else f"item {item} keeps no criteria ledger")
            return ItemState({}, {}, tree_head, store, repository,
                             no_ledger=f"{why}, and the evidence is read per criterion of one")
        item_ledger = ledger.load(ledger_path, item)
        bundle = qa.load(qa.path_for(resolved, root, item), item)
        now = ledger.binding(root, ledger.config_digest(resolved))
        carried, proven = qa.proof_at(resolved, [*items], root, False)
        answer = qa.reconciled(qa.read(bundle, item_ledger, now, ledger.Later(
            root, resolved, os.environ.get("PATH"))), proven)
        shown = ItemState(answer, bundle, tree_head, store, repository,
                          unproven=proven.refusals, declined=proven.declined(),
                          notes=proven.notes, items=tuple(carried), choices=proven.choices,
                          documents=functools.partial(_documents_wrong, resolved, root, carried,
                                                      tree_head),
                          others=_beside(resolved, root, item, carried, proven))
    except (ledger.Unreadable, ledger.LedgerError, qa.Unreadable, qa.QAError) as error:
        raise Unreadable(str(error)) from error
    if not has_suite(resolved):
        return shown._replace(sections=qa.sections(
            qa.ledgers(resolved, root, carried, proven), proven))
    try:
        tied = ties.current(resolved, root, item)
        sections = qa.sections(qa.ledgers(resolved, root, carried, proven), proven)
    except (ties.Unreadable, ties.TieError, ledger.Unreadable, ledger.LedgerError, qa.Unreadable,
            OSError) as error:
        return shown._replace(
            ties_unread=f"the tests tied to the criteria could not be read: {error}")
    return shown._replace(tied=tied, sections=sections)


def _measured(resolved: reader.Config, root: str, skills_root: str, base: str) -> str:
    import ledger  # noqa: PLC0415
    import performance  # noqa: PLC0415

    try:
        return performance.policy_reading(resolved, root, f"origin/{base}",
                                          performance._through_the_port(skills_root))
    except (performance.PerformanceError, reader.ConfigError, ledger.LedgerError,
            ledger.Unreadable) as error:
        return f"the performance targets are unread: {error}"


def _settings_of(data: reader.Block) -> dict[str, reader.Value]:
    stated = {key: reader._get(data, key) for key in MERGE_SETTINGS}
    for name, root in reader.as_block(reader._get(data, "roots.code")).items():
        stated.update({f"roots.code.{name}.{key}": reader._get(root, key)
                       for key in MERGE_SETTINGS})
    return stated


def _landed(skills_root: str, base: str) -> str:
    import performance  # noqa: PLC0415

    listed = performance._git(skills_root, "for-each-ref", "--format=%(refname)",
                              "refs/remotes/origin").split()
    for name in ("HEAD", base):
        if f"refs/remotes/origin/{name}" in listed:
            return f"refs/remotes/origin/{name}"
    if performance._git(skills_root, "remote").strip() or listed:
        raise performance.PerformanceError(
            f"the configuration is kept in {skills_root}, which names no branch of its remote that "
            "it lands on")
    return "HEAD"


def _moved_settings(resolved: reader.Config, root: str, base: str) -> str:
    import performance  # noqa: PLC0415

    try:
        change = performance.change_at(root, f"origin/{base}")
        performance.one_tree(resolved.skills_root, change)
        before = performance.configuration_at(resolved, change.root, change.base)
        after = performance.configuration_at(resolved, change.root, change.head)
        landed = performance.configuration_at(resolved, change.root, f"origin/{base}")
        mover = "the change"
        if after is resolved.data:
            mover = "a commit of the configuration that has not landed"
            after = performance.configuration_at(resolved, resolved.skills_root, "HEAD")
            if after is not resolved.data:
                before = landed = performance.configuration_at(
                    resolved, resolved.skills_root, _landed(resolved.skills_root, base))
        if after is resolved.data:
            return ("the configuration is in no repository, so what moved its merge settings is "
                    "unread")
        with open(os.path.join(resolved.skills_root, reader.CONFIG_PATH),
                  encoding="utf-8") as handle:
            loaded = reader.as_block(reader._load_yaml(handle.read(), reader.CONFIG_PATH))
    except (performance.PerformanceError, reader.ConfigError, OSError, UnicodeError) as error:
        return f"the merge settings are unread: {error}"
    rules = [glob(text) for one in (landed, loaded)
             for text in reader.as_texts(reader.as_block(reader.as_block(
                 one.get("levels")).get("radius")).get("guarded"))]
    guarded = [path for path in change.files if any(rule.fullmatch(path) for rule in rules)]
    was, now, here, there = (_settings_of(one) for one in (before, after, loaded, landed))
    apart = [key for key in {**now, **there} if now.get(key) != there.get(key)]
    moved = [key for key in apart if was.get(key) != now.get(key)]
    behind = [key for key in apart if key not in moved]
    uncommitted = [key for key in {**now, **here} if now.get(key) != here.get(key)]
    return "; ".join(part for part in (
        f"{mover} moves {', '.join(f'`{key}`' for key in moved)}, which decides how a merge is "
        "made, so the merge is asked" if moved else "",
        f"the change touches {len(guarded)} file(s) `{GUARDED_KEY}` names, first {guarded[0]}, so "
        "the merge is asked" if guarded else "",
        f"the base now states another {', '.join(f'`{key}`' for key in behind)} than the change, "
        "so the base is merged in before the policy reads it" if behind else "",
        f"the working tree states another {', '.join(f'`{key}`' for key in uncommitted)} than the "
        "commit" if uncommitted else "") if part)


def _settled(skills_root: str, head: str, number: str) -> reader.Block:
    import _ports as port  # noqa: PLC0415

    try:
        outcome = port.load(skills_root, "host.runs.kind").invoke("settle", head, number)
    except reader.ConfigError as error:
        raise Unreadable(str(error)) from error
    if not outcome.performed:
        raise Unreadable(outcome.detail)
    return reader.as_block(reader.as_value(outcome.result))


def main(argv: list[str], host: HostRun = run_host) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    chosen = _arg(args, "operation")
    if chosen == "form":
        _print(FORM)
        return 0
    if chosen == "critic-ran":
        hook(sys.stdin)
        return 0
    if chosen is None:
        parser.print_usage(sys.stderr)
        return 2
    try:
        resolved = reader.load(_arg(args, "skills_root") or ".")
    except reader.ConfigError as error:
        print(str(error), file=sys.stderr)
        return 2
    stated = mode_of(resolved)
    if stated != AUTO:
        # ⛔ Under `person_on_host` nothing is asked either: the merge is the person's act on
        # the host, and the finishing role stops at it (§ The loop → A merge a person makes on
        # the host).
        detail = (
            f"`{MODE_KEY}` is `{stated}`, so the person merges on the code host and no session "
            "merges (§ The loop → A merge a person makes on the host)."
            if stated == PERSON_ON_HOST else
            f"`{MODE_KEY}` is `{stated}`, so the merge is asked "
            f"(§ The loop → The merge ask is the default, {CITATION})."
        )
        _print({"mode": stated, "admits": False, "detail": detail})
        return 3
    root = os.path.abspath(_arg(args, "root") or ".")
    import type_check  # noqa: PLC0415

    try:
        listed: object = getattr(args, "item", None)
        named: list[object] = listed if isinstance(listed, list) else []
        held = _item_state(resolved, root, *[one for one in named if isinstance(one, str)])
        decision = decide(resolved, _arg(args, "change") or "", held, host,
                          functools.partial(_measured, resolved, root,
                                            _arg(args, "skills_root") or "."),
                          functools.partial(_settled, _arg(args, "skills_root") or "."),
                          type_check.decide(resolved),
                          functools.partial(_moved_settings, resolved, root))
    except Unreadable as error:
        _print({"mode": AUTO, "admits": False, "unread": str(error),
                "detail": f"nothing was written, so the merge is asked ({CITATION})."})
        return 2
    if chosen == "admit" and decision["admits"] is True:
        said, code = write(decision)
        decision["record"] = said
        _print(decision)
        return 0 if code == 0 else 1
    _print(decision)
    return 0 if decision["admits"] is True else 1


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
