#!/usr/bin/env python3
"""Run an item's end-to-end scenarios at its commit, before its change is opened.

The rule is `plugins/mjolnir/config/schema.md § 31`, under *The end-to-end
scenarios a change runs before it is opened*, which states it and its reasons.

Usage:
    scenarios.py [--skills-root S] plan --item N [--root R] [--base B]
                                              what is owed, each missing scenario named
    scenarios.py [--skills-root S] run --item N [--root R] [--base B] [--timeout S]
                 [--spends SUITE --scenario FILE_OR_ID... [--radius TEXT]]
                 [--refused SUITE] [--go TEXT [--scenario FILE_OR_ID... --radius TEXT]]
                                              run what has no result at this commit
    scenarios.py [--skills-root S] read --item N [--root R] [--base B] [--scenario FILE_OR_ID...]
                                              the kept results at this commit; starts nothing.
                                              With `--scenario`, of those alone, and the last line
                                              is `executed N`, the number of them that passed
    scenarios.py [--skills-root S] path --item N [--root R]

Exit status: 0 every owed scenario passed at this commit, 1 a planned or a smoke
scenario is missing from the commit, or one failed or executed nothing (for
`read`: one has no pass at this commit), 2 the configuration, the tree, the record or the
host could not be read, or a host run has no result yet, 3 nothing is owed,
4 the local ones passed and a host run waits for the push, 5 the person is
asked, the question printed, 6 a stop for the printed reason, 7 the branch
conflicts with its base, so a suite was ended or not begun and has no result.
Where several hold, the first of 7, 2, 1, 6, 5, 4 is given. Only on 0 and 3 is a change opened.
"""

from __future__ import annotations

import argparse
import contextlib
import fnmatch
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from typing import Callable

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import check_e2e_register as register  # noqa: E402
import _base_conflict as base_conflict  # noqa: E402
import _branch_names as branch_names  # noqa: E402
import _git_refs as git_refs  # noqa: E402
import _undisturbed as undisturbed  # noqa: E402
import config as reader  # noqa: E402
import executed  # noqa: E402
import globs  # noqa: E402
import holder  # noqa: E402
import host_checks  # noqa: E402
import _record_store as record_store  # noqa: E402
import local_checks  # noqa: E402
import needs  # noqa: E402
import performance  # noqa: E402
import _test_results as test_results  # noqa: E402
import radius  # noqa: E402
import test_plan  # noqa: E402
import throttle  # noqa: E402
import ties  # noqa: E402

CITATION = "§ 31"
REMOTE = "origin"
SECONDS = 3600.0
PACE = 30.0
APPEARS_WITHIN = 600.0
FAILED_READS = 5
PASSED, FAILED, UNREAD, NOTHING, PUSH, ASK, STOP, ENDED = 0, 1, 2, 3, 4, 5, 6, 7
RANKED = (ENDED, UNREAD, FAILED, STOP, ASK, PUSH, PASSED)
MONEY = "money"
BY_HAND_WORDS = "started by hand"
CHANGE_EVENTS = ("pull_request", "pull_request_target")
SMALL, MEDIUM, LARGE = range(len(radius.RADII))
REASONS_SHOWN = 3
NAMES_SHOWN = 10
BEYOND = "beyond"
DECLINED = "not run, declined by the person"
REST = "the rest of "
NO_COVERAGE = "the project does not record which code each scenario covers"


class Unread(Exception):
    pass


class ReadFailed(Unread):
    def __init__(self, why: str, wait: float) -> None:
        super().__init__(why)
        self.wait = wait


class Halt(Exception):
    def __init__(self, exit_status: int, why: str) -> None:
        super().__init__(why)
        self.exit_status = exit_status
        self.why = why


class Declined(Exception):
    pass


@dataclass
class Clock:
    now: Callable[[], float] = time.monotonic
    pause: Callable[[float], None] = time.sleep


@dataclass
class Asked:
    spends: str | None = None
    scenarios: tuple[str, ...] = ()
    refused: str | None = None
    go: str | None = None
    timeout: float = SECONDS
    carried_by: str | None = None
    radius: str | None = None


@dataclass
class Pass:
    resolved: reader.Config
    root: str
    item: str
    base: str | None
    host: performance.HostRead
    asked: Asked = field(default_factory=Asked)
    clock: Clock = field(default_factory=Clock)
    bound: reader.Block | None = None
    added: tuple[str, ...] = ()
    radius_text: str | None = None
    started_by_hand: tuple[str, ...] = ()
    declined: tuple[str, ...] = ()

    def path(self) -> str:
        return ties.scenario_path(self.resolved, self.root, self.item)

    def record(self) -> reader.Block:
        return ties.load_scenarios(self.path(), self.item)

    def now(self) -> reader.Block:
        if self.bound is not None:
            return self.bound
        return record_store.binding(self.root, record_store.config_digest(self.resolved))


def _git(root: str, *args: str) -> str:
    done = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True, check=False)
    if done.returncode != 0:
        raise Unread(f"`git {' '.join(args)}` failed in {root}: "
                     f"{done.stderr.strip() or done.returncode}")
    return done.stdout.strip()


def _branch(root: str) -> str:
    return _git(root, "rev-parse", "--abbrev-ref", "HEAD")


def _on_another_branch(this: Pass) -> bool:
    branch = _branch(this.root)
    return bool(holder.item_of(branch)) and not branch_names.ref_is_for_item(
        branch, this.asked.carried_by or this.item)


def _file(scenario: str) -> str:
    return register.node_id(scenario)[0]


def _covered(this: Pass) -> tuple[list[str], list[str], str | None]:
    facet = register.from_config(this.resolved)
    if not isinstance(facet, dict) or facet.get("carrier") != "file" or not facet.get("covers"):
        return [], [], f"{NO_COVERAGE}, so only the planned scenarios are owed"
    try:
        start = None if this.base is None else register.merge_base(this.root, this.base)
        reach = register.reaches(register.read_subject(
            this.root, facet, start,
            None if this.bound is None else reader.as_text(this.bound.get("head"))))
    except register.Unreadable as error:
        raise Unread(f"which scenarios this change reaches could not be read: {error}") from error
    if reach is None:
        return [], [], NO_COVERAGE
    return sorted(reach.reached), sorted(reach.unreached), None


def _tied(this: Pass) -> list[str]:
    record = ties.load(ties.path_for(this.resolved, this.root, this.item), this.item)
    tracked = ties._tracked(this.root)
    found: list[str] = []
    for entry in reader.as_blocks(record.get("criteria")):
        for test in reader.as_texts(entry.get("tests")):
            try:
                if ties.holder(this.resolved, this.root, test, tracked).get("tier") \
                        == reader.END_TO_END_TIER:
                    found.append(test)
            except ties.TieError:
                continue
    return found


def _once(scenarios: list[str]) -> list[str]:
    whole = {one for one in scenarios if _file(one) == one}
    return sorted({one for one in scenarios if one in whole or _file(one) not in whole})


