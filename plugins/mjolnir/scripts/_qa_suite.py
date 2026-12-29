from __future__ import annotations

import contextlib
import io
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import base_runs  # noqa: E402
import choices  # noqa: E402
import config as reader  # noqa: E402
import _planted_ledgers as plants  # noqa: E402
import ledger  # noqa: E402
import proof  # noqa: E402
import rules_files  # noqa: E402
from _test_results import FAILING, PASSING, QAError, _cell, handed, refuse_live  # noqa: E402
from qa import (  # noqa: E402
    CARRY, DEFAULT_PASSES, KEEP, LOCAL, Malformed, SECTION, SUBDIR, UNCOVERED, Unreadable, _body,
    answer_at_cap, ask, at_cap, confirm, current, done_held, into, latest, load, main,
    passes_cap, path_for, proven_at, read, save, section, settle, take, uncover, validate,
)
import _planted_hosts as planted_hosts  # noqa: E402


def _quiet(call: Callable[[], int]) -> int:
    with open(os.devnull, "w", encoding="utf-8") as sink:
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            return call()


def self_test() -> int:
    import _product_documents_suite  # noqa: PLC0415
    import critic  # noqa: E402

    failures = 0

    def check_that(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        if not ok:
            failures += 1

    def refused(call: Callable[[], object], fragment: str) -> tuple[bool, str]:
        try:
            answer = call()
        except QAError as error:
            return fragment in str(error), str(error)
        return False, f"held: {answer}"

    def malformed(call: Callable[[], object], fragment: str) -> tuple[bool, str]:
        try:
            answer = call()
        except Malformed as error:
            return fragment in str(error), str(error)
        return False, f"held: {answer}"

    with tempfile.TemporaryDirectory() as where:
        where = os.path.realpath(where)
        repo = plants._scratch_repository(where)  # noqa: SLF001
        store = os.path.join(where, "store")
        project = plants._scratch_project(where, repo, store)  # noqa: SLF001
        stated = os.path.join(project, ".claude", "mjolnir.yaml")
        with open(stated, encoding="utf-8") as handle:
            text = handle.read()
        with open(stated, "w", encoding="utf-8") as handle:
            handle.write(text.replace("inherits: []",
                                      'inherits: ["PATH", "HOME", "TMPDIR", "QA_SUITE_TOKEN"]', 1))
        resolved = reader.load(project)
        check_that("the suite's project states its own inherited list",
                   "QA_SUITE_TOKEN" in reader.as_texts(resolved.get("environment.inherits")),
                   str(resolved.get("environment.inherits")))
        ledger_path = ledger.path_for(resolved, repo, "7")
        ledger.init(ledger_path, "7", ["the page lists every order", "the export is a CSV file",
                                       "nothing is sent to a customer"])
        path = path_for(resolved, repo, "7")
        config = ledger.config_digest(resolved)
        good = "printf 'driving the page\\nexecuted 3\\nskipped 1 a seeded database\\n'"

        print("where the bundle is kept")
        check_that("beside the ledger, under qa/",
                   os.path.dirname(os.path.dirname(os.path.dirname(path)))
                   == os.path.dirname(os.path.dirname(os.path.dirname(ledger_path)))
                   and f"{os.sep}{SUBDIR}{os.sep}" in path, path)

        print("a reading and its executed count")
        first = take(path, resolved, "7", "c1", repo, good)
        check_that("a run that exited zero and executed cases reads passing",
                   first["state"] == PASSING and first["executed"] == 3, str(first))
        check_that("the skip and what it wanted are kept",
                   first["skipped"] == [{"count": 1, "wanted": "a seeded database"}],
                   str(first["skipped"]))
        check_that("the environment is the local tree, with the names it was handed",
                   reader.as_block(first["environment"]).get("kind") == LOCAL
                   and "PATH" in reader.as_texts(reader.as_block(first["environment"])
                                                 .get("inherited")), str(first["environment"]))
        silent = take(path, resolved, "7", "c2", repo, "true")
        check_that("a run that exited zero and printed no executed count reads failing",
                   silent["state"] == FAILING and silent["executed"] is None, str(silent))
        zero = take(path, resolved, "7", "c2", repo, "printf 'executed 0\\n'")
        check_that("a run that executed nothing reads failing", zero["state"] == FAILING,
                   str(zero))
        bare_skip = take(path, resolved, "7", "c2", repo, "printf 'executed 2\\nskipped 1\\n'")
        check_that("a run whose skip says nothing of what it wanted reads failing",
                   bare_skip["state"] == FAILING, str(bare_skip))
        twice = take(path, resolved, "7", "c2", repo, "printf 'executed 2\\nexecuted 2\\n'")
        check_that("a count stated twice reads as none", twice["executed"] is None, str(twice))
        check_that("a criterion the ledger does not hold is refused",
                   isinstance(_refusal(lambda: take(path, resolved, "7", "c9", repo, good)),
                              ledger.LedgerError), "held")

        print("what a reading may reach")
        os.environ["QA_SUITE_SECRET"] = "x"
        try:
            leaked = take(path, resolved, "7", "c2", repo,
                          'test -z "$QA_SUITE_SECRET" && printf "executed 1\\n"')
        finally:
            del os.environ["QA_SUITE_SECRET"]
        check_that("a variable § 14 does not list is not handed to the command",
                   leaked["state"] == PASSING, str(leaked))
        shell = handed(resolved, {"PATH": "/bin", "HOME": "/h", "QA_SUITE_TOKEN": "t"})
        check_that("a credential-shaped name § 14 lists is withheld, the rest handed",
                   "QA_SUITE_TOKEN" not in shell and shell.get("HOME") == "/h", str(shell))
        listing = _Shim(resolved, {"environment": {"inherits": [
            "HOME", "CLAUDE_CODE_MESSAGING_TOKEN"]}})
        shell = handed(listing, {"HOME": "/h", "CLAUDE_CODE_MESSAGING_TOKEN": "t"})
        check_that("a harness-set token is withheld, even where § 14 lists it",
                   "CLAUDE_CODE_MESSAGING_TOKEN" not in shell and shell.get("HOME") == "/h",
                   str(shell))
        nothing = handed(_Shim(resolved, {"environment": {"inherits": []}}),
                         {"PATH": "/bin", "HOME": "/h", "TMPDIR": "/t"})
        check_that("a stated `[]` hands nothing", nothing == {}, str(nothing))
        deploying = dict(resolved.data)
        deploying["deploy"] = [{"name": "production", "command": "make  ship-it",
                                "requires": []},
                               {"name": "staging", "command": "./ship.sh --env {choose:env}"}]
        ok, detail = refused(lambda: refuse_live(_Shim(resolved, deploying),
                                                 "make ship-it && echo done"), "deploy target")
        check_that("a deploy target's own invocation is refused, whatever its spacing", ok,
                   detail)
        ok, detail = refused(lambda: refuse_live(_Shim(resolved, deploying),
                                                 "./ship.sh   --env production"), "deploy target")
        check_that("a deploy command with a placeholder is refused once its value is filled", ok,
                   detail)
        sessions = dict(resolved.data)
        sessions["live_guard"] = {"session_tools": [{"command": "ssh"}],
                                  "local_names": ["localhost"]}
        ok, detail = refused(lambda: refuse_live(_Shim(resolved, sessions), "ssh prod-box true"),
                             "opens a session")
        check_that("a § 21 session command naming a machine not stated local is refused", ok,
                   detail)
        held_local = _refusal(lambda: refuse_live(_Shim(resolved, sessions),
                                                  "ssh localhost true"))
        check_that("the same command naming a machine stated local is let through",
                   held_local is None, str(held_local))
        planted = os.path.join(repo, "plant.txt")
        ok, detail = refused(lambda: take(path, resolved, "7", "c2", repo,
                                          f"touch {planted}; printf 'executed 1\\n'"),
                             "changed while the reading ran")
        check_that("a reading that writes into the tree is refused", ok, detail)
        if os.path.exists(planted):
            os.remove(planted)

        def owed_by(answer: reader.Block | None) -> proof.Proof:
            item = "70" if answer is None else reader.as_text(answer.get("item"))
            return proven_at(resolved, [item], repo, False)[1]

        def its_section(answer: reader.Block | None) -> str:
            return section([] if answer is None else [answer], owed_by(answer))

        def with_both(body: str, shown: str) -> str:
            return into(into(body, shown), choices.NONE_TAKEN, choices.SECTION)

        def put(answer: reader.Block | None, body: str, at: str, tree_at: str, clean: bool,
                held: list[str] | None = None, offer: bool = False) -> reader.Block:
            return ask([] if answer is None else [answer], owed_by(answer), body, at, tree_at,
                       clean, held, offer)

        print("an artifact")
        shot = os.path.join(where, "shot.png")
        with_art = take(path, resolved, "7", "c1", repo,
                        f"printf png > {shot}; printf 'executed 1\\n'", artifact=shot)
        art = reader.as_block(with_art.get("artifact"))
        check_that("a file the run wrote outside the tree is kept by its digest",
                   os.path.isfile(reader.as_text(art.get("path"))), str(art))
        old = os.path.join(where, "old.png")
        with open(old, "w", encoding="utf-8") as handle:
            handle.write("old")
        past = time.time() - 3600
        os.utime(old, (past, past))
        ok, detail = refused(lambda: take(path, resolved, "7", "c1", repo,
                                          "printf 'executed 1\\n'", artifact=old),
                             "not written by this run")
        check_that("an artifact an earlier run wrote is refused", ok, detail)
        fresh = os.path.join(where, "fresh.png")
        with open(fresh, "w", encoding="utf-8") as handle:
            handle.write("left a moment before")
        ok, detail = refused(lambda: take(path, resolved, "7", "c1", repo,
                                          "printf 'executed 1\n'", artifact=fresh),
                             "not written by this run")
        check_that("a file left just before the run, which it never wrote, is refused", ok,
                   detail)
        rewritten = take(path, resolved, "7", "c1", repo,
                         f"printf new > {fresh}; printf 'executed 1\n'", artifact=fresh)
        check_that("an existing file the run rewrote is kept", "artifact" in rewritten,
                   str(rewritten))

        print("uncovered, and its reason")
        item_ledger = ledger.load(ledger_path, "7")
        ok, detail = refused(lambda: uncover(path, "7", "c3", "  ", item_ledger), "no written reason")
        check_that("an uncovered criterion with a blank reason is refused", ok, detail)
        uncover(path, "7", "c3", "no customer channel exists outside production", item_ledger)

        print("the reading at the tree's state now")
        take(path, resolved, "7", "c2", repo, "printf 'executed 2\\n'; exit 1")
        now = ledger.binding(repo, config)
        answer = read(load(path, "7"), item_ledger, now)
        states = {reader.as_text(entry.get("id")): entry.get("reading")
                  for entry in reader.as_blocks(answer["criteria"])}
        check_that("each criterion reads its latest reading or its reason",
                   states == {"c1": PASSING, "c2": FAILING, "c3": UNCOVERED}, str(states))
        check_that("a bundle with a failing criterion does not hold", answer["holds"] is False,
                   str(answer))
        take(path, resolved, "7", "c2", repo, "printf 'executed 4\\n'")
        answer = read(load(path, "7"), item_ledger, now)
        check_that("every criterion passing or uncovered still waits on the QA critic",
                   answer["open"] == [] and answer["holds"] is False, str(answer))
        unjudged = put(answer, with_both("## Summary\n\nx\n", its_section(answer)), ledger.head(repo),
                       ledger.head(repo), True)
        check_that("fresh readings no QA critic's pass judged withdraw the ask",
                   unjudged["put"] is False
                   and "no QA critic's pass is recorded" in str(unjudged["withdrawn"]),
                   str(unjudged))

        findings = os.path.join(where, "findings.json")
        head = ledger.head(repo)
        ok, detail = refused(lambda: confirm(path_for(resolved, repo, "8"), "8", repo, config,
                                             {"format": critic.FORMAT, "use": "qa",
                                              "head": head, "findings": []}), "judged nothing")
        check_that("a pass over an empty bundle confirms nothing", ok, detail)
        critic.save(findings, {"format": critic.FORMAT, "use": "test", "criterion": "c1",
                               "head": head, "findings": []})
        ok, detail = refused(lambda: confirm(path, "7", repo, config, critic.load(findings)),
                             "`qa` use")
        check_that("a pass of another use confirms nothing", ok, detail)
        critic.save(findings, {"format": critic.FORMAT, "use": "qa", "head": "0" * 40,
                               "findings": []})
        ok, detail = refused(lambda: confirm(path, "7", repo, config, critic.load(findings)),
                             "not at the head")
        check_that("a pass read at another head confirms nothing", ok, detail)
        critic.save(findings, {"format": critic.FORMAT, "use": "qa", "head": head, "findings": [
            {"id": "f1", "claim": "the list drops the last order", "where": "c1",
             "firing": True, "probe": {"command": "true", "expect_exit": 0}}]})
        ok, detail = refused(lambda: confirm(path, "7", repo, config, critic.load(findings)),
                             "were not run")
        check_that("a pass with an unrun probe confirms nothing", ok, detail)
        reproduced = critic.reproduce(critic.load(findings), repo)
        ok, detail = refused(lambda: confirm(path, "7", repo, config, reproduced), "reproduced")
        check_that("a pass with a reproduced finding confirms nothing", ok, detail)
        critic.save(findings, {"format": critic.FORMAT, "use": "qa", "head": head,
                               "findings": [], "agent": "agent-5"})
        confirm(path, "7", repo, config, critic.load(findings))
        answer = read(load(path, "7"), item_ledger, now)
        check_that("every criterion passing or uncovered under a fresh pass holds",
                   answer["holds"] is True, str(answer))
        take(path, resolved, "7", "c2", repo, "printf 'executed 4\n'")
        answer = read(load(path, "7"), item_ledger, now)
        check_that("a reading taken after the pass, at the same head, unseats it",
                   reader.as_block(answer["critic"]).get("confirmed") is False
                   and answer["holds"] is False, str(answer["critic"]))
        confirm(path, "7", repo, config, {**critic.load(findings), "agent": "agent-6"})

        # § 49 reads the agent and the digest a pass carries.
        written: reader.Block = {"format": critic.FORMAT, "use": "qa", "head": head,
                                 "findings": []}
        critic.save(findings, {**written, "agent": "agent-7"})
        named_pass = confirm(path, "7", repo, config, critic.load(findings))
        check_that("a pass whose findings name the critic's agent carries it, and the digest of "
                   "what the critic wrote", named_pass.get("agent") == "agent-7"
                   and named_pass.get("claims") == critic.claims_digest(written), str(named_pass))
        kept_bundle = load(path, "7")
        kept_pass = reader.as_block(kept_bundle.get("confirmed"))
        for shape, mutated, wanted in (
            ("an agent that is no agent id", {**kept_pass, "agent": "../x"}, "agent id"),
            ("an agent with no digest beside it",
             {key: value for key, value in kept_pass.items() if key != "claims"}, "claims"),
            ("a digest with no agent beside it",
             {key: value for key, value in kept_pass.items() if key != "agent"}, "no `agent`"),
        ):
            planted_pass: reader.Block = {**kept_bundle, "confirmed": mutated}
            ok, detail = refused(lambda: validate(planted_pass), wanted)
            check_that(f"a pass carrying {shape} is refused", ok, detail)

        print("dormant and answered findings, and the pass cap")
        ledger_nine = ledger.path_for(resolved, repo, "9")
        ledger.init(ledger_nine, "9", ["the menu lists the account"])
        path_nine = path_for(resolved, repo, "9")
        record_nine = "the approach record on item 9"
        ok, detail = refused(lambda: settle(path_nine, "9", "server-rendered", record_nine,
                                            "the implementing role"), "names the route")
        check_that("an answer the route gave itself is not kept as settled", ok, detail)
        kept_answer = settle(path_nine, "9", "the countdown is rendered on the server",
                             record_nine, "the person")
        check_that("`settle` keeps the person's answer as s1, with who gave it",
                   kept_answer.get("id") == "s1" and kept_answer.get("by") == "the person",
                   str(kept_answer))
        take(path_nine, resolved, "9", "c1", repo, "printf 'executed 1\\n'")
        ok, detail = refused(lambda: settle(path_nine, "9", "a later answer", record_nine,
                                            "the person"), "already holds readings")
        check_that("⛔ an answer kept once a reading is taken is refused, since it could be "
                   "written to meet a finding", ok, detail)
        probe: reader.Block = {"command": "true", "expect_exit": 0}
        dormant_one: reader.Block = {"id": "f2", "claim": "the reading's pattern is greedy",
                                     "where": "c1", "firing": False,
                                     "dormancy": "no page carries a second match", "probe": probe}
        answered_one: reader.Block = {"id": "f3", "claim": "the countdown is rendered on the server",
                                      "where": "c1", "firing": True, "answered": "s1",
                                      "probe": probe}

        def firing_one(seen: int) -> reader.Block:
            """A firing finding as the critic's pass number `seen` words it, so each pass differs."""
            return {"id": "f1", "claim": f"the menu check reads the whole page ({seen})",
                    "where": "c1", "firing": True, "probe": probe}

        def qa_pass(*entries: reader.Block) -> reader.Block:
            critic.save(findings, {"format": critic.FORMAT, "use": "qa", "head": head,
                                   "findings": [*entries]})
            return critic.reproduce(critic.load(findings), repo)

        stray = {**answered_one, "answered": "s2"}
        ok, detail = refused(lambda: confirm(path_nine, "9", repo, config, qa_pass(stray)),
                             "does not keep")
        check_that("a finding naming a settled answer the bundle does not keep is refused", ok,
                   detail)
        nine_ledger = ledger.load(ledger_nine, "9")
        settled_read = read(load(path_nine, "9"), nine_ledger, now)
        check_that("`read` hands the settled answers over, so every QA critic's brief carries them",
                   [entry.get("id") for entry in reader.as_blocks(settled_read.get("settled"))]
                   == ["s1"], str(settled_read.get("settled")))
        first_pass = qa_pass(firing_one(1), dormant_one)
        ok, detail = refused(lambda: confirm(path_nine, "9", repo, config, first_pass), "['f1']")
        check_that("⛔ beside a dormant finding, a firing one still refuses, and only it is named",
                   ok and "f2" not in detail, detail)
        ok, detail = refused(lambda: confirm(path_nine, "9", repo, config, first_pass),
                             "already counted")
        check_that("the same pass handed over again is refused and not counted a second time",
                   ok and at_cap(load(path_nine, "9"), head)[0] == 1, detail)
        ok, detail = refused(lambda: answer_at_cap(path_nine, "9", repo, KEEP, "the person"),
                             "below the cap")
        check_that("an answer at the cap before the cap is reached is refused", ok, detail)
        nine_pass = confirm(path_nine, "9", repo, config, qa_pass(dormant_one, answered_one))
        check_that("a pass whose every counted finding is dormant or answered confirms",
                   reader.as_blocks(nine_pass.get("dormant")) == [
                       {"id": "f2", "claim": dormant_one["claim"],
                        "dormancy": dormant_one["dormancy"]}]
                   and reader.as_blocks(nine_pass.get("answered")) == [
                       {"id": "f3", "claim": answered_one["claim"], "settled": "s1",
                        "record": record_nine}], str(nine_pass))
        nine_now = current(resolved, repo, "9")
        nine_section = its_section(nine_now)
        check_that("the Evidence section names the dormant finding and the answered one, with "
                   "the record it contradicts",
                   "dormant finding f2" in nine_section and "answered finding f3" in nine_section
                   and record_nine in nine_section, nine_section)
        nine_ask = put(nine_now, with_both("## Summary\n\nx\n", nine_section), head, head, True)
        check_that("⛔ the merge ask is withdrawn for the dormant finding alone, and carries each "
                   "kept finding under `disclosed`",
                   nine_ask["put"] is False and len(reader.as_list(nine_ask["withdrawn"])) == 1
                   and "f2" in str(nine_ask["withdrawn"])
                   and len(reader.as_list(nine_ask["disclosed"])) == 2, str(nine_ask))
        ok, detail = refused(lambda: confirm(path_nine, "9", repo, config,
                                             qa_pass(firing_one(2))), "refused pass 2 of 3")
        check_that("a refused pass names its count against the cap", ok, detail)
        third_pass = qa_pass(firing_one(3))
        ok, detail = refused(lambda: confirm(path_nine, "9", repo, config, third_pass),
                             "stop and ask the person")
        check_that("the pass that reaches the cap says to stop and ask the person", ok, detail)
        ok, detail = refused(lambda: confirm(path_nine, "9", repo, config, qa_pass()),
                             "the cap is 3")
        check_that("⛔ past the cap, a pass is refused before it is judged", ok, detail)
        ok, detail = refused(lambda: answer_at_cap(path_nine, "9", repo, CARRY,
                                                   "the implementing role"), "names the route")
        check_that("an answer at the cap the route gave itself is refused", ok, detail)
        answer_at_cap(path_nine, "9", repo, KEEP, "the person")
        ok, detail = refused(lambda: confirm(path_nine, "9", repo, config,
                                             qa_pass(firing_one(4))), "refused pass 1 of 3")
        check_that("the person's keep opens as many passes again as the cap", ok, detail)
        for seen in (5, 6):
            refused(lambda: confirm(path_nine, "9", repo, config, qa_pass(firing_one(seen))), "")
        shown = qa_pass(firing_one(6))
        answer_at_cap(path_nine, "9", repo, CARRY, "the person")
        ok, detail = refused(lambda: confirm(path_nine, "9", repo, config,
                                             qa_pass(firing_one(7))), "stop and ask the person")
        check_that("⛔ the person's carry confirms no pass but the one they were shown", ok, detail)
        ok, detail = refused(lambda: confirm(path_nine, "9", repo, config, shown), "would drop them")
        check_that("⛔ nor does it drop the dormant finding an earlier pass keeps at this state", ok,
                   detail)
        dropped = load(path_nine, "9")
        save(path_nine, {key: part for key, part in dropped.items() if key != "confirmed"})
        carried_pass = confirm(path_nine, "9", repo, config, shown)
        check_that("the person's carry confirms the pass they were shown, its firing findings "
                   "kept as carried",
                   reader.as_blocks(carried_pass.get("carried")) == [
                       {"id": "f1", "claim": firing_one(6)["claim"]}]
                   and carried_pass.get("carried_by") == "the person", str(carried_pass))
        carried_section = its_section(current(resolved, repo, "9"))
        check_that("the Evidence section names a carried finding and who carried it",
                   "open finding f1 carried to the merge ask by the person" in carried_section,
                   carried_section)
        print("a person's answer given after the first edit, against a finding a pass counted")
        ledger.init(ledger.path_for(resolved, repo, "10"), "10", ["the tag group shows its tags"])
        path_ten = path_for(resolved, repo, "10")
        record_ten = "the person's reply in the review of item 10"
        take(path_ten, resolved, "10", "c1", repo, "printf 'executed 1\\n'")
        ok, detail = refused(lambda: settle(path_ten, "10", "the design's six tags prevail",
                                            record_ten, "the person", "f1", repo),
                             "no QA critic's pass refused")
        check_that("⛔ an answer against a finding no refused pass counted is refused", ok, detail)
        shown_ten = qa_pass(firing_one(10))
        ok, detail = refused(lambda: confirm(path_ten, "10", repo, config, shown_ten), "['f1']")
        check_that("the pass the person is shown refuses on its firing finding", ok, detail)
        ok, detail = refused(lambda: settle(path_ten, "10", "the design prevails", record_ten,
                                            "the person", "f9", repo), "'f9'")
        check_that("an answer against a finding the refused pass did not count is refused", ok,
                   detail)
        ok, detail = refused(lambda: settle(path_ten, "10", "the design prevails", record_ten,
                                            "the reviewing role", "f1", repo), "names the route")
        check_that("⛔ an answer against a finding that the route gave itself is refused", ok,
                   detail)
        ten_answer = settle(path_ten, "10", "the design's six tags prevail", record_ten,
                            "the person", "f1", repo)
        check_that("`settle --finding` keeps the answer bound to the finding, the head and the "
                   "pass the person was shown",
                   ten_answer.get("finding") == "f1" and ten_answer.get("head") == head
                   and ten_answer.get("pass") == critic.claims_digest(shown_ten),
                   str(ten_answer))
        later_ten = qa_pass(firing_one(11))
        ok, detail = refused(lambda: confirm(path_ten, "10", repo, config, later_ten),
                             "refused pass 2 of 3")
        check_that("⛔ the answer clears no other pass at its head", ok, detail)
        ok, detail = refused(lambda: confirm(path_ten, "10", repo, config, shown_ten),
                             "already counted")
        check_that("⛔ once a later pass refused, the answer no longer clears the pass it was "
                   "given against, which is no longer the one the person is shown", ok, detail)
        settle(path_ten, "10", "the design's six tags prevail", record_ten, "the person", "f1",
               repo)
        ten_pass = confirm(path_ten, "10", repo, config, later_ten)
        check_that("the pass the person was shown last confirms, its finding kept as answered",
                   reader.as_blocks(ten_pass.get("answered")) == [
                       {"id": "f1", "claim": firing_one(11)["claim"], "settled": "s2",
                        "record": record_ten}] and "carried" not in ten_pass, str(ten_pass))
        check_that("confirming over the answered pass records no further refused pass",
                   at_cap(load(path_ten, "10"), head)[0] == 2, str(load(path_ten, "10")))
        ten_section = its_section(current(resolved, repo, "10"))
        check_that("the Evidence section names the answered finding with the record it was given "
                   "in", "answered finding f1" in ten_section and record_ten in ten_section,
                   ten_section)
        ledger.init(ledger.path_for(resolved, repo, "11"), "11", ["the tag group shows its tags"])
        path_eleven = path_for(resolved, repo, "11")
        take(path_eleven, resolved, "11", "c1", repo, "printf 'executed 1\\n'")
        for seen in (12, 13, 14):
            refused(lambda: confirm(path_eleven, "11", repo, config, qa_pass(firing_one(seen))), "")
        capped = qa_pass(firing_one(14))
        settle(path_eleven, "11", "the design prevails", "the review", "the person", "f1", repo)
        ok, detail = refused(lambda: confirm(path_eleven, "11", repo, config,
                                             qa_pass(firing_one(15))), "the cap is 3")
        check_that("⛔ past the cap, another pass counting the same finding is still refused", ok,
                   detail)
        ok, detail = refused(lambda: confirm(path_eleven, "11", repo, config,
                                             qa_pass({**answered_one, "answered": "s9"})),
                             "the cap is 3")
        check_that("⛔ past the cap, a pass is refused before its findings are judged", ok, detail)
        eleven_pass = confirm(path_eleven, "11", repo, config, capped)
        check_that("at the cap, the pass the person answered every firing finding of confirms",
                   [reader.as_block(held).get("id") for held in
                    reader.as_list(eleven_pass.get("answered"))] == ["f1"], str(eleven_pass))
        cli_refused = _quiet(lambda: main(["--skills-root", project, "settle", "--item", "11",
                                           "--root", repo, "--answer", "a", "--record", "b",
                                           "--by", "the person", "--finding", "f9"]))
        cli_kept = _quiet(lambda: main(["--skills-root", project, "settle", "--item", "11",
                                        "--root", repo, "--answer", "a", "--record", "b",
                                        "--by", "the person", "--finding", "f1"]))
        cli_settled = reader.as_blocks(load(path_eleven, "11").get("settled"))
        check_that("`settle --finding` runs from the command line: a finding the shown pass "
                   "counted is kept bound to it, and one it did not count is refused",
                   cli_refused == 1 and cli_kept == 0 and len(cli_settled) == 2
                   and cli_settled[-1].get("finding") == "f1"
                   and cli_settled[-1].get("pass") == critic.claims_digest(capped),
                   str(cli_settled))
        eleven_bundle = load(path_eleven, "11")
        eleven_answer = reader.as_blocks(eleven_bundle.get("settled"))[0]
        for shape, bad, wanted in (
            ("an answer bound to a finding with no pass digest",
             {key: value for key, value in eleven_answer.items() if key != "pass"}, "only"),
            ("an answer bound to a head that is no commit", {**eleven_answer, "head": "HEAD"},
             "`head`"),
        ):
            planted_eleven: reader.Block = {**eleven_bundle, "settled": [bad]}
            ok, detail = refused(lambda: validate(planted_eleven), wanted)
            check_that(f"a bundle carrying {shape} is refused", ok, detail)
        check_that("`qa_passes` is read from the configuration, its default where none is stated",
                   passes_cap(_Shim(resolved, {"qa_passes": 2})) == 2
                   and passes_cap(_Shim(resolved, {})) == DEFAULT_PASSES, "")
        check_that("`settle` and `at-cap` run from the command line, each refusing the route",
                   _quiet(lambda: main(["--skills-root", project, "settle", "--item", "9",
                                        "--root", repo, "--answer", "a", "--record", "b",
                                        "--by", "the person"])) == 1
                   and _quiet(lambda: main(["--skills-root", project, "at-cap", "--item", "9",
                                            "--root", repo, "--answer", KEEP,
                                            "--by", "the agent"])) == 1, "")
        nine_bundle = load(path_nine, "9")
        nine_confirmed = reader.as_block(nine_bundle.get("confirmed"))
        nine_shapes: list[tuple[str, reader.Block, str]] = [
            ("a dormant finding with no dormancy",
             {"confirmed": {**nine_confirmed, "dormant": [{"id": "f2", "claim": "c"}]}}, "dormancy"),
            ("carried findings with nobody who carried them",
             {"confirmed": {key: value for key, value in nine_confirmed.items()
                            if key != "carried_by"}}, "carry"),
            ("an answer at the cap that is neither keep nor carry",
             {"passes": [{"head": head, "answer": "maybe", "findings": "0" * 64, "by": "p",
                          "taken": "t"}]}, "maybe"),
            ("a refused pass naming no digest of what the critic wrote",
             {"passes": [{"head": head, "counted": ["f1"], "taken": "t"}]}, "`findings`"),
            ("a settled answer whose id is not s1, s2, ...",
             {"settled": [{"id": "x", "answer": "a", "record": "r", "by": "p", "taken": "t"}]},
             "'x'"),
            ("a settled answer naming nobody who gave it",
             {"settled": [{"id": "s1", "answer": "a", "record": "r", "taken": "t"}]}, "`by`"),
        ]
        for shape, edit, wanted in nine_shapes:
            planted_nine: reader.Block = {**nine_bundle, **edit}
            ok, detail = refused(lambda: validate(planted_nine), wanted)
            check_that(f"a bundle carrying {shape} is refused", ok, detail)

        print("the body's section, rendered from the ledger")
        holding = current(resolved, repo, "7")
        rendered = its_section(holding)
        rows = [line for line in rendered.splitlines() if line.startswith("| c")]
        check_that("the section has one row per ledger criterion, in the ledger's order",
                   [row.split(":", 1)[0] for row in rows] == ["| c1", "| c2", "| c3"], rendered)
        check_that("each row carries the ledger's wording and the bundle's reading",
                   "the page lists every order" in rows[0] and f"| {PASSING} |" in rows[0]
                   and "no customer channel exists outside production" in rows[2], rendered)
        check_that("each row is five cells, a pipe inside a cell escaped",
                   all(len(re.split(r"(?<!\\)\|", row)) == 7 for row in rows)
                   and _cell("a | b\nc") == "a \\| b c", rendered)
        check_that("the section names the head it was read at and that the bundle holds",
                   head in rendered.splitlines()[0] and "The bundle holds." in rendered, rendered)
        draft = "## Summary\n\nWhat changed.\n\n## Open items\n\nNone.\n"
        body = with_both(draft, rendered)
        check_that("the section is written before the open-items section",
                   body.index(f"## {SECTION}") < body.index("## Open items")
                   and body.startswith("## Summary"), body)
        check_that("writing it again over the same state changes nothing",
                   into(body, rendered) == body, into(body, rendered))
        verdict = put(holding, body, head, head, True)
        check_that("a body carrying the section as rendered at the head puts the ask",
                   verdict["put"] is True, str(verdict))
        edited = body.replace(f"| {PASSING} |", f"| {PASSING} (checked by hand) |", 1)
        verdict = put(holding, edited, head, head, True)
        check_that("a section edited by hand withdraws the ask",
                   verdict["put"] is False and "written by hand" in str(verdict["withdrawn"]),
                   str(verdict))
        verdict = put(holding, draft, head, head, True)
        check_that("a body with no section withdraws the ask",
                   verdict["put"] is False and "no `Evidence` section" in str(verdict["withdrawn"]),
                   str(verdict))
        doubled = body + f"\n## {SECTION}\n\n{rendered}\n"
        check_that("a body stating the section twice withdraws the ask",
                   put(holding, doubled, head, head, True)["put"] is False, "put")
        ok, detail = refused(lambda: into(doubled, rendered), "2 times")
        check_that("a body stating the section twice is not written into", ok, detail)
        verdict = put(holding, body, "1" * 40, head, True)
        check_that("a change whose head is not the tree's withdraws the ask",
                   verdict["put"] is False and "not read at the head" in str(verdict["withdrawn"]),
                   str(verdict))
        ok, detail = refused(lambda: put(holding, body, head[:12], head, True), "whole commit")
        check_that("an abbreviated head is refused", ok, detail)
        verdict = put(holding, body, head, head, False)
        check_that("a tree carrying changes beyond its head withdraws the ask",
                   verdict["put"] is False and "beyond its head" in str(verdict["withdrawn"]),
                   str(verdict))
        annotated = body.replace(f"## {choices.SECTION}", "### c1\n\npassing, checked by hand\n\n"
                                 f"## {choices.SECTION}", 1)
        verdict = put(holding, annotated, head, head, True)
        check_that("text written by hand under a subheading inside the section withdraws the ask",
                   verdict["put"] is False and "written by hand" in str(verdict["withdrawn"]),
                   str(verdict))
        check_that("rendering into such a body replaces the subheading with the section",
                   into(annotated, rendered) == body, into(annotated, rendered))
        check_that("a backslash before a pipe in a cell is escaped too, so the cell stays one",
                   _cell("a \\| b") == "a \\\\\\| b"
                   and len(re.split(r"(?<!\\)(?:\\\\)*\|", f"| {_cell('a \\| b')} |")) == 3,
                   _cell("a \\| b"))
        lone = ledger.load(ledger_path, "7")
        copied: object = json.loads(json.dumps(load(path, "7")))
        planted_bundle = reader.as_block(reader.as_value(copied))
        planted_bundle["criteria"] = [*reader.as_blocks(planted_bundle.get("criteria")),
                                      {"id": "c9", "reason": "x"}]
        ok, detail = malformed(lambda: latest(planted_bundle, lone), "c9")
        check_that("a bundle criterion the ledger does not hold is refused by the one derivation",
                   ok, detail)
        bare = with_both(draft, its_section(None))
        verdict = put(None, bare, head, head, True)
        check_that("an item keeping no ledger renders what its change owes, and the ask is put over it",
                   "No test plan is kept for issue 70" in its_section(None) and verdict["put"] is True
                   and verdict["ledger"] is False, str(verdict))
        body_file = os.path.join(where, "body.md")
        with open(body_file, "w", encoding="utf-8") as out:
            out.write(draft)
        check_that("`render --into` writes the section into the body file",
                   _quiet(lambda: main(["--skills-root", project, "render", "--item", "7",
                                        "--root", repo, "--into", body_file])) == 0
                   and _body(body_file) == body, _body(body_file))
        import _merge_record as merge_record  # noqa: E402 -- the record a person's answer is
        import try_it  # noqa: E402 -- § 53's run marker

        a_change = "an-owner/a-repository#7"

        def on_host(at: str, comments: list[str] | None = None,
                    code: int = 0) -> Callable[[list[str], int], tuple[int, str]]:
            return planted_hosts._a_host(comments=comments, head=at, code=code)  # noqa: SLF001

        def asked(at: str, host: Callable[[list[str], int], tuple[int, str]] | None = None,
                  *, change: str | None = a_change) -> int:
            argv = ["--skills-root", project, "ask", "--item", "7", "--root", repo,
                    "--body", body_file, "--head", at]
            if change is not None:
                argv += ["--change", change]
            try:
                return _quiet(lambda: main(argv, host=host or on_host(at)))
            except SystemExit as stopped:
                return stopped.code if isinstance(stopped.code, int) else 2

        check_that("⛔ `ask` exits 1 where nobody read the documents that describe the product (§ 62)",
                   asked(head) == 1, "")
        for each in ("7", "70"):
            _product_documents_suite.plant(reader.load(project), repo, each)
        check_that("`ask` exits 0 where the ask may be put", asked(head) == 0, "")
        shapes: tuple[tuple[str, str | None], ...] = (
            ("no review of the documents is kept", None),
            ("a finding of that review is open", "open"))
        for label, reviewed in shapes:
            _product_documents_suite.plant(reader.load(project), repo, "7", review=reviewed)
            check_that(f"⛔ `ask` exits 1 where {label}", asked(head) == 1, "")
        _product_documents_suite.plant(reader.load(project), repo, "7")
        check_that("⛔ `ask` with no `--change` is refused at the command line, exit 2",
                   asked(head, change=None) == 2, "")
        check_that("⛔ `ask` exits 2 where the host does not answer, never 0",
                   asked(head, on_host(head, code=1)) == 2, "")
        check_that("⛔ `ask` exits 1 where the change's head on the host has moved",
                   asked(head, on_host("b" * 40)) == 1, "")

        def over_the_base(answers: Callable[[], list[str]]) -> int:
            def the_project(whole: reader.Config, slug: str) -> reader.Config | None:
                return whole if slug else None

            def on(resolved: reader.Config, base: str | None = None) -> bool:
                return bool(resolved) and base is None

            def held(resolved: reader.Config, root: str, base: str, head: str,
                     host: base_runs.Host | None = None) -> list[str]:
                return answers() if resolved and root and base and head and host else ["unread"]

            before = base_runs.for_change, base_runs.applies, base_runs.held
            base_runs.for_change, base_runs.applies, base_runs.held = the_project, on, held
            try:
                return asked(head)
            finally:
                base_runs.for_change, base_runs.applies, base_runs.held = before

        def unanswered() -> list[str]:
            raise base_runs.Unread("the runs on `main` were not read")

        check_that("⛔ `ask` exits 1 where a check is red on the base (§ 2)",
                   over_the_base(lambda: ["`Units` is red on `main`"]) == 1, "")
        check_that("and 0 where none holds this change", over_the_base(list) == 0, "")
        check_that("⛔ and 2 where the base could not be read, never 0",
                   over_the_base(unanswered) == 2, "")

        print("the done checks the ask is held to (§ 7, issue 801)")
        checked = "human_verification"
        project_done = planted_hosts._a_config([])  # noqa: SLF001 -- the guard's own stand-in
        project_done.data["done"] = [{"check": checked, "answered_by": "human", "stop": "x"},
                                     {"check": "merged", "answered_by": "procedure", "stop": "x"}]
        answered = merge_record.record_body(checked, "it works", "a-person", "x", head,
                                            merge_record.APPROVED)
        withheld, as_offer = done_held(project_done, a_change, head, on_host(head))
        check_that("an unanswered `human_verification` withdraws nothing: the ask is put as the "
                   "merge offer (issue 873)", withheld == [] and as_offer, f"{withheld}")
        verdict = put(None, with_both(draft, its_section(None)), head, head, True, withheld, as_offer)
        check_that("and `ask` says so, naming the command that composes it",
                   verdict["put"] is True and verdict["offer"] is True
                   and "merge_offer.py compose" in str(verdict["put_as"]), str(verdict))
        verdict = put(None, with_both(draft, its_section(None)), head, head, True)
        check_that("where no check waits it is the plain ask", verdict["offer"] is False
                   and verdict["put_as"] == "the merge ask", str(verdict))
        failed = merge_record.record_body(checked, "it fails", "a-person", "x", head, "declined")
        withheld, as_offer = done_held(project_done, a_change, head, on_host(head, [failed]))
        check_that("⛔ one a person declined at this head withdraws the ask, naming the check",
                   len(withheld) == 1 and f"`{checked}`" in withheld[0] and not as_offer,
                   f"{withheld}")
        verdict = put(None, with_both(draft, its_section(None)), head, head, True, withheld)
        check_that("and the reason stands among the ask's withdrawals",
                   verdict["put"] is False and withheld[0] in reader.as_texts(verdict["withdrawn"]),
                   str(verdict))
        project_done.data["try_it"] = {"target": "a-local-stack"}
        withheld, _ = done_held(project_done, a_change, head, on_host(head, [answered]))
        check_that("⛔ with a target set, the answer alone withdraws it for the missing run, "
                   "naming `try_it.py start`",
                   len(withheld) == 1 and "no try-it run" in withheld[0]
                   and "try_it.py start" in withheld[0], f"{withheld}")
        run = try_it.RUN_MARKER.format(head=head) + "\n### Try-it run"
        check_that("the run at the head and the answer: nothing withdraws it",
                   done_held(project_done, a_change, head, on_host(head, [run, answered]))
                   == ([], False))
        unread_ok, unread_detail = False, "held"
        try:
            done_held(project_done, a_change, head, on_host(head, code=1))
        except Unreadable as error:
            unread_ok, unread_detail = "could not be read on the host" in str(error), str(error)
        check_that("⛔ a host that does not answer is unreadable, never no reason", unread_ok,
                   unread_detail)
        print("the newest run of a body-reading gate the ask is held to (§ 7, issue 839)")

        def gate_project(types: str) -> str:
            # A project of its own, so the suite's configuration and its digest stay as they are.
            beside = os.path.join(where, f"gated-{len(types)}")
            os.makedirs(beside, exist_ok=True)
            made = plants._scratch_project(beside, repo,  # noqa: SLF001
                                           os.path.join(beside, "store"))
            gated_yaml = os.path.join(made, ".claude", "mjolnir.yaml")
            with open(gated_yaml, encoding="utf-8") as handle:
                text = handle.read()
            with open(gated_yaml, "w", encoding="utf-8") as handle:
                handle.write(text.replace(
                    'repo: "OWNER/REPO"', 'repo: "an-owner/a-repository"', 1).replace(
                    "  checks: []",
                    '  checks:\n    - workflow: "A body-reading workflow"\n'
                    f'      triggers: ["pull_request({types}) -> *"]', 1))
            return made

        gate_body = os.path.join(where, "gate-body.md")
        with open(gate_body, "w", encoding="utf-8") as out:
            out.write(with_both(draft, its_section(None)))

        def a_gate_run(ident: int, status: str, conclusion: str, started: str) -> reader.Block:
            return {"databaseId": ident, "status": status, "conclusion": conclusion,
                    "createdAt": started, "startedAt": started, "event": "pull_request",
                    "url": f"https://a-host/runs/{ident}"}

        early_green = a_gate_run(21, "completed", "success", "2026-01-01T00:00:10Z")
        gate_shapes: dict[str, list[reader.Value]] = {
            "queued": [early_green, a_gate_run(22, "queued", "", "2026-01-01T00:05:00Z")],
            "green": [early_green, a_gate_run(22, "completed", "success",
                                              "2026-01-01T00:05:00Z")],
            "red": [early_green, a_gate_run(22, "completed", "failure",
                                            "2026-01-01T00:05:00Z")],
            "stale": [early_green],
        }

        def gate_asked(made: str, shape: str, code: int = 0) -> tuple[int, str]:
            host = planted_hosts._a_host(head=head, gate=gate_shapes[shape],  # noqa: SLF001
                                         edited="2026-01-01T00:04:00Z", gate_code=code)
            # Item 70 keeps no ledger: the store is the clone's (§ 11), so a configuration of
            # its own no longer hides item 7's.
            argv = ["--skills-root", made, "ask", "--item", "70", "--root", repo,
                    "--body", gate_body, "--head", head, "--change", a_change]
            printed = io.StringIO()
            # This project's change is the stand-in host's alone, with no commit of it in the
            # clone, so § 38's reading of a rules file's split is stood in for: `rules_files.py`
            # and `enforce.py` hold it over real commits.
            read_split = rules_files.landing_reason

            def no_split(_root: str, _base: str, _head: str, _config: reader.Config) -> list[str]:
                return []

            setattr(rules_files, "landing_reason", no_split)
            try:
                with contextlib.redirect_stdout(printed), \
                        contextlib.redirect_stderr(io.StringIO()):
                    try:
                        exited = main(argv, host=host)
                    except SystemExit as stopped:
                        exited = stopped.code if isinstance(stopped.code, int) else 2
            finally:
                setattr(rules_files, "landing_reason", read_split)
            return exited, printed.getvalue()

        edited_gate = gate_project("opened, edited, synchronize")
        exited, printed = gate_asked(edited_gate, "queued")
        check_that("⛔ PR 831's shape: the newer gate run queued, `ask` exits 1 printing the "
                   "workflow, the queued run and settle's wait",
                   exited == 1 and "A body-reading workflow" in printed
                   and "run 22" in printed and "--invoke settle" in printed
                   and "--argument wait" in printed, f"{exited} {printed[:300]}")
        exited, printed = gate_asked(edited_gate, "green")
        check_that("the newer gate run concluded green: `ask` exits 0", exited == 0,
                   f"{exited} {printed[:300]}")
        exited, printed = gate_asked(edited_gate, "red")
        check_that("⛔ the newer gate run concluded red: exit 1, the earlier green not counted",
                   exited == 1 and "run 21" in printed and "not counted" in printed,
                   f"{exited} {printed[:300]}")
        exited, printed = gate_asked(edited_gate, "stale")
        check_that("⛔ the newest green started before the last body edit: exit 1, naming "
                   "run 21 to re-run",
                   exited == 1 and "--invoke rerun" in printed and "--argument 21" in printed,
                   f"{exited} {printed[:300]}")
        check_that("⛔ a gate listing the host does not answer: exit 2",
                   gate_asked(edited_gate, "queued", code=1)[0] == 2, "")
        unedited_gate = gate_project("opened, synchronize")
        for shape in ("queued", "red", "stale"):
            check_that(f"a workflow whose triggers do not name `edited` withdraws nothing "
                       f"({shape}): exit 0", gate_asked(unedited_gate, shape)[0] == 0, "")
        dirt = os.path.join(repo, "dirt.txt")
        with open(dirt, "w", encoding="utf-8") as out:
            out.write("not committed\n")
        try:
            check_that("`ask` exits 1 where the tree carries a file beyond its head",
                       asked(head) == 1, "")
        finally:
            os.remove(dirt)

        print("evidence from an earlier head")
        with open(os.path.join(repo, "a.txt"), "w", encoding="utf-8") as handle:
            handle.write("two\n")
        ledger._git(repo, "commit", "-q", "-am", "two")  # noqa: SLF001
        later = ledger.binding(repo, config)
        answer = read(load(path, "7"), item_ledger, later)
        refusals = {reader.as_text(entry.get("id")) for entry in reader.as_blocks(answer["refused"])}
        check_that("a passing criterion read at a later head is refused, never passing",
                   refusals == {"c1", "c2"} and answer["holds"] is False, str(answer))
        check_that("the critic's pass at the earlier head no longer confirms",
                   reader.as_block(answer["critic"]).get("confirmed") is False, str(answer))
        moved_head = ledger.head(repo)
        verdict = put(answer, body, moved_head, moved_head, True)
        check_that("a bundle that predates the head withdraws the ask, naming each stale reading",
                   verdict["put"] is False
                   and "criterion c1's reading is stale" in str(verdict["withdrawn"])
                   and "QA critic's pass was taken before" in str(verdict["withdrawn"]),
                   str(verdict))
        verdict = put(answer, with_both(body, its_section(answer)), moved_head, moved_head, True)
        check_that("rendering the section again at the new head does not put the ask",
                   verdict["put"] is False and verdict["withdrawn"] != [], str(verdict))
        check_that("`ask` exits 1 where the bundle predates the head",
                   asked(moved_head) == 1, "")

        print("a bundle edited by hand")
        with open(path, encoding="utf-8") as handle:
            on_disk: object = json.load(handle)
        kept = reader.as_block(reader.as_value(on_disk))

        def plant(edit: Callable[[reader.Block], None], fragment: str, name: str) -> None:
            parsed: object = json.loads(json.dumps(kept))
            copy = reader.as_block(reader.as_value(parsed))
            edit(copy)
            with open(path, "w", encoding="utf-8") as out:
                json.dump(copy, out)
            ok, detail = malformed(lambda: load(path, "7"), fragment)
            check_that(name, ok, detail)

        def newest(bundle: reader.Block, ident: str) -> reader.Block:
            for entry in reader.as_blocks(bundle.get("criteria")):
                if entry.get("id") == ident:
                    return reader.as_blocks(entry.get("readings"))[-1]
            raise AssertionError(ident)

        def no_count(bundle: reader.Block) -> None:
            newest(bundle, "c1")["executed"] = None

        def zero_count(bundle: reader.Block) -> None:
            newest(bundle, "c1")["executed"] = 0

        def passing_over_red(bundle: reader.Block) -> None:
            newest(bundle, "c1")["status"] = 1

        def failing_made_passing(bundle: reader.Block) -> None:
            for entry in reader.as_blocks(bundle.get("criteria")):
                if entry.get("id") == "c2":
                    reader.as_blocks(entry.get("readings"))[0]["state"] = PASSING

        def count_not_printed(bundle: reader.Block) -> None:
            for entry in reader.as_blocks(bundle.get("criteria")):
                if entry.get("id") == "c2":
                    first_reading = reader.as_blocks(entry.get("readings"))[0]
                    first_reading["executed"] = 1
                    first_reading["state"] = PASSING

        def reasonless(bundle: reader.Block) -> None:
            for entry in reader.as_blocks(bundle.get("criteria")):
                if entry.get("id") == "c3":
                    entry["reason"] = ""

        def live_env(bundle: reader.Block) -> None:
            reader.as_block(newest(bundle, "c1")["environment"])["kind"] = "production"

        def another_item(bundle: reader.Block) -> None:
            bundle["item"] = "8"

        plant(no_count, "no executed count", "a passing reading with no executed count is refused")
        plant(zero_count, "no executed count", "a passing reading that executed nothing is refused")
        plant(passing_over_red, "the state is the run's", "passing over a non-zero exit is refused")
        plant(failing_made_passing, "no executed count",
              "a failing reading rewritten as passing is refused")
        plant(count_not_printed, "not what its § 16 lines say",
              "an executed count its own § 16 lines never printed is refused")
        plant(reasonless, "no written reason", "an uncovered criterion with no reason is refused")
        plant(live_env, "never against a live environment",
              "a reading naming another environment than the local tree is refused")
        plant(another_item, "item '8'", "a bundle read for another item is refused")
        with open(path, "w", encoding="utf-8") as out:
            json.dump(kept, out)

        print("the command line")
        check_that("`read` exits 1 on a bundle that does not hold",
                   _quiet(lambda: main(["--skills-root", project, "read", "--item", "7",
                                        "--root", repo])) == 1, "")
        check_that("`take` exits 0 on a passing reading",
                   _quiet(lambda: main(["--skills-root", project, "take", "--item", "7",
                                        "--criterion", "c1", "--root", repo,
                                        "--command", good])) == 0, "")
        check_that("`uncover` with a blank reason exits 1",
                   _quiet(lambda: main(["--skills-root", project, "uncover", "--item", "7",
                                        "--criterion", "c2", "--reason", " ",
                                        "--root", repo])) == 1, "")
        check_that("`read` with no ledger kept exits 2",
                   _quiet(lambda: main(["--skills-root", project, "read", "--item", "99",
                                        "--root", repo])) == 2, "")

    print("\nWhat a change's tests have shown, and the section that shows it (proof.py):")
    import _proof_suite  # noqa: PLC0415

    failures += _proof_suite.self_test()
    import _evidence_suite  # noqa: PLC0415

    _evidence_suite.qa_cases(check_that)
    print("\nA dormant finding the QA critic's pass kept (_qa_dormant.py):")
    import _qa_dormant_suite  # noqa: PLC0415

    failures += _qa_dormant_suite.self_test()
    print(f"{'FAILED' if failures else 'passed'}: {failures} failure(s)")
    return 1 if failures else 0


def _refusal(call: Callable[[], object]) -> Exception | None:
    try:
        call()
    except Exception as error:  # noqa: BLE001 -- the suite names which refusal it was
        return error
    return None


class _Shim:
    """A configuration reading `data` in place of the loaded one, for the suite's live arms."""

    def __init__(self, resolved: reader.Config, data: reader.Block) -> None:
        self.resolved = resolved
        self.data = data

    def get(self, path: str, default: reader.Value = None) -> reader.Value:
        held: reader.Value = self.data
        for part in path.split("."):
            if not isinstance(held, dict) or part not in held:
                return default
            held = held[part]
        return held


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, self_test))
