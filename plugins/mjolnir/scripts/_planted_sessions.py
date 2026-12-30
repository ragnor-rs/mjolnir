from __future__ import annotations

import json
import os
import re
import shlex
import signal
import site
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Protocol

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_git as planted  # noqa: E402
import _planted_host as planted_host  # noqa: E402
import config as reader  # noqa: E402
import holder  # noqa: E402
import run_log  # noqa: E402
from _values import Block, Value, as_block, as_blocks, as_list  # noqa: E402

REPO = "OWNER/REPO"
SHARED = "app/shared.txt"
BESIDE = "app/beside.txt"
AT_START = "one\ntwo\nthree\n"
A_CHECK, B_CHECK, HOST_CHECK, DEPLOY = "Sound", "Second", "Host only", "Ship"
GATE = "Body"
FLOW = "e2e/a.flow"
PASS_PLACE = "the full pass of the local checks"
THE_PASS = r"local_checks\.py( .*)? run( |$)"
ONE_CHECK = r"local_checks\.py( .*)? run( .*)? --check( |=)"
A_KEPT_READING_IS_OLD = 0.6
BOUND = 60.0
STOPPED_NOTE, TIME_LIMIT_NOTE = planted_host.STOPPED_NOTE, planted_host.TIME_LIMIT_NOTE


class Check(Protocol):
    def __call__(self, name: str, ok: bool, detail: object = "") -> None: ...


def _loaded(text: str) -> Block:
    try:
        loaded: Value = json.loads(text)
    except ValueError:
        return {}
    return as_block(loaded)


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


class Running:
    def __init__(self, process: subprocess.Popen[str], printed: Path) -> None:
        self.process, self.printed = process, printed

    def output(self) -> str:
        return self.printed.read_text(encoding="utf-8", errors="replace")

    def going(self) -> bool:
        return self.process.poll() is None

    def ends_within(self, seconds: float = BOUND) -> int | None:
        try:
            return self.process.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            return None

    def stop(self) -> None:
        if self.going():
            os.killpg(self.process.pid, signal.SIGKILL)
            self.process.wait()