def _suite_of(scenario: str, suites: list[reader.Block]) -> reader.Block:
    holding = [one for one in suites if fnmatch.fnmatch(
        _file(scenario), reader.as_text(reader.as_block(one.get("named")).get("cases")))]
    if len(holding) == 1:
        return holding[0]
    if len(suites) == 1:
        return suites[0]
    raise Halt(STOP, f"`{scenario}` is in {len(holding)} of the {len(suites)} end-to-end suites by "
               "their `named.cases`, so which one runs it is undecided. State `named.cases` on each "
               "suite so that exactly one holds it")


def _reads_radius(this: Pass) -> bool:
    return this.resolved.get(reader.RADIUS_MODE) == reader.RADIUS_READ


def _item_dir(this: Pass) -> str:
    return os.path.join(record_store.record_store(this.resolved, this.root), test_plan.SUBDIR,
                        record_store.repository_key(this.root), this.item)


def _against(this: Pass, run: radius.Runner) -> tuple[str, str]:
    name = this.base
    if name is None:
        try:
            name = git_refs.base_branch(this.root, REMOTE, _branch(this.root))[0]
        except git_refs.ClaimError as error:
            return "", f"the branch this change is against: {error}"
    for ref in (f"{REMOTE}/{name}", name):
        if radius.listed(run, ["rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"]):
            return ref, ""
    return "", f"the branch this change is against: `{name}` is not in this clone"


def _radius_at(this: Pass, head: str) -> tuple[list[radius.Reading], radius.Reading, bool]:
    try:
        kept = radius.kept_readings(_item_dir(this))
    except ValueError as error:
        raise Unread(str(error)) from error
    here = next((one for one in reversed(kept) if one["at"] == "diff" and one["head"] == head
                 and not one["unread"]), None)
    if here is not None:
        return kept, here, False
    run = radius.git_runner(this.root)
    base, unread = _against(this, run)
    signals = (radius.signals_of(run, this.resolved, [], [], head, None, [unread]) if unread
               else radius.read_at(run, this.resolved, "diff", "", base, head))
    read_as, because = radius.radius_of(signals, radius.thresholds_of(this.resolved))
    taken: radius.Reading = {"at": "diff", "radius": read_as, "because": because,
                             "files": signals["files"], "unread": signals["unread"], "head": head}
    return [*kept, taken], taken, True


def _keep_the_radius(this: Pass) -> None:
    if not _reads_radius(this) or this.resolved.end_to_end()["carried"] is not True:
        return
    if _on_another_branch(this):
        return
    readings, taken, fresh = _radius_at(this, record_store.head(this.root))
    if not fresh or taken in readings[:-1]:
        return
    try:
        holder.guard_write(this.root, this.item, "`scenarios.py run`")
        radius.keep_reading(_item_dir(this), taken)
    except holder.HolderError as error:
        raise Unread(str(error)) from error


def _register_path(this: Pass) -> str:
    return reader.as_text(reader.as_block(this.resolved.get("e2e_register")).get("register"))


def _stated_in(root: str, head: str, path: str) -> set[str] | None:
    if not path.endswith(".py"):
        return None
    text = register.text_at(root, head, path)
    return None if text is None else register.scenarios_in(text)


def _listed(this: Pass, head: str, suite: reader.Block, alone: bool) -> list[str]:
    cases = reader.as_block(suite.get("named")).get("cases")
    if isinstance(cases, str):
        files = sorted(one for one in register.tracked_at(this.root, head)
                       if fnmatch.fnmatch(one, cases) and one != _register_path(this))
    else:
        stated = test_plan.suite_of(this.resolved)
        if not alone or not test_plan.patterned(stated):
            raise Halt(STOP, f"which scenarios the suite `{suite['name']}` holds cannot be listed. "
                       "State `named.cases` on it, the glob its case files match")
        files = test_plan.suite_files(this.root, head, stated)
    return [one for one in files if _stated_in(this.root, head, one) != set()]


def _beyond(small: list[str], more: list[str]) -> list[str]:
    return [one for one in _once(more) if one not in small and _file(one) not in small]


def _declined(this: Pass, head: str, added: list[str]) -> list[str]:
    refused = {scenario: reader.as_text(one.get("suite"))
               for one in reader.as_blocks(this.record().get("refused")) if one.get("head") == head
               for scenario in reader.as_texts(one.get(BEYOND))}
    found = [one for one in added if one in refused and one not in this.started_by_hand]
    ran = _standing(this, found) if found else {}
    return [one for one in found if one not in ran and not (
        one in this.asked.scenarios
        and (this.asked.spends == refused[one] or _go_names(this, refused[one])))]


def _is_there(this: Pass, head: str, scenario: str, held: set[str]) -> bool:
    path, name = register.node_id(scenario)
    if path not in held:
        return False
    stated = None if name is None else _stated_in(this.root, head, path)
    return stated is None or name in stated


def _left_out(this: Pass, head: str, every: list[str], named: list[str]) -> list[str]:
    out: list[str] = []
    for path in every:
        if path in named:
            continue
        inside = {register.node_id(one)[1] or "" for one in named if _file(one) == path}
        stated = _stated_in(this.root, head, path)
        if stated is not None:
            out.extend(f"{path}::{one}" for one in sorted(stated - inside))
        else:
            out.append(f"{REST}{path}" if inside else path)
    return out


def _count(names: list[str]) -> str:
    single = sum(1 for one in names if register.NODE_SEPARATOR in one)
    whole = len(names) - single
    said = [f"{single} scenario{'' if single == 1 else 's'}"] if single or not whole else []
    if whole:
        said.append(f"{whole} file{'' if whole == 1 else 's'} whose scenarios cannot be counted")
    return " and ".join(said)


def _shortened(names: list[str]) -> str:
    more = len(names) - NAMES_SHOWN
    return ", ".join(names[:NAMES_SHOWN]) + (f" and {more} more" if more > 0 else "")


def not_run(left: list[str], reason: str, declined: list[str]) -> list[str]:
    said = [f"Not run: {_count(left)}, since {reason}: {_shortened(left)}."] if left else []
    if declined:
        said.append(f"Not run, declined by the person: {', '.join(declined)}.")
    return said


def _quoted(names: list[str]) -> str:
    return ", ".join(f"`{one}`" for one in names)


