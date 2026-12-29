from __future__ import annotations

import contextlib
import fcntl
import http.server
import json
import os
import pty
import select
import shlex
import shutil
import signal
import socket
import struct
import sys
import tempfile
import termios
import threading
import time
from collections.abc import Callable
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _session_work as work  # noqa: E402

WAKES, SLEEPS, UNKNOWN = 0, 1, 2
EVENT = "StopFailure"
SCRIPT = "/resume.py"
KEY = "sk-ant-a-stand-in-key-000000000000000000000000"
TYPED = b"Say one word."
WOKEN = "A planted wake-up from resume.py probe."
SETTLE_SECONDS = 5.0
CUT_AFTER_SECONDS = 0.5
ASKED_AGAIN_SECONDS = 5.0


class StandIn:
    def __init__(self) -> None:
        self.asked: list[str] = []
        self.lock = threading.Lock()
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, format: str, *args: object) -> None:
                return

            def do_HEAD(self) -> None:
                self._json(b"")

            def do_GET(self) -> None:
                self._json(b"{}")

            def do_POST(self) -> None:
                size = int(self.headers.get("content-length") or 0)
                sent = self.rfile.read(size).decode("utf-8", "replace")
                body = work.payload_from(sent)
                if "count_tokens" in self.path:
                    self._json(b'{"input_tokens": 1}')
                elif not body.get("tools"):
                    self._stream(work.text(body.get("model")), "ok", whole=True)
                else:
                    with outer.lock:
                        first = not outer.asked
                        outer.asked.append(sent)
                    self._stream(work.text(body.get("model")), "Done.", whole=not first)

            def _json(self, body: bytes) -> None:
                self.send_response(200)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def _event(self, name: str, fields: dict[str, object]) -> None:
                body: dict[str, object] = {"type": name, **fields}
                said = f"event: {name}\ndata: {json.dumps(body)}\n\n".encode()
                self.wfile.write(b"%x\r\n%s\r\n" % (len(said), said))
                self.wfile.flush()

            def _stream(self, model: str, said: str, *, whole: bool) -> None:
                self.send_response(200)
                self.send_header("content-type", "text/event-stream")
                self.send_header("transfer-encoding", "chunked")
                self.end_headers()
                usage: dict[str, object] = {"input_tokens": 1, "output_tokens": 1}
                nothing: list[object] = []
                message: dict[str, object] = {
                    "id": f"msg_{time.time_ns()}", "type": "message", "role": "assistant",
                    "model": model, "content": nothing, "stop_reason": None,
                    "stop_sequence": None, "usage": usage}
                self._event("message_start", {"message": message})
                self._event("content_block_start", {
                    "index": 0, "content_block": {"type": "text", "text": ""}})
                self._event("content_block_delta", {
                    "index": 0, "delta": {"type": "text_delta", "text": said}})
                self._event("content_block_stop", {"index": 0})
                if not whole:
                    time.sleep(CUT_AFTER_SECONDS)
                    link: socket.socket = self.connection
                    link.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
                    self.close_connection = True
                    link.close()
                    return
                delta: dict[str, object] = {"stop_reason": "end_turn", "stop_sequence": None}
                self._event("message_delta", {"delta": delta, "usage": {"output_tokens": 1}})
                bare: dict[str, object] = {}
                self._event("message_stop", bare)
                self.wfile.write(b"0\r\n\r\n")

        class Server(http.server.ThreadingHTTPServer):
            daemon_threads = True

            def handle_error(self, request: object, client_address: object) -> None:
                return

        self.server = Server(("localhost", 0), Handler)
        self.address = f"http://localhost:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def woken(self) -> bool:
        with self.lock:
            return any(WOKEN in one for one in self.asked)


def registered(hooks: Path) -> dict[str, object] | None:
    try:
        loaded = work.payload_from(hooks.read_text(encoding="utf-8"))
    except OSError:
        return None
    for group in work.items(work.block(loaded.get("hooks")).get(EVENT)):
        for one in work.items(work.block(group).get("hooks")):
            entry = work.block(one)
            words = [work.text(word) for word in work.items(entry.get("args"))]
            if words and words[0].endswith(SCRIPT) and words[1:] == ["wait"]:
                return entry
    return None


