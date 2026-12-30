from __future__ import annotations

import concurrent.futures
import contextlib
import fcntl
import io
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import NoReturn, Optional, Union

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _deploy_checks as checks  # noqa: E402
import _ports  # noqa: E402
import _served  # noqa: E402
import _test_transcripts as shapes  # noqa: E402
import check_reply_defers_nothing as reply_check  # noqa: E402
import config  # noqa: E402
import deploy_check  # noqa: E402
import found_work  # noqa: E402
import held  # noqa: E402
import holder  # noqa: E402
import port  # noqa: E402
import verify  # noqa: E402
from _planted_deploys import (  # noqa: E402
    FAIL, LOADS, OTHER, PASS, PASSES, SAVES, SESSION, TARGET, UMBRELLA, World, environment, world,
)

Check = Callable[[str, object, object], None]


def _results(answer: config.Block) -> config.Value:
    return answer.get("result")


def _defects(answer: config.Block) -> list[config.Block]:
    return config.as_blocks(answer.get("defects"))


def _words(answer: Mapping[str, object]) -> str:
    return json.dumps(answer, default=str, ensure_ascii=False)


# --- the start ---------------------------------------------------------------


def start_cases(check: Check) -> None:
    print("\nThe start of a run:")
    with world() as made:
        none = made.do("open")
        both = made.do("open", "--target", TARGET, "--target", OTHER)
        check("the target is asked for",
              none[0] == both[0] == deploy_check.ASK and TARGET in _words(none[1])
              and OTHER in _words(none[1]) and "more than one was named" in _words(both[1])
              and not checks.runs(str(made.root)), (none, both))
        opened = made.open()
        again = made.open()
        check("and a named one opens a run, which a second start goes on with",
              opened["opened"] and again["run"] == opened["run"]
              and len(checks.runs(str(made.root))) == 1, again)
        other = made.do("open", "--target", OTHER)
        check("⛔ a second target is refused while the first is checked",
              other[0] == deploy_check.REFUSED and "one target" in _words(other[1]), other)
    with world() as made:
        shipped = config.load(str(made.root)).get("deploy")
        made.configure(PASSES, deploy=config.as_list(shipped)[:1],
                       verify={"smoke": {}, "identity": {TARGET: "cat served"}})
        alone = made.do("open")
        check("⛔ also where the project states only one target",
              alone[0] == deploy_check.ASK and not checks.runs(str(made.root)), alone)
    lacking: tuple[tuple[str, config.Block, str], ...] = (
            ("`deploy`", {"deploy": [], "verify": {"carrier": "none", "absent_reason": "planted"}},
             "no deploy target"),
            ("`verify.carrier`", {"verify": {"carrier": "none", "absent_reason": "planted"}},
             "a project that judges nothing"),
            (f"`verify.identity.{TARGET}`",
             {"verify": {"identity": {OTHER: "cat served"}, "smoke": {}}}, "no identity"),
            ("`deploy[].batch`", {"batch": None, "advances": "none"}, "no batch command"))
    for setting, stated, label in lacking:
        with world(PASSES, **stated) as made:
            code, answer = made.do("open", "--target", TARGET)
            check(f"a missing part is named: {label}",
                  code == deploy_check.REFUSED and setting in _words(answer)
                  and not checks.runs(str(made.root)), answer)
    with world(batch='test "{deploy:purpose}" != check && cat carried') as made:
        made.open()
        code, answer = made.do("items")
        check("a batch command that refuses the check stops the run",
              code == deploy_check.REFUSED and "`deploy[].batch`" in _words(answer)
              and "`check`" in _words(answer)
              and not checks.load(str(made.root), made.run)["rounds"], answer)


# --- the smoke test ----------------------------------------------------------


def smoke_cases(check: Check) -> None:
    print("\nThe smoke test:")
    with world("echo 'executed 2'; exit 1") as made:
        made.open()
        closed = made.round(smoke_cause=deploy_check.DEPLOY)
        listed = made.do("entries")[1]
        check("a failed smoke test is a defect while every item passes",
              _results(closed) == checks.DEFECTS and len(_defects(closed)) == 1
              and "the smoke test" in _words(listed) and made.served in _words(listed), closed)
    with world("echo 'executed 2'; exit 1") as made:
        made.open()
        made.do("items")
        made.do("smoke")
        code, asked = made.do("cause", "--is", "unknown", "--shown", "the log is empty")
        for item in ("1", "2", "3"):
            made.read(item, {LOADS: PASS})
        early = made.do("close-round")
        made.do("cause", "--is", "environment", "--shown", "the person said so")
        late = made.do("close-round")
        check("an unknown cause is asked",
              code == deploy_check.ASK and config.as_blocks(
                  config.as_block(asked["question"])["questions"])
              and early[0] == deploy_check.REFUSED and late[0] == deploy_check.ANSWERED
              and _results(late[1]) == checks.ENVIRONMENT, (asked, early, late))
    with world() as made:
        made.open()
        (made.root / "served").unlink()
        begun = made.do("items")[1]
        early = made.do("close-round")
        made.do("cause", "--is", "deploy", "--shown", "it exits at start: no such module")
        closed = made.do("close-round")[1]
        check("a crash on start is a defect of the deploy",
              begun["down"] and early[0] == deploy_check.REFUSED
              and _results(closed) == checks.DEFECTS and len(_defects(closed)) == 1
              and closed["rounds_with_defects"] == 1, closed)
    with world() as made:
        made.open()
        (made.root / "served").unlink()
        made.do("items")
        made.do("cause", "--is", "environment", "--shown", "the network is down")
        closed = made.do("close-round")[1]
        check("a target down for another reason counts no round",
              _results(closed) == checks.ENVIRONMENT and not _defects(closed)
              and closed["rounds_with_defects"] == 0 and closed["not_read"], closed)

    not_run: tuple[tuple[str, Optional[str], str], ...] = (
        ("none stated", None, "none is stated"),
        ("a command that cannot start", "./no-such-command", "could not start"),
        ("a count of zero", "echo 'executed 0'", "executed 0"),
        ("an exit 0 with no count", "echo fine", "no count"),
        ("a time-out", "sleep 5", "did not finish"))
    for label, command, why in not_run:
        with world(command) as made, short_limit():
            made.open()
            closed = made.round(smoke_cause="test" if label == "a time-out" else "")
            test = config.as_block(checks.last_round(
                checks.load(str(made.root), made.run)) or {}).get("smoke")
            said = config.as_block(test)
            check(f"a smoke test that did not run says why: {label}",
                  said.get("result") == deploy_check.NOT_RUN and why in _words(said), said)
            check(f"a round without a smoke test is not clean: {label}",
                  _results(closed) == checks.INCOMPLETE and "the smoke test" in _words(
                      {"not_read": closed["not_read"]}), closed)
    with world("touch ran; echo 'executed 1'", credentials=["A_TOKEN"]) as made, \
            environment(A_TOKEN=None):
        made.open()
        closed = made.round()
        check("a missing credential counts no round",
              "A_TOKEN" in _words(closed) and not (made.root / "ran").exists()
              and not _defects(closed) and _results(closed) == checks.ENVIRONMENT
              and closed["rounds_with_defects"] == 0, closed)
        with environment(A_TOKEN="a-planted-value"):
            made.configure("echo $A_TOKEN; echo 'executed 1'", credentials=["A_TOKEN"])
            made.do("items")
            ran = made.do("smoke")[1]
            check("⛔ and its value is never in the output that is kept",
                  "a-planted-value" not in _words(ran) and "$A_TOKEN" in _words(ran)
                  and "a-planted-value" not in _words(checks.load(str(made.root), made.run)), ran)
    with world("touch staging-ran; echo 'executed 1'") as made:
        made.open()
        made.do("items")
        made.do("smoke")
        check("each target gets its own smoke test",
              (made.root / "staging-ran").exists() and not (made.root / "other-ran").exists(), "")
    with world(None) as made:
        made.open()
        made.do("items")
        said = made.do("smoke")[1]
        check("a target that states none gets none",
              "not run" in _words(said) and f"verify.smoke.{TARGET}" in _words(said)
              and not (made.root / "other-ran").exists(), said)


