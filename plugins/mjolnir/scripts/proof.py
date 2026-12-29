#!/usr/bin/env python3
from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field, replace

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import check_e2e_register as register  # noqa: E402
import _branch_names as branch_names  # noqa: E402
import _git_refs as git_refs  # noqa: E402
import config as reader  # noqa: E402
import holder  # noqa: E402
import host_checks  # noqa: E402
import ledger  # noqa: E402
import local_checks  # noqa: E402
import local_tests  # noqa: E402
import _test_results as test_results  # noqa: E402
import scenarios  # noqa: E402
import _selection as selecting  # noqa: E402
import test_plan  # noqa: E402
import ties  # noqa: E402

CITATION = "schema § 7 → What a change's tests have shown before it is opened"
REMOTE = "origin"
NONE = "—"
NO_ISSUE = "No issue is behind this change, so there is no test plan to show."
ON_THE_HOST = "answered by the code host's run"
OTHER_COMMIT = "taken at another commit"
NO_COUNT = "passing, and prints no count"

UNREADABLE = (reader.ConfigError, ledger.Unreadable, ledger.LedgerError, local_checks.Unreadable,
              local_tests.Unreadable, scenarios.Unread, ties.Unreadable, ties.TieError,
              register.Unreadable, test_plan.Unreadable, test_plan.PlanError, OSError)


class ProofError(Exception):
    pass


@dataclass(frozen=True)
class Row:
    test: str
    result: str
    executed: int | None = None
    commit: str = ""
    where: str = ""
    owed: bool = True
    holds: bool = False
    produce: str = ""
    label: str = ""


@dataclass(frozen=True)
class Line:
    criterion: str
    planned: str
    shown: tuple[Row, ...]


@dataclass(frozen=True)
class Planned:
    item: str
    lines: tuple[Line, ...] = ()
    why_no_plan: str = ""
    no_suite: str = ""


@dataclass(frozen=True)
class Proof:
    commit: str
    units: tuple[Row, ...] = ()
    scenarios: tuple[Row, ...] = ()
    plans: tuple[Planned, ...] = ()
    owes_no: tuple[str, ...] = ()
    refusals: tuple[str, ...] = ()
    tree: str = ""
    notes: tuple[str, ...] = ()
    choices: tuple[dict[str, object], ...] = ()
    left_out: tuple[Row, ...] = ()

    def declined(self) -> tuple[str, ...]:
        return tuple(row.test for row in self.scenarios if not row.owed)


@dataclass
class _Subject:
    resolved: reader.Config
    tree: str
    branch: str
    commit: str
    checks: list[reader.Block] | None = None
    unread: list[str] = field(default_factory=list)

    def binding(self) -> reader.Block:
        return {"head": self.commit, "worktree": ledger.CLEAN_WORKTREE,
                "config": ledger.config_digest(self.resolved)}

    def started(self) -> list[reader.Block]:
        if self.checks is None:
            self.checks = reader.as_blocks(local_checks.read_at(
                self.resolved, self.tree, self.commit, self.branch).get("checks"))
        return self.checks


def _kept_on(resolved: reader.Config, root: str, branch: str) -> list[str]:
    plans = os.path.join(ledger.record_store(resolved, root), test_plan.SUBDIR,
                         ledger.repository_key(root))
    ledgers = os.path.dirname(ledger.path_for(resolved, root, "any"))
    names = {name for name in (os.listdir(plans) if os.path.isdir(plans) else [])
             if os.path.exists(os.path.join(plans, name, test_plan.TESTS))}
    names |= {name.removesuffix(".json")
              for name in (os.listdir(ledgers) if os.path.isdir(ledgers) else [])
              if name.endswith(".json")}
    return sorted(name for name in names if branch_names.ref_is_for_item(branch, name))