def _write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _plant(base: Path, entry: dict[str, object]) -> tuple[Path, Path, Path]:
    project, settings, failed = base / "project", base / "config", base / "failed"
    said = f"cat >/dev/null; touch {shlex.quote(str(failed))}; echo {shlex.quote(WOKEN)} >&2"
    planted = {key: value for key, value in entry.items()
               if key in ("asyncRewake", "async", "timeout")}
    _write(project / ".claude" / "settings.json", {"hooks": {EVENT: [{"hooks": [
        {"type": "command", "command": f"{said}; exit 2", **planted}]}]}})
    _write(settings / ".claude.json", {
        "hasCompletedOnboarding": True, "theme": "dark",
        "customApiKeyResponses": {"approved": [KEY[-20:]], "rejected": []},
        "projects": {str(project): {"hasTrustDialogAccepted": True,
                                    "hasCompletedProjectOnboarding": True}}})
    return project, settings, failed


def _environment(settings: Path, address: str) -> dict[str, str]:
    kept = {key: value for key, value in os.environ.items()
            if not key.startswith(("CLAUDE", "ANTHROPIC", "AI_AGENT"))}
    return {**kept, "CLAUDE_CONFIG_DIR": str(settings), "ANTHROPIC_BASE_URL": address,
            "ANTHROPIC_API_KEY": KEY, "TERM": "xterm-256color", "DISABLE_AUTOUPDATER": "1",
            "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}


def _watch(program: str, project: Path, environment: dict[str, str], seconds: float,
           asked: Callable[[], bool], done: Callable[[], bool]) -> None:
    pid, terminal = pty.fork()
    if pid == 0:
        try:
            os.chdir(project)
            os.execve(program, [program], environment)
        finally:
            os._exit(127)
    began, typed = time.monotonic(), 0.0
    none: list[int] = []
    try:
        fcntl.ioctl(terminal, termios.TIOCSWINSZ, struct.pack("HHHH", 50, 160, 0, 0))
        while time.monotonic() - began < seconds and not done():
            if select.select([terminal], none, none, 0.2)[0]:
                try:
                    if not os.read(terminal, 65536):
                        return
                except OSError:
                    return
            at = time.monotonic()
            if not asked() and at - max(began + SETTLE_SECONDS - ASKED_AGAIN_SECONDS,
                                        typed) >= ASKED_AGAIN_SECONDS:
                os.write(terminal, b"\x15" + TYPED)
                time.sleep(0.5)
                os.write(terminal, b"\r")
                typed = time.monotonic()
    finally:
        _end(pid, terminal)


def _end(pid: int, terminal: int) -> None:
    os.close(terminal)
    for sent in (signal.SIGTERM, signal.SIGKILL):
        with contextlib.suppress(ProcessLookupError):
            os.kill(pid, sent)
        for _ in range(20):
            with contextlib.suppress(ChildProcessError):
                if os.waitpid(pid, os.WNOHANG)[0] == 0:
                    time.sleep(0.1)
                    continue
            return


def probe(program: str, hooks: Path, seconds: float) -> tuple[str, int]:
    found = shutil.which(program)
    if found is None:
        return f"could not be determined: `{program}` was not found", UNKNOWN
    entry = registered(hooks)
    if entry is None:
        return f"could not be determined: {hooks} registers no `resume.py wait` on {EVENT}", UNKNOWN
    with tempfile.TemporaryDirectory(prefix="wake-probe-") as scratch:
        project, settings, failed = _plant(Path(scratch).resolve(), entry)
        stand_in = StandIn()
        try:
            _watch(found, project, _environment(settings, stand_in.address), seconds,
                   lambda: bool(stand_in.asked), stand_in.woken)
            asked, woken = bool(stand_in.asked), stand_in.woken()
        finally:
            stand_in.close()
        ran = failed.exists()
    if woken:
        return "woke: the session went on by itself after a lost connection", WAKES
    if not asked:
        return "could not be determined: the program sent no request to the stand-in", UNKNOWN
    if not ran:
        return (f"could not be determined: the response was cut off and no {EVENT} hook ran",
                UNKNOWN)
    return (f"did not wake: the {EVENT} hook ended with exit code 2 and no turn followed within "
            f"{seconds:g} s, so an interrupted turn waits for a typed message", SLEEPS)
