#!/usr/bin/env python3
"""What the performance carrier decides, held beside it.

⛔ Every reading is driven over a repository this suite cuts and a command that runs in it: the
figure is a file's content, so the head and the commit it started from print different numbers for
the reason a real product does. The configuration is a shipped example with § 60's facet written
in, and the host is a fake answering by what was asked for.

⚠️ The failures this exists for are quiet: a figure of another commit, an unread one or a second
run read as *met*. Each arm asserts the verdict and what the comment says, never that a call ended.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import config as reader  # noqa: E402
import ledger  # noqa: E402
import performance  # noqa: E402

FIGURE = "startup_ms"
MEASURE = f'echo "{FIGURE} $(cat size.txt)"'
RAN = "ran.log"
WORKFLOW = "A measuring workflow"
STAMP = "2026-01-01T00:00:00.1234567Z"
CHANGED = "a different change"


def _no_host(operation: str, arguments: list[str], root: str | None) -> reader.Block:
    raise performance.PerformanceError(f"the host was asked for {operation}")


class _Repository:
    """One repository with a base commit and a change on top, and the reading of it."""

    def __init__(self, where: str, facts: reader.Facts) -> None:
        self.root = os.path.realpath(where)
        self.facts = facts
        # Outside the tree, so a command that leaves its mark there leaves the tree clean.
        self.log = self.root + "-" + RAN
        self.git("init", "-q", "-b", "a-base")
        self.git("config", "user.email", "t@t")
        self.git("config", "user.name", "suite")

    def git(self, *args: str) -> str:
        done = subprocess.run(["git", "-C", self.root, *args], capture_output=True, text=True,
                              check=True)
        return done.stdout.strip()

    def write(self, path: str, text: str) -> None:
        at = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(at), exist_ok=True)
        with open(at, "w", encoding="utf-8") as handle:
            handle.write(text)

    def commit(self, **files: str) -> str:
        for name, text in files.items():
            self.write(name.replace("__", "/").replace("_dot_", "."), text)
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "a commit")
        return self.git("rev-parse", "HEAD")

    def configure(self, data: reader.Block) -> None:
        import yaml  # noqa: PLC0415 -- a fixture's dependency, not the carrier's

        self.write(reader.CONFIG_PATH, yaml.safe_dump(data, sort_keys=False, allow_unicode=True))

    def resolved(self, data: reader.Block) -> reader.Config:
        return reader._resolve(data, self.root, self.facts, False)

    def change(self) -> performance.Change:
        return performance.change_at(self.root, "a-base")

    def marks(self) -> int:
        """How many times a marking command ran."""
        try:
            with open(self.log, encoding="utf-8") as handle:
                return len(handle.readlines())
        except FileNotFoundError:
            return 0

    def marking(self, then: str = MEASURE) -> str:
        return f"echo ran >> {shlex.quote(self.log)}; {then}"


def _target(**keys: reader.Value) -> reader.Block:
    stated: reader.Block = {"name": "start-up time", "command": MEASURE, "figure": FIGURE,
                            "max": 200}
    stated.update(keys)
    return {key: value for key, value in stated.items() if value is not None}


def _stating(*stated: reader.Block, **blocks: reader.Value) -> reader.Block:
    """A shipped example with § 60's facet and its check written in."""
    data = reader._a_valid_example()
    data["done"] = [{"check": reader.PERFORMANCE_DONE, "answered_by": "procedure",
                     "stop": "a figure misses its limit"},
                    *[one for one in reader.as_blocks(data.get("done"))
                      if one.get("check") != reader.PERFORMANCE_DONE]]
    data[reader.PERFORMANCE_KEY] = {"targets": [*stated]}
    data.update(blocks)
    return data


def _state(answer: reader.Block, name: str = "start-up time") -> str:
    return next((reader.as_text(one.get("state")) for one in reader.as_blocks(answer["targets"])
                 if one.get("target") == name), "")