class World:
    def __init__(self, scratch: str, name: str = "world", *, check: str = "sleep 100",
                 prepared: str = "", affected: str = "", scenario: str = "",
                 more: Block | None = None,
                 files: dict[str, str] | None = None) -> None:
        self.at = os.path.realpath(os.path.join(scratch, name))
        self.remote = os.path.join(self.at, "github.com", *REPO.split("/")) + ".git"
        self.hub, self.checkout = os.path.join(self.at, "hub"), os.path.join(self.at, "checkout")
        self.host, self.pids = os.path.join(self.at, "host"), os.path.join(self.at, "pids")
        self.flags = os.path.join(self.at, "flags")
        self.launcher = os.path.join(self.at, "launcher.py")
        self.has_scenario = bool(scenario)
        self.started: list[Running] = []
        self._sessions = 0
        for one in (os.path.dirname(self.remote), self.host, self.pids, self.flags,
                    os.path.join(self.at, "bin"), os.path.join(self.at, "home")):
            os.makedirs(one)
        Path(self.launcher).write_text(planted_host.LAUNCHER, encoding="utf-8")
        client = Path(self.at, "bin", "gh")
        client.write_text(f"#!{sys.executable}\n{planted_host.CLIENT}", encoding="utf-8")
        interpreter = Path(self.at, "bin", "python3")
        interpreter.write_text(
            f'#!/bin/sh\ncase "$1" in\n{HERE}/*) exec {sys.executable} {self.launcher} "$@";;\n'
            f'*) exec {sys.executable} "$@";;\nesac\n', encoding="utf-8")
        for run_by_name in (client, interpreter):
            run_by_name.chmod(0o755)
        self._state: Block = {"runs": [], "landed": [], "change": {
            "number": 1, "state": "OPEN", "mergeable": "MERGEABLE", "mergeStateStatus": "CLEAN",
            "headRefOid": "", "headRefName": "", "url": f"https://github.com/{REPO}/pull/1"}}
        self._keep()
        self.environment = {
            "PATH": f"{os.path.join(self.at, 'bin')}:{os.environ.get('PATH', '')}",
            "HOME": os.path.join(self.at, "home"), "PLANTED_HOST": self.host,
            "PLANTED_PIDS": self.pids, "FLAGS": self.flags, "GIT_AUTHOR_NAME": "A Writer",
            "GIT_AUTHOR_EMAIL": "a@localhost", "GIT_COMMITTER_NAME": "A Writer",
            "GIT_COMMITTER_EMAIL": "a@localhost", "GIT_CONFIG_NOSYSTEM": "1",
            "TMPDIR": self.at, "LANG": "C.UTF-8",
            "PYTHONUSERBASE": site.getuserbase()}
        self._a_repository({"first": check, "second": "exit 0", "prepare": prepared,
                            "affected": affected, "scenario": scenario}, more or {}, files or {})

    def _keep(self) -> None:
        beside = Path(self.host, "state.new")
        beside.write_text(json.dumps(self._state), encoding="utf-8")
        beside.replace(Path(self.host, "state.json"))

    def _stated(self, does: dict[str, str]) -> Block:
        example = HERE.parent / "config" / "examples" / "none.yaml"
        stated: Block = {**reader.load_text(example.read_text("utf-8"), self.hub).data}
        self.no_suite = as_block(stated.get("e2e_register")).get("absent_reason")
        triggers: Value = ["pull_request -> main", "push -> main"]
        host: Block = {
            **as_block(stated.get("host")), "repo": REPO, "runs": {"kind": "github"},
            "checks": [
                {"workflow": A_CHECK, "triggers": triggers, "mirrors": "sh checks/first.sh"},
                {"workflow": B_CHECK, "triggers": triggers, "mirrors": "sh checks/second.sh"},
                {"workflow": HOST_CHECK, "triggers": triggers},
                {"workflow": GATE, "triggers": [
                    "pull_request(opened, edited, synchronize) -> main"]},
                {"workflow": DEPLOY, "triggers": "workflow_dispatch"}]}
        if does["prepare"]:
            host["local_environment"] = "sh checks/prepare.sh"
        stated["host"] = host
        stated["deploy"] = [{
            "name": "production", "not_live": False, "invoke": "dispatch", "workflow": DEPLOY,
            "ref": "main", "advances": "none", "grouping": "none", "requires_role": "none",
            "publishes": False}]
        stated["branch_model"] = {
            "kind": "worktree", "work_in_shared_checkout": "never", "parallel_trees": True,
            "tree_dir": os.path.join(self.at, "trees"), "mechanics": None, "regenerable": [],
            "exclusive_resources": [{
                "name": PASS_PLACE, "cap": 1, "subject": "call",
                "claimed_by": [{"command": "python3", "args_match": THE_PASS}],
                "never_claims": [{"command": "python3", "args_match": ONE_CHECK}],
                "probe": None, "background_end": "process", "wait_up_to": 120, "wait_holds_for": 60, "ttl": 600}]}
        tiers: list[Value] = []
        if does["affected"]:
            tiers.append({"tier": "unit", "needs": [], "started": "automatic",
                          "selects": "every case", "affected": {"command": "sh checks/affected.sh"}})
        if does["scenario"]:
            tiers.append({"tier": "end_to_end", "needs": ["deploy"], "started": "automatic",
                          "selects": "every scenario", "starts_copy": True, "named": {
                              "cases": "e2e/*.flow", "command": "sh checks/scenario.sh {cases}"}})
        if tiers:
            stated["test_tiers"] = {"carrier": "list", "tiers": tiers}
        return stated

    def _a_repository(self, does: dict[str, str], more: Block, files: dict[str, str]) -> None:
        planted.git(self.at, "init", "-q", "--bare", "--initial-branch=main", self.remote)
        planted.git(self.at, "clone", "-q", self.remote, self.hub)
        planted.git(self.hub, "checkout", "-q", "-B", "main")
        stated = {**self._stated(does), **more}
        planted.written(self.hub, ".claude/mjolnir.yaml", json.dumps(stated, indent=1))
        for name, work in does.items():
            planted.written(self.hub, f"checks/{name}.sh",
                            f'echo $$ > "$PLANTED_PIDS/{name}.$$"\n{work}\n')
        if self.has_scenario:
            planted.written(self.hub, FLOW, "a flow\n")
        for name, text in files.items():
            planted.written(self.hub, name, text)
        planted.written(self.hub, BESIDE, "beside\n")
        planted.committed(self.hub, SHARED, AT_START)
        planted.git(self.hub, "push", "-q", "origin", "main")
        planted.git(self.at, "clone", "-q", self.remote, self.checkout)

    def session(self, name: str) -> Session:
        self._sessions += 1
        return Session(self, name, self._sessions)

    def lands(self, name: str = SHARED, text: str = "one\ntheirs\nthree\n") -> str:
        made = planted.committed(self.hub, name, text, "land")
        planted.git(self.hub, "push", "-q", "origin", "main")
        time.sleep(A_KEPT_READING_IS_OLD)
        return made

    def lands_beside(self) -> str:
        return self.lands(BESIDE, f"beside, moved at {time.time()}\n")

    def flag(self, name: str) -> None:
        Path(self.flags, name).touch()

    def goes_away(self) -> None:
        os.rename(self.remote, self.remote + ".away")
        time.sleep(A_KEPT_READING_IS_OLD)

    def change(self, **fields: Value) -> None:
        self._state["change"] = {**as_block(self._state["change"]), **fields}
        self._keep()

    def landed(self, branch: str, commit: str) -> None:
        self._state["landed"] = [{"number": 1, "headRefOid": commit, "headRefName": branch,
                                  "commits": [{"oid": commit}]}]
        self._keep()

    def host_run(self, workflow: str, branch: str, commit: str, status: str = "in_progress",
                 conclusion: str = "", steps: Sequence[tuple[str, str, str]] | None = None,
                 notes: Sequence[str] = (), refuses: bool = False,
                 event: str = "pull_request") -> int:
        runs = as_blocks(self._state["runs"])
        number = 101 + len(runs)
        made: list[Value] = [[*one] for one in steps or [("it runs", status, conclusion)]]
        runs.append({"id": number, "workflow": workflow, "branch": branch, "commit": commit,
                     "status": status, "conclusion": conclusion, "steps": made,
                     "notes": [*notes], "refuses": refuses, "event": event,
                     "created": f"2026-01-01T00:00:{len(runs):02d}Z"})
        self._state["runs"] = [*runs]
        self._keep()
        return number

    def asked_of_the_host(self) -> list[Block]:
        at = Path(self.host, "calls.jsonl")
        return [_loaded(one) for one in at.read_text("utf-8").splitlines()] if at.exists() else []

    def cancelled(self) -> list[int]:
        found = [one.get("cancelled") for one in self.asked_of_the_host()]
        return [one for one in found if isinstance(one, int)]

    def held_places(self) -> str:
        done = subprocess.run(
            [sys.executable, str(HERE / "enforce.py"), "held", "--skills-root", self.checkout],
            capture_output=True, text=True, env=self.environment, cwd=self.checkout, check=False)
        return done.stdout + done.stderr

    def ran(self, name: str) -> list[int]:
        kept = [one.read_text("utf-8").strip() for one in sorted(Path(self.pids).glob(f"{name}.*"))]
        return [int(one) for one in kept if one]

    def still_running(self, name: str = "*") -> list[int]:
        return [pid for pid in self.ran(name) if _alive(pid)]

    def ends(self) -> None:
        for one in self.started:
            one.stop()
        for pid in self.still_running():
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass


class Session:
    def __init__(self, world: World, name: str, number: int) -> None:
        self.world, self.name, self.item = world, name, str(number)
        self.branch = f"feature/{number}-{name}"
        self.tree = os.path.join(world.at, "trees", name)
        self.transcript = os.path.join(world.at, f"{name}.jsonl")
        self._lines: list[Value] = []
        planted.git(world.checkout, "fetch", "-q", "origin")
        planted.git(world.checkout, "worktree", "add", "-q", "--no-track", "-b", self.branch,
                    self.tree, "origin/main")
        holder.record(self.tree, name)
        holder.write_claim(self.tree, self.branch, self.item)
        self._keep()

    def edits(self, name: str, text: str) -> None:
        planted.written(self.tree, name, text)

    def commits(self, name: str = SHARED, text: str = "one\nmine\nthree\n") -> str:
        return planted.committed(self.tree, name, text, f"{self.name} writes")

    def pushes(self) -> str:
        planted.git(self.tree, "push", "-q", "origin", self.branch)
        self.world.change(headRefOid=self.head(), headRefName=self.branch)
        return self.head()

    def head(self) -> str:
        return planted.git(self.tree, "rev-parse", "HEAD")

    def git(self, *args: str) -> str:
        return planted.git(self.tree, *args)

    def begins_a_merge(self) -> None:
        planted.git(self.tree, "fetch", "-q", "origin", "main")
        subprocess.run(["git", "-C", self.tree, "merge", "-q", "origin/main"],
                       capture_output=True, check=False, env=self.environment())

    def merges_main(self, resolved: str = "one\nmine and theirs\nthree\n") -> str:
        self.begins_a_merge()
        planted.written(self.tree, SHARED, resolved)
        planted.git(self.tree, "add", "--all")
        planted.git(self.tree, "commit", "-q", "-m", "Merge main")
        return self.head()

    def as_it_stood(self) -> tuple[str, bytes]:
        index = planted.git(self.tree, "rev-parse", "--path-format=absolute", "--git-path", "index")
        return planted.git(self.tree, "status", "--porcelain"), Path(index).read_bytes()

    def _keep(self) -> None:
        Path(self.transcript).write_text("".join(json.dumps(one) + "\n" for one in self._lines),
                                         encoding="utf-8")

    def dispatches(self, agent: str, kind: str, brief: str = "a brief") -> None:
        use = f"use-{agent}"
        self._lines += [
            {"type": "assistant", "message": {"content": [
                {"type": "tool_use", "id": use, "name": "Agent",
                 "input": {"description": f"the work of {agent}", "subagent_type": kind,
                           "prompt": brief, "run_in_background": True}}]}},
            {"type": "user", "toolUseResult": {"isAsync": True, "agentId": agent},
             "message": {"content": [{"type": "tool_result", "tool_use_id": use,
                                      "content": "started"}]}}]
        self._keep()

    def agent_ends(self, agent: str) -> None:
        self._lines.append({"type": "user", "message": {"content":
                            f"<task-notification><task-id>{agent}</task-id></task-notification>"}})
        self._keep()

    def environment(self, **more: str) -> dict[str, str]:
        return {**self.world.environment, holder.SESSION_ENV: self.name,
                "CLAUDE_CODE_ENTRYPOINT": "cli", **more}

    def payload(self, event: str, tool: str = "", tool_input: Block | None = None,
                **more: Value) -> Block:
        made: Block = {"session_id": self.name, "cwd": self.tree, "hook_event_name": event,
                       "transcript_path": self.transcript, **more}
        if tool:
            made.update({"tool_name": tool, "tool_input": tool_input or {}})
        return made

    def _hooks(self, event: str, tool: str) -> list[Block]:
        carrier = HERE.parent / "hooks" / "hooks.json"
        groups = as_blocks(as_block(_loaded(carrier.read_text("utf-8")).get("hooks")).get(event))
        found: list[Block] = []
        for group in groups:
            matcher = str(group.get("matcher") or "*")
            if not tool or matcher == "*" or re.fullmatch(matcher, tool):
                found += as_blocks(group.get("hooks"))
        return found

    def _start(self, words: Sequence[str], stdin: str, env: dict[str, str]) -> Running:
        descriptor, printed = tempfile.mkstemp(dir=self.world.at, suffix=".out")
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            process = subprocess.Popen(
                [*words], cwd=self.tree, env=env, stdin=subprocess.PIPE, stdout=handle,
                stderr=subprocess.STDOUT, text=True, start_new_session=True)
        assert process.stdin is not None
        process.stdin.write(stdin)
        process.stdin.close()
        started = Running(process, Path(printed))
        self.world.started.append(started)
        return started

    def _launches(self, hook: Block, payload: Block, **more: str) -> Running:
        words = [str(one).replace("${CLAUDE_PLUGIN_ROOT}", str(HERE.parent))
                 for one in as_list(hook.get("args"))]
        return self._start([sys.executable, self.world.launcher, *words], json.dumps(payload),
                           self.environment(**more))

    def fires(self, event: str, tool: str = "", tool_input: Block | None = None,
              read_every: float = 0.0, **more: Value) -> list[str]:
        payload = self.payload(event, tool, tool_input, **more)
        ran = [self._launches(hook, payload, PLANTED_READ_EVERY=str(read_every))
               for hook in self._hooks(event, tool) if not hook.get("asyncRewake")]
        for one in ran:
            one.ends_within()
        return [one.output() for one in ran if one.output().strip()]

    def told_after_a_call(self, read_every: float = 0.0, **more: Value) -> str:
        said = self.fires("PostToolUse", "Read", {"file_path": "x"}, read_every, **more)
        context = [as_block(_loaded(one).get("hookSpecificOutput")).get("additionalContext")
                   for one in said]
        return "\n".join(str(one) for one in context if one)

    def refused(self, tool: str, tool_input: Block) -> str:
        for one in self.fires("PreToolUse", tool, tool_input):
            answer = as_block(_loaded(one).get("hookSpecificOutput"))
            if f"reaches into {HERE.parents[2]}," in str(answer.get("permissionDecisionReason")):
                continue
            if answer.get("permissionDecision") in ("deny", "ask"):
                return f"{answer['permissionDecision']}: {answer.get('permissionDecisionReason')}"
        return ""

    def refused_command(self, command: str, background: bool = False) -> str:
        return self.refused("Bash", {"command": command, "run_in_background": background})

    def goes_idle(self, event: str = "Stop", tool: str = "", watch_for: float = 6600.0,
                  **more: Value) -> list[Running]:
        payload = self.payload(event, tool, {} if tool else None, **more)
        return [self._launches(hook, payload, PLANTED_WATCH=str(watch_for))
                for hook in self._hooks(event, tool) if hook.get("asyncRewake")]

    def runs(self, script: str, *args: str) -> Running:
        return self._start([sys.executable, self.world.launcher, str(HERE / script), *args], "",
                           self.environment())

    def asks(self, script: str, *args: str) -> tuple[int, str]:
        ran = self.runs(script, *args)
        status = ran.ends_within()
        return -1 if status is None else status, ran.output()

    def starts_the_pass(self, *more: str) -> Running:
        args = ["run", "--root", self.tree, "--skills-root", self.tree, *more]
        command = shlex.join(["python3", str(HERE / "local_checks.py"), *args])
        no = self.refused_command(command, background=True)
        if no:
            raise AssertionError(f"the pass was not let through: {no}")
        started = self._start(["/bin/sh", "-c", f"{command}; exit $?"], "", self.environment())
        self.fires("PostToolUse", "Bash", {"command": command, "run_in_background": True})
        return started

    def starts_the_affected_tests(self) -> Running:
        return self.runs("local_tests.py", "--skills-root", self.tree, "run", "--root", self.tree)

    def starts_the_scenarios(self) -> Running:
        return self.runs("scenarios.py", "--skills-root", self.tree, "run", "--item", self.item,
                         "--root", self.tree)

    def waits_in_line(self, seconds: float = 50.0) -> Running:
        return self.runs("enforce.py", "wait", "--resource", "1", "--within", str(seconds),
                         "--skills-root", self.tree, "--cwd", self.tree, "--session", self.name)

    def keeps_design(self, *kinds: str) -> None:
        plan: Block = {"format": 1, "item": self.item, "mode": "none", "scripts": str(HERE),
                       "skills_root": self.tree, "tree": self.tree, "workers": []}
        planned: Block = {"id": "c1", "text": "It works."}
        if self.world.has_scenario:
            planned["scenarios"] = [{"does": "it is used", "expects": "it works", "path": FLOW}]
        else:
            planned["units"] = [{"checks": "that it works"}]
        tests: Block = {"format": 1, "item": self.item, "criteria": [planned]}
        if not self.world.has_scenario:
            tests["no_suite"] = self.world.no_suite
        texts = {"plan": json.dumps(plan), "tests": json.dumps(tests),
                 "research": "# What was read\n\nThe code, at app/shared.txt:1.\n",
                 "implementation": "1. Write it. Files: app/shared.txt. Check: read it.\n"}
        status, said = self.asks("research.py", "condition", "--item", self.item, "--condition",
                                 "acceptance", "--criterion", "It works.", "--root", self.tree)
        assert status == 0, said
        for kind in kinds:
            at = Path(self.world.at, f"{self.name}-{kind}")
            at.write_text(texts[kind], encoding="utf-8")
            status, said = self.asks("research.py", "write", "--item", self.item, "--kind", kind,
                                     "--file", str(at), "--root", self.tree)
            assert status == 0, said

    def design_reads(self) -> tuple[int, str]:
        return self.asks("research.py", "read", "--item", self.item, "--root", self.tree)

    def merge_command(self) -> str:
        return shlex.join(["python3", str(HERE / "land.py"), "--change", f"{REPO}#1",
                           "--method", "squash", "--item", self.item])

    def merge_is_approved(self, commit: str) -> None:
        status, said = self.asks(
            "enforce.py", "record", "--change", f"{REPO}#1", "--question", "merge_now",
            "--given", "yes, merge it now", "--by", "a-person", "--verdict", "approved",
            "--head", commit)
        assert status == 0, said

    def _port(self, operation: str, arguments: Sequence[str]) -> list[str]:
        words = [word for one in arguments for word in ("--argument", one)]
        return ["--port", "host.runs.kind", "--invoke", operation, *words]

    def runs_port(self, operation: str, *arguments: str) -> Running:
        return self.runs("port.py", *self._port(operation, arguments))

    def port_command(self, operation: str, *arguments: str) -> str:
        return shlex.join(["python3", str(HERE / "port.py"), *self._port(operation, arguments)])


def within(seconds: float, holds: Callable[[], object]) -> bool:
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        if holds():
            return True
        time.sleep(0.1)
    return bool(holds())


def judged(cases: Callable[[Check, str], None], argv: Sequence[str]) -> int:
    return run_log.run(str(sys.modules["__main__"].__file__), lambda: _judged(cases, argv))


def _judged(cases: Callable[[Check, str], None], argv: Sequence[str]) -> int:
    if [*argv] != ["--self-test"]:
        print("usage: --self-test", file=sys.stderr)
        return 2
    failed: list[str] = []
    ran = 0

    def check(name: str, ok: bool, detail: object = "") -> None:
        nonlocal ran
        ran += 1
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f" — {detail}"))
        if not ok:
            failed.append(name)

    with tempfile.TemporaryDirectory(prefix="mjolnir-sessions-") as scratch:
        cases(check, scratch)
    print(f"{ran - len(failed)} of {ran} cases passed.")
    return 1 if failed or not ran else 0