def items_of(resolved: reader.Config, root: str, branch: str, given: list[str],
             no_item: bool) -> list[str]:
    named, kept = holder.item_of(branch), _kept_on(resolved, root, branch)
    if no_item:
        if given:
            raise ProofError("`--no-item` and `--item` contradict each other: a change has an issue "
                             "behind it or has none")
        if kept:
            raise ProofError(f"`--no-item` states that no issue is behind this change, and "
                             f"`{branch}` is issue {kept[0]}'s, which keeps a test plan or a "
                             "criteria ledger")
        return []
    if kept and named not in kept:
        given = [one for one in given if one != named]
    elif not kept and named and not any(branch_names.ref_is_for_item(branch, one) for one in given):
        kept = [named]
    items = sorted({*given, *kept})
    if not items:
        raise ProofError(f"`{branch}` names no issue: name the one behind this change with "
                         "`--item`, or state that there is none with `--no-item`")
    return items


def tree_of(root: str, branch: str) -> str | None:
    listed = git_refs.git(root, "worktree", "list", "--porcelain", check=False)
    at = ""
    for line in listed.stdout.splitlines():
        if line.startswith("worktree "):
            at = line[len("worktree "):]
        elif line == f"branch refs/heads/{branch}" and os.path.isdir(at):
            return at
    return None


def _run_here(subject: _Subject, carrier: str, more: str = "") -> str:
    return f"`{carrier} run{more} --root {subject.tree}` takes it"


def _unpassed(subject: _Subject, result: str, carrier: str) -> str:
    if result == local_tests.COUNT_UNREAD:
        return ("its command has to print how many tests ran, as `executed N` on a line of its own "
                f"(§ 16), and then {_run_here(subject, carrier)}")
    if result == local_tests.NOT_ESTABLISHED:
        return ("settle what it names, or state under `test_tiers` a suite that can run here "
                f"(§ 31), and then {_run_here(subject, carrier)}")
    if result in (local_tests.FAILING, local_tests.EXECUTED_NOTHING):
        return f"mend it, commit, and then {_run_here(subject, carrier)}"
    return _run_here(subject, carrier)


def _count(value: reader.Value) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _beside_a_count(rows: list[Row]) -> list[Row]:
    if not any(row.holds and row.executed for row in rows):
        return rows
    return [replace(row, result=NO_COUNT, holds=True)
            if row.result == local_tests.COUNT_UNREAD else row for row in rows]


def _check_row(subject: _Subject, check: reader.Block) -> Row:
    command = reader.as_text(check.get("command")) or ", ".join(
        reader.as_texts(check.get("workflows")))
    state, why = check.get("state"), reader.as_text(check.get("why"))
    if state in (local_checks.NOT_STARTED, local_checks.LEFT_OUT):
        return Row(command, f"{state}: {why}", owed=False)
    if state in (local_checks.PASSED, local_checks.FAILED):
        count = _count(check.get("executed"))
        result = local_tests.reading_of(0 if state == local_checks.PASSED else 1, count,
                                        reader.as_list(check.get("skipped")), False, "")
        earlier = reader.as_text(check.get("reused"))
        return Row(command, result, count, earlier or subject.commit,
                   f"{ties.HERE_RUN}; not run again, since nothing it read has changed" if earlier
                   else ties.HERE_RUN,
                   holds=result == local_tests.PASSING,
                   produce=_unpassed(subject, result, "local_checks.py"))
    if state == local_checks.NOT_HERE:
        return Row(command, f"{state}: {why}", produce=(
            "make this machine able to run it, or state under `test_tiers` a command that can run "
            "here (§ 31)"))
    said = "did not finish" if state == local_checks.STARTED else f"{state}"
    return Row(command, f"{said} at this commit" + (f": {why}" if why else ""),
               produce=_run_here(subject, "local_checks.py"))


def _pushed_rows(subject: _Subject, suite: reader.Block, name: str) -> list[Row]:
    mine = [check for check in subject.started()
            if suite.get("workflow") in reader.as_texts(check.get("workflows"))]
    if not mine:
        for check in subject.started():
            if suite.get("workflow") in reader.as_texts(check.get("not_reached")):
                return [Row(name, f"{local_checks.NOT_STARTED}: `{check.get('command')}` runs for "
                                  "another workflow", owed=False)]
    return _beside_a_count([_check_row(subject, check) for check in mine]) or [
        Row(name, "has no result at this commit", produce=_run_here(subject, "local_checks.py"))]


