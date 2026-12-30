#!/usr/bin/env python3
from __future__ import annotations

import contextlib
import dataclasses
import io
import json
import os
import re
import subprocess
import sys
import time
import uuid
from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import Protocol

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _base_conflict as conflict  # noqa: E402
import _command_words as words_of  # noqa: E402
import _exclusive as exclusive  # noqa: E402
import _git_refs as git_refs  # noqa: E402
import config as reader  # noqa: E402
import entering  # noqa: E402
import holder  # noqa: E402
import run_log  # noqa: E402
from _values import Block, Value  # noqa: E402

CARRIER_CLASS = "guard"
REFERENCE = HERE.parent / "skills" / "finish" / "references" / "base-conflict.md"
RECORDS = ("mjolnir", "conflicts")
READ_EVERY = 60.0
HOOK_SECONDS = 5.0
WATCH_SECONDS = 6600.0
CANCEL_SECONDS = 90.0
WAKES = 2
STOPPED = ("mjolnir:critic", "mjolnir:planner", "mjolnir:researcher", "Explore", "Plan")
GOES_ON = ("mjolnir:web-reader", "claude-code-guide")
HEADLESS = "sdk"
ENTRYPOINT = "CLAUDE_CODE_ENTRYPOINT"
ASKING_TOOL = "AskUserQuestion"
MERGES = ("merge", "pull")
SETTLES_A_MERGE = ("--continue", "--abort", "--quit")
SUBSTITUTED = re.compile(r"substituted-((?:[0-9a-f]{2})+)(?![0-9a-f])")
GIT_TAKES_A_VALUE = ("-C", "-c", "--git-dir", "--work-tree", "--namespace")
TOLD_KEPT = 20
READ_AT_MOST = 200

Reads = Callable[[str, float], conflict.Reading]
Cancels = Callable[[str, str, str], str]


class Readable(Protocol):
    def read(self) -> str: ...


@dataclasses.dataclass(frozen=True)
class Agents:
    stop: tuple[entering.Dispatch, ...] = ()
    wait: tuple[entering.Dispatch, ...] = ()
    unread: str = ""


def _payload(source: Readable) -> tuple[str, Block]:
    text = source.read() or "{}"
    try:
        loaded: Value = json.loads(text)
    except ValueError:
        loaded = None
    return text, reader.as_block(loaded)


def _place(cwd: str, session: str) -> Path | None:
    common = holder.common_dir(cwd)
    leaf = re.sub(r"[^A-Za-z0-9_-]", "_", session)
    return common.joinpath(*RECORDS, f"{leaf}.json") if common is not None and leaf else None


@contextlib.contextmanager
def _record(path: Path) -> Iterator[Block]:
    path.parent.mkdir(parents=True, exist_ok=True)
    with conflict.locked_within(str(path), HOOK_SECONDS):
        kept = _kept(path)
        before = json.dumps(kept, sort_keys=True)
        yield kept
        if json.dumps(kept, sort_keys=True) != before:
            beside = path.with_suffix(f".{os.getpid()}")
            beside.write_text(json.dumps(kept), encoding="utf-8")
            beside.replace(path)


def _kept(path: Path) -> Block:
    try:
        loaded: Value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return reader.as_block(loaded)


def _key(reading: conflict.Reading) -> str:
    return f"{reading.branch} {reading.commit} {reading.base_commit}"


def _told_already(path: Path, reading: conflict.Reading) -> bool:
    return _key(reading) in reader.as_list(_kept(path).get("told"))


def _tell(path: Path, reading: conflict.Reading) -> bool:
    with _record(path) as kept:
        told = reader.as_list(kept.get("told"))
        if _key(reading) in told:
            return False
        kept["told"] = [*told, _key(reading)][-TOLD_KEPT:]
    return True


def _tell_even_unkept(path: Path, reading: conflict.Reading) -> bool:
    try:
        return _tell(path, reading)
    except TimeoutError:
        return True


def _held(session: str, cwd: str) -> list[str]:
    standing = holder.in_flight(session, cwd)
    trees = [one.tree for one in standing.held] + [tree for _, tree in standing.without_item]
    return [tree for tree in sorted(set(trees)) if tree and Path(tree).is_dir()]