def _by_radius(this: Pass, head: str, small: list[str], unreached: list[str],
               unrecorded: bool) -> tuple[list[str], reader.Block, str]:
    readings, here, _fresh = _radius_at(this, head)
    standing = radius.standing(readings)
    suites = reader.as_blocks(this.resolved.end_to_end()["suites"])
    uncounted = [globs.glob(one)
                 for one in reader.as_texts(this.resolved.get(reader.RADIUS_UNCOUNTED))]
    smoke = [one for suite in suites for one in reader.as_texts(suite[reader.SMOKE_SCENARIOS])]
    row = radius.RADII.index(standing["radius"])
    own = {_register_path(this), *(_file(one) for one in small),
           *(_file(one) for one in smoke if row >= MEDIUM)}
    uncovered = [path for path in (here["files"] if unrecorded else unreached)
                 if path not in own and not any(one.fullmatch(path) for one in uncounted)]
    widened = [] if row == LARGE else uncovered
    if widened:
        row = min(row + 1, LARGE)
        if row == MEDIUM and not _beyond(small, smoke):
            row = LARGE
    every: list[str] = []
    unlisted: list[str] = []
    stop = ""
    for suite in suites:
        try:
            every += _listed(this, head, suite, len(suites) == 1)
        except Halt as halted:
            unlisted.append(reader.as_text(suite["name"]))
            stop = stop or halted.why
    every = _once(every)
    added = _beyond(small, {SMALL: [], MEDIUM: smoke, LARGE: [*every, *smoke]}[row])
    declined = _declined(this, head, added)
    owed_now = _once([*small, *(one for one in added if one not in declined)])
    left = _left_out(this, head, every, [*owed_now, *declined])
    bare = [reader.as_text(one["name"]) for one in suites if not one[reader.SMOKE_SCENARIOS]]
    unread = radius.once([*standing["unread"], *here["unread"]])

    name = radius.RADII[row]
    because = [*standing["because"][:REASONS_SHOWN]]
    if len(standing["because"]) > REASONS_SHOWN:
        because.append(f"{len(standing['because']) - REASONS_SHOWN} more")
    reasons = "; ".join(because)
    text = f"{standing['radius']}, {reasons}"
    said = [f"The change's radius is {standing['radius']}, read at the {standing['at']}: "
            f"{reasons}."]
    if unread:
        said.append(f"Not read, so the change is not taken for a small one: {'; '.join(unread)}.")
        text += f"; not read: {'; '.join(unread[:REASONS_SHOWN])}"
    if widened:
        said.append(f"No scenario is recorded as covering {_quoted(widened)}, so more run: the "
                    f"scenarios of a {name} radius.")
        text += (f"; run as {name}, since no scenario is recorded as covering "
                 f"{', '.join(widened[:REASONS_SHOWN])}")
        if len(widened) > REASONS_SHOWN:
            text += f" and {len(widened) - REASONS_SHOWN} more"
    elif uncovered:
        said.append(f"No scenario is recorded as covering {_quoted(uncovered)}. A large radius "
                    "asks for every scenario already.")
    out: reader.Block = {
        "radius": {"row": name, "read": standing["radius"], "at": standing["at"],
                   "because": [*standing["because"]], "unread": [*unread]},
        "widened_by": [*widened], "added": [*added], "declined": [*declined],
        "smoke_missing": [*bare] if row == MEDIUM else [], "smoke": [*smoke]}
    if row == MEDIUM and bare:
        said.append(f"No smoke set is stated for {_quoted(bare)} "
                    f"(`test_tiers.tiers[].{reader.SMOKE_SCENARIOS}`), so no smoke scenario of it "
                    "ran, and that is not a pass.")
    reason = f"a {name} radius does not ask for {'it' if len(left) == 1 else 'them'}"
    if left:
        out["left_out"] = {"count": len(left), "scenarios": [*left], "reason": reason}
    said += not_run(left, reason, declined)
    if unlisted and row != LARGE:
        said.append(f"How many scenarios of {_quoted(unlisted)} were not run is unknown: the suite "
                    "states no `named.cases` to list them by.")
    out["reply"] = [*said]
    this.added, this.declined = tuple(added), tuple(declined)
    this.radius_text = " ".join(text.replace("`", "").split())
    return owed_now, out, stop if row == LARGE else ""


def owed(this: Pass) -> reader.Block:
    stated = this.resolved.end_to_end()
    nothing: reader.Block = {"item": this.item, "owed": [], "missing": [], "exit": NOTHING}
    if stated["carried"] is not True:
        return {**nothing, "why": "the project states no end-to-end suite, so no scenario is owed"}
    plan = test_plan.kept(this.resolved, this.root, this.item)
    planned = [] if plan is None else test_plan.planned_paths(plan)
    reached, unreached, uncounted = _covered(this)
    out: reader.Block = {"item": this.item, "planned": [*planned], "reached": [*reached],
                         "reaches_no_scenario": [*unreached], "coverage": uncounted}
    every = _once([*planned, *_tied(this), *reached])
    stop, smoke = "", list[str]()
    if _reads_radius(this):
        every, by_radius, stop = _by_radius(this, record_store.head(this.root), every, unreached,
                                            uncounted is not None)
        smoke = [one for one in reader.as_texts(by_radius.pop("smoke")) if one in every]
        out.update(by_radius)
        if uncounted is not None:
            out["coverage"] = NO_COVERAGE
    if not every and not stop:
        why = ("no test plan is kept for the item" if plan is None
               else "the test plan names no end-to-end scenario") + (
                   ", none is tied to its criteria and the change reaches none")
        if out.get("declined"):
            why += ", and the person declined the ones its radius adds"
        elif out.get("widened_by"):
            why += (", and the suites hold no scenario to run for "
                    f"{_quoted(reader.as_texts(out['widened_by']))}, which none covers")
        return {**nothing, **out, "why": why}
    head = record_store.head(this.root)
    held = register.tracked_at(this.root, head)
    missing = [one for one in planned if one not in held]
    lacking = [one for one in smoke if one not in missing
               and not _is_there(this, head, one, held)]
    if plan is not None and planned:
        recorded = test_plan._load(os.path.join(_item_dir(this), "scenarios.json"))
        out["against_their_record"] = test_plan.scenario_state(this.root, plan, recorded)
    out.update({"head": head, "owed": [*every], "missing": [*missing, *lacking],
                "remote": stated["remote"],
                "exit": FAILED if missing or lacking else STOP if stop else PASSED})
    if missing or lacking:
        out["why"] = "; and ".join(
            f"the commit {head[:12]} does not contain {', '.join(names)}, which {who}"
            for names, who in ((missing, "the test plan names"),
                               (lacking, f"`{reader.SMOKE_SCENARIOS}` names")) if names)
    elif stop:
        out["why"] = f"the change's radius asks for every end-to-end scenario, and {stop}"
    return out


def _by_suite(this: Pass, scenarios: list[str]) -> list[tuple[reader.Block, list[str]]]:
    suites = reader.as_blocks(this.resolved.end_to_end()["suites"])
    held: dict[int, list[str]] = {}
    for scenario in scenarios:
        held.setdefault(int(str(_suite_of(scenario, suites)["suite"])), []).append(scenario)
    return [(one, held[int(str(one["suite"]))]) for one in suites
            if int(str(one["suite"])) in held]


def _latest(runs: list[reader.Block], scenario: str) -> reader.Block | None:
    return next((one for one in reversed(runs) if ties.holds_test(one, scenario)), None)


def _standing(this: Pass, scenarios: list[str]) -> dict[str, reader.Block]:
    now, runs = this.now(), reader.as_blocks(this.record().get("runs"))
    found: dict[str, reader.Block] = {}
    for scenario in scenarios:
        last = _latest(runs, scenario)
        if last is not None and not ties.moved_since(last, now, this.root):
            found[scenario] = last
    return found


