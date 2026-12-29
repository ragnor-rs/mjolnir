#!/usr/bin/env python3
"""Read what the runs after a merge showed on the base, where a change runs only some checks.

The rule is `plugins/mjolnir/config/schema.md § 2 → A check red on the base, and the merges it
holds`, which states it and the argument behind it. Neither is restated here.

Usage:
    base_runs.py read [--root R] [--skills-root S]
                      each check that is red on the base now, with the commit it is red at;
                      without --root, in every code root the project states

Exit status: 0 no check is red there, 1 one is, 2 the configuration, the tree or the host could not
be read, 3 the project's changes run every check, so nothing is read.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from typing import Callable

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import _git_refs as git_refs  # noqa: E402
import _host_reads as host_reads  # noqa: E402
import _record_store as record_store  # noqa: E402
import config as reader  # noqa: E402
import host_checks  # noqa: E402
import local_checks  # noqa: E402

CITATION = "§ 2"
REMOTE = "origin"
BREAKS = "base-breaks.jsonl"
RED = ("failure", "timed_out", "startup_failure")
GREEN = "success"
READ_SECONDS = 30

Host = Callable[[list[str], int], tuple[int, str]]


class Unread(Exception):
    pass


def _in(host: Host | None) -> Callable[[list[str], str, int], tuple[int, str]] | None:
    return None if host is None else lambda args, _root, bound: host(args, bound)


def applies(resolved: reader.Config, base: str | None = None) -> bool:
    held = resolved.selection() if base is None else host_checks.selection_for(resolved, base)
    return held["holds"] is True


def _slug(resolved: reader.Config) -> str:
    return str(resolved.get("host.repo") or "")


def for_change(whole: reader.Config, slug: str) -> reader.Config | None:
    return next((view for view in whole.views.values() if _slug(view).lower() == slug.lower()), None)


def _workflows(resolved: reader.Config, base: str) -> list[str]:
    return sorted({reader.as_text(run["workflow"]) for run in resolved.defined_runs()
                   if host_checks.reaches(host_checks._as_a_record(run),  # noqa: SLF001
                                          host_checks.PUSH_EVENT, base, (None,), [])["answer"]
                   != host_checks.OUT_OF_SCOPE})


def _ended(slug: str, root: str, run_: reader.Block, named: bool,
           host: Host | None) -> tuple[str, list[reader.Block]] | None:
    ident = str(run_.get("databaseId"))
    concluded = run_.get("conclusion")
    if run_.get("status") == "completed" and concluded in (GREEN, *RED):
        jobs, unread = ([], None) if concluded == GREEN or not named else host_reads.jobs_of_run(
            slug, ident, root, _in(host), READ_SECONDS)
        if unread is not None:
            raise Unread(f"what failed in run {ident} was not read: {unread} ({CITATION}).")
        return str(concluded), jobs
    attempt = run_.get("attempt")
    for earlier in range((attempt if isinstance(attempt, int) else 1) - 1, 0, -1):
        view, unread = host_reads.attempt_of_run(slug, ident, earlier, root, _in(host), READ_SECONDS)
        if unread is not None:
            raise Unread(f"what attempt {earlier} of run {ident} showed was not read: {unread} "
                         f"({CITATION}).")
        if view.get("conclusion") in (GREEN, *RED):
            return str(view.get("conclusion")), reader.as_blocks(view.get("jobs"))
    return None


def _newest(resolved: reader.Config, root: str, workflow: str, runs: list[reader.Block],
            host: Host | None) -> tuple[list[reader.Value], list[str]]:
    names = host_checks.checks_in(resolved, workflow)
    unsettled = [*names] or [workflow]
    red: list[reader.Value] = []
    ended_before = False
    for run_ in runs:
        ended = _ended(_slug(resolved), root, run_, bool(names), host)
        if ended is None:
            continue
        concluded, jobs = ended
        if concluded == GREEN:
            return red, []
        said: reader.Block = {"workflow": workflow, "commit": run_.get("headSha"),
                              "run": str(run_.get("databaseId"))}
        steps = host_reads.steps_of(jobs)
        readings = {name: host_reads.step_reading(name, names, steps)["reading"] for name in names}
        if host_checks.FAILED not in readings.values() and not ended_before:
            return [{"check": workflow, **said}], []
        ended_before = True
        red.extend({"check": name, **said} for name in unsettled
                   if readings[name] == host_checks.FAILED)
        unsettled = [name for name in unsettled
                     if readings[name] not in (host_checks.FAILED, host_checks.GREEN)]
        if not unsettled:
            break
    return red, unsettled if ended_before else [workflow]


def reading(resolved: reader.Config, root: str, base: str, host: Host | None = None) -> reader.Block:
    def listed(limit: int) -> list[reader.Block]:
        runs, unread = host_reads.runs_on_branch(_slug(resolved), base, root, _in(host),
                                                 READ_SECONDS, limit)
        if unread is not None:
            raise Unread(f"the runs on `{base}` were not read: {unread} ({CITATION}).")
        return runs

    page = listed(host_reads.RUNS_PAGE)
    red: list[reader.Value] = []
    unfinished: list[reader.Value] = []
    unknown: list[reader.Value] = []
    todo = _workflows(resolved, base)
    for workflow in todo:
        mine = [one for one in page if one.get("workflowName") == workflow]
        if mine and mine[0].get("status") != "completed":
            unfinished.append({"workflow": workflow, "commit": mine[0].get("headSha")})
    deep = page
    for workflow in todo:
        mine = [one for one in deep if one.get("workflowName") == workflow]
        broken, unsettled = _newest(resolved, root, workflow, mine, host)
        if unsettled and deep is page and len(page) >= host_reads.RUNS_PAGE:
            deep = listed(host_reads.RUNS_DEEP)
            broken, unsettled = _newest(resolved, root, workflow, [
                one for one in deep if one.get("workflowName") == workflow], host)
        red.extend(broken)
        unknown.extend(unsettled)
    found: reader.Block = {"base": base, "red": red, "unfinished": unfinished, "unknown": unknown}
    _remember(resolved, root, reader.as_blocks(red))
    return found


def _kept(path: str) -> tuple[set[tuple[str, str]], bool]:
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    except FileNotFoundError:
        return set(), False
    held: set[tuple[str, str]] = set()
    for line in text.splitlines():
        try:
            loaded: reader.Value = json.loads(line)
        except ValueError:
            continue
        one = reader.as_block(loaded)
        held.add((reader.as_text(one.get("check")), reader.as_text(one.get("commit"))))
    return held, bool(text) and not text.endswith("\n")


def _remember(resolved: reader.Config, root: str, red: list[reader.Block]) -> None:
    if not red:
        return
    directory = local_checks._store(resolved, root)  # noqa: SLF001 -- § 18's one place for checks
    path = os.path.join(directory, BREAKS)
    with local_checks._locked(directory):  # noqa: SLF001
        held, cut = _kept(path)
        with open(path, "a", encoding="utf-8") as out:
            out.write("\n" if cut else "")
            for one in red:
                if (reader.as_text(one["check"]), reader.as_text(one["commit"])) not in held:
                    kept: reader.Block = {
                        **one, "seen": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
                    out.write(json.dumps(kept) + "\n")


def _contains(root: str, head: str, commit: str) -> bool | None:
    if git_refs.git(root, "cat-file", "-e", f"{head}^{{commit}}", check=False).returncode != 0:
        return None
    return git_refs.git(root, "merge-base", "--is-ancestor", commit, head,
                        check=False).returncode == 0


def _passes(resolved: reader.Config, root: str, one: reader.Block, at_head: list[reader.Block],
            host: Host | None) -> bool:
    run_ = next((each for each in at_head if each.get("workflowName") == one["workflow"]), None)
    if run_ is None or run_.get("status") != "completed":
        return False
    if one["check"] == one["workflow"]:
        return run_.get("conclusion") == GREEN
    jobs, unread = host_reads.jobs_of_run(_slug(resolved), str(run_.get("databaseId")), root,
                                          _in(host), READ_SECONDS)
    if unread is not None:
        raise Unread(f"whether `{one['check']}` passes at this change's head was not read: "
                     f"{unread} ({CITATION}).")
    workflow = reader.as_text(one["workflow"])
    return bool(host_reads.step_reading(
        reader.as_text(one["check"]), host_checks.checks_in(resolved, workflow),
        host_reads.steps_of(jobs))["reading"] == host_checks.GREEN)


def held(resolved: reader.Config, root: str, base: str, head: str,
         host: Host | None = None) -> list[str]:
    if not applies(resolved, base):
        return []
    red = reader.as_blocks(reading(resolved, root, base, host)["red"])
    if not red:
        return []
    at_head: list[reader.Block] | None = None
    out: list[str] = []
    for one in red:
        commit = reader.as_text(one["commit"])
        said = f"`{one['check']}` is red on `{base}` at {commit[:12]} (run {one['run']})"
        contained = _contains(root, head, commit)
        if contained is None:
            out.append(f"{said}, and whether this change contains that commit is not known: its "
                       f"head {head[:12]} is not in this clone. Fetch it and ask again "
                       f"({CITATION})")
            continue
        if contained:
            if at_head is None:
                at_head, unread = host_reads.runs_for_commit(_slug(resolved), head, root, _in(host),
                                                             READ_SECONDS)
                if unread is not None:
                    raise Unread(f"the runs at this change's head were not read: {unread} "
                                 f"({CITATION}).")
            if _passes(resolved, root, one, at_head, host):
                continue
        why = ("this change contains that commit, and the check has not passed at its head"
               if contained else "this change does not contain that commit")
        out.append(f"{said}, and {why}. A merge waits until the check is green there, but for a "
                   f"change that contains that commit and passes the check. Where the fix's own "
                   f"files do not start the check, the fix adds them to its lists ({CITATION})")
    return out


def report(found: reader.Block) -> list[str]:
    base = found["base"]
    lines = [f"Red on `{base}`: {one['check']}, at {reader.as_text(one['commit'])[:12]} "
             f"(run {one['run']}). No other change merges until it is green."
             for one in reader.as_blocks(found["red"])]
    waiting = [reader.as_text(one["workflow"]) for one in reader.as_blocks(found["unfinished"])]
    if waiting:
        lines.append(f"Not finished on `{base}`, and holding nothing: {', '.join(waiting)}.")
    if found["unknown"]:
        lines.append(f"No result on `{base}` was found, and holding nothing: "
                     f"{', '.join(reader.as_texts(found['unknown']))}.")
    return lines


def main(argv: list[str], host: Host | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    operations: list[str] = ["read"]
    parser.add_argument("operation", choices=operations)
    parser.add_argument("--root", default=None)
    parser.add_argument("--skills-root", default=".")
    args = parser.parse_args(argv)
    given: str | None = args.root
    skills_root: str = args.skills_root
    found: list[reader.Block] = []
    try:
        whole = reader.load(skills_root)
        views = [*whole.views.values()] if given is None else [whole.standing_in(given)]
        for resolved in views:
            if not applies(resolved):
                continue
            root = record_store.top(os.path.abspath(given or resolved.code_root))
            base = git_refs.integration_branch(root, REMOTE)
            if applies(resolved, base):
                found.append({"repository": _slug(resolved), **reading(resolved, root, base, host)})
    except (reader.ConfigError, git_refs.ClaimError, record_store.Unreadable, Unread, OSError,
            ValueError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        return 2
    if not found:
        return 3
    said: reader.Block = {"read": [*found], "reply": [line for one in found for line in report(one)]}
    print(json.dumps(said, indent=2, ensure_ascii=False))
    return 1 if any(one["red"] for one in found) else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