def _left_out(subject: _Subject) -> tuple[Row, ...]:
    resolved = subject.resolved
    if resolved.selection()["holds"] is not True:
        return ()
    if resolved.run_checks_locally():
        apart = [(", ".join(reader.as_texts(check.get("names"))), reader.as_text(check.get("why")))
                 for check in subject.started() if check.get("state") == local_checks.LEFT_OUT]
    else:
        base, paths = local_checks.change_at(resolved, subject.tree, subject.commit, subject.branch,
                                             REMOTE)
        away = host_checks.kept_off(resolved, base, paths)
        reading = selecting.reading_at(resolved, subject.tree, subject.branch, f"{REMOTE}/{base}",
                                       subject.commit) if away else {}
        apart = [(reader.as_text(one["check"]),
                  f"the change's radius is {reading.get(selecting.RADIUS) or 'not read'}, and "
                  f"{one['because']}") for one in away]
    return tuple(Row(name, f"{local_checks.LEFT_OUT}: {why}", owed=False)
                 for name, why in sorted(apart))


def _suite_rows(subject: _Subject, suite: reader.Block, record: reader.Block, name: str) -> list[Row]:
    produce = _run_here(subject, "local_tests.py")
    taken_at = reader.as_text(record.get("head"))
    moved = reader.as_texts(record.get("moved"))
    if suite.get("basis") == reader.LOCAL_NO_WAY:
        return [Row(name, local_tests.NO_WAY, produce=f"state `{suite.get('key')}` (§ 31), and then "
                    f"{produce}")]
    commands = [reader.as_text(one.get("command")) for one in reader.as_blocks(suite.get("runs"))]
    if "suites" not in record:
        return [Row(one, "has no result at this commit", produce=produce)
                for one in commands or [name]]
    if moved:
        return [Row(one, OTHER_COMMIT if "head" in moved
                    else f"taken over another {', '.join(moved)}", None, taken_at, ties.HERE_RUN,
                    produce=produce) for one in commands or [name]]
    kept = next((one for one in reader.as_blocks(record.get("suites"))
                 if one.get("suite") == suite.get("suite")), {})
    rows: list[Row] = []
    for one in reader.as_blocks(kept.get("runs")):
        result, why = reader.as_text(one.get("reading")), reader.as_text(one.get("why"))
        rows.append(Row(
            reader.as_text(one.get("command")), result + (f": {why}" if why else ""),
            _count(one.get("executed")), subject.commit if one.get("ran") is True else "",
            ties.HERE_RUN if one.get("ran") is True else "",
            holds=result in (local_tests.PASSING, local_tests.AFFECTS_NO_TEST),
            produce=_unpassed(subject, result, "local_tests.py")))
    return _beside_a_count(rows) or [
        Row(name, "has no result at this commit", produce=produce)]


def _units(subject: _Subject) -> tuple[list[Row], list[str]]:
    local = subject.resolved.local_tests()
    said = reader.as_text(local.get("says"))
    suites = [suite for suite in reader.as_blocks(local.get("suites"))
              if suite.get("tier") in reader.LOCAL_TIERS]
    read_here = [suite for suite in suites if suite.get("basis")
                 not in (reader.LOCAL_NOT_COVERED, reader.LOCAL_BEFORE_PUSH)]
    record = local_tests.read_at(subject.resolved, subject.tree, subject.branch,
                                 subject.binding())[0] if read_here else {}
    rows: list[Row] = []
    for suite in suites:
        tier = reader.as_text(suite.get("tier"))
        name = reader.as_text(suite.get("workflow")) or f"the {tier} suite"
        basis = suite.get("basis")
        if basis == reader.LOCAL_NOT_COVERED:
            found = [Row(name, reader.as_text(suite.get("says")), owed=False)]
        elif basis == reader.LOCAL_BEFORE_PUSH:
            found = _pushed_rows(subject, suite, name)
        else:
            found = _suite_rows(subject, suite, record, name)
        rows.extend(replace(one, label=tier) for one in found)
    return rows, [said] if said else []


def _no_host(operation: str, _arguments: list[str], _root: str | None) -> reader.Block:
    raise scenarios.Unread(f"the kept results are read without the host, and {operation} was asked")


@dataclass(frozen=True)
class _Asked:
    notes: list[str]
    left: list[str]
    reason: str