class _Host:
    """A fake of § 29's run operations: one listing, one conclusion and one log."""

    def __init__(self, printed: str = f"{FIGURE} 150", *, conclusion: str | None = "success",
                 runs: int = 1, attempt: int = 1, part: bool = False,
                 workflow: str = WORKFLOW) -> None:
        self.runs: list[reader.Value] = [
            {"run": str(40 + at), "workflow": workflow, "attempt": attempt,
             "created_at": f"2026-01-01T00:00:0{at}Z"} for at in range(runs)]
        self.ended = conclusion
        self.text = "\n".join(
            f"a job\ta step\t{mark}{STAMP} {line}" for mark, line in zip(
                ["\ufeff", *[""] * 20], ["starting", *printed.splitlines(), "done"]))
        self.part = part
        self.asked: list[tuple[str, list[str]]] = []
        self.head = ""
        self.at = ""

    def __call__(self, operation: str, arguments: list[str], root: str | None) -> reader.Block:
        self.asked.append((operation, arguments))
        if operation == "runs_for_ref":
            # The head is asked for first; the starting commit is read only on a miss there.
            self.head = self.head or arguments[0]
            self.at = arguments[0]
            return {"runs": self.runs}
        if operation == "conclusion":
            return {"conclusion": self.ended}
        lines = len(self.text.splitlines())
        if self.at != self.head:
            return {"text": f"a job\ta step\t{STAMP} {FIGURE} 150", "lines": 1, "of": 1}
        return {"text": self.text, "lines": lines, "of": lines + (1 if self.part else 0)}