def meanwhile_cases(check: Check) -> None:
    launch = deploy_check._launch
    with world() as made:
        made.open()
        made.do("items")

        def while_it_runs(command: str, at: str, seconds: float) -> tuple[Optional[int], str]:
            made.do("defect", "--what", "the total is stale", "--seen", "on a phone", "--by",
                    "person")
            made.read("1", {LOADS: PASS, SAVES: PASS})
            return launch(command, at, seconds)

        deploy_check._launch = while_it_runs
        try:
            passed = made.do("smoke")
        finally:
            deploy_check._launch = launch
        for item in ("2", "3"):
            made.read(item, {LOADS: PASS, SAVES: PASS})
        closed = made.do("close-round")
        check("⛔ what is recorded while the smoke test runs is not lost",
              passed[0] == 0 and closed[0] == 0 and _results(closed[1]) == "defects"
              and [one["what"] for one in _defects(closed[1])] == ["the total is stale"],
              (passed, closed))


def lost_cases(check: Check) -> None:
    print("\nNothing recorded is lost, and nothing unread is passed over:")
    serves = deploy_check._now_served
    with world() as made:
        made.open()
        made.do("items")
        reads: list[int] = []
        said: list[int] = []

        def while_it_reads(run: deploy_check.Run) -> tuple[Optional[str], str]:
            reads.append(1)
            if len(reads) == 2:
                said.append(made.do("defect", "--what", "the total is stale", "--seen",
                                    "on a phone", "--by", "person")[0])
            return serves(run)

        deploy_check._now_served = while_it_reads
        try:
            made.do("smoke")
        finally:
            deploy_check._now_served = serves
        last = checks.last_round(checks.load(str(made.root), made.run)) or {}
        check("⛔ what is recorded while the served commit is read is not lost",
              said == [0] and [one["what"] for one in _defects(last)] == ["the total is stale"]
              and bool(last.get("smoke")), (said, last))
    with world() as made:
        made.open()
        made.round([("1", LOADS)])
        made.fix(deploy=False)
        made.login = None
        blind = made.tracker().advance_to("accepted", "1", as_writer=_ports.PROCEDURE,
                                          approval="the person's go")
        check("⛔ a reading whose author cannot be told accepts nothing", not blind.performed,
              blind.detail)
    leaves_out: config.Block = {
        "name": TARGET, "not_live": True, "invoke": "command", "command": "echo ran >> deploys",
        "advances": "deployed", "grouping": "none", "requires_role": "none", "publishes": False,
        "batch": "cat carried", "excludes": {"labels": ["release"]}}
    other = {key: value for key, value in leaves_out.items() if key != "excludes"}
    with world(deploy=[leaves_out, {**other, "name": OTHER}]) as made:
        made.items["1"]["labels"] = [{"name": "release"}]
        made.open()
        listed = made.do("items")[1]
        check("an item the target leaves out is named",
              "1" in _words({"left_out": listed["left_out"]})
              and "1" not in [one["item"] for one in config.as_blocks(listed["items"])], listed)
    for ended in (False, True):
        with world() as made:
            made.open()
            made.round([("1", LOADS)])
            made.file()
            made.do("tell")
            made.comments[UMBRELLA].append({"author": "builder", "body": checks.render_fix(
                TARGET, 1, made.served, "fixed in another clone")})
            if ended:
                made.comments[UMBRELLA].append({"author": "builder", "body": checks.render_end(
                    TARGET, checks.CLEAN, "no defect found")})
            again = made.open()
            check("a run that ended clean in another clone is not continued" if ended
                  else "a fix recorded in another clone is not asked for again",
                  (again["umbrella"] is None and again["rounds_with_defects"] == 0) if ended
                  else (again["umbrella"] == UMBRELLA
                        and not str(again["next"]).startswith("fix the umbrella item")), again)
    with world() as made:
        made.comments["1"] = [{"author": "builder", "body": held.render_hold([{
            "id": "c1", "criterion": LOADS, "target": OTHER, "reader": "accept", "author": ""}])}]
        made.open()
        made.round([("1", LOADS)])
        made.fix()
        made.round()
        check("⛔ a failing reading is written on no hold of another target",
              made.tracker().held_unread("1", failing=True)[0] == [], made.bodies("1"))
    with world() as made:
        made.open()
        made.round([("1", LOADS)])
        made.fix()
        made.do("items")
        made.do("defect", "--what", "the total is stale", "--seen", "on a phone", "--by", "person")
        made.comments[UMBRELLA].append({"author": "builder", "body": checks.render_round(
            TARGET, 2, {"commit": made.served, "result": checks.DEFECTS, "defects": []})})
        again = made.open()
        made.fix()
        closed = made.round()
        check("⛔ a person's report outlives a round another clone went on from",
              again["rounds_with_defects"] == 2
              and [one["what"] for one in _defects(closed)] == ["the total is stale"],
              (again, closed))
    ran = _served._ran

    def hangs(command: str, root: str) -> NoReturn:
        raise subprocess.TimeoutExpired(command, 120)

    with world() as made:
        made.open()
        _served._ran = hangs
        try:
            begun = made.do("items")
            told = made.do("cause", "--is", "deploy", "--shown", "it hangs at start")
        finally:
            _served._ran = ran
        check("a target whose commit command hangs is down",
              begun[0] == 0 and bool(begun[1]["down"]) and told[0] == 0, (begun, told))
    with world() as made:
        made.open()
        made.do("items")
        made.do("defect", "--what", "the total is stale", "--seen", "on a phone", "--by", "person")
        made.do("stopped", "--why", "the person stops for today")
        made.open()
        closed = made.round()
        check("⛔ a person's report outlives a run stopped before any item was filed",
              [one["what"] for one in _defects(closed)] == ["the total is stale"], closed)


