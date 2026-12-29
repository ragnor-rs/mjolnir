#!/usr/bin/env python3
from __future__ import annotations

import contextlib
import copy
import http.client
import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest.mock
import urllib.request
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _merge_record  # noqa: E402
import _session_work as work  # noqa: E402
import _wake_probe  # noqa: E402
import awake  # noqa: E402
import claim  # noqa: E402
import enforce  # noqa: E402
import entering  # noqa: E402
import holder  # noqa: E402
import resume  # noqa: E402
import run_log  # noqa: E402

HOOKS = HERE.parent / "hooks" / "hooks.json"
SECTION = HERE.parent / "config" / "schema" / "14-s11-session-context.md"
EXAMPLE = HERE.parent / "config" / "examples" / "none.yaml"
NOTIFICATION = "<task-notification>"
SLEPT = "API Error: Your computer went to sleep mid-response. The response above may be incomplete."
CONNECTION_MESSAGES = (
    SLEPT,
    "API Error: Connection lost mid-response. The response above may be incomplete.",
    "API Error: The response stopped arriving. The response above may be incomplete.",
    "API Error: Can't reach the API server — check your internet or DNS (ENOTFOUND)",
    "API Error: Connection refused — a firewall or proxy may be blocking it (ECONNREFUSED)",
    "API Error: Connection dropped (ECONNRESET). Check the gateway set in ANTHROPIC_BASE_URL",
    "API Error: No response from API (waited 3m, then 10m on the retry).",
    "Request timed out",
)
OTHER_FAILURES = (
    ("authentication_failed", "Login expired · Please run /login"),
    ("oauth_org_not_allowed", "Claude Code can't use your Claude subscription, usually because a "
                              "payment is past due"),
    ("rate_limit", "You've hit your 5-hour limit · resets 2:10am"),
    ("invalid_request", "API Error: 400 Connection refused"),
    ("server_error", "API Error: 500 x. This is a server-side issue, usually temporary"),
    ("server_error", "API Error: 529 Overloaded"),
)
FOLLOWING_TOOL = """#!{python}
import os, sys, time
while True:
    try:
        os.kill(int(sys.argv[-1]), 0)
    except OSError:
        break
    time.sleep(0.05)
"""
CLIENT = """#!{python}
import json, os, subprocess, sys, time, urllib.request
MODE = {mode!r}
def ask(said):
    body = json.dumps(dict(model="m", tools=[1], stream=True, messages=[said])).encode()
    sent = urllib.request.Request(os.environ["ANTHROPIC_BASE_URL"] + "/v1/messages", body)
    try:
        urllib.request.urlopen(sent, timeout=5).read()
        return True
    except Exception:
        return False
if MODE != "silent":
    sys.stdin.readline()
    ask("typed")
    hooks = json.load(open(".claude/settings.json"))["hooks"]["StopFailure"][0]["hooks"][0]
    ran = subprocess.run(hooks["command"], shell=True, input=b"", capture_output=True)
    if MODE == "wakes" and hooks.get("asyncRewake") and ran.returncode == 2:
        ask(ran.stderr.decode())
time.sleep(60)
"""


def git(root: Path, *words: str) -> None:
    subprocess.run(["git", "-c", "user.name=a", "-c", "user.email=a", *words],
                   cwd=root, check=True, capture_output=True)


class World:
    def __init__(self, base: Path) -> None:
        self.root = base / "repo"
        self.root.mkdir(parents=True)
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "commit", "-q", "--allow-empty", "-m", "first")
        self.reads = 0

    def take(self, item: str, session: str) -> Path:
        tree = self.root / ".trees" / f"{item}-planted"
        git(self.root, "worktree", "add", "-q", "-b", f"feature/{item}-planted", str(tree))
        holder.record(tree, session)
        return tree

    def drop(self, item: str) -> None:
        git(self.root, "worktree", "remove", "--force", str(self.root / ".trees" /
                                                            f"{item}-planted"))

    def path(self, session: str) -> Path:
        found = work.state_path(self.root, session)
        assert found is not None
        return found

    def state(self, session: str) -> work.State:
        return work.read_state(self.path(session))

    def settings(self, charge: int | None, attempts: int | None,
                 ) -> Callable[[str], tuple[work.Settings, str]]:
        def read(_cwd: str) -> tuple[work.Settings, str]:
            self.reads += 1
            return work.Settings(charge, attempts), str(self.root / ".git" / "HEAD")

        return read

    def configure(self, stated: dict[str, object]) -> None:
        import yaml  # noqa: PLC0415

        loaded: object = yaml.safe_load(EXAMPLE.read_text(encoding="utf-8"))
        whole = work.block(loaded)
        whole["context"] = {**work.block(whole.get("context")), **stated}
        path = self.root / ".claude" / "mjolnir.yaml"
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(whole), encoding="utf-8")


def typed(path: Path, said: str) -> None:
    with open(path, "a", encoding="utf-8") as handle:
        handle.write('{"type": "user", "origin": {"kind": "human"}, "message": {"role": "user", '
                     f'"content": {json.dumps(said)}}}}}\n')


def event(name: str, session: str, cwd: Path, **more: object) -> dict[str, object]:
    return {"hook_event_name": name, "session_id": session, "cwd": str(cwd), **more}


def until(answer: Callable[[], bool], seconds: float = 20) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if answer():
            return True
        time.sleep(0.05)
    return False


@contextlib.contextmanager
def environment(name: str, value: str) -> Iterator[None]:
    before = os.environ.get(name)
    os.environ[name] = value
    try:
        yield
    finally:
        if before is None:
            os.environ.pop(name)
        else:
            os.environ[name] = before


def end_all(started: Sequence[int]) -> None:
    for one in started:
        with contextlib.suppress(ProcessLookupError):
            os.kill(one, signal.SIGTERM)


