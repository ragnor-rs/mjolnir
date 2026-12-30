#!/usr/bin/env python3
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable
from unittest import mock

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _base_conflict as conflict  # noqa: E402
import _planted_bases as planted  # noqa: E402
import _git_refs as git_refs  # noqa: E402
import conflict_watch as watching  # noqa: E402
import entering  # noqa: E402
import holder  # noqa: E402
from _values import Block, Value, as_block, as_blocks  # noqa: E402

MINE, OTHERS = "a-session", "another-session"
BRANCH, ELSEWHERE = "feature/7-x", "feature/8-y"
INTERACTIVE = {watching.ENTRYPOINT: "cli"}
CARRIER = HERE.parent / "hooks" / "hooks.json"
TYPES = {"a-critic": "mjolnir:critic", "a-planner": "mjolnir:planner",
         "a-researcher": "mjolnir:researcher", "a-web-reader": "mjolnir:web-reader",
         "a-test-writer": "mjolnir:test-writer", "a-general-one": "general-purpose"}


class Tree:
    def __init__(self, scratch: str, name: str) -> None:
        self.planted = planted.Planted(scratch, name)
        self.main = self.planted.mine
        self.at = os.path.join(self.planted.at, "trees", "7-x")
        planted.git(self.main, "worktree", "add", "-q", self.at, "-b", BRANCH, "main")
        planted.committed(self.at, "shared.txt", "one\nmine\nthree\n")
        holder.record(self.at, MINE)
        self.transcript = os.path.join(self.planted.at, "transcript.jsonl")
        self.says()

    def says(self, *running: str, ended: tuple[str, ...] = (), stopped: tuple[str, ...] = ()) -> None:
        lines: list[Value] = []
        for one in running:
            lines.append({"type": "assistant", "message": {"content": [
                {"type": "tool_use", "id": f"use-{one}", "name": "Agent",
                 "input": {"description": f"what {one} does", "subagent_type": TYPES[one]}}]}})
            lines.append({"type": "user", "toolUseResult": {"isAsync": True, "agentId": one},
                          "message": {"content": [{"type": "tool_result",
                                                   "tool_use_id": f"use-{one}", "content": "on"}]}})
        for one in ended:
            lines.append({"type": "user", "message": {"content":
                          f"<task-notification><task-id>{one}</task-id></task-notification>"}})
        for one in stopped:
            lines.append({"type": "assistant", "message": {"content": [
                {"type": "tool_use", "id": f"stop-{one}", "name": "TaskStop",
                 "input": {"task_id": one}}]}})
        Path(self.transcript).write_text("".join(json.dumps(one) + "\n" for one in lines),
                                         encoding="utf-8")

    def call(self, tool: str = "Read", **more: Value) -> Block:
        return {"session_id": MINE, "cwd": self.at, "tool_name": tool,
                "transcript_path": self.transcript, "hook_event_name": "PostToolUse", **more}

    def pushed(self) -> str:
        planted.git(self.at, "push", "-q", "origin", BRANCH)
        return planted.git(self.at, "rev-parse", "HEAD")

    def record(self) -> Block:
        at = watching._place(self.at, MINE)
        assert at is not None
        return watching._kept(at)


class Ticking(watching.Clock):
    def __init__(self, happens: dict[int, Callable[[], object]] | None = None) -> None:
        self.at, self.slept, self.happens, self.above = 0.0, 0, happens or {}, 1
        super().__init__(lambda: self.at, self._slept, lambda: self.above)

    def _slept(self, seconds: float) -> None:
        self.slept += 1
        self.at += seconds
        self.happens.get(self.slept, lambda: None)()


def self_test() -> int:
    failed: list[str] = []
    ran = 0

    def check(name: str, ok: bool, detail: object = "") -> None:
        nonlocal ran
        ran += 1
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f" — {detail}"))
        if not ok:
            failed.append(name)

    with tempfile.TemporaryDirectory(prefix="mjolnir-watch-suite-") as made, \
            planted.read_at_once():
        scratch = os.path.realpath(made)
        after_a_call(check, scratch)
        with mock.patch.object(watching, "WATCH_SECONDS", 300.0), \
                mock.patch.object(conflict, "EVERY", 30.0):
            while_idle(check, scratch)
        holding_still(check, scratch)
        registrations(check)
    print(f"{ran - len(failed)} of {ran} conflict watch cases passed.")
    return 1 if failed else 0