def _keep(this: Pass, **more: reader.Block) -> None:
    path = this.path()
    with record_store._locked(path):
        record = this.record()
        for key, value in more.items():
            record[key] = [*reader.as_list(record.get(key)), value]
        ties.validate_scenarios(record)
        handle, scratch = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            json.dump(record, out, indent=2, ensure_ascii=False)
            out.write("\n")
        os.replace(scratch, path)


def _hold_the_tree(this: Pass) -> None:
    if _on_another_branch(this):
        branch, ours = _branch(this.root), this.asked.carried_by or this.item
        raise Halt(STOP, f"{this.root} is on `{branch}`, which is not item {ours}'s branch, so "
                   "a copy started from it is another item's. Where that branch carries item "
                   f"{this.item} too, name the item it is cut for with `--carried-by`")
    dirt = _git(this.root, "status", "--porcelain", "--untracked-files=normal")
    if dirt:
        raise Halt(STOP, "the tree carries changes its commit does not, so a run here is of no "
                   f"commit. Commit them first:\n{dirt}")


def _command(this: Pass, suite: reader.Block, scenarios: list[str]) -> tuple[str, str]:
    named = reader.as_block(suite.get("named")).get("command")
    if isinstance(named, str):
        return " ".join([named, *(shlex.quote(one) for one in scenarios)]), this.root
    whole = suite.get("command")
    if not isinstance(whole, str):
        raise Halt(STOP, f"the suite `{suite['name']}` states no command that runs a scenario from "
                   "here. State `named.command` on it, or, where it is a host workflow, turn on "
                   f"`{reader.REMOTE_END_TO_END}`")
    where = this.resolved.command(whole)
    if where.get("invoke"):
        raise Halt(STOP, f"`{whole}` runs in a command root reached through a form, which is not "
                   "run here. State `named.command` on the suite")
    within = os.path.relpath(os.path.realpath(reader.as_text(where.get("runs_at"))),
                             os.path.realpath(record_store.top(this.resolved.code_root)))
    return whole, os.path.normpath(os.path.join(this.root, within))


def _cost(this: Pass, suite: reader.Block, *commands: str) -> str | None:
    if MONEY in reader.as_texts(suite.get("needs")):
        return "the suite states that it needs `money`"
    if suite.get("started") == "asked":
        return "the suite is started only when asked for (`started: asked`)"
    spends = [ties._spends(this.resolved, one) for one in commands]
    return next((one for one in spends if one is not None), None)


def _wide(this: Pass, scenarios: list[str]) -> list[str]:
    return [one for one in scenarios if one in this.added]


def _decline(this: Pass, suite: reader.Block, scenarios: list[str]) -> None:
    wide = _wide(this, scenarios)
    _keep(this, refused={"suite": suite["name"], "scenarios": [*wide], BEYOND: [*wide],
                         "head": record_store.head(this.root), "taken": record_store._now()})
    raise Declined


def _refuse(this: Pass, suite: reader.Block, scenarios: list[str]) -> None:
    _keep(this, refused={"suite": suite["name"], "scenarios": [*scenarios],
                         "head": record_store.head(this.root), "taken": record_store._now()})


def _why_these(this: Pass, scenarios: list[str]) -> str:
    if this.radius_text is None:
        return ""
    wide = _wide(this, scenarios)
    after = (f" The radius alone adds {', '.join(wide)}: a no is a no to those, and the others "
             "stay owed." if wide else "")
    return f" The change's radius: {this.radius_text}.{after}"


def _flags(this: Pass, scenarios: list[str]) -> str:
    flags = " ".join(f"--scenario {shlex.quote(one)}" for one in scenarios)
    return flags if this.radius_text is None else (
        f"{flags} --radius {shlex.quote(this.radius_text)}")


def _is_for_these(this: Pass, scenarios: list[str]) -> bool:
    return this.radius_text is None or (
        sorted(this.asked.scenarios) == sorted(scenarios)
        and this.asked.radius == this.radius_text)


def _costs_nothing(suite: reader.Block) -> Halt:
    return Halt(STOP, f"the suite `{suite['name']}` costs nothing and nobody starts it by hand, so "
                "a no does not leave its scenarios out: they are owed for the change's radius. Run "
                "again without `--refused`")


def _ask_the_cost(this: Pass, suite: reader.Block, scenarios: list[str], *commands: str) -> None:
    why = _cost(this, suite, *commands)
    name = reader.as_text(suite["name"])
    if this.asked.refused == name and _wide(this, scenarios):
        if why is None:
            raise _costs_nothing(suite)
        _decline(this, suite, scenarios)
    if why is None:
        return
    same = sorted(this.asked.scenarios) == sorted(scenarios)
    if this.asked.spends == name and same and this.asked.radius == this.radius_text:
        return
    given = "" if this.asked.spends != name else (
        f"The go names {', '.join(this.asked.scenarios) or 'no scenario'}, which are not the ones "
        "owed, so nothing was started. " if not same else
        "The go names another radius than the one the change has now, so nothing was started. ")
    raise Halt(ASK, (
        f"{given}Running the end-to-end suite `{name}` costs money: {why}. It would run "
        f"{', '.join(scenarios)}.{_why_these(this, scenarios)} Run again with "
        f"`--spends {shlex.quote(name)} {_flags(this, scenarios)}`: that call is what asks the person, so put no other question. Where they refuse it, run again with "
        f"`--refused {shlex.quote(name)}`."))


def _go_names(this: Pass, workflow: str) -> bool:
    given = (this.asked.go or "").lower()
    return bool(workflow) and workflow.lower() in given and _branch(this.root).lower() in given


def _hold_the_refusal(this: Pass, suite: reader.Block, scenarios: list[str]) -> None:
    name, head = reader.as_text(suite["name"]), record_store.head(this.root)
    if this.asked.spends == name or _go_names(this, reader.as_text(suite.get("workflow"))):
        return
    if any(one.get("suite") == name and one.get("head") == head and not one.get(BEYOND)
           for one in reader.as_blocks(this.record().get("refused"))):
        raise Halt(STOP, f"the person refused to have the suite `{name}` started at this commit, so "
                   f"{', '.join(scenarios)} did not run and the change is not opened. Where they "
                   f"agree after all, run again with `--spends {shlex.quote(name)} "
                   f"{_flags(this, scenarios)}`, or, for "
                   "a workflow started by hand, with `--go` and their answer")


def _hold_the_target(this: Pass, suite: reader.Block, target: str) -> None:
    if target in reader.as_texts(suite.get("refused_on")):
        raise Halt(STOP, f"the suite `{suite['name']}` is refused on the target `{target}` "
                   "(`refused_on`), so nothing was started against it")
    if needs.live_target(this.resolved, target):
        raise Halt(STOP, f"the target `{target}` is not stated `not_live: true`, so it is live and "
                   "nothing is run against it")


