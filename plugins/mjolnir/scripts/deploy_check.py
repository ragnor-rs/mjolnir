#!/usr/bin/env python3
"""Decide a run of the check and fix of a deploy, round by round (schema.md § 63).

Usage, each with `--root DIR` for the project the configuration is read in:
    deploy_check.py open [--target NAME]... [--umbrella ITEM]   open a run, or continue one
    deploy_check.py items --run R [--choose NAME=VALUE]... [--grouping-value VALUE]
                                                  begin a round: every item the target serves
    deploy_check.py smoke --run R                 run the target's own smoke test
    deploy_check.py cause --run R --is deploy|environment|test|unknown --shown TEXT
                                                  why the smoke test failed or the target is down
    deploy_check.py reading --run R --item N (--record FILE | --unread WHY | --no-criteria)
    deploy_check.py defect --run R --what TEXT --seen TEXT [--item N --criterion TEXT]
                                   [--by person|pass]
    deploy_check.py close-round --run R           what the round found
    deploy_check.py entries --run R               the round's defects, for the umbrella item
    deploy_check.py tell --run R                  write the round onto the items it concerns
    deploy_check.py limit --run R [--allow N]     the question at the limit, or its answer
    deploy_check.py fix --run R --commit SHA --tried TEXT       the merged fix
    deploy_check.py redeploy --run R              whether the target may be deployed again
    deploy_check.py redeployed --run R            whether the target serves the fix
    deploy_check.py stopped --run R --why TEXT    end the run with defects left
    deploy_check.py state --run R

Exit status: 0 answered, `next` naming the step that follows; 1 refused, or not established;
2 the configuration could not be read; 3 `question` is put to the person first; 4 the run stopped.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from typing import Optional

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import _deploy_checks as checks  # noqa: E402
import _ports as port  # noqa: E402
import _served  # noqa: E402
import batch  # noqa: E402
import config  # noqa: E402
import executed  # noqa: E402
import held  # noqa: E402
import holder  # noqa: E402
import local_checks  # noqa: E402
import verify  # noqa: E402
from _deploy_checks import (  # noqa: E402
    CITATION, CLEAN, CheckError, DEFECTS, ENVIRONMENT, INCOMPLETE, MOVED, STOPPED, Unread,
)
from _held_lines import FAIL, PASS, _mapping, _members, _text, parse as parse_held  # noqa: E402

CARRIER_CLASS = "check_and_fix"
ANSWERED, REFUSED, UNREADABLE, ASK, HALTED = 0, 1, 2, 3, 4
PASSED, FAILED, NOT_RUN = "passed", "failed", "not run"
DEPLOY, UNKNOWN = "deploy", "unknown"
THE_TEST = "test"
CAUSES = (DEPLOY, ENVIRONMENT, THE_TEST, UNKNOWN)
PERSON, THE_PASS, SMOKE, TARGET_DOWN = "person", "pass", "the smoke test", "the target"
SMOKE_SECONDS = 600
OPENING = "opening"
CANNOT_START = (126, 127)
COMMIT = re.compile(r"[0-9a-f]{7,64}")
Answer = tuple[int, config.Block]


class Run:
    def __init__(self, root: str, resolved: config.Config, tracker: port.Port,
                 kept: config.Block) -> None:
        self.root, self.resolved, self.tracker, self.kept = root, resolved, tracker, kept

    @property
    def target(self) -> str:
        return config.as_text(self.kept["target"])

    @property
    def umbrella(self) -> str:
        return config.as_text(self.kept.get("umbrella") or "")

    @property
    def count(self) -> int:
        return _number(self.kept.get("count"))

    @property
    def allowed(self) -> int:
        return _number(self.kept.get("allowed"))

    @property
    def rounds(self) -> list[config.Block]:
        return config.as_blocks(self.kept.get("rounds"))

    def at_limit(self) -> bool:
        return self.count >= self.allowed

    def save(self) -> None:
        checks.save(self.root, self.kept)

    def last(self) -> config.Block:
        rounds = self.rounds
        if not rounds:
            raise CheckError("no round has begun: run `items` first")
        return rounds[-1]

    def current(self) -> config.Block:
        last = self.last()
        if last.get("result"):
            raise CheckError(self.waits_for() or "the last round is closed: run `items` to begin "
                             "the next one")
        return last

    def waits_for(self) -> str:
        last = self.last()
        if last.get("result") != DEFECTS:
            return ""
        if not last.get("fix"):
            return ("the last round closed with defects and no merged fix is recorded, so nothing "
                    "is read again yet")
        if not last.get("redeployed"):
            return (f"the `{self.target}` target is not known to serve the fix, so no reading of "
                    "the next round is taken on it: run `redeploy`, deploy, then `redeployed`")
        return ""

    def put(self, one: config.Block) -> None:
        self.kept["rounds"] = [*self.rounds[:-1], one]
        self.save()


def _once(words: list[str]) -> list[str]:
    seen: list[str] = []
    for one in words:
        if one not in seen:
            seen.append(one)
    return seen


def _number(value: object) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _says(run: Run, after: str, **more: config.Value) -> config.Block:
    return {"run": run.kept["run"], "target": run.target, "round": len(run.rounds),
            "rounds_with_defects": run.count, "rounds_allowed": run.allowed,
            "umbrella": run.umbrella or None, **more, "next": after}


def _question(text: str, header: str, *options: tuple[str, str]) -> config.Block:
    listed: list[config.Value] = [{"label": label, "description": said} for label, said in options]
    one: config.Block = {"question": text, "header": header, "options": listed,
                         "multiSelect": False}
    return {"questions": [one]}


# --- the start ---------------------------------------------------------------


def _missing(resolved: config.Config, target: str = "") -> str:
    if not config.as_blocks(resolved.get("deploy")):
        return "`deploy`: this project states no deploy target, so nothing is there to check"
    facet = _served.stated(resolved)
    if facet is None:
        return "`verify.carrier`: this project judges nothing on a deploy target"
    if not target:
        return ""
    entry = next((one for one in config.as_blocks(resolved.get("deploy"))
                  if one.get("name") == target), None)
    if entry is None:
        return (f"`deploy`: {target!r} is no target this project states "
                f"({', '.join(_targets(resolved))})")
    if not config.as_block(facet.get("identity")).get(target):
        return (f"`verify.identity.{target}`: nothing here prints the commit that target serves, "
                "so nothing is judged on it")
    if not entry.get("batch"):
        return (f"`deploy[].batch` of the target {target!r}: nothing here says which items that "
                "target serves")
    return ""


def _targets(resolved: config.Config) -> list[str]:
    return [config.as_text(one.get("name")) for one in config.as_blocks(resolved.get("deploy"))]


def _which(resolved: config.Config, named: Sequence[str]) -> config.Block:
    every = _targets(resolved)
    offered = [one for one in every if one in named] if len(named) > 1 else every
    options = [(one, f"Checks what the target {one} serves now.") for one in (offered or every)[:3]]
    said = ("One run covers one target, and more than one was named." if named else
            "No target was named.")
    return _question(f"{said} Which target is checked? This project states: {', '.join(every)}.",
                     "Target: go?", *options, ("None of them", "Nothing is checked or deployed."))


def _identity(tracker: port.Port) -> Optional[str]:
    if not tracker.implements("read_identity"):
        return None
    answer = tracker.invoke("read_identity")
    return _text(_mapping(answer.result).get("login")) or None if answer.performed else None


def _comments(tracker: port.Port, item: str) -> list[object]:
    outcome = tracker.invoke("read_comments", item)
    if not outcome.performed:
        raise Unread(f"the comments of item {item} could not be read: {outcome.detail}")
    return _members(_mapping(outcome.result).get("comments"))


def _counted(tracker: port.Port, item: str, target: str) -> checks.Count:
    try:
        return checks.parse(_comments(tracker, item), _identity(tracker), target)
    except Unread as error:
        raise Unread(f"how many rounds were taken is not known, and it is never read as none: "
                     f"{error}") from error


def _elsewhere(tracker: port.Port, target: str) -> tuple[str, str]:
    title = checks.title_for(target)
    outcome = tracker.invoke("search_items", title)
    if outcome.failed:
        raise Unread(f"whether an earlier run left its umbrella item could not be read: "
                     f"{outcome.detail}. Name it with `--umbrella`, or read again")
    if not outcome.performed:
        return "", ("this tracker has no search, so an umbrella item left by a run in another "
                    "clone is not known: name it with `--umbrella`")
    found: list[str] = []
    for one in _members(_mapping(outcome.result).get("items")):
        item = port.identity_of(one)
        if item is None or _text(_mapping(one).get("title")).strip() != title:
            continue
        if _counted(tracker, str(item), target)["ended"] != CLEAN:
            found.append(str(item))
    if len(found) > 1:
        raise CheckError(f"items {', '.join(found)} are each an umbrella item of a run on the "
                         f"{target} target that did not end: name one with `--umbrella`")
    return (found[0] if found else ""), ""


def _taken_over(kept: config.Block, counted: checks.Count) -> None:
    kept["reported"] = [*_from_the_person(kept)]
    made = [one for one in counted["tried"] if one["round"] == counted["rounds"]]
    kept["earlier"] = [*_once([
        *config.as_texts(kept.get("earlier")),
        *(config.as_text(entry["item"]) for old in config.as_blocks(kept.get("rounds"))
          for entry in config.as_blocks(old.get("items"))),
        *(config.as_text(one["item"]) for one in counted["failed"] if one["item"])])]
    kept["tried"] = [one for one in counted["tried"] if one["round"] != counted["rounds"]]
    kept["rounds"] = [{**_begun(counted["commit"]), "result": DEFECTS,
                       "defects": [*counted["failed"]], "fix": made[-1] if made else None}]
    kept["told"] = [1]


def _fixed_elsewhere(run: Run, counted: checks.Count) -> bool:
    last = run.rounds[-1] if run.rounds else {}
    return (last.get("result") == DEFECTS and not last.get("fix")
            and any(one["round"] == counted["rounds"] == run.count for one in counted["tried"]))


def _from_the_person(kept: config.Block) -> list[config.Block]:
    rounds = config.as_blocks(kept.get("rounds"))
    told = len(rounds) in [_number(one) for one in config.as_list(kept.get("told") or [])]
    last = config.as_blocks(rounds[-1].get("defects")) if rounds and not told else []
    return [one for one in [*last, *config.as_blocks(kept.get("reported") or [])]
            if one["source"] == PERSON]


def _begun(commit: Optional[str]) -> config.Block:
    return {"commit": commit, "result": None, "smoke": None, "cause": None, "down": None,
            "items": [], "unlisted": [], "left_out": [], "defects": [], "fix": None, "redeployed": None}


def _continues(kept: config.Block, target: str) -> bool:
    ended = config.as_block(kept.get("ended"))
    if kept.get("target") != target or ended.get("result") == CLEAN:
        return False
    return checks.is_open(kept) or bool(kept.get("umbrella"))


def _name_for(root: str, target: str, taken: int) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]", "-", target).lstrip("-._") or "target"
    while os.path.exists(checks.path_of(root, f"{safe}-{taken + 1}")):
        taken += 1
    return f"{safe}-{taken + 1}"


def open_run(root: str, resolved: config.Config, tracker: port.Port, named: Sequence[str],
             umbrella: str = "") -> Answer:
    lacking = _missing(resolved)
    if lacking:
        return REFUSED, {"opened": False, "missing": lacking}
    if len(named) != 1:
        return ASK, {"opened": False, "question": _which(resolved, named)}
    target = named[0]
    lacking = _missing(resolved, target)
    if lacking:
        return REFUSED, {"opened": False, "missing": lacking}
    session = holder.identity()
    other = next((one for one in checks.open_in(session, [root]) if one["target"] != target), None)
    if other is not None:
        raise CheckError(f"this session is checking the deploy to {other['target']} "
                         f"({other['run']}), and one run covers one target: end it with "
                         "`stopped` first")
    with checks.alone(root, OPENING):
        newest = _newest(checks.runs(root), target)
        if newest is None:
            return _opened(root, resolved, tracker, target, umbrella, session)
        with checks.alone(root, config.as_text(newest["run"])):
            return _opened(root, resolved, tracker, target, umbrella, session)


def _newest(every: Sequence[config.Block], target: str) -> Optional[config.Block]:
    of_target = [one for one in reversed(every) if one["target"] == target]
    return next((one for one in of_target if _continues(one, target)),
                of_target[0] if of_target else None)


def _opened(root: str, resolved: config.Config, tracker: port.Port, target: str, umbrella: str,
            session: str) -> Answer:
    every = checks.runs(root)
    newest = _newest(every, target) or {}
    earlier = newest if newest and _continues(newest, target) else None
    said = ""
    held_back: list[config.Block] = []
    ended_elsewhere: Optional[config.Block] = None
    if earlier is not None and earlier.get("umbrella"):
        found = _counted(tracker, config.as_text(earlier["umbrella"]), target)
        if found["ended"] == CLEAN and found["rounds"] >= _number(earlier.get("count")):
            held_back = _from_the_person(earlier)
            earlier["ended"] = {"result": CLEAN, "why": "the comments on the umbrella item say so"}
            ended_elsewhere, earlier = earlier, None
    elif config.as_block(newest.get("ended")).get("result") == STOPPED:
        held_back = _from_the_person(newest)
    if earlier is None:
        if not umbrella:
            umbrella, said = _elsewhere(tracker, target)
        stated = _number((_served.stated(resolved) or {}).get("rounds"))
        kept: config.Block = {
            "format": checks.FORMAT, "run": _name_for(root, target, len(every)), "target": target,
            "sessions": [], "umbrella": umbrella or None, "start": None, "ended": None,
            "count": 0, "allowed": stated, "rounds": [], "earlier": [], "told": [],
            "reported": [*held_back]}
    else:
        kept = earlier
        if umbrella and kept.get("umbrella") not in (None, umbrella):
            raise CheckError(f"the run {kept['run']} already has the umbrella item "
                             f"{kept['umbrella']}, and a run has one")
        kept["umbrella"] = kept.get("umbrella") or umbrella or None
        kept["ended"] = None
    run = Run(root, resolved, tracker, kept)
    if run.umbrella:
        counted = _counted(tracker, run.umbrella, target)
        if counted["rounds"] > run.count or _fixed_elsewhere(run, counted):
            _taken_over(kept, counted)
            made = config.as_block(run.last().get("fix"))
            on, why = _holds(run, config.as_text(made["commit"])) if made else (None, "")
            if on:
                run.put({**run.last(), "redeployed": why})
        kept["count"] = max(run.count, counted["rounds"], 1)
        kept["allowed"] = max(run.allowed, counted["allowed"] or 0)
    kept["sessions"] = [*_once([*config.as_texts(kept.get("sessions")),
                                *([session] if session else [])])]
    run.save()
    if ended_elsewhere is not None:
        checks.save(root, ended_elsewhere)
    return ANSWERED, _says(run, _after_open(run), opened=True, continued=bool(
        earlier is not None or run.umbrella), unread=said or None)


def _after_open(run: Run) -> str:
    if run.rounds and checks.found_defects(run.kept):
        return _after_defects(run)
    if run.rounds and not run.last().get("result"):
        return "the round is open: read what is left of it, then `close-round`"
    return "items"


def _after_defects(run: Run) -> str:
    last = run.last()
    if not run.umbrella:
        return "entries, then file the one umbrella item"
    if len(run.rounds) not in _told(run):
        return "entries: add them to the umbrella item, then `tell`"
    if last.get("redeployed"):
        return "items"
    if last.get("fix"):
        return "redeploy"
    if run.at_limit():
        return "limit"
    return "fix the umbrella item through the starting role, then `fix` once it is merged"


def _told(run: Run) -> list[int]:
    return [_number(one) for one in config.as_list(run.kept.get("told") or [])]


# --- one round ---------------------------------------------------------------


def _accepted(tracker: port.Port, role: str, item: object) -> bool:
    try:
        ladder = tracker.roles(item)
    except port.TypeUnread:
        ladder = tracker.roles()
    if verify.ACCEPTED_ROLE not in ladder or role not in ladder:
        return False
    return ladder.index(role) >= ladder.index(verify.ACCEPTED_ROLE)


def _entry(tracker: port.Port, item: str, why: str) -> config.Block:
    answer = tracker.invoke("read_item", item)
    title = _text(_mapping(answer.result).get("title")) if answer.performed else ""
    role, _word, unread = tracker.role_held(item)
    return {"item": item, "title": title or None, "role": role, "why": why,
            "accepted": bool(role) and _accepted(tracker, role or "", item),
            "status_unread": unread, "reading": None}


def _served_items(run: Run, commit: str, chosen: list[str], grouping: Optional[str],
                  ) -> tuple[list[config.Block], list[str], list[str]]:
    resolved = run.resolved.deploy_batch(run.target, chosen or None, commit, grouping,
                                         config.CHECK)
    excludes = config.as_block(resolved.get("excludes"))
    read = batch.backlog(run.tracker, excludes or None)
    answer = batch.answer(run.tracker, resolved, read)
    row = config.as_blocks(answer["purposes"])[0]
    placed = {batch._key(config.as_text(one["item"])): one for one in (read or {
        "placed": []})["placed"]}
    listed: list[config.Block] = []
    for word in config.as_texts(row["carried"]):
        known = placed.get(batch._key(word))
        if known is None:
            listed.append(_entry(run.tracker, word.lstrip("#"), "served"))
            continue
        role = config.as_text(known["role"])
        listed.append({"item": known["item"], "title": known.get("title"), "role": role,
                       "why": "served", "accepted": _accepted(run.tracker, role, known["item"]),
                       "status_unread": None, "reading": None})
    unlisted = [f"item {one['item']} is served, and the status it stands in is none this project "
                "maps" for one in config.as_blocks(row.get("unplaced_returned") or [])]
    left = {batch._key(config.as_text(one["item"]))
            for one in config.as_blocks(answer.get("excluded") or [])}
    unplaced = {batch._key(config.as_text(one["item"]))
                for one in config.as_blocks(row.get("unplaced_returned") or [])}
    unlisted += [f"{word}, which the target's batch command returned and the tracker does not hold"
                 for word in config.as_texts(row.get("not_handed") or [])
                 if batch._key(word) not in left | unplaced]
    if read is not None and read["at_limit"]:
        unlisted.append("the items past the bound the backlog was read at")
    return listed, unlisted, [
        f"item {config.as_text(one['item'])}, which the target's `excludes` leaves out"
        for one in config.as_blocks(answer.get("excluded") or [])
        if batch._key(config.as_text(one["item"])) in {
            batch._key(word) for word in config.as_texts(row.get("not_handed") or [])}]


def items(run: Run, chosen: Sequence[str] = (), grouping: Optional[str] = None) -> Answer:
    rounds = run.rounds
    carried: list[config.Value] = [*config.as_blocks(run.kept.get("reported") or [])]
    if rounds:
        waiting = run.waits_for()
        if waiting:
            raise CheckError(waiting)
        carried = [one for one in config.as_blocks(rounds[-1].get("defects"))
                   if rounds[-1].get("result") in (None, MOVED, ENVIRONMENT)
                   and one["source"] == PERSON]
        carried += config.as_blocks(run.kept.get("reported") or [])
        if not rounds[-1].get("result"):
            run.kept["earlier"] = [*_once([*config.as_texts(run.kept.get("earlier")),
                                           *_listed(rounds[-1])])]
            rounds = rounds[:-1]
    commit, silent = _now_served(run)
    if commit is not None:
        _still_fixed(run)
    one: config.Block = {**_begun(commit), "defects": carried}
    if commit is None:
        one["down"] = silent
        run.kept["rounds"], run.kept["reported"] = [*rounds, one], []
        run.save()
        return ANSWERED, _says(run, "find out why the target does not answer, then `cause`",
                               down=one["down"])
    try:
        listed, unlisted, left_out = _served_items(run, commit, [*chosen], grouping)
    except batch.Stop as stop:
        raise CheckError(f"which items the target serves is not known, so no round began: "
                         f"{stop}") from None
    known = {batch._key(config.as_text(entry["item"])) for entry in listed}
    again = [*config.as_texts(run.kept.get("earlier")),
             *(item for old in rounds for item in _listed(old)),
             *(config.as_text(two["item"]) for two in config.as_blocks(carried)
               if two.get("item"))]
    for item, why in [*((item, "read in an earlier round") for item in again),
                      *([(run.umbrella, "the umbrella item")] if run.umbrella else [])]:
        if batch._key(item) not in known:
            known.add(batch._key(item))
            listed.append(_entry(run.tracker, item, why))
    one["items"], one["unlisted"], one["left_out"] = [*listed], [*unlisted], [*left_out]
    run.kept["rounds"], run.kept["reported"] = [*rounds, one], []
    run.save()
    return ANSWERED, _says(run, "smoke, then a reading of each item", commit=commit,
                           items=one["items"], unlisted=one["unlisted"],
                           left_out=one["left_out"])


def _listed(one: config.Block) -> list[str]:
    return [config.as_text(entry["item"]) for entry in config.as_blocks(one.get("items"))]


def _still_fixed(run: Run) -> None:
    made = [*config.as_blocks(run.kept.get("tried") or []),
            *(config.as_block(old.get("fix")) for old in run.rounds if old.get("fix"))]
    if not made:
        return
    commit = config.as_text(made[-1]["commit"])
    on, why = _holds(run, commit)
    if on is None:
        raise Unread(f"whether the fix {commit} is still on the target is not established: {why}")
    if not on:
        if run.last().get("fix"):
            run.put({**run.last(), "redeployed": None})
        raise CheckError(f"{why}, which no longer holds the fix {commit}, so no reading of the "
                         "next round is taken on it: deploy it again through the deploying role")


def _now_served(run: Run) -> tuple[Optional[str], str]:
    try:
        served = _served.served_commit(run.resolved, run.target)
    except _served.CannotAnswer as error:
        return None, str(error)
    if served.get("unestablished") or not served.get("commit"):
        return None, (f"the command that prints the commit exited {served['exit_status']}: "
                      f"{served.get('stderr') or 'it printed none'}")
    return served["commit"], ""


def _serves(run: Run) -> Optional[str]:
    return _now_served(run)[0]


def _other_commit(run: Run, one: config.Block, now: Optional[str]) -> None:
    if now is not None and now != one["commit"]:
        one["smoke"] = None
        run.put(one)
        raise CheckError(f"the target serves {now} and this round is on {one['commit']}, so the "
                         "smoke test is no reading of this round: run `items` to begin it again")


def _launch(command: str, at: str, seconds: float) -> tuple[Optional[int], str]:
    with local_checks.ended_by_a_signal(), tempfile.TemporaryFile() as printed:
        started = subprocess.Popen(command, shell=True, cwd=at, stdin=subprocess.DEVNULL,
                                   stdout=printed, stderr=subprocess.STDOUT,
                                   start_new_session=True, env=local_checks.environment())
        status: Optional[int] = None
        try:
            status = started.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            pass
        finally:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(started.pid, signal.SIGKILL)
            started.wait()
        printed.seek(0)
        return status, printed.read().decode("utf-8", "replace")


def _judged(status: Optional[int], output: str, seconds: float) -> tuple[str, str]:
    counts: list[str] = []
    for line in output.splitlines():
        found = executed.EXECUTED_LINE.match(line.strip())
        if found:
            counts.append(found.group("count"))
    if status is None:
        return NOT_RUN, f"it did not finish in {seconds:g} seconds"
    if status in CANNOT_START and not counts:
        return NOT_RUN, f"it could not start: the shell answered {status}"
    if len(counts) == 1 and not int(counts[0][:9]):
        return NOT_RUN, "it ran no case: it printed `executed 0`"
    if not counts:
        return NOT_RUN, (f"it exited {status} and printed no count of what it ran, and "
                         "`executed <n>` is what shows that it ran anything")
    if status != 0:
        return FAILED, f"it exited {status}"
    if len(counts) != 1:
        return NOT_RUN, ("it printed more than one count of what it ran, and one `executed <n>` is "
                         "what shows that it ran anything")
    return PASSED, f"it ran {counts[0]} and exited 0"


def _forget_smoke(one: config.Block) -> None:
    one["cause"] = None
    one["defects"] = [entry for entry in config.as_blocks(one["defects"])
                      if entry["source"] != SMOKE]


def smoke(run: Run) -> Answer:
    one = run.current()
    if one.get("down"):
        raise CheckError("the target does not answer, so no smoke test is run on it: record its "
                         "`cause`")
    entry = config.as_block(
        config.as_block((_served.stated(run.resolved) or {}).get("smoke")).get(run.target))
    command = config.as_text(entry.get("command") or "")
    names = config.as_texts(entry.get("credentials"))
    absent = [name for name in names if not os.environ.get(name)]
    said: config.Block = {"command": command or None, "output": None}
    environment: config.Block = {}
    served: list[Optional[str]] = []
    if not command:
        said["result"], said["why"] = NOT_RUN, (f"none is stated for the target "
                                                f"(`verify.smoke.{run.target}`)")
    elif absent:
        said["result"], said["why"] = NOT_RUN, (f"the environment holds no value for "
                                                f"{', '.join(absent)}")
        environment = {"is": ENVIRONMENT, "shown": said["why"], "about": SMOKE}
    else:
        root = _served.plan(run.resolved, run.target)["root"]
        served.append(_serves(run))
        try:
            if served[0] not in (None, one["commit"]):
                return _smoked(run, said, environment, served)
            status, output = _launch(command, root, SMOKE_SECONDS)
            said["result"], said["why"] = _judged(status, output, SMOKE_SECONDS)
            said["broke_off"] = said["result"] == NOT_RUN and status != 0
            said["owes_a_cause"] = (said["broke_off"] and status not in CANNOT_START
                                    and "executed 0" not in str(said["why"]))
        except OSError as error:
            output = ""
            said["result"], said["why"] = NOT_RUN, f"it could not start: {error}"
        for name in names:
            output = output.replace(os.environ[name], f"${name}")
        said["output"] = local_checks.tail(output)
        served.append(_serves(run))
        if said["result"] == PASSED and None in served:
            said["result"], said["why"] = NOT_RUN, ("the commit the target served while it ran "
                                                    "could not be read")
    return _smoked(run, said, environment, served)


def _smoked(run: Run, said: config.Block, environment: config.Block,
            served: list[Optional[str]]) -> Answer:
    with checks.alone(run.root, config.as_text(run.kept["run"])):
        run.kept = checks.load(run.root, config.as_text(run.kept["run"]))
        one = run.current()
        _forget_smoke(one)
        one["cause"] = environment or None
        for now in served:
            _other_commit(run, one, now)
        if "result" not in said:
            raise CheckError("the round began again on another commit before the smoke test "
                             "started, so none ran: run `smoke` again")
        one["smoke"] = said
        run.put(one)
    after = ("find out whether what was deployed or the environment failed it, then `cause`"
             if said["result"] == FAILED else
             "find out whether what was deployed, the environment or the test itself stopped it, "
             "then `cause`" if said.get("owes_a_cause") else
             "`cause`, where what was deployed or the environment is shown to have stopped it; then "
             "a reading of each item, and `close-round`" if said.get("broke_off") else
             "a reading of each item, then `close-round`")
    return ANSWERED, _says(run, after, smoke=said)


def _add(one: config.Block, entry: config.Block) -> None:
    def key(each: config.Block) -> tuple[str, str]:
        about = each.get("criterion") if each.get("item") else each.get("what")
        return (batch._key(config.as_text(each.get("item") or "")),
                " ".join(config.as_text(about or "").split()).casefold())

    def same(each: config.Block) -> bool:
        return key(each) == key(entry) and (
            PERSON not in (each["source"], entry["source"])
            or _folded(config.as_text(each["what"])) == _folded(config.as_text(entry["what"])))

    kept = config.as_blocks(one["defects"])
    if not any(same(each) for each in kept):
        one["defects"] = [*kept, entry]


def cause(run: Run, what: str, shown: str) -> Answer:
    one = run.current()
    test = config.as_block(one.get("smoke"))
    came = "failed"
    if one.get("down"):
        about, failure = TARGET_DOWN, config.as_text(one["down"])
    elif test.get("result") == FAILED or test.get("broke_off"):
        about, failure = SMOKE, config.as_text(test["why"])
        came = "did not run" if test.get("broke_off") else came
    else:
        raise CheckError("nothing failed that has a cause to record: the target answers and its "
                         "smoke test did not fail")
    if what not in CAUSES or not shown.strip():
        raise CheckError(f"a cause is one of {', '.join(CAUSES)}, with what shows it")
    if what == THE_TEST and came == "failed":
        raise CheckError("the test itself is the cause only of a smoke test that did not run")
    one["cause"] = {"is": what, "shown": shown, "about": about}
    one["defects"] = [entry for entry in config.as_blocks(one["defects"])
                      if entry["source"] not in (SMOKE, TARGET_DOWN)]
    if what == DEPLOY:
        where = f"the {run.target} target" + (f" at {one['commit']}" if one["commit"] else "")
        _add(one, {"item": None, "criterion": None, "what": f"{about} {came}: {failure}",
                   "seen": f"{where}: {shown}", "source": about})
    run.put(one)
    if what == UNKNOWN:
        return ASK, _says(run, "`cause` again, with the person's answer", question=_question(
            f"On {run.target}, {about} {came}: {failure}. What is known: {shown}. Which one is it?",
            "Cause",
            ("What was deployed", "It is a defect, and it is fixed with the others."),
            ("The environment", "It is no defect. The round is taken again once it is repaired."),
            *([("The test itself", "It is no defect. The test counts as not run until its command "
                                   "is corrected.")] if came != "failed" else [])))
    after = "close-round" if about == TARGET_DOWN else "a reading of each item, then `close-round`"
    return ANSWERED, _says(run, after, cause=one["cause"])


def _item_in(one: config.Block, item: str) -> config.Block:
    for entry in config.as_blocks(one["items"]):
        if batch._key(config.as_text(entry["item"])) == batch._key(item):
            return entry
    raise CheckError(f"item {item} is not in this round")


def _named(run: Run, one: config.Block, item: str, by: str) -> str:
    try:
        return config.as_text(_item_in(one, item)["item"])
    except CheckError:
        known = [*config.as_texts(run.kept.get("earlier")),
                 *(two for old in run.rounds for two in _listed(old))]
        for two in known if by == PERSON else []:
            if batch._key(two) == batch._key(item):
                return two
        if by == PERSON and not known and run.tracker.invoke("read_item", item).performed:
            return item
        raise


def _read_record(run: Run, one: config.Block, item: str, record: config.Block) -> config.Block:
    if record.get("target") != run.target or batch._key(config.as_text(
            record.get("item") or "")) != batch._key(item):
        raise CheckError(f"the record is about item {record.get('item')} on "
                         f"{record.get('target')}, and this is item {item} on {run.target}")
    if record.get("commit") != one["commit"]:
        raise CheckError(f"the record was taken on {record.get('commit')} and this round is on "
                         f"{one['commit']}, so it is no reading of this round")
    failed: list[config.Value] = []
    passed: list[config.Value] = []
    later: list[config.Value] = []
    unanswered: list[config.Value] = []
    for row in config.as_blocks(record.get("criteria")):
        named = config.as_text(row.get("text") or row.get("criterion"))
        if row.get("bucket") in verify.JUDGED:
            if row.get("verdict") not in (PASS, FAIL):
                raise CheckError(f"the record states no verdict for {named!r}, and a round needs "
                                 "`pass` or `fail` on each criterion that was read")
            if row["verdict"] == FAIL:
                failed.append({"criterion": named, "reading": row.get("reading")})
            else:
                passed.append(named)
        elif row.get("bucket") == "later_target":
            later.append(named)
        else:
            unanswered.append(f"{named} (to be supplied by {row.get('owner')})")
    if not (failed or passed or later or unanswered):
        raise CheckError("the record holds no criterion: state `--no-criteria` where the item has "
                         "none")
    unread = [config.as_text(two["text"]) for two in config.as_blocks(record.get("unread"))]
    known = {config.as_text(row.get("criterion")) for row in config.as_blocks(record["criteria"])}
    unread += [text for text in config.as_texts(record.get("holding"))
               if text not in known and not any(two in text for two in unread)]
    return {"failed": failed, "passed": passed, "later": later, "unanswered": unanswered,
            "unread": [*unread], "commit": one["commit"]}


def reading(run: Run, item: str, record: Optional[config.Block] = None, unread: str = "",
            no_criteria: bool = False) -> Answer:
    one = run.current()
    entry = _item_in(one, item)
    if (record is not None) + bool(unread.strip()) + no_criteria != 1:
        raise CheckError("a reading is one of a record, why the item is unread, or that it states "
                         "no criteria")
    said: config.Block
    if record is not None:
        said = _read_record(run, one, item, record)
    elif no_criteria:
        said = {"no_criteria": True}
    else:
        said = {"unread_item": unread}
    one["defects"] = [each for each in config.as_blocks(one["defects"])
                      if each["source"] != f"item {entry['item']}"]
    for failed in config.as_blocks(said.get("failed")):
        _add(one, {"item": entry["item"], "criterion": failed["criterion"],
                   "what": f"{failed['criterion']}: {failed['reading']}",
                   "seen": f"the {run.target} target at {one['commit']}",
                   "source": f"item {entry['item']}"})
    for line in config.as_texts((record or {}).get("residue")):
        _add(one, {"item": None, "criterion": None, "what": line,
                   "seen": f"the {run.target} target at {one['commit']}",
                   "source": f"item {entry['item']}"})
    one["items"] = [{**each, "reading": said} if each is entry else each
                    for each in config.as_blocks(one["items"])]
    lifted = _lift(run, config.as_text(entry["item"]), said)
    run.put(one)
    left = [config.as_text(each["item"]) for each in config.as_blocks(one["items"])
            if not each["reading"]]
    return ANSWERED, _says(run, f"a reading of {', '.join(left)}" if left else "close-round",
                           item=entry["item"], reading=said, holds_lifted=[*lifted])


def _lift(run: Run, item: str, said: config.Block) -> list[str]:
    passed = {_folded(one) for one in config.as_texts(said.get("passed"))}
    if not passed:
        return []
    comments = run.tracker.invoke("read_comments", item)
    if not comments.performed:
        return []
    waiting = parse_held(_members(_mapping(comments.result).get("comments")),
                         _identity(run.tracker))["unread"]
    lifted: list[str] = []
    for hold in waiting:
        if hold["target"] == run.target and _folded(hold["criterion"]) in passed:
            code, printed = _quiet(run, item, hold["id"], PASS,
                                   f"read as passing on {run.target} at {said['commit']}")
            if code not in (0, 4):
                raise CheckError(f"the hold {hold['id']} on item {item} was not lifted: {printed}")
            lifted.append(hold["id"])
    return lifted


def _folded(text: str) -> str:
    return " ".join(text.split()).casefold()


def _quiet(run: Run, item: str, hold: str, verdict: str, text: str) -> tuple[int, str]:
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        code = held.reading(run.tracker, item, hold, verdict, text, "the check of a deploy")
    return code, _detail(said.getvalue())


def _detail(printed: str) -> str:
    try:
        loaded: object = json.loads(printed)
        return config.as_text(config.as_block(config.as_value(loaded)).get("detail") or printed)
    except ValueError:
        return printed


def defect(run: Run, what: str, seen: str, item: str = "", criterion: str = "",
           by: str = THE_PASS) -> Answer:
    between = by == PERSON and (not run.rounds or bool(run.last().get("result")))
    one: config.Block = run.current() if not between else {
        **(run.last() if run.rounds else _begun(None)),
        "defects": [*config.as_blocks(run.kept.get("reported") or [])]}
    if not what.strip() or not seen.strip():
        raise CheckError("a defect states what failed and where it was seen")
    if criterion and not item:
        raise CheckError("a criterion is an item's own, so `--criterion` is given with `--item`")
    named = _named(run, one, item, by) if item else None
    _add(one, {"item": named, "criterion": criterion or (what if named else None), "what": what,
               "seen": seen, "source": by})
    if between:
        before = config.as_blocks(run.kept.get("reported") or [])
        run.kept["reported"] = one["defects"]
        run.save()
        _reported(run, [two for two in config.as_blocks(one["defects"]) if two not in before])
        return ANSWERED, _says(run, _after_open(run), kept_for_the_next_round=one["defects"])
    run.put(one)
    return ANSWERED, _says(run, "the round goes on", defects=one["defects"])


def _reported(run: Run, found: list[config.Block]) -> None:
    if not run.umbrella or not found:
        return
    lines = [f"- {_line(two['what'])} (seen: {_line(two['seen'])}"
             + (f"; item {two['item']}, criterion: {_line(two['criterion'])})"
                if two.get("item") else ")") for two in found]
    there = config.as_texts(run.kept.get("on_the_umbrella") or [])
    new = [line for line in _once(lines) if line not in there]
    if new:
        _comment(run, run.umbrella, "\n".join([
            f"Found on `{run.target}`, and a defect of this item:", "", *new]))
        run.kept["on_the_umbrella"] = [*there, *new]
        run.save()


def _line(text: config.Value) -> str:
    return " ".join(config.as_text(text or "").split())


def _unfinished(one: config.Block) -> list[str]:
    left = [] if one.get("down") else [
        f"item {entry['item']} has no reading" for entry in config.as_blocks(one["items"])
        if not entry["reading"]]
    test = config.as_block(one.get("smoke"))
    if not one.get("down") and not test:
        left.append("the smoke test was not run")
    found = config.as_block(one.get("cause"))
    owed = one.get("down") or test.get("result") == FAILED or (
        test.get("owes_a_cause") or found.get("is") == UNKNOWN)
    if owed and found.get("is") not in (DEPLOY, ENVIRONMENT, THE_TEST):
        left.append("why it failed is not recorded, and the person has not said")
    return left


def _not_read(one: config.Block) -> list[str]:
    said = config.as_texts(one.get("unlisted"))
    test = config.as_block(one.get("smoke"))
    if one.get("down"):
        shown = config.as_block(one.get("cause")).get("shown")
        said.append(f"the whole target: {one['down']}" + (f" ({shown})" if shown else ""))
    elif test.get("result") != PASSED and config.as_block(one.get("cause")).get("is") != DEPLOY:
        shown = config.as_block(one.get("cause")).get("shown")
        said.append(f"the smoke test, {test.get('result')}: {test.get('why')}"
                    + (f" ({shown})" if shown and shown != test.get("why") else ""))
    for entry in config.as_blocks(one["items"]):
        got = config.as_block(entry.get("reading"))
        named = f"item {entry['item']}"
        if got.get("no_criteria"):
            said.append(f"{named} states no criteria")
        if got.get("unread_item"):
            said.append(f"{named} is unread: {got['unread_item']}")
        said += [f"{named}, a criterion nobody can answer: {two}"
                 for two in config.as_texts(got.get("unanswered"))]
        said += [f"{named}, a criterion with no reading: {two}"
                 for two in config.as_texts(got.get("unread"))]
    return said


def _waits(run: Run, one: config.Block) -> list[config.Value]:
    return [{"item": entry["item"], "title": entry.get("title"), "status": entry.get("role"),
             "umbrella": entry["item"] == run.umbrella, "reading": entry.get("reading")}
            for entry in config.as_blocks(one["items"]) if not entry.get("accepted")]


def _accepted_failing(one: config.Block) -> list[config.Value]:
    failing = {entry.get("item") for entry in config.as_blocks(one["defects"])}
    return [{"item": entry["item"], "title": entry.get("title")}
            for entry in config.as_blocks(one["items"])
            if entry.get("accepted") and entry["item"] in failing]


def _comment(run: Run, item: str, body: str) -> None:
    outcome = run.tracker.invoke("comment", item, body)
    if not outcome.performed:
        raise CheckError(f"item {item} was not written on: {outcome.detail}. Read its comments "
                         "before writing again")


def close_round(run: Run) -> Answer:
    one = run.current()
    left = _unfinished(one)
    if left:
        raise CheckError("the round cannot close: " + "; ".join(left))
    now = None
    if not one.get("down"):
        now, _why = _now_served(run)
        if now is None:
            one["down"] = "it answered when the round began and does not now"
            one["cause"] = None
            run.put(one)
            raise CheckError("the target no longer answers, so the round cannot close: record its "
                             "`cause`")
    not_read = _not_read(one)
    cause_is = config.as_block(one.get("cause")).get("is")
    if cause_is == ENVIRONMENT:
        result = ENVIRONMENT
    elif not one.get("down") and now != one["commit"]:
        result = MOVED
        not_read = [f"the target served {one['commit']} when the round began and serves {now} "
                    "now, so its readings are of two commits"]
    elif one["defects"]:
        result = DEFECTS
    else:
        result = INCOMPLETE if not_read else CLEAN
    later = [f"item {entry['item']}: {two}" for entry in config.as_blocks(one["items"])
             for two in config.as_texts(config.as_block(entry.get("reading")).get("later"))]
    if result == CLEAN and run.umbrella:
        _comment(run, run.umbrella, checks.render_end(run.target, CLEAN,
                                                      f"no defect found at {one['commit']}"))
    one["result"], one["not_read"] = result, [*not_read]
    if result == DEFECTS:
        run.kept["count"] = run.count + 1
    if result == CLEAN:
        run.kept["ended"] = {"result": CLEAN, "why": f"no defect found at {one['commit']}"}
    run.put(one)
    after = {CLEAN: "the run ended: the person accepts the items, and the skill accepts none",
             DEFECTS: _after_defects(run),
             INCOMPLETE: "name what was not read, supply it, then `items` for the round again",
             ENVIRONMENT: "name what is missing, repair it, then `items` for the round again",
             MOVED: "`items`, for the same round on the commit served now"}[result]
    return ANSWERED, _says(run, after, result=result, commit=one["commit"],
                           defects=one["defects"] if result == DEFECTS else [],
                           not_read=[*not_read], left_out=one.get("left_out") or [],
                           held_for_a_later_target=[*later],
                           waits_for_the_person=_waits(run, one),
                           accepted_and_failing=_accepted_failing(one))


# --- the umbrella item -------------------------------------------------------


def _closed_with_defects(run: Run) -> config.Block:
    last = run.last()
    if last.get("result") != DEFECTS:
        raise CheckError("every defect of a round is collected before its fix starts, and no "
                         "round is closed with one: run `close-round` first"
                         if not last.get("result") else
                         f"the last round closed as {last['result']}, so there is nothing to fix")
    return last


def entries(run: Run) -> Answer:
    one = _closed_with_defects(run)
    before = [(two.get("item"), two.get("criterion") or two["what"]) for old in run.rounds[:-1]
              if old.get("result") == DEFECTS for two in config.as_blocks(old["defects"])]
    listed: list[config.Value] = []
    for each in config.as_blocks(one["defects"]):
        belongs = (f"item {each['item']}, criterion: {each['criterion']}" if each.get("item")
                   else "no deployed item")
        listed.append({
            "what_failed": each["what"], "where": each["seen"], "belongs_to": belongs,
            "found_by": each["source"],
            "again": each.get("item") == run.umbrella != "" or (
                each.get("item"), each.get("criterion") or each["what"]) in before,
            "criteria": [f"The cause is removed in the code: {each['what']}",
                         f"On {run.target}, at a commit that holds the fix, this is read as "
                         f"passing: {each.get('criterion') or each['what']}"]})
    after = ("tell" if run.umbrella else
             f"file one item under this title with `port.py --invoke create_item {checks.FLAG} "
             f"{run.kept['run']}`, then `tell`")
    return ANSWERED, _says(run, after, title=checks.title_for(run.target), entries=listed)


def tell(run: Run) -> Answer:
    one = _closed_with_defects(run)
    number = len(run.rounds)
    if not run.umbrella:
        raise CheckError("the run has no umbrella item yet, so no item can name it")
    if number in _told(run):
        return ANSWERED, _says(run, _after_defects(run), told=[])
    told: list[config.Value] = []
    done = {config.as_text(two) for two in config.as_list(one.get("written") or [])}
    for item in _once([config.as_text(each["item"]) for each in config.as_blocks(
            one["defects"]) if each.get("item")]):
        entry = (_item_in(one, item) if item in _listed(one)
                 else _entry(run.tracker, item, "reported by the person"))
        failed = _once([config.as_text(each["criterion"])
                        for each in config.as_blocks(one["defects"]) if each.get("item") == item])
        unheld = ""
        if item not in done:
            if not entry["accepted"] and item != run.umbrella:
                unheld = _hold(run, item, failed, config.as_text(one["commit"] or ""))
            if item != run.umbrella:
                _comment(run, item, _notice(run, one, failed, bool(entry["accepted"])))
            done.add(item)
            one["written"] = [*sorted(done)]
            run.put(one)
        told.append({"item": item, "accepted": entry["accepted"], "not_held": unheld or None})
    _comment(run, run.umbrella, checks.render_round(run.target, run.count, one))
    _reported(run, config.as_blocks(run.kept.get("reported") or []))
    run.kept["told"] = [*_told(run), number]
    run.save()
    return ANSWERED, _says(run, _after_defects(run), told=told)


def _at(commit: config.Value) -> str:
    return f" at {commit}" if commit else ""


def _notice(run: Run, one: config.Block, failed: list[str], accepted: bool) -> str:
    stands = ("The person accepted this item before, and whether that still stands is theirs to "
              "say."
              if accepted else "The item stays unaccepted until each is read as passing there.")
    return "\n".join([f"Read as failing on `{run.target}`{_at(one['commit'])}, and being fixed in "
                      f"item {run.umbrella}:", "", *(f"- {two}" for two in failed), "", stands])


def _hold(run: Run, item: str, failed: list[str], commit: str) -> str:
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        code = held.hold(run.tracker, run.resolved, item, failed, [run.target] * len(failed))
    if code == 2:
        return _detail(said.getvalue())
    if code == 1:
        raise CheckError(f"item {item} was not held: {_detail(said.getvalue())}")
    wanted = {_folded(one) for one in failed}
    for hold in parse_held(_comments(run.tracker, item), _identity(run.tracker))["held"]:
        if hold["target"] == run.target and _folded(hold["criterion"]) in wanted:
            code, printed = _quiet(run, item, hold["id"], FAIL,
                                   f"read as failing on {run.target}{_at(commit)}, and being fixed "
                                   f"in item {run.umbrella}")
            if code not in (0, 4):
                raise CheckError(f"item {item} was not held as failing: {printed}")
    return ""


def limit(run: Run, allow: Optional[int] = None) -> Answer:
    one = _closed_with_defects(run)
    if not run.at_limit() or one.get("fix"):
        return ANSWERED, _says(run, _after_defects(run), at_limit=False)
    if allow is not None:
        if allow < 1:
            raise CheckError("the person allows one more round at least, or the run is `stopped`")
        if run.umbrella:
            _comment(run, run.umbrella, checks.render_limit(run.target, run.count + allow))
        run.kept["allowed"] = run.count + allow
        run.save()
        return ANSWERED, _says(run, _after_defects(run), at_limit=False)
    left = [config.as_text(each["what"]) for each in _left(run)]
    tried = _tried(run)
    return ASK, _says(run, "`limit --allow` with the rounds the person allows, or `stopped`",
                      at_limit=True, left=[*left], tried=[*tried], question=_question(
        f"{run.count} rounds were taken on {run.target}, and these defects are left: "
        f"{'; '.join(left)}. What each round tried: {'; '.join(tried) or 'nothing yet'}. "
        "How does this go on?", "Rounds: go?",
        ("One more round", "The defects are fixed again, deployed and checked once more."),
        ("Three more rounds", "The same, up to three times."),
        ("Stop here", "Nothing more is fixed or deployed. The defects are listed on the item.")))


def _found(one: config.Block) -> list[config.Block]:
    away = ENVIRONMENT in (one.get("result"), config.as_block(one.get("cause")).get("is"))
    return [two for two in config.as_blocks(one.get("defects") or [])
            if not away or two["source"] == PERSON]


def _left(run: Run) -> list[config.Block]:
    last = run.rounds[-1] if run.rounds else {}
    return [*_found(last),
            *config.as_blocks(run.kept.get("reported") or [])]


def _tried(run: Run) -> list[str]:
    known = [*config.as_blocks(run.kept.get("tried") or [])]
    for old in run.rounds:
        made = config.as_block(old.get("fix"))
        if made:
            known.append(made)
    return [f"round {one['round']}: {one['tried']}" for one in known]


# --- the fix and the redeploy ------------------------------------------------


def fix(run: Run, commit: str, tried: str) -> Answer:
    one = _closed_with_defects(run)
    if len(run.rounds) not in _told(run):
        raise CheckError("the round is not written on its items yet: run `tell` first")
    if one.get("fix"):
        raise CheckError("this round's fix is recorded, and one redeploy carries it")
    if run.at_limit():
        raise CheckError("the rounds allowed are used and defects are left, so the person is asked "
                         "before another fix: run `limit`")
    if not COMMIT.fullmatch(commit) or not tried.strip():
        raise CheckError("a fix states the commit its merge made, in hexadecimal, and what it "
                         "tried")
    _comment(run, run.umbrella, checks.render_fix(run.target, run.count, commit, tried))
    one["fix"] = {"round": run.count, "commit": commit, "tried": tried}
    run.put(one)
    return ANSWERED, _says(run, "redeploy", fix=one["fix"])


def _fixed(run: Run) -> config.Block:
    one = _closed_with_defects(run)
    if not one.get("fix"):
        raise CheckError("no merged fix is recorded for this round, so nothing is deployed")
    return one


def _holds(run: Run, commit: str) -> tuple[Optional[bool], str]:
    now, _why = _now_served(run)
    if now is None:
        return None, f"what {run.target} serves could not be read"
    root = _served.plan(run.resolved, run.target)["root"]
    done = subprocess.run(["git", "-C", root, "merge-base", "--is-ancestor", commit, now],
                          capture_output=True, text=True, check=False)
    if done.returncode in (0, 1):
        return done.returncode == 0, f"{run.target} serves {now}"
    return None, (f"{run.target} serves {now}, and git could not compare it with {commit}: "
                  f"{done.stderr.strip() or 'it said nothing'}")


def _undeployed(run: Run) -> list[config.Value]:
    left: list[config.Value] = []
    for made in [*config.as_blocks(run.kept.get("tried") or []),
                 *(config.as_block(old.get("fix")) for old in run.rounds)]:
        if not made:
            continue
        on, why = _holds(run, config.as_text(made["commit"]))
        if on is not True:
            left.append({**made, "known": on is False, "why": why})
    return left


def _short(run: Run, role: str, excludes: config.Block) -> list[config.Value]:
    read: list[config.Value] = []
    for each in config.as_blocks(run.last()["items"]) + (
            [{"item": run.umbrella}] if run.umbrella else []):
        item = config.as_text(each["item"])
        answer = run.tracker.invoke("read_item", item)
        read.append(config.as_value(answer.result) if answer.performed else {"number": item})
    placed = run.tracker.short_of(role, read, excludes or None)
    said: dict[str, config.Value] = {}
    for key, why in (("short", "is not there yet"), ("unanswered", "its status could not be read")):
        for two in config.as_blocks(placed.get(key)):
            said.setdefault(str(two.get("item")), {
                "item": str(two.get("item")), "title": two.get("title"), "why": why})
    return list(said.values())


def redeploy(run: Run) -> Answer:
    one = _fixed(run)
    entry = next(two for two in config.as_blocks(run.resolved.get("deploy"))
                 if two.get("name") == run.target)
    role = config.as_text(entry.get("requires_role") or "none")
    short = [] if role == "none" else _short(
        run, role, config.as_block(entry.get(config.EXCLUDES)))
    if short:
        return _stop(run, f"the target takes only items in the `{role}` status, and "
                     f"{len(short)} of them are not in it", short=short)
    live = entry.get("not_live") is not True
    return ANSWERED, _says(
        run, "enter the deploying role for this target, then `redeployed`", fix=one["fix"],
        live=live, asks=live, go=(
            "the deploying role asks the person now: a go given for an earlier round does not "
            "cover this deploy, and without one nothing is deployed and the run is `stopped`"
            if live else "the target is not live, so the deploying role asks for no go"))


def redeployed(run: Run) -> Answer:
    one = _fixed(run)
    made = config.as_block(one["fix"])
    on, why = _holds(run, config.as_text(made["commit"]))
    if on is None:
        raise Unread(f"whether the fix {made['commit']} is on the target is not established: {why}")
    if not on:
        raise CheckError(f"this is no redeploy: {why}, which does not hold the fix "
                         f"{made['commit']}. Nothing is read on it")
    one["redeployed"] = why
    run.put(one)
    return ANSWERED, _says(run, "items", redeployed=why)


def _stop(run: Run, why: str, **more: config.Value) -> Answer:
    if run.umbrella:
        if run.rounds and len(run.rounds) not in _told(run):
            _reported(run, _found(run.last()))
        _reported(run, config.as_blocks(run.kept.get("reported") or []))
        _comment(run, run.umbrella, checks.render_end(run.target, STOPPED, why))
    run.kept["ended"] = {"result": STOPPED, "why": why}
    run.save()
    return HALTED, _says(run, "the run stopped: a person starts the skill again to go on",
                         stopped=why, defects_left=[*_left(run)],
                         fixes_not_on_the_target=_undeployed(run), **more)


def stopped(run: Run, why: str) -> Answer:
    if not why.strip():
        raise CheckError("a stopped run states why")
    return _stop(run, why)


def state(run: Run) -> Answer:
    after = _after_open(run) if checks.is_open(run.kept) else "the run ended"
    last = run.rounds[-1] if run.rounds else None
    return ANSWERED, _says(run, after, ended=run.kept.get("ended"), last_round=last,
                           waits_for_the_person=_waits(run, last) if last else [],
                           tried=[*_tried(run)])


# --- the command line --------------------------------------------------------


class _Arguments(argparse.Namespace):
    root: str = "."
    what: str = ""
    run: str = ""
    target: list[str] = []
    choose: list[str] = []
    grouping_value: Optional[str] = None
    umbrella: str = ""
    cause: str = ""
    shown: str = ""
    item: str = ""
    record: str = ""
    unread: str = ""
    no_criteria: bool = False
    seen: str = ""
    failed: str = ""
    criterion: str = ""
    by: str = THE_PASS
    allow: Optional[int] = None
    commit: str = ""
    tried: str = ""
    why: str = ""


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--root", default=".")
    sub = parser.add_subparsers(dest="what", required=True)
    opening = sub.add_parser("open")
    opening.add_argument("--target", action="append")
    opening.add_argument("--umbrella", default="")
    for name in ("items", "smoke", "close-round", "entries", "tell", "redeploy", "redeployed",
                 "state", "cause", "reading", "defect", "limit", "fix", "stopped"):
        one = sub.add_parser(name)
        one.add_argument("--run", required=True)
        if name == "items":
            one.add_argument("--choose", action="append", metavar="NAME=VALUE")
            one.add_argument("--grouping-value")
        elif name == "cause":
            one.add_argument("--is", dest="cause", required=True, choices=CAUSES)
            one.add_argument("--shown", required=True)
        elif name == "reading":
            one.add_argument("--item", required=True)
            one.add_argument("--record", default="")
            one.add_argument("--unread", default="")
            one.add_argument("--no-criteria", action="store_true")
        elif name == "defect":
            one.add_argument("--what", dest="failed", required=True)
            one.add_argument("--seen", required=True)
            one.add_argument("--item", default="")
            one.add_argument("--criterion", default="")
            one.add_argument("--by", choices=(PERSON, THE_PASS), default=THE_PASS)
        elif name == "limit":
            one.add_argument("--allow", type=int)
        elif name == "fix":
            one.add_argument("--commit", required=True)
            one.add_argument("--tried", required=True)
        elif name == "stopped":
            one.add_argument("--why", required=True)
    return parser


def _answer(args: _Arguments, resolved: config.Config, tracker: port.Port) -> Answer:
    if args.what == "open":
        return open_run(args.root, resolved, tracker, args.target or [], args.umbrella)
    if args.what in ("smoke", "state"):
        return _step(args, resolved, tracker)
    with checks.alone(args.root, args.run):
        return _step(args, resolved, tracker)


def _step(args: _Arguments, resolved: config.Config, tracker: port.Port) -> Answer:
    run = Run(args.root, resolved, tracker, checks.load(args.root, args.run))
    if args.what == "state":
        return state(run)
    if not checks.is_open(run.kept):
        raise CheckError(f"the run {args.run} ended: a person starts the skill again to go on")
    if args.what == "cause":
        return cause(run, args.cause, args.shown)
    if args.what == "reading":
        record = None
        if args.record:
            with open(args.record, encoding="utf-8") as handle:
                loaded: object = json.load(handle)
                record = config.as_block(config.as_value(loaded))
        return reading(run, args.item, record, args.unread, args.no_criteria)
    if args.what == "defect":
        return defect(run, args.failed, args.seen, args.item, args.criterion, args.by)
    if args.what == "limit":
        return limit(run, args.allow)
    if args.what == "fix":
        return fix(run, args.commit, args.tried)
    if args.what == "stopped":
        return stopped(run, args.why)
    if args.what == "smoke":
        return smoke(run)
    if args.what == "items":
        return items(run, args.choose or [], args.grouping_value)
    return {"close-round": close_round, "entries": entries, "tell": tell,
            "redeploy": redeploy, "redeployed": redeployed}[args.what](run)


def main(argv: Sequence[str], tracker: Optional[port.Port] = None) -> int:
    args = _parser().parse_args(argv, namespace=_Arguments())
    said: config.Block
    try:
        code, said = _answer(args, config.load(args.root), tracker or port.load(args.root))
    except config.ConfigError as error:
        print(str(error), file=sys.stderr)
        return UNREADABLE
    except (CheckError, _served.CannotAnswer, batch.Stop, OSError, ValueError) as error:
        code, said = REFUSED, {"answered": False, "because": str(error)}
    print(json.dumps(said, indent=2, ensure_ascii=False, default=str))
    return code


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