def gone(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    shown = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True,
                           check=False).stdout.strip()
    return not shown or shown.startswith("Z")


class Suite:
    def __init__(self, base: Path) -> None:
        self.base = base
        self.failures = 0
        self.said: list[str] = []
        self.count = 0

    def check(self, name: str, held: bool, shown: object = "") -> None:
        self.failures += 0 if held else 1
        self.said.append(f"{'ok  ' if held else 'FAIL'} {name}"
                         + ("" if held else f"\n       {shown!r}"))

    def world(self) -> World:
        self.count += 1
        return World(Path(tempfile.mkdtemp(dir=self.base)))

    def state_file(self) -> None:
        world = self.world()
        path = world.path("one")
        self.check("a state nobody wrote is empty", work.read_state(path) == {})
        work.change_state(path, lambda state: state.update(turns=3))
        work.change_state(world.path("two"), lambda state: state.update(turns=9))
        self.check("two sessions keep two states",
                   work.read_state(path).get("turns") == 3
                   and work.read_state(world.path("two")).get("turns") == 9)
        for name, written in (("half-written", '{"turns": 3'), ("of an unknown form", "[1]")):
            path.write_text(written, encoding="utf-8")
            try:
                work.read_state(path)
                unread = False
            except work.StateUnread:
                unread = True
            self.check(f"a state {name} is unread, never empty", unread)
        old = path.parent / "old.json"
        old.write_text("{}", encoding="utf-8")
        os.utime(old, (1, 1))
        work.sweep(path.parent, time.time())
        self.check("a state nobody touched for a month is swept, and a fresh one stays",
                   not old.exists() and path.exists())

    def settings_cache(self) -> None:
        world = self.world()
        tree = world.take("7", "s")
        read = world.settings(None, None)
        for _ in range(3):
            awake.note(event("UserPromptSubmit", "nobody", tree, prompt="x"), read=read)
        self.check("a session holding nothing reads no configuration and writes no state",
                   world.reads == 0 and not world.path("nobody").exists())
        for _ in range(3):
            awake.note(event("UserPromptSubmit", "s", tree, prompt="x"), read=read)
        self.check("the settings are read once while the configuration stands", world.reads == 1,
                   world.reads)
        source = world.root / ".git" / "HEAD"
        source.write_text(source.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        awake.note(event("UserPromptSubmit", "s", tree, prompt="x"), read=read)
        self.check("and once more when it changed", world.reads == 2, world.reads)

    def _tools(self, world: World) -> Path:
        tools = world.root.parent / "tools"
        tools.mkdir(exist_ok=True)
        for name in (awake.MACOS_TOOL, awake.LINUX_TOOL):
            tool = tools / name
            tool.write_text(FOLLOWING_TOOL.format(python=sys.executable), encoding="utf-8")
            tool.chmod(0o755)
        return tools

    def _start(self, world: World, session: str, tree: Path, client: int, ran: list[int]) -> str:
        tools = self._tools(world)

        def begin(command: Sequence[str]) -> int:
            made = awake.launch(["/usr/bin/env", f"PATH={tools}{os.pathsep}{os.environ['PATH']}",
                                 *command, "--tick", "0.1"])
            ran.append(made)
            return made

        return awake.start(session, str(tree), pid=client, read=world.settings(0, None),
                           command=lambda _pid: ["planted"], begin=begin)

    def launches(self) -> None:
        shown = self.base / "launched"
        awake.launch([sys.executable, "-c", "import os, pathlib, sys; pathlib.Path(sys.argv[1])"
                      ".write_text(f'{os.getcwd()} {os.getsid(0) == os.getpid()}')", str(shown)])
        self.check("the helper is launched outside every tree, in a session of its own",
                   until(lambda: shown.exists() and shown.read_text() == "/ True"))

    def stated(self) -> None:
        world = self.world()
        tree = world.take("7", "s")
        self.check("a repository with no configuration states neither setting",
                   work.read_settings(str(world.root))[0].off)
        charge, tries = {"min_charge": 35}, {"attempts": 3}
        world.configure({"keep_awake": charge, "resume": tries})
        read = work.read_settings(str(world.root))[0]
        self.check("both settings are read from the project's configuration",
                   read == work.Settings(35, 3), read)
        path = world.path("s")
        work.settings_for(path, str(world.root))
        helper = self._helper(world, lambda: awake.Charge(True, 30), [1000.0])
        low = helper.decide()
        charge["min_charge"] = 5
        world.configure({"keep_awake": charge})
        changed = helper.decide()
        nothing: dict[str, object] = {}
        world.configure(nothing)
        self.check("a running helper follows a changed charge, and ends once it is not stated",
                   not low.hold and not low.over and changed.hold and helper.decide().over
                   and tree.exists(), (low, changed))

    def returned(self) -> None:
        world = self.world()
        tree = world.take("7", "s")
        transcript = self.base / "returned.jsonl"
        transcript.write_text(
            '{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", '
            '"name": "Bash", "input": {"command": "x"}}]}}\n', encoding="utf-8")
        read = world.settings(20, 5)
        holder.mark_ended("s", world.root)
        began: list[Sequence[str]] = []

        def begin(command: Sequence[str]) -> int:
            began.append(command)
            return os.getpid()

        awake.note(event("SessionStart", "s", tree, source="resume",
                         transcript_path=str(transcript)), pid=os.getpid(), read=read,
                   command=lambda _pid: ["planted"], begin=begin)
        self.check("a session that comes back holds its issue again, and is kept awake",
                   work.claim_of("s", world.root).held and len(began) == 1, began)
        at = [time.time() + 90]
        helper = self._helper(world, lambda: None, at)
        lease = helper.decide()
        state = world.state("s")
        self.check("what an earlier Claude Code left unfinished does not keep it awake",
                   awake.waits_for_person(state, 0, at[0], helper.transcript.look), (lease, state))

    def _held(self, world: World, session: str) -> bool:
        return work.block(world.state(session).get("hold")).get("held") is True

    def helper(self) -> None:
        def released(world: World, _client: subprocess.Popen[bytes]) -> None:
            world.drop("7")

        def handed_over(world: World, _client: subprocess.Popen[bytes]) -> None:
            holder.hand_over(world.root, "7", session="s")

        def ended(world: World, _client: subprocess.Popen[bytes]) -> None:
            holder.mark_ended("s", world.root)

        def killed(_world: World, client: subprocess.Popen[bytes]) -> None:
            client.kill()
            client.wait()

        endings: Sequence[tuple[str, Callable[[World, subprocess.Popen[bytes]], None]]] = (
            ("the issue landed or its claim was released", released),
            ("the claim was handed over", handed_over),
            ("the session ended", ended),
            ("the Claude Code process was killed", killed))
        for name, end in endings:
            world = self.world()
            tree = world.take("7", "s")
            client = subprocess.Popen(["sleep", "120"])
            ran: list[int] = []
            try:
                self._start(world, "s", tree, client.pid, ran)
                held = until(lambda: self._held(world, "s"))
                time.sleep(1)
                self.check(f"taking an issue holds the computer awake, over many intervals "
                           f"(before {name})", held and self._held(world, "s")
                           and len(ran) == 1 and not gone(ran[0]), world.state("s"))
                again = self._start(world, "s", tree, client.pid, ran)
                self.check("a session whose helper runs starts no second one",
                           again == "" and len(ran) == 1)
                end(world, client)
                self.check(f"the hold and the helper are gone once {name}",
                           until(lambda: gone(ran[0]))
                           and not self._held(world, "s"), world.state("s"))
            finally:
                client.kill()
                client.wait()
                end_all(ran)

    def claimed(self) -> None:
        world = self.world()

        def take(item: str, session: str) -> str:
            return claim.take(world.root, item=item, prefix="feature", title="x",
                              tree_dir=str(world.root / ".trees"), skills_root=world.root,
                              session=session, _item_precheck=False, _item_postcheck=False)

        began: list[tuple[str, str]] = []

        def begins(session: str, cwd: str) -> str:
            began.append((session, cwd))
            return "a planted line"

        def breaks(_session: str, _cwd: str) -> str:
            raise OSError("a planted fault")

        with unittest.mock.patch.object(awake, "start", begins):
            said = take("7", "s")
        tree = world.root / ".trees" / "7-x"
        self.check("a claim starts the helper for its session and tree, and prints what it says",
                   began == [("s", str(tree))] and "awake: a planted line" in said, (began, said))
        with unittest.mock.patch.object(awake, "start", breaks):
            said = take("8", "t")
        self.check("a helper that cannot start is said, and the claim stands",
                   "a planted fault" in said and work.claim_of("t", world.root).held, said)
        said = take("9", "u")
        self.check("a claim where the setting is absent says nothing of it",
                   "awake:" not in said and work.claim_of("u", world.root).held, said)

    def two_sessions(self) -> None:
        world = self.world()
        trees = {"a": world.take("7", "a"), "b": world.take("8", "b")}
        client = subprocess.Popen(["sleep", "120"])
        ran: list[int] = []
        try:
            for session, tree in trees.items():
                self._start(world, session, tree, client.pid, ran)
            both = until(lambda: self._held(world, "a") and self._held(world, "b"))
            occupants = claim.foreign_occupants(str(trees["a"]))
            inside = claim.process_in(str(trees["a"]))
            world.drop("7")
            first = until(lambda: gone(ran[0]))
            time.sleep(0.5)
            self.check("two sessions hold two, and one ending leaves the other's",
                       both and first and self._held(world, "b") and not gone(ran[1]),
                       (both, first, world.state("b")))
            self.check("a helper started from inside a tree does not occupy it",
                       not occupants and inside is not True, (occupants, inside))
            self.check("the tree is removed while its helper runs", not trees["a"].exists())
            child = subprocess.run(["pgrep", "-P", str(ran[1])], capture_output=True,
                                   text=True, check=False).stdout.split()
            os.kill(ran[1], signal.SIGKILL)
            self.check("a helper that is killed leaves no hold behind",
                       bool(child) and until(lambda: gone(int(child[0]))), child)
        finally:
            client.kill()
            client.wait()
            end_all(ran)

    def _helper(self, world: World, charge: Callable[[], awake.Charge | None],
                at: list[float]) -> awake.Helper:
        return awake.Helper(str(world.root), "s", os.getpid(), work.started_at(os.getpid()) or "",
                            20, now=lambda: at[0], clock=lambda: at[0], charge_of=charge,
                            transcript=awake.Transcript(clock=lambda: at[0]))

    def battery(self) -> None:
        world = self.world()
        world.take("7", "s")
        reads: list[awake.Charge | None] = [None]
        at = [1000.0]
        helper = self._helper(world, lambda: reads[0], at)
        self.check("a charge that cannot be read keeps the hold and is said as unread",
                   helper.decide().hold and helper._said() == "unread")
        for name, read, held in (
                ("on battery below the charge nothing is held", awake.Charge(True, 19), False),
                ("a charge unread after that changes nothing", None, False),
                ("at the charge it is held again", awake.Charge(True, 20), True),
                ("on mains below the charge it is held", awake.Charge(False, 3), True)):
            at[0] += awake.CHARGE_SECONDS
            reads[0] = read
            self.check(name, helper.decide().hold is held, helper.decide())
        printed = ("Now drawing from '{}'\n -InternalBattery-0 (id=1)\t{}%; discharging; 1:00 "
                   "remaining present: true\n")
        self.check("the macOS reading tells battery from mains, and the percent",
                   awake.read_macos_charge(printed.format("Battery Power", 18))
                   == awake.Charge(True, 18)
                   and awake.read_macos_charge(printed.format("AC Power", 100))
                   == awake.Charge(False, 100)
                   and awake.read_macos_charge("Now drawing from 'AC Power'\n")
                   == awake.Charge(False, None)
                   and awake.read_macos_charge("") is None)
        supplies = world.root.parent / "supplies"
        for name, fields in (("AC", {"type": "Mains"}),
                             ("BAT0", {"type": "Battery", "status": "Discharging",
                                       "capacity": "12"}),
                             ("mouse", {"type": "Battery", "scope": "Device", "capacity": "3",
                                        "status": "Discharging"})):
            (supplies / name).mkdir(parents=True)
            for key, value in fields.items():
                (supplies / name / key).write_text(value + "\n", encoding="utf-8")
        self.check("the Linux reading takes the computer's battery and no device's",
                   awake.read_linux_charge(supplies) == awake.Charge(True, 12)
                   and awake.read_linux_charge(supplies / "none") is None,
                   awake.read_linux_charge(supplies))

    def waiting(self) -> None:
        world = self.world()
        tree = world.take("7", "s")
        transcript = world.root.parent / "transcript.jsonl"
        transcript.write_text("", encoding="utf-8")
        read = world.settings(20, 5)
        at = [time.time()]
        helper = self._helper(world, lambda: None, at)

        def after(seconds: float) -> bool:
            at[0] = time.time() + seconds
            helper.transcript.stamp = ("", 0, 0)
            return helper.decide().hold

        def send(name: str, **more: object) -> None:
            awake.note(event(name, "s", tree, transcript_path=str(transcript), **more), read=read,
                       pid=os.getpid(), command=lambda _pid: ["planted"],
                       begin=lambda _command: os.getpid())

        send("UserPromptSubmit", prompt="go")
        self.check("a turn under way is held", after(600))
        send("Stop", background_tasks=[])
        self.check("an ended turn is held through the grace and dropped after it",
                   after(30) and not after(90))
        path = holder.record_path(tree)
        assert path is not None
        record = holder.read_record(path) or {}
        later: dict[str, object] = {**record, "lease": holder._stamp(
            holder._now() + timedelta(days=1))}
        path.write_text(json.dumps(later), encoding="utf-8")
        self.check("a tool call after an ended turn holds again", after(90))
        path.write_text(json.dumps(record), encoding="utf-8")
        send("Stop", background_tasks=[{"id": "x"}])
        self.check("an ended turn with a command still running is held", after(600))
        send("Notification", notification_type="idle_prompt")
        self.check("and an idle prompt beside it changes nothing", after(600))
        send("UserPromptSubmit", prompt="go")
        send("Notification", notification_type="idle_prompt")
        self.check("an interrupted turn that went idle is dropped", not after(90))
        call = ('{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "f1", '
                '"name": "Bash", "input": {"command": "make"}}]}}\n')
        transcript.write_text(call, encoding="utf-8")
        send("Stop", background_tasks=[])
        self.check("a stop another hook handed back is held while the next command runs",
                   after(600))
        transcript.write_text("", encoding="utf-8")
        send("UserPromptSubmit", prompt="go")
        send("Stop", prompt_id="earlier")
        send("UserPromptSubmit", prompt="go", prompt_id="later")
        send("StopFailure", prompt_id="earlier")
        self.check("the end of an earlier turn, recorded late, does not end the next one",
                   after(600))
        send("UserPromptSubmit", prompt="go")
        question = {"questions": [{"question": "Merge it?"}]}
        send("PreToolUse", tool_name="AskUserQuestion", tool_input=question)
        self.check("an open question drops the hold after the grace",
                   after(30) and not after(90))
        refused = [
            '{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "q1", '
            '"name": "AskUserQuestion", "input": {}}]}}',
            '{"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": '
            '"q1", "is_error": true, "content": "refused by another hook"}]}}']
        transcript.write_text("\n".join(refused) + "\n", encoding="utf-8")
        send("PreToolUse", tool_name="AskUserQuestion", tool_input=question, tool_use_id="q1")
        self.check("a question another hook refused is not waited for", after(600))
        send("StopFailure", error="server_error")
        self.check("and is not put again after a lost connection",
                   "interrupted_question" not in world.state("s"), world.state("s"))
        send("PreToolUse", tool_name="AskUserQuestion", tool_input=question, tool_use_id="q2")
        self.check("while the next one is", not after(90))
        lines = [
            '{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", '
            '"name": "Bash", "input": {"command": "x"}}]}}',
            '{"type": "user", "toolUseResult": {"backgroundTaskId": "b1"}, "message": {"content": '
            '[{"type": "tool_result", "tool_use_id": "t1", "content": "running"}]}}']
        done = ('{"type": "user", "origin": {"kind": "task-notification"}, "message": {"content": '
                '"<task-notification>\\n<task-id>b1</task-id>\\n</task-notification>"}}')
        self.check("a background command runs from its result to its notification",
                   entering.background_commands(lines) == ["b1"]
                   and entering.background_commands([*lines, done]) == [])
        quoted = [
            '{"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t2", '
            '"name": "Read", "input": {}}]}}',
            '{"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": '
            '"t2", "content": "running in background with ID: b9"}]}}']
        self.check("a file that quotes the launch sentence starts nothing",
                   entering.background_commands(quoted) == [])
        transcript.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.check("an open question beside a running command keeps the hold", after(90))
        state = world.state("s")
        ended: work.State = {**state, "question_open": False, "turn": work.ENDED,
                             "background": awake.NONE_RUNS}
        self.check("a turn that ended with nothing running is not held by an old launch",
                   awake.waits_for_person(ended, 0, at[0], helper.transcript.look))
        transcript.unlink()
        self.check("a transcript that cannot be read counts as working", after(90))
        transcript.write_text("", encoding="utf-8")
        send("PostToolUse", tool_name="AskUserQuestion")
        self.check("the answer holds again", after(600))
        send("StopFailure", error="rate_limit")
        self.check("a failed turn waits for the person", not after(90))
        work.change_state(world.path("s"),
                          lambda state: state.update(waiter=work.described(os.getpid())))
        self.check("a wait for the connection counts as working", after(600))
        began = work.started_at(os.getpid()) or ""
        with environment("TZ", "Asia/Tokyo"):
            self.check("a change of the time zone leaves the process the same one",
                       work.same_process(os.getpid(), began))
        world.path("s").write_text("{", encoding="utf-8")
        self.check("an unread state keeps the hold", after(90))
        helper.started = "another start time"
        self.check("a process number used again by another program is not followed",
                   helper.decide().over)

    def no_tool(self) -> None:
        world = self.world()
        tree = world.take("7", "s")
        began: list[Sequence[str]] = []

        def begin(command: Sequence[str]) -> int:
            began.append(command)
            return os.getpid()

        session = f"s-{os.getpid()}-{time.time_ns()}"
        holder.record(tree, session)

        def neither(pid: int) -> list[str] | None:
            return awake.hold_command(pid, lambda _name: None)

        read = world.settings(20, None)
        said = [awake.start(session, str(tree), pid=os.getpid(), read=read, command=neither,
                            begin=begin)]
        with environment("CLAUDE_PLUGIN_DATA", str(self.base / "data")):
            for _ in range(2):
                said += awake.note(event("UserPromptSubmit", session, tree, prompt="x"),
                                   pid=os.getpid(), read=read, command=neither, begin=begin)
        self.check("with neither tool a claim and two hooks say so once and start nothing",
                   said == [awake.NO_TOOL] and began == [], said)
        found = {"caffeinate": "/planted/caffeinate", "systemd-inhibit": "/planted/inhibit"}
        with unittest.mock.patch.object(sys, "platform", "linux"):
            linux = awake.hold_command(5, found.get)
        with unittest.mock.patch.object(sys, "platform", "darwin"):
            macos = awake.hold_command(5, found.get)
        self.check("each system's own tool is held against idle sleep alone and follows the helper",
                   macos == ["/planted/caffeinate", "-i", "-w", "5"]
                   and linux is not None and linux[0] == "/planted/inhibit"
                   and "--what=idle" in linux
                   and linux[-3:] == ["until-gone", "--pid", "5"], (macos, linux))

    def off(self) -> None:
        world = self.world()
        tree = world.take("7", "s")
        began: list[Sequence[str]] = []

        def begin(command: Sequence[str]) -> int:
            began.append(command)
            return os.getpid()

        neither = world.settings(None, None)
        said = awake.start("s", str(tree), pid=os.getpid(), read=neither, begin=begin)
        for name in ("SessionStart", "UserPromptSubmit", "Stop", "StopFailure", "Notification"):
            said += "".join(awake.note(event(name, "s", tree), pid=os.getpid(), read=neither,
                                       begin=begin))
        waiting = resume.wait_for(
            event("StopFailure", "s", tree, error="server_error", last_assistant_message=SLEPT),
            {work.PID_VARIABLE: str(os.getpid())}, neither)
        self.check("with both settings absent nothing is held, said, recorded or waited for",
                   began == [] and said == "" and waiting is None
                   and set(world.state("s")) == {"settings"}, (began, said, world.state("s")))
        only = awake.note(event("UserPromptSubmit", "s", tree, prompt="x"), pid=os.getpid(),
                          read=world.settings(None, 5), begin=begin)
        self.check("with resume alone nothing is held", began == [] and only == [])

    def _wait(self, world: World, tree: Path, *, limit: int = 5,
              probe: Callable[[float], bool] = lambda _at: True, where: str = "planted",
              at: Sequence[tuple[float, Callable[[], None]]] = (),
              prompt: str = "", transcript: Path | None = None) -> tuple[str, float]:
        due = list(at)
        clock = [0.0]

        def sleep(seconds: float) -> None:
            clock[0] += max(seconds, 0.001)
            while due and due[0][0] <= clock[0]:
                due.pop(0)[1]()

        path = work.state_path(tree, "s")
        assert path is not None
        waiting = resume.Wait(path, str(world.root), "s", limit, self.client.pid,
                              self.client_started, where, now=lambda: clock[0], sleep=sleep,
                              probe=lambda _where: probe(clock[0]), chance=lambda: 0.0,
                              failed={"prompt_id": prompt,
                                      "transcript_path": str(transcript or "")})
        return waiting.run(), clock[0]

    def _client(self) -> None:
        self.client = subprocess.Popen(["sleep", "300"])
        self.client_started = work.started_at(self.client.pid) or ""

    def failures_read(self) -> None:
        world = self.world()
        tree = world.take("7", "s")
        read = world.settings(None, 5)
        env = {work.PID_VARIABLE: str(os.getpid())}

        def waits(session: str = "s", **more: object) -> bool:
            sent = {"error": "server_error", "last_assistant_message": SLEPT, **more}
            return resume.wait_for(event("StopFailure", session, tree, **sent), env,
                                   read) is not None

        missed = [one for one in CONNECTION_MESSAGES if not waits(last_assistant_message=one)]
        self.check("each measured connection failure is waited for", missed == [], missed)
        started = [one for one in OTHER_FAILURES
                   if waits(error=one[0], last_assistant_message=one[1])]
        self.check("a login, a payment, a limit, a refused request or a server error is not",
                   started == [], started)
        self.check("an agent's failure, and a session that holds no issue, start no wait",
                   not waits(agent_id="a") and not waits(session="other"))
        self.check("another provider is not probed at this one's address",
                   resume.address({"CLAUDE_CODE_USE_BEDROCK": "1"}) == ""
                   and resume.address({}) == resume.DEFAULT_ADDRESS
                   and resume.address({"ANTHROPIC_BASE_URL": "http://x"}) == "http://x")
        stand_in = _wake_probe.StandIn()
        up = resume.reached(stand_in.address)
        stand_in.close()
        self.check("an address that answers is reached, and one that refuses is not",
                   up and not resume.reached(stand_in.address))

        def fails(*_args: object, **_more: object) -> None:
            raise http.client.BadStatusLine("no HTTP")

        with unittest.mock.patch.object(urllib.request, "urlopen", fails):
            self.check("an answer that is no HTTP is not reached, and ends no wait",
                       not resume.reached("http://planted"))
        self.check("a wake-up is kept in the run log as a message, and never as a refusal",
                   run_log._hook_result(resume.EVENT, resume.WAKES, "") == ("message", ""))

    def resumes(self) -> None:
        self._client()
        try:
            self._resumes()
        finally:
            self.client.kill()
            self.client.wait()

    def _resumes(self) -> None:
        world = self.world()
        tree = world.take("7", "s")
        said, took = self._wait(world, tree)
        self.check("an address that answers throughout wakes at the end of the pause",
                   said.startswith(awake.MARK) and 15 <= took < 17, took)
        self.check("the wake-up is recorded, and the wait is over",
                   bool(world.state("s").get("woke_at")) and "waiter" not in world.state("s"))
        self.check("the message answers nothing, approves nothing, and looks up a write first",
                   all(one in said for one in (
                       "answers no question and approves nothing", "Look up a push, a comment",
                       "before making it again", "item 7", "put it again")), said)
        said, took = self._wait(world, tree, probe=lambda at: at > 100)
        self.check("the second attempt waits longer, and wakes at once where the address "
                   "answers again", "attempt 3 of 5" in said and 100 < took < 140, (took, said))
        world = self.world()
        tree = world.take("7", "s")
        shown: list[str] = []
        transcript = self.base / "resumed.jsonl"
        transcript.write_text("", encoding="utf-8")
        for count in range(1, 6):
            said, _ = self._wait(world, tree, transcript=transcript)
            shown.append(said)
            awake.note(event("UserPromptSubmit", "s", tree,
                             prompt=f"{NOTIFICATION}{said}"), read=world.settings(None, 5))
        self.check("the count goes on over separate failures",
                   all(f"attempt {one} of 5" in shown[one - 1] for one in range(1, 6)), shown)
        said, took = self._wait(world, tree)
        self.check("after the last attempt the reason is given at once", "no further attempt" in
                   " ".join(said.split()) and took == 0, (said, took))
        notice = awake.note(event("UserPromptSubmit", "s", tree,
                                  prompt=f"{NOTIFICATION}{said}"),
                            read=world.settings(None, 5))
        self.check("the person sees the reason", notice == [resume.stop_notice(5)], notice)
        said, took = self._wait(world, tree)
        self.check("and a further failure starts nothing", said == "" and took == 0)
        transcript.write_text('{"type": "user", "origin": {"kind": "peer"}, "message": '
                              '{"content": "another session is done"}}\n', encoding="utf-8")
        for said in ("another session is done", "go on"):
            awake.note(event("UserPromptSubmit", "s", tree, prompt=said,
                             transcript_path=str(transcript)), read=world.settings(None, 5))
            if said == "go on":
                typed(transcript, said)
            shown.append(self._wait(world, tree, transcript=transcript)[0])
        said = shown[-1]
        self.check("a message no person typed does not start the count again", shown[-2] == "",
                   shown[-2])
        self.check("a typed message starts the count again", "attempt 1 of 5" in said, said)
        awake.note(event("UserPromptSubmit", "s", tree, prompt=NOTIFICATION + said),
                   read=world.settings(None, 5))
        awake.note(event("Stop", "s", tree, background_tasks=[]), read=world.settings(None, 5))
        said, _ = self._wait(world, tree)
        self.check("and so does a turn that succeeds", "attempt 1 of 5" in said, said)
        world = self.world()
        tree = world.take("7", "s")
        said, took = self._wait(world, tree, limit=2, probe=lambda _at: False)
        self.check("with the address never answering it stops at the stated number, once",
                   "after 2 attempts" in said and 75 <= took < 80, (said, took))
        world = self.world()
        tree = world.take("7", "s")
        said, took = self._wait(world, tree, where="", probe=lambda _at: False)
        self.check("an address nobody knows is not probed, and the pause alone counts",
                   "attempt 1 of 5" in said and took < 17, (said, took))

    def cancels(self) -> None:
        self._client()
        try:
            self._cancels()
        finally:
            self.client.kill()
            self.client.wait()

    def _cancels(self) -> None:
        for name, seconds in (("during the wait", 5.0), ("just before the wake-up", 14.99)):
            world = self.world()
            tree = world.take("7", "s")
            read = world.settings(None, 5)

            def types(tree: Path = tree,
                      read: Callable[[str], tuple[work.Settings, str]] = read) -> None:
                awake.note(event("UserPromptSubmit", "s", tree, prompt="mine"), read=read)

            said, _ = self._wait(world, tree, at=[(seconds, types)])
            self.check(f"a message typed {name} cancels the automatic one",
                       said == "" and "woke_at" not in world.state("s"), said)
        world = self.world()
        tree = world.take("7", "s")
        awake.note(event("UserPromptSubmit", "s", tree, prompt="mine", prompt_id="later"),
                   read=world.settings(None, 5))
        said, _ = self._wait(world, tree, prompt="earlier")
        self.check("and so does one whose turn began before the wait did", said == "", said)
        endings: Sequence[tuple[str, Callable[[World], object]]] = (
            ("released or landed", lambda world: world.drop("7")),
            ("handed over", lambda world: holder.hand_over(world.root, "7", session="s")),
            ("ended", lambda world: holder.mark_ended("s", world.root)))
        for name, end in endings:
            world = self.world()
            tree = world.take("7", "s")

            def ends(world: World = world, end: Callable[[World], object] = end) -> None:
                end(world)

            said, _ = self._wait(world, world.root, at=[(5.0, ends)])
            self.check(f"a claim {name} during the wait ends it", said == "", said)
        world = self.world()
        tree = world.take("7", "s")

        def quits() -> None:
            self.client.kill()
            self.client.wait()

        said, _ = self._wait(world, tree, at=[(5.0, quits)])
        self.check("a Claude Code that ended during the wait is not woken", said == "", said)

    def questions(self) -> None:
        world = self.world()
        tree = world.take("7", "s")
        read = world.settings(None, 5)
        asked = {"questions": [{"question": "Merge this change?"}]}
        awake.note(event("PreToolUse", "s", tree, tool_name="AskUserQuestion", tool_input=asked),
                   read=read)
        awake.note(event("StopFailure", "s", tree, error="server_error"), read=read)
        said = resume.wake_text("7", 1, 5, work.text(world.state("s").get("interrupted_question")))
        self.check("the automatic message puts the interrupted question again",
                   "Put it again: Merge this change?" in said, said)
        awake.note(event("UserPromptSubmit", "s", tree, prompt=NOTIFICATION + said),
                   read=read)

        def approves() -> tuple[int, int, str]:
            wrote: list[int] = []

            def write(*_args: object, **_more: object) -> tuple[str, int]:
                wrote.append(1)
                return "recorded", 0

            here, out = os.environ.get(holder.SESSION_ENV), io.StringIO()
            stood = work.interrupted_question

            def in_the_world(session: str, root: str | Path) -> str:
                return stood(session, world.root)

            os.environ[holder.SESSION_ENV] = "s"
            try:
                with (contextlib.redirect_stdout(out),
                      unittest.mock.patch.object(enforce, "write_record", write),
                      unittest.mock.patch.object(work, "interrupted_question", in_the_world)):
                    code = enforce.main(["record", "--change", "a/b#1", "--question", "merge_now",
                                         "--given", "yes", "--verdict", _merge_record.APPROVED,
                                         "--by", "the person", "--head", "0" * 40])
            finally:
                if here is None:
                    os.environ.pop(holder.SESSION_ENV)
                else:
                    os.environ[holder.SESSION_ENV] = here
            return code, len(wrote), out.getvalue()

        code, wrote, told = approves()
        self.check("after the automatic message alone an approval is refused, naming the question",
                   code == 2 and wrote == 0 and "Merge this change?" in told, (code, told))

        def answers(question: str, **more: object) -> tuple[int, int, str]:
            put = {"questions": [{"question": question}]}
            awake.note(event("PostToolUse", "s", tree, tool_name="AskUserQuestion", tool_input=put,
                             tool_response={"answers": {question: "Yes"}, **more}), read=read)
            return approves()

        for name, question, more in (
                ("another question is answered", "Which colour?", None),
                ("the question closes with nobody there", "Merge this change?", 60000)):
            code, wrote, _told = answers(question, afkTimeoutMs=more)
            self.check(f"it is still refused after {name}", code == 2 and wrote == 0)
        code, wrote, _told = answers("Merge this change?")
        self.check("and once the question is answered it is recorded", code == 0 and wrote == 1)
        transcript = self.base / "typed.jsonl"
        transcript.write_text("", encoding="utf-8")

        def cut_off(question: str = "Merge this change?") -> None:
            put = {"questions": [{"question": question}]}
            for name in ("PreToolUse", "StopFailure"):
                awake.note(event(name, "s", tree, tool_name="AskUserQuestion", tool_input=put,
                                 transcript_path=str(transcript)), read=read)

        cut_off()
        cut_off("Which colour?")
        code, wrote, told = answers("Which colour?")
        self.check("a second question cut off does not take the first one's place",
                   code == 2 and wrote == 0 and "Merge this change?" in told, (code, told))
        awake.note(event("UserPromptSubmit", "s", tree, prompt="<agent-message>x</agent-message>",
                         transcript_path=str(transcript)), read=read)
        first = approves()
        typed(transcript, "yes, merge it")
        self.check("a message from another session settles nothing, and a typed one does",
                   first[0] == 2 and approves()[0] == 0, first)
        world.path("s").write_text("{", encoding="utf-8")
        unread = approves()
        awake.note(event("Stop", "s", tree, transcript_path=str(transcript)), read=read)
        kept = approves()
        typed(transcript, "go on")
        self.check("a state that cannot be read refuses, until the person types",
                   unread[0] == 2 and kept[0] == 2 and approves()[0] == 0, (unread, kept))
        cut_off()
        world.drop("7")
        put = event("PostToolUse", "s", world.root, tool_name="AskUserQuestion", tool_input=asked,
                    tool_response={"answers": {"Merge this change?": "Yes"}})
        lone = approves()
        awake.note(put, read=read)
        self.check("an answer given after the claim ended counts too",
                   lone[0] == 2 and approves()[0] == 0, lone)

    def not_woken(self) -> None:
        world = self.world()
        tree = world.take("7", "s")
        read = world.settings(None, 5)
        work.change_state(world.path("s"), lambda state: state.update(woke_at=1.0, notice="n"))
        told = [awake.note(event("UserPromptSubmit", "s", tree, prompt="typed"), read=read)
                for _ in range(2)]
        self.check("a wake-up that started no turn is reported at the next typed message, once",
                   len(told[0]) == 1 and "did not wake" in told[0][0] and told[1] == [], told)

    def probes(self) -> None:
        for mode, code, word in (("wakes", 0, "woke"), ("sleeps", 1, "did not wake"),
                                 ("silent", 2, "could not be determined")):
            program = self.base / f"client-{mode}"
            program.write_text(CLIENT.format(python=sys.executable, mode=mode), encoding="utf-8")
            program.chmod(0o755)
            said, answer = _wake_probe.probe(str(program), HOOKS, 12 if code == 0 else 8)
            self.check(f"the probe says {word!r} of a program that {mode}",
                       answer == code and said.startswith(word), (said, answer))
        self.check("and could not be determined where the program is missing",
                   _wake_probe.probe("no-such-program-here", HOOKS, 1)[1] == 2)

    def registration(self) -> None:
        loaded = work.payload_from(HOOKS.read_text(encoding="utf-8"))
        self.check("the hook file registers both halves", hook_problems(loaded) == [],
                   hook_problems(loaded))

        def planted(change: Callable[[dict[str, object]], None]) -> list[str]:
            other = copy.deepcopy(loaded)
            change(work.block(other.get("hooks")))
            return hook_problems(other)

        def waits(hooks: dict[str, object]) -> dict[str, object]:
            return work.block(work.items(work.block(
                work.items(hooks.get("StopFailure"))[-1]).get("hooks"))[0])

        def short(hooks: dict[str, object]) -> None:
            waits(hooks)["timeout"] = 600

        def sleeps(hooks: dict[str, object]) -> None:
            waits(hooks).pop("asyncRewake", None)

        def silent(hooks: dict[str, object]) -> None:
            hooks.pop("UserPromptSubmit")

        def every(hooks: dict[str, object]) -> None:
            work.items(hooks.get("PreToolUse")).append({"matcher": "Bash", "hooks": [
                {"args": ["${CLAUDE_PLUGIN_ROOT}/scripts/awake.py", "note"]}]})

        for name, change in (("too short a time for the wait", short),
                             ("a wait that wakes nobody", sleeps),
                             ("an event nobody records", silent),
                             ("a record on every command", every)):
            self.check(f"and {name} is refused", planted(change) != [])

    def rule(self) -> None:
        flat = " ".join(SECTION.read_text(encoding="utf-8").split())
        stated = ("`context.keep_awake.min_charge`", "`context.resume.attempts`", "`awake.py`",
                  "`resume.py`", "`resume.py probe`", "closed lid",
                  f"{awake.GRACE_SECONDS:.0f} seconds", "15 seconds, then 1, 4, 16 and 60 minutes")
        missing = [one for one in stated if one not in flat]
        self.check("the rule states both settings, what performs them and the pauses they use",
                   missing == [], missing)


def hook_problems(loaded: dict[str, object]) -> list[str]:
    hooks = work.block(loaded.get("hooks"))
    found: list[tuple[str, str, str, dict[str, object]]] = []
    for name, groups in hooks.items():
        for group in work.items(groups):
            for one in work.items(work.block(group).get("hooks")):
                entry = work.block(one)
                words = [work.text(word) for word in work.items(entry.get("args"))]
                script = words[0].rsplit("/", 1)[-1] if words else ""
                if script in ("awake.py", "resume.py"):
                    found.append((name, script, work.text(work.block(group).get("matcher")), entry))
    problems = [f"{name} records no turn" for name in (
        "SessionStart", "UserPromptSubmit", "Stop", "StopFailure", "Notification", "PreToolUse",
        "PostToolUse") if not any(one[0] == name and one[1] == "awake.py" for one in found)]
    problems += [f"{name} runs {script} on {matcher or 'every tool'}"
                 for name, script, matcher, _entry in found
                 if name in ("PreToolUse", "PostToolUse")
                 and (not matcher or set(matcher.split("|")) & {"*", "Bash", "Read", "Edit"})]
    longest = sum(resume.PAUSES) * (1 + resume.JITTER)
    longest += (resume.MAX_ATTEMPTS - len(resume.PAUSES)) * resume.PAUSES[-1] * (1 + resume.JITTER)
    waits = [entry for name, script, _matcher, entry in found
             if script == "resume.py" and name == resume.EVENT]
    if len(waits) != 1:
        problems.append(f"{len(waits)} waits are registered")
    for entry in waits:
        if entry.get("asyncRewake") is not True:
            problems.append("the wait wakes nobody")
        if work.number(entry.get("timeout")) <= longest:
            problems.append(f"the wait is stopped before its {longest:.0f} s of pauses")
    return problems


def _ran(group: Callable[[Suite], None], base: Path) -> Suite:
    suite = Suite(Path(tempfile.mkdtemp(dir=base)))
    group(suite)
    return suite


def self_test() -> int:
    alone: Sequence[Callable[[Suite], None]] = (
        Suite.claimed, Suite.stated, Suite.no_tool, Suite.failures_read, Suite.questions,
        Suite.probes)
    groups: Sequence[Callable[[Suite], None]] = (
        Suite.state_file, Suite.settings_cache, Suite.helper, Suite.two_sessions, Suite.battery,
        Suite.waiting, Suite.off, Suite.resumes, Suite.launches, Suite.returned,
        Suite.cancels, Suite.not_woken, Suite.registration, Suite.rule)
    failures = 0
    with tempfile.TemporaryDirectory(prefix="keep-running-") as scratch:
        base = Path(scratch).resolve()
        with ThreadPoolExecutor(max_workers=4) as pool:
            running = [pool.submit(_ran, group, base) for group in groups]
            done = [one.result() for one in running]
        for suite in [*done, *(_ran(group, base) for group in alone)]:
            print("\n".join(suite.said))
            failures += suite.failures
    if failures:
        print(f"{failures} check(s) failed.")
        return 1
    print("All checks held.")
    return 0


if __name__ == "__main__":
    sys.exit(run_log.run(__file__, self_test))