def reopened_cases(check: Check) -> None:
    print("\nA run opened again beside other work:")

    def reported(made: World) -> int:
        return made.do("defect", "--what", "the total is stale", "--seen", "on a phone", "--by",
                       "person")[0]

    def whats(answer: config.Block) -> list[config.Value]:
        return [one["what"] for one in _defects(answer)]

    with world() as made:
        root = str(made.root)
        made.open()
        made.do("stopped", "--why", "the person stops")
        first = checks.load(root, made.run)
        for number in range(2, 10):
            checks.save(root, {**first, "run": f"{TARGET}-{number}"})
        made.open()
        tenth = made.run
        made.do("items")
        reported(made)
        made.do("stopped", "--why", "the person stops for today")
        made.open()
        closed = made.round()
        check("⛔ the tenth run is read as later than the ninth",
              tenth == f"{TARGET}-10" and whats(closed) == ["the total is stale"], (tenth, closed))
    elsewhere = deploy_check._elsewhere

    def unanswered(tracker: _ports.Port, target: str) -> tuple[str, str]:
        raise checks.Unread("the search did not answer")

    with world() as made:
        made.open()
        made.round([("1", LOADS)])
        made.fix()
        made.do("items")
        reported(made)
        made.comments[UMBRELLA].append({"author": "builder", "body": checks.render_end(
            TARGET, checks.CLEAN, "no defect found")})
        deploy_check._elsewhere = unanswered
        try:
            refused = made.do("open", "--target", TARGET)[0]
        finally:
            deploy_check._elsewhere = elsewhere
        made.open()
        closed = made.round()
        check("⛔ a start that was refused loses no report",
              refused == deploy_check.REFUSED and whats(closed) == ["the total is stale"],
              (refused, closed))
    counted = deploy_check._counted
    with world() as made:
        made.open()
        made.round([("1", LOADS)])
        made.file()
        made.do("tell")
        kept = checks.path_of(str(made.root), made.run) + ".step.lock"
        waits: list[bool] = []

        def while_it_reads(tracker: _ports.Port, item: str, target: str) -> checks.Count:
            with open(kept, "a", encoding="utf-8") as handle:
                try:
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    waits.append(False)
                except BlockingIOError:
                    waits.append(True)
            return counted(tracker, item, target)

        deploy_check._counted = while_it_reads
        try:
            made.open()
        finally:
            deploy_check._counted = counted
        check("⛔ what records on a run waits while the run is opened again",
              waits != [] and all(waits), waits)
    serves = deploy_check._now_served
    with world() as made:
        made.open()
        made.do("items")
        reads: list[int] = []

        def moved(run: deploy_check.Run) -> tuple[Optional[str], str]:
            reads.append(1)
            if len(reads) == 1:
                made.serve(made.commit())
                made.do("items")
            return serves(run)

        deploy_check._now_served = moved
        try:
            code, said = made.do("smoke")
        finally:
            deploy_check._now_served = serves
        last = checks.last_round(checks.load(str(made.root), made.run)) or {}
        check("⛔ a smoke test that did not run on the new commit is not kept as one",
              code == deploy_check.REFUSED and "run `smoke` again" in _words(said)
              and not last["smoke"], (code, said, last))