def _reads(tree: str, seconds: float) -> conflict.Reading:
    loaded, _ = reader.read_or_why(tree)
    try:
        protected = loaded.standing_in(tree).get(exclusive.PROTECTED) if loaded else None
    except reader.ConfigError as error:
        return conflict.Reading(conflict.UNREAD, reader.refusal_text(error))
    return conflict.read(tree, protected=protected, seconds=seconds)


def agents_of(transcript: str) -> Agents:
    try:
        lines = Path(transcript).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError as error:
        return Agents(unread=f"the session's own record could not be read "
                             f"({type(error).__name__})")
    going = [one for one in entering.dispatches(lines) if one.running]
    return Agents(tuple(one for one in going if one.subagent_type in STOPPED),
                  tuple(one for one in going if one.subagent_type not in (*STOPPED, *GOES_ON)))


def _named(agents: Sequence[entering.Dispatch]) -> str:
    return "; ".join(f"{one.agent_id or one.tool_use_id} (\"{one.description}\", "
                     f"{one.subagent_type})" for one in agents)


def _pushed(reading: conflict.Reading, tree: str) -> str:
    try:
        asked = git_refs.git(tree, "rev-parse", "--verify", "--quiet",
                             f"refs/remotes/{conflict.REMOTE}/{reading.branch}^{{commit}}",
                             timeout=HOOK_SECONDS)
    except (git_refs.ClaimError, OSError, subprocess.TimeoutExpired):
        return ""
    return asked.stdout.strip() if asked.returncode == 0 else ""


def _cancel_command(commit: str) -> list[str]:
    return ["python3", str(HERE / "port.py"), "--port", "host.runs.kind", "--invoke", "cancel",
            "--argument", commit]


def _cancelled(tree: str, commit: str, session: str) -> str:
    try:
        done = subprocess.run([sys.executable, *_cancel_command(commit)[1:]], cwd=tree,
                              capture_output=True, text=True, timeout=CANCEL_SECONDS, check=False,
                              env={**os.environ, holder.SESSION_ENV: session})
    except (OSError, subprocess.TimeoutExpired) as error:
        return f"The host's runs could not be cancelled ({type(error).__name__})."
    try:
        loaded: Value = json.loads(done.stdout)
    except ValueError:
        loaded = None
    said_by_port = reader.as_block(loaded)
    answer = reader.as_block(said_by_port.get("result"))
    if done.returncode != 0 or "cancelled" not in answer:
        why = reader.as_text(said_by_port.get("detail")) or "".join(
            (done.stderr.strip() or done.stdout.strip()).splitlines()[-1:])
        return f"The host's runs were not cancelled: {why[:400]}"
    refused = [f"{reader.as_text(one.get('workflow'))} ({reader.as_text(one.get('because'))})"
               for one in reader.as_blocks(answer.get("refused"))]
    said = f"The host was asked to cancel {len(reader.as_list(answer.get('cancelled')))} run(s)."
    return said + (f" It refused {'; '.join(refused)}: name them in the reply." if refused else "")


def what_to_do(reading: conflict.Reading, agents: Agents, cancelling: str) -> str:
    parts = [cancelling]
    if agents.unread:
        parts.append(f"Which agents are running is not known: {agents.unread}. Look yourself: stop "
                     "each one that only reads this repository, and wait for each one that writes.")
    if agents.stop:
        parts.append(f"Stop with TaskStop: {_named(agents.stop)}. What each one said is no verdict "
                     "and no finished document.")
    if agents.wait:
        parts.append(f"Wait for {_named(agents.wait)}, and commit what each one leaves. One whose "
                     "brief only had it read may be stopped.")
    first = " ".join(one for one in parts if one)
    return (f"{conflict.said(reading, first=first)} The order of the work is in {REFERENCE}: read "
            "it whole now.")


def _asks_for_the_cancel(tree: str, reading: conflict.Reading) -> str:
    commit = _pushed(reading, tree)
    if not commit:
        return ""
    words = _cancel_command(commit)
    return (f"First, from {tree}, have the host's runs cancelled: `{words[0]} \"{words[1]}\" "
            f"{' '.join(words[2:])}`.")