def _asked_for(answer: reader.Block) -> _Asked:
    left = reader.as_block(answer.get("left_out"))
    names, reason = reader.as_texts(left.get("scenarios")), reader.as_text(left.get("reason"))
    apart = scenarios.not_run(names, reason, reader.as_texts(answer.get("declined")))
    return _Asked([one for one in reader.as_texts(answer.get("reply")) if one not in apart],
                  names, reason)


def _not_run(asked: list[_Asked], ran: dict[str, Row]) -> list[str]:
    owed = {name for name, row in ran.items() if row.owed}
    begun = {scenarios._file(one) for one in owed}  # noqa: SLF001
    left = sorted({one for each in asked for one in each.left
                   if one not in ran and one not in begun
                   and scenarios._file(one.removeprefix(scenarios.REST)) not in owed})  # noqa: SLF001
    reasons = sorted({each.reason for each in asked if each.reason})
    return scenarios.not_run(left, "; ".join(reasons),
                             [name for name, row in ran.items() if not row.owed])


def _scenario_rows(subject: _Subject, item: str) -> tuple[list[Row], str, _Asked]:
    this = scenarios.Pass(subject.resolved, subject.tree, item, None, _no_host,
                          bound=subject.binding())
    answer = scenarios.read(this)
    ours = holder.item_of(subject.branch)
    carried = f" --carried-by {ours}" if ours and not branch_names.ref_is_for_item(
        subject.branch, item) else ""
    produce = _run_here(subject, "scenarios.py", f" --item {item}{carried}")
    notes = _asked_for(answer)
    rows = [Row(one, scenarios.DECLINED, owed=False)
            for one in reader.as_texts(answer.get("declined"))]
    if answer["exit"] == scenarios.NOTHING:
        return rows, reader.as_text(answer.get("why")), notes
    if answer["exit"] == scenarios.STOP:
        rows.append(Row("every end-to-end scenario", reader.as_text(answer.get("why")),
                        produce=f"state `named.cases` on the suite, and then {produce}"))
    missing = reader.as_texts(answer.get("missing"))
    rows += [Row(one, "missing from the commit", produce=f"write it, commit, and then {produce}")
             for one in missing]
    runs = reader.as_blocks(this.record().get("runs"))
    for one in reader.as_blocks(answer.get("results")):
        name, passed = reader.as_text(one.get("scenario")), one.get("state") == ties.PASSING
        last = scenarios._latest(runs, name)  # noqa: SLF001
        at = reader.as_text(last.get("head")) if last is not None else ""
        if one.get("state") is None and at and at != subject.commit:
            rows.append(Row(name, OTHER_COMMIT, None, at, reader.as_text((last or {}).get("where")),
                            produce=produce))
            continue
        rows.append(Row(
            name, local_tests.PASSING if passed else reader.as_text(one.get("said")),
            _count(one.get("executed")), subject.commit if one.get("state") else "",
            reader.as_text(one.get("where")), holds=passed,
            produce=produce if one.get("state") is None else f"mend it, commit, and then {produce}"))
    return rows, "", notes


def _same_command(one: str, other: str) -> bool:
    return reader._normalised_command(one) == reader._normalised_command(other)  # noqa: SLF001


def _planned_check(subject: _Subject, command: str, units: list[Row]) -> tuple[Row, ...]:
    mine = tuple(row for row in units if _same_command(row.test, command))
    if mine:
        return mine
    if subject.resolved.run_checks_locally():
        for check in subject.started():
            if _same_command(reader.as_text(check.get("command")), command) \
                    and check.get("state") != local_checks.NOT_HERE:
                row = _check_row(subject, check)
                if row.result == local_tests.COUNT_UNREAD:
                    row = replace(row, result=NO_COUNT)
                return (row,)
    return (Row(command, ON_THE_HOST),)