def outage_cases(check: Check) -> None:
    print("\nA test that ran nothing, and a run ended after a failed environment:")
    with world("python3 no-such-smoke.py") as made:
        made.open()
        made.do("items")
        _, said = made.do("smoke")
        result = config.as_block(said["smoke"])
        check("⛔ a test whose file is missing did not run, though its interpreter answered",
              result["result"] == "not run" and "exited 2" in _words(result), result)
        for item in ("1", "2", "3"):
            made.read(item, {LOADS: PASS, SAVES: PASS})
        status, said = made.do("close-round")
        check("⛔ and the round does not close until its cause is stated",
              status == deploy_check.REFUSED and "why it failed" in _words(said), said)
        made.do("cause", "--is", "test", "--shown", "the test file is not in the repository")
        closed = made.do("close-round")[1]
        check("a test that is wrong itself is no defect, and the round is not clean",
              closed.get("result") == "incomplete" and not _defects(closed)
              and "not in the repository" in _words({"not_read": closed["not_read"]}), closed)
    ends: dict[str, tuple[Optional[str], int]] = {
        "environment": ("environment", 0), "deploy": ("defects", 0), "test": ("defects", 0),
        "unknown": (None, 3)}
    for kind, (ended, code) in ends.items():
        with world("test ! -e outage && echo 'executed 1'") as made:
            made.open()
            (made.root / "outage").write_text("")
            made.do("items")
            _, said = made.do("smoke")
            status, answer = made.do("cause", "--is", kind, "--shown", "the target's log")
            for item in ("1", "2", "3"):
                made.read(item, {LOADS: FAIL if item == "1" else PASS, SAVES: PASS})
            closed = made.do("close-round")[1]
            check(f"⛔ a test an outage stopped before its count takes a cause: {kind}",
                  config.as_block(said["smoke"])["result"] == "not run" and status == code
                  and closed.get("result") == ended, (said, answer, closed))
    for command in ("echo 'executed 0'; exit 5", "./no-such-command"):
        with world(command) as made:
            made.open()
            first = made.round()
            second = made.round(smoke_cause="environment")
            check(f"a test that ran nothing owes no cause, and takes one: {command}",
                  (first.get("result"), second.get("result")) == ("incomplete", "environment"),
                  (first, second))
    with world("echo 'executed 3'; exit 127") as made:
        made.open()
        made.do("items")
        result = config.as_block(made.do("smoke")[1]["smoke"])
        check("⛔ a test that counted its cases started, whatever it exited with",
              result["result"] == deploy_check.FAILED, result)
    with world("exit 0") as made:
        made.open()
        made.do("items")
        made.do("smoke")
        status, answer = made.do("cause", "--is", "environment", "--shown", "x")
        made.configure("echo 'executed 1'; exit 1")
        made.do("smoke")
        code, refused = made.do("cause", "--is", "test", "--shown", "x")
        check("a test that ran and failed is not blamed on itself",
              code == deploy_check.REFUSED, refused)
        check("a test that ended without an error takes no cause",
              status == deploy_check.REFUSED, answer)
    with world() as made:
        made.open()
        made.round([("1", LOADS)])
        made.fix()
        made.configure("echo 'executed 1'; exit 1")
        made.do("items")
        made.do("defect", "--what", "the total is stale", "--seen", "on a phone", "--by", "person")
        closed = made.round([("2", SAVES)], smoke_cause="environment")
        before = made.bodies(UMBRELLA)
        status, said = made.do("stopped", "--why", "the person ends it")
        added = made.bodies(UMBRELLA)[len(before):]
        check("⛔ a run ended after a failed environment writes no failed reading as a defect",
              closed.get("result") == "environment" and status == deploy_check.HALTED
              and SAVES not in added and SAVES not in str(said["defects_left"]),
              (closed, added, said))
        check("what the person reported in that round is still written",
              "the total is stale" in made.bodies(UMBRELLA), made.bodies(UMBRELLA))

@contextlib.contextmanager
def short_limit() -> Iterator[None]:
    kept = deploy_check.SMOKE_SECONDS
    deploy_check.SMOKE_SECONDS = 1
    try:
        yield
    finally:
        deploy_check.SMOKE_SECONDS = kept


# --- the items and the result of a round -------------------------------------


def round_cases(check: Check) -> None:
    print("\nThe items of a round, and what it found:")
    with world() as made:
        made.open()
        begun = made.do("items")[1]
        made.do("smoke")
        made.read("1", {LOADS: PASS})
        early = made.do("close-round")
        listed = {config.as_text(one["item"]): one["accepted"]
                  for one in config.as_blocks(begun["items"])}
        check("every served item is in the round",
              listed == {"1": False, "2": False, "3": True}
              and early[0] == deploy_check.REFUSED and "item 3 has no reading" in _words(early[1]),
              (begun, early))
        made.do("reading", "--item", "2", "--unread", "the page needs a login nobody has")
        made.read("3", {LOADS: PASS})
        closed = made.do("close-round")[1]
        check("an unread item is named and blocks a clean end",
              _results(closed) == checks.INCOMPLETE and "item 2 is unread" in _words(closed)
              and "a login nobody has" in _words(closed), closed)
    with world() as made:
        made.item("4", "no such status")
        made.deployed("1", "4")
        made.open()
        begun = made.do("items")[1]
        check("and a served item in no known status is named",
              "item 4" in _words({"unlisted": begun["unlisted"]}), begun)
    with world() as made:
        made.open()
        made.do("items")
        made.do("smoke")
        made.do("reading", "--item", "1", "--no-criteria")
        made.read("2", {"it matches the drawing": "the designer"}, bucket="no_referent")
        made.read("3", {LOADS: PASS})
        closed = made.do("close-round")[1]
        check("no criteria and no answer block a clean end",
              _results(closed) == checks.INCOMPLETE and "states no criteria" in _words(closed)
              and "it matches the drawing" in _words(closed) and not _defects(closed), closed)
    with world() as made:
        made.open()
        made.do("items")
        made.do("smoke")
        made.read("1", {"the release notes are out": "later"}, bucket="later_target")
        made.read("2", {LOADS: PASS})
        made.read("3", {LOADS: PASS})
        closed = made.do("close-round")[1]
        check("a criterion for a later target does not block",
              _results(closed) == checks.CLEAN and "the release notes are out" in _words(
                  {"held": closed["held_for_a_later_target"]}) and not _defects(closed), closed)
    with world() as made:
        made.open()
        made.do("items")
        made.do("smoke")
        foreign = made.read("1", {LOADS: PASS}, commit="f" * 40)
        for item in ("1", "2", "3"):
            made.read(item, {LOADS: PASS})
        made.serve(made.commit())
        closed = made.do("close-round")[1]
        check("a target that moved is not clean",
              _results(closed) == checks.MOVED and closed["rounds_with_defects"] == 0
              and foreign[0] == deploy_check.REFUSED and "no reading of this round" in _words(
                  foreign[1]), (closed, foreign))
    with world() as made:
        made.open()
        closed = made.round()
        waits = {config.as_text(one["item"])
                 for one in config.as_blocks(closed["waits_for_the_person"])}
        check("a clean first round changes nothing",
              _results(closed) == checks.CLEAN and not made.created and not made.comments
              and "redeploy" not in _words({"next": closed["next"]}), closed)
        check("and lists the items not accepted yet with their readings",
              waits == {"1", "2"} and LOADS in _words(closed), closed)
    with world() as made:
        made.open()
        made.do("items")
        made.do("smoke")
        made.do("defect", "--what", "the colours are not those of the drawing", "--seen",
                "the start page", "--by", "person")
        for item in ("1", "2", "3"):
            made.read(item, {LOADS: PASS})
        closed = made.do("close-round")[1]
        listed = made.do("entries")[1]
        check("a defect the person reports is an entry like the others",
              _results(closed) == checks.DEFECTS and "the colours" in _words(listed)
              and '"found_by": "person"' in _words(listed), listed)