def after_a_call(check: planted.Check, scratch: str) -> None:
    one = Tree(scratch, "calls")
    told = watching.told_after_a_call
    check("a branch that does not conflict is told nothing", told(one.call(), now=1000.0) == "")
    one.planted.moves("shared.txt", "one\ntheirs\nthree\n")
    nobody = {**one.call(), "session_id": "a-session-of-no-claim"}
    check("a session with no claim is told nothing", told(nobody, now=1000.0) == "")
    place = watching._place(one.at, "a-session-of-no-claim")
    check("and nothing is written for it",
          place is not None and not list(place.parent.glob(f"{place.stem}.*")), place)
    with mock.patch.object(watching, "_held", side_effect=AssertionError("it was read")):
        check("within a minute of a reading nothing is read", told(one.call(), now=1059.0) == "")
    check("an agent's own call is told nothing",
          told(one.call(agent_id="an-agent"), now=1100.0) == "")
    check("another session is told nothing",
          told({**one.call(), "session_id": OTHERS}, now=1100.0) == "")
    commit = one.pushed()
    one.says(*TYPES)
    said = told(one.call(), now=1100.0)
    check("the first call after the minute is told the files", "shared.txt" in said, said)
    early = conflict.Reading(conflict.CLEAN, base_read_at=1990.0)
    told(one.call(), now=2000.0, reads=lambda tree, seconds: early)
    after = [told(one.call(), now=at, reads=lambda tree, seconds: conflict.Reading(
        conflict.CONFLICTING, "", BRANCH, "main", "f" * 40, "e" * 40, ("later.txt",)))
        for at in (2049.0, 2051.0)]
    check("the minute counts from the reading of the base, which another session may have taken",
          after[0] == "" and "later.txt" in after[1], after)
    many = conflict.Reading(conflict.CONFLICTING, "", BRANCH, "main", "f" * 40, "d" * 40,
                            tuple(f"a/folder/of/files/file_{one:04}.txt" for one in range(900)))
    whole = watching.what_to_do(many, watching.Agents(), "")
    check("a conflict in very many files leaves the steps readable", "and 880 more" in whole
          and str(watching.REFERENCE) in whole and len(whole) < 10000, len(whole))
    place = watching._place(one.at, MINE)
    assert place is not None
    with conflict.locked(str(place), lambda: 1.0), \
            mock.patch.object(watching, "HOOK_SECONDS", 0.2):
        try:
            watching._tell(place, many)
            waited = "it was written"
        except TimeoutError:
            waited = ""
        unkept = watching._tell_even_unkept(place, many)
        clock = Ticking()
        brought = watching.watch(one.call(), env={watching.ENTRYPOINT: "cli"}, clock=clock,
                                 reads=lambda tree, seconds: many, cancels=lambda *_: "")
    check("a record another process holds is waited for no longer than a hook may", waited == "",
          waited)
    check("and an idle session is brought back all the same",
          unkept and "and 880 more" in brought and not clock.slept, brought[:200])
    stops, _, waits = said.partition("Wait for")
    check("the critic, the planner and the researcher are named to be stopped",
          all(f"{name} (" in stops for name in ("a-critic", "a-planner", "a-researcher")), said)
    check("the test writer and the agent of an unknown reach are named to be waited for",
          all(f"{name} (" in waits and f"{name} (" not in stops
              for name in ("a-test-writer", "a-general-one")), said)
    check("the web reader is not named", "a-web-reader" not in said, said)
    check("the cancel is written with the pushed commit",
          f"--invoke cancel --argument {commit}" in said, said)
    check("the steps are named, and there", str(watching.REFERENCE) in said
          and watching.REFERENCE.is_file(), said)
    check("the same conflict is told once", told(one.call(), now=1200.0) == "")
    one.planted.moves("shared.txt", "one\ntheirs again\nthree\n")
    one.says("a-critic", "a-test-writer", ended=("a-test-writer",), stopped=("a-critic",))
    again = told(one.call(), now=1300.0)
    check("a base that moved again is told again", "shared.txt" in again, again)
    check("an agent that ended or was stopped is not named",
          "a-critic" not in again and "a-test-writer" not in again, again)
    Path(one.transcript).unlink()
    one.planted.moves("shared.txt", "one\ntheirs a third time\nthree\n")
    check("a record that cannot be read is said, and the session looks itself",
          "Look yourself" in told(one.call(), now=1400.0))

    kept = watching._place(one.at, MINE)
    assert kept is not None
    old, new = (kept.with_name(f"{name}-session.read") for name in ("an-old", "a-new"))
    for left in (old, new):
        left.touch()
    os.utime(old, (time.time() - 2 * conflict.KEPT_FOR,) * 2)
    conflict.forget_old(kept.parent)
    check("what a session left is dropped after a day, and a newer record is not",
          not old.exists() and new.exists() and kept.exists())

    edited = Tree(scratch, "edited")
    planted.git(edited.at, "reset", "-q", "--hard", "main")
    planted.written(edited.at, "shared.txt", "one\nedited\nthree\n")
    edited.planted.moves("shared.txt", "one\ntheirs\nthree\n")
    said = told(edited.call(), now=1000.0)
    check("work that is not committed is read too", "shared.txt" in said, said)
    check("a branch with nothing pushed is asked for no cancel", "--invoke cancel" not in said)

    off = Tree(scratch, "off")
    off.planted.moves("shared.txt", "one\ntheirs\nthree\n")
    planted.git(off.main, "remote", "set-url", "origin", os.path.join(scratch, "not-there"))
    first, second = told(off.call(), now=1000.0), told(off.call(), now=1100.0)
    check("a base that could not be read is said", "could not be read" in first, first)
    check("and once in a session", second == "", second)

    def lease() -> object:
        at = holder.record_path(off.at)
        assert at is not None
        return (holder.read_record(at) or {}).get("lease")

    before = lease()
    with mock.patch.object(watching, "told_after_a_call", side_effect=OSError("it broke")), \
            mock.patch.object(holder, "_now",
                              lambda: datetime.now(timezone.utc) + timedelta(hours=1)):
        answered = watching.hook(io.StringIO(json.dumps(off.call())))
    check("the claim is renewed even where the reading fails",
          answered == "" and lease() != before, answered)
    ending = {**off.call(), "hook_event_name": "SessionEnd"}
    watching.hook(io.StringIO(json.dumps(ending)))
    at = holder.record_path(off.at)
    check("a session's end is still marked",
          at is not None and bool((holder.read_record(at) or {}).get("ended")))


