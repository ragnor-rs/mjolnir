#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import shlex
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from unittest import mock

_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import adapter_suites  # noqa: E402
import config as reader  # noqa: E402
import corrections  # noqa: E402
import frozen  # noqa: E402
import ledger  # noqa: E402
import local_checks  # noqa: E402
import local_tests  # noqa: E402
import _ports as port  # noqa: E402
import proof  # noqa: E402
import qa  # noqa: E402
import radius  # noqa: E402
import scenarios  # noqa: E402
import test_plan  # noqa: E402
import ties  # noqa: E402
import _planted_hosts as planted_hosts  # noqa: E402

BRANCH = "feature/1-a-change"
FLOW = "e2e/test_flow.py"
OTHER, THIRD = "e2e/test_other.py", "e2e/test_third.py"
UNIT, FLOWS = "sh affected.sh", "sh scenarios.sh"
AFFECTED: reader.Block = {
    "tier": "unit", "needs": [], "started": "automatic", "selects": "every case",
    "affected": {"command": UNIT}}
PUSHED: reader.Block = {
    "tier": "unit", "needs": [], "started": "automatic", "selects": "every case",
    "workflow": "Units"}
END_TO_END: reader.Block = {
    "tier": "end_to_end", "needs": ["deploy"], "started": "automatic", "selects": "every scenario",
    "named": {"cases": "e2e/*.py", "command": FLOWS}, "starts_copy": True}
PAID: reader.Block = {**END_TO_END, "needs": ["deploy", "money"], "smoke_scenarios": [OTHER]}
RADIUS: reader.Block = {
    "mode": "read", "guarded": ["app/**"], "irreversible": [],
    "uncounted": ["affected.sh", "later.txt"], "dependents": {"small": 5, "large": 50}}


def a_line(**lines: reader.Value) -> reader.Block:
    return {"id": "c1", "text": "it signs in", **lines}


class Change:
    def __init__(self, where: str, *tiers: reader.Block,
                 checks: list[reader.Block] | None = None, follows: bool = False,
                 host: reader.Block | None = None, levels: reader.Block | None = None) -> None:
        more: reader.Block = {"test_tiers": {"carrier": "list", "tiers": [*tiers]}} if tiers else {}
        if follows:
            more["levels"] = {"radius": RADIUS}
        if levels is not None:
            more["levels"] = levels
        self.root = local_checks.a_project(where, checks or [], host, more=more, files={
            name: f"def {Path(name).stem}():\n    pass\n" for name in (OTHER, THIRD)}
            if follows else None)
        self.write("affected.sh", "echo executed 3\n")
        self.write(FLOW, "def test_flow():\n    pass\n")
        self.commit()

    def write(self, name: str, text: str) -> None:
        local_checks.write_in(self.root, name, text)

    def commit(self) -> str:
        local_checks.in_repository(self.root, "add", "-A")
        local_checks.in_repository(self.root, "commit", "-q", "--allow-empty", "-m", "the change")
        return self.head()

    def head(self) -> str:
        return ledger.head(self.root)

    def resolved(self) -> reader.Config:
        return reader.load(self.root)

    def plan(self, *criteria: reader.Block, item: str = "1") -> None:
        directory = Path(ledger.record_store(self.resolved(), self.root)) / test_plan.SUBDIR \
            / ledger.repository_key(self.root) / item
        directory.mkdir(parents=True, exist_ok=True)
        kept: reader.Block = {"format": 1, "item": item, "criteria": [*criteria]}
        (directory / "condition.json").write_text(json.dumps(test_plan.condition_of(
            item, "acceptance", [reader.as_text(one.get("text")) for one in criteria])),
            encoding="utf-8")
        frozen.freeze(str(directory), item, None, kept)
        (directory / test_plan.TESTS).write_text(json.dumps(kept), encoding="utf-8")
        suite = test_plan.suite_of(self.resolved())
        reading = frozen.reading(str(directory), self.root, item, suite,
                                 frozen.TreeFiles(self.root), "main",
                                 tracker=corrections.FakeTracker("the item"))
        frozen.record_texts(str(directory), self.root, reading, suite, "main")

    def was_read(self, read_as: str, item: str = "1") -> None:
        radius.keep_reading(os.path.join(
            ledger.record_store(self.resolved(), self.root), test_plan.SUBDIR,
            ledger.repository_key(self.root), item), {
                "at": "item", "radius": read_as, "because": [f"it was estimated {read_as}"],
                "files": [FLOW], "unread": [], "head": self.head()})

    def declines(self, item: str = "1") -> reader.Block:
        suite = reader.as_blocks(self.resolved().end_to_end()["suites"])[0]
        return scenarios.run(scenarios.Pass(
            self.resolved(), self.root, item, None, proof._no_host,
            scenarios.Asked(refused=reader.as_text(suite["name"]), carried_by="1")))

    def tests(self) -> None:
        local_tests.run(self.resolved(), self.root)

    def pushed_checks(self) -> None:
        local_checks.run(self.resolved(), self.root, [])

    def flows(self, status: int = 0, count: int | None = 5, item: str = "1",
              ran: list[str] | None = None) -> None:
        this = scenarios.Pass(self.resolved(), self.root, item, None, proof._no_host)
        suite = reader.as_blocks(this.resolved.end_to_end()["suites"])[0]
        scenarios._taken(this, suite, ran or [FLOW], FLOWS, this.now(), status, (count, []), "",
                         ties.HERE_RUN, {})

    def documents(self, base: str = "", item: str = "1") -> None:
        import _product_documents_suite  # noqa: PLC0415

        _product_documents_suite.plant(self.resolved(), self.root, item,
                                       base or _product_documents_suite.HOST_BASE)

    def proven(self, *items: str, no_item: bool = False) -> proof.Proof:
        return qa.proven_at(self.resolved(), [*items], self.root, no_item)[1]

    def section(self, *items: str, no_item: bool = False) -> str:
        return qa.section(*qa.proven_at(self.resolved(), [*items], self.root, no_item))

    def sections(self, *items: str, no_item: bool = False) -> dict[str, str]:
        return qa.sections(*qa.proven_at(self.resolved(), [*items], self.root, no_item))

    def asked(self, body: str, *items: str, no_item: bool = False) -> tuple[bool, str]:
        answers, proven = qa.proven_at(self.resolved(), [*items], self.root, no_item)
        verdict = qa.ask(answers, proven, body, self.head(), self.head(), True)
        return verdict["put"] is True, "\n".join(reader.as_texts(verdict["withdrawn"]))


