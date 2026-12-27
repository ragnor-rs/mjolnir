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
    merge_policy.py --self-test                  plant each refused shape and assert the refusal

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
import contextlib
import datetime
import functools
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from typing import Callable, NamedTuple, Protocol

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader, never a second parser
import critic  # noqa: E402 -- the agent id's shape and the findings digest, never a second copy
from globs import glob as glob  # noqa: E402, PLC0414
import throttle  # noqa: E402 -- the one reading of a refusal for a rate limit

# The class this hook carrier declares beside itself (§ Whether a project can adopt
# → Which carriers are classified). `critic-ran` refuses nothing: it records what
# the harness reported, for a later reading to hold a pass against.
CARRIER_CLASS = "reading"

CITATION = "§ 49"
MODE_KEY = "merge.mode"
TIERS_KEY = "merge.tiers"
ASK = "ask"
AUTO = "auto_when_proven"
PERSON_ON_HOST = "person_on_host"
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
THREAD_PAGE = 100

# The host's own spellings of a check that finished and did not fail. ⚠️ GitHub's,
# since the policy reads that host alone; another host's change falls back to the
# ask, named, rather than read in this vocabulary.
FINISHED = "COMPLETED"
NOT_FAILING = ("SUCCESS", "NEUTRAL", "SKIPPED")
PULL_REQUEST_EVENT = "pull_request"
QA_USE = "qa"
CHANGE = re.compile(r"^(?P<slug>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)#(?P<number>\d+)$")

READINGS = ("tier", "bundle", "critic", END_TO_END, "done", "threads")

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
    """What the policy needs of a configuration: one dotted key at a time."""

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
    section: str = ""
    documents: Callable[[str], list[str]] | None = None
    declined: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()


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

    ⚠️ An entry stating no trigger is expected too, and one whose path filter
    keeps it off this change is still expected: a run the host did not report is
    unread, so the policy falls back rather than reading its absence as a pass.
    """
    expected: list[str] = []
    for entry in reader.as_blocks(resolved.get("host.checks")):
        triggers = reader.as_texts(entry.get("triggers"))
        if not triggers or any(text.strip().startswith(PULL_REQUEST_EVENT) for text in triggers):
            expected.append(reader.as_text(entry.get("workflow")))
    return sorted(set(expected))


def done_reading(resolved: Reads, change: reader.Block,
                 performance_why: Callable[[], str] | None = None) -> Reading:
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
    others = [name for name in before if name != GATE_GREEN
              and not (name == reader.PERFORMANCE_DONE and performance_why is not None)]
    persons = [name for name in others if any(
        entry.get("check") == name and entry.get("answered_by") == HUMAN for entry in checks)]
    if others:
        return {"admits": False,
                "why": f"`done` states {', '.join(others)} before `{MERGED}`, which the host "
                       "does not answer" + (f"; a person answers {', '.join(persons)}, so the "
                                            "merge is asked" if persons else "")}
    if not reader.as_list(resolved.get("host.checks")):
        return {"admits": False, "why": "`host.checks` is empty, so the gate's verdict is "
                                       "local and the host answers none of it"}
    rollup = reader.as_blocks(change.get("statusCheckRollup"))
    if not rollup:
        return {"admits": False, "why": "the host reports no check at the head"}
    reported = {reader.as_text(entry.get("workflowName")) or reader.as_text(entry.get("name"))
                or reader.as_text(entry.get("context")) for entry in rollup}
    missing = [name for name in _expected(resolved) if name not in reported]
    if missing:
        return {"admits": False,
                "why": f"{len(missing)} workflow(s) `host.checks` states are not reported at the "
                       f"head, first {missing[0]}, so their verdict is unread"}
    pending: list[str] = []
    failing: list[str] = []
    for entry in rollup:
        label = reader.as_text(entry.get("name")) or reader.as_text(entry.get("context"))
        if "context" in entry:
            state = reader.as_text(entry.get("state"))
            if state != "SUCCESS":
                (pending if state in ("PENDING", "EXPECTED") else failing).append(label)
        elif reader.as_text(entry.get("status")) != FINISHED:
            pending.append(label)
        elif reader.as_text(entry.get("conclusion")) not in NOT_FAILING:
            failing.append(label)
    if pending or failing:
        return {"admits": False,
                "why": "; ".join(part for part in (
                    f"{len(pending)} check(s) not finished, first {pending[0]}" if pending else "",
                    f"{len(failing)} check(s) failed, first {failing[0]}" if failing else "",
                ) if part)}
    if performance_why is not None:
        why = performance_why()
        if why:
            return {"admits": False, "why": why}
    return {"admits": True, "checks": len(rollup)}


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
    if answer.get("holds") is not True:
        open_ids = reader.as_list(answer.get("open"))
        qa_pass = reader.as_block(answer.get("critic"))
        why = []
        if open_ids:
            why.append(f"criteria {', '.join(str(i) for i in open_ids)} open or stale")
        if qa_pass.get("confirmed") is not True:
            moved = reader.as_list(qa_pass.get("moved"))
            why.append("no QA critic's pass at this state"
                       + (f" (moved: {', '.join(str(m) for m in moved)})" if moved else ""))
        return {"admits": False, "why": "the bundle does not hold: " + "; ".join(why or ["unread"])}
    confirmed = reader.as_block(bundle.get("confirmed"))
    carried = [reader.as_text(entry.get("id")) for entry in reader.as_blocks(confirmed.get("carried"))]
    if carried:
        return {"admits": False,
                "why": f"the QA critic's pass carries open findings {', '.join(carried)} the person "
                       f"sent to the merge ask at the pass cap (§ 48), so the merge is asked"}
    # A settled answer bound to a finding is a decision the person gave after the first edit, in
    # answer to a refused pass: what it clears is put to them beside the merge, never admitted.
    after = {reader.as_text(entry.get("id")) for entry in reader.as_blocks(bundle.get("settled"))
             if "finding" in entry}
    decided_after = [reader.as_text(entry.get("id"))
                     for entry in reader.as_blocks(confirmed.get("answered"))
                     if reader.as_text(entry.get("settled")) in after]
    if decided_after:
        return {"admits": False,
                "why": f"the QA critic's pass keeps findings {', '.join(decided_after)} answered by "
                       f"a decision the person gave after the first edit (§ 48), so the merge is "
                       f"asked"}
    digest = reader.as_text(confirmed.get("bundle"))
    return {"admits": True, "bundle": digest, "head": reader.as_text(confirmed.get("head"))}


def critic_reading(bundle: reader.Block, store: str, repository: str) -> Reading:
    """Whether the QA pass names an agent the harness recorded ending as a critic, at its head."""
    confirmed = reader.as_block(bundle.get("confirmed"))
    agent = reader.as_text(confirmed.get("agent"))
    if not confirmed:
        return {"admits": False, "why": "the bundle carries no QA critic's pass"}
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
    return qa.differs(body, held.section) if held.section else ""


def decide(resolved: Reads, change: str, held: ItemState, host: HostRun,
           performance_why: Callable[[str], str] | None = None) -> reader.Block:
    """Every reading that applies, each one taken, and whether together they admit the change."""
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
            if apart and taken["bundle"].get("admits") is True:
                taken["bundle"] = {"admits": False, "why": apart}
            taken["critic"] = critic_reading(held.bundle, held.store, held.repository)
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
            None if performance_why is None else functools.partial(performance_why, base))
        taken["threads"] = threads_reading(slug, number, host)
    taken.update(without)
    fell_back = [f"{name}: {reader.as_text(taken[name].get('why'))}" for name in READINGS
                 if name not in without and taken[name].get("admits") is not True]
    not_applied = [f"{name}: {reader.as_text(taken[name].get('why'))}" for name in READINGS
                   if name in without]
    readings: reader.Block = {name: taken[name] for name in READINGS}
    return {"mode": AUTO, "change": f"{slug}#{number}", "head": head, "readings": readings,
            "admits": not fell_back, "fell_back": list[reader.Value](fell_back),
            "not_applied": list[reader.Value](not_applied)}


def record_answer(decision: reader.Block) -> str:
    """The answer the policy's record carries: what admitted the change, by name and digest."""
    readings = reader.as_block(decision.get("readings"))
    tier_read = reader.as_block(readings.get("tier"))
    tier = ("tier not read, none is stated" if tier_read.get("applies") is False
            else f"tier {reader.as_text(tier_read.get('tier'))}")
    bundle = reader.as_text(reader.as_block(readings.get("bundle")).get("bundle"))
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
    return (f"admitted by {MODE_KEY} {AUTO}; {tier}; bundle {bundle}; critic {agent}; {ran}")


