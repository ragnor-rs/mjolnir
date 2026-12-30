#!/usr/bin/env python3

from __future__ import annotations

import ast
import contextlib
import fcntl
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _run_timeline  # noqa: E402
import holder  # noqa: E402
import run_log  # noqa: E402

MARKER = "MARKER-7f3a"
SLOW = 1.2
HEADING = "The session holding a claim"
PLUGIN = HERE.parent
NOTED = {"SubagentStart": None, "SubagentStop": None, "UserPromptExpansion": None,
         "UserPromptSubmit": None, "Stop": None, "StopFailure": None,
         "PreToolUse": "AskUserQuestion", "PostToolUse": "AskUserQuestion|Skill"}

WORKER = '''\
import sys, time

def main(argv):
    word = argv[0] if argv else ""
    if word == "refuse":
        print("refused: MARKER-7f3a (schema \\u00a7 10 \\u2192 The session holding a claim), MARKER-7f3a")
        return 1
    if word == "slow":
        time.sleep(1.2)
    if word == "hang":
        print("up", flush=True)
        time.sleep(60)
    if word == "raise":
        raise ValueError("MARKER-7f3a in /private/MARKER-7f3a")
    print("said", word)
    if word != "bare":
        print("aside", word, file=sys.stderr)
    return {"fail": 2, "answer": 3, "no": 1}.get(word, 0)

if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
'''
GUARD = '''\
import json, sys, time

def main(argv):
    payload = json.load(sys.stdin)
    what = payload.get("plant", "")
    if what == "deny":
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
            "permissionDecision": "deny", "permissionDecisionReason":
            "MARKER-7f3a is refused (schema.md \\u00a7 10 \\u2192 The session holding a claim). MARKER-7f3a"}}))
    if what == "block":
        print(json.dumps({"decision": "block", "reason": "MARKER-7f3a, by \\u00a7 23"}))
    if what == "raise":
        raise ValueError("MARKER-7f3a")
    if what == "hang":
        print("up", flush=True)
        time.sleep(60)
    if what == "loud":
        print("MARKER-7f3a")
    return 0

if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
'''


def _json(value: Mapping[str, object]) -> str:
    return json.dumps(value)


def _loaded(text: str) -> object:
    value: object = json.loads(text)
    return value


def _caches(_where: str, names: list[str]) -> set[str]:
    return {name for name in names if name == "__pycache__"}