def rows_of(section: str, first: str) -> list[list[str]]:
    import qa_batch  # noqa: PLC0415

    return [qa_batch._cells(line) for line in section.splitlines() if line.startswith(f"| {first}")]


def self_test() -> int:
    failures: list[str] = []

    def check(name: str, ok: bool, detail: object = "") -> None:
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        if not ok:
            failures.append(name)

    with tempfile.TemporaryDirectory() as made:
        scratch = os.path.realpath(made)
        count = [0]

        def a_change(*tiers: reader.Block, checks: list[reader.Block] | None = None,
                     host: reader.Block | None = None,
                     levels: reader.Block | None = None) -> Change:
            count[0] += 1
            return Change(os.path.join(scratch, str(count[0])), *tiers, checks=checks, host=host,
                          levels=levels)

        print("What the unit tests a change affects have shown (§ 7):")
        one = a_change(AFFECTED)
        proven = one.proven()
        check("⛔ a run nobody took is refused, naming the command that takes it",
              len(proven.refusals) == 1 and "no result at this commit" in proven.refusals[0]
              and "local_tests.py run" in proven.refusals[0], proven)
        one.tests()
        proven = one.proven()
        check("a run that passed at the commit holds, with its count, its commit and its place",
              not proven.refusals and [(row.test, row.result, row.executed, row.commit, row.where)
                                       for row in proven.units]
              == [(UNIT, "passing", 3, one.head(), ties.HERE_RUN)], proven)
        one.write("loose.txt", "x\n")
        check("an edit beside the commit does not move what the commit showed",
              not one.proven().refusals, one.proven())
        earlier = one.head()
        one.commit()
        proven = one.proven()
        check("⛔ one taken at another commit is refused, naming that commit",
              len(proven.refusals) == 1 and proof.OTHER_COMMIT in proven.refusals[0]
              and earlier[:12] in proven.refusals[0], proven)
        for label, script, fragment in (
                ("failed", "echo executed 3\nexit 1\n", "failing"),
                ("executed nothing", "echo executed 0\n", "executed nothing"),
                ("printed no count", "echo done\n", "executed N")):
            one.write("affected.sh", script)
            one.commit()
            one.tests()
            proven = one.proven()
            check(f"⛔ one that {label} is refused",
                  len(proven.refusals) == 1 and fragment in proven.refusals[0], proven)
        one.write("affected.sh", "echo affects no test\n")
        one.commit()
        one.tests()
        check("a change that affects no test holds, in those words",
              not one.proven().refusals and "affects no test" in one.section(), one.section())

        nothing = a_change()
        check("a project with no suite owes nothing, and the section says so",
              not nothing.proven().refusals and "owes no test result" in nothing.section()
              and "No test tier is carried" in nothing.section(), nothing.section())
        no_way = a_change({key: value for key, value in AFFECTED.items() if key != "affected"})
        check("⛔ a suite with no way to run here is refused, naming the key to state",
              "affected.command" in "".join(no_way.proven().refusals), no_way.proven())

        print("A suite the checks before a push run:")
        units = [local_checks.a_check("Units", UNIT),
                 local_checks.a_check("Lint", "echo sound")]
        two = a_change(PUSHED, checks=units)
        check("⛔ not run yet is refused, naming the command that runs it",
              "local_checks.py run" in "".join(two.proven().refusals), two.proven())
        two.pushed_checks()
        proven = two.proven()
        check("passed at the commit it holds, with the count its output printed",
              not proven.refusals and [row.executed for row in proven.units] == [3], proven)
        kept = local_checks.record_path(two.resolved(), two.root, ledger.binding(
            two.root, ledger.config_digest(two.resolved())))
        older = Path(kept).read_text(encoding="utf-8")
        loaded: object = json.loads(older)
        record = reader.as_block(reader.as_value(loaded))
        for entry in reader.as_block(record["checks"]).values():
            reader.as_block(entry).pop("executed", None)
        Path(kept).write_text(json.dumps(record), encoding="utf-8")
        check("⛔ a record that keeps no count does not hold",
              len(two.proven().refusals) == 1, two.proven())
        two.pushed_checks()
        check("and the next pass runs that check again, once", not two.proven().refusals,
              two.proven())
        again = local_checks.run(two.resolved(), two.root, [])
        check("while a pass whose count is kept is not run again",
              reader.as_block(again.get("pass")).get("ran") == 0, again.get("pass"))
        stands: object = json.loads(Path(kept).read_text(encoding="utf-8"))
        record = reader.as_block(reader.as_value(stands))
        for entry in reader.as_block(record["checks"]).values():
            reader.as_block(entry)["reused"] = "e" * 40
        Path(kept).write_text(json.dumps(record), encoding="utf-8")
        check("a result that stands from an earlier commit holds, and its row shows that commit",
              not two.proven().refusals
              and {row.commit for row in two.proven().units} == {"e" * 40}
              and "not run again, since nothing it read has changed" in two.section()
              and "e" * 12 in two.section(), two.section())
        two.write("affected.sh", "exit 1\n")
        two.commit()
        two.pushed_checks()
        check("⛔ a failed one is refused", "failing" in "".join(two.proven().refusals), two.proven())
        absent = a_change(PUSHED, checks=[local_checks.a_check("Units", "a-tool-nobody-has")])
        absent.pushed_checks()
        check("⛔ one this machine cannot run is refused rather than left to the host",
              "is not installed" in "".join(absent.proven().refusals), absent.proven())
        beside = a_change(PUSHED, checks=[local_checks.a_check("Units", UNIT, paths=["docs/**"])])
        check("one this change does not start is not owed, and is shown with its reason",
              not beside.proven().refusals and "not started by this change" in beside.section(),
              beside.section())

        def ran() -> int:
            return 0

        def printed(suites: dict[tuple[str, str], object]) -> str:
            import contextlib  # noqa: PLC0415
            import io  # noqa: PLC0415

            said = io.StringIO()
            one_port: dict[str, object] = {"a": None}
            with (mock.patch.object(adapter_suites, "installed_suites", return_value=suites),
                  mock.patch.object(port, "surface_ports", return_value=one_port),
                  contextlib.redirect_stdout(said)):
                adapter_suites.main([])
            return said.getvalue()

        check("the adapter suites print how many ran, and one with no suite is not counted",
              qa.counts(printed({("a", "x"): ran, ("a", "y"): ran, ("a", "z"): None}))[0] == 2)

        print("The end-to-end scenarios of a plan:")
        flow: reader.Block = {"does": "signs in", "expects": "is in", "path": FLOW}
        three = a_change(AFFECTED, END_TO_END)
        three.plan(
            a_line(scenarios=[flow], units=[{"checks": "a half is rounded", "critical": "money"}],
                   checks=[{"command": "a-host-check", "source": "the workflows"}]),
            {**a_line(readings=[{"who": "the designer", "at": "the spacing"}],
                      no_scenario="spacing is judged by eye"), "id": "c2", "text": "it looks right"},
            {**a_line(reason="nothing here can show it"), "id": "c3", "text": "it is calm"})
        three.tests()
        refusals = three.proven().refusals
        check("⛔ one with no result is refused, naming the command and the issue",
              len(refusals) == 1 and FLOW in refusals[0]
              and "scenarios.py run --item 1" in refusals[0], refusals)
        three.write("affected.sh", "exit 1\n")
        three.commit()
        three.tests()
        refusals = three.proven().refusals
        check("⛔ with several owed results not passing, each is named with its command",
              len(refusals) == 2 and "local_tests.py run" in refusals[0]
              and "scenarios.py run" in refusals[1], refusals)
        three.write("affected.sh", "echo executed 3\n")
        three.commit()
        three.tests()
        for label, status, printed_count, fragment in (
                ("failed", 1, 5, "failed at"), ("executed nothing", 0, 0, "executed nothing"),
                ("printed no count", 0, None, "no readable count")):
            three.flows(status, printed_count)
            refusals = three.proven().refusals
            check(f"⛔ a scenario that {label} is refused",
                  len(refusals) == 1 and fragment in refusals[0], refusals)
        three.flows()
        check("once each passed, nothing is refused", not three.proven().refusals, three.proven())

        section = three.section()
        at = f"`{three.head()[:12]}`"
        lines = rows_of(section, "c")
        check("the section has a row for each planned line, in the plan's order, with its test, "
              "result, count, commit and place",
              [row[1:] for row in lines] == [
                  ["scenario: signs in; expects is in", f"`{FLOW}`", "passing", "5", at,
                   ties.HERE_RUN],
                  ["unit test: a half is rounded", f"`{UNIT}`", "passing", "3", at, ties.HERE_RUN],
                  ["check, from the workflows", "`a-host-check`", proof.ON_THE_HOST, "—", "—", "—"],
                  ["read by a person: the spacing", "—", "left to the designer", "—", "—", "—"],
                  ["no scenario", "—", "spacing is judged by eye", "—", "—", "—"],
                  ["no test", "—", "nothing here can show it", "—", "—", "—"]], lines)
        check("a criterion's words stand on its first row, and its later rows carry its id alone",
              [row[0] for row in lines] == ["c1: it signs in", "c1", "c1", "c2: it looks right",
                                            "c2", "c3: it is calm"], lines)
        check("and opens on the commit and whether every owed result passed",
              three.head() in section.splitlines()[0]
              and "every test result this change owes passed" in section.splitlines()[0], section)
        check("rendering twice from the same records gives the same text",
              section == three.section())
        three.flows(count=9)
        check("a changed record changes its row",
              rows_of(three.section(), "c")[0][4] == "9", three.section())

        print("The merge offer, after a push:")
        body = qa.write_into("# A change\n", three.sections())
        check("with every owed result shown at the head, it is put", three.asked(body)[0],
              three.asked(body))
        edited = body.replace("| 9 |", "| 10 |", 1)
        check("⛔ one figure changed by hand withholds it",
              edited != body and not three.asked(edited)[0]
              and "written by hand" in three.asked(edited)[1], three.asked(edited))
        three.write("more.txt", "a fix\n")
        three.commit()
        put, why = three.asked(body)
        check("⛔ a fix makes each result out of date, and each is named",
              not put and UNIT in why and FLOW in why and why.count(proof.OTHER_COMMIT) == 2, why)
        three.tests()
        three.flows()
        put, why = three.asked(body)
        check("⛔ with the results taken again and the section not, it is still withheld",
              not put and "is not what the kept records render" in why, why)
        body = qa.write_into(body, three.sections())
        check("with both done at the new commit it is put", three.asked(body)[0], three.asked(body))
        calls: list[list[str]] = []

        def on_host() -> bool:
            answers = planted_hosts._a_host(head=three.head())

            def host(args: list[str], timeout: int) -> tuple[int, str]:
                calls.append(args)
                return answers(args, timeout)

            return qa.asked(three.resolved(), [], three.root, body, "an-owner/a-repository#7",
                            three.head(), host)["put"] is True

        three.documents()
        put_first = on_host()
        three.flows(status=1)
        failed_put = on_host()
        three.commit()
        moved_put = on_host()
        writes = {"create", "edit", "close", "merge", "comment", "review", "ready", "-X",
                  "--method", "-f", "-F", "--input"}
        check("⛔ a failed result and an out-of-date one each withhold it, and nothing is written to "
              "the host, so the change stays open",
              put_first and not failed_put and not moved_put and bool(calls)
              and not any(writes & set(args) for args in calls), calls)
        three.tests()
        three.flows(status=1)
        put, why = three.asked(qa.write_into(body, three.sections()))
        check("⛔ a failed result withholds it, however the section is rendered",
              not put and "failed at" in why, why)

        print("A change with no plan:")
        four = a_change(AFFECTED)
        check("⛔ with no issue behind it, it still owes its unit tests",
              len(four.proven(no_item=True).refusals) == 1, four.proven(no_item=True))
        four.tests()
        check("and once they passed the section says that no issue is behind it",
              not four.proven(no_item=True).refusals
              and proof.NO_ISSUE in four.section(no_item=True), four.section(no_item=True))
        check("an issue with no plan kept is shown as having none",
              not four.proven().refusals and "No test plan is kept for issue 1" in four.section()
              and proof.NO_ISSUE not in four.section(), four.section())

        def stopped(call: Callable[[], object]) -> str:
            try:
                call()
            except qa.QAError as error:
                return str(error)
            return ""

        four.plan(a_line(reason="nothing can"))
        check("⛔ stated to have no issue, on a branch of one that keeps a plan, is refused",
              "issue 1's" in stopped(lambda: four.proven(no_item=True)))
        local_checks.in_repository(four.root, "checkout", "-q", "-b", "release-notes")
        check("⛔ a branch that names no issue, with neither stated, is refused with both flags",
              "--item" in stopped(four.proven) and "--no-item" in stopped(four.proven))
        elsewhere = proof.read(four.resolved(), four.root, BRANCH, four.head(), [])
        check("⛔ a branch no tree here is on is refused", "no tree here is on"
              in "".join(elsewhere.refusals), elsewhere)
        moved_on = proof.read(four.resolved(), four.root, "release-notes", "a" * 40, [])
        check("⛔ and so is a tree at another commit than the change's",
              "a" * 12 in "".join(moved_on.refusals), moved_on)

        print("One value for one result, where a ledger is kept:")
        five = a_change(AFFECTED, END_TO_END)
        five.plan(a_line(scenarios=[flow]))
        five.tests()
        five.flows()

        def answered(command: str, reading: str, executed: int) -> reader.Block:
            return {"item": "1", "at": {"head": five.head()}, "open": [], "refused": [],
                    "holds": True, "critic": {
                        "confirmed": True,
                        "dormant": [{"id": "f1", "claim": "a finding", "dormancy": "rare"}]},
                    "criteria": [{"id": "c1", "text": "it signs in", "reading": reading,
                                  "evidence": {"command": command, "executed": executed}}]}

        def both(command: str, reading: str = "passing", executed: int = 1) -> str:
            proven = five.proven()
            return qa.section([qa.reconciled(answered(command, reading, executed), proven)], proven)

        by_flow = f"python3 scenarios.py read --item 1 --scenario {shlex.quote(FLOW)}"
        shown = both(by_flow)
        check("the ledger's criterion and the critic's finding are still shown",
              "c1: it signs in" in shown and "dormant finding f1" in shown, shown)
        ledger_row = next(row for row in rows_of(shown, "c1") if len(row) == 5)
        check("a scenario the ledger reads too has one count, the test record's",
              ledger_row[3] == "5" and rows_of(shown, "c1")[1][4] == "5", shown)
        unit_row = rows_of(both(UNIT, executed=8), "c1")[0]
        check("and so has a unit run", unit_row[3] == "3", unit_row)
        five.flows(status=1)
        contradicted = both(by_flow)
        stale_row = rows_of(contradicted, "c1")[0]
        check("⛔ a reading the test record contradicts is out of date, with no second count",
              stale_row[1].startswith("stale") and stale_row[3] == "—", contradicted)

        def unread(answer: reader.Block, _proven: proof.Proof) -> reader.Block:
            return answer

        five.flows()
        with mock.patch.object(qa, "reconciled", unread):
            planted = rows_of(both(by_flow), "c1")
        check("⛔ planted: with the reading left as the ledger has it, two counts would be shown",
              planted[0][3] == "1" and planted[1][4] == "5", planted)

        def a_constant(_value: reader.Value) -> int:
            return 77

        five.flows(count=9)
        recorded = rows_of(five.section(), "c1")[0][4]
        with mock.patch.object(proof, "_count", a_constant):
            check("⛔ planted: a count no longer taken from the record is seen in its row",
                  recorded == "9" and rows_of(five.section(), "c1")[0][4] != "9")
        old = {**answered(UNIT, "stale", 8), "holds": False}
        proven = five.proven()
        check("a reading that was out of date already shows no count beside the record's",
              rows_of(qa.section([qa.reconciled(old, proven)], proven), "c1")[0][3] == "—")

        print("Several issues on one change, and an issue named another way:")
        six = a_change(AFFECTED, END_TO_END)
        for item in ("1", "2"):
            six.plan(a_line(scenarios=[flow]), item=item)
        six.tests()
        six.flows()
        six.flows(status=1, item="2")
        refusals = six.proven("1", "2").refusals
        check("⛔ a scenario that passed for one issue and failed for the other is refused",
              len(refusals) == 1 and "failed at" in refusals[0], refusals)
        other = a_change(AFFECTED, END_TO_END)
        other.plan(a_line(scenarios=[flow]), item="2")
        other.tests()
        refusals = other.proven("2").refusals
        check("⛔ a second issue's scenario is refused with a command its branch admits",
              len(refusals) == 1 and "--item 2 --carried-by 1" in refusals[0], refusals)
        keyed = "-".join(("PROJ", "1"))
        seven = a_change(AFFECTED, END_TO_END)
        seven.plan(a_line(scenarios=[flow]), item=keyed)
        seven.tests()
        refusals = seven.proven().refusals
        check("⛔ a plan kept under a keyed name is found from a branch carrying its number alone",
              len(refusals) == 1 and f"--item {keyed}" in refusals[0], refusals)
        check("⛔ and `--no-item` is refused on that branch",
              keyed in stopped(lambda: seven.proven(no_item=True)))
        eight = a_change(AFFECTED)
        ledger.init(ledger.path_for(eight.resolved(), eight.root, "1"), "1", ["it signs in"])
        check("⛔ and on the branch of an issue that keeps a ledger and no plan",
              "criteria ledger" in stopped(lambda: eight.proven(no_item=True)))

        print("What is owed is read from the commit, and each result keeps its own:")
        nine = a_change(END_TO_END)
        stated = Path(nine.root) / ".claude" / "mjolnir.yaml"
        written: object = json.loads(stated.read_text(encoding="utf-8"))
        settings = reader.as_block(reader.as_value(written))
        settings["e2e_register"] = {
            "carrier": "file", "suite": "e2e", "cases": "*.py", "register": "docs/e2e.md",
            "heading": "Scenarios", "exemptions": "Uncovered", "judged": ["app"],
            "covers": "Covers"}
        heading = "# E2E\n\n## Scenarios\n\n| Scenario | Covers |\n|---|---|\n"
        stated.write_text(json.dumps(settings), encoding="utf-8")
        nine.write("docs/e2e.md", f"{heading}| `{FLOW}` | `app` |\n")
        nine.write("app/more.txt", "x\n")
        nine.commit()
        before = nine.proven().refusals
        nine.write("docs/e2e.md", heading)
        check("⛔ a register edited beside the commit drops no scenario the commit owes",
              len(before) == 1 and FLOW in before[0] and nine.proven().refusals == before,
              nine.proven())
        ten = a_change(AFFECTED, END_TO_END)
        ten.plan(a_line(scenarios=[{**flow, "path": f"./{FLOW}"},
                                   {**flow, "path": "e2e/absent.py"}]))
        ten.tests()
        ten.flows()
        refusals = ten.proven().refusals
        check("⛔ one missing scenario is refused alone, and one that passed is not hidden by it",
              len(refusals) == 1 and "e2e/absent.py" in refusals[0], refusals)
        check("a path written with `./` shows the result its scenario has",
              rows_of(ten.section(), "c1")[0][3] == "passing"
              and "beside its plan" not in ten.section(), ten.section())

        print("What the change's radius asks for, and what was not run for it:")

        def follows(name: str, *tiers: reader.Block) -> Change:
            made_here = Change(os.path.join(scratch, name), *tiers, follows=True)
            made_here.plan(a_line(scenarios=[flow]))
            made_here.tests()
            return made_here

        wide = follows("wide", AFFECTED, PAID)
        wide.was_read("medium")
        refusals = wide.proven().refusals
        check("⛔ each scenario of a medium change's smoke set is owed beside its own",
              len(refusals) == 2 and FLOW in "".join(refusals) and OTHER in "".join(refusals),
              refusals)
        wide.declines()
        refusals = wide.proven().refusals
        check("⛔ after a no to the wider run the small row still holds the opening",
              len(refusals) == 1 and FLOW in refusals[0], refusals)
        wide.flows()
        proven, shown = wide.proven(), wide.section()
        declined_row = rows_of(shown, f"`{OTHER}`")
        check("⛔ and once it passed the declined one is shown as not run, never as passed",
              not proven.refusals and proven.declined() == (OTHER,) and len(declined_row) == 1
              and declined_row[0][1] == scenarios.DECLINED and declined_row[0][3] == "—", shown)
        check("⛔ nor is it counted among what passed", "1 end-to-end scenario." in shown
              and "2 end-to-end" not in shown, shown)
        check("the one the radius left out is counted as not run, with the reason, in the summary "
              "and in the section", shown.count(
                  f"Not run: 1 scenario, since a medium radius does not ask for it: {THIRD}::") == 2,
              shown)
        wide.plan(a_line(scenarios=[{**flow, "path": OTHER}]), item="2")
        check("⛔ one declined for an issue and owed by another's plan is owed",
              any(OTHER in one for one in wide.proven("1", "2").refusals),
              wide.proven("1", "2"))
        wide.flows(item="2", ran=[OTHER, THIRD])
        merged = wide.proven("1", "2")
        check("⛔ and once it passed there no line says that it did not run",
              not merged.refusals and not any("Not run" in one for one in merged.notes), merged)
        bare = follows("bare", AFFECTED, END_TO_END)
        bare.was_read("medium")
        bare.flows()
        shown = bare.section()
        check("⛔ a missing smoke set is said in the summary and in the section, and not as passed",
              not bare.proven().refusals and shown.count("No smoke set is stated for") == 2
              and shown.count("that is not a pass") == 2, shown)
        grown = follows("grown", AFFECTED, END_TO_END)
        grown.flows()
        small = grown.proven()
        grown.write("app/rights.txt", "x\n")
        grown.commit()
        grown.tests()
        grown.flows()
        refusals = grown.proven().refusals
        check("⛔ a fix that makes a small change large leaves the smaller run short of the merge",
              not small.refusals and len(refusals) == 2 and OTHER in "".join(refusals)
              and THIRD in "".join(refusals), (small, refusals))
        grown.flows(ran=[OTHER, THIRD])
        check("until every scenario passed at that commit", not grown.proven().refusals,
              grown.proven())
        blind = follows("blind", AFFECTED, {
            key: value for key, value in END_TO_END.items() if key not in ("named", "starts_copy")})
        blind.was_read("large")
        refusals = blind.proven().refusals
        check("⛔ a large change whose scenarios cannot be listed is refused, naming what to state",
              "named.cases" in "".join(refusals), refusals)

        print("One command of several workflows, and a workflow of several commands:")
        shared = a_change(PUSHED, checks=[
            local_checks.a_check("Units", UNIT, paths=["docs/**"]),
            local_checks.a_check("Everything", UNIT)])
        shared.pushed_checks()
        check("a suite whose shared check runs for another workflow alone is not owed, and says so",
              not shared.proven().refusals and "for another workflow" in shared.section(),
              shared.section())
        every: list[reader.Value] = ["push -> main"]
        by_radius: reader.Block = {"radius": {
            "mode": "read", "guarded": ["guard.txt"], "irreversible": [],
            "uncounted": [".claude/**"], "dependents": {"small": 9, "large": 99}}}
        for here in (True, False):
            apart = a_change(PUSHED if here else AFFECTED, levels=by_radius, checks=[
                local_checks.a_check("Units", UNIT if here else "echo whole"),
                local_checks.a_check("Far", "echo far", triggers=[
                    {"trigger": "pull_request -> *", "paths": ["far.txt"]}, *every]),
                local_checks.a_check("Near", "echo near", triggers=[
                    {"trigger": "pull_request -> *", "paths": ["**"]}, *every])],
                host={"run_checks_locally": here,
                      "selection": {"mode": "radius", "watched_by_all": ["guard.txt"]}})
            if here:
                apart.pushed_checks()
            else:
                apart.tests()
            far = [line for line in apart.section().splitlines() if "Far" in line]
            check("a check the change leaves out has a row saying it was not run, with the radius "
                  "and the reason" + ("" if here else ", where no check runs here"),
                  len(far) == 1 and "not run" in far[0] and "radius is small" in far[0]
                  and "no file" in far[0] and "passing" not in far[0], apart.section())
            check("and is neither owed nor a refusal, and one that runs has no such row",
                  not apart.proven().refusals and "Near" not in "".join(
                      row.test for row in apart.proven().left_out), apart.proven())
        jobs = a_change(PUSHED, checks=[{
            "workflow": "Units", "triggers": local_checks.ON_EVERY_CHANGE, "jobs": [
                {"job": "lint", "mirrors": "echo sound"}, {"job": "cases", "mirrors": UNIT}]}])
        jobs.pushed_checks()
        check("a command that prints no count passes beside one that counted",
              not jobs.proven().refusals and proof.NO_COUNT in jobs.section(), jobs.section())
        jobs.write("affected.sh", "echo done\n")
        jobs.commit()
        jobs.pushed_checks()
        check("⛔ and with none that counted, each is refused",
              len(jobs.proven().refusals) == 2, jobs.proven())
        based = a_change(AFFECTED)
        local_checks.in_repository(based.root, "update-ref", "-d", "refs/remotes/origin/main")
        based.tests()
        refusals = based.proven().refusals
        check("⛔ a suite not established here is refused with what to settle, not the run alone",
              len(refusals) == 1 and "settle what it names" in refusals[0], refusals)

        print("The section on an outward surface, and the commands a change with no issue takes:")
        check("⛔ a refusal shown in the section names no path of this machine",
              one.root not in other.section("2") and other.root not in other.section("2"),
              other.section("2"))
        loose = a_change(AFFECTED, END_TO_END)
        local_checks.in_repository(loose.root, "checkout", "-q", "-b", "version-notes")
        loose.tests()
        check("with no issue behind it, the section says why no scenario is owed",
              "No end-to-end scenario is owed" in loose.section(no_item=True),
              loose.section(no_item=True))
        file = os.path.join(scratch, "body.md")
        Path(file).write_text("# A change\n", encoding="utf-8")

        def command(*argv: str) -> int:
            import contextlib  # noqa: PLC0415
            import io  # noqa: PLC0415

            with (contextlib.redirect_stdout(io.StringIO()),
                  contextlib.redirect_stderr(io.StringIO())):
                return qa.main(["--skills-root", loose.root, *argv, "--root", loose.root],
                               host=planted_hosts._a_host(head=loose.head()))

        ask = ("ask", "--body", file, "--head", loose.head(), "--change", "an-owner/a-repository#7")
        check("⛔ `render` and `ask` with no issue stated either way are refused",
              command("render") == 1 and command(*ask) == 1)
        check("with `--no-item` the section is written, and the ask is put over it",
              command("render", "--no-item", "--into", file) == 0
              and proof.NO_ISSUE in Path(file).read_text(encoding="utf-8")
              and command(*ask, "--no-item") == 0)

    print(f"{'FAILED' if failures else 'passed'}: {len(failures)} failure(s).")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