def write(decision: reader.Block, run: Callable[[list[str], int], tuple[int, str]] | None = None
          ) -> tuple[str, int]:
    """Write § 7's record for an admitted decision, through the one writer § 7 has."""
    import enforce  # noqa: PLC0415 -- the guard's own writer, never a second one

    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return enforce.write_record(reader.as_text(decision.get("change")), enforce.MERGE_QUESTION,
                                record_answer(decision), enforce.POLICY_BY, stamp,
                                reader.as_text(decision.get("head")), run,
                                verdict=enforce.APPROVED, policy=True)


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
    parser.add_argument("--self-test", action="store_true")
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
        answer = qa.reconciled(qa.read(bundle, item_ledger, now), proven)
        shown = ItemState(answer, bundle, tree_head, store, repository,
                          unproven=proven.refusals, declined=proven.declined(),
                          notes=proven.notes, items=tuple(carried),
                          documents=functools.partial(_documents_wrong, resolved, root, carried,
                                                      tree_head))
    except (ledger.Unreadable, ledger.LedgerError, qa.Unreadable, qa.QAError) as error:
        raise Unreadable(str(error)) from error
    if not has_suite(resolved):
        return shown._replace(section=qa.section(
            qa.ledgers(resolved, root, carried, proven), proven))
    try:
        tied = ties.current(resolved, root, item)
        section = qa.section(qa.ledgers(resolved, root, carried, proven), proven)
    except (ties.Unreadable, ties.TieError, ledger.Unreadable, ledger.LedgerError, qa.Unreadable,
            OSError) as error:
        return shown._replace(
            ties_unread=f"the tests tied to the criteria could not be read: {error}")
    return shown._replace(tied=tied, section=section)


def _measured(resolved: reader.Config, root: str, skills_root: str, base: str) -> str:
    import ledger  # noqa: PLC0415
    import performance  # noqa: PLC0415

    try:
        return performance.policy_reading(resolved, root, f"origin/{base}",
                                          performance._through_the_port(skills_root))
    except (performance.PerformanceError, reader.ConfigError, ledger.LedgerError,
            ledger.Unreadable) as error:
        return f"the performance targets are unread: {error}"


def main(argv: list[str], host: HostRun = run_host) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    self_testing: object = args.self_test
    if self_testing:
        return self_test()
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
    try:
        listed: object = getattr(args, "item", None)
        named: list[object] = listed if isinstance(listed, list) else []
        held = _item_state(resolved, root, *[one for one in named if isinstance(one, str)])
        decision = decide(resolved, _arg(args, "change") or "", held, host,
                          functools.partial(_measured, resolved, root,
                                            _arg(args, "skills_root") or "."))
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


# --- the suite ---------------------------------------------------------------


class _Settings:
    """A configuration stand-in: the dotted keys the policy reads, and nothing else."""

    def __init__(self, data: reader.Block) -> None:
        self.data = data

    def get(self, path: str, default: reader.Value = None) -> reader.Value:
        value: reader.Value = self.data
        for part in path.split("."):
            if not isinstance(value, dict) or part not in value:
                return default
            value = value[part]
        return value


HEAD = "a" * 40
OTHER = "b" * 40
DIGEST = "c" * 64
CLAIMS = "d" * 64


def _a_reference(number: int, slug: str = "an-owner/a-repo") -> reader.Block:
    """A closing reference as the host lists one: the number and the repository it is in."""
    owner, name = slug.split("/", 1)
    return {"number": number, "repository": {"name": name, "owner": {"login": owner}}}


def _a_host(files: list[reader.Block] | None = None, state: reader.Block | None = None,
            threads: reader.Block | None = None, fails: str = "",
            printing: str = "") -> HostRun:
    one_file: list[reader.Block] = [
        {"filename": "docs/a.md", "additions": 3, "deletions": 1, "status": "modified"}]
    shown_files = files if files is not None else one_file
    change: reader.Block = {"state": "OPEN", "isDraft": False, "headRefOid": HEAD,
                            "changedFiles": len(shown_files),
                            "closingIssuesReferences": [_a_reference(7)],
                            "statusCheckRollup": [{"__typename": "CheckRun", "name": "Suite",
                                                   "workflowName": "Suite",
                                                   "status": "COMPLETED",
                                                   "conclusion": "SUCCESS"}]}
    change.update(state or {})
    one_resolved: reader.Block = {"totalCount": 1, "nodes": [{"isResolved": True}]}
    shown_threads: reader.Block = threads if threads is not None else one_resolved

    def host(args: list[str]) -> tuple[int, str]:
        if fails and fails in args:
            return 1, printing
        if args[:2] == ["pr", "view"]:
            return 0, json.dumps(change)
        if args[:2] == ["api", "--paginate"]:
            return 0, "\n".join(json.dumps(entry) for entry in shown_files)
        if args[:2] == ["api", "graphql"]:
            answer: reader.Block = {"data": {"repository": {"pullRequest": {
                "reviewThreads": shown_threads}}}}
            return 0, json.dumps(answer)
        return 1, ""
    return host


def _a_config(**overrides: reader.Value) -> _Settings:
    data: reader.Block = {
        "host": {"kind": GITHUB, "checks": [{"workflow": "Suite"}]},
        "done": [{"check": GATE_GREEN}, {"check": MERGED}],
        "merge": {"mode": AUTO, "tiers": [{"name": "docs", "paths": ["docs/**", "*.md"],
                                           "max_changed_lines": 40, "max_deleted_lines": 10}]},
    }
    for path, value in overrides.items():
        block = data
        parts = path.split("__")
        for part in parts[:-1]:
            inner = block.get(part)
            if not isinstance(inner, dict):
                inner = {}
                block[part] = inner
            block = inner
        block[parts[-1]] = value
    return _Settings(data)


def _a_bundle(agent: str | None = "agent-1", head: str = HEAD) -> reader.Block:
    confirmed: reader.Block = {"findings": DIGEST, "bundle": DIGEST, "head": head,
                               "worktree": DIGEST, "config": DIGEST,
                               "taken": "2026-12-01T00:00:00Z"}
    if agent is not None:
        confirmed["agent"] = agent
        confirmed["claims"] = CLAIMS
    return {"format": 1, "item": "7", "criteria": [{"id": "c1", "readings": []}],
            "confirmed": confirmed}


def _held_answer() -> reader.Block:
    return {"holds": True, "open": [], "critic": {"confirmed": True}}


def _store_with(where: str, agent: str, agent_type: str = CRITIC_TYPE, head: str = HEAD,
                use: str = QA_USE, claims: str = CLAIMS) -> str:
    path = critic_file(where, "repo-key", agent)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as out:
        record: reader.Block = {"agent_id": agent, "agent_type": agent_type, "head": head,
                                "use": use, "claims": claims}
        json.dump(record, out)
    return where