# --- the umbrella item, the fix and the redeploy -----------------------------


def fix_cases(check: Check) -> None:
    print("\nThe umbrella item, the fix and the redeploy:")
    with world() as made:
        made.open()
        made.do("items")
        made.do("smoke")
        early = made.do("entries")
        made.read("1", {LOADS: FAIL})
        made.read("2", {SAVES: FAIL})
        made.read("3", {LOADS: PASS})
        made.do("defect", "--what", "the log fills the disk", "--seen", "the host of the target")
        made.do("close-round")
        listed = made.do("entries")[1]
        belongs = [config.as_text(one["belongs_to"])
                   for one in config.as_blocks(listed["entries"])]
        made.fix()
        check("three defects make one umbrella item",
              made.created == [UMBRELLA] and belongs == [
                  f"item 1, criterion: {LOADS}", f"item 2, criterion: {SAVES}",
                  "no deployed item"], listed)
        rounds = config.as_blocks(checks.load(str(made.root), made.run)["rounds"])
        check("the fix waits for the whole round",
              early[0] == deploy_check.REFUSED and "every defect of a round" in _words(early[1])
              and len([one for one in rounds if one["redeployed"]]) == 1, early)
        second = made.round([("3", SAVES)])
        listed = made.do("entries")[1]
        made.do("tell")
        check("a later defect goes into the same item after its merge",
              _results(second) == checks.DEFECTS and listed["umbrella"] == UMBRELLA
              and made.created == [UMBRELLA] and "item 3" in _words(listed), listed)
        check("an item that passed is read again",
              [one["item"] for one in _defects(second)] == ["3"]
              and second["next"] != "the run ended", second)
    with world() as made:
        made.open()
        made.round([("1", LOADS)])
        old = made.served
        commit = made.fix(deploy=False)
        after = made.do("state")[1]
        check("a merged fix leads to the redeploy", after["next"] == "redeploy", after)
        said = made.do("redeployed")
        made.do("items")
        refused = [made.do("items"), made.do("smoke"), made.read("1", {LOADS: PASS})]
        check("the old commit is not a redeploy",
              said[0] == deploy_check.REFUSED and old in _words(said[1])
              and all(one[0] == deploy_check.REFUSED and "serve the fix" in _words(one[1])
                      for one in refused), (said, refused))
        made.serve("a" * 40)
        unknown = made.do("redeployed")
        check("an ancestor test that failed is no answer",
              unknown[0] == deploy_check.REFUSED and "not established" in _words(unknown[1])
              and "no redeploy" not in _words(unknown[1]), unknown)
        made.serve(commit)
        check("and the commit that holds it is one", made.do("redeployed")[0] == 0, "")
    with world() as made:
        made.open()
        made.round([("1", LOADS)])
        made.fix()
        made.configure("echo 'executed 1'; exit 1")
        second = made.round(smoke_cause=deploy_check.DEPLOY)
        made.fix()
        made.configure(None)
        third = made.round()
        check("every round runs the smoke test",
              _results(second) == checks.DEFECTS and "the smoke test" in _words(second)
              and _results(third) == checks.INCOMPLETE, (second, third))
    with world() as made:
        made.open()
        first = made.round([("1", LOADS)])
        made.fix()
        second = made.round([("1", LOADS)])
        made.fix()
        third = made.round()
        waits = config.as_blocks(third["waits_for_the_person"])
        check("a defect that needs two fixes takes a third check",
              [_results(one) for one in (first, second, third)]
              == [checks.DEFECTS, checks.DEFECTS, checks.CLEAN], (first, second, third))
        check("a clean run accepts nothing", made.moves == [], made.moves)
        check("what waits for the person is listed",
              [(one["item"], one["umbrella"]) for one in waits]
              == [("1", False), ("2", False), (UMBRELLA, True)]
              and all(one["reading"] for one in waits), waits)
        opened = made.open()
        check("and the next start is a run of its own, counted from none",
              opened["rounds_with_defects"] == 0 and opened["umbrella"] is None, opened)