def _hold_the_needs(this: Pass, suite: reader.Block) -> None:
    ran: dict[str, subprocess.CompletedProcess[str] | str] = {}
    unmet: list[str] = []
    ways = reader.as_block(suite.get("establish"))
    for need in reader.as_texts(suite.get("needs")):
        way = ways.get(need)
        if need == reader.ESTABLISHED_BY_IDENTITY or (need == MONEY and way is None):
            continue
        if not isinstance(way, str):
            unmet.append(f"`{need}` states no way to establish it (`establish`)")
            continue
        answer = needs.establish_by_preflight(need, way, this.root, ran,
                                              needs._spends(this.resolved, way))
        if not answer["established"]:
            unmet.append(f"`{need}`: {answer['reading']}")
    if unmet:
        raise Halt(STOP, f"the suite `{suite['name']}` was not started, a need being unestablished: "
                   + "; ".join(unmet))


def _starts_the_copy(this: Pass, suite: reader.Block) -> list[str]:
    import try_it  # noqa: PLC0415

    if suite.get(reader.STARTS_COPY) is True:
        return []
    target = this.resolved.get(reader.TRY_IT_TARGET)
    if not isinstance(target, str) or target == "none":
        raise Halt(STOP, f"nothing here starts a copy of the product for the suite "
                   f"`{suite['name']}`, so its scenarios did not run. State "
                   f"`{reader.TRY_IT_TARGET}`, the target that starts one from the item's tree, "
                   f"or `{reader.STARTS_COPY}: true` on the suite where its own command does")
    _hold_the_target(this, suite, target)
    try:
        starting = try_it._invocation(this.resolved, try_it.decide(this.resolved), this.root)
    except try_it.TryItError as error:
        raise Halt(STOP, f"the target `{target}` cannot start a copy from the item's tree, so no "
                   f"scenario ran: {error}") from error
    return [reader.as_text(starting["command"])]


def _placed(this: Pass, suite: reader.Block, command: str) -> tuple[str, reader.Block]:
    copy: reader.Block = {"copy": {"tree": os.path.realpath(this.root),
                                   "head": record_store.head(this.root)}}
    services: list[reader.Block] = []
    if suite.get(reader.STARTS_COPY) is not True:
        copies = performance.Copies(this.resolved, {}, [])
        try:
            services = copies.services(this.root, record_store.head(this.root))
        except performance.Unread as error:
            raise Halt(STOP, f"{error.why}, so no scenario ran: {error.detail}") from error
    return _addressed(command, services), copy


def _addressed(command: str, services: list[reader.Block]) -> str:
    try:
        return performance._placed(command, services)
    except performance.Unread as error:
        raise Halt(STOP, f"{error.why}, so it was not started: `{command}`") from error


def _hold_the_command(this: Pass, command: str) -> None:
    try:
        test_results.refuse_live(this.resolved, command)
    except test_results.QAError as error:
        raise Halt(STOP, f"the command would reach a live environment, so it was not run: "
                   f"{error}") from error


def _launch(command: str, at: str, seconds: float) -> tuple[int, str]:
    with local_checks.ended_by_a_signal(), tempfile.TemporaryFile() as printed:
        started: subprocess.Popen[bytes] | None = None
        status: int | None = None
        try:
            with undisturbed.undisturbed():
                started = subprocess.Popen(command, shell=True, cwd=at, stdin=subprocess.DEVNULL,
                                           stdout=printed, stderr=subprocess.STDOUT,
                                           start_new_session=True, env=local_checks.environment())
            status = started.wait(timeout=seconds)
        except OSError as error:
            raise Halt(STOP, f"`{command}` could not be started: {error}") from error
        except subprocess.TimeoutExpired:
            pass
        finally:
            if started is not None:
                with contextlib.suppress(ProcessLookupError, PermissionError):
                    os.killpg(started.pid, signal.SIGKILL)
                started.wait()
        printed.seek(0)
        output = printed.read().decode("utf-8", "replace")
    if status is None:
        raise Halt(STOP, f"`{command}` did not finish in {seconds:g} seconds, so it has no result: "
                   f"{local_checks.tail(output)}")
    return status, output


def _taken(this: Pass, suite: reader.Block, scenarios: list[str], command: str,
           before: reader.Block, status: int, counted: tuple[int | None, list[reader.Value]],
           output: str, where: str, ran_on: reader.Block) -> reader.Block:
    count, skipped = counted
    kept: reader.Block = {
        "suite": suite.get("suite"), "tier": reader.END_TO_END_TIER, "tests": [*scenarios],
        "command": command, **before, "status": status, "executed": count, "skipped": [*skipped],
        "output": output,
        "state": ties.PASSING if ties.scenarios_pass(status, count, skipped, len(scenarios))
        else ties.FAILING,
        "taken": record_store._now(), "where": where, ties.RAN_ON: ran_on}
    _keep(this, runs=kept)
    return kept


def _deployed(this: Pass, suite: reader.Block) -> str | None:
    target = reader.as_block(suite.get("establish")).get(reader.ESTABLISHED_BY_IDENTITY)
    remote = this.resolved.end_to_end()["remote"] is True
    if remote and isinstance(target, str) and target != this.resolved.get(reader.TRY_IT_TARGET):
        return target
    return None


def _from_here(this: Pass, suite: reader.Block, scenarios: list[str]) -> None:
    _hold_the_refusal(this, suite, scenarios)
    command, at = _command(this, suite, scenarios)
    _hold_the_command(this, command)
    target = _deployed(this, suite)
    before = this.now()
    head = reader.as_text(before.get("head"))
    starting: list[str] = []
    if target is None:
        starting = _starts_the_copy(this, suite)
    else:
        _hold_the_target(this, suite, target)
        _serves(this, target, head)
    _hold_the_needs(this, suite)
    _ask_the_cost(this, suite, scenarios, command, *starting)
    where, ran_on = ties.HERE_RUN, reader.Block()
    if target is not None:
        command = _addressed(command, [])
        where, ran_on = ties._place(target), {"target": target, "served": head}
    else:
        command, ran_on = _placed(this, suite, command)
        _hold_the_command(this, command)
    try:
        with base_conflict.watching(base_conflict.of(this.resolved, this.root),
                                    told=base_conflict.on_error):
            status, output = _launch(command, at, this.asked.timeout)
    except base_conflict.Conflicts as error:
        raise Halt(ENDED, base_conflict.said(
            error.reading, f"The suite `{suite['name']}`")) from error
    if target is not None:
        _serves(this, target, head)
    moved = record_store.stale_by(before, this.now())
    if moved:
        raise Halt(STOP, f"the tree's {', '.join(moved)} moved while the scenarios ran, so the run "
                   "is of no commit and was not kept. A run may write only what git ignores")
    _taken(this, suite, scenarios, command, before, status, test_results.counts(output),
           local_checks.tail(output), where, ran_on)


def _serves(this: Pass, target: str, head: str) -> None:
    answer = needs.establish_deploy(this.resolved, target, head, exact=True)
    if not answer["established"]:
        raise Halt(STOP, f"no result counts: {answer['reading']}")


def _pushed(this: Pass, branch: str, head: str) -> bool:
    listed = _git(this.root, "ls-remote", REMOTE, f"refs/heads/{branch}")
    return listed.split("\t")[0] == head if listed else False