def while_idle(check: planted.Check, scratch: str) -> None:
    one = Tree(scratch, "idle")
    commit = one.pushed()
    asked: list[tuple[str, str, str]] = []

    def cancels(tree: str, at: str, session: str) -> str:
        asked.append((tree, at, session))
        return "The host was asked."

    def watched(clock: Ticking, env: dict[str, str] | None = None,
                payload: Block | None = None) -> str:
        return watching.watch(payload or {**one.call(), "hook_event_name": "Stop"},
                              env=INTERACTIVE if env is None else env, clock=clock,
                              cancels=cancels)

    quiet = Ticking({3: lambda: one.planted.moves("beside.txt", "beside, moved\n")})
    check("a merge that does not conflict brings no session back", watched(quiet) == "")
    check("and the watch ends at its limit", quiet.at >= watching.WATCH_SECONDS
          and quiet.at < watching.WATCH_SECONDS + 2 * conflict.EVERY and not asked, quiet.at)
    for label, env in (("a headless run", {watching.ENTRYPOINT: "sdk-cli"}), ("an unknown one", {})):
        clock = Ticking()
        check(f"{label} starts no watch", watched(clock, env) == "" and not clock.slept)
    clock = Ticking()
    check("a session that holds nothing starts no watch",
          watched(clock, payload={**one.call(), "session_id": OTHERS}) == "" and not clock.slept)

    def goes() -> None:
        clock.above = 99

    clock = Ticking({2: goes})
    check("a watch whose session is gone ends", watched(clock) == "" and clock.slept == 2)
    newer = Ticking({2: lambda: watched(Ticking({1: lambda: None}))})
    check("the older of two watches ends", watched(newer) == "" and newer.slept == 2, newer.slept)

    clock = Ticking({2: lambda: holder.mark_ended(MINE, one.at)})
    check("a claim marked ended ends the watch", watched(clock) == "" and clock.slept == 2)
    holder.refresh(MINE, one.at)

    done = Tree(scratch, "landed")
    ended = {**done.call(), "hook_event_name": "Stop"}

    def lands() -> None:
        done.planted.moves("beside.txt", "beside, moved\n")
        landing.return_value = (commit, "")

    with mock.patch.object(git_refs, "merged_with_commit", return_value=(None, "")) as landing:
        clock = Ticking({2: lands})
        check("work that has landed is watched no longer",
              watched(clock, payload=ended) == "" and clock.slept == 2, clock.slept)
    empty = Tree(scratch, "empty")
    planted.git(empty.at, "reset", "-q", "--hard", "main")
    clock = Ticking()
    check("nor is a branch with no work on it",
          watched(clock, payload={**empty.call(), "hook_event_name": "Stop"}) == ""
          and not clock.slept, clock.slept)
    planted.written(empty.at, "shared.txt", "one\nedited\nthree\n")
    clock = Ticking({1: lambda: empty.planted.moves("shared.txt", "one\ntheirs\nthree\n")})
    check("work that is not committed is watched", "shared.txt" in watched(
        clock, payload={**empty.call(), "hook_event_name": "Stop"}))

    one.says("a-critic", "a-test-writer")
    clock = Ticking({4: lambda: one.planted.moves("shared.txt", "one\ntheirs\nthree\n")})
    said = watched(clock)
    check("a conflict brings the session back at the next reading",
          clock.slept == 4 and "shared.txt" in said, (clock.slept, said))
    check("the cancel was asked before, for the pushed commit",
          asked == [(one.at, commit, MINE)] and "The host was asked." in said, asked)
    check("and the agents are named", "a-critic (" in said and "a-test-writer (" in said, said)
    clock = Ticking()
    check("a conflict told already does not bring it back again",
          watched(clock) == "" and len(asked) == 1 and clock.at >= watching.WATCH_SECONDS)

    planted.git(one.main, "remote", "set-url", "origin", os.path.join(scratch, "not-there"))
    check("a base that cannot be read brings nobody back",
          watched(Ticking()) == "" and len(asked) == 1)
    check("and is written into the watch's record",
          "could not be read" in str(one.record().get("unread")), one.record())

    with mock.patch.object(watching, "watch", return_value="a conflict"), \
            mock.patch("sys.stderr", new=io.StringIO()) as told:
        code = watching.idle(io.StringIO("{}"))
    check("it leaves with the exit that brings a session back, and says why",
          code == watching.WAKES == 2 and "a conflict" in told.getvalue(), code)

    for label, code, out, err, words in (
        ("runs the host took", 0, '{"performed": true, "result": {"cancelled": [{"run": "1"}], "refused": []}}', "",
         "cancel 1 run(s)"),
        ("a run the host refused", 0,
         '{"performed": true, "result": {"cancelled": [], '
         '"refused": [{"workflow": "A check", "because": "not now"}]}}', "",
         "A check (not now): name them in the reply"),
        ("a host with no such operation", 1, "", "no kind is stated",
         "were not cancelled: no kind is stated"),
        ("a cancel the port refused", 1, '{\n "performed": false,\n "detail": "not yours"\n}', "",
         "were not cancelled: not yours"),
    ):
        answers: list[subprocess.CompletedProcess[str]] = [
            subprocess.CompletedProcess(["the", "port"], code, out, err)]
        with mock.patch.object(subprocess, "run", side_effect=answers):
            said = watching._cancelled(one.at, commit, MINE)
        check(f"what the cancel answers is said: {label}", words in said, said)