def self_test() -> int:  # noqa: PLR0915 -- one assertion per rule, read top to bottom
    import enforce  # noqa: PLC0415 -- the guard the record is read by
    import ledger  # noqa: PLC0415
    import _planted_ledgers as plants  # noqa: PLC0415
    import qa  # noqa: PLC0415

    failures: list[str] = []

    def check_that(name: str, ok: bool, detail: str = "") -> None:
        print(f"  {'ok' if ok else 'FAIL'}  {name}" + ("" if ok else f" -- {detail}"))
        if not ok:
            failures.append(name)

    with tempfile.TemporaryDirectory() as scratch:
        store = _store_with(scratch, "agent-1")
        _store_with(scratch, "agent-other", agent_type="general-purpose")
        _store_with(scratch, "agent-early", head=OTHER)
        _store_with(scratch, "agent-diff", use="diff")
        _store_with(scratch, "agent-forged", claims=DIGEST)
        _store_with(scratch, "agent-unread", claims="")

        def decided(config: _Settings | None = None, host: HostRun | None = None,
                    answer: reader.Block | None = None, bundle: reader.Block | None = None,
                    tree_head: str = HEAD, tied: reader.Block | None = None,
                    ties_unread: str = "", no_ledger: str = "",
                    performance_why: Callable[[str], str] | None = None,
                    unproven: tuple[str, ...] = (), items: tuple[str, ...] = (),
                    section: str = "",
                    documents: Callable[[str], list[str]] | None = None,
                    declined: tuple[str, ...] = (), notes: tuple[str, ...] = ()) -> reader.Block:
            return decide(config or _a_config(), "an-owner/a-repo#7", ItemState(
                answer if answer is not None else _held_answer(),
                bundle if bundle is not None else _a_bundle(), tree_head, store, "repo-key",
                tied, ties_unread, no_ledger, unproven, items, section, documents,
                declined, notes),
                host or _a_host(), performance_why)

        def why(decision: reader.Block, reading: str) -> str:
            return reader.as_text(reader.as_block(
                reader.as_block(decision.get("readings")).get(reading)).get("why"))

        whole = decided()
        check_that("a change inside a tier, with a holding bundle, a recorded critic, a green "
                   "gate and no open thread is admitted", whole.get("admits") is True, str(whole))
        check_that("the record names the policy's tier, the bundle and the critic",
                   record_answer(whole) == f"admitted by {MODE_KEY} {AUTO}; tier docs; bundle "
                                           f"{DIGEST}; critic agent-1; end-to-end not read, the "
                                           "project states no suite", record_answer(whole))
        check_that("a project with no end-to-end suite has that named as not applying, never as "
                   "passed", whole.get("not_applied") == [
                       "end_to_end: the project states no end-to-end suite, so no scenario is "
                       "read"] and "admits" not in reader.as_block(reader.as_block(
                           whole.get("readings")).get(END_TO_END)), str(whole.get("not_applied")))

        def fileless(args: list[str]) -> tuple[int, str]:
            if args[:2] == ["api", "--paginate"]:
                raise AssertionError("the host was asked for files no tier reads")
            return _a_host()(args)

        untiered = _a_config(merge={"mode": AUTO})
        free = decided(config=untiered, host=fileless)
        check_that("a proven change with no tier stated is admitted, whatever it touches",
                   free.get("admits") is True and any(
                       text.startswith("tier: no `merge.tiers`")
                       for text in reader.as_texts(free.get("not_applied"))), str(free))
        check_that("and its record says no tier was read",
                   "; tier not read, none is stated; bundle " in record_answer(free),
                   record_answer(free))
        unproven = decided(config=untiered, bundle=_a_bundle(agent=None))
        check_that("and one whose critic nothing recorded still falls back",
                   unproven.get("admits") is False, str(unproven.get("fell_back")))

        scenario_id = "e2e/a.py::test_a"

        def a_run(**parts: reader.Value) -> reader.Block:
            made: reader.Block = {"head": HEAD, "worktree": ledger.CLEAN_WORKTREE, "executed": 2,
                                  "skipped": [], "status": 0, "command": "run",
                                  "taken": "2026-12-01T00:00:00Z", "where": "the session machine"}
            made.update(parts)
            return {part: value for part, value in made.items() if value is not None}

        def a_test(reading: str = "passing", run: reader.Block | None = None,
                   tier: str = END_TO_END) -> reader.Block:
            return {"test": scenario_id, "tier": tier, "reading": reading,
                    **({"run": run} if run is not None else {})}

        def tied_to(tests: list[reader.Block], reason: str | None = None,
                    refused: str = "") -> reader.Block:
            criterion: reader.Block = {"id": "c1", "tests": [*tests]}
            if reason is not None:
                criterion["reason"] = reason
            return {"criteria": [criterion], "refused": [refused] if refused else [],
                    "stale": [], "holds": not refused}

        suited = _a_config(merge={"mode": AUTO}, e2e_register={"carrier": "file"})
        passed = decided(config=suited, tied=tied_to([a_test(run=a_run())]))
        check_that("a scenario passed at the change's head admits, and the record names the run "
                   "and where it was made", passed.get("admits") is True
                   and record_answer(passed).endswith(
                       f"; end-to-end c1 {scenario_id} (passed at {HEAD[:12]}, executed 2, "
                       "2026-12-01T00:00:00Z, on the session machine)"),
                   record_answer(passed) + str(passed.get("fell_back")))
        reasoned = decided(config=suited, tied=tied_to([], reason="no interface shows it"))
        check_that("a criterion with a written reason for no scenario admits, named by its id",
                   reasoned.get("admits") is True and record_answer(reasoned).endswith(
                       "; end-to-end no run, no scenario by a written reason: c1"),
                   record_answer(reasoned) + str(reasoned.get("fell_back")))
        large = tied_to([a_test(run=a_run())])
        for name, refused_as, turned_down in (
            ("declined", (), ("e2e/b.py",)),
            ("failed", ("the end-to-end scenario `e2e/b.py`: failed at the head",), ()),
            ("missing", ("the end-to-end scenario `e2e/b.py`: has no result at this commit",), ()),
        ):
            got = decided(config=suited, tied=large, unproven=refused_as, declined=turned_down)
            check_that(f"⛔ a large change with one {name} scenario its radius asks for is not "
                       "admitted, and it is named", got.get("admits") is False
                       and len(reader.as_list(got.get("fell_back"))) == 1
                       and "e2e/b.py" in str(got.get("fell_back")), str(got.get("fell_back")))
        noted = decided(config=suited, tied=large, notes=("No smoke set is stated for `a`.",))
        check_that("and with every scenario passed it is admitted, its record naming a missing "
                   "smoke set", noted.get("admits") is True
                   and "No smoke set is stated for `a`." in record_answer(noted),
                   record_answer(noted) + str(noted.get("fell_back")))
        no_criterion: reader.Block = {"criteria": [], "refused": []}
        for name, tied, wanted in (
            ("a scenario run at another commit", tied_to([a_test("stale", a_run(head=OTHER))]),
             "was run at bbbbbbbbbbbb"),
            ("a run reading passing at another commit than the host's head",
             tied_to([a_test("passing", a_run(head=OTHER))]), "was run at bbbbbbbbbbbb"),
            ("a scenario stale at the head, its tree or configuration moved",
             tied_to([a_test("stale", a_run())]), "reads stale"),
            ("a failed scenario", tied_to([a_test("failing", a_run(status=1))]), "reads failing"),
            ("a scenario never run", tied_to([a_test("not run")]), "was not run"),
            ("a run that does not say where it was made",
             tied_to([a_test(run=a_run(where=None))]), "does not say where"),
            ("a run that skipped a case beside the ones it executed",
             tied_to([a_test(run=a_run(skipped=[{"count": 1, "wanted": "a browser"}]))]),
             "skipped a case"),
            ("a run over uncommitted work", tied_to([a_test(run=a_run(worktree=DIGEST))]),
             "uncommitted work"),
            ("a criterion with neither a scenario nor a reason", tied_to([]), "no written reason"),
            ("a criterion tied to a unit test alone",
             tied_to([a_test(run=a_run(), tier="unit")]), "no written reason"),
            ("a failing scenario beside a written reason",
             tied_to([a_test("failing", a_run(status=1))], reason="flaky"), "reads failing"),
            ("a tie no suite holds", tied_to([a_test(run=a_run())], refused="gone"),
             "a tie does not hold: gone"),
            ("a ledger with no criterion", no_criterion, "no criterion"),
        ):
            got = decided(config=suited, tied=tied)
            check_that(f"{name} falls back to the ask, with the reason",
                       got.get("admits") is False and wanted in why(got, END_TO_END)
                       and len(reader.as_list(got.get("fell_back"))) == 1,
                       str(got.get("fell_back")))
        for name, got in (
            ("ties that could not be read", decided(config=suited, ties_unread="gone unread")),
            ("ties nothing answered for", decided(config=suited)),
        ):
            check_that(f"{name} fall back to the ask rather than admit or raise",
                       got.get("admits") is False and "unread" in why(got, END_TO_END),
                       str(got.get("fell_back")))
        check_that("an end-to-end entry in the test tiers is a suite as a register is",
                   has_suite(_a_config(test_tiers={"tiers": [{"tier": END_TO_END}]}))
                   and not has_suite(_a_config(test_tiers={"tiers": [{"tier": "unit"}]},
                                               e2e_register={"carrier": "none"})))
        ledgerless = decided(config=suited, no_ledger="the project keeps no criteria ledger")
        check_that("an item keeping no ledger falls back on each reading that needs one, and on "
                   "no other", [text.split(":")[0] for text in reader.as_texts(
                       ledgerless.get("fell_back"))] == ["bundle", "critic", END_TO_END],
                   str(ledgerless.get("fell_back")))

        def nobody_read(_base: str) -> list[str]:
            return ["no review of the documents"]

        def all_read(_base: str) -> list[str]:
            return []

        undocumented, documented = decided(documents=nobody_read), decided(documents=all_read)
        check_that("⛔ an item whose documents nobody read falls back, and one read is admitted (§ 62)",
                   undocumented.get("admits") is False and "no review" in str(
                       undocumented.get("fell_back")) and documented.get("admits") is True,
                   str(undocumented.get("fell_back")))
        unproven = decided(unproven=("the unit tests `a-runner`: failing",))
        check_that("⛔ a test result the change owes that did not pass falls back, naming it",
                   unproven.get("admits") is False
                   and "`a-runner`: failing" in why(unproven, "bundle"), str(unproven))
        rendered = "What the records show."
        for name, body, admits in (("as rendered", f"# A\n\n## Evidence\n\n{rendered}\n", True),
                                   ("rendered at an earlier commit",
                                    "# A\n\n## Evidence\n\nAn earlier one.\n", False),
                                   ("absent", "# A\n", False)):
            shown = decided(host=_a_host(state={"body": body}), section=rendered, items=("7",))
            check_that(f"a body whose section is {name} "
                       + ("is admitted" if admits else "falls back, naming it"),
                       shown.get("admits") is admits
                       and (admits or "`Evidence`" in why(shown, "bundle")), str(shown))
        two_closed = decided(
            host=_a_host(state={"closingIssuesReferences": [_a_reference(7), _a_reference(8)]}),
            items=("7",))
        check_that("⛔ a second item the change closes, whose results were not read, falls back",
                   two_closed.get("admits") is False, str(two_closed))
        person = decided(config=_a_config(merge={"mode": AUTO}, done=[
            {"check": GATE_GREEN}, {"check": "human_verification", "answered_by": HUMAN},
            {"check": MERGED}]))
        check_that("a check a person answers before the merge is still asked about, naming that a "
                   "person answers it", person.get("admits") is False
                   and "a person answers human_verification" in why(person, "done"),
                   why(person, "done"))

        # Acceptance 1: outside the tiers.
        code_file: list[reader.Block] = [{"filename": "src/a.py", "additions": 1,
                                          "deletions": 0}]
        outside = decided(host=_a_host(files=code_file))
        check_that("a path outside every tier's globs falls back to the ask",
                   outside.get("admits") is False and "outside" in why(outside, "tier"),
                   why(outside, "tier"))
        big = decided(host=_a_host(files=[{"filename": "docs/a.md", "additions": 40,
                                           "deletions": 1}]))
        check_that("a change over the tier's line bound falls back to the ask",
                   big.get("admits") is False and "lines changed" in why(big, "tier"),
                   why(big, "tier"))
        removed = decided(host=_a_host(files=[{"filename": "docs/a.md", "additions": 0,
                                               "deletions": 11, "status": "removed"}]))
        check_that("a removed file's lines count against the deletion bound",
                   removed.get("admits") is False and "deleted" in why(removed, "tier"),
                   why(removed, "tier"))
        renamed = decided(host=_a_host(files=[{"filename": "docs/b.md",
                                               "previous_filename": "src/b.py",
                                               "additions": 1, "deletions": 1,
                                               "status": "renamed"}]))
        check_that("a rename's old path is held to the tier too",
                   renamed.get("admits") is False and "src/b.py" in why(renamed, "tier"),
                   why(renamed, "tier"))
        for kind, status in (("an added binary file", "added"),
                             ("a mode change, or a replaced binary", "modified"),
                             ("a rename, whose content the listing cannot show unchanged",
                              "renamed")):
            binary = decided(host=_a_host(files=[{"filename": "docs/huge.bin", "additions": 0,
                                                  "deletions": 0, "status": status}]))
            check_that(f"{kind}, listed with no line changed, falls back as unmeasured",
                       binary.get("admits") is False and "no line changed" in why(binary, "tier"),
                       why(binary, "tier"))
        partial = decided(host=_a_host(state={"changedFiles": 5}))
        check_that("a file list shorter than the host's count is unread, not admitted",
                   partial.get("admits") is False and "1 of 5" in why(partial, "tier"),
                   why(partial, "tier"))
        second = decided(config=_a_config(merge__tiers=[
            {"name": "tiny", "paths": ["docs/**"], "max_changed_lines": 1,
             "max_deleted_lines": 0},
            {"name": "docs", "paths": ["docs/**"], "max_changed_lines": 40,
             "max_deleted_lines": 10}]))
        check_that("the first tier that holds the change is the one named",
                   reader.as_block(reader.as_block(second.get("readings")).get("tier"))
                   .get("tier") == "docs", str(second.get("readings")))
        check_that("`**/` matches no directory and `*` stays within one",
                   bool(glob("**/a.md").fullmatch("a.md")) and not glob("*.md").fullmatch(
                       "docs/a.md") and bool(glob("docs/**").fullmatch("docs/x/y.md")))

        with_figures = _a_config(done=[{"check": GATE_GREEN},
                                       {"check": reader.PERFORMANCE_DONE}, {"check": MERGED}])
        unasked = decided(config=with_figures)
        check_that("a performance check nothing read the host for falls back to the ask",
                   unasked.get("admits") is False
                   and reader.PERFORMANCE_DONE in why(unasked, "done"), why(unasked, "done"))
        based: list[str] = []

        def figures_say(said: str) -> reader.Block:
            def answer(base: str) -> str:
                based.append(base)
                return said
            return decided(config=with_figures, host=_a_host(state={"baseRefName": "a-base"}),
                           performance_why=answer)

        missed = figures_say("a target is missed")
        check_that("a performance reading that does not clear falls back, with its reason",
                   missed.get("admits") is False and why(missed, "done") == "a target is missed",
                   str(missed))
        without = decided(host=_a_host(state={"baseRefName": "a-base"}),
                          performance_why=lambda base: "the check was taken away")
        check_that("⛔ and it is asked where the change's own `done` carries no such check",
                   without.get("admits") is False
                   and why(without, "done") == "the check was taken away", str(without))
        check_that("one that clears is admitted, read against the change's own base",
                   figures_say("").get("admits") is True and set(based) == {"a-base"}, str(based))

        # Acceptance 1: a stale bundle, read through § 48's own reader.
        criterion_text = "the criterion"
        stale_ledger: reader.Block = {"criteria": [{"id": "c1", "text": criterion_text,
                                                    "state": "passing"}]}
        reading: reader.Block = {"text": ledger.text_digest(criterion_text), "head": OTHER,
                                 "worktree": DIGEST, "config": DIGEST, "state": "passing",
                                 "command": "true", "status": 0, "executed": 1}
        stale_bundle: reader.Block = {"format": 1, "item": "7",
                                      "criteria": [{"id": "c1", "readings": [reading]}]}
        stale_bundle["confirmed"] = {**reader.as_block(_a_bundle(head=OTHER)["confirmed"]),
                                     "bundle": qa.judged(stale_bundle)}
        now: reader.Block = {"head": HEAD, "worktree": DIGEST, "config": DIGEST}
        stale_answer = qa.read(stale_bundle, stale_ledger, now)
        stale = decided(answer=stale_answer, bundle=stale_bundle)
        check_that("a bundle whose reading was taken at an earlier head falls back to the ask",
                   stale_answer.get("holds") is False and stale.get("admits") is False
                   and "does not hold" in why(stale, "bundle"), why(stale, "bundle"))
        carrying = _a_bundle()
        reader.as_block(carrying["confirmed"]).update(
            {"carried": [{"id": "f2", "claim": "the menu check reads the whole page"}],
             "carried_by": "the person"})
        carried = decided(bundle=carrying)
        check_that("a pass carrying open findings to the merge ask falls back to the ask",
                   carried.get("admits") is False and "f2" in why(carried, "bundle"),
                   why(carried, "bundle"))
        decided_after = _a_bundle()
        decided_after["settled"] = [{"id": "s1", "answer": "the design prevails", "record": "r",
                                     "by": "the person", "finding": "f3", "head": HEAD,
                                     "pass": DIGEST, "taken": "t"}]
        reader.as_block(decided_after["confirmed"]).update(
            {"answered": [{"id": "f3", "claim": "the group shows six tags", "settled": "s1",
                           "record": "r"}]})
        after_edit = decided(bundle=decided_after)
        check_that("a pass keeping a finding answered after the first edit falls back to the ask",
                   after_edit.get("admits") is False and "f3" in why(after_edit, "bundle"),
                   why(after_edit, "bundle"))
        moved = decided(tree_head=OTHER)
        check_that("a tree standing at another commit than the change's head falls back",
                   moved.get("admits") is False and "another commit" in why(moved, "bundle"),
                   why(moved, "bundle"))
        another_item = decided(host=_a_host(state={"closingIssuesReferences": [
            _a_reference(999)]}))
        check_that("a bundle for an item the change does not close falls back",
                   another_item.get("admits") is False and "closes 999" in why(another_item,
                                                                                "bundle"),
                   why(another_item, "bundle"))
        elsewhere = decided(host=_a_host(state={"closingIssuesReferences": [
            _a_reference(7, "someone/elsewhere")]}))
        check_that("another repository's item of the same number closes nothing here",
                   elsewhere.get("admits") is False and "no item" in why(elsewhere, "bundle"),
                   why(elsewhere, "bundle"))
        unnamed = decided(host=_a_host(state={"closingIssuesReferences": [{"number": 7}]}))
        check_that("a reference naming no repository closes nothing",
                   unnamed.get("admits") is False, why(unnamed, "bundle"))
        closes_none = decided(host=_a_host(state={"closingIssuesReferences": []}))
        check_that("a change closing no item admits no bundle",
                   closes_none.get("admits") is False and "no item" in why(closes_none, "bundle"),
                   why(closes_none, "bundle"))

        # Acceptance 1: the critic is the implementing session.
        for name, bundle, wanted in (
            ("a QA pass naming no agent", _a_bundle(agent=None), "names no agent"),
            ("a QA pass naming an agent the harness never recorded", _a_bundle(agent="agent-9"),
             "recorded no subagent"),
            ("a QA pass naming an agent that was not a critic", _a_bundle(agent="agent-other"),
             "not `mjolnir:critic`"),
            ("a QA pass naming a critic that ended at another head",
             _a_bundle(agent="agent-early"), "ended at"),
            ("a QA pass naming a critic that ended in its diff use",
             _a_bundle(agent="agent-diff"), "'diff' use"),
            ("a QA pass naming a real QA critic whose answer is not the pass recorded",
             _a_bundle(agent="agent-forged"), "is not what the QA pass records"),
            ("a QA pass naming a critic whose answer the hook could not read",
             _a_bundle(agent="agent-unread"), "is not what the QA pass records"),
        ):
            got = decided(bundle=bundle)
            check_that(f"{name} falls back to the ask",
                       got.get("admits") is False and wanted in why(got, "critic"),
                       why(got, "critic"))

        # The other two readings.
        red = decided(host=_a_host(state={"statusCheckRollup": [
            {"name": "Suite", "status": "COMPLETED", "conclusion": "FAILURE"}]}))
        check_that("a failed check at the head falls back",
                   red.get("admits") is False and "failed" in why(red, "done"), why(red, "done"))
        running = decided(host=_a_host(state={"statusCheckRollup": [
            {"name": "Suite", "status": "IN_PROGRESS", "conclusion": ""}]}))
        check_that("a check still running falls back",
                   running.get("admits") is False and "not finished" in why(running, "done"),
                   why(running, "done"))
        no_gate_in_done = decided(config=_a_config(done=[{"check": MERGED}]), host=_a_host(
            state={"statusCheckRollup": [{"name": "Suite", "workflowName": "Suite",
                                          "status": "COMPLETED", "conclusion": "FAILURE"}]}))
        check_that("a `done` naming no `gate_green` still reads the host's checks, and a red "
                   "falls back", no_gate_in_done.get("admits") is False
                   and "failed" in why(no_gate_in_done, "done"), why(no_gate_in_done, "done"))
        no_done = decided(config=_a_config(done=[]), host=_a_host(
            state={"statusCheckRollup": []}))
        check_that("an empty `done` with nothing reported at the head falls back",
                   no_done.get("admits") is False and "no check" in why(no_done, "done"),
                   why(no_done, "done"))
        two = _a_config(host__checks=[{"workflow": "Suite"},
                                      {"workflow": "Typing gate",
                                       "triggers": ["pull_request -> *"]}])
        unreported = decided(config=two)
        check_that("a workflow `host.checks` states and the head does not report falls back",
                   unreported.get("admits") is False and "Typing gate" in why(unreported, "done"),
                   why(unreported, "done"))
        push_only = decided(config=_a_config(host__checks=[
            {"workflow": "Suite"}, {"workflow": "Release", "triggers": ["push -> main"]}]))
        check_that("a workflow only a push starts is not expected at a change's head",
                   push_only.get("admits") is True, str(push_only.get("fell_back")))
        human = decided(config=_a_config(done=[{"check": "reviewed", "answered_by": "human"},
                                               {"check": MERGED}]))
        check_that("a `done:` check the host does not answer falls back",
                   human.get("admits") is False and "reviewed" in why(human, "done"),
                   why(human, "done"))
        unmade = decided(config=_a_config(done=[
            {"check": "human_verification", "answered_by": "human"}, {"check": MERGED}]))
        check_that("⛔ `human_verification` before the merge falls back, and nothing the policy "
                   "answers waives it (issue 873)",
                   unmade.get("admits") is False and "human_verification" in why(unmade, "done")
                   and "waived" not in json.dumps(unmade), json.dumps(unmade))
        local = decided(config=_a_config(host__checks=[]))
        check_that("a gate whose verdict is local falls back",
                   local.get("admits") is False and "local" in why(local, "done"),
                   why(local, "done"))
        threaded = decided(host=_a_host(threads={"totalCount": 2, "nodes": [
            {"isResolved": True}, {"isResolved": False}]}))
        check_that("an unresolved review thread falls back",
                   threaded.get("admits") is False and "unresolved" in why(threaded, "threads"),
                   why(threaded, "threads"))
        unpaged = decided(host=_a_host(threads={"totalCount": 150, "nodes": [
            {"isResolved": True}]}))
        check_that("threads past the page read are unread, not resolved",
                   unpaged.get("admits") is False and "unread" in why(unpaged, "threads"),
                   why(unpaged, "threads"))
        for label, limit in (
            ("the primary limit's line", "gh: API rate limit exceeded for user ID 1. (HTTP 403)"),
            ("the secondary limit's line under a 429",
             "gh: You have exceeded a secondary rate limit. (HTTP 429)"),
        ):
            for failing in ("view", "--paginate", "graphql"):
                limited = decided(host=_a_host(fails=failing, printing=limit))
                reasons = [str(reason) for reason in reader.as_list(limited.get("fell_back"))]
                check_that(f"{label} on the `{failing}` read: admits nothing, naming the limit "
                           "and its wait rather than the host not answering",
                           limited.get("admits") is False
                           and any("rate limit" in reason and "60 s" in reason
                                   for reason in reasons)
                           and not any("did not answer" in reason for reason in reasons),
                           str(reasons))
        silent = decided(host=_a_host(fails="view"))
        check_that("a host that does not answer for the change admits nothing",
                   silent.get("admits") is False and len(reader.as_list(silent.get("fell_back")))
                   == len(READINGS) - 1 and len(reader.as_list(silent.get("not_applied"))) == 1,
                   str(silent.get("fell_back")))
        draft = decided(host=_a_host(state={"isDraft": True}))
        check_that("a draft change is not admitted", draft.get("admits") is False)
        other_host = decided(config=_a_config(host__kind="gitlab"))
        check_that("a host the policy does not read admits nothing",
                   other_host.get("admits") is False)
        several = decided(host=_a_host(files=code_file, threads={"totalCount": 1, "nodes": [
            {"isResolved": False}]}), bundle=_a_bundle(agent=None))
        check_that("every reading is taken, so the fall-back names each reason",
                   len(reader.as_list(several.get("fell_back"))) == 3,
                   str(several.get("fell_back")))

        # Acceptance 3: a project stating nothing gets today's ask, from the command line.
        repo = plants._scratch_repository(scratch)  # noqa: SLF001 -- the suite's own scaffold
        hook_store = os.path.join(scratch, "store")
        project = plants._scratch_project(scratch, repo, hook_store)  # noqa: SLF001

        stated_path = os.path.join(project, ".claude", "mjolnir.yaml")
        with open(stated_path, encoding="utf-8") as handle:
            stated_text = handle.read()
        with open(stated_path, "w", encoding="utf-8") as out:
            out.write(re.sub(r"(?m)^merge:\n(?:  .*\n?)*", "", stated_text))

        def refusing_host(args: list[str]) -> tuple[int, str]:
            raise AssertionError(f"the host was asked {args}")

        with contextlib.redirect_stdout(open(os.devnull, "w", encoding="utf-8")):
            asked = main(["--skills-root", project, "admit", "--change", "an-owner/a-repo#7",
                          "--item", "7", "--root", repo], host=refusing_host)
        with open(stated_path, encoding="utf-8") as handle:
            stripped = "\nmerge:" not in handle.read()
        check_that("a project stating no merge setting exits 3 and asks the host nothing",
                   stripped and asked == 3, str(asked))
        check_that("the mode a project states nothing for is the ask",
                   mode_of(_Settings({})) == ASK and mode_of(_a_config(merge__mode=ASK)) == ASK)

        import ties  # noqa: PLC0415

        flow = os.path.join(scratch, "flow")
        os.makedirs(flow)
        flow_repo = plants._a_repository(flow)  # noqa: SLF001
        flow_project = plants._a_project(flow, flow_repo, os.path.join(flow, "store"),  # noqa: SLF001
                                         register_carried=False, e2e_needs="")
        flow_config = os.path.join(flow_project, ".claude", "mjolnir.yaml")
        with open(flow_config, encoding="utf-8") as handle:
            flow_text = handle.read()
        for key in ("deploy", "verify", "merge"):
            flow_text = plants._drop_block(flow_text, key)  # noqa: SLF001
        flow_text = flow_text.replace(
            "      selects: the register's rows\n",
            "      selects: the register's rows\n      establish:\n        deploy: here\n")
        flow_text += (
            "\ndeploy:\n  - name: here\n    not_live: true\n    invoke: command\n"
            "    command: \"true\"\n    requires_role: none\n    advances: none\n"
            "    batch: none\n    grouping: none\n    publishes: false\n"
            "verify:\n  carrier: list\n  identity:\n    here: \"git rev-parse HEAD\"\n"
            f"  baseline:\n    ref: main\n    harness: {json.dumps(flow)}\n"
            f"  breakpoints: [640]\nmerge:\n  mode: {AUTO}\n")
        with open(flow_config, "w", encoding="utf-8") as out:
            out.write(flow_text)
        flowing = reader.load(flow_project)
        none_kept = _item_state(flowing, flow_repo, "7")
        check_that("an item with no ledger is answered, naming the key that keeps none",
                   "`contract.scope: none`" in none_kept.no_ledger, str(none_kept))
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            bare_exit = main(["--skills-root", flow_project, "decide", "--change",
                              "an-owner/a-repo#7", "--item", "7", "--root", flow_repo],
                             host=_a_host())
        check_that("and the policy exits 1 over it, the host's readings still taken",
                   bare_exit == 1 and '"threads": 1' in printed.getvalue(), printed.getvalue())
        flow_ledger = ledger.init(ledger.path_for(flowing, flow_repo, "7"), "7", ["it signs in"])
        tie_path = ties.path_for(flowing, flow_repo, "7")

        def ran(test: str, **over: reader.Value) -> Reading:
            ties.tie(tie_path, flowing, flow_repo, "7", flow_ledger, "c1", [test], None)
            plants._keep_scenario_runs(  # noqa: SLF001
                flowing, flow_repo, "7",
                plants._a_scenario_run(flowing, flow_repo, [test], **over))  # noqa: SLF001
            now_held = _item_state(flowing, flow_repo, "7")
            return end_to_end_reading(now_held.tied, now_held.tree_head)

        real = ran("e2e/test_flow.py::test_sign_in")
        real_runs = reader.as_blocks(real.get("runs"))
        check_that("a scenario run and kept at the head admits, with its place",
                   real.get("admits") is True and len(real_runs) == 1
                   and real_runs[0].get("where") == ties.HERE_RUN, str(real))
        import proof  # noqa: PLC0415
        import qa  # noqa: PLC0415
        import scenarios  # noqa: PLC0415
        import unittest.mock  # noqa: PLC0415

        no_flow = proof.Proof(ledger.head(flow_repo), scenarios=(
            proof.Row("e2e/b.py", scenarios.DECLINED, owed=False),), notes=("a note",))
        with unittest.mock.patch.object(qa, "proof_at", return_value=(["7"], no_flow)):
            read_back = _item_state(flowing, flow_repo, "7")
        check_that("⛔ a scenario the kept results show as declined reaches the policy, with the "
                   "notes", read_back.declined == ("e2e/b.py",) and read_back.notes == ("a note",),
                   str(read_back))
        plants._write(flow_repo, "app/core.py", "VALUE = 9\n")  # noqa: SLF001
        dirty = ran("e2e/test_flow.py::test_sign_in")
        check_that("and one it ran over uncommitted work at the same head does not",
                   dirty.get("admits") is False and "uncommitted work" in str(dirty.get("why")),
                   str(dirty))
        plants._git(flow_repo, "commit", "-qam", "move the head")  # noqa: SLF001
        import _product_documents_suite  # noqa: PLC0415

        base = _product_documents_suite.HOST_BASE
        reads = _item_state(flowing, flow_repo, "7").documents
        nobody = reads(base) if reads is not None else []
        _product_documents_suite.plant(flowing, flow_repo, "7")
        check_that("⛔ an item whose documents nobody read is named, and one read is not (§ 62)",
                   len(nobody) == 1 and "§ 62" in nobody[0] and reads is not None
                   and reads(base) == [], str(nobody))
        moved_on = _item_state(flowing, flow_repo, "7")
        at_old = end_to_end_reading(moved_on.tied, moved_on.tree_head)
        check_that("and the same run does not admit once the head moved",
                   at_old.get("admits") is False and "was run at" in str(at_old.get("why")),
                   str(at_old))
        plants._write(flow_repo, "e2e/test_broken.py", "def test_x():\n    pass\n")  # noqa: SLF001
        plants._git(flow_repo, "add", "-A")  # noqa: SLF001
        plants._git(flow_repo, "commit", "-qm", "a broken case")  # noqa: SLF001
        broken = ran("e2e/test_broken.py::test_x", status=1, state=ties.FAILING)
        check_that("and a scenario it ran and kept as failed does not admit",
                   broken.get("admits") is False and "reads failing" in str(broken.get("why")),
                   str(broken))
        elsewhere = ran("e2e/test_flow.py::test_sign_in", head="0" * 40)
        check_that("and one kept at another commit does not",
                   elsewhere.get("admits") is False and "was run at" in str(elsewhere.get("why")),
                   str(elsewhere))
        with open(tie_path, "w", encoding="utf-8") as out:
            out.write("not a record")
        unread_ties = _item_state(flowing, flow_repo, "7")
        check_that("a ties record that cannot be read is this reading's reason, never an exit",
                   "could not be read" in unread_ties.ties_unread and unread_ties.tied is None,
                   str(unread_ties))

        # The record, written through § 7's writer and read by its guard.
        written: list[str] = []
        long_named = decided(config=suited, tied=tied_to([a_test(run=a_run())]))

        def recording(args: list[str], _timeout: int) -> tuple[int, str]:
            if "--body-file" in args:
                with open(args[args.index("--body-file") + 1], encoding="utf-8") as handle:
                    written.append(handle.read())
            return 0, "https://example.invalid/comment"

        said, code = write(whole, recording)
        check_that("an admitted decision is written as § 7's record", code == 0 and bool(written),
                   said)
        with_runs: list[str] = []

        def keeping(args: list[str], _timeout: int) -> tuple[int, str]:
            if "--body-file" in args:
                with open(args[args.index("--body-file") + 1], encoding="utf-8") as handle:
                    with_runs.append(handle.read())
            return 0, "https://example.invalid/comment"

        write(long_named, keeping)
        recorded = enforce.recorded_answer(written, enforce.MERGE_QUESTION) if written else None
        check_that("the record is `approved`, at the head, answered by the policy",
                   recorded is not None and recorded["verdict"] == enforce.APPROVED
                   and recorded["at commit"] == HEAD and recorded["answered by"]
                   == enforce.POLICY_BY, str(recorded))

        def guard_host(comments: list[str], head: str = HEAD
                       ) -> Callable[[list[str], int], tuple[int, str]]:
            def run(args: list[str], _timeout: int) -> tuple[int, str]:
                if args[-1].split("?")[0].endswith("/comments"):
                    bodies: list[reader.Value] = [{"body": body} for body in comments]
                    return 0, json.dumps(bodies)
                pull: reader.Block = {"head": {"sha": head}, "base": {"ref": "main"}}
                return 0, json.dumps(pull)
            return run

        class _Guarded(_Settings):
            skills_root = scratch

        held_config = _Guarded({"merge": {"mode": AUTO}})
        allowed = enforce.held_to_record(held_config, "an-owner/a-repo", "7",
                                         host=guard_host(written))
        check_that("the guard allows a merge the policy's record covers", allowed == {},
                   str(allowed)[:300])
        run_named = enforce.held_to_record(held_config, "an-owner/a-repo", "7",
                                           host=guard_host(with_runs))
        check_that("and one whose record names end-to-end runs and no tier",
                   run_named == {} and scenario_id in "".join(with_runs), str(run_named)[:300])
        # Acceptance 2: no policy record, so the guard refuses as it refuses any unrecorded merge.
        bare = enforce.held_to_record(held_config, "an-owner/a-repo", "7", host=guard_host([]))
        check_that("the guard refuses an auto-merge with no policy record",
                   "permissionDecision" in json.dumps(bare) and "deny" in json.dumps(bare),
                   str(bare)[:300])
        under_ask = enforce.held_to_record(_Guarded({"merge": {"mode": ASK}}), "an-owner/a-repo",
                                           "7", host=guard_host(written))
        check_that("the guard refuses the policy's record where the project states `ask`",
                   "does not state approves nothing" in json.dumps(under_ask, ensure_ascii=False)
                   or "approves nothing" in json.dumps(under_ask, ensure_ascii=False),
                   str(under_ask)[:300])
        later = enforce.held_to_record(held_config, "an-owner/a-repo", "7",
                                       host=guard_host(written, head=OTHER))
        check_that("the guard refuses the policy's record at a later head",
                   "deny" in json.dumps(later) and "commit it read it at" in json.dumps(
                       later, ensure_ascii=False), str(later)[:300])
        no_digest = [text.replace(f"bundle {DIGEST}", "bundle none") for text in written]
        digestless = enforce.held_to_record(held_config, "an-owner/a-repo", "7",
                                            host=guard_host(no_digest))
        check_that("the guard refuses a policy record naming no bundle digest",
                   "deny" in json.dumps(digestless), str(digestless)[:300])
        typed, typed_code = enforce.write_record(
            "an-owner/a-repo#7", enforce.MERGE_QUESTION, "yes", enforce.POLICY_BY,
            "2026-12-01T00:00:00Z", HEAD, recording, verdict=enforce.APPROVED)
        check_that("the record command refuses the policy's name from anyone but the policy",
                   typed_code == 2 and "only its carrier" in typed, typed)

        # The hook.
        check_that("a subagent of another type records nothing",
                   critic_ran({"agent_type": "general-purpose", "agent_id": "x"}) is None)
        check_that("a payload that is not JSON records nothing and raises nothing",
                   hook(io.StringIO("not a payload")) is None)
        check_that("an agent id that is no id records nothing",
                   critic_ran({"agent_type": CRITIC_TYPE, "agent_id": "../x"}) is None)
        check_that("a critic ending outside any tree records nothing and raises nothing",
                   critic_ran({"agent_type": CRITIC_TYPE, "agent_id": "ok",
                               "cwd": os.path.join(scratch, "nowhere")}) is None)
        os.makedirs(os.path.join(repo, ".claude"))
        with open(os.path.join(project, ".claude", "mjolnir.yaml"), encoding="utf-8") as handle:
            stated = handle.read().replace(json.dumps(repo), ".")
        with open(os.path.join(repo, ".claude", "mjolnir.yaml"), "w", encoding="utf-8") as out:
            out.write(stated)
        kept = critic_ran({"agent_type": CRITIC_TYPE, "agent_id": "agent-x", "cwd": repo,
                           "session_id": "s"})
        content: reader.Block = {}
        if kept:
            with open(kept, encoding="utf-8") as handle:
                loaded: object = json.load(handle)
            content = reader.as_block(reader.as_value(loaded))
        records = os.path.join(ledger.common_dir(repo), ledger.RECORDS)
        check_that("a critic's ending is recorded in the clone's record store, with its type and "
                   "the tree's head",
                   kept is not None and kept.startswith(records + os.sep)
                   and content.get("agent_type") == CRITIC_TYPE
                   and content.get("head") == ledger.head(repo), str(kept))
        check_that("an ending whose answer could not be read carries no use and no digest",
                   content.get("use") is None and content.get("claims") is None, str(content))

        def kept_record(payload: reader.Block) -> reader.Block:
            path = critic_ran(payload)
            if not path:
                return {}
            with open(path, encoding="utf-8") as handle:
                loaded_record: object = json.load(handle)
            return reader.as_block(reader.as_value(loaded_record))

        a_finding: reader.Block = {"id": "f1", "claim": "a claim", "where": "a.txt:1",
                                   "firing": True, "probe": {"command": "true", "expect_exit": 0}}
        answer_doc: reader.Block = {"format": 1, "use": QA_USE, "head": ledger.head(repo),
                                    "findings": [a_finding]}
        answer_text = "Here is the pass.\n" + json.dumps(answer_doc)
        from_payload = kept_record({"agent_type": CRITIC_TYPE, "agent_id": "agent-y",
                                    "cwd": repo, "last_assistant_message": answer_text})
        check_that("the critic's use and a digest of what it wrote are read off its last answer",
                   from_payload.get("use") == QA_USE
                   and from_payload.get("claims") == critic.claims_digest(answer_doc),
                   str(from_payload))
        reproduced: reader.Block = {**a_finding, "reproduction": {"status": 0}}
        kept_file: reader.Block = {**answer_doc, "agent": "agent-y", "findings": [reproduced]}
        check_that("the digest ignores the reproductions and the agent the dispatching role "
                   "adds, so the kept file matches",
                   critic.claims_digest(kept_file) == from_payload.get("claims"))
        reworded: reader.Block = {**answer_doc, "findings": [{**a_finding, "claim": "another"}]}
        check_that("a finding reworded after the critic ended does not match",
                   critic.claims_digest(reworded) != from_payload.get("claims"))
        transcript = os.path.join(scratch, "transcript.jsonl")
        with open(transcript, "w", encoding="utf-8") as out:
            lines: list[reader.Value] = [
                {"type": "user", "message": {"content": "judge it"}},
                {"type": "assistant", "message": {"content": [{"type": "text",
                                                               "text": answer_text}]}},
            ]
            out.write("\n".join(json.dumps(line) for line in lines) + "\nnot json\n")
        from_transcript = kept_record({"agent_type": CRITIC_TYPE, "agent_id": "agent-z",
                                       "cwd": repo, "agent_transcript_path": transcript})
        check_that("with no answer in the payload, the transcript's last answer is read",
                   from_transcript.get("claims") == from_payload.get("claims"),
                   str(from_transcript))
        prose = kept_record({"agent_type": CRITIC_TYPE, "agent_id": "agent-w", "cwd": repo,
                             "last_assistant_message": "I found nothing worth a JSON document."})
        check_that("an answer that is no findings document records no use and no digest",
                   prose.get("use") is None and prose.get("claims") is None, str(prose))
        import handback  # noqa: PLC0415 -- the hook that keeps a critic's report

        kept_at, kept_digest = handback.keep(os.path.join(scratch, "store"), "repo", "agent-k",
                                             CRITIC_TYPE, answer_doc)
        short = f"The report is kept.\nkept: {kept_at}\ndigest: {kept_digest}\nfindings: 1"
        named_kept = kept_record({"agent_type": CRITIC_TYPE, "agent_id": "agent-k", "cwd": repo,
                                  "last_assistant_message": short})
        check_that("⛔ an ending that names its report kept by the hand-back hook is read off "
                   "the kept file",
                   named_kept.get("use") == QA_USE
                   and named_kept.get("claims") == from_payload.get("claims"), str(named_kept))
        with open(kept_at, "w", encoding="utf-8") as out:
            json.dump(reworded, out)
        check_that("and a kept file edited since its hand-back admits nothing",
                   kept_answer(short) == {}, str(kept_answer(short)))
        handed_back = os.path.join(scratch, "handed-back.jsonl")
        with open(handed_back, "w", encoding="utf-8") as out:
            tool_lines: list[reader.Value] = [
                {"type": "assistant", "message": {"content": [
                    {"type": "text", "text": "Reading the bundle."}]}},
                {"type": "assistant", "message": {"content": [
                    {"type": "tool_use", "name": "SubagentHandback",
                     "input": {"message": answer_text}}]}},
            ]
            out.write("\n".join(json.dumps(line) for line in tool_lines) + "\n")
        through_tool = kept_record({"agent_type": CRITIC_TYPE, "agent_id": "agent-v",
                                    "cwd": repo, "agent_transcript_path": handed_back})
        check_that("an answer handed back through a tool call's input is read too",
                   through_tool.get("use") == QA_USE
                   and through_tool.get("claims") == from_payload.get("claims"),
                   str(through_tool))

        # The order: a draft the critic wrote before its final answer loses to it.
        draft_doc: reader.Block = {**answer_doc, "findings": []}
        draft_text = "A first draft.\n" + json.dumps(draft_doc)
        drafted = os.path.join(scratch, "drafted.jsonl")
        with open(drafted, "w", encoding="utf-8") as out:
            draft_lines: list[reader.Value] = [
                {"type": "assistant", "message": {"content": [
                    {"type": "text", "text": draft_text}]}},
                {"type": "assistant", "message": {"content": [
                    {"type": "tool_use", "name": "SubagentHandback",
                     "input": {"message": answer_text}}]}},
            ]
            out.write("\n".join(json.dumps(line) for line in draft_lines) + "\n")
        final_wins = ended_on({"agent_transcript_path": drafted})
        check_that("a draft earlier in the transcript loses to the final answer after it",
                   final_wins.get("claims") == from_payload.get("claims")
                   and final_wins.get("claims") != critic.claims_digest(draft_doc),
                   str(final_wins))
        payload_draft = ended_on({"agent_transcript_path": drafted,
                                  "last_assistant_message": draft_text})
        check_that("the payload's message does not outrank the transcript's final answer",
                   payload_draft.get("claims") == from_payload.get("claims"),
                   str(payload_draft))
        unfinished = os.path.join(scratch, "unfinished.jsonl")
        closing = "I could not finish; there is no findings document."
        with open(unfinished, "w", encoding="utf-8") as out:
            unfinished_lines: list[reader.Value] = [
                {"type": "assistant", "message": {"content": [
                    {"type": "tool_use", "name": "Grep", "input": {"pattern": answer_text}}]}},
                {"type": "assistant", "message": {"content": [
                    {"type": "text", "text": draft_text}]}},
                {"type": "assistant", "message": {"content": [
                    {"type": "text", "text": closing}]}},
            ]
            out.write("\n".join(json.dumps(line) for line in unfinished_lines) + "\n")
        ended_without = ended_on({"agent_transcript_path": unfinished,
                                  "last_assistant_message": closing})
        check_that("an ending that is no findings document yields none, rather than a draft or "
                   "a string the critic searched for", ended_without == {}, str(ended_without))

        def ended_with(transcript_lines: list[reader.Value], name: str) -> reader.Block:
            at = os.path.join(scratch, f"{name}.jsonl")
            with open(at, "w", encoding="utf-8") as out:
                out.write("\n".join(json.dumps(line) for line in transcript_lines) + "\n")
            return ended_on({"agent_transcript_path": at})

        draft_line: reader.Value = {"type": "assistant", "message": {"content": [
            {"type": "text", "text": answer_text}]}}
        blank_hand_back = ended_with([draft_line, {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "SubagentHandback", "input": {"message": " "}}]}}],
            "blank-hand-back")
        check_that("a blank final hand-back yields none, rather than the draft before it",
                   blank_hand_back == {}, str(blank_hand_back))
        final_search = ended_with([{"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "Grep", "input": {"pattern": answer_text}}]}}],
            "final-search")
        check_that("a run ending on a search the critic ran records the search as no answer",
                   final_search == {}, str(final_search))
        thinking_after = ended_with([{"type": "assistant", "message": {"content": [
            {"type": "tool_use", "name": "SubagentHandback", "input": {"message": answer_text}}]}},
            {"type": "assistant", "message": {"content": [{"type": "thinking",
                                                           "thinking": "done"}]}}],
            "thinking-after")
        check_that("a thinking-only line after the hand-back leaves the hand-back as the answer",
                   thinking_after.get("claims") == from_payload.get("claims"),
                   str(thinking_after))

        # The real chain: what the critic answered, kept by the role, its probes run by
        # `critic.py reproduce`, and the agent added -- the digest the QA pass stores
        # has to be the one the hook read off the answer.
        kept_findings = os.path.join(scratch, "kept-findings.json")
        loaded_answer: object = json.loads(answer_text[answer_text.index("{"):])
        critic.save(kept_findings, critic.validate(reader.as_value(loaded_answer)))
        chained = critic.reproduce(critic.load(kept_findings), repo)
        chained["agent"] = "agent-y"
        reproduced_runs = [finding for finding in reader.as_blocks(chained.get("findings"))
                           if "reproduction" in finding]
        check_that("a pass kept after its probes ran and its agent was added digests as the "
                   "answer the hook read", bool(reproduced_runs)
                   and critic.claims_digest(chained) == from_payload.get("claims"),
                   str(chained)[:300])

    print(f"{len(failures)} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
