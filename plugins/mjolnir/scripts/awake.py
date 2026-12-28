#!/usr/bin/env python3
from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import IO

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _session_work as work  # noqa: E402
import holder  # noqa: E402

CARRIER_CLASS = "guard"

MARK = "Automatic message from Mjolnir, not typed by a person."
NOTIFICATION = "<task-notification>"
QUESTION_TOOL = "AskUserQuestion"
MACOS_TOOL, LINUX_TOOL = "caffeinate", "systemd-inhibit"
POWER_SUPPLIES = Path("/sys/class/power_supply")

TICK_SECONDS = 15.0
CHARGE_SECONDS = 60.0
TRANSCRIPT_SECONDS = 60.0
GRACE_SECONDS = 60.0
UNREAD_TICKS = 4
READ_SECONDS = 5

NO_TOOL = (f"Nothing keeps this computer awake: neither `{MACOS_TOOL}` nor `{LINUX_TOOL}` is "
           f"installed. The session goes on, and a sleep can interrupt it ({work.CITATION}).")
NO_PROCESS = (f"Nothing keeps this computer awake yet: `{work.PID_VARIABLE}` does not name the "
              f"Claude Code process to follow ({work.CITATION}).")


@dataclass(frozen=True)
class Charge:
    on_battery: bool
    percent: int | None


def read_macos_charge(printed: str) -> Charge | None:
    source = re.search(r"drawing from '([^']+)'", printed)
    if source is None:
        return None
    level = re.search(r"(\d+)%", printed)
    drawn: str = source.group(1)
    percent: str = level.group(1) if level else ""
    return Charge(drawn == "Battery Power", int(percent) if percent else None)


def read_linux_charge(folder: Path) -> Charge | None:
    levels: list[int] = []
    discharging = False
    try:
        for one in sorted(folder.iterdir()):
            if (one / "type").read_text(encoding="utf-8").strip() != "Battery":
                continue
            scope = one / "scope"
            if scope.exists() and scope.read_text(encoding="utf-8").strip() == "Device":
                continue
            levels.append(int((one / "capacity").read_text(encoding="utf-8")))
            discharging |= (one / "status").read_text(encoding="utf-8").strip() == "Discharging"
    except (OSError, ValueError):
        return None
    return Charge(discharging, min(levels) if levels else None)


def read_charge() -> Charge | None:
    if sys.platform != "darwin":
        return read_linux_charge(POWER_SUPPLIES)
    try:
        ran = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True,
                             timeout=READ_SECONDS, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return read_macos_charge(ran.stdout)


def hold_command(pid: int, find: Callable[[str], str | None] = shutil.which) -> list[str] | None:
    keeping = find(MACOS_TOOL)
    if keeping:
        return [keeping, "-i", "-w", str(pid)]
    inhibiting = find(LINUX_TOOL)
    if inhibiting:
        return [inhibiting, "--what=idle", "--mode=block", "--who=Mjolnir",
                "--why=A session has an issue in progress", sys.executable,
                str(Path(__file__).resolve()), "until-gone", "--pid", str(pid)]
    return None


@dataclass
class Transcript:
    clock: Callable[[], float] = time.monotonic
    read_at: float = -TRANSCRIPT_SECONDS
    stamp: tuple[str, int, int] = ("", 0, 0)
    answer: bool = True

    def busy(self, path: str) -> bool:
        if path == self.stamp[0] and self.clock() - self.read_at < TRANSCRIPT_SECONDS:
            return self.answer
        self.read_at = self.clock()
        try:
            found = os.stat(path)
            stamp = (path, found.st_mtime_ns, found.st_size)
            if stamp == self.stamp:
                return self.answer
            with open(path, encoding="utf-8", errors="replace") as handle:
                lines = handle.readlines()
        except OSError:
            self.stamp, self.answer = (path, 0, 0), True
            return True
        import entering  # noqa: PLC0415

        self.stamp = stamp
        self.answer = (any(one.running for one in entering.dispatches(lines))
                       or bool(entering.background_commands(lines)))
        return self.answer


def waits_for_person(state: work.State, lease: float, now: float,
                     busy: Callable[[], bool]) -> bool:
    if work.runs(state.get("waiter")):
        return False
    since = work.number(state.get("waiting_since"))
    if state.get("question_open") is not True:
        if state.get("turn") != work.ENDED or lease > since:
            return False
    return now - since > GRACE_SECONDS and not busy()