def _started_by(this: Pass, workflow: str, branch: str) -> tuple[str, str]:
    _name, _base, paths, unread = git_refs.change_in(this.root, REMOTE)
    if unread is not None:
        raise Unread(f"what a push of this change starts could not be read: {unread}")
    return how_started(this, workflow, branch, paths)


def how_started(this: Pass, workflow: str, branch: str, paths: list[str]) -> tuple[str, str]:
    import check_host_checks  # noqa: PLC0415

    records = [one for one in this.resolved.mirrors() if one.get("workflow") == workflow] or [
        {**one, "mirrored_by": f"the workflow {workflow!r}",
         "paths": {"workflow": one.get("paths"), "job": None}}
        for one in this.resolved.defined_runs() if one.get("workflow") == workflow]
    answers = [host_checks.reaches(one, host_checks.PUSH_EVENT, branch, (None,), paths)
               for one in records]
    if any(one["answer"] == host_checks.REACHED for one in answers):
        return host_checks.PUSH_EVENT, ""
    kind = reader.as_text(this.resolved.get("host.kind"))
    definitions = check_host_checks.DEFINITIONS.get(kind)
    by_hand = definitions.unfiltered_events if definitions is not None else frozenset[str]()
    events: set[str] = set()
    for one in records:
        stated = one.get("triggers")
        for pattern in reader.as_texts(stated) if isinstance(stated, list) else [stated]:
            parsed = reader.parse_trigger(pattern) if isinstance(pattern, str) else None
            if parsed is not None:
                events.add(parsed[0])
    if events & by_hand:
        return BY_HAND_WORDS, ""
    unknown = [one for one in answers if one["answer"] != host_checks.OUT_OF_SCOPE]
    if unknown or not answers:
        return "", (f"what starts the workflow `{workflow}` could not be read: "
                    f"{unknown[0]['because'] if unknown else 'no host check states it'}. State its "
                    "`triggers` under `host.checks`")
    only = "only on a pull request" if events & set(CHANGE_EVENTS) else "on no push of this branch"
    return "", (f"the workflow `{workflow}` starts {only}, so it cannot run before the change is "
                "opened, and the change is not opened. Two ways on: give the workflow a push or a "
                "manual trigger, or run the suite locally, with a local command stated for it and "
                f"`{reader.REMOTE_END_TO_END}` off")


def _host(this: Pass, operation: str, *arguments: str) -> reader.Block:
    try:
        return this.host(operation, [*arguments], None)
    except performance.Throttled as error:
        raise ReadFailed(str(error), error.wait or throttle.DEFAULT_WAIT) from error
    except performance.PerformanceError as error:
        raise ReadFailed(str(error), PACE) from error
    except reader.ConfigError as error:
        raise Unread(str(error)) from error


def _runs_of(this: Pass, workflow: str, head: str) -> list[reader.Block]:
    return [one for one in reader.as_blocks(_host(this, "runs_for_ref", head).get("runs"))
            if one.get("workflow") == workflow and one.get("event") not in CHANGE_EVENTS]


def _appearing(this: Pass, workflow: str, head: str) -> reader.Block:
    ends, failed = this.clock.now() + APPEARS_WITHIN, 0
    while True:
        try:
            listed, failed = _runs_of(this, workflow, head), 0
        except ReadFailed as error:
            failed += 1
            if failed == FAILED_READS or this.clock.now() + error.wait > ends:
                raise
            this.clock.pause(error.wait)
            continue
        if listed:
            return max(listed, key=performance._made_at)
        if this.clock.now() >= ends:
            raise Unread(f"the host made no run of `{workflow}` at {head} in "
                         f"{APPEARS_WITHIN / 60:g} minutes, and a missing run is not a pass")
        this.clock.pause(PACE)


def _on_the_host(this: Pass, suite: reader.Block, scenarios: list[str]) -> None:
    workflow = reader.as_text(suite.get("workflow"))
    driven = reader.as_block(suite.get("establish")).get(reader.ESTABLISHED_BY_IDENTITY)
    if isinstance(driven, str):
        _hold_the_target(this, suite, driven)
    before = this.now()
    head, branch = reader.as_text(before.get("head")), _branch(this.root)
    pushed = _pushed(this, branch, head)
    listed = _runs_of(this, workflow, head) if pushed else []
    if not listed:
        _hold_the_refusal(this, suite, scenarios)
        started, why = _started_by(this, workflow, branch)
        if why:
            raise Halt(STOP, why)
        by_hand = started == BY_HAND_WORDS
        if this.asked.refused == suite["name"]:
            if by_hand:
                _decline(this, suite, scenarios)
            if this.radius_text is not None and _cost(this, suite) is None:
                raise _costs_nothing(suite)
            _refuse(this, suite, scenarios)
            _hold_the_refusal(this, suite, scenarios)
        if not pushed:
            if not by_hand:
                _ask_the_cost(this, suite, scenarios)
            raise Halt(PUSH, f"`{workflow}` runs at exactly this commit, so push the branch and run "
                       "this again before the change is opened" + (
                           "; it is then started by hand, which is asked about"
                           if by_hand else ""))
        if by_hand:
            cost = _cost(this, suite)
            if cost is not None and this.resolved.get("spend_guard.approval") == "denied":
                raise Halt(STOP, f"starting `{workflow}` costs money: {cost}. The project states "
                           "`spend_guard.approval: denied`, so no answer in a session starts it")
            named = _go_names(this, workflow)
            if not named or not _is_for_these(this, scenarios):
                priced = "" if cost is None else f" It costs money: {cost}."
                other = "" if this.asked.go is None else (
                    "The go given is not for these scenarios and this radius, so it was not "
                    "started. " if named else
                    f"The go given does not name `{workflow}` and `{branch}`, so it was not "
                    "started. ")
                bound = "" if this.radius_text is None else (
                    f", and with `{_flags(this, scenarios)}`")
                aside = "" if not this.declined else (
                    " It starts whole, and the ones declined before still count as not run: "
                    f"{', '.join(this.declined)}.")
                raise Halt(ASK, f"{other}Start the workflow `{workflow}` by hand against `{branch}` at "
                           f"{head}? It would run {', '.join(scenarios)}.{priced}"
                           f"{_why_these(this, scenarios)}{aside} On a yes, run "
                           "again with `--go` and the answer, which names the workflow and the "
                           f"branch{bound}; on a no, with `--refused {shlex.quote(workflow)}`.")
            _host(this, "dispatch", workflow, branch, this.asked.go or "")
            if this.radius_text is not None:
                _keep(this, started={"workflow": workflow, "head": head})
    newest = max(listed, key=performance._made_at) if listed else _appearing(this, workflow, head)
    _concluded(this, suite, scenarios, before, newest)


STEP_UNKNOWN = "UNKNOWN STEP"
LOG_TIME = re.compile(r"^\ufeff?\d{4}-\d\d-\d\dT[\d:.]+Z ?")