def refused(answer: Block) -> str:
    told = as_block(answer.get("hookSpecificOutput"))
    return str(told.get("permissionDecisionReason") or "") \
        if told.get("permissionDecision") == "deny" else ""


def holding_still(check: planted.Check, scratch: str) -> None:
    one = Tree(scratch, "still")

    def starts(name: str) -> str:
        said = watching.guard(io.StringIO(json.dumps(one.call(
            "Agent", tool_input={"subagent_type": TYPES[name]}))))
        loaded: Value = json.loads(said or "{}")
        return refused(as_block(loaded))

    def merges(command: str = "git merge origin/main", **more: Value) -> str:
        return refused(watching.merge_answer(one.call(
            "Bash", tool_input={"command": command}, **more)))

    check("a writer is started on a branch that does not conflict", starts("a-test-writer") == "")
    one.planted.moves("shared.txt", "one\ntheirs\nthree\n")
    planted.git(one.at, "fetch", "-q", "origin")
    check("one is not on a branch in conflict", "shared.txt" in starts("a-test-writer"),
          starts("a-test-writer"))
    check("nor is one of an unknown reach", bool(starts("a-general-one")))
    for name, going, held_off in (("a-test-writer", False, True), ("a-test-writer", True, False),
                                  ("a-critic", False, False), ("an-unknown-one", False, False)):
        one.says("a-test-writer", "a-critic", ended=() if going else ("a-test-writer", "a-critic"))
        asked: Value = json.loads(watching.guard(io.StringIO(json.dumps(one.call(
            "SendMessage", tool_input={"to": name, "message": "go on"})))) or "{}")
        check(f"a message to {name}, {'running' if going else 'ended'}, is "
              f"{'refused' if held_off else 'let through'}",
              bool(refused(as_block(asked))) is held_off, asked)
    check("a critic and a web reader are", not starts("a-critic") and not starts("a-web-reader"))
    one.says("a-critic", "a-web-reader", "a-test-writer")
    check("a merge waits for a writer", "a-test-writer (" in merges()
          and "a-critic" not in merges() and "a-web-reader" not in merges(), merges())
    for command in ("git pull origin main", f"git -C {one.at} merge main",
                    "cd . && git merge --no-ff origin/main", "git -c a.b=c merge origin/main"):
        check(f"however it is written: {command}", bool(merges(command)))
    check("and from wherever the call steps into the tree",
          bool(merges(f"cd {one.at} && git merge origin/main", cwd=one.main)))
    check("while one after a step out of it is another branch's",
          not merges(f"cd {one.main} && git merge main")
          and not merges(f"(cd {one.main} && git merge main)"))
    check("a step made inside parentheses ends with them",
          bool(merges(f"(cd {one.main} && ls); git merge origin/main"))
          and bool(merges("(ls; (git merge origin/main))"))
          and bool(merges('echo "$(git merge origin/main)"')))
    check("over several lines, around further parentheses and past a merge of its own",
          all(merges(f"{aside}\ngit merge origin/main") for aside in (
              f"(\ncd {one.main}\nls\n)", f"(cd {one.main} && (ls; pwd))",
              f"(cd {one.main} && git merge main)", f"(cd {one.main} && echo 'a) b')",
              f"(cd {one.main} && ls)>/dev/null", f"((cd {one.main}; ls))>>a 2>&1",
              f"cd {one.main} && ls &", f"cd {one.main} | cat", f"ls | cd {one.main}",
              f"(cd {one.main}\n)&>a", f"(cd {one.main} && cat)<<E\n(cd b\nE")))
    check("and one inside a shell a launcher starts ends with it", watching._merges(
        f"bash -c 'cd {one.main} && ls'; git merge origin/main", one.at,
        [{"command": "bash", "string_flags": ["-c"]}]) == [one.at])
    check("a text in quotes over several lines hides no step after it", watching._merges(
        f'git commit -m "One\n\nTwo (a" && cd {one.main} && echo "now" && git merge main', one.at,
        []) == [one.main])
    check("a directory the call works out itself is no step elsewhere", all(
        merges(command) for command in ('git -C "$(git rev-parse --show-toplevel)" merge main',
                                        'cd "$TREE" && git merge origin/main')))
    check("a merge of its own there is read where it is made", watching._merges(
        f"bash -c 'cd {one.main} && git merge main'; git merge origin/main", one.at,
        [{"command": "bash", "string_flags": ["-c"]}]) == [one.main, one.at])
    check("the text of a here-document is no merge and no step", not merges(
        "git commit -F - <<EOF\nHow it is done:\ngit merge origin/main\nEOF")
          and bool(merges(f"cat > run.sh <<EOF\ncd {one.main}\nls\nEOF\ngit merge origin/main")))
    for command in ("git merge --abort", "git merge --continue", "git merge-tree a b",
                    "git log --merges", "echo git merge main", f"git -C {one.main} merge main"):
        check(f"and this is no such merge: {command}", not merges(command), merges(command))
    check("another session's merge is not held here", not merges(session_id=OTHERS))
    one.says("a-critic", "a-web-reader", "a-test-writer", ended=("a-test-writer",))
    check("a merge over a conflict waits until the critic is stopped", "a-critic (" in merges()
          and "TaskStop" in merges() and "a-web-reader" not in merges(), merges())
    beside = watching.merge_answer(
        one.call("Bash", tool_input={"command": "git merge origin/main"}),
        reads=lambda tree, seconds: conflict.Reading(conflict.CLEAN))
    check("one that conflicts with nothing does not", refused(beside) == "", beside)
    one.says("a-critic", "a-web-reader", "a-test-writer", ended=("a-critic", "a-test-writer"))
    check("a writer that ended is waited for no more", merges() == "", merges())
    one.says("a-test-writer", stopped=("a-test-writer",))
    check("nor is one that was stopped", merges() == "", merges())
    planted.written(one.at, "tests/new.txt", "what the writer left\n")
    check("a merge over work that is not committed is refused", "tests/" in merges(), merges())
    planted.committed(one.at, "tests/new.txt", "what the writer left\n")
    check("and goes once it is committed", merges() == "", merges())
    begun = subprocess.run(["git", "-C", one.at, "-c", "user.name=A Writer", "-c",
                            "user.email=a@localhost", "merge", "origin/main"],
                           capture_output=True, check=False)
    check("no writer is started while the merge is being resolved", begun.returncode != 0
          and "MERGE_HEAD" in starts("a-test-writer"), starts("a-test-writer"))
    planted.committed(one.at, "shared.txt", "one\nboth\nthree\n", "merge")
    check("and one is once the merge is committed", starts("a-test-writer") == "")