def _is_due(path: Path, now: float) -> bool:
    try:
        return not 0 <= now - path.with_suffix(".read").stat().st_mtime < READ_EVERY
    except OSError:
        return True


def _read_at(path: Path, now: float) -> None:
    mark = path.with_suffix(".read")
    if not mark.exists():
        mark.parent.mkdir(parents=True, exist_ok=True)
        conflict.forget_old(mark.parent)
        mark.touch()
    os.utime(mark, (now, now))


def told_after_a_call(payload: Block, *, now: float | None = None, reads: Reads = _reads) -> str:
    session, cwd = holder.identity(payload, env={}), reader.as_text(payload.get("cwd"))
    if payload.get("agent_id") or not session or not cwd:
        return ""
    path = _place(cwd, session)
    if path is None or not _is_due(path, time.time() if now is None else now):
        return ""
    held = _held(session, cwd)
    if not held:
        return ""
    called = time.time() if now is None else now
    _read_at(path, called)
    until, said = time.monotonic() + HOOK_SECONDS, list[str]()
    for tree in held:
        left = until - time.monotonic()
        if left <= 0:
            break
        reading = reads(tree, left)
        if 0 < reading.base_read_at < called:
            called = reading.base_read_at
            _read_at(path, called)
        if reading.state == conflict.UNREAD:
            with _record(path) as kept:
                first, kept["unread_told"] = not kept.get("unread_told"), True
            if first:
                said.append(conflict.said(reading))
        elif reading.conflicting and _tell(path, reading):
            said.append(what_to_do(reading, agents_of(reader.as_text(
                payload.get("transcript_path"))), _asks_for_the_cancel(tree, reading)))
    return "\n\n".join(said)


def hook(source: Readable) -> str:
    text, payload = _payload(source)
    holder.hook(io.StringIO(text))
    if payload.get("hook_event_name") != "PostToolUse":
        return ""
    try:
        said = told_after_a_call(payload)
    except Exception:  # noqa: BLE001
        return ""
    answer: Block = {"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                            "additionalContext": said}}
    return json.dumps(answer) if said else ""


@dataclasses.dataclass
class Clock:
    now: Callable[[], float] = time.monotonic
    sleep: Callable[[float], None] = time.sleep
    parent: Callable[[], int] = os.getppid


def _ended(tree: str) -> bool:
    at = holder.record_path(tree)
    return bool(at is not None and (holder.read_record(at) or {}).get("ended"))


def watch(payload: Block, *, env: Mapping[str, str] | None = None, clock: Clock | None = None,
          reads: Reads = _reads, cancels: Cancels = _cancelled) -> str:
    told, at = os.environ if env is None else env, clock or Clock()
    session, cwd = holder.identity(payload, env={}), reader.as_text(payload.get("cwd"))
    entry = told.get(ENTRYPOINT, "")
    if payload.get("agent_id") or not session or not cwd or not entry \
            or entry.startswith(HEADLESS):
        return ""
    path = _place(cwd, session)
    if path is None or not _held(session, cwd):
        return ""
    token, parent, until = uuid.uuid4().hex, at.parent(), at.now() + WATCH_SECONDS
    newest: Value = token
    try:
        with _record(path) as kept:
            kept["watch"] = token
    except TimeoutError:
        newest = _kept(path).get("watch")
    judged: dict[str, tuple[str, bool]] = {}
    while at.now() < until and at.parent() == parent and _kept(path).get("watch") == newest:
        trees = [tree for tree in _held(session, cwd) if not _ended(tree)]
        if not trees:
            return ""
        for tree in trees:
            reading = reads(tree, conflict.BOUND)
            if reading.state == conflict.UNREAD:
                with contextlib.suppress(TimeoutError), _record(path) as kept:
                    kept["unread"] = reading.why
            elif reading.conflicting and not _told_already(path, reading):
                commit = _pushed(reading, tree)
                cancelling = cancels(tree, commit, session) if commit else ""
                if _tell_even_unkept(path, reading):
                    return what_to_do(reading, agents_of(reader.as_text(
                        payload.get("transcript_path"))), cancelling)
            if judged.get(tree, ("",))[0] != _key(reading):
                judged[tree] = (_key(reading), conflict.nothing_to_merge(tree, reading))
        if all(judged[tree][1] for tree in trees):
            return ""
        at.sleep(conflict.EVERY)
    return ""


def idle(source: Readable) -> int:
    _, payload = _payload(source)
    said = watch(payload)
    if not said:
        return 0
    print(said, file=sys.stderr, flush=True)
    return WAKES


def _deny(why: str) -> Block:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                   "permissionDecisionReason": f"{why} ({conflict.CITATION})."}}