@dataclass(frozen=True)
class Decision:
    hold: bool
    why: str
    over: bool = False


@dataclass
class Helper:
    root: str
    session: str
    pid: int
    started: str
    min_charge: int
    tick: float = TICK_SECONDS
    now: Callable[[], float] = work.now
    clock: Callable[[], float] = time.monotonic
    sleep: Callable[[float], None] = time.sleep
    charge_of: Callable[[], Charge | None] = read_charge
    command: Callable[[int], list[str] | None] = hold_command
    transcript: Transcript = field(default_factory=Transcript)
    child: subprocess.Popen[bytes] | None = None
    holding: bool = True
    unread_ticks: int = 0
    charge: Charge | None = None
    charge_at: float | None = None
    own: str = ""

    def decide(self) -> Decision:
        if not work.same_process(self.pid, self.started):
            return Decision(False, "Claude Code has ended", over=True)
        claim = work.claim_of(self.session, self.root)
        if not claim.held:
            self.unread_ticks = self.unread_ticks + 1 if claim.unread else UNREAD_TICKS
            if self.unread_ticks >= UNREAD_TICKS:
                return Decision(False, "the session holds no issue", over=True)
            return Decision(self.holding, "the claim could not be read")
        self.unread_ticks = 0
        if self._low():
            return Decision(False, f"the battery is below {self.min_charge} %")
        path = work.state_path(self.root, self.session)
        try:
            state = work.read_state(path) if path is not None else {}
        except work.StateUnread:
            return Decision(True, "the state of the turn could not be read")
        if waits_for_person(state, claim.lease, self.now(),
                            lambda: self.transcript.busy(work.text(state.get("transcript")))):
            return Decision(False, "the session waits for the person")
        return Decision(True, "an issue is in progress")

    def _low(self) -> bool:
        at = self.clock()
        if self.charge_at is None or at - self.charge_at >= CHARGE_SECONDS:
            self.charge_at = at
            read = self.charge_of()
            self.charge = read if read is not None else self.charge
        found = self.charge
        return (found is not None and found.on_battery and found.percent is not None
                and found.percent < self.min_charge)

    def _said(self) -> str:
        if self.charge is None:
            return "unread"
        level = "unread" if self.charge.percent is None else f"{self.charge.percent} %"
        return f"{level}, {'on battery' if self.charge.on_battery else 'on mains'}"

    def follow(self, decision: Decision) -> None:
        self.holding = decision.hold
        if not decision.hold:
            self.drop()
        elif self.child is None or self.child.poll() is not None:
            command = self.command(os.getpid())
            if command is not None:
                self.child = subprocess.Popen(command, cwd="/", stdin=subprocess.DEVNULL,
                                              stdout=subprocess.DEVNULL,
                                              stderr=subprocess.DEVNULL)
        self._keep(decision)

    def drop(self) -> None:
        if self.child is None:
            return
        if self.child.poll() is None:
            self.child.terminate()
            try:
                self.child.wait(READ_SECONDS)
            except subprocess.TimeoutExpired:
                self.child.kill()
                self.child.wait()
        self.child = None

    def _keep(self, decision: Decision) -> None:
        path = work.state_path(self.root, self.session)
        if path is None:
            return
        held = self.child is not None and self.child.poll() is None
        said: work.State = {"held": held, "why": decision.why, "charge": self._said()}

        def write(state: work.State) -> None:
            state["hold"] = said
            if decision.over:
                state.pop("helper", None)
            else:
                state["helper"] = {"pid": os.getpid(), "started": self.own}

        with contextlib.suppress(work.StateUnread, OSError):
            work.change_state(path, write)

    def run(self) -> None:
        self.own = work.started_at(os.getpid()) or ""
        try:
            while True:
                decision = self.decide()
                self.follow(decision)
                if decision.over:
                    return
                self.sleep(self.tick)
        finally:
            self.drop()


def _stopped(_number: int, _frame: object) -> None:
    raise SystemExit(0)


