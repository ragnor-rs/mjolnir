#!/usr/bin/env python3
"""Read what the runs after a merge showed on the base, where a change runs only some checks.

The rule is `plugins/mjolnir/config/schema.md § 2 → A check red on the base, and the merges it
holds`, which states it and the argument behind it. Neither is restated here.

Usage:
    base_runs.py read [--root R] [--skills-root S]
                      each check that is red on the base now, with the commit it is red at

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


def _workflows(resolved: reader.Config, base: str) -> list[str]:
    return sorted({reader.as_text(run["workflow"]) for run in resolved.defined_runs()
                   if host_checks.reaches(host_checks._as_a_record(run),  # noqa: SLF001
                                          host_checks.PUSH_EVENT, base, (None,), [])["answer"]
                   == host_checks.REACHED})


def _broken(resolved: reader.Config, root: str, workflow: str, ident: str,
            host: Host | None) -> list[str]:
    names = host_checks.checks_in(resolved, workflow)
    if not names:
        return [workflow]
    jobs, unread = host_reads.jobs_of_run(_slug(resolved), ident, root, _in(host), READ_SECONDS)
    if unread is not None:
        return [workflow]
    steps = host_reads.steps_of(jobs)
    return [name for name in names if host_reads.step_reading(name, names, steps)["reading"]
            == host_checks.FAILED] or [workflow]


def reading(resolved: reader.Config, root: str, base: str, host: Host | None = None) -> reader.Block:
    listed, unread = host_reads.runs_on_branch(_slug(resolved), base, root, _in(host), READ_SECONDS)
    if unread is not None:
        raise Unread(f"the runs on `{base}` were not read: {unread} ({CITATION}).")
    red: list[reader.Value] = []
    unfinished: list[reader.Value] = []
    unknown: list[reader.Value] = []
    for workflow in _workflows(resolved, base):
        mine = [one for one in listed if one.get("workflowName") == workflow]
        if mine and mine[0].get("status") != "completed":
            unfinished.append({"workflow": workflow, "commit": mine[0].get("headSha")})
        ended = next((one for one in mine if one.get("status") == "completed"
                      and one.get("conclusion") in (GREEN, *RED)), None)
        if ended is None:
            if not mine or mine[0].get("status") == "completed":
                unknown.append(workflow)
        elif ended.get("conclusion") != GREEN:
            ident = str(ended.get("databaseId"))
            red.extend({"check": name, "workflow": workflow, "commit": ended.get("headSha"),
                        "run": ident} for name in _broken(resolved, root, workflow, ident, host))
    found: reader.Block = {"base": base, "red": red, "unfinished": unfinished, "unknown": unknown}
    _remember(resolved, root, reader.as_blocks(red))
    return found


def _remember(resolved: reader.Config, root: str, red: list[reader.Block]) -> None:
    if not red:
        return
    directory = local_checks._store(resolved, root)  # noqa: SLF001 -- § 18's one place for checks
    path = os.path.join(directory, BREAKS)
    with local_checks._locked(directory):  # noqa: SLF001
        held: set[tuple[str, str]] = set()
        if os.path.exists(path):
            with open(path, encoding="utf-8") as handle:
                for line in handle:
                    loaded: reader.Value = json.loads(line)
                    one = reader.as_block(loaded)
                    held.add((reader.as_text(one.get("check")), reader.as_text(one.get("commit"))))
        with open(path, "a", encoding="utf-8") as out:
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
                   f"change that contains that commit and passes the check ({CITATION})")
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
        lines.append(f"No finished run on `{base}` is among the newest {host_reads.RUNS_PAGE}: "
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
    try:
        resolved = reader.load(skills_root).standing_in(given)
        if not applies(resolved):
            return 3
        root = record_store.top(os.path.abspath(given or resolved.code_root))
        base = git_refs.integration_branch(root, REMOTE)
        if not applies(resolved, base):
            return 3
        found = reading(resolved, root, base, host)
    except (reader.ConfigError, git_refs.ClaimError, record_store.Unreadable, Unread, OSError,
            ValueError, subprocess.SubprocessError) as error:
        print(str(error), file=sys.stderr)
        return 2
    said: reader.Block = {**found, "reply": [*report(found)]}
    print(json.dumps(said, indent=2, ensure_ascii=False))
    return 1 if found["red"] else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