@dataclass
class Ended:
    run: str
    event: reader.Value
    green: bool
    counted: tuple[int | None, list[reader.Value]]
    uncounted: str
    counts: list[int]


@dataclass
class Read:
    ended: reader.Block | None = None
    log: reader.Block | None = None


def _checks_own(check: str, named: str, ended: reader.Block) -> reader.Block:
    for one in reader.as_blocks(ended.get("checks")):
        if one.get("check") != check:
            continue
        if one.get("reading") == host_checks.NEVER_STARTED:
            raise Halt(STOP, f"`{check}` of {named}: {reader.as_text(one.get('because'))}")
        return one
    return {"because": "the host's answer carries no reading of it"}


def _steps_own(check: str, named: str, lines: list[str], green: bool) -> tuple[list[str], str]:
    own: list[str] = []
    adrift: list[str] = []
    for line in lines:
        parts = line.split("\t", 2)
        if len(parts) < 3 or parts[1] in ("", STEP_UNKNOWN) \
                or not performance.LOG_PREFIX.match(line):
            adrift.append(parts[-1])
        elif parts[1] == check:
            own.append(line)
    if not adrift:
        return own, ""
    for line in adrift:
        found = executed.EXECUTED_LINE.match(LOG_TIME.sub("", line).strip())
        if green and found is not None and int(found.group("count")) == 0:
            raise Unread(f"{named} printed `executed 0` on a line its log gives to no step, so "
                         f"whether `{check}` executed anything is not established")
    return own, f"its log gives {len(adrift)} line(s) to no step"


def ended_run(this: Pass, workflow: str, head: str, listed: reader.Block,
              check: str | None = None, read: Read | None = None) -> Ended:
    run = reader.as_text(listed.get("run"))
    named = f"run {run} of `{workflow}`"
    read = read or Read()
    if read.ended is None:
        read.ended = _host(this, "conclusion", run, "yes")
    ended = read.ended
    if ended.get("commit") != head:
        raise Unread(f"{named} ran at {ended.get('commit')}, and only a run at exactly {head} "
                     "counts")
    reading = ended.get("reading")
    if reading is None and (check is None or "checks" not in ended):
        raise Unread(f"{named} has not concluded: {ended.get('unanswered')}")
    if check is not None and reading != host_checks.SUPERSEDED:
        own = _checks_own(check, named, ended)
        reading, named = own.get("reading"), f"`{check}` of {named}"
        ended = own
    if reading not in (host_checks.GREEN, host_checks.FAILED):
        raise Unread(f"{named} has no result: {ended.get('because')}")
    if read.log is None:
        read.log = _host(this, "log", run, performance.WHOLE_LOG)
    log = read.log
    whole = log.get("lines") == log.get("of")
    lines, adrift = reader.as_text(log.get("text")).splitlines(), ""
    if check is not None:
        lines, adrift = _steps_own(check, named, lines, reading == host_checks.GREEN)
    printed = "\n".join(performance.LOG_PREFIX.sub("", line) for line in lines)
    counted = test_results.counts(printed) if whole and not adrift else (None, [])
    why = ""
    if adrift and whole:
        why = adrift
    elif counted[0] is None:
        stated = sum(1 for line in printed.splitlines()
                     if executed.EXECUTED_LINE.match(line.strip()))
        why = ("its log came back in part" if not whole
               else "it printed no `executed N` line" if not stated
               else f"it printed `executed N` {stated} times" if stated > 1
               else "a skip it printed does not say what it wanted")
    stated_counts = [int(found.group("count")) for line in printed.splitlines()
                     for found in [executed.EXECUTED_LINE.match(line.strip())] if found is not None]
    return Ended(run, listed.get("event"), reading == host_checks.GREEN, counted, why,
                 [count for count in stated_counts if not adrift or not count] if whole else [])


def _concluded(this: Pass, suite: reader.Block, scenarios: list[str], before: reader.Block,
               listed: reader.Block) -> None:
    workflow, head = reader.as_text(suite.get("workflow")), reader.as_text(before.get("head"))
    ended = ended_run(this, workflow, head, listed)
    ran_on: reader.Block = {"workflow": workflow, "run": ended.run, "commit": head,
                            "event": ended.event}
    target = _deployed(this, suite)
    if target is not None:
        _serves(this, target, head)
        ran_on.update({"target": target, "served": head})
    if ended.green and ended.uncounted:
        raise Unread(f"run {ended.run} of `{workflow}` is not a pass, how many scenarios it "
                     f"executed being unread: {ended.uncounted}")
    _taken(this, suite, scenarios, f"the workflow {workflow}", before,
           0 if ended.green else 1, ended.counted, "",
           f"the host's run {ended.run} of the workflow {workflow}", ran_on)


def _one_suite(this: Pass, suite: reader.Block, scenarios: list[str]) -> reader.Block:
    out: reader.Block = {"suite": suite["name"], "scenarios": [*scenarios]}
    todo = [one for one in scenarios if one not in _standing(this, scenarios)]
    out["read_from_the_record"] = [one for one in scenarios if one not in todo]
    if todo:
        try:
            if this.asked.refused == suite["name"] and not _wide(this, todo):
                _refuse(this, suite, todo)
            remote = this.resolved.end_to_end()["remote"] is True
            (_on_the_host if remote and suite.get("workflow") else _from_here)(this, suite, todo)
        except Halt as halted:
            return {**out, "exit": halted.exit_status, "why": halted.why}
        except (Unread, record_store.Unreadable) as error:
            return {**out, "exit": UNREAD, "why": str(error)}
    standing = _standing(this, scenarios)
    bad = [f"`{one}` {_result(standing.get(one))}" for one in scenarios
           if standing.get(one, {}).get("state") != ties.PASSING]
    if bad:
        return {**out, "exit": FAILED, "why": "; ".join(bad) + ". The code is what changes, so the "
                "work goes back to the implementing role"}
    return {**out, "exit": PASSED}


def _result(taken: reader.Block | None) -> str:
    if taken is None:
        return "has no result at this commit"
    if taken.get("status") == 0 and not taken.get("executed"):
        return "executed nothing" if taken.get("executed") == 0 else "printed no readable count"
    skipped = reader.as_blocks(taken.get("skipped"))
    if taken.get("status") == 0 and skipped:
        return ("is not known to have run, its run having skipped "
                + ", ".join(f"{one.get('count')} ({one.get('wanted')})" for one in skipped))
    if taken.get("status") == 0:
        return (f"is not known to have run, its run having executed {taken.get('executed')} for "
                f"{len(reader.as_texts(taken.get('tests')))} scenarios")
    return f"failed at {reader.as_text(taken.get('head'))[:12]}, {taken.get('where')}"


def _ran_on_the_host(this: Pass, declined: list[str]) -> list[str]:
    if this.resolved.end_to_end()["remote"] is not True:
        return []
    head, branch = record_store.head(this.root), _branch(this.root)
    try:
        parts = _by_suite(this, declined)
    except Halt:
        return []
    ours = [one.get("workflow") for one in reader.as_blocks(this.record().get("started"))
            if one.get("head") == head]
    return [one for suite, scenarios in parts if suite.get("workflow")
            and _pushed(this, branch, head)
            and len(_runs_of(this, reader.as_text(suite["workflow"]), head))
            > ours.count(suite["workflow"]) for one in scenarios]