def limit_cases(check: Check) -> None:
    print("\nThe three limits:")
    limits: tuple[tuple[str, config.Block, int], ...] = (
        ("stated", {"verify": {"rounds": 2}}, 2), ("the default", {}, 3))
    for label, stated, wanted in limits:
        with world(PASSES, **stated) as made:
            made.open()
            for number in range(1, wanted + 1):
                made.round([("1", LOADS)])
                if number < wanted:
                    made.fix(tried=f"attempt {number}")
            made.do("tell")
            fixed = made.do("fix", "--commit", made.commit(), "--tried", "again")
            code, asked = made.do("limit")
            check(f"the limit stops and asks: {label}",
                  fixed[0] == deploy_check.REFUSED and code == deploy_check.ASK
                  and LOADS in _words(config.as_block(asked["question"]))
                  and all(f"attempt {one}" in _words(config.as_block(asked["question"]))
                          for one in range(1, wanted)), (fixed, asked))
            if label != "stated":
                continue
            record = checks.path_of(str(made.root), made.run)
            os.unlink(record)
            with environment(**{holder.SESSION_ENV: "session-b"}):
                taken = made.open()
                still = made.do("limit")
                check("a new session reads the same count",
                      taken["rounds_with_defects"] == wanted and taken["umbrella"] == UMBRELLA
                      and still[0] == deploy_check.ASK and "attempt 1" in _words(still[1]),
                      (taken, still))
                made.do("limit", "--allow", "1")
                os.unlink(checks.path_of(str(made.root), made.run))
                check("and what the person allowed",
                      made.open()["rounds_allowed"] == wanted + 1, "")
            os.unlink(checks.path_of(str(made.root), made.run))
            made.comments[UMBRELLA].append({
                "author": "somebody", "body": checks.render_round(TARGET, 9, {
                    "commit": "c", "result": checks.DEFECTS, "defects": []})})
            check("⛔ a comment from another identity is not counted",
                  made.open()["rounds_with_defects"] == wanted, "")
            made.reads = False
            blind = made.do("open", "--target", TARGET)
            made.reads, made.login = True, None
            nobody = made.do("open", "--target", TARGET)
            check("a count nobody can read is not zero",
                  blind[0] == nobody[0] == deploy_check.REFUSED
                  and "never read as none" in _words(blind[1]), (blind, nobody))
    with world(not_live=False) as made:
        made.open()
        answers: list[config.Block] = []
        for _number in (1, 2):
            made.round([("1", LOADS)])
            made.fix(deploy=False)
            answers.append(made.do("redeploy")[1])
            if _number == 1:
                made.serve(made.git("rev-parse", "HEAD"))
                made.do("redeployed")
        check("each redeploy of a live target asks",
              all(one["asks"] is True and "does not cover this deploy" in _words(one)
                  for one in answers), answers)
        served = made.served
        for why in ("the person refused the go", "the go was not answered"):
            code, ended = made.do("stopped", "--why", why)
            left = config.as_blocks(ended["fixes_not_on_the_target"])
            check(f"no go, no deploy: {why}",
                  code == deploy_check.HALTED and why in _words(ended) and made.served == served
                  and [one["round"] for one in left] == [2], ended)
            made.open()
    with world(requires_role="accepted") as made:
        made.open()
        made.round([("1", LOADS)])
        made.fix(deploy=False)
        served = made.served
        code, ended = made.do("redeploy")
        check("a target that takes only accepted items stops the run",
              code == deploy_check.HALTED and made.served == served and made.moves == []
              and {one["item"] for one in config.as_blocks(ended["short"])} == {"1", "2", UMBRELLA}
              and ended["fixes_not_on_the_target"], ended)


def item_cases(check: Check) -> None:
    print("\nThe items a round failed:")
    with world() as made:
        made.open()
        closed = made.round([("1", LOADS), ("3", LOADS)])
        made.fix(deploy=False)

        def accepting(item: str) -> bool:
            before = list(made.moves)
            done = made.tracker().advance_to("accepted", item, as_writer=_ports.PROCEDURE,
                                             approval="the person's go")
            if made.moves != before:
                made.items[item]["status"], made.moves = "Published", before
            return done.performed

        after_merge = accepting("1")
        check("a failed item names the umbrella item and is read again",
              f"item {UMBRELLA}" in made.bodies("1") and made.items["1"]["status"] == "Published",
              made.bodies("1"))
        check("an accepted item that fails is a defect",
              "item 3" in _words({"defects": closed["defects"]})
              and f"item {UMBRELLA}" in made.bodies("3") and "mjolnir:held" not in made.bodies("3")
              and [one["item"] for one in config.as_blocks(closed["accepted_and_failing"])] == ["3"]
              and made.items["3"]["status"] == "Approved" and made.moves == [], closed)
        made.do("redeploy")
        made.serve(made.git("rev-parse", "HEAD"))
        made.do("redeployed")
        before_reading = accepting("1")
        second = made.round()
        check("and round two lists it",
              "1" in [one["item"] for one in config.as_blocks(second["waits_for_the_person"])], "")
        check("a failed item is held until it passes on the redeployed commit",
              not after_merge and not before_reading and accepting("1") and accepting("2"),
              (after_merge, before_reading, made.bodies("1")))


# --- the one item a start admits ---------------------------------------------


def filing_cases(check: Check) -> None:
    print("\nThe one item a start admits, through the port:")
    with world() as made:
        made.open()
        made.round([("1", LOADS)])
        typed = f"<command-name>/mjolnir:{checks.SKILL}</command-name>"
        at = made.home / config.HARNESS_STORE / "-p" / f"{SESSION}.jsonl"
        shapes.write_transcript(at, [shapes.prompt(typed)])
        kept: object = getattr(port, "load")

        def planted(*_args: object, **_kwargs: object) -> _ports.Port:
            return made.tracker()

        def create(title: str, *more: str) -> tuple[int, str]:
            said = io.StringIO()
            with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
                code = port.main(["--skills-root", str(made.root), "--invoke", "create_item",
                                  "--argument", title, "--argument", "The defects.", *more])
            return code, said.getvalue()

        setattr(port, "load", planted)
        try:
            with environment(CLAUDE_CONFIG_DIR=str(made.home / config.HARNESS_STORE)):
                flag = (checks.FLAG, made.run)
                shapes.write_transcript(at.parent.parent / "projects" / "-p" / at.name,
                                        [shapes.prompt(typed)])
                bare = create("another")
                first = create(checks.title_for(TARGET), *flag)
                second = create("a second", *flag)
                third = create("a third")
        finally:
            setattr(port, "load", kept)
        check("one start admits one item",
              first[0] == 0 and made.created == [UMBRELLA]
              and all(one[0] == 2 and "Refused" in one[1] for one in (bare, second, third)),
              (first, bare, second, third))
        check("and the run holds its identifier at once",
              checks.load(str(made.root), made.run)["umbrella"] == UMBRELLA, first)


