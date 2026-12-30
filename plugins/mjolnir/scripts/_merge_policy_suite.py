from __future__ import annotations

import contextlib
import io
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _merge_record as merge_record  # noqa: E402
import config as reader  # noqa: E402
import critic  # noqa: E402
import host_checks  # noqa: E402
from globs import glob as glob  # noqa: E402
from merge_policy import (  # noqa: E402
    ASK, AUTO, CRITIC_TYPE, END_TO_END, GATE_GREEN, GITHUB, HUMAN, HostRun, ItemState, KEPT,
    MERGED, MODE_KEY, QA_USE, READINGS, Reading, Reads, Unreadable, _expected, _item_state,
    _moved_settings, critic_file, critic_ran, decide, done_reading, end_to_end_reading, ended_on,
    has_suite, hook, kept_answer, main, mode_of, record_answer, write,
)


class _Settings:
    """A configuration stand-in: the dotted keys the policy reads, and nothing else."""

    skills_root = ""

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
            printing: str = "", runs: list[reader.Block] | None = None,
            edited: str | None = None) -> HostRun:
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
        if args[:2] == ["run", "list"]:
            listed: list[reader.Block] = runs or []
            return 0, json.dumps(listed)
        if args[:2] == ["api", "graphql"] and any("lastEditedAt" in arg for arg in args):
            last: reader.Block = {"data": {"repository": {"pullRequest": {
                "lastEditedAt": edited}}}}
            return 0, json.dumps(last)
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
                    sections: dict[str, str] | None = None,
                    documents: Callable[[str], list[str]] | None = None,
                    declined: tuple[str, ...] = (), notes: tuple[str, ...] = (),
                    entries: tuple[dict[str, object], ...] = (),
                    settle: Callable[[str, str], reader.Block] | None = None,
                    type_check: reader.Block | None = None,
                    settings_moved: Callable[[str], str] = lambda _base: "",
                    others: tuple[reader.Block, ...] = ()) -> reader.Block:
            return decide(config or _a_config(), "an-owner/a-repo#7", ItemState(
                answer if answer is not None else _held_answer(),
                bundle if bundle is not None else _a_bundle(), tree_head, store, "repo-key",
                tied, ties_unread, no_ledger, unproven, items, sections or {}, documents,
                declined, notes, entries, others),
                host or _a_host(), performance_why, settle, type_check, settings_moved)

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
            shown = decided(host=_a_host(state={"body": body}), sections={"Evidence": rendered}, items=("7",))
            check_that(f"a body whose section is {name} "
                       + ("is admitted" if admits else "falls back, naming it"),
                       shown.get("admits") is admits
                       and (admits or "`Evidence`" in why(shown, "bundle")), str(shown))
        import choices  # noqa: PLC0415

        listed: dict[str, object] = {"id": "d1", "choice": "How long it stays fresh",
                                     "taken": "An hour", "others": [{"option": "A day", "cost": "x"}]}
        reviewed = {"as": choices.HOLDS, "head": HEAD}
        answered = {"option": "A day", "stands": False, "head": HEAD, "by": "a-person", "given": "x"}
        for name, entry, admits, wanted in (
                ("the review read as holding", {**listed, "reading": reviewed}, True, ""),
                ("the review has not read", listed, False, "has not read"),
                ("read at an earlier commit", {**listed, "reading": {**reviewed, "head": OTHER}},
                 False, "has not read"),
                ("the review failed", {**listed, "reading": {
                    **reviewed, "as": choices.FAILS, "line": "subject", "why": "a flag"}}, False,
                 "the person's to decide"),
                ("the person overturned", {**listed, "reading": reviewed, "answer": answered}, False,
                 "A day")):
            one = decided(entries=(entry,))
            check_that(f"a listed choice {name} " + ("holds no merge" if admits else "falls back"),
                       one.get("admits") is admits and wanted in why(one, "bundle"), str(one))
            check_that("and the answer names it", "How long it stays fresh" in str(
                one.get("choices")), str(one.get("choices")))
        check_that("a change with no listed choice carries no line about them",
                   "choices" not in decided(), "")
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

        for ended in ("SKIPPED", "NEUTRAL"):
            idle = decided(host=_a_host(state={"statusCheckRollup": [
                {"name": "One job", "workflowName": "Suite", "status": "COMPLETED",
                 "conclusion": ended}]}))
            check_that(f"a stated workflow whose every job ended {ended} is no pass, and is named",
                       idle.get("admits") is False and "Suite" in why(idle, "done")
                       and "not a pass" in why(idle, "done"), why(idle, "done"))
        partly_ran = _a_host(state={"statusCheckRollup": [
            {"name": name, "workflowName": "Suite", "status": "COMPLETED", "conclusion": ended}
            for name, ended in (("build", "SUCCESS"), ("test", "SKIPPED"))]})

        def by_jobs(**of_test: reader.Value) -> reader.Block:
            stated: list[reader.Value] = [{"job": "build", "mirrors": "make build"},
                                          {"job": "test", "mirrors": "make test", **of_test}]
            return decided(host=partly_ran, config=_a_config(
                host__checks=[{"workflow": "Suite", "jobs": stated}]))

        owed = by_jobs()
        check_that("a stated job that was skipped beside one that passed is no pass, and is named",
                   owed.get("admits") is False and "`test` job of `Suite`" in why(owed, "done"),
                   why(owed, "done"))
        watched = by_jobs(paths=["docs/**"])
        check_that("nor is one whose stated paths the change touches",
                   watched.get("admits") is False and "`test`" in why(watched, "done"),
                   why(watched, "done"))
        check_that("and one whose stated paths the change leaves alone was never owed",
                   by_jobs(paths=["another-tree/**"]).get("admits") is True)
        chooses: list[reader.Value] = [
            {"trigger": "pull_request -> *", "paths": ["src/**"]}, "push -> main"]
        stepped: list[reader.Value] = [
            {"job": "all", "step": name, "mirrors": f"make {name}",
             "watches": {"paths": [read]}}
            for name, read in (("Of documents", "docs/**"), ("Of code", "src/**"))]

        def by_choice(files: list[str], at_head: list[str], base: str = "main",
                      **more: reader.Value) -> reader.Block:
            checks: list[reader.Value] = [
                {"workflow": "Suite", "mirrors": "make suite",
                 "triggers": ["pull_request -> *", "push -> main"]},
                {"workflow": "Code", "mirrors": "make code", "triggers": chooses},
                {"workflow": "Shared", "triggers": ["pull_request -> *", "push -> main"],
                 "jobs": stepped}]
            example = reader.load_text((HERE.parent / "config" / "examples" / "none.yaml").read_text(
                encoding="utf-8"), ".").data
            planted: reader.Block = {
                **example,
                "host": {**reader.as_block(example["host"]), "kind": GITHUB,
                         "repo": "an-owner/a-repo", "checks": checks,
                         "selection": {"mode": "radius", "watched_by_all": ["guard.txt"]}},
                "levels": {"radius": {"mode": "read", "guarded": ["guard.txt"],
                                      "irreversible": []}},
                "done": [],
                "merge": {"mode": AUTO, "tiers": [{"name": "any", "paths": ["**"],
                                                   "max_changed_lines": 40,
                                                   "max_deleted_lines": 10}]},
                **more}
            stated = reader.load_text(json.dumps(planted), ".")
            rollup: list[reader.Value] = [
                {"__typename": "CheckRun", "name": name, "workflowName": name,
                 "status": "COMPLETED", "conclusion": "SUCCESS"} for name in at_head]
            listed: list[reader.Block] = [
                {"filename": name, "additions": 1, "deletions": 0, "status": "modified"}
                for name in files]
            step_left: reader.Block = {"settled": True, "runs": [
                {"workflow": "Shared", "reading": host_checks.GREEN, "checks": [
                    {"check": "Of documents", "reading": host_checks.GREEN},
                    {"check": "Of code", "reading": host_checks.NEVER_STARTED,
                     "because": "not run: its step was skipped"}]}]}
            return reader.as_block(reader.as_block(decide(
                stated, "an-owner/a-repo#1", ItemState(
                    _held_answer(), _a_bundle(), HEAD, "", ""), _a_host(files=listed, state={
                    "statusCheckRollup": rollup, "baseRefName": base}),
                settle=lambda _head, _number: step_left)["readings"])["done"])

        apart = by_choice(["docs/a.md"], ["Suite", "Shared"])
        check_that("a workflow and a step the change's paths leave out do not hold the merge, and "
                   "both are named", apart.get("admits") is True
                   and apart.get("left_out") == ["Code", "Of code"], str(apart))
        check_that("and the record of the merge names them as not expected", "not expected" in
                   record_answer({"readings": {"done": apart}})
                   and "Code, Of code" in record_answer({"readings": {"done": apart}}))
        there = by_choice(["docs/a.md"], ["Suite", "Shared", "Code"])
        check_that("a workflow left out that ran all the same is not named as left out",
                   there.get("admits") is True and there.get("left_out") == ["Of code"], str(there))
        for named, files, at_head, base in (
                ("a workflow the change's paths select, with no run", ["src/a.py"],
                 ["Suite", "Shared"], "main"),
                ("a step the change's paths select, not run", ["src/a.py"],
                 ["Suite", "Shared", "Code"], "main"),
                ("one left out where no push covers the base", ["docs/a.md"],
                 ["Suite", "Shared"], "another-branch"),
                ("one that always runs, with no run", ["docs/a.md"], ["Shared"], "main"),
                ("a shared job that is selected, with no run", ["docs/a.md"], ["Suite"], "main")):
            held_back = by_choice(files, at_head, base)
            check_that(f"{named}, holds it", held_back.get("admits") is False, str(held_back))
        unread = by_choice(["docs/a.md"], ["Suite", "Shared"],
                           levels={"radius": {"mode": "none"}})
        check_that("and with no radius read, a workflow left out holds it as before",
                   unread.get("admits") is False and "Code" in str(unread.get("why")), str(unread))
        partly = decided(host=_a_host(state={"statusCheckRollup": [
            {"name": "One job", "workflowName": "Suite", "status": "COMPLETED",
             "conclusion": "SUCCESS"},
            {"name": "Another job", "workflowName": "Suite", "status": "COMPLETED",
             "conclusion": "SKIPPED"}]}))
        check_that("and one stating no jobs is a pass on a job that passed beside a skipped one",
                   partly.get("admits") is True, str(partly.get("fell_back")))

        members: list[reader.Value] = [
            {"job": "a-job", "step": name, "mirrors": [f"run-{name}"]}
            for name in ("First check", "Second check")]
        in_one_job = _a_config(host__checks=[{"workflow": "Suite", "jobs": members}])
        settled_at: list[tuple[str, str]] = []

        def with_checks(*readings: reader.Block, workflow: str = "Suite", settled: bool = True,
                        before: list[reader.Value] | None = None) -> reader.Block:
            def settle(head: str, number: str) -> reader.Block:
                settled_at.append((head, number))
                runs: list[reader.Value] = [
                    *(before or []), {"workflow": workflow, "reading": host_checks.GREEN,
                                      "checks": [*readings]}]
                return {"settled": settled, "unanswered": "the wait ran out", "runs": runs}
            return decided(config=in_one_job, settle=settle)

        on_a_push = _a_config(host__checks=[{"workflow": "Suite", "triggers": ["push -> **"],
                                             "jobs": members}])
        unasked_checks = decided(config=on_a_push)
        check_that("checks sharing a job that a push starts are read as well",
                   unasked_checks.get("admits") is False
                   and "unread at the head" in why(unasked_checks, "done"),
                   why(unasked_checks, "done"))

        first: reader.Block = {"check": "First check", "reading": host_checks.GREEN}
        both = with_checks(first, {"check": "Second check", "reading": host_checks.GREEN})
        check_that("a shared job every check of which passed is admitted, read once at the head",
                   both.get("admits") is True and settled_at == [(HEAD, "7")], str(both))
        for reason in ("not run: skipped", "not run: cancelled"):
            unrun = with_checks(first, {"check": "Second check", "because": reason,
                                        "reading": host_checks.NEVER_STARTED})
            check_that(f"a green job with a check that was {reason} falls back, and is named",
                       unrun.get("admits") is False and "`Second check`" in why(unrun, "done")
                       and reason in why(unrun, "done")
                       and "First check" not in why(unrun, "done"), why(unrun, "done"))
        cut = with_checks(first, {"check": "Second check", "reading": host_checks.STOPPED})
        check_that("a check stopped by a cancel falls back, and is named",
                   cut.get("admits") is False and "`Second check`" in why(cut, "done"),
                   why(cut, "done"))
        whole = decided(host=_a_host(state={"statusCheckRollup": [
            {"name": "One job", "workflowName": "Suite", "status": "COMPLETED",
             "conclusion": "CANCELLED"}]}))
        check_that("and so does a whole workflow stopped by one",
                   whole.get("admits") is False and "One job" in why(whole, "done"), str(whole))
        for name, got in (
            ("missing from the answer", with_checks(first)),
            ("unread", with_checks(first, {"check": "Second check", "reading": None})),
        ):
            check_that(f"a check that is {name} falls back, and is named",
                       got.get("admits") is False and "`Second check`" in why(got, "done"),
                       why(got, "done"))
        check_that("a shared job with no run at the head falls back",
                   "no run" in why(with_checks(first, workflow="Another"), "done"))
        check_that("runs that have not settled fall back",
                   "the wait ran out" in why(with_checks(first, settled=False), "done"))
        retired = with_checks(first, {"check": "Second check", "reading": host_checks.GREEN},
                              before=[{"workflow": "Suite", "checks": [],
                                       "reading": host_checks.SUPERSEDED}])
        check_that("a run a later one replaced answers nothing",
                   retired.get("admits") is True, str(retired.get("fell_back")))

        def refused(head: str, number: str) -> reader.Block:
            raise Unreadable("the host did not answer")

        for name, got in (("the port refused", decided(config=in_one_job, settle=refused)),
                          ("nothing read", decided(config=in_one_job))):
            check_that(f"checks sharing a job that {name} fall back",
                       got.get("admits") is False and "unread at the head" in why(got, "done"),
                       why(got, "done"))

        two_reasons = why(decided(config=in_one_job,
                                  performance_why=lambda _base: "a target is missed"), "done")
        check_that("checks sharing a job and a performance reading that both fall back are both "
                   "named", "unread at the head" in two_reasons
                   and "a target is missed" in two_reasons, two_reasons)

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
        keeping_dormant = _a_bundle()
        reader.as_block(keeping_dormant["confirmed"]).update(
            {"dormant": [{"id": "f4", "claim": "the guide names a flag no script has",
                          "dormancy": "nobody followed it yet"}]})
        undecided = decided(bundle=keeping_dormant)
        check_that("a pass keeping a dormant finding neither fixed nor left falls back to the ask",
                   undecided.get("admits") is False and "f4" in why(undecided, "bundle"),
                   why(undecided, "bundle"))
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

        def two_passes(earlier: reader.Block, **said: reader.Value) -> reader.Block:
            made = _a_bundle()
            reader.as_block(made["confirmed"]).update({
                "judged": [{"id": "c1", "digest": DIGEST}],
                "earlier": [{**reader.as_block(earlier["confirmed"]), **said,
                             "judged": [{"id": "c2", "digest": DIGEST}]}]})
            return made

        _store_with(scratch, "agent-first", head=OTHER)
        held_answer: reader.Block = {**_held_answer(), "criteria": [
            {"id": "c1", "reading": "passing"},
            {"id": "c2", "reading": "passing", "held_from": OTHER}]}
        both = decided(bundle=two_passes(_a_bundle("agent-first", OTHER)), answer=held_answer)
        check_that("a bundle resting on two recorded passes, each at its own head, is admitted",
                   both.get("admits") is True, str(both.get("fell_back")))
        check_that("and its record names both critics and what is held from the earlier commit",
                   "critic agent-1, agent-first;" in record_answer(both)
                   and f"c2 from {OTHER[:12]}" in record_answer(both), record_answer(both))
        for name, earlier in (("names an agent nothing recorded", _a_bundle("agent-nobody", OTHER)),
                              ("names no agent", _a_bundle(None, OTHER)),
                              ("was recorded at another head", _a_bundle("agent-first", HEAD))):
            got = decided(bundle=two_passes(earlier), answer=held_answer)
            check_that(f"⛔ one whose earlier pass {name} falls back",
                       got.get("admits") is False and why(got, "critic") != "", str(got))
        got = decided(bundle=two_passes(_a_bundle("agent-first", OTHER), carried=[
            {"id": "f8", "claim": "x"}], carried_by="the person"), answer=held_answer)
        check_that("⛔ and so does one whose earlier pass carries an open finding",
                   got.get("admits") is False and "f8" in why(got, "bundle"), str(got))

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

        def a_check(workflow: str, conclusion: str = "SUCCESS", status: str = "COMPLETED",
                    **over: reader.Value) -> reader.Block:
            return {"__typename": "CheckRun", "name": f"the {workflow} job",
                    "workflowName": workflow, "status": status, "conclusion": conclusion, **over}

        def a_checker(workflow: str | None = "Typing", baseline: list[reader.Value] | None = None,
                      **over: reader.Value) -> reader.Block:
            return {"runs": True, "entries": [{
                "language": "python", "command": "mypy --strict src", "paths": ["src"],
                "answered_by": "host" if workflow else "local", "workflow": workflow, **over}],
                "baseline": baseline or []}

        typed_done = _a_config(
            done=[{"check": GATE_GREEN}, {"check": reader.TYPE_CHECK_DONE}, {"check": MERGED}],
            host__checks=[{"workflow": "Suite"}])

        def typed_at(*reported: reader.Block, answered: reader.Block | None = None
                     ) -> reader.Block:
            shown: list[reader.Value] = [a_check("Suite"), *reported]
            return decided(config=typed_done, type_check=answered or a_checker(),
                           host=_a_host(state={"statusCheckRollup": shown}))

        proven = typed_at(a_check("Typing"))
        check_that("a type check whose workflow is green at the head is admitted",
                   proven.get("admits") is True, str(proven.get("fell_back")))
        named_job = typed_at(a_check("Typing", name="types (3.14)"),
                             a_check("Typing", "SKIPPED", name="deploy"),
                             answered=a_checker(job="types"))
        check_that("a type check whose own job is green is admitted beside a skipped one",
                   named_job.get("admits") is True, str(named_job.get("fell_back")))
        for name, held_back, wanted in (
            ("red", typed_at(a_check("Typing", "FAILURE")), "`Typing` ended FAILURE"),
            ("not reported", typed_at(), "`Typing` is not reported at the head"),
            ("unfinished", typed_at(a_check("Typing", "", "IN_PROGRESS")),
             "`Typing` has not finished"),
            ("skipped", typed_at(a_check("Typing", "SKIPPED")), "`Typing` ended SKIPPED"),
            ("neutral", typed_at(a_check("Typing", "NEUTRAL")), "`Typing` ended NEUTRAL"),
            ("green in one job and skipped in another",
             typed_at(a_check("Typing"), a_check("Typing", "SKIPPED")), "`Typing` ended SKIPPED"),
            ("green beside a skipped job, with no job named for the check",
             typed_at(a_check("Typing"), a_check("Typing", "SKIPPED", name="deploy")),
             "in its job `deploy`, and `host.checks` names no job"),
            ("green, and the job named for the check skipped",
             typed_at(a_check("Typing"), a_check("Typing", "SKIPPED", name="types"),
                      answered=a_checker(job="types")), "`Typing` ended SKIPPED"),
        ):
            check_that(f"⛔ a type check whose workflow is {name} falls back, naming its state",
                       held_back.get("admits") is False and wanted in why(held_back, "done"),
                       why(held_back, "done"))
        for name, given in (("no workflow runs", a_checker(None)),
                            ("a baseline holds", a_checker(None, ["src/old.py"]))):
            unhosted = typed_at(a_check("Typing"), answered=given)
            check_that(f"a type check {name} is put to the person, its command named",
                       unhosted.get("admits") is False
                       and "`mypy --strict src`" in why(unhosted, "done"), why(unhosted, "done"))
        person_typed = decided(config=_a_config(done=[
            {"check": reader.TYPE_CHECK_DONE, "answered_by": HUMAN}, {"check": MERGED}]),
            type_check=a_checker("Suite"))
        check_that("⛔ a type check the project has a person answer is still theirs",
                   person_typed.get("admits") is False
                   and "a person answers type_check" in why(person_typed, "done"),
                   why(person_typed, "done"))
        with open(os.path.join(HERE, "..", "config", "examples", "github-issues.yaml"),
                  encoding="utf-8") as handle:
            session_run = handle.read()
        ci_entry = '    - workflow: "CI"\n'
        workflow_run = session_run.replace(
            ci_entry, '    - workflow: "Typing"\n'
                      '      mirrors: "mypy --strict .claude/hooks ops/checks"\n'
                      '      triggers: "pull_request -> main"\n' + ci_entry, 1)
        workflow_run = re.sub(r"(?m)^  baseline:\n(?:    .*\n)+", "", workflow_run)
        import type_check  # noqa: PLC0415

        for name, text, admits in (("a workflow runs", workflow_run, True),
                                   ("the session runs", session_run, False)):
            loaded_config = reader.load_text(text, scratch)
            got = done_reading(loaded_config, {"statusCheckRollup": [
                a_check("CI"), a_check("Typing")]}, None, type_check=type_check.decide(loaded_config))
            check_that(f"a loaded configuration whose type check {name} "
                       + ("is admitted" if admits else "is put to the person"),
                       got.get("admits") is admits
                       and (admits or "mypy --strict .claude/hooks" in str(got.get("why"))),
                       str(got))

        twice = reader.load_text(workflow_run.replace(
            '    - workflow: "Typing"\n', '    - workflow: "Nightly"\n'
            '      mirrors: "mypy --strict .claude/hooks ops/checks"\n'
            '      triggers: "push -> main"\n    - workflow: "Typing"\n', 1), scratch)
        by_change = done_reading(twice, {"statusCheckRollup": [a_check("CI"), a_check("Typing")]},
                                 None, type_check=type_check.decide(twice))
        check_that("of two workflows running the type check, the one a change starts answers",
                   by_change.get("admits") is True, str(by_change))

        described = _a_config(host__repo="an-owner/a-repo", host__checks=[
            {"workflow": "Suite"},
            {"workflow": "Body gate", "triggers": "pull_request(opened, edited) -> *"}])

        def a_gate_run(ident: int, conclusion: str, minute: int, event: str = "pull_request"
                       ) -> reader.Block:
            at = f"2026-12-01T00:{minute:02d}:00Z"
            return {"databaseId": ident, "event": event, "createdAt": at,
                    "startedAt": at, "conclusion": conclusion,
                    "status": "completed" if conclusion else "in_progress",
                    "url": f"https://example.invalid/{ident}"}

        def reported(workflow: str, run: reader.Block, **over: reader.Value) -> reader.Block:
            return a_check(workflow, reader.as_text(run["conclusion"]).upper(),
                           reader.as_text(run["status"]).upper(), startedAt=run["startedAt"],
                           detailsUrl=f"https://example.invalid/actions/runs/{run['databaseId']}"
                                      "/job/9", **over)

        def gated(*runs: reader.Block, edited: str | None = None, fails: str = "",
                  beside: tuple[reader.Block, ...] = (), typed: bool = False) -> reader.Block:
            shown: list[reader.Value] = [a_check("Suite")]
            shown += [reported("Body gate", run) for run in runs]
            shown += beside
            return decided(config=_a_config(
                done=typed_done.get("done"), host__repo="an-owner/a-repo",
                host__checks=described.get("host.checks")) if typed else described,
                type_check=a_checker("Body gate", job="types") if typed else None, host=_a_host(
                state={"statusCheckRollup": shown}, runs=[*runs], edited=edited, fails=fails))

        after_a_merge = "push -> main"
        own: reader.Block = {"trigger": "pull_request -> *", "paths": ["a"]}
        on_both: list[reader.Value] = [own, after_a_merge]
        suite_run: reader.Block = {"workflow": "Suite", "triggers": on_both}
        merged_run: reader.Block = {"workflow": "Merged", "triggers": after_a_merge}
        two_workflows: list[reader.Value] = [suite_run, merged_run]
        check_that("a change that states what it watches still starts its workflow",
                   _expected(_a_config(host__checks=two_workflows)) == ["Suite"],
                   str(_expected(_a_config(host__checks=two_workflows))))
        red_run, green_run = a_gate_run(1, "failure", 1), a_gate_run(2, "success", 5)
        replaced = gated(red_run, green_run, edited="2026-12-01T00:04:00Z")
        check_that("a red run replaced by a green one at the same head is admitted",
                   replaced.get("admits") is True, str(replaced.get("fell_back")))
        for name, not_shown, wanted in (
            ("whose newest run is red", gated(a_gate_run(1, "success", 1),
                                              a_gate_run(2, "failure", 5)), "did not conclude"),
            ("whose newest run is unfinished", gated(a_gate_run(1, "success", 1),
                                                     a_gate_run(2, "", 5)), "has not concluded"),
            ("whose green run started before the last edit",
             gated(red_run, green_run, edited="2026-12-01T00:09:00Z"), "last edited"),
            ("whose runs the host does not list", gated(red_run, green_run, fails="list"),
             "did not answer"),
        ):
            check_that(f"⛔ a workflow reading the description, {name}, falls back, naming it",
                       not_shown.get("admits") is False and "Body gate" in why(not_shown, "done")
                       and wanted in why(not_shown, "done"), why(not_shown, "done"))
        by_review = gated(green_run, a_gate_run(3, "failure", 3, "pull_request_review"))
        check_that("a red run a review of the change started is replaced by the change's own later "
                   "green one", by_review.get("admits") is True, str(by_review.get("fell_back")))
        pushed = gated(green_run, a_gate_run(3, "failure", 3, "push"))
        check_that("⛔ a red run a push started is not replaced by a change's own green one",
                   pushed.get("admits") is False and "did not pass" in why(pushed, "done"),
                   why(pushed, "done"))
        ran_types = reported("Body gate", red_run, name="types")
        types_skipped = {**reported("Body gate", green_run, name="types"), "conclusion": "SKIPPED"}
        lost = gated(red_run, green_run, beside=(ran_types, types_skipped))
        check_that("⛔ a red job a later run skipped still counts", lost.get("admits") is False
                   and "first types" in why(lost, "done"), why(lost, "done"))
        never = gated(green_run, beside=(types_skipped,), typed=True)
        check_that("⛔ a type check skipped in a green run of a workflow reading the description "
                   "falls back", never.get("admits") is False
                   and "ended SKIPPED" in why(never, "done"), why(never, "done"))
        looked = {**ran_types, "conclusion": "SUCCESS"}
        kept_green = gated(a_gate_run(1, "success", 1), green_run, beside=(looked, types_skipped),
                           typed=True)
        check_that("and one that passed at the head and was skipped later is admitted",
                   kept_green.get("admits") is True, str(kept_green.get("fell_back")))
        ordinary = _a_host(state={"statusCheckRollup": [
            reported("Suite", red_run), reported("Suite", green_run)]}, runs=[red_run, green_run])
        reopened = decided(host=ordinary)
        check_that("a replaced red run of any other workflow is not counted either",
                   reopened.get("admits") is True, str(reopened.get("fell_back")))
        unlisted = decided(host=_a_host(state={"statusCheckRollup": [
            reported("Suite", red_run), reported("Suite", green_run)]}, fails="list"))
        check_that("⛔ and it counts where the host does not say what started the runs",
                   unlisted.get("admits") is False and "did not pass" in why(unlisted, "done"),
                   why(unlisted, "done"))
        absent_gate = decided(config=described)
        check_that("and one the head does not report falls back as any other",
                   absent_gate.get("admits") is False
                   and "Body gate" in why(absent_gate, "done"), why(absent_gate, "done"))

        two_criteria: reader.Block = {"criteria": [
            {"id": "c1", "text": "one", "state": "open"},
            {"id": "c2", "text": "two", "state": "open"}]}

        def read_of(c2: reader.Block | None) -> reader.Block:
            shown_reading: reader.Block = {
                "text": ledger.text_digest("two"), "head": HEAD, "worktree": DIGEST,
                "config": DIGEST, "state": "passing", "command": "true", "status": 0,
                "executed": 1}
            bundle: reader.Block = {"format": 1, "item": "7", "criteria": [
                {"id": "c1", "reason": "only a person can see it"},
                *([c2] if c2 is not None else [{"id": "c2", "readings": [shown_reading]}])]}
            bundle["confirmed"] = {**reader.as_block(_a_bundle()["confirmed"]),
                                   "bundle": qa.judged(bundle)}
            return qa.read(bundle, two_criteria,
                           {"head": HEAD, "worktree": DIGEST, "config": DIGEST})

        alone, beside = read_of(None), read_of({"id": "c2"})
        by_reason = decided(answer=alone)
        check_that("⛔ a criterion with a reason and no run is put to the person, by its id and "
                   "reason", alone.get("holds") is True and by_reason.get("admits") is False
                   and "criterion c1" in why(by_reason, "bundle")
                   and "only a person can see it" in why(by_reason, "bundle"),
                   str(by_reason.get("fell_back")))
        both = decided(answer=beside)
        check_that("and it is named beside a criterion that is open",
                   both.get("admits") is False and "criterion c1" in why(both, "bundle")
                   and "criteria c2 open" in why(both, "bundle"), why(both, "bundle"))

        of_eight: reader.Block = {**alone, "item": "8"}
        unheld: reader.Block = {"item": "8", "holds": False, "open": ["c2"], "criteria": []}
        unkept: reader.Block = {"item": "8", "holds": False, "why": "item 8 keeps none"}
        for name, other, wanted in (
            ("whose criterion no run showed", of_eight, "criterion c1 of item 8"),
            ("whose bundle does not hold", unheld, "item 8's bundle does not hold: criteria c2"),
            ("that keeps no ledger", unkept, "item 8 keeps none"),
        ):
            of_two = decided(others=(other,))
            check_that(f"⛔ a second item the change carries, {name}, is put to the person",
                       of_two.get("admits") is False and wanted in why(of_two, "bundle"),
                       why(of_two, "bundle"))
        _store_with(store, "agent-8")

        def of_item_8(agent: str | None = "agent-8", **said: reader.Value) -> reader.Block:
            made = _a_bundle(agent)
            reader.as_block(made["confirmed"]).update({"bundle": "8" * 64, **said})
            return {"item": "8", "holds": True, "criteria": [], KEPT: made}

        proven_two = decided(others=(of_item_8(),))
        check_that("and one whose evidence holds is admitted with the first, the record naming the "
                   "bundle and the critic of both", proven_two.get("admits") is True
                   and f"{'8' * 64} of item 8" in record_answer(proven_two)
                   and "critic agent-1, agent-8;" in record_answer(proven_two),
                   str(proven_two.get("fell_back")))
        unhanded: reader.Block = {"item": "8", "holds": True, "criteria": []}
        for name, other, named_in, wanted in (
            ("whose QA pass carries an open finding",
             of_item_8(carried=[{"id": "f9", "claim": "x"}], carried_by="the person"),
             "bundle", "f9"),
            ("whose QA pass names no agent", of_item_8(None), "critic", "item 8: "),
            ("whose QA pass names an agent nothing recorded", of_item_8("agent-nobody"),
             "critic", "agent-nobody"),
            ("whose evidence was not handed over", unhanded,
             "bundle", "item 8's bundle is unread"),
        ):
            second = decided(others=(other,))
            check_that(f"⛔ a second item {name} is put to the person",
                       second.get("admits") is False and wanted in why(second, named_in),
                       str(second.get("fell_back")))

        uncompared = decide(_a_config(), "an-owner/a-repo#7", ItemState(
            _held_answer(), _a_bundle(), HEAD, store, "repo-key"), _a_host())
        check_that("a change whose merge settings nothing compared falls back",
                   uncompared.get("admits") is False
                   and "compared with nothing" in why(uncompared, "settings"),
                   str(uncompared.get("fell_back")))
        away = decided(tree_head=OTHER)
        check_that("and so does one whose tree stands at another commit",
                   "another commit" in why(away, "settings"), str(away.get("fell_back")))
        setting_dir = os.path.join(scratch, "settings")
        os.makedirs(setting_dir)
        settled = plants._scratch_repository(setting_dir)  # noqa: SLF001
        settings_file: reader.Block = {
            "merge": {"mode": ASK}, "contract": {"scope": "none", "form": "x"},
            "done": [{"check": GATE_GREEN}, {"check": MERGED}],
            "host": {"kind": GITHUB, "repo": "an-owner/a-repo",
                     "checks": [{"workflow": "Suite"}]},
            "levels": {"radius": {"mode": "read", "uncounted": []}, "stated": "x"},
            "product_documents": {"files": ["README.md"]},
            "type_check": {"carrier": "none", "absent_reason": "planted"},
            "e2e_register": {"carrier": "file"}, "test_tiers": {"tiers": [{"tier": "unit"}]},
            "roots": {"code": {"one": {"path": ".", "host": {"checks": [{"workflow": "A"}]}}}},
            "language": {"item": "en"}}

        def with_value(path: str, value: reader.Value) -> str:
            copied: object = json.loads(json.dumps(settings_file))
            data = reader.as_block(reader.as_value(copied))
            *above, last = path.split(".")
            block = data
            for part in above:
                block = reader.as_block(block[part])
            block[last] = value
            return json.dumps(data, indent=1)

        def commit(text: str) -> None:
            plants._write(settled, reader.CONFIG_PATH, text)  # noqa: SLF001
            plants._git(settled, "add", "-A")  # noqa: SLF001
            plants._git(settled, "commit", "-q", "--allow-empty", "-m", "one")  # noqa: SLF001

        def rewind() -> None:
            plants._git(settled, "reset", "-q", "--hard", "origin/a-base")  # noqa: SLF001

        commit(json.dumps(settings_file, indent=1))
        plants._git(settled, "update-ref", "refs/remotes/origin/a-base", "HEAD")  # noqa: SLF001
        planted_facts = reader.load_text(session_run, scratch).facts
        settled_config = reader.Config(settings_file, settled, planted_facts)
        moves: tuple[tuple[str, reader.Value], ...] = (
            ("merge.mode", AUTO), ("merge.tiers", [{"name": "t", "paths": ["**"]}]),
            ("contract.scope", "item"), ("done", [{"check": MERGED}]), ("host.checks", []),
            ("type_check.carrier", "checker"), ("e2e_register.carrier", "none"),
            ("test_tiers.tiers", []), ("host.repo", "an-owner/another"), ("host.kind", "gitlab"),
            ("host.selection", {"mode": "none"}),
            ("levels.radius.uncounted", ["**"]), ("product_documents.files", "none"),
            ("qa_passes", 1),
            ("roots.code.one.host.checks", []),
        )
        for path, value in moves:
            commit(with_value(path, value))
            said_moved = _moved_settings(settled_config, settled, "a-base")
            top = next((one for one in ("merge", "type_check", "e2e_register", "test_tiers",
                                        "levels.radius", "product_documents")
                        if path.startswith(f"{one}.")), path)
            check_that(f"⛔ a change that moves `{path}` is put to the person, the setting named",
                       f"the change moves `{top}`," in said_moved, said_moved)
            rewind()
        commit(with_value("merge.mode", AUTO))
        turned_on = decided(
            settings_moved=lambda base: _moved_settings(settled_config, settled, base),
            host=_a_host(state={"baseRefName": "a-base"}))
        check_that("⛔ a change from `ask` to `auto_when_proven` is not admitted by the setting it "
                   "brings", turned_on.get("admits") is False
                   and "`merge`" in why(turned_on, "settings"), str(turned_on.get("fell_back")))
        rewind()
        plants._write(settled, reader.CONFIG_PATH, with_value("merge.mode", AUTO))  # noqa: SLF001
        in_tree = _moved_settings(settled_config, settled, "a-base")
        check_that("⛔ an edit of them in the working tree alone is put to the person",
                   "the working tree states another `merge`" in in_tree, in_tree)
        rewind()
        for name, unmoved in (
            ("a comment", "# a comment\n" + json.dumps(settings_file, indent=1)),
            ("another setting", with_value("language.item", "fr")),
            ("a contract key the policy does not read", with_value("contract.form", "y")),
        ):
            commit(unmoved)
            untouched = _moved_settings(settled_config, settled, "a-base")
            check_that(f"a change of {name} is not held back", untouched == "", untouched)
            rewind()
        guarding: reader.Block = {**settings_file, "levels": {"radius": {
            "mode": "read", "uncounted": [], "guarded": ["guards/**"]}, "stated": "x"}}
        commit(json.dumps(guarding, indent=1))
        plants._git(settled, "update-ref", "refs/remotes/origin/a-base", "HEAD")  # noqa: SLF001
        for path, held_for in (("guards/one.py", True), ("other/one.py", False)):
            plants._write(settled, path, "one = 1\n")  # noqa: SLF001
            commit(json.dumps(guarding, indent=1))
            touched = _moved_settings(settled_config, settled, "a-base")
            check_that(f"a change to {path} is " + ("put to the person, the file named"
                                                    if held_for else "not held back"),
                       ("`levels.radius.guarded` names, first guards/one.py" in touched)
                       if held_for else touched == "", touched)
            rewind()
        commit(json.dumps(settings_file, indent=1))
        plants._git(settled, "update-ref", "refs/remotes/origin/a-base", "HEAD")  # noqa: SLF001

        def base_at(mode: str) -> None:
            commit(with_value("merge.mode", mode))
            plants._git(settled, "update-ref", "refs/remotes/origin/a-base",  # noqa: SLF001
                        "HEAD")

        base_at(AUTO)
        plants._git(settled, "tag", "cut-here")  # noqa: SLF001
        base_at(ASK)
        plants._git(settled, "reset", "-q", "--hard", "cut-here")  # noqa: SLF001
        withdrawn = _moved_settings(settled_config, settled, "a-base")
        check_that("⛔ a branch cut before the base took the setting back is not admitted by it",
                   "the base now states another `merge`" in withdrawn, withdrawn)
        commit(with_value("merge.mode", ASK))
        caught_up = _moved_settings(settled_config, settled, "a-base")
        check_that("and one that states what the base states now moves nothing",
                   caught_up == "", caught_up)
        rewind()
        for name, at, base in (("a base that is not there", settled, "no-such-base"),
                               ("a tree in no repository", scratch, "a-base")):
            unread_settings = _moved_settings(settled_config, at, base)
            check_that(f"{name} leaves the settings unread, which admits nothing",
                       "unread" in unread_settings, unread_settings)
        commit("merge: [\n")
        torn = _moved_settings(settled_config, settled, "a-base")
        check_that("and so does a configuration that does not parse", "unread" in torn, torn)
        rewind()
        nowhere = os.path.join(scratch, "nowhere-kept")
        plants._write(nowhere, reader.CONFIG_PATH, json.dumps(settings_file))  # noqa: SLF001
        loose = _moved_settings(reader.Config(settings_file, nowhere, planted_facts), settled,
                                "a-base")
        check_that("and one kept in no repository", "in no repository" in loose, loose)
        apart_dir = os.path.join(scratch, "apart")
        os.makedirs(apart_dir)
        skills_repo = plants._scratch_repository(apart_dir)  # noqa: SLF001
        plants._write(skills_repo, reader.CONFIG_PATH, json.dumps(settings_file))  # noqa: SLF001
        plants._git(skills_repo, "add", "-A")  # noqa: SLF001
        plants._git(skills_repo, "commit", "-q", "-m", "two")  # noqa: SLF001
        apart_config = reader.Config(settings_file, skills_repo, planted_facts)
        elsewhere_clean = _moved_settings(apart_config, settled, "a-base")
        plants._write(skills_repo, reader.CONFIG_PATH, with_value("done", []))  # noqa: SLF001
        elsewhere_edited = _moved_settings(apart_config, settled, "a-base")
        check_that("a configuration in another repository is held to its own last commit",
                   elsewhere_clean == "" and "another `done`" in elsewhere_edited,
                   elsewhere_clean + elsewhere_edited)
        plants._git(skills_repo, "checkout", "-q", "--", ".")  # noqa: SLF001
        plants._git(skills_repo, "update-ref", "refs/remotes/origin/HEAD", "HEAD")  # noqa: SLF001
        plants._write(skills_repo, reader.CONFIG_PATH, with_value("merge.mode", AUTO))  # noqa: SLF001
        plants._git(skills_repo, "commit", "-qam", "three")  # noqa: SLF001
        elsewhere_ahead = _moved_settings(apart_config, settled, "a-base")
        check_that("⛔ and to what has landed there, where it has a remote",
                   "has not landed moves `merge`" in elsewhere_ahead, elsewhere_ahead)
        plants._git(skills_repo, "update-ref", "-d", "refs/remotes/origin/HEAD")  # noqa: SLF001
        plants._git(skills_repo, "update-ref", "refs/remotes/origin/topic", "HEAD")  # noqa: SLF001
        elsewhere_unknown = _moved_settings(apart_config, settled, "a-base")
        check_that("⛔ and one whose remote names no landing branch is unread",
                   "unread" in elsewhere_unknown, elsewhere_unknown)

        # The other two readings.
        red = decided(host=_a_host(state={"statusCheckRollup": [
            {"name": "Suite", "status": "COMPLETED", "conclusion": "FAILURE"}]}))
        check_that("a failed check at the head falls back",
                   red.get("admits") is False and "did not pass" in why(red, "done"), why(red, "done"))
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
                   and "did not pass" in why(no_gate_in_done, "done"), why(no_gate_in_done, "done"))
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
        printed_answer: object = json.loads(printed.getvalue())
        settings_said = reader.as_text(reader.as_block(reader.as_block(reader.as_block(
            reader.as_value(printed_answer)).get("readings")).get("settings")).get("why"))
        check_that("the command line compares the merge settings itself",
                   "another commit" in settings_said, settings_said)
        import merge_policy  # noqa: PLC0415
        import unittest.mock  # noqa: PLC0415

        handed: list[str] = []

        def noting(_resolved: Reads, _change: str, _held: ItemState, _host: HostRun,
                   _performance: Callable[[str], str] | None = None,
                   _settle: Callable[[str, str], reader.Block] | None = None,
                   checked: reader.Block | None = None,
                   compared: Callable[[str], str] | None = None) -> reader.Block:
            if checked == type_check.decide(flowing):
                handed.append("the type check")
            if compared is not None and "origin/main" in compared("main"):
                handed.append("the settings")
            return {"admits": False}

        with unittest.mock.patch.object(merge_policy, "decide", noting), \
                contextlib.redirect_stdout(io.StringIO()):
            main(["--skills-root", flow_project, "decide", "--change", "an-owner/a-repo#7",
                  "--item", "7", "--root", flow_repo], host=_a_host())
        check_that("and hands the policy who answers the type check, and the comparison",
                   handed == ["the type check", "the settings"], str(handed))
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
        with_second = _item_state(flowing, flow_repo, "7", "8").others
        check_that("⛔ each other item the change carries is read beside the first",
                   [reader.as_text(one.get("why"))[:36] for one in with_second]
                   == ["item 8 keeps no criteria ledger, and"], str(with_second))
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
        recorded = merge_record.recorded_answer(written, merge_record.MERGE_QUESTION) if written else None
        check_that("the record is `approved`, at the head, answered by the policy",
                   recorded is not None and recorded["verdict"] == merge_record.APPROVED
                   and recorded["at commit"] == HEAD and recorded["answered by"]
                   == merge_record.POLICY_BY, str(recorded))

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
        typed, typed_code = merge_record.write_record(
            "an-owner/a-repo#7", merge_record.MERGE_QUESTION, "yes", merge_record.POLICY_BY,
            "2026-12-01T00:00:00Z", HEAD, recording, verdict=merge_record.APPROVED)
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
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