def run(this: Pass) -> reader.Block:
    _keep_the_radius(this)
    while True:
        answer = owed(this)
        declined = reader.as_texts(answer.get("declined"))
        this.started_by_hand += tuple(_ran_on_the_host(this, declined)) if declined else ()
        if set(this.started_by_hand) & set(declined):
            answer = owed(this)
        try:
            return _run_what_is_owed(this, answer)
        except Declined:
            this.asked.refused = None


def _in_order(this: Pass, parts: list[tuple[reader.Block, list[str]]]
              ) -> list[tuple[reader.Block, list[str]]]:
    last = [part for part in parts if len(_wide(this, part[1])) == len(part[1])]
    return [*(part for part in parts if part not in last), *last]


def _after_the_rest(this: Pass, suite: reader.Block, scenarios: list[str],
                    before: list[reader.Block]) -> reader.Block:
    todo = [one for one in scenarios if one not in _standing(this, scenarios)]
    if todo and len(_wide(this, scenarios)) == len(scenarios) and any(
            one["exit"] == FAILED for one in before):
        return {"suite": suite["name"], "scenarios": [*scenarios], "exit": STOP,
                "why": f"the suite `{suite['name']}` was not started, a scenario before it having "
                       f"failed, so {', '.join(todo)} did not run"}
    return _one_suite(this, suite, scenarios)


def _run_what_is_owed(this: Pass, answer: reader.Block) -> reader.Block:
    if answer["exit"] != PASSED:
        return answer
    try:
        _hold_the_tree(this)
        parts = _in_order(this, _by_suite(this, reader.as_texts(answer["owed"])))
        names = {reader.as_text(one["name"]) for one, _scenarios in parts}
        for given in (this.asked.spends, this.asked.refused):
            if given is not None and given not in names:
                raise Halt(STOP, f"no owed scenario is in a suite named `{given}`; the owed ones "
                           f"are in {', '.join(f'`{one}`' for one in sorted(names))}")
    except Halt as halted:
        return {**answer, "exit": halted.exit_status, "why": halted.why}
    suites: list[reader.Block] = []
    for suite, scenarios in parts:
        suites.append(_after_the_rest(this, suite, scenarios, suites))
        if suites[-1]["exit"] == ENDED:
            break
    exits = {int(str(one["exit"])) for one in suites}
    return {**answer, "suites": [*suites],
            "exit": next(one for one in RANKED if one in exits),
            "why": "; ".join(reader.as_text(one["why"]) for one in suites if "why" in one)
            or "every owed scenario passed at this commit"}


def read(this: Pass) -> reader.Block:
    answer = owed(this)
    if answer["exit"] == NOTHING:
        return answer
    missing = reader.as_texts(answer["missing"])
    scenarios = [*this.asked.scenarios] or [
        one for one in reader.as_texts(answer["owed"]) if one not in missing]
    standing = _standing(this, scenarios)
    shown: list[reader.Value] = [
        {"scenario": one, "state": standing[one].get("state") if one in standing else None,
         "said": "passed" if standing.get(one, {}).get("state") == ties.PASSING
         else _result(standing.get(one)),
         "executed": standing.get(one, {}).get("executed"),
         "where": standing.get(one, {}).get("where")} for one in scenarios]
    held = all(reader.as_block(one).get("state") == ties.PASSING for one in shown)
    if answer["exit"] == STOP and not this.asked.scenarios:
        return {**answer, "results": shown}
    return {**answer, "results": shown, "exit": PASSED if held and not missing else FAILED}


def _arg(args: argparse.Namespace, name: str) -> str | None:
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
        allow_abbrev=False)
    parser.add_argument("--skills-root", default=".")
    sub = parser.add_subparsers(dest="operation")
    for name in ("plan", "run", "read", "path"):
        command = sub.add_parser(name, allow_abbrev=False)
        command.add_argument("--item", required=True)
        command.add_argument("--root", default=None, help="the tree the item's work is in")
        if name != "path":
            command.add_argument("--base", default=None,
                                 help="the branch this change is against, where not derived")
        if name in ("run", "read"):
            command.add_argument("--scenario", action="append", default=None,
                                 help="for `run`, each scenario the go names; for `read`, each one "
                                 "to read")
        if name == "run":
            command.add_argument("--timeout", type=float, default=SECONDS)
            command.add_argument("--carried-by", default=None, metavar="ITEM",
                                 help="the item the branch is cut for, where its change carries "
                                 "this one too")
            command.add_argument("--spends", default=None, metavar="SUITE",
                                 help="the suite whose cost the person agreed to")
            command.add_argument("--refused", default=None, metavar="SUITE",
                                 help="the suite whose cost the person refused")
            command.add_argument("--radius", default=None, metavar="TEXT",
                                 help="with `--spends` or `--go`, what the change can break, as the "
                                 "question printed it")
            command.add_argument("--go", default=None,
                                 help="the person's go for a workflow started by hand")
    return parser


def _asked(args: argparse.Namespace) -> Asked:
    listed: object = getattr(args, "scenario", None)
    timeout: object = getattr(args, "timeout", None)
    named: list[object] = listed if isinstance(listed, list) else []
    return Asked(_arg(args, "spends"), tuple(one for one in named if isinstance(one, str)),
                 _arg(args, "refused"), _arg(args, "go"),
                 timeout if isinstance(timeout, float) else SECONDS, _arg(args, "carried_by"),
                 _arg(args, "radius"))


def main(argv: list[str], host: performance.HostRead | None = None,
         clock: Clock | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    chosen = _arg(args, "operation")
    if chosen is None:
        parser.print_usage(sys.stderr)
        return UNREAD
    skills_root = _arg(args, "skills_root") or "."
    try:
        given = _arg(args, "root")
        resolved = reader.load(skills_root).standing_in(given)
        root = record_store.top(os.path.abspath(given or resolved.code_root))
        this = Pass(resolved, root, _arg(args, "item") or "", _arg(args, "base"),
                    host or performance._through_the_port(skills_root), _asked(args),
                    clock or Clock())
        if chosen == "path":
            answer: reader.Block = {"item": this.item, "path": this.path(), "exit": PASSED}
        else:
            answer = {"plan": owed, "run": run, "read": read}[chosen](this)
    except (reader.ConfigError, Unread, record_store.Unreadable, ties.Unreadable,
            register.Unreadable, test_plan.Unreadable, test_plan.PlanError, record_store.LedgerError, OSError) as error:
        print(str(error), file=sys.stderr)
        return UNREAD
    print(json.dumps(answer, indent=2, ensure_ascii=False))
    if chosen == "read" and this.asked.scenarios and "results" in answer:
        passed = [one for one in reader.as_blocks(answer["results"])
                  if one.get("state") == ties.PASSING]
        print(f"executed {len(passed)}")
    return int(str(answer["exit"]))


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
