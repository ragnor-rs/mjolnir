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
QUESTION_TOOL = "AskUserQuestion"
NONE_RUNS, SOME_RUN, UNREAD_RUNS = "none", "some", "unread"
MACOS_TOOL, LINUX_TOOL = "caffeinate", "systemd-inhibit"
POWER_SUPPLIES = Path("/sys/class/power_supply")

RETURNS = ("SessionStart", "UserPromptSubmit")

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
    if sys.platform == "darwin":
        keeping = find(MACOS_TOOL)
        return [keeping, "-i", "-w", str(pid)] if keeping else None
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
    running: bool = True
    pending: bool = False
    answered: set[str] = field(default_factory=set)

    def look(self, state: work.State) -> Transcript:
        path = work.text(state.get("transcript"))
        if path != self.stamp[0] or self.clock() - self.read_at >= TRANSCRIPT_SECONDS:
            self._read(path, work.whole(state.get("transcript_from")) or 0)
        return self

    def _read(self, path: str, begin: int) -> None:
        self.read_at = self.clock()
        try:
            found = os.stat(path)
            stamp = (path, found.st_mtime_ns, found.st_size)
            if stamp == self.stamp:
                return
            with open(path, encoding="utf-8", errors="replace") as handle:
                handle.seek(begin)
                lines = handle.readlines()
        except OSError:
            self.stamp, self.running = (path, 0, 0), True
            self.pending, self.answered = False, set()
            return
        import entering  # noqa: PLC0415

        self.stamp = stamp
        self.running = (any(one.running for one in entering.dispatches(lines))
                        or bool(entering.background_commands(lines)))
        pending, self.answered = entering.calls(lines)
        self.pending = bool(pending)


def waits_for_person(state: work.State, lease: float, now: float,
                     look: Callable[[work.State], Transcript]) -> bool:
    if work.runs(state.get("waiter")):
        return False
    since = work.number(state.get("waiting_since"))
    asked = state.get("question_open") is True
    if not asked and (state.get("turn") != work.ENDED or lease > since):
        return False
    if now - since <= GRACE_SECONDS:
        return False
    read = look(state)
    if asked:
        return not read.running and work.text(state.get("question_id")) not in read.answered
    return not read.pending and (state.get("background") == NONE_RUNS or not read.running)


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
        path = work.state_path(self.root, self.session)
        state = self._state(path)
        if path is not None and state is not None and not self._stated(path, state):
            return Decision(False, f"`{work.MIN_CHARGE}` is no longer stated", over=True)
        if self._low():
            return Decision(False, f"the battery is below {self.min_charge} %")
        if state is None:
            return Decision(True, "the state of the turn could not be read")
        if waits_for_person(state, claim.lease, self.now(), self.transcript.look):
            return Decision(False, "the session waits for the person")
        return Decision(True, "an issue is in progress")

    def _state(self, path: Path | None) -> work.State | None:
        try:
            return work.read_state(path) if path is not None else {}
        except work.StateUnread:
            return None

    def _stated(self, path: Path, state: work.State) -> bool:
        cwd = work.text(work.block(state.get("settings")).get("cwd"))
        if not cwd or not os.path.isdir(cwd):
            return True
        stated = work.settings_for(path, cwd).min_charge
        self.min_charge = self.min_charge if stated is None else stated
        return stated is not None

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
        return NO_TOOL if work.said_once(path, NO_TOOL) else ""
    follows = work.client_pid() if pid is None else pid
    began = work.started_at(follows) if follows else ""
    if not began:
        return NO_PROCESS if work.said_once(path, NO_PROCESS) else ""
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


def _questions(payload: dict[str, object]) -> list[str]:
    asked = work.items(work.block(payload.get("tool_input")).get("questions"))
    return [work.text(work.block(one).get("question")) for one in asked]


def _answered(payload: dict[str, object]) -> list[str]:
    result = work.block(payload.get("tool_response"))
    if result.get("afkTimeoutMs") is not None:
        return []
    given, noted = work.block(result.get("answers")), work.block(result.get("annotations"))
    return [one for one in _questions(payload)
            if not work.block(noted.get(one)).get("unanswered")
            and (work.text(given.get(one)) or work.text(result.get("response")))]


def _interrupt(state: work.State, questions: list[object]) -> None:
    kept = work.items(state.get("interrupted")) if work.still_interrupted(state) else []
    both = [*kept, *(one for one in questions if one not in kept)]
    state["interrupted"] = both
    state["interrupted_question"] = " / ".join(map(work.text, both)) or "a question"
    state["interrupted_typed"] = work.typed_prompts(work.text(state.get("transcript")))


