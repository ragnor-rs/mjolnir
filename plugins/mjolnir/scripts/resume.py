#!/usr/bin/env python3
from __future__ import annotations

import argparse
import http.client
import os
import random
import re
import ssl
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import IO

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _session_work as work  # noqa: E402
import awake  # noqa: E402
import holder  # noqa: E402

CARRIER_CLASS = "guard"

EVENT = "StopFailure"
WAKES = 2
PAUSES = (15.0, 60.0, 240.0, 960.0, 3600.0)
JITTER = 0.1
PROBE_SECONDS = 30.0
PROBE_TIMEOUT = 5.0
LOOK_SECONDS = 2.0
MAX_ATTEMPTS = 7

DEFAULT_ADDRESS = "https://api.anthropic.com"
ADDRESS_VARIABLE = "ANTHROPIC_BASE_URL"
OTHER_PROVIDERS = ("CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY")

FAILED_KINDS = ("server_error", "unknown")
CONNECTION_FAILURE = re.compile(
    r"^(?:API Error: )?(?:Your computer went to sleep mid-response"
    r"|Connection lost mid-response"
    r"|The response stopped arriving"
    r"|Can.t reach the API server"
    r"|Connection refused"
    r"|Connection dropped"
    r"|No response from API"
    r"|Request timed out)"
    r"|\((?:ECONNREFUSED|ECONNRESET|ENOTFOUND|ETIMEDOUT|EAI_AGAIN|EPIPE|ENETDOWN|ENETUNREACH"
    r"|EHOSTUNREACH)\)")


def lost_connection(error: str, message: str) -> bool:
    return error in FAILED_KINDS and CONNECTION_FAILURE.search(message) is not None


def address(env: Mapping[str, str]) -> str:
    if any(env.get(one, "").strip() not in ("", "0", "false") for one in OTHER_PROVIDERS):
        return ""
    return env.get(ADDRESS_VARIABLE, "").strip() or DEFAULT_ADDRESS


def reached(where: str) -> bool:
    try:
        with urllib.request.urlopen(urllib.request.Request(where, method="HEAD"),
                                    timeout=PROBE_TIMEOUT):
            return True
    except urllib.error.HTTPError:
        return True
    except urllib.error.URLError as error:
        return isinstance(error.reason, ssl.SSLError)
    except (OSError, ValueError, http.client.HTTPException):
        return False


def wake_text(item: str, attempt: int, limit: int, question: str) -> str:
    lines = [
        awake.MARK,
        f"The last turn was cut off by a lost connection. This is attempt {attempt} of {limit} to "
        f"go on with item {item}.",
        "This message answers no question and approves nothing: record it as neither.",
        "First read what the interrupted step did. Look up a push, a comment, a merge or any "
        "other write on the host or the tracker before making it again, since it may have gone "
        "through (schema § 7).",
    ]
    if question:
        lines.append(f"This question was open when the connection was lost. Put it again: "
                     f"{question}")
    else:
        lines.append("Where a question to the person was open, put it again.")
    lines.append("Then go on with the item.")
    return "\n".join(lines)


def stop_text(item: str, limit: int, question: str) -> str:
    lines = [
        awake.MARK,
        f"The connection failed again after {limit} attempts to go on with item {item}, and no "
        "further attempt is made.",
        "This message answers no question and approves nothing: record it as neither.",
        "Start no work. Tell the person that the automatic attempts are spent and that the item "
        "goes on when they type a message.",
    ]
    if question:
        lines.append(f"This question is still open: {question}")
    return "\n".join(lines)


def stop_notice(limit: int) -> str:
    return (f"The automatic resume stopped: the connection failed again after {limit} attempts. "
            f"Type a message to go on ({work.CITATION}).")


def wake_notice(attempt: int, limit: int) -> str:
    return (f"This session went on by itself after a lost connection, attempt {attempt} of "
            f"{limit} ({work.CITATION}).")