def hold(helper: Helper) -> int:
    path = work.state_path(helper.root, helper.session)
    if path is None:
        return 1
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(f"{path}.helper", "a", encoding="utf-8") as mine:
        try:
            fcntl.flock(mine.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return 0
        work.sweep(path.parent, work.now())
        signal.signal(signal.SIGTERM, _stopped)
        helper.run()
    return 0


def until_gone(pid: int, tick: float = TICK_SECONDS) -> int:
    started = work.started_at(pid) or ""
    while work.same_process(pid, started):
        time.sleep(tick)
    return 0


def _root_of(cwd: str) -> str:
    kept = holder.sessions_path(cwd, "any")
    return str(kept.parent.parent.parent.parent) if kept is not None else cwd


def launch(command: Sequence[str]) -> int:
    return subprocess.Popen(command, cwd="/", start_new_session=True, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).pid


def start(session: str, cwd: str, *, pid: int | None = None,
          read: Callable[[str], tuple[work.Settings, str]] = work.read_settings,
          command: Callable[[int], list[str] | None] = hold_command,
          begin: Callable[[Sequence[str]], int] = launch) -> str:
    path = work.state_path(cwd, session) if session else None
    if path is None or not work.claim_of(session, cwd).held:
        return ""
    settings = work.settings_for(path, cwd, read)
    if settings.min_charge is None:
        return ""
    if work.runs(work.read_state(path).get("helper")):
        return ""
    if command(1) is None:
        return NO_TOOL if work.said_once(session, NO_TOOL) else ""
    follows = work.client_pid() if pid is None else pid
    began = work.started_at(follows) if follows else ""
    if not began:
        return NO_PROCESS if work.said_once(session, NO_PROCESS) else ""
    made = begin([sys.executable, str(Path(__file__).resolve()), "hold", "--root", _root_of(cwd),
                  "--session", session, "--pid", str(follows), "--started", began,
                  "--min-charge", str(settings.min_charge)])
    kept = work.described(made)

    def write(state: work.State) -> None:
        state["helper"] = kept

    work.change_state(path, write, afresh=True)
    return ""


def start_for_claim(session: str, cwd: str) -> str:
    try:
        return start(session, cwd)
    except Exception as error:  # noqa: BLE001
        return (f"Nothing keeps this computer awake: {type(error).__name__}: {error} "
                f"({work.CITATION}).")


def _question(payload: dict[str, object]) -> str:
    asked = work.items(work.block(payload.get("tool_input")).get("questions"))
    return " / ".join(work.text(work.block(one).get("question")) for one in asked)


def not_woken(version: str) -> str:
    return (f"Claude Code{f' {version}' if version else ''} did not wake this session after a "
            "lost connection, so an interrupted turn waits here for a typed message. "
            f"`resume.py probe` shows whether this version can ({work.CITATION}).")


def record_event(state: work.State, payload: dict[str, object], now: float) -> list[str]:
    event = work.text(payload.get("hook_event_name"))
    tool = work.text(payload.get("tool_name"))
    said: list[str] = []
    if work.text(payload.get("transcript_path")):
        state["transcript"] = work.text(payload.get("transcript_path"))
    if event == "UserPromptSubmit":
        prompt = work.text(payload.get("prompt"))
        automatic = prompt.lstrip().startswith(NOTIFICATION)
        if state.pop("woke_at", None) is not None and MARK not in prompt:
            state.pop("notice", None)
            if not automatic:
                said.append(not_woken(os.environ.get("CLAUDE_CODE_VERSION", "")))
        notice = work.text(state.pop("notice", None))
        if notice:
            said.append(notice)
        state["turns"] = int(work.number(state.get("turns"))) + 1
        state["turn"] = work.WORKING
        state["question_open"] = False
        if not automatic:
            for key in ("attempts", "stopped", "interrupted_question", "question"):
                state.pop(key, None)
    elif event == "Stop":
        running = bool(work.items(payload.get("background_tasks")))
        state["turn"] = work.WORKING if running else work.ENDED
        state["waiting_since"] = now
        for key in ("attempts", "stopped"):
            state.pop(key, None)
    elif event == "StopFailure":
        state["turn"], state["waiting_since"] = work.ENDED, now
        if state.get("question_open") is True:
            state["interrupted_question"] = work.text(state.get("question")) or "a question"
            state["question_open"] = False
    elif event == "Notification":
        if state.get("turn") != work.ENDED:
            state["turn"], state["waiting_since"] = work.ENDED, now
    elif event == "PreToolUse" and tool == QUESTION_TOOL:
        state["question_open"], state["waiting_since"] = True, now
        state["question"] = _question(payload)
    elif event == "PostToolUse" and tool == QUESTION_TOOL:
        state["question_open"], state["turn"] = False, work.WORKING
        for key in ("question", "interrupted_question"):
            state.pop(key, None)
    return said


def note(payload: dict[str, object], *, pid: int | None = None,
         read: Callable[[str], tuple[work.Settings, str]] = work.read_settings,
         command: Callable[[int], list[str] | None] = hold_command,
         begin: Callable[[Sequence[str]], int] = launch) -> list[str]:
    session, cwd = holder.identity(payload, env={}), work.text(payload.get("cwd"))
    if not session or not cwd or work.text(payload.get("agent_id")):
        return []
    path = work.state_path(cwd, session)
    if path is None or not work.claim_of(session, cwd).held:
        return []
    if work.settings_for(path, cwd, read).off:
        return []
    said: list[str] = []
    work.change_state(path, lambda state: said.extend(record_event(state, payload, work.now())),
                      afresh=True)
    started = start(session, cwd, pid=pid, read=read, command=command, begin=begin)
    return [*said, started] if started else said


def note_hook(source: IO[str]) -> int:
    try:
        said = note(work.payload_from(source.read()))
    except Exception as error:  # noqa: BLE001
        said = [f"Whether this session is kept awake could not be recorded: "
                f"{type(error).__name__}: {error} ({work.CITATION})."]
    if said:
        answer = {"systemMessage": "\n".join(said)}
        print(json.dumps(answer))
    return 0


def status(session: str, cwd: str) -> tuple[str, int]:
    path = work.state_path(cwd, session) if session else None
    if path is None:
        return "not held: this shell names no session, or stands in no repository", 1
    try:
        state = work.read_state(path)
    except work.StateUnread as error:
        return f"unread: {error}", 2
    kept = work.block(state.get("hold"))
    why = work.text(kept.get("why")) or "nothing was started for this session"
    charge = work.text(kept.get("charge")) or "unread"
    if not work.runs(state.get("helper")):
        ended = f"; last: {why}" if kept else ""
        return f"not held: no helper runs{ended}. Charge: {charge}", 1
    held = kept.get("held") is True
    return f"{'held' if held else 'not held'}: {why}. Charge: {charge}", 0 if held else 1


class _Arguments:
    arm: str | None
    root: str
    session: str
    pid: int
    started: str
    min_charge: int
    tick: float
    cwd: str


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Keep the computer from going to sleep on its own while a session holds an "
                    f"issue ({work.CITATION}).")
    sub = parser.add_subparsers(dest="arm")
    sub.add_parser("note", help="a hook payload on stdin: record the turn's state, and start the "
                                "helper where the session holds an issue and none runs")
    showing = sub.add_parser("status", help="whether this session keeps the computer awake")
    showing.add_argument("--session", default="", help="this shell's session where omitted")
    showing.add_argument("--cwd", default=".", help="a directory of the repository")
    keeping = sub.add_parser("hold", help="the helper itself, started by `note` and by a claim")
    keeping.add_argument("--root", required=True)
    keeping.add_argument("--session", required=True)
    keeping.add_argument("--pid", type=int, required=True)
    keeping.add_argument("--started", required=True)
    keeping.add_argument("--min-charge", type=int, required=True)
    keeping.add_argument("--tick", type=float, default=TICK_SECONDS)
    waiting = sub.add_parser("until-gone", help="end when a process has ended")
    waiting.add_argument("--pid", type=int, required=True)
    args = parser.parse_args(argv, namespace=_Arguments())
    if args.arm == "note":
        return note_hook(sys.stdin)
    if args.arm == "status":
        said, code = status(args.session or holder.identity(), args.cwd)
        print(said)
        return code
    if args.arm == "hold":
        return hold(Helper(args.root, args.session, args.pid, args.started, args.min_charge,
                           args.tick))
    if args.arm == "until-gone":
        return until_gone(args.pid)
    parser.print_help()
    return 2


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