def _starts(payload: Block) -> str | None:
    asked = reader.as_block(payload.get("tool_input"))
    if payload.get("tool_name") in entering.DISPATCHING_TOOLS:
        return reader.as_text(asked.get("subagent_type"))
    if payload.get("tool_name") != entering.RESUMING_TOOL:
        return None
    lines = Path(reader.as_text(payload.get("transcript_path"))).read_text(
        encoding="utf-8", errors="replace").splitlines()
    return next((one.subagent_type for one in entering.dispatches(lines)
                 if one.agent_id and one.agent_id == asked.get("to") and not one.running), None)


def _writes_refused(payload: Block, reads: Reads) -> Block:
    kind = _starts(payload)
    if kind is None or kind in (*STOPPED, *GOES_ON):
        return {}
    until = time.monotonic() + HOOK_SECONDS
    for tree in _held(holder.identity(payload, env={}), reader.as_text(payload.get("cwd"))):
        begun = conflict.in_progress(tree)
        if begun:
            return _deny(f"An agent that can write is not started while a merge is being resolved "
                         f"in {tree} ({begun}). Commit the merge first, then start it")
        left = until - time.monotonic()
        reading = reads(tree, left) if left > 0 else None
        if reading is not None and reading.conflicting:
            return _deny(f"An agent that can write is not started while `{reading.branch}` "
                         f"conflicts with `{reading.base}`, in {conflict.named_files(reading)}. Merge "
                         f"`{reading.base}` in and commit first, then start it")
    return {}


def _substituted(text: str) -> list[str]:
    return [bytes.fromhex(str(one.group(1))).decode("utf-8", "replace")
            for one in SUBSTITUTED.finditer(text)]


class _Stands:
    def __init__(self, cwd: str) -> None:
        self.now = self.listed = self.piped = cwd
        self.in_a_pipe = False
        self.outside: list[tuple[str, str, str, bool]] = []

    def passes(self, segment: list[str]) -> bool:
        if len(segment) != 1 or words_of.ENDS.fullmatch(segment[0]) is None:
            return False
        end = segment[0]
        if end == "(":
            self.outside.append((self.now, self.listed, self.piped, self.in_a_pipe))
            self.listed = self.piped = self.now
            self.in_a_pipe = False
        elif end == ")":
            if self.outside:
                self.now, self.listed, self.piped, self.in_a_pipe = self.outside.pop()
        elif end in ("|", "|&"):
            self.now, self.in_a_pipe = self.piped, True
        else:
            self.now = self.listed if end == "&" else self.piped if self.in_a_pipe else self.now
            self.listed = self.listed if end in ("&&", "||") else self.now
            self.piped, self.in_a_pipe = self.now, False
        return True


def _merges(command: str, cwd: str, launchers: Sequence[Block],
            seen: set[tuple[str, ...]] | None = None) -> list[str]:
    known = set() if seen is None else seen
    if (cwd, command) in known or len(known) > READ_AT_MOST:
        return []
    known.add((cwd, command))
    found: list[str] = []
    placed: set[str] = set()
    at = _Stands(cwd)
    outer = words_of.marked_calls(command)[0]
    for segment in words_of.grouped(outer):
        if not at.passes(segment):
            made, at.now = _merges_of(segment, at.now, launchers, known)
            found.extend(made)
            placed.update(_substituted(" ".join(segment)))
    for body in _substituted(outer):
        if body not in placed:
            found.extend(_merges(body, cwd, launchers, known))
    return found