def _settle(state: work.State, answered: list[str]) -> None:
    left = [one for one in work.items(state.get("interrupted")) if one not in answered]
    if left:
        state["interrupted"] = left
        state["interrupted_question"] = " / ".join(map(work.text, left))
    elif answered:
        for key in ("interrupted", "interrupted_question", "interrupted_typed"):
            state.pop(key, None)


def _background(payload: dict[str, object]) -> str:
    if "background_tasks" not in payload:
        return UNREAD_RUNS
    return SOME_RUN if work.items(payload.get("background_tasks")) else NONE_RUNS


def _opened(state: work.State, now: float) -> None:
    with contextlib.suppress(OSError):
        state["transcript_from"] = os.stat(work.text(state.get("transcript"))).st_size
    state["turn"], state["waiting_since"] = work.ENDED, now
    state["background"], state["question_open"] = NONE_RUNS, False


def not_woken(version: str) -> str:
    return (f"Claude Code{f' {version}' if version else ''} did not wake this session after a "
            "lost connection, so an interrupted turn waits here for a typed message. "
            f"`resume.py probe` shows whether this version can ({work.CITATION}).")


def record_event(state: work.State, payload: dict[str, object], now: float) -> list[str]:
    event = work.text(payload.get("hook_event_name"))
    tool = work.text(payload.get("tool_name"))
    if work.text(payload.get("transcript_path")):
        state["transcript"] = work.text(payload.get("transcript_path"))
    if state.get("interrupted_question") and "interrupted_typed" not in state:
        state["interrupted_typed"] = work.typed_prompts(work.text(state.get("transcript")))
    if event == "SessionStart":
        if work.text(payload.get("source")) != "compact":
            _opened(state, now)
    elif event == "UserPromptSubmit":
        return _prompted(state, payload)
    elif event in ("Stop", "StopFailure"):
        _turn_over(state, payload, now)
    elif event == "Notification":
        if state.get("turn") != work.ENDED and state.get("background") != SOME_RUN:
            state["turn"], state["waiting_since"] = work.ENDED, now
            state["background"] = UNREAD_RUNS
    elif event == "PreToolUse" and tool == QUESTION_TOOL:
        state["question_open"], state["waiting_since"] = True, now
        state["questions"] = _questions(payload)
        state["question_id"] = work.text(payload.get("tool_use_id"))
    elif event == "PostToolUse" and tool == QUESTION_TOOL:
        state["question_open"], state["turn"] = False, work.WORKING
        _settle(state, _answered(payload))
    return []


def _prompted(state: work.State, payload: dict[str, object]) -> list[str]:
    said: list[str] = []
    prompt = work.text(payload.get("prompt"))
    if state.pop("woke_at", None) is not None and MARK not in prompt:
        state.pop("notice", None)
        if not prompt.lstrip().startswith("<"):
            said.append(not_woken(os.environ.get("CLAUDE_CODE_VERSION", "")))
    notice = work.text(state.pop("notice", None))
    if notice:
        said.append(notice)
    state["turns"] = int(work.number(state.get("turns"))) + 1
    state["prompt"] = work.text(payload.get("prompt_id"))
    state["turn"], state["question_open"] = work.WORKING, False
    state.pop("background", None)
    return said


def _turn_over(state: work.State, payload: dict[str, object], now: float) -> None:
    if work.another_turn(state, payload):
        return
    if work.text(payload.get("hook_event_name")) == "Stop":
        for key in ("attempts", "stopped"):
            state.pop(key, None)
    elif state.get("question_open") is True:
        if work.text(state.get("question_id")) not in Transcript().look(state).answered:
            _interrupt(state, work.items(state.get("questions")))
    state["background"] = _background(payload)
    state["turn"] = work.WORKING if state["background"] == SOME_RUN else work.ENDED
    state["waiting_since"], state["question_open"] = now, False


def note(payload: dict[str, object], *, pid: int | None = None,
         read: Callable[[str], tuple[work.Settings, str]] = work.read_settings,
         command: Callable[[int], list[str] | None] = hold_command,
         begin: Callable[[Sequence[str]], int] = launch) -> list[str]:
    session, cwd = holder.identity(payload, env={}), work.text(payload.get("cwd"))
    if not session or not cwd or work.text(payload.get("agent_id")):
        return []
    path = work.state_path(cwd, session)
    if path is None:
        return []
    said: list[str] = []
    claim = work.claim_of(session, cwd)
    if claim.ended and work.text(payload.get("hook_event_name")) in RETURNS:
        holder.refresh(session, cwd)
        claim = work.claim_of(session, cwd)
    idle = not claim.held or work.settings_for(path, cwd, read).off
    if idle and not work.interrupted_question(session, cwd):
        return said
    work.change_state(path, lambda state: said.extend(record_event(state, payload, work.now())),
                      afresh=True)
    if idle:
        return said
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