def self_test() -> int:  # noqa: PLR0915 -- one assertion per rule, read top to bottom
    failures: list[str] = []

    def check(name: str, ok: bool, detail: object = "") -> None:
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f" -- {detail}"))
        if not ok:
            failures.append(name)

    with reader.open_surface(reader.SURFACE) as surface:
        facts = reader.surface_facts(surface.read())

    with tempfile.TemporaryDirectory() as scratch:
        made: list[str] = []

        def planted(data: reader.Block | None = None, *, base: str = "150", head: str = "150",
                    before: reader.Block | None = None) -> _Repository:
            """A change that moves `size.txt` from `base` to `head`, over a stated configuration."""
            where = os.path.join(scratch, f"repository-{len(made)}")
            made.append(where)
            os.makedirs(where)
            one = _Repository(where, facts)
            stated = data if data is not None else _stating(_target())
            one.configure(before if before is not None else stated)
            one.commit(size_dot_txt=base, src__a_dot_txt="one")
            one.git("checkout", "-q", "-b", "a-change")
            one.configure(stated)
            one.commit(size_dot_txt=head, src__a_dot_txt="two")
            return one

        def measured(one: _Repository, data: reader.Block,
                     host: performance.HostRead = _no_host, *, only: str | None = None,
                     agreed: str | None = None, refused: str | None = None,
                     side: str = performance.HEAD_SIDE) -> reader.Block:
            return performance.measure(one.resolved(data), one.change(), host, only=only,
                                       agreed=agreed, refused=refused, side=side)

        def taken(target: reader.Block, *, base: str = "150", head: str = "150",
                  host: performance.HostRead = _no_host, over: reader.Block | None = None
                  ) -> tuple[_Repository, reader.Block]:
            data = _stating(target, **(over or {}))
            one = planted(data, base=base, head=head)
            return one, measured(one, data, host)

        print("§ 60, what a figure does to the merge:")
        _one, met = taken(_target())
        check("a figure inside its limit is met, and the comment is clear",
              _state(met) == performance.MET and met["state"] == performance.CLEAR, met)
        bounds: list[tuple[str, reader.Block, str]] = [
            ("200", {"max": 200}, performance.MET),
            ("201", {"max": 200}, performance.MISSED),
            ("9", {"max": None, "min": 10}, performance.MISSED),
            ("10", {"max": None, "min": 10}, performance.MET),
        ]
        for value, limits, wanted in bounds:
            _one, answer = taken(_target(**limits), head=value, base="100")
            check(f"{value} against {limits} is {wanted}", _state(answer) == wanted, answer)
        _one, reported = taken(_target(), head="300")
        said = performance.comment(reported)
        check("a miss under `report` is offered, naming the target, the figure and the limit",
              reported["state"] == performance.CLEAR and _state(reported) == performance.MISSED
              and "start-up time" in said and "300" in said and "at most 200" in said, said)
        blocked_target = _target(on_miss=reader.PERFORMANCE_BLOCK)
        _one, blocked = taken(blocked_target, head="300")
        check("⛔ a miss under `block` holds the merge", blocked["state"] == performance.HELD
              and "holds the merge" in performance.comment(blocked), blocked)
        check("the starting commit was measured beside it, and met it there",
              "Before the change: 150" in performance.comment(blocked),
              performance.comment(blocked))

        print("\n§ 60, a target missed before the change too:")
        one, inherited = taken(blocked_target, head="300", base="250")
        said = performance.comment(inherited)
        check("both figures are shown, and it does not hold a change that did not cause it",
              inherited["state"] == performance.CLEAR
              and _state(inherited) == performance.MISSED_BEFORE
              and "300" in said and "250" in said, said)
        check("the throwaway checkout is gone", "base" not in one.git("worktree", "list")
              .replace("a-base", ""), one.git("worktree", "list"))
        _one, other_side = taken(_target(min=100, on_miss=reader.PERFORMANCE_BLOCK),
                                 head="300", base="50")
        check("⛔ a miss of the other limit there is not this one: the change is held",
              other_side["state"] == performance.HELD
              and _state(other_side) == performance.MISSED, other_side)
        only_here = _target(on_miss=reader.PERFORMANCE_BLOCK,
                            command=f"test -f new.txt && {MEASURE}")
        data = _stating(only_here)
        one = planted(data, head="300")
        one.commit(new_dot_txt="here")
        unread_base = measured(one, data)
        check("⛔ an unread starting commit is no miss there: the change stays answerable",
              unread_base["state"] == performance.HELD
              and _state(unread_base) == performance.MISSED
              and "unread, the command exited 1" in performance.comment(unread_base), unread_base)

        print("\n§ 60, a target left unread:")
        for label, command, why in (
            ("a command that failed", f"{MEASURE}; exit 3", "exited 3"),
            ("a command that printed something else", "echo it took 5 seconds", "other than"),
            ("a command that did not print the named figure", "echo other_ms 5", "did not print"),
            ("a command that printed it twice", f"{MEASURE}; {MEASURE}", "other than"),
            ("a command that does not exist", "no-such-command-here", "exited 127"),
        ):
            for mode, state in ((reader.PERFORMANCE_BLOCK, performance.HELD),
                                (reader.PERFORMANCE_REPORT, performance.CLEAR)):
                _one, answer = taken(_target(command=command, on_miss=mode))
                check(f"⛔ {label} is unread under `{mode}`, neither met nor missed",
                      _state(answer) == performance.UNREAD and answer["state"] == state
                      and why in performance.comment(answer), performance.comment(answer))
        one = planted()
        orphan = f"(sleep 2; echo late >> {shlex.quote(one.log)}) & sleep 30"
        data = _stating(_target(command=orphan, timeout_minutes=0.01))
        one.configure(data)
        one.commit()
        began = time.monotonic()
        slow = measured(one, data)
        check("⛔ a command past its time is stopped and unread",
              _state(slow) == performance.UNREAD and "was stopped after" in
              performance.comment(slow) and time.monotonic() - began < 15, slow)
        time.sleep(2.5)
        check("⛔ and what it had started was stopped with it", one.marks() == 0, one.marks())
        data = _stating(_target())
        one = planted(data)
        one.write("size.txt", "10")
        dirty = measured(one, data)
        check("⛔ a tree carrying changes the commit does not is not measured",
              _state(dirty) == performance.UNREAD
              and "changes the commit does not" in performance.comment(dirty), dirty)
        _one, secret = taken(_target(command="echo a-private-value >&2; exit 4"))
        check("a failed command's own output stays out of the comment, and reaches the session",
              "a-private-value" not in performance.comment(secret)
              and "a-private-value" in json.dumps(secret["details"]), secret)

        print("\n§ 60, a figure counts at its own commit alone:")
        data = _stating(_target())
        one = planted(data)
        measured(one, data)
        one.commit(src__a_dot_txt="a fix")
        resolved = one.resolved(data)
        moved = performance.verdict(resolved, one.change())
        check("⛔ after a push the figures are not yet taken, which holds the merge under `report`",
              _state(moved) == performance.NOT_TAKEN and moved["state"] == performance.HELD, moved)
        kept_now = performance.record_path(resolved, one.change())
        earlier = performance.Change(one.root, one.git("rev-parse", "HEAD~1"),
                                     one.change().base, ())
        shutil.copyfile(performance.record_path(resolved, earlier), kept_now)
        check("⛔ and a run kept under this head and taken at another is not counted either",
              _state(performance.verdict(resolved, one.change())) == performance.NOT_TAKEN)
        os.unlink(kept_now)
        again = measured(one, data)
        check("and are taken again at the new head", _state(again) == performance.MET
              and performance.comment(again).startswith(
                  f"<!-- mjolnir:performance {one.git('rev-parse', 'HEAD')} clear -->"), again)
        restated = _stating(_target(max=100))
        check("⛔ a figure taken for the target as it was stated before is no answer now",
              _state(performance.verdict(one.resolved(restated), one.change()))
              == performance.NOT_TAKEN)

        print("\n§ 60, a second run beside the first:")
        one = planted()
        counter = one.log
        flaky = (f"echo ran >> {shlex.quote(counter)}; "
                 f"test $(wc -l < {shlex.quote(counter)}) -gt 1 && echo {FIGURE} 100 "
                 f"|| echo {FIGURE} 300")
        data = _stating(_target(command=flaky, on_miss=reader.PERFORMANCE_BLOCK, min=1))
        one.configure(data)
        one.commit()
        measured(one, data)
        ran = one.marks()
        measured(one, data)
        check("a target already measured at the head is not run again unasked",
              one.marks() == ran, one.marks())
        second = measured(one, data, only="start-up time")
        said = performance.comment(second)
        check("⛔ a run asked for again is shown beside the first, and the miss stands",
              _state(second) == performance.MISSED and second["state"] == performance.HELD
              and said.index("300") < said.index("then 100"), said)
        one = planted()
        recovering = (f"echo ran >> {shlex.quote(one.log)}; "
                      f"test $(wc -l < {shlex.quote(one.log)}) -gt 1 && {MEASURE}")
        data = _stating(_target(command=recovering, on_miss=reader.PERFORMANCE_BLOCK))
        one.configure(data)
        one.commit()
        first = measured(one, data)
        second = measured(one, data, only="start-up time")
        said = performance.comment(second)
        check("a run that gave no figure is answered by a later one that did, both shown",
              _state(first) == performance.UNREAD and _state(second) == performance.MET
              and "unread" in said and "then 150" in said, said)

        print("\n§ 60, a target the change does not concern:")
        one = planted()
        data = _stating(_target(command=one.marking(), paths=["docs/**"],
                                on_miss=reader.PERFORMANCE_BLOCK))
        one.configure(data)
        one.commit()
        aside = measured(one, data)
        said = performance.comment(aside)
        check("it is not run, and is named as not measured rather than met",
              one.marks() == 0 and aside["targets"] == [] and "was not measured" in said
              and performance.MET not in said and aside["state"] == performance.CLEAR, said)
        _one, inside = taken(_target(paths=["src/*"]))
        check("a change under one of its paths is measured", _state(inside) == performance.MET)
        data = _stating(_target(paths=["src/**"]))
        one = planted(data)
        one.git("checkout", "-q", "a-base")
        one.commit(src__moved_dot_txt="a file with a line long enough to be read as one")
        one.git("checkout", "-q", "-b", "a-move")
        os.makedirs(os.path.join(one.root, "lib"))
        one.git("mv", "src/moved.txt", "lib/moved.txt")
        one.commit()
        check("⛔ a file moved out of its paths still concerns it",
              _state(measured(one, data)) == performance.MET)

        print("\n§ 60, a live environment is never measured:")
        live_target: reader.Block = {"name": "a-live-one", "command": "ship-it-now",
                                     "not_live": False}
        one = planted()
        data = _stating(_target(command=one.marking(f"ship-it-now; {MEASURE}"),
                                on_miss=reader.PERFORMANCE_BLOCK))
        one.configure(data)
        one.commit()
        resolved = one.resolved(data)
        resolved.data["deploy"] = [live_target]
        refused = performance.measure(resolved, one.change(), _no_host)
        check("⛔ a command that would reach one is refused before anything runs",
              one.marks() == 0 and _state(refused) == performance.UNREAD
              and "live environment" in performance.comment(refused), refused)
        resolved.data[reader.PERFORMANCE_KEY] = {"targets": [
            _target(command=one.marking(), against="a-live-one")]}
        refused = performance.measure(resolved, one.change(), _no_host)
        check("⛔ and so is a target aimed at one, whatever the reader let through",
              one.marks() == 0 and _state(refused) == performance.UNREAD
              and "never measured" in performance.comment(refused), refused)

        print("\n§ 60, a target measured where it runs:")
        served = os.path.join(scratch, "served.txt")
        for label, prints, wanted in (
            ("the change's own commit", "git rev-parse HEAD", performance.MET),
            ("another commit", "git rev-parse HEAD~1", performance.UNREAD),
            ("a commit nothing answered for", "exit 1", performance.UNREAD),
            ("the change's commit, by a command that then failed",
             "git rev-parse HEAD; exit 1", performance.UNREAD),
            ("the change's commit before the run and another after it",
             f"cat {shlex.quote(served)}", performance.UNREAD),
        ):
            stage = reader._a_deploy_target()
            data = _stating(
                _target(command=f"echo elsewhere > {shlex.quote(served)}; {MEASURE}",
                        against=stage["name"]),
                deploy=[stage],
                verify=reader._a_verify_of(
                    identity={reader.as_text(stage["name"]): prints}))
            one = planted(data)
            with open(served, "w", encoding="utf-8") as handle:
                handle.write(one.git("rev-parse", "HEAD"))
            resolved = one.resolved(data)
            answer = performance.measure(resolved, one.change(), _no_host)
            check(f"serving {label}: {wanted}", _state(answer) == wanted, answer)

        print("\n§ 60, a target measured on the running copy:")

        def on_a_copy(one: _Repository, *, addresses: bool = True) -> reader.Block:
            """The copy answers where its own tree is, so a figure says which copy gave it."""
            services: list[reader.Value] = [
                {"name": "web"} if addresses else {"name": "web", "address": one.root}]
            over: reader.Block = {"services": services}
            if addresses:
                over["addresses"] = 'printf "web\\t%s\\n" "$MJOLNIR_TREE"'
            over["steps"] = None
            data = reader._with_try_it(
                target_over={"command": f"echo up >> {shlex.quote(one.log)}"},
                try_it_over=over)(_stating(_target(
                    command=f'echo "{FIGURE} $(cat {{address:web}}/size.txt)"',
                    against=reader.TRY_IT_PLANTED_TARGET)))
            reader.as_block(data["branch_model"])["teardown"] = (
                f"echo down >> {shlex.quote(one.log)}")
            return data

        one = planted(head="300")
        data = on_a_copy(one)
        one.configure(data)
        one.commit()
        copied = measured(one, data)
        said = performance.comment(copied)
        with open(one.log, encoding="utf-8") as handle:
            stack = handle.read().split()
        check("each commit is measured on a copy of its own, and the starting one's is stopped",
              _state(copied) == performance.MISSED and "300" in said
              and "Before the change: 150" in said and stack == ["up", "up", "down"]
              and copied["left_running"] == [], (stack, copied))
        one = planted(head="300")
        data = on_a_copy(one, addresses=False)
        one.configure(data)
        one.commit()
        alone = measured(one, data)
        check("⛔ a second copy that would meet the change's own is not started",
              one.marks() == 1 and "Before the change: unread" in performance.comment(alone),
              (one.marks(), alone))

        print("\n§ 60, a command that spends:")
        guard: reader.Block = {"deny": [{"command": "a-paid-command", "reason": "a dollar a run"}],
                               "approval": "per_invocation"}
        one = planted(head="300")
        paid = one.marking(f"a-paid-command; {MEASURE}")
        data = _stating(_target(command=paid, on_miss=reader.PERFORMANCE_BLOCK),
                        spend_guard=guard)
        one.configure(data)
        one.commit()
        listed = performance.decide(one.resolved(data), one.change())
        check("`decide` runs nothing and says what it costs", one.marks() == 0
              and "a dollar a run" in json.dumps(listed), listed)
        asked = measured(one, data)
        check("⛔ it does not run before the person is asked, and is not yet taken",
              one.marks() == 0 and _state(asked) == performance.NOT_TAKEN
              and asked["state"] == performance.HELD
              and "a dollar a run" in json.dumps(asked["asked_first"]), asked)
        declined = measured(one, data, refused="start-up time")
        check("⛔ a refusal runs nothing and leaves it unread, which holds under `block`",
              one.marks() == 0 and _state(declined) == performance.UNREAD
              and declined["state"] == performance.HELD
              and "did not agree" in performance.comment(declined), declined)
        check("and it is not asked about again unprompted",
              measured(one, data)["asked_first"] == [])
        agreed = measured(one, data, agreed="start-up time")
        check("on a go it runs once, and the starting commit waits for a go of its own",
              one.marks() == 1 and _state(agreed) == performance.MISSED
              and "--side base" in json.dumps(agreed["asked_first"]), agreed)
        based = measured(one, data, agreed="start-up time", side=performance.BASE_SIDE)
        check("the second go measures the starting commit alone",
              one.marks() == 2 and "Before the change: 150" in performance.comment(based), based)
        free = _stating(_target(command=paid, on_miss=reader.PERFORMANCE_REPORT),
                        spend_guard=guard)
        one.configure(free)
        one.commit()
        check("⛔ under `report` a cost nobody was asked about holds the merge",
              measured(one, free)["state"] == performance.HELD)
        check("and a refusal is shown and the merge is still offered",
              measured(one, free, refused="start-up time")["state"] == performance.CLEAR)
        named = "the app's start"
        quoted = _stating(_target(name=named, command=paid), spend_guard=guard)
        one.configure(quoted)
        one.commit()
        line = reader.as_texts(measured(one, quoted)["asked_first"])[0]
        check("a name carrying a quote is printed as one word of the command",
              named in shlex.split(line.split("`")[1]), line)

        print("\n§ 60, a target a host run measures:")
        by_host = _target(workflow=WORKFLOW, on_miss=reader.PERFORMANCE_BLOCK)
        host_blocks: reader.Block = {}
        example_host = reader.as_block(reader._a_valid_example()["host"])
        host_blocks["host"] = {**example_host, "checks": [
            *reader.as_list(example_host.get("checks")),
            {"workflow": WORKFLOW, "mirrors": MEASURE, "triggers": ["pull_request -> *"]}]}
        for label, host, wanted in (
            ("its figure is read off the log", _Host(), performance.MET),
            ("a miss there is a miss", _Host(f"{FIGURE} 300"), performance.MISSED),
            ("⛔ a run that did not conclude green is unread", _Host(conclusion="failure"),
             performance.UNREAD),
            ("⛔ a log that came back in part is unread", _Host(part=True), performance.UNREAD),
            ("⛔ the figure printed twice is unread", _Host(f"{FIGURE} 150\n{FIGURE} 150"),
             performance.UNREAD),
            ("⛔ a line that only carries the figure is not it",
             _Host(f"the {FIGURE} 150 was measured"), performance.UNREAD),
            ("⛔ no run of that workflow yet is not yet taken", _Host(workflow="Another"),
             performance.NOT_TAKEN),
            ("a run still going is not yet taken", _Host(conclusion=None),
             performance.NOT_TAKEN),
        ):
            one, answer = taken(by_host, host=host, over=host_blocks)
            check(label, _state(answer) == wanted
                  and answer["state"] == (performance.CLEAR if wanted == performance.MET
                                          else performance.HELD), answer)
        one, _answer = taken(by_host, host=_Host(workflow="Another"), over=host_blocks)
        never = measured(one, _stating(by_host, **host_blocks), _Host(workflow="Another"),
                         only="start-up time")
        check("and measured by name, a run the host never makes is unread",
              _state(never) == performance.UNREAD
              and "made no run" in performance.comment(never), never)
        newest = _Host(runs=3)
        _one, answer = taken(by_host, host=newest, over=host_blocks)
        check("the newest run is the one read",
              [ask[1][0] for ask in newest.asked if ask[0] == "conclusion"] == ["42"],
              newest.asked)
        _one, answer = taken(by_host, host=_Host(attempt=2), over=host_blocks)
        check("a repeated run says that its earlier attempts were not read",
              "attempt 2, whose earlier attempts were not read" in performance.comment(answer),
              performance.comment(answer))

        print("\n§ 60, what an automatic merge is admitted on:")
        data = _stating(by_host, **host_blocks)
        one = planted(data)

        def policy(stated: reader.Block, host: performance.HostRead,
                   where: _Repository | None = None) -> str:
            at = where or one
            return performance.policy_reading(at.resolved(stated), at.root, "a-base", host)

        check("met on the host's first attempt, with nothing loosened: admitted",
              policy(data, _Host()) == "", policy(data, _Host()))
        for label, host in (("missed", _Host(f"{FIGURE} 300")), ("met on a repeat",
                            _Host(attempt=2)), ("unread", _Host(conclusion="failure")),
                            ("still running", _Host(conclusion=None))):
            check(f"⛔ {label}: not admitted", policy(data, host) != "")
        by_session = _stating(_target())
        check("⛔ measured by a session: not admitted",
              "not by the host" in policy(by_session, _Host(), planted(by_session)))
        check("⛔ a loosened target: not admitted", "loosens" in policy(
            _stating({**by_host, "max": 900}, **host_blocks), _Host()))

        taken_away = _stating(by_host, **host_blocks)
        taken_away["done"] = [one_check for one_check in reader.as_blocks(taken_away["done"])
                              if one_check.get("check") != reader.PERFORMANCE_DONE]
        taken_away[reader.PERFORMANCE_KEY] = {"targets": reader.PERFORMANCE_NONE}
        check("⛔ the targets and their check taken away: not admitted",
              "loosens" in policy(taken_away, _Host()))
        none_stated = planted(taken_away)
        check("a project stating none on either side is not held, and the host is not asked",
              policy(taken_away, _no_host, none_stated) == "")
        behind = _stating(by_host, **host_blocks)
        ordered = reader.as_blocks(behind["done"])
        behind["done"] = [*ordered[1:], ordered[0]]
        check("nor is one whose check stands after `merged` on both",
              policy(behind, _no_host, planted(behind)) == "")

        print("\n§ 60, what a change loosens:")
        strict = _target(min=10, paths=["src/**", "lib/**"], on_miss=reader.PERFORMANCE_BLOCK)

        def loosening(before: reader.Block, after: reader.Block) -> list[str]:
            return performance.loosened(_stating(before), _stating(after))

        changes: list[tuple[str, reader.Block, str]] = [
            ("a raised max", {"max": 300}, "from 200 to 300"),
            ("a max raised to a long number", {"max": 1234567.25}, "to 1234567.25"),
            ("a removed max", {"max": None}, "no longer has a `max`"),
            ("a lowered min", {"min": 5}, "from 10 to 5"),
            ("a removed min", {"min": None}, "no longer has a `min`"),
            ("a glob taken from its paths", {"paths": ["src/**"]}, "lib/**"),
            ("`block` turned into `report`", {"on_miss": reader.PERFORMANCE_REPORT}, "a block"),
            ("another command", {"command": "echo startup_ms 1"}, "`command`"),
            ("another figure", {"figure": "other_ms"}, "`figure`"),
        ]
        for label, change, words in changes:
            after = _target(**{**strict, **change})
            found = loosening(strict, after)
            check(f"{label} is named", len(found) == 1 and words in found[0], found)
        check("paths stated where every change was concerned are named",
              "every change" in " ".join(loosening(_target(), _target(paths=["src/**"]))))
        check("paths dropped, so that every change is concerned, are not",
              loosening(strict, _target(**{**strict, "paths": None})) == [])
        check("a target made stricter is not named", loosening(
            strict, _target(**{**strict, "max": 100, "min": 20,
                               "paths": ["src/**", "lib/**", "app/**"]})) == [])
        check("a target removed is named",
              "no longer a target" in " ".join(performance.loosened(
                  _stating(strict), _stating(_target(name="another")))))
        after_merge = _stating(strict)
        after_merge["done"] = [{"check": performance.MERGED}, {"check": reader.PERFORMANCE_DONE}]
        check("the check moved after `merged` is named",
              "no longer stands before" in " ".join(
                  performance.loosened(_stating(strict), after_merge)))
        before, after_data = _stating(strict), _stating(_target(**{**strict, "max": 900}))
        one = planted(after_data, before=before, head="300")
        offered = measured(one, after_data)
        said = performance.comment(offered)
        check("⛔ a limit moved to meet the figure is named where the merge is asked",
              offered["state"] == performance.CLEAR and "Loosened by this change" in said
              and "from 200 to 900" in said, said)

        print("\n§ 60, the commands and the comment's marker:")

        def called(one: _Repository, *argv: str) -> tuple[int, str]:
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                try:
                    status = performance.main([*argv, "--root", one.root, "--skills-root",
                                               one.root, "--base", "a-base"])
                except SystemExit as stop:
                    status = stop.code if isinstance(stop.code, int) else 1
            return status, out.getvalue()

        stated_nothing = reader._a_valid_example()
        stated_nothing.pop(reader.PERFORMANCE_KEY, None)
        stated_nothing["done"] = [one_check for one_check in
                                  reader.as_blocks(stated_nothing.get("done"))
                                  if one_check.get("check") != reader.PERFORMANCE_DONE]
        local = reader.as_block(stated_nothing)
        one = planted(local)
        status, printed = called(one, "decide")
        check("a project stating no target is answered 3, with nothing measured",
              status == 3 and "nothing is measured" in printed, (status, printed))
        data = _stating(_target(on_miss=reader.PERFORMANCE_BLOCK))
        one = planted(data, head="300")
        for operation, wanted_status in (("decide", 0), ("read", 1), ("measure", 1), ("read", 1),
                                         ("comment", 0)):
            status, printed = called(one, operation)
            check(f"`{operation}` on a blocking miss exits {wanted_status}",
                  status == wanted_status, (status, printed))
        check("the printed comment is what the guard reads back",
              performance.marked(["a note", printed])
              == (one.git("rev-parse", "HEAD"), performance.HELD), printed)
        check("a comment quoting a marker lower down is no measuring comment",
              performance.marked(["a note\n" + printed]) is None)
        for label, argv in (("a target nobody stated", ["measure", "--target", "nobody"]),
                            ("an abbreviated flag", ["measure", "--spend", "start-up time"]),
                            ("a refusal of what costs nothing",
                             ["measure", "--refused", "start-up time"]),
                            ("a refusal beside a go", ["measure", "--refused", "start-up time",
                                                       "--spends", "start-up time"]),
                            ("`--side base` with no `--spends`", ["measure", "--side", "base"])):
            status, printed = called(one, *argv)
            check(f"{label} is refused with 2", status == 2, (status, printed))
        elsewhere = os.path.join(scratch, "another-checkout")
        one.git("worktree", "add", "-q", "--detach", elsewhere, "a-base")
        with contextlib.redirect_stdout(io.StringIO()) as heard:
            status = performance.main(["read", "--root", one.root, "--skills-root", elsewhere,
                                       "--base", "a-base"])
        check("⛔ a configuration read from another checkout of the repository is refused",
              status == 2 and "two checkouts" in heard.getvalue(), heard.getvalue())
        one.git("checkout", "-q", "a-base")
        one.write(reader.CONFIG_PATH, "performance: [\n")
        one.commit()
        one.git("checkout", "-q", "-B", "a-repair")
        one.configure(data)
        one.commit()
        status, printed = called(one, "read")
        check("⛔ a starting configuration that cannot be read is unread, never one stating nothing",
              status == 2 and "unread" in printed, (status, printed))
        check("the runs are kept with the records the clone holds",
              performance.SUBDIR in ledger.HELD)

    print()
    if failures:
        print(f"{len(failures)} failure(s): " + "; ".join(failures))
        return 1
    print("Every arm of § 60 held.")
    return 0


if __name__ == "__main__":
    sys.exit(self_test())