def question_cases(check: Check) -> None:
    print("\nEvery question it prints:")
    with world("echo 'executed 1'; exit 1", verify={"rounds": 1}) as made:
        asked = [config.as_block(made.do("open")[1]["question"])]
        made.open()
        made.do("items")
        made.do("smoke")
        asked.append(config.as_block(
            made.do("cause", "--is", "unknown", "--shown", "nothing")[1]["question"]))
        made.do("cause", "--is", "deploy", "--shown", "the log")
        for item in ("1", "2", "3"):
            made.read(item, {LOADS: FAIL})
        made.do("close-round")
        made.file()
        made.do("tell")
        asked.append(config.as_block(made.do("limit")[1]["question"]))
        for number, one in enumerate(asked):
            options = config.as_blocks(config.as_blocks(one["questions"])[0]["options"])
            loose: dict[str, object] = {**one}
            check(f"question {number + 1} is one the tool takes and offers no filing",
                  2 <= len(options) <= 4 and found_work.offers_filing(loose) == []
                  and not reply_check.findings(config.as_text(
                      config.as_blocks(one["questions"])[0]["question"])), one)


REPOSITORY = HERE.parent.parent.parent
SKILLS, PARTS = "plugins/mjolnir/skills", "plugins/mjolnir/config/schema"
OWN = f"{SKILLS}/{checks.SKILL}"
INDEX = f"{PARTS}.md"
LOOP = f"{PARTS}/03-the-loop.md"
BACKWARDS = f"{PARTS}/35-s32-a-status-that-moves-backwards.md"
TARGETS = f"{PARTS}/36-s33-the-deploy-targets-and-what-reaching-one.md"
JUDGED = f"{PARTS}/44-s41-what-a-deployed-item-is-judged-against.md"
RULED = "docs/divergences-and-rulings/07-4-the-rulings-54-to-72.md"
ACCEPTING, DEPLOYING = f"{SKILLS}/accept/SKILL.md", f"{SKILLS}/deploy/SKILL.md"
IN_A_RUN, THE_GO = f"{SKILLS}/accept/references/in-a-deploy-check.md", (
    f"{SKILLS}/deploy/references/the-go.md")
GROUPED = f"{PARTS}/54-s51-a-groupings-contract-and-the-run-that.md"
BOTH_HALVES = (LOOP, BACKWARDS, TARGETS, JUDGED, GROUPED, RULED, ACCEPTING, DEPLOYING)
INSIDE, OUTSIDE = re.compile(r"\binside (?:a|such a) run\b", re.I), re.compile(
    r"\boutside (?:one|a run|such a run)\b", re.I)
LISTS = {"README.md": f"/mjolnir:{checks.SKILL}`]",
         LOOP: "· check a deploy and fix it until no defect is left ·",
         f"{SKILLS}/adoption/vocabulary.yaml": f"- {deploy_check.CARRIER_CLASS} ",
         "docs/divergences-and-rulings/10-4-the-rulings-part-7.md": f"| `{checks.SKILL}` |",
         "docs/artifacts.md": f"the {checks.SKILL} role"}
DESCRIBES = re.compile(r"smoke test (?:run )?(?:of|on) a deployed target|verify\.smoke", re.I)
MERGES = re.compile(r"\bgh pr merge\b|\bland\.py\b|\bgit merge\b|\bmerge_ahead\.py\b|"
                    r"\bmerge_now\b|/merges?\b|\bmergePullRequest\b")
ENTERS = ("start", "accept", "file-work-item", "deploy")
MAY_SAY = re.compile(r"\bnever enters\b|\bentered this role\b")
Texts = dict[str, str]


def _flat(text: str) -> str:
    return " ".join(text.split())


def the_texts() -> Texts:
    found: Texts = {}
    for under, kinds in (("plugins", (".md", ".yaml", ".json", ".js", ".mjs")), ("docs", (".md",)),
                         ("README.md", ("",))):
        at = REPOSITORY / under
        for path in [at] if at.is_file() else sorted(at.rglob("*")):
            if path.is_file() and (at.is_file() or path.suffix in kinds):
                found[path.relative_to(REPOSITORY).as_posix()] = path.read_text(encoding="utf-8")
    for name in ("deploy_check.py", "_deploy_checks.py"):
        found[f"plugins/mjolnir/scripts/{name}"] = (HERE / name).read_text(encoding="utf-8")
    return found


def one_half(texts: Texts) -> list[str]:
    return [f"{path}: {half}" for path in BOTH_HALVES
            for half, wanted in (("inside", INSIDE), ("outside", OUTSIDE))
            if not wanted.search(_flat(texts[path]))]


def unlisted(texts: Texts) -> list[str]:
    return [path for path, words in LISTS.items() if words not in _flat(texts[path]) + " "]


def smoke_confused(texts: Texts) -> list[str]:
    def wanting(path: str, text: str) -> bool:
        named = _flat(text)
        return (path != INDEX and path.endswith(".md") and bool(DESCRIBES.search(named))
                and not all(f"-s{number}-" in path or re.search(rf"\[`?§ ?{number}`?\]", named)
                            for number in (31, 56)))
    return [path for path, text in texts.items() if wanting(path, text)]


def other_ways_to_merge(texts: Texts) -> list[str]:
    own = {path: text for path, text in texts.items()
           if path.startswith(f"{OWN}/") or path.endswith("deploy_check.py")
           or path.endswith("_deploy_checks.py")}
    body = _flat(texts[f"{OWN}/SKILL.md"])
    return [path for path, text in own.items() if MERGES.search(text)] + [
        f"does not enter {role}" for role in ENTERS
        if not re.search(rf"[Ee]nter \[`skills/{role}/`\]",
                         body + _flat(texts[f"{OWN}/references/umbrella.md"]))] + [
        f"does not name the {role} role" for role in ("implementing", "finishing", "reviewing")
        if f"{role} role" not in body]


def entered_by(texts: Texts) -> list[str]:
    found = []
    for path, text in texts.items():
        if path.startswith((f"{OWN}/", "docs/", PARTS, "README.md")) or path.endswith(".py"):
            continue
        for sentence in re.split(r"(?<=[.:]) ", _flat(text)):
            if checks.SKILL in sentence and not MAY_SAY.search(sentence):
                found.append(f"{path}: {sentence}")
    return found