def _planned(subject: _Subject, item: str, units: list[Row], ran: dict[str, Row]) -> Planned:
    plan = test_plan.kept(subject.resolved, subject.tree, item)
    if plan is None:
        return Planned(item, why_no_plan=(
            f"No test plan is kept for issue {item}, which an issue the person implemented by hand "
            "has none of."))
    lines: list[Line] = []
    owed_units = tuple(row for row in units if row.owed) or tuple(units)
    for entry in reader.as_blocks(plan.get("criteria")):
        named = f"{reader.as_text(entry.get('id'))}: {reader.as_text(entry.get('text'))}"
        for one in reader.as_blocks(entry.get("scenarios")):
            path = os.path.normpath(reader.as_text(one.get("path")))
            lines.append(Line(named, f"scenario: {reader.as_text(one.get('does'))}; expects "
                              f"{reader.as_text(one.get('expects'))}",
                              (ran.get(path, Row(path, "has no result at this commit")),)))
        for one in reader.as_blocks(entry.get("units")):
            lines.append(Line(named, f"unit test: {reader.as_text(one.get('checks'))}", owed_units
                              or (Row(NONE, "the project states no unit suite to run it"),)))
        for one in reader.as_blocks(entry.get("checks")):
            lines.append(Line(named, f"check, from {reader.as_text(one.get('source'))}",
                              _planned_check(subject, reader.as_text(one.get("command")), units)))
        for one in reader.as_blocks(entry.get("readings")):
            who = reader.as_text(one.get("who"))
            lines.append(Line(named, f"read by a person: {reader.as_text(one.get('at'))}",
                              (Row(NONE, f"left to {who}"),)))
        for key, said in (("no_scenario", "no scenario"), ("reason", "no test")):
            if key in entry:
                lines.append(Line(named, said, (Row(NONE, reader.as_text(entry.get(key))),)))
    return Planned(item, tuple(lines), no_suite=reader.as_text(plan.get("no_suite")))


def _weight(row: Row) -> int:
    if not row.owed:
        return -1
    return (1 if row.holds else 2) if row.commit and row.result != OTHER_COMMIT else 0


def _refusal(kind: str, row: Row) -> str:
    at = f" {row.commit[:12]}" if row.result == OTHER_COMMIT else ""
    return f"{kind} `{row.test}`: {row.result}{at}. To answer it: {row.produce}."


def read(resolved: reader.Config, root: str, branch: str, commit: str, items: list[str]) -> Proof:
    tree = tree_of(root, branch)
    if tree is None:
        return Proof(commit, refusals=(
            f"no tree here is on `{branch}`, so what its tests showed is unread: check it out in a "
            "tree, and take its results there.",))
    stands = ledger.head(tree)
    if stands != commit:
        return Proof(commit, refusals=(
            f"the tree of `{branch}`, {tree}, is at {stands[:12]} and the change is at "
            f"{commit[:12]}: push the branch or bring the tree to that commit, and take the results "
            "there.",), tree=tree)
    try:
        subject = _Subject(resolved.standing_in(tree), ledger.top(tree), branch, commit)
        units, owes_no = _units(subject)
        left_out = _left_out(subject)
        ran: dict[str, Row] = {}
        nothing: list[str] = []
        notes: list[str] = []
        asked: list[_Asked] = []
        for item in items:
            rows, why, noted = _scenario_rows(subject, item)
            asked.append(noted)
            notes += [one if len(items) == 1 else f"Issue {item}: {one}" for one in noted.notes]
            if why and why not in nothing:
                nothing.append(why)
            for row in rows:
                if row.test not in ran or _weight(row) > _weight(ran[row.test]):
                    ran[row.test] = row
        notes += _not_run(asked, ran)
        plans = [_planned(subject, item, units, ran) for item in items] or [
            Planned("", why_no_plan=NO_ISSUE)]
        if not items:
            nothing.append("no issue is behind this change, so none is planned"
                           if subject.resolved.end_to_end()["carried"] is True
                           else "the project states no end-to-end suite")
    except UNREADABLE as error:
        return Proof(commit, refusals=(f"what this change's tests showed could not be read: "
                                       f"{error}",), tree=tree)
    refusals = [_refusal(f"the {row.label} tests", row) for row in units
                if row.owed and not row.holds]
    refusals += [_refusal("the end-to-end scenario", row) for row in ran.values()
                 if row.owed and not row.holds]
    if not any(row.owed for row in ran.values()):
        owes_no += [f"No end-to-end scenario is owed: {why}." for why in nothing]
    return Proof(commit, tuple(units), tuple(ran.values()), tuple(plans), tuple(owes_no),
                 tuple(refusals), tree, tuple(notes), left_out=left_out)