def registrations(check: planted.Check) -> None:
    loaded: Value = json.loads(CARRIER.read_text(encoding="utf-8"))
    hooks = as_block(as_block(loaded).get("hooks"))

    def registered(event: str, matcher: str | None, arm: str) -> Block | None:
        for entry in as_blocks(hooks.get(event)):
            if entry.get("matcher") != matcher:
                continue
            for one in as_blocks(entry.get("hooks")):
                if one.get("args") == ["${CLAUDE_PLUGIN_ROOT}/scripts/conflict_watch.py", arm]:
                    return one
        return None

    check("the reading after a call is registered on every tool",
          registered("PostToolUse", "*", "hook") is not None)
    check("and the session's end with it", registered("SessionEnd", None, "hook") is not None)
    check("the hold on a writer is registered on both names of the dispatching tool",
          registered("PreToolUse", "Agent|Task", "guard") is not None)
    check("and on the tool that sets an ended one going again",
          registered("PreToolUse", entering.RESUMING_TOOL, "guard") is not None)
    for event, matcher in (("Stop", None), ("PreToolUse", watching.ASKING_TOOL)):
        found = registered(event, matcher, "idle") or {}
        timeout = found.get("timeout")
        check(f"the watch on {event} brings the session back and outlives its own limit",
              found.get("asyncRewake") is True and isinstance(timeout, int)
              and timeout > watching.WATCH_SECONDS, found)


def main(argv: list[str]) -> int:
    if argv != ["--self-test"]:
        print("usage: _conflict_watch_suite.py --self-test", file=sys.stderr)
        return 2
    return self_test()


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