class _Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class World:
    def __init__(self, base: Path, name: str) -> None:
        self.base = base / name
        self.scripts = self.base / "plugin" / "scripts"
        self.root = Path(os.path.realpath(self.base)) / "repository"
        self.scripts.mkdir(parents=True)
        for shipped in ("run_log.py", "_log_store.py"):
            shutil.copy(HERE / shipped, self.scripts / shipped)
        (self.scripts / "worker.py").write_text(WORKER, encoding="utf-8")
        (self.scripts / "guard.py").write_text(GUARD, encoding="utf-8")
        hooks: dict[str, object] = {event: [{"hooks": [{"type": "command", "command": "python3",
                                     "args": ["${CLAUDE_PLUGIN_ROOT}/scripts/guard.py", "guard"]}]}]
                 for event in ("PreToolUse", "SubagentStop", "Stop")}
        self._file(self.base / "plugin" / "hooks" / "hooks.json", _json({"hooks": hooks}))
        self._file(self.base / "plugin" / "config" / "schema.md",
                   f"- 10. Branch model\n  - {HEADING}\n- 23. Session bookkeeping\n")
        self._file(self.base / "plugin" / "agents" / "critic.md", "")
        for skill in ("start", "finish"):
            self._file(self.base / "plugin" / "skills" / skill / "SKILL.md", "")
        self._file(self.root / ".git" / "HEAD", "ref: refs/heads/main\n")
        self._file(self.root / ".claude" / "mjolnir.yaml", "")
        self.runs = self.root / ".git" / "mjolnir" / "records" / "runs"

    @staticmethod
    def _file(path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        scratch = path.with_name(f"{path.name}.planted")
        scratch.write_text(text, encoding="utf-8")
        os.replace(scratch, path)

    def tree(self, item: str) -> Path:
        made = self.root / ".claude" / "worktrees" / f"{item}-planted"
        gitdir = self.root / ".git" / "worktrees" / f"{item}-planted"
        self._file(gitdir / "commondir", "../..\n")
        self._file(made / ".git", f"gitdir: {gitdir}\n")
        self._file(made / ".claude" / "mjolnir.yaml", "")
        return made

    def claims(self, session: str, *items: str) -> None:
        self._file(self.root / ".git" / "mjolnir" / "sessions" / f"{session}.json",
                   _json({"session": session, "claims": [
                       {"item": item, "tree": str(self.tree(item))} for item in items]}))

    def _environment(self, session: str) -> dict[str, str]:
        kept = {name: value for name, value in os.environ.items()
                if name not in (run_log.SUITE, "CLAUDE_CODE_SESSION_ID", "CLAUDE_PROJECT_DIR")}
        return {**kept, "CLAUDE_CODE_SESSION_ID": session, "CLAUDE_PROJECT_DIR": str(self.root),
                "PYTHONDONTWRITEBYTECODE": "1"}

    def script(self, session: str, cwd: Path, *argv: str,
               script: str = "worker.py") -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(self.scripts / script), *argv], cwd=cwd,
                              env=self._environment(session), stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, check=False, timeout=60)

    def _given(self, session: str, cwd: Path, event: str, more: Mapping[str, object]) -> str:
        return _json({"session_id": session, "cwd": str(cwd), "hook_event_name": event,
                           **more})

    def hook(self, session: str, cwd: Path, event: str, **more: object
             ) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(self.scripts / "guard.py"), "guard"], cwd=cwd,
                              env=self._environment(""), check=False, timeout=60, text=True,
                              input=self._given(session, cwd, event, more), capture_output=True)

    def note(self, session: str, cwd: Path, event: str, plugin: Path | None = None,
             **more: object) -> str:
        script = (plugin / "scripts" if plugin else self.scripts) / "run_log.py"
        done = subprocess.run([sys.executable, str(script), "note"], cwd=cwd, check=False,
                              env=self._environment(""), timeout=60, text=True,
                              input=self._given(session, cwd, event, more), capture_output=True)
        return done.stdout + done.stderr + ("" if done.returncode == 0 else "failed")

    def killed(self, session: str, cwd: Path, *, hook: bool) -> None:
        words = ["guard.py", "guard"] if hook else ["worker.py", "hang"]
        with subprocess.Popen([sys.executable, str(self.scripts / words[0]), *words[1:]], cwd=cwd,
                              env=self._environment("" if hook else session), text=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
            if child.stdin is not None:
                child.stdin.write(self._given(session, cwd, "PreToolUse", {"plant": "hang"})
                                  if hook else "")
                child.stdin.close()
            if child.stdout is not None:
                child.stdout.readline()
            child.send_signal(signal.SIGKILL)
            child.wait()

    def month(self) -> Path:
        return sorted(one for one in self.runs.iterdir() if run_log.MONTH.match(one.name))[-1]

    def lines(self, session: str) -> list[dict[str, object]]:
        path = self.month() / f"{session}.jsonl"
        return [run_log._block(_loaded(one))
                for one in path.read_text(encoding="utf-8").splitlines()]

    def show(self, item: str) -> str:
        return "\n".join(_run_timeline.timeline(str(self.root), item)[0])


def _bytes_under(where: Path) -> bytes:
    return b"".join(path.read_bytes() for path in sorted(where.rglob("*")) if path.is_file())


def _section(shown: str, heading: str) -> list[str]:
    lines = shown.splitlines()
    at = next((number for number, one in enumerate(lines) if one.startswith(heading)), None)
    if at is None:
        return []
    ends = next((number for number in range(at, len(lines)) if not lines[number]), len(lines))
    return lines[at + 1:ends]


JUDGED = "sys.exit(p.judged(cases, "


def _wrapped(source: str) -> bool:
    for node in ast.parse(source).body:
        if isinstance(node, ast.If) and ast.unparse(node.test) == "__name__ == '__main__'":
            said = [ast.unparse(one) for one in node.body]
            return (sum("sys.exit(" in one for one in said) == 1
                    and said[-1].startswith(("sys.exit(run_log.run(__file__, ", JUDGED)))
    return False


def _has_entry(source: str) -> bool:
    return re.search(r'(?m)^if __name__ == "__main__":', source) is not None


def uncovered(plugin: Path) -> list[str]:
    found: list[str] = []
    hooks = run_log.registered(plugin / "hooks" / "hooks.json")
    shipped = [*sorted((plugin / "scripts").rglob("*.py")),
               *sorted((plugin / "skills").glob("*/scripts/*.py"))]
    hooked = {script for _event, script, _words in hooks}
    for path in shipped:
        source = path.read_text(encoding="utf-8")
        if path.name == "run_log.py":
            continue
        if (path.name in hooked or _has_entry(source)) and not _wrapped(source):
            found.append(path.name)
    found += sorted(hooked - {path.name for path in shipped})
    loaded: object = json.loads((plugin / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    for event, matcher in NOTED.items():
        groups = run_log._list(run_log._block(run_log._block(loaded).get("hooks")).get(event))
        if not any(run_log._block(group).get("matcher") == matcher and any(
                run_log._list(run_log._block(one).get("args"))
                == ["${CLAUDE_PLUGIN_ROOT}/scripts/run_log.py", "note"]
                for one in run_log._list(run_log._block(group).get("hooks")))
                for group in groups):
            found.append(f"note on {event}")
    for event, listed in run_log._block(run_log._block(loaded).get("hooks")).items():
        found += [f"a hook on {event} naming no script" for group in run_log._list(listed)
                  for one in run_log._list(run_log._block(group).get("hooks"))
                  if not run_log._list(run_log._block(one).get("args"))]
    for path in sorted((plugin / "agents").glob("*.md")):
        stated = re.search(r"(?m)^name: *(\S+) *$", path.read_text(encoding="utf-8"))
        if stated is None or run_log._group(stated, 1) != path.stem:
            found.append(path.name)
    return found


@contextlib.contextmanager
def _lock(path: Path) -> Iterator[None]:
    held = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(held, fcntl.LOCK_EX)
        yield
    finally:
        os.close(held)


def _answer(done: subprocess.CompletedProcess[str]) -> tuple[str, str, int]:
    return done.stdout, done.stderr, done.returncode


class Suite:
    def __init__(self, base: Path) -> None:
        self.base = base
        self.failures = 0
        self.said: list[str] = []

    def check(self, label: str, held: bool, why: object = "") -> None:
        self.said.append(f"  {'ok  ' if held else 'FAIL'} {label}" + ("" if held else f" -- {why}"))
        self.failures += 0 if held else 1

    def timeline(self) -> None:
        self.said.append("an issue from its start to its merge:")
        world = World(self.base, "timeline")
        world.note("s1", world.root, "PostToolUse", tool_name="Skill",
                   tool_input={"skill": "mjolnir:start"})
        world.script("s1", world.root, "early")
        world.claims("s1", "7")
        tree = world.tree("7")
        world.script("s1", tree, "fail")
        world.hook("s1", tree, "PreToolUse", plant="deny")
        world.hook("s1", tree, "PreToolUse")
        world.hook("s1", tree, "PreToolUse")
        world.script("s1", tree, "slow")
        world.note("s1", tree, "SubagentStart", agent_id="a1", agent_type="mjolnir:critic")
        world.note("s1", tree, "SubagentStop", agent_id="a1", agent_type="mjolnir:critic")
        world.note("s1", tree, "PreToolUse", tool_name="AskUserQuestion", tool_use_id="q1")
        time.sleep(1.5)
        world.note("s1", tree, "PostToolUse", tool_name="AskUserQuestion", tool_use_id="q1")
        world.note("s1", tree, "UserPromptExpansion", command_name="mjolnir:finish")
        shown = world.show("7")
        steps = _section(shown, "Steps")
        order = [next((at for at, one in enumerate(steps) if what in one), -1) for what in
                 ("skill   start", "worker.py ", "worker.py fail", "guard.py guard", "worker.py slow",
                  "agent   critic", "skill   finish")]
        self.check("skills, scripts, agents and refusals stand in order",
                   -1 not in order and order == sorted(order), shown)
        self.check("⛔ a planted failure is marked, with its exit",
                   any(one.startswith("!") and "worker.py fail" in one and "failed (exit 2)" in one
                       for one in steps), shown)
        self.check("⛔ a planted refusal is marked, with the rule it cites",
                   any(one.startswith("!") and "guard.py guard" in one
                       and f"refused, by: {HEADING}" in one for one in steps), shown)
        longest = _section(shown, "Longest steps")
        lasted = [float(one.split()[0]) for one in longest]
        self.check("⛔ a planted slow step is among the longest, longest first, and a wait is not",
                   any("worker.py slow" in one for one in longest)
                   and lasted == sorted(lasted, reverse=True) and lasted[0] >= SLOW
                   and not any("question" in one for one in longest)
                   and any("question" in one for one in _section(shown, "Waits")), shown)
        self.check("a skill's end is said to be inferred",
                   any("skill   start" in one and "end inferred" in one for one in steps), shown)
        self.check("a call before the claim is said to be",
                   sum("(before the claim)" in one for one in steps) == 2, shown)
        self.check("hooks that passed are counted and not listed",
                   any("2 call(s)" in one for one in _section(shown, "Hooks that passed")), shown)
        self.check("nothing is reported missing from a whole log",
                   "no missing or damaged record" in shown, shown)

    def killed(self) -> None:
        self.said.append("a call that never ended:")
        world = World(self.base, "killed")
        world.claims("s1", "7")
        tree = world.tree("7")
        world.killed("s1", tree, hook=False)
        world.killed("s1", tree, hook=True)
        world.note("s1", tree, "SubagentStart", agent_id="a1", agent_type="mjolnir:critic")
        steps = _section(world.show("7"), "Steps")
        for name in ("worker.py hang", "guard.py guard"):
            self.check(f"⛔ a killed `{name}` is shown as never ended",
                       any(one.startswith("!") and name in one and "started, never ended" in one
                           for one in steps), steps)
        self.check("⛔ and an agent with no stop as having no end",
                   any("critic" in one and "started, no end recorded" in one for one in steps),
                   steps)
        for mark in (world.month() / "open").iterdir():
            mark.unlink()
        self.check("a log keeping no start loses both, which the lines above would redden on",
                   not any("never ended" in one for one in _section(world.show("7"), "Steps")))

    def issues(self) -> None:
        self.said.append("which issue a call is for:")
        world = World(self.base, "issues")
        world.claims("s1", "7")
        world.claims("s3", "8")
        seven, eight = world.tree("7"), world.tree("8")
        world.script("s1", seven, "one")
        world.script("s3", eight, "other")
        world.claims("s1")
        world.claims("s2", "7")
        world.script("s2", seven, "two")
        shown = world.show("7")
        self.check("⛔ two sessions on one issue are one timeline",
                   "s1  " in shown and "s2  " in shown, shown)
        self.check("⛔ two issues at once share no line",
                   "s3" not in shown and "s1" not in world.show("8") and "s3" in world.show("8"),
                   shown)
        world.script("s4", world.root, "none")
        self.check("a call before any claim says it has no issue",
                   world.lines("s4")[0].get("item") == "", world.lines("s4"))
        world.claims("s6", "7")
        world.script("s6", seven, "landed")
        shutil.rmtree(seven)
        world.script("s6", world.root, "after")
        world.note("s6", world.root, "PostToolUse", tool_name="Skill",
                   tool_input={"skill": "mjolnir:start"})
        world.script("s6", world.root, "next")
        world.claims("s6", "7", "8")
        shutil.rmtree(seven)
        world.script("s6", eight, "taken")
        self.check("⛔ what follows a landing is that issue's until the session starts another",
                   [one.get("item") for one in world.lines("s6")] == ["7", "7", "", "", "8"]
                   and "start" in world.show("8"), world.lines("s6"))
        world.claims("s5", "7", "8")
        world.script("s5", world.root, "between")
        world.script("s5", eight, "inside")
        self.check("⛔ one of several claims is never picked by guess, and the tree decides",
                   [one.get("item") for one in world.lines("s5")] == ["", "8"], world.lines("s5"))

    def names(self) -> None:
        self.said.append("what never goes in:")
        world = World(self.base, "names")
        world.claims("s1", "7")
        tree = world.tree("7")
        inside = tree / MARKER
        inside.mkdir()

        def every(one: World) -> None:
            for argv in ((MARKER,), (MARKER.lower(),), ("refuse", MARKER), ("raise",)):
                one.script("s1", inside if one is world else one.tree("7"), *argv)
            for plant in ("deny", "block", "raise", "loud"):
                one.hook("s1", tree if one is world else one.tree("7"), "PreToolUse", plant=plant,
                         tool_input={"command": MARKER, "file_path": f"/{MARKER}"})

        every(world)
        world.note("s1", tree, "UserPromptExpansion", command_name=MARKER, prompt=MARKER)
        world.note("s1", tree, "UserPromptSubmit", prompt=MARKER)
        world.note("s1", tree, "PostToolUse", tool_name="Skill", tool_input={"skill": MARKER})
        world.note("s1", tree, "SubagentStart", agent_id=f"{MARKER} x", agent_type=MARKER)
        world.note("s1", tree, "Stop", last_assistant_message=MARKER)
        world.hook("s1", tree, MARKER, plant="deny")
        kept = _bytes_under(world.runs).lower()
        self.check("⛔ a marker in a prompt, command, output, path, error, argument, skill or agent "
                   "is in no byte of the store", MARKER.lower().encode() not in kept, kept[:900])
        self.check("⛔ nor in what `show` prints", MARKER.lower() not in world.show("7").lower())
        lines = world.lines("s1")
        self.check("and each of those calls is recorded", len(lines) == 14, len(lines))
        self.check("a line has the stated fields and no others",
                   all(set(one) == set(run_log.FIELDS) for one in lines))
        self.check("a name outside the shipped tree is `unnamed`",
                   sum(one.get("name") == run_log.UNNAMED for one in lines) == 3,
                   [one.get("name") for one in lines])
        planted = World(self.base, "names-planted")
        planted.claims("s1", "7")
        copied = planted.scripts / "run_log.py"
        copied.write_text(copied.read_text(encoding="utf-8").replace(
            'record["reason"] = _reason(', 'record["reason"] = str('), encoding="utf-8")
        every(planted)
        self.check("⛔ a recorder that keeps a refusal's words is caught by the same reading",
                   MARKER.encode() in _bytes_under(planted.runs))

        port = os.fspath(HERE / "port.py")
        given = [run_log._script_name(port, words) for words in (
            ["--port", "host.runs.kind", "--invoke", "settle", "--argument", MARKER],
            ["--port", "host.runs.kind", "--invoke", MARKER.lower()],
            ["--invoke", "read_comments"])]
        self.check("an operation is named wherever it stands, and one nobody ships is not",
                   given == ["port.py --invoke settle", "port.py --invoke",
                             "port.py --invoke read_comments"], given)

    def versions(self) -> None:
        self.said.append("which Mjolnir a call ran:")
        commit = "a1b2c3d4" * 5
        for label, name, head, said in (
                ("its own repository gives the commit", "mjolnir", commit, "1.2.3+a1b2c3d4"),
                ("⛔ another repository's commit is never kept", "another", commit, "1.2.3"),
                ("an unreadable HEAD leaves the version alone", "mjolnir", "", "1.2.3")):
            top = self.base / f"version-{name}-{len(head)}"
            plugin = top / "plugins" / "mjolnir"
            World._file(plugin / ".claude-plugin" / "plugin.json", _json({"version": "1.2.3"}))
            World._file(top / ".claude-plugin" / "marketplace.json", _json(
                {"plugins": [{"name": name, "source": "./plugins/mjolnir"}]}))
            (top / ".git").mkdir()
            if head:
                World._file(top / ".git" / "HEAD", "ref: refs/heads/main\n")
                World._file(top / ".git" / "refs" / "heads" / "main", f"{head}\n")
            with mock.patch.object(run_log, "PLUGIN_ROOT", plugin):
                self.check(label, run_log.version() == said, run_log.version())

    def results(self) -> None:
        self.said.append("how a call ended:")
        world = World(self.base, "results")
        world.claims("s1", "7")
        tree = world.tree("7")
        for word in ("pass", "refuse", "fail", "answer", "raise", "no"):
            world.script("s1", tree, word)
        self.check("a script's result is read from its exit, and an exit of 1 is a refusal only "
                   "where the script says so",
                   [(one.get("result"), one.get("status")) for one in world.lines("s1")]
                   == [("passed", 0), ("refused", 1), ("failed", 2), ("answered", 3),
                       ("failed", 1), ("answered", 1)], world.lines("s1"))
        self.check("a refusal names the rule it cites",
                   world.lines("s1")[1].get("reason") == HEADING, world.lines("s1")[1])
        for event, plant in (("PreToolUse", "deny"), ("SubagentStop", "block"),
                             ("PreToolUse", "raise"), ("PreToolUse", "loud"),
                             ("Stop", "block"), ("PreToolUse", "")):
            world.hook("s2", tree, event, plant=plant)
        self.check("a hook's result is read from its answer, a stop it hands back among them",
                   [(one.get("result"), one.get("reason")) for one in world.lines("s2")]
                   == [("refused", HEADING), ("handed-back", "§ 23"), ("failed", ""),
                       ("message", ""), ("handed-back", "§ 23")], world.lines("s2"))
        stops = world.runs.parent / "stops"
        stops.mkdir()
        at = datetime.now(timezone.utc)
        (stops / f"{at:%Y-%m}.jsonl").write_text(_json(
            {"event": "handed", "id": "x-1", "at": at.isoformat(), "session": "s1", "turn": "t",
             "transcript": "", "arms": {"goal": ["open_goal"]}}) + "\n", encoding="utf-8")
        self.check("a hand-back only the `Stop` log holds is shown from there",
                   "handed-back, by: goal: open_goal" in world.show("7"), world.show("7"))
        with (stops / f"{at:%Y-%m}.jsonl").open("a", encoding="utf-8") as out:
            out.write('{"event": "handed", "id": \n')
        self.check("⛔ and a damaged line there is named",
                   "1 damaged line(s) in the `Stop` log" in world.show("7"), world.show("7"))
        world = World(self.base, "refused-question")
        world.claims("s1", "7")
        for name in ("q1", "q2"):
            world.note("s1", world.tree("7"), "PreToolUse", tool_name="AskUserQuestion",
                       tool_use_id=name)
        world.hook("s1", world.tree("7"), "PreToolUse", plant="deny", tool_use_id="q1")
        waits = _section(world.show("7"), "Waits")
        self.check("⛔ a question a guard refused is no wait, and one still open is",
                   len(waits) == 1 and "started, no end recorded" in waits[0], waits)

    def written(self) -> None:
        self.said.append("what the times say, over records written by hand:")

        def shown(name: str, *lines: tuple[str, str, str, str, str]) -> str:
            world = World(self.base, f"written-{name}")
            month = world.runs / "2026-12"
            (month / "open").mkdir(parents=True)
            (month / "s1.jsonl").write_text("".join(_json(
                {"n": number, "at": f"2026-12-01T10:{at}:00.000+00:00", "ms": 10, "kind": kind,
                 "name": called, "session": "s1", "item": item, "result": result, "status": 0,
                 "reason": "", "agent": "", "call": "", "event": ""}) + "\n"
                for number, (at, kind, called, item, result) in enumerate(lines, 1)),
                encoding="utf-8")
            (month / "s1.counts.json").write_text(
                _json({"lines": len(lines), "hooks": {}}), encoding="utf-8")
            return world.show("7")

        said = shown("turns", ("00", "turn", "turn", "7", "started"),
                     ("05", "turn", "turn", "7", "ended"), ("30", "turn", "turn", "7", "ended"),
                     ("31", "turn", "turn", "7", "started"))
        self.check("⛔ time worked after a stop was handed back is no wait",
                   [one for one in _section(said, "Waits") if "1 min 00 s" in one] != []
                   and "26 min" not in said, said)
        said = shown("others", ("00", "script", "claim.py", "7", "passed"),
                     ("20", "script", "port.py", "", "refused"),
                     ("40", "script", "land.py", "7", "passed"))
        self.check("⛔ a stretch holding records of no issue says so, and how many are refusals",
                   "1 record(s) that name no issue or another one, 1 of them" in said, said)

    def same_answer(self) -> None:
        self.said.append("the answer without a log:")
        shapes = ("writable", "file", "closed", "damaged", "missing")
        answers: dict[str, list[tuple[str, str, int]]] = {}
        for shape in shapes:
            world = World(self.base, f"same-{shape}")
            if shape != "missing":
                world.claims("s1", "7")
            tree = world.tree("7")
            if shape == "file":
                world._file(world.runs, "a file where the store would be\n")
            if shape == "closed":
                world.runs.mkdir(parents=True)
                world.runs.chmod(0o500)
            if shape == "damaged":
                world.script("s1", tree, "pass")
                for path in world.month().glob("s1*"):
                    path.write_bytes(b"\xff{ not a record")
            if shape == "missing":
                (tree / ".claude" / "mjolnir.yaml").unlink()
                (world.scripts / "run_log.py").write_text(
                    "def run(path, call):\n    return call()\n", encoding="utf-8")
            took = [_answer(world.script("s1", tree, word))
                    for word in ("pass", "refuse", "answer", "raise")]
            took += [_answer(world.hook("s1", tree, "PreToolUse", plant=plant))
                     for plant in ("deny", "", "raise")]
            answers[shape] = [(out, self._bare(err), code) for out, err, code in took]
            if shape == "closed":
                world.runs.chmod(0o700)
        for shape in shapes:
            if shape == "missing":
                continue
            self.check(f"⛔ a log that is {shape} gives the output, error and exit of no log at all",
                       answers[shape] == answers["missing"], (answers[shape], answers["missing"]))
        world = World(self.base, "streams")
        world.claims("s1", "7")
        for closed in (True, False):
            ends = [self._without(world, session, closed) for session in ("", "s1")]
            self.check("⛔ and so does one kept while "
                       + ("the error stream is closed" if closed else "nobody reads the output"),
                       ends[0] == ends[1], ends)
        world = World(self.base, "locked")
        world.claims("s1", "7")
        tree = world.tree("7")
        world.script("s1", tree, "pass")
        plain = _answer(world.script("s1", tree, "refuse"))
        with _lock(world.month() / "s1.jsonl"):
            held = _answer(world.script("s1", tree, "refuse"))
            world.hook("s1", tree, "PreToolUse")
        self.check("⛔ a held lock changes no answer", held == plain, (held, plain))
        clock = _Clock()
        with _lock(world.month() / "s1.jsonl"), mock.patch.object(run_log, "time", clock):
            kept = run_log._append(world.month(), "s1", {}, True)
        self.check("⛔ and is waited for no longer than stated",
                   not kept and run_log.LOCK_SECONDS <= clock.now
                   <= run_log.LOCK_SECONDS + 2 * run_log.LOCK_STEP, (kept, clock.now))
        shown = world.show("7")
        self.check("and what was recorded meanwhile is still shown",
                   sum("worker.py refuse" in one for one in _section(shown, "Steps")) == 2
                   and "1 call(s)" in shown, shown)

    @staticmethod
    def _without(world: World, session: str, closed: bool) -> tuple[bytes, int]:
        reads, writes = os.pipe()
        if not closed:
            os.close(reads)
        words = f"exec {shlex.quote(sys.executable)} {shlex.quote(str(world.scripts))}/worker.py bare"
        code = subprocess.run(["sh", "-c", words + (" 2>&-" if closed else "")],
                              cwd=world.tree("7"), env=world._environment(session), check=False,
                              stdin=subprocess.DEVNULL, stdout=writes,
                              stderr=subprocess.DEVNULL).returncode
        os.close(writes)
        said = b""
        if closed:
            said = os.read(reads, 1000)
            os.close(reads)
        return said, code

    @staticmethod
    def _bare(err: str) -> str:
        return "\n".join(one for one in err.splitlines() if not one.startswith("  "))

    def damage(self) -> None:
        self.said.append("a log that lost something:")

        def planted(name: str) -> tuple[World, Path]:
            world = World(self.base, f"damage-{name}")
            world.claims("s1", "7")
            for word in ("one", "two", "three"):
                world.script("s1", world.tree("7"), word)
            return world, world.month() / "s1.jsonl"

        world, path = planted("cut")
        path.write_bytes(path.read_bytes()[:-40])
        world.script("s1", world.tree("7"), "after")
        shown = world.show("7")
        self.check("⛔ a line cut short is named, and costs itself alone",
                   "1 damaged line(s)" in shown and "record(s) missing" not in shown
                   and len(_section(shown, "Steps")) == 3, shown)
        for name, keep in (("middle", (0, 2)), ("end", (0, 1))):
            world, path = planted(name)
            lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
            path.write_text("".join(lines[at] for at in keep), encoding="utf-8")
            self.check(f"⛔ a line gone from the {name} is named",
                       "1 record(s) missing" in world.show("7"), world.show("7"))
        world, path = planted("gone")
        path.unlink()
        self.check("⛔ a file that is gone is named", "its file for" in world.show("7")
                   and "is gone" in world.show("7"), world.show("7"))
        world, path = planted("counts")
        path.with_name("s1.counts.json").write_text("{", encoding="utf-8")
        self.check("⛔ and counts that do not read, before and after the next call",
                   "missing or damaged" in world.show("7")
                   and world.script("s1", world.tree("7"), "after").returncode == 0
                   and "missing or damaged" in world.show("7"), world.show("7"))
        world, path = planted("open")
        shutil.rmtree(world.month() / "open")
        world.script("s1", world.tree("7"), "refuse")
        self.check("⛔ a call is recorded where the directory of started calls is gone",
                   "worker.py refuse" in world.show("7"), world.show("7"))
        world, path = planted("claimed")
        world.claims("s2", "7")
        self.check("a session that claimed the issue and left no record is named",
                   "session s2 claimed the issue" in world.show("7"), world.show("7"))
        world, path = planted("silent")
        records = world.lines("s1")
        records[0]["at"] = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        path.write_text("".join(_json(one) + "\n" for one in records), encoding="utf-8")
        self.check("a stretch nothing covers is named and not read as idle",
                   "nothing but passing hooks" in world.show("7"), world.show("7"))
        world._file(self.base / "damage-file" / "repository" / ".git" / "HEAD", "")
        world.runs.rename(world.runs.with_name("moved"))
        world.runs.write_text("no directory\n", encoding="utf-8")
        self.check("⛔ a store that cannot be read is said to be, with exit 1",
                   _run_timeline.timeline(str(world.root), "7")[1] == 1)

    def silent(self) -> None:
        self.said.append("the hook arm:")
        world = World(self.base, "silent")
        world.claims("s1", "7")
        tree = world.tree("7")
        said = [world.note("s1", tree, event, tool_name=tool) for event, tool in (
            ("SubagentStart", ""), ("SubagentStop", ""), ("UserPromptExpansion", ""),
            ("UserPromptSubmit", ""), ("Stop", ""), ("StopFailure", ""), ("Other", ""),
            ("PreToolUse", "AskUserQuestion"), ("PostToolUse", "AskUserQuestion"),
            ("PostToolUse", "Skill"))]
        self.check("⛔ `note` prints nothing on any event it takes", set(said) == {""}, said)
        for agent in sorted((PLUGIN / "agents").glob("*.md")):
            world.note("s2", tree, "SubagentStart", PLUGIN, agent_id=agent.stem,
                       agent_type=f"mjolnir:{agent.stem}")
            world.note("s2", tree, "SubagentStop", PLUGIN, agent_id=agent.stem,
                       agent_type=f"mjolnir:{agent.stem}")
        named = {(one.get("name"), one.get("result")) for one in world.lines("s2")}
        self.check("⛔ every shipped agent's start and end is recorded under its name",
                   named == {(agent.stem, result) for agent in (PLUGIN / "agents").glob("*.md")
                             for result in ("started", "ended")}, named)

    def coverage(self) -> None:
        self.said.append("what is shipped:")
        self.check("⛔ every shipped script, hook event and agent leaves a record",
                   uncovered(PLUGIN) == [], uncovered(PLUGIN))
        copied = self.base / "shipped"
        for part in ("scripts", "hooks", "agents", "skills"):
            shutil.copytree(PLUGIN / part, copied / part,
                            ignore=_caches)
        carrier = copied / "hooks" / "hooks.json"
        text = carrier.read_text(encoding="utf-8")
        (copied / "scripts" / "planted.py").write_text(
            'import sys\nif __name__ == "__main__":\n    sys.exit(0)\n', encoding="utf-8")
        judging = (PLUGIN / "scripts" / "_planted_sessions.py").read_text(encoding="utf-8")
        self.check("a criterion's test leaves its record through what judges it",
                   "return run_log.run(str(sys.modules[\"__main__\"].__file__)," in judging)
        self.check("⛔ a new script without the wrapper reddens it",
                   uncovered(copied) == ["planted.py"], uncovered(copied))
        (copied / "scripts" / "planted.py").rename(copied / "scripts" / "_planted_suite.py")
        self.check("⛔ and a new test file run as a command without it",
                   uncovered(copied) == ["_planted_suite.py"], uncovered(copied))
        (copied / "scripts" / "_planted_suite.py").rename(
            copied / "scripts" / "adapters" / "_planted_suite.py")
        self.check("⛔ in a package of the scripts too",
                   uncovered(copied) == ["_planted_suite.py"], uncovered(copied))
        (copied / "scripts" / "adapters" / "_planted_suite.py").unlink()
        carrier.write_text(text.replace("scripts/window.py", "scripts/absent.py"),
                           encoding="utf-8")
        self.check("⛔ and a hook on a script that is not shipped",
                   uncovered(copied) == ["absent.py"], uncovered(copied))
        carrier.write_text(text.replace('scripts/run_log.py", "note"', 'scripts/run_log.py", "x"'),
                           encoding="utf-8")
        self.check("⛔ and each event the hook arm is no longer registered on",
                   uncovered(copied) == [f"note on {event}" for event in NOTED], uncovered(copied))
        carrier.write_text(text.replace('"args": ["${CLAUDE_PLUGIN_ROOT}/scripts/live.py", "guard"]',
                                        '"note": "stated in the command alone"'), encoding="utf-8")
        self.check("⛔ and a hook that names its script where it cannot be read",
                   uncovered(copied) == ["a hook on PreToolUse naming no script"],
                   uncovered(copied))
        carrier.write_text(text, encoding="utf-8")
        (copied / "agents" / "planted.md").write_text("---\nname: other\n---\n", encoding="utf-8")
        self.check("⛔ and an agent whose name is not its file's",
                   uncovered(copied) == ["planted.md"], uncovered(copied))

    def store(self) -> None:
        self.said.append("the store:")
        import _record_store as record_store  # noqa: PLC0415 -- where records are kept

        world = World(self.base, "store")
        world.claims("s1", "7")
        for number in range(1, run_log.KEEP_MONTHS + 1):
            (world.runs / f"2001-{number:02d}").mkdir(parents=True)
        (world.runs / "notes").mkdir()
        world.script("s1", world.tree("7"), "one")
        left = sorted(one.name for one in world.runs.iterdir())
        self.check("it stands beside the other records",
                   world.runs == world.root / ".git" / record_store.RECORDS / run_log.KIND
                   and (world.month() / "s1.jsonl").is_file())
        trees = (world.root, world.tree("7"))
        places = [run_log._places(str(cwd), "s 1/x") for cwd in trees]
        self.check("and what a session claimed is read where `holder.py` keeps it",
                   [one[1] if one else None for one in places]
                   == [holder.sessions_path(cwd, "s 1/x") for cwd in trees]
                   and run_log._places(str(self.base), "s") is None, places)
        self.check("a new month drops the oldest and nothing of another name",
                   "2001-01" not in left and "2001-02" in left and "notes" in left
                   and len(left) == run_log.KEEP_MONTHS + 1, left)
        tree = world.tree("7")
        crowd = [subprocess.Popen(
            [sys.executable, str(world.scripts / "worker.py"), "fail"], cwd=tree,
            env=world._environment("s1"), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL) for _one in range(12)]
        for child in crowd:
            child.wait()
        shown = world.show("7")
        self.check("calls that end together lose no record",
                   sum("worker.py fail " in one for one in _section(shown, "Steps")) == 12
                   and "no missing or damaged record" in shown, shown)
        (tree / ".claude" / "mjolnir.yaml").unlink()
        (world.root / ".claude" / "mjolnir.yaml").unlink()
        before = _bytes_under(world.runs)
        world.script("s1", tree, "one")
        world.hook("s1", tree, "PreToolUse", plant="deny")
        self.check("a project stating no configuration keeps nothing",
                   _bytes_under(world.runs) == before)
        rule = (PLUGIN / "config" / "schema" / "14-s11-session-context.md").read_text(
            encoding="utf-8")
        flat = re.sub(r"\s+", " ", rule)
        stated = [one for one in ("`run_log.run`", "`run_log.py note`", "`run_log.py show`",
                                  "six months",
                                  f"at most {run_log.LOCK_SECONDS} s") if one not in flat]
        self.check("the surface states what writes it, what reads it, how long it is kept and how "
                   "long it is waited for", stated == [] and flat.count("`run_log.run`") == 1,
                   stated)


def _ran(group: Callable[[Suite], None], base: Path) -> Suite:
    suite = Suite(base)
    group(suite)
    return suite


def self_test() -> int:
    groups: Sequence[Callable[[Suite], None]] = (
        Suite.timeline, Suite.killed, Suite.issues, Suite.names, Suite.versions, Suite.results, Suite.same_answer,
        Suite.written,
        Suite.damage, Suite.silent, Suite.coverage, Suite.store)
    failures = 0
    with tempfile.TemporaryDirectory(prefix="run-log-") as scratch, \
            ThreadPoolExecutor(max_workers=4) as pool:
        running = [pool.submit(_ran, group, Path(scratch)) for group in groups]
        for one in running:
            suite = one.result()
            print("\n".join(suite.said) + "\n")
            failures += suite.failures
    if failures:
        print(f"{failures} check(s) failed.")
        return 1
    print("All checks held.")
    return 0


if __name__ == "__main__":
    sys.exit(run_log.run(__file__, self_test))