def refused(proof: Proof) -> str:
    return (f"the change is not opened until every test result it owes has passed at "
            f"{proof.commit[:12]} ({CITATION}):\n"
            + "\n".join(f"- {one}" for one in proof.refusals))


def _counted(number: int, what: str) -> str:
    return f"{number} {what}{'' if number == 1 else 's'}"


def summary(proof: Proof) -> str:
    owed_units = [row for row in proof.units if row.owed]
    owed = [_counted(len(owed_units), "unit test run")] if owed_units else []
    owed_scenarios = [row for row in proof.scenarios if row.owed]
    owed += [_counted(len(owed_scenarios), "end-to-end scenario")] if owed_scenarios else []
    if proof.refusals:
        said = f"{_counted(len(proof.refusals), 'test result')} owed did not pass."
    elif owed:
        said = f"every test result this change owes passed: {' and '.join(owed)}."
    else:
        said = "this change owes no test result."
    return " ".join([f"At `{proof.commit}`, {said}", *proof.notes])


def _cells(rows: tuple[Row, ...]) -> list[str]:
    def told(values: list[str]) -> str:
        return values[0] if len(set(values)) == 1 else "; ".join(values)

    return [told([row.test if row.test == NONE else test_results._code(row.test)  # noqa: SLF001
                  for row in rows]),
            told([test_results._cell(row.result) for row in rows]),  # noqa: SLF001
            told([NONE if row.executed is None else str(row.executed) for row in rows]),
            told([f"`{row.commit[:12]}`" if row.commit else NONE for row in rows]),
            told([test_results._cell(row.where) or NONE for row in rows])]  # noqa: SLF001


def _table(first: list[str], rows: list[list[str]]) -> list[str]:
    header = [*first, "Test", "Result", "Executed", "Commit", "Where"]
    return [f"| {' | '.join(header)} |", "|" + "---|" * len(header),
            *[f"| {' | '.join(row)} |" for row in rows], ""]


def _placed(text: str, tree: str) -> str:
    return text.replace(tree, "<the tree of the branch>") if tree else text


def rendered(proof: Proof) -> list[str]:
    out: list[str] = []
    if proof.refusals:
        out += [*[f"- {' '.join(_placed(one, proof.tree).split())}" for one in proof.refusals], ""]
    for plan in proof.plans:
        if plan.why_no_plan:
            out += [plan.why_no_plan, ""]
            continue
        out += [f"The test plan of issue {plan.item}, and what each line showed:", ""]
        out += _table(["Criterion", "Planned"], [
            [test_results._cell(  # noqa: SLF001
                line.criterion if at == 0 or plan.lines[at - 1].criterion != line.criterion
                else line.criterion.split(":", 1)[0]),
             test_results._cell(line.planned), *_cells(line.shown)]  # noqa: SLF001
            for at, line in enumerate(plan.lines)])
        if plan.no_suite:
            out += [f"No end-to-end scenario is planned: {' '.join(plan.no_suite.split())}", ""]
    if proof.units:
        out += ["The unit tests the change affects:", ""]
        out += _table(["Tier"], [[row.label, *_cells((row,))] for row in proof.units])
    if proof.left_out:
        out += ["The checks this change does not run, none of them counted as passed:", "",
                "| Check | Why |", "|---|---|",
                *[f"| {test_results._code(row.test)} | {test_results._cell(row.result)} |"  # noqa: SLF001
                  for row in proof.left_out], ""]
    if proof.notes:
        out += ["The end-to-end scenarios its radius asks for:", "",
                *[f"- {' '.join(one.split())}" for one in proof.notes], ""]
    in_a_plan = {row.test for plan in proof.plans for line in plan.lines for row in line.shown}
    beside = [row for row in proof.scenarios if row.test not in in_a_plan]
    if beside:
        out += ["The end-to-end scenarios it owes beside its plan:", ""]
        out += _table([], [_cells((row,)) for row in beside])
    out += [line for one in proof.owes_no for line in (" ".join(one.split()), "")]
    return out[:-1] if out and not out[-1] else out