def lost_outside_a_run(texts: Texts) -> list[str]:
    role = _flat(texts[ACCEPTING])
    kept = ("It fixes nothing it finds", "--revert-on acceptance_rejected",
            "under the same item and the same number", "and not filed", "and never otherwise")
    return [words for words in kept if words not in role] + [
        words for words in ("No step back is asked for", "files nothing", "writes no status")
        if words not in _flat(texts[IN_A_RUN])]


def go_carried_over(texts: Texts) -> list[str]:
    said = re.compile(r"a go given for an earlier round does not cover this", re.I)
    return [path for path in (f"{OWN}/SKILL.md", DEPLOYING, THE_GO)
            if not said.search(_flat(texts[path]).replace("**", ""))]


def text_cases(check: Check) -> None:
    texts = the_texts()

    def without(path: str, wanted: Union[str, re.Pattern[str]], put: str = "") -> Texts:
        pattern = re.compile(re.escape(wanted)) if isinstance(wanted, str) else wanted
        flat = _flat(texts[path]) + " "
        changed = pattern.sub(put, flat)
        assert changed != flat, f"nothing was planted in {path}"
        return {**texts, path: changed}

    def with_more(path: str, words: str) -> Texts:
        return {**texts, path: texts.get(path, "") + f"\n\n{words}\n"}

    check("the texts carry the go", not go_carried_over(texts), go_carried_over(texts))
    for path in (f"{OWN}/SKILL.md", DEPLOYING, THE_GO):
        check(f"and {path} without it is refused", go_carried_over(
            without(path, re.compile(r"earlier round", re.I), "round")) == [path], "admitted")
    check("the texts say both halves", not one_half(texts), one_half(texts))
    for path in BOTH_HALVES:
        for half, wanted in (("inside", INSIDE), ("outside", OUTSIDE)):
            check(f"and {path} without what holds {half} is refused",
                  one_half(without(path, wanted)) == [f"{path}: {half}"], "admitted")
    check("every list of roles names the skill", not unlisted(texts), unlisted(texts))
    for path, words in LISTS.items():
        check(f"and {path} without it is refused",
              unlisted(without(path, words)) == [path], "admitted")
    described = [path for path, text in texts.items()
                 if path != INDEX and path.endswith(".md") and DESCRIBES.search(_flat(text))]
    check("the three smoke tests are told apart", len(described) > 5 and not smoke_confused(texts),
          smoke_confused(texts) or described)
    for path in described:
        for number in (each for each in (31, 56) if f"-s{each}-" not in path):
            check(f"and {path} without section {number} is refused", smoke_confused(
                without(path, re.compile(rf"\[`?§ ?{number}`?\]"))) == [path], "admitted")
    check("the fix has one way to merge", not other_ways_to_merge(texts),
          other_ways_to_merge(texts))
    for words in ("Run `gh pr merge 5`.", "Run `land.py`.", "PUT repos/o/r/pulls/5/merge"):
        check(f"and a skill that says {words!r} is refused", other_ways_to_merge(
            with_more(f"{OWN}/references/stops.md", words)) == [f"{OWN}/references/stops.md"],
            "admitted")
    check("and one that skips the starting role is refused", other_ways_to_merge(
        without(f"{OWN}/SKILL.md", "[`skills/start/`]")) == ["does not enter start"], "admitted")
    check("the accepting role outside a run", not lost_outside_a_run(texts),
          lost_outside_a_run(texts))
    for words in ("It fixes nothing it finds", "--revert-on acceptance_rejected",
                  "and never otherwise"):
        check(f"and one without {words!r} is refused",
              lost_outside_a_run(without(ACCEPTING, words)) == [words], "admitted")
    check("no role enters the skill", not entered_by(texts), entered_by(texts))
    for path in (DEPLOYING, ACCEPTING, "plugins/mjolnir/agents/planner.md",
                 "plugins/mjolnir-orchestration/workflows/planted.js"):
        check(f"and {path} that enters it is refused", len(entered_by(with_more(
            path, f"Then enter `skills/{checks.SKILL}/` on the target."))) == 1, "admitted")
    check("only a person starts it", re.search(
        r"\A---\n(?:.*\n)*?disable-model-invocation: true\n(?:.*\n)*?---\n",
        texts[f"{OWN}/SKILL.md"]), "the file does not say so")


GROUPS: dict[str, Callable[[Check], None]] = {
    one.__name__: one for one in (
        start_cases, smoke_cases, meanwhile_cases, lost_cases, reopened_cases, outage_cases,
        round_cases, fix_cases, limit_cases, item_cases, filing_cases, question_cases, text_cases)}


def _apart(name: str) -> tuple[str, int]:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'}  {label}" + ("" if held else f": {detail}"))
        failures += not held

    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        try:
            GROUPS[name](check)
        except Exception as error:  # noqa: BLE001
            check(f"{name} ran to its end", False, f"{type(error).__name__}: {error}")
    return said.getvalue(), failures


def _criterion(at: Path) -> tuple[str, int]:
    done = subprocess.run([sys.executable, str(at)], capture_output=True, text=True, check=False)
    held = done.returncode == 0 and "ok " in done.stdout
    said = "\n".join(line for line in (done.stdout + done.stderr).splitlines()
                     if held or not line.startswith("ok "))
    return f"\n{'ok  ' if held else 'FAIL'}  the criterion of {at.stem}\n{said}\n", int(not held)


def self_test() -> int:
    failures = 0
    print("A run of the check and fix of a deploy, over planted projects:")
    with concurrent.futures.ProcessPoolExecutor(max_workers=4) as pool:
        criteria = sorted((HERE / "_deploy_check_criteria").glob("c*.py"))
        for pending in [*(pool.submit(_apart, name) for name in sorted(GROUPS)),
                        *(pool.submit(_criterion, at) for at in criteria)]:
            printed, failed = pending.result()
            print(printed, end="")
            failures += failed
    print(f"\n{'FAILED' if failures else 'passed'}: {failures} failure(s).")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