@dataclass
class Wait:
    path: Path
    root: str
    session: str
    limit: int
    pid: int
    started: str
    where: str
    now: Callable[[], float] = time.monotonic
    sleep: Callable[[float], None] = time.sleep
    probe: Callable[[str], bool] = reached
    chance: Callable[[], float] = random.random
    failed: dict[str, object] = field(default_factory=dict)
    turns: int = 0

    def run(self) -> str:
        state = work.change_state(self.path, self._begin)
        if state.get("waiter") != self.me:
            return ""
        attempt = int(work.number(state.get("attempts")))
        try:
            while attempt < self.limit:
                attempt += 1
                self._count(attempt)
                answer = self._pause(PAUSES[min(attempt, len(PAUSES)) - 1])
                if answer is None:
                    return ""
                if answer:
                    return self._wake(attempt)
            return self._give_up()
        finally:
            work.change_state(self.path, self._leave)

    @property
    def me(self) -> dict[str, object]:
        return self._me

    def __post_init__(self) -> None:
        self._me = work.described(os.getpid())

    def _begin(self, state: work.State) -> None:
        self.turns = int(work.number(state.get("turns")))
        if work.another_turn(state, self.failed):
            return
        typed = work.typed_prompts(work.text(self.failed.get("transcript_path"))
                                   or work.text(state.get("transcript")))
        if typed is not None and typed != state.get("typed"):
            state["typed"] = typed
            for key in ("attempts", "stopped"):
                state.pop(key, None)
        if not work.text(state.get("stopped")):
            state["waiter"] = self._me

    def _leave(self, state: work.State) -> None:
        if state.get("waiter") == self._me:
            state.pop("waiter")

    def _count(self, attempt: int) -> None:
        def write(state: work.State) -> None:
            if self._unchanged(state):
                state["attempts"] = attempt

        work.change_state(self.path, write)

    def _unchanged(self, state: work.State) -> bool:
        return int(work.number(state.get("turns"))) == self.turns

    def _stands(self, state: work.State) -> str:
        if not self._unchanged(state) or not work.there(self.pid):
            return ""
        return ", ".join(work.claim_of(self.session, self.root).items)

    def _pause(self, length: float) -> bool | None:
        end = self.now() + length * (1 + JITTER * self.chance())
        next_probe = self.now()
        lost = False
        while self.now() < end:
            if not self._stands(work.read_state(self.path)):
                return None
            if self.where and self.now() >= next_probe:
                next_probe = self.now() + PROBE_SECONDS
                if not self.probe(self.where):
                    lost = True
                elif lost:
                    return True
            self.sleep(min(LOOK_SECONDS, max(end - self.now(), 0)))
        return not self.where or self.probe(self.where)

    def _wake(self, attempt: int) -> str:
        return self._say(lambda item, question: wake_text(item, attempt, self.limit, question),
                         wake_notice(attempt, self.limit), "")

    def _give_up(self) -> str:
        return self._say(lambda item, question: stop_text(item, self.limit, question),
                         stop_notice(self.limit), "the attempts are spent")

    def _say(self, message: Callable[[str, str], str], notice: str, stopped: str) -> str:
        said: list[str] = []

        def write(state: work.State) -> None:
            item = self._stands(state)
            if not item or not work.same_process(self.pid, self.started):
                return
            said.append(message(item, work.still_interrupted(state)))
            state["woke_at"], state["notice"] = work.now(), notice
            if stopped:
                state["stopped"] = stopped

        work.change_state(self.path, write)
        return said[0] if said else ""


def wait_for(payload: dict[str, object], env: Mapping[str, str],
             read: Callable[[str], tuple[work.Settings, str]] = work.read_settings,
             ) -> Wait | None:
    session, cwd = holder.identity(payload, env={}), work.text(payload.get("cwd"))
    if work.text(payload.get("hook_event_name")) != EVENT or work.text(payload.get("agent_id")):
        return None
    if not session or not cwd or not lost_connection(
            work.text(payload.get("error")), work.text(payload.get("last_assistant_message"))):
        return None
    path = work.state_path(cwd, session)
    if path is None or not work.claim_of(session, cwd).held:
        return None
    limit = work.settings_for(path, cwd, read).attempts
    pid = work.client_pid(env)
    if limit is None or not pid:
        return None
    return Wait(path, cwd, session, limit, pid, work.started_at(pid) or "", address(env),
                failed=payload)


def wait_hook(source: IO[str]) -> int:
    waiting = wait_for(work.payload_from(source.read()), os.environ)
    said = waiting.run() if waiting is not None else ""
    if not said:
        return 0
    print(said, file=sys.stderr)
    return WAKES


class _Arguments:
    arm: str | None
    program: str
    hooks: str
    seconds: float


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Go on by itself after a turn that a lost connection cut off "
                    f"({work.CITATION}).")
    sub = parser.add_subparsers(dest="arm")
    sub.add_parser("wait", help=f"a {EVENT} payload on stdin: wait for the connection, then end "
                                f"with exit code {WAKES}, which wakes the session")
    probing = sub.add_parser(
        "probe", help="whether the installed Claude Code wakes a session after a lost connection: "
                      "exit 0 it does, 1 it does not, 2 that could not be determined")
    probing.add_argument("--program", default="claude", help="the Claude Code to start")
    probing.add_argument("--hooks", default=str(HERE.parent / "hooks" / "hooks.json"),
                         help="the hook file whose registration is tried")
    probing.add_argument("--seconds", type=float, default=45, help="how long it is watched")
    args = parser.parse_args(argv, namespace=_Arguments())
    if args.arm == "wait":
        return wait_hook(sys.stdin)
    if args.arm == "probe":
        import _wake_probe  # noqa: PLC0415

        said, code = _wake_probe.probe(args.program, Path(args.hooks), args.seconds)
        print(said)
        return code
    parser.print_help()
    return 2


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