def _merges_of(segment: list[str], cwd: str, launchers: Sequence[Block],
               seen: set[tuple[str, ...]]) -> tuple[list[str], str]:
    found: list[str] = []
    for body in _substituted(" ".join(segment)):
        found.extend(_merges(body, cwd, launchers, seen))
    for text, inner in words_of.launches(segment, launchers):
        if text is not None:
            found.extend(_merges(text, cwd, launchers, seen))
        elif inner and (cwd, *inner) not in seen:
            seen.add((cwd, *inner))
            found.extend(_merges_of(inner, cwd, launchers, seen)[0])
    for called, arguments in words_of.command_chain(segment, launchers):
        if called == "cd" and arguments and not arguments[0].startswith("-"):
            return found, _stepped(cwd, arguments[0])
        if os.path.basename(called) != "git":
            continue
        at, rest = cwd, [*arguments]
        while rest and rest[0].startswith("-"):
            if rest[0] in GIT_TAKES_A_VALUE and len(rest) > 1:
                at = _stepped(at, rest[1]) if rest[0] == "-C" else at
                rest = rest[2:]
            else:
                rest = rest[1:]
        if rest[:1] and rest[0] in MERGES and not any(one in SETTLES_A_MERGE for one in rest):
            found.append(at)
    return found, cwd


def _stepped(stands: str, into: str) -> str:
    unnamed = "$" in into or SUBSTITUTED.search(into)
    return stands if unnamed else os.path.join(stands, os.path.expanduser(into))


def merge_answer(payload: Block, launchers: Sequence[Block] = (), reads: Reads = _reads) -> Block:
    try:
        return _merge_refused(payload, launchers, reads)
    except (git_refs.ClaimError, OSError, subprocess.TimeoutExpired):
        return {}


def _merge_refused(payload: Block, launchers: Sequence[Block], reads: Reads) -> Block:
    command = reader.as_text(reader.as_block(payload.get("tool_input")).get("command"))
    session, cwd = holder.identity(payload, env={}), reader.as_text(payload.get("cwd"))
    if not session or not cwd:
        return {}
    places = _merges(command, cwd, launchers)
    held = {str(Path(tree).resolve()): tree for tree in _held(session, cwd)} if places else {}
    for at in places:
        stood = holder.tree_of(at)
        tree = held.get(str(stood[0].resolve())) if stood is not None else None
        if tree is None:
            continue
        agents = agents_of(reader.as_text(payload.get("transcript_path")))
        if agents.wait:
            return _deny(f"This merge waits for {_named(agents.wait)}, which can write in {tree}. "
                         "Let it finish and commit what it leaves, or stop it where its brief only "
                         "had it read, and merge then")
        if agents.stop and reads(tree, HOOK_SECONDS).conflicting:
            return _deny(f"{_named(agents.stop)} still reads {tree} as it was before this merge. "
                         "Stop it with TaskStop, by its id, merge then, and dispatch it again on "
                         "the new commit")
        changed = git_refs.git(tree, "status", "--porcelain", timeout=HOOK_SECONDS)
        if changed.returncode == 0 and changed.stdout.strip():
            named = [one[3:] for one in changed.stdout.splitlines()]
            return _deny(f"{tree} holds work that is not committed: {', '.join(named[:5])}"
                         f"{' and more' if len(named) > 5 else ''}. Commit it, never move or "
                         "stash it, and merge then")
    return {}


def guard(source: Readable) -> str:
    _, payload = _payload(source)
    try:
        answer = _writes_refused(payload, _reads)
    except Exception:  # noqa: BLE001
        return ""
    return json.dumps(answer) if answer else ""


def main(argv: Sequence[str]) -> int:
    asked = [*argv]
    if asked == ["idle"]:
        return idle(sys.stdin)
    if asked in (["hook"], ["guard"]):
        said = hook(sys.stdin) if asked == ["hook"] else guard(sys.stdin)
        if said:
            print(said)
        return 0
    print("usage: conflict_watch.py hook | idle | guard", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
