#!/usr/bin/env python3
"""The self-test of `_selection.py`, `_reuse.py` and `base_runs.py`: which checks a change runs,
which passed result stands at a later commit, and what a check red on the base holds.

Usage:
    _selection_suite.py --self-test
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from typing import Callable

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import _reads as reads  # noqa: E402
import _reuse as reusing  # noqa: E402
import _selection as selecting  # noqa: E402
import base_runs  # noqa: E402
import config as reader  # noqa: E402
import host_checks  # noqa: E402
import land  # noqa: E402
import local_checks  # noqa: E402

BRANCH = "feature/1-a-change"
EXAMPLES = os.path.join(HERE, "../config/examples")
PUSHES: tuple[str, ...] = ("push -> main",)
FILES = {
    "tool.py": "TOOL = 1\n", "user.py": "import tool\nimport leaf\n", "bare.py": "import tool\n",
    "leaf.py": "LEAF = 1\n", "far.py": "import bare\n", "guard.txt": "a guard\n",
    "settings.yaml": "one: 1\n", "notes.txt": "nobody reads this\n",
    "a/twin.py": "A = 1\n", "b/twin.py": "B = 1\n",
}
WATCHED: dict[str, tuple[list[str], list[str]]] = {
    "Tool": (["tool.py"], []),
    "User": (["user.py", "settings.yaml"], ["tool.py", "leaf.py", "a/twin.py"]),
    "Far": (["far.py", "bare.py"], ["tool.py"]),
    "Leaf": (["leaf.py"], []),
    "Twin": (["a/twin.py", "b/twin.py"], []),
}
ALWAYS = "Always"
EVERY = sorted([*WATCHED, ALWAYS])


def _entry(name: str, pushes: tuple[str, ...] = PUSHES, lists: bool = True) -> reader.Block:
    if name == ALWAYS or not lists:
        return local_checks.a_check(name, f"echo {name}", triggers=["pull_request -> *", *pushes])
    read, reached = WATCHED[name]
    stated: reader.Block = {"trigger": "pull_request -> *", "paths": [*read]}
    if reached:
        stated["imports"] = [*reached]
    return local_checks.a_check(name, f"echo {name}", triggers=[stated, *pushes])


def _project(where: str, *, mode: str | None = "radius", levels: str = "read",
             checks: list[reader.Block] | None = None, more: reader.Block | None = None) -> str:
    host: reader.Block = {}
    if mode is not None:
        host["selection"] = {"mode": mode, "watched_by_all": ["guard.txt"],
                             "read_by_none": ["notes.txt"]}
    return local_checks.a_project(
        where, checks if checks is not None else [_entry(name) for name in EVERY], host,
        {"levels": {"radius": {
            "mode": levels, "guarded": ["guard.txt"], "irreversible": [],
            "uncounted": [".claude/**"], "dependents": {"small": 1, "large": 5}}}, **(more or {})}, FILES)


def _changed(root: str, *paths: str) -> str:
    local_checks.in_repository(root, "checkout", "-q", "-B", BRANCH, "main")
    for path in paths:
        local_checks.write_in(root, path, FILES.get(path, "") + "CHANGED = 2\n")
    local_checks.in_repository(root, "add", "-A")
    local_checks.in_repository(root, "commit", "-qm", "the change")
    return local_checks.in_repository(root, "rev-parse", "HEAD")


def _in(answer: reader.Block, state: str) -> list[str]:
    return sorted(name for check in local_checks.in_state(answer, state)
                  for name in reader.as_texts(check.get("names")))


COUNTS = "open(sys.argv[1], 'a').write('ran ')\nprint('executed 1')\n"
SCRIPTS = {
    ".gitignore": "__pycache__/\nlocal.txt\n",
    "reads.py": "import subprocess, sys\nimport helper\nopen('page.md').read()\n"
                "open('settings.yaml').read()\n"
                "subprocess.run([sys.executable, 'child.py'], check=True)\n" + COUNTS,
    "helper.py": "HELPER = 1\n", "child.py": "open('deep.txt').read()\n",
    "lists.py": "import os, sys\nassert os.listdir('folder')\n" + COUNTS
                + "if os.path.exists(sys.argv[1] + '.fails'):\n"
                  "    os.unlink(sys.argv[1] + '.fails')\n    sys.exit(1)\n"
                  "if os.path.exists(sys.argv[1] + '.opens'):\n    open('page.md').read()\n",
    "bare.py": "import subprocess, sys\n"
               "subprocess.run([sys.executable, 'child.py'], check=True, env={})\n" + COUNTS,
    "shell.py": "import subprocess, sys\nsubprocess.run(['cat', 'page.md'], check=True)\n" + COUNTS,
    "breaks.py": "import sys\n" + COUNTS + "sys.exit(1)\n",
    "seeks.py": "import sys\n" + COUNTS + "try:\n    open('local.txt').read()\n"
                "except OSError:\n    sys.exit(0)\nsys.exit(1)\n",
    "turns.py": "import os, sys\n" + COUNTS + "sys.exit(os.path.exists(sys.argv[1] + '.red'))\n",
    "page.md": "a page\n", "deep.txt": "deep\n", "folder/one.txt": "one\n",
    "listed.txt": "listed\n",
}


def _python_for(where: str) -> str:
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", where], check=True)
    python = os.path.join(where, "bin", "python3")
    subprocess.run([python, os.path.join(HERE, "_reads.py"), "--install"], check=True)
    return os.path.join(where, "bin")


def reuse_cases(check: local_checks.Check, scratch: str) -> None:
    told = os.path.join(scratch, "python-directory")
    first, second = (_python_for(os.path.join(scratch, name)) for name in ("one-py", "two-py"))
    packages = subprocess.run(
        [os.path.join(second, "python3"), "-c",
         "import sysconfig; print(sysconfig.get_paths()['purelib'])"],
        capture_output=True, text=True, check=True).stdout.strip()
    os.makedirs(os.path.join(packages, "another-1.0.dist-info"))

    def use(directory: str) -> None:
        local_checks.write_in(scratch, "python-directory", directory + "\n")

    names = {"Reads": "reads.py", "Lists": "lists.py", "Bare": "bare.py", "Shell": "shell.py"}

    def marker(name: str) -> str:
        return os.path.join(scratch, f"ran-{name}")

    def entries(command: Callable[[str], str]) -> list[reader.Block]:
        return [local_checks.a_check(name, command(name), triggers=(
            [{"trigger": "pull_request -> *", "paths": ["listed.txt", "lists.py"]}, *PUSHES]
            if name == "Lists" else ["pull_request -> *", *PUSHES])) for name in names]

    def plain(name: str) -> str:
        return f"python3 {names[name]} {marker(name)}"

    def project(where: str, checks: list[reader.Block], mode: str = "radius") -> str:
        use(first)
        root = _project(os.path.join(scratch, where), checks=checks, mode=mode, more={})
        for name, text in SCRIPTS.items():
            local_checks.write_in(root, name, text)
        config = os.path.join(root, ".claude/mjolnir.yaml")
        with open(config, encoding="utf-8") as handle:
            stated: reader.Value = json.load(handle)
        whole = reader.as_block(stated)
        whole["host"] = {**reader.as_block(whole["host"]), "local_environment": f"cat {told}"}
        local_checks.write_in(root, ".claude/mjolnir.yaml", json.dumps(whole))
        local_checks.commit_in(root, "app/more.txt", "more\n")
        local_checks.in_repository(root, "branch", "-f", "main", "HEAD")
        local_checks.in_repository(root, "push", "-q", "origin", "main")
        return root

    def times(name: str) -> int:
        try:
            with open(marker(name), encoding="utf-8") as handle:
                return len(handle.read().split())
        except FileNotFoundError:
            return 0

    root = project("reuse", entries(plain))
    local_checks.in_repository(root, "checkout", "-q", "-B", BRANCH, "main")
    local_checks.commit_in(root, "guard.txt", "the change\n")

    def pass_at(edited: str | None = None, *only: str) -> tuple[reader.Block, dict[str, int]]:
        before = {name: times(name) for name in names}
        if edited is not None:
            text = SCRIPTS.get(edited, FILES.get(edited, ""))
            count = local_checks.in_repository(root, "rev-list", "--count", "HEAD")
            local_checks.commit_in(root, edited, f"{text}# {count}\n")
        answer = local_checks.run(reader.load(root), root, [*only])
        return answer, {name: times(name) - before[name] for name in names}

    def reused(answer: reader.Block) -> list[str]:
        return sorted(name for one in reader.as_blocks(answer["checks"]) if "reused" in one
                      for name in reader.as_texts(one["names"]))

    answer, ran = pass_at()
    at = reader.as_text(answer["head"])
    check("a first pass runs every check", ran == {"Reads": 1, "Lists": 1, "Bare": 1, "Shell": 1}
          and reused(answer) == [], (ran, local_checks.report(answer)))
    why = {name: one.get("unwatched") for one in reader.as_blocks(answer["checks"])
           for name in reader.as_texts(one["names"])}
    check("a check that starts a program with no recorder is not recorded whole, and says why",
          why["Reads"] is None and why["Lists"] is None and "without the setting" in str(why["Bare"])
          and "`cat` ran in the tree" in str(why["Shell"]), why)

    answer, ran = pass_at("notes.txt")
    check("a commit that touches no file a check read keeps its result",
          ran == {"Reads": 0, "Lists": 0, "Bare": 1, "Shell": 1}
          and reused(answer) == ["Lists", "Reads"], (ran, reused(answer)))
    lines = local_checks.report(answer)
    check("the report names the checks not run again and the commit they passed at",
          any(line.startswith(f"Passed at {at[:12]} and not run again") and "Reads" in line
              and "Lists" in line for line in lines) and ": 2. " in lines[0], lines)
    check("the pass counts them, and the push is let go",
          reader.as_block(answer["pass"]).get("reused") == 2
          and local_checks.status_of(answer) == 0, answer["pass"])
    answer, _ran = pass_at("notes.txt")
    check("two commits on, the commit named is still the one it ran at",
          {one["reused"] for one in reader.as_blocks(answer["checks"]) if "reused" in one} == {at},
          answer["checks"])

    for edited, said in (("reads.py", "script"), ("helper.py", "module it imports"),
                         ("page.md", "document"), ("settings.yaml", "configuration file"),
                         ("deep.txt", "file a program it started reads")):
        answer, ran = pass_at(edited)
        check(f"a changed {said} runs the check again, and leaves the other",
              (ran["Reads"], ran["Lists"]) == (1, 0), (edited, ran))
    _answer, ran = pass_at("folder/two.txt")
    check("a file added to a folder a check lists runs it again", ran["Lists"] == 1, ran)
    local_checks.write_in(scratch, "ran-Lists.opens", "page.md\n")
    answer, ran = pass_at("notes.txt", "Lists")
    lines = [line for line in local_checks.report(answer) if "its list lacks" in line]
    check("a check that opens a file its list lacks fails and is not run a second time, and the "
          "report names the file",
          ran["Lists"] == 1 and _in(answer, local_checks.FAILED) == ["Lists"] and len(lines) == 1
          and "Lists opened files" in lines[0] and "it: page.md. " in lines[0], (ran, lines))
    local_checks.write_in(scratch, "ran-Lists.fails", "once\n")
    local_checks.commit_in(root, "notes.txt", "failing beside another\n")
    answer = local_checks.run(reader.load(root), root, ["Lists", "Bare"], at_once=2)
    check("one that failed beside another check and passes alone is held to its list too",
          not os.path.exists(marker("Lists") + ".fails")
          and _in(answer, local_checks.FAILED) == ["Lists"]
          and any("start it: page.md. " in line for line in local_checks.report(answer)),
          local_checks.report(answer))
    os.unlink(marker("Lists") + ".opens")
    local_checks.write_in(scratch, "ran-Lists.fails", "once\n")
    local_checks.commit_in(root, "notes.txt", "failing beside another, and opening nothing\n")
    answer = local_checks.run(reader.load(root), root, ["Lists", "Bare"], at_once=2)
    check("and one that opens nothing outside it passes",
          "Lists" in _in(answer, local_checks.PASSED)
          and not os.path.exists(marker("Lists") + ".fails"), local_checks.report(answer))
    answer, ran = pass_at("notes.txt")
    check("a result that passed only alone does not stand at a later commit", ran["Lists"] == 1
          and "Lists" in _in(answer, local_checks.PASSED), ran)
    _answer, ran = pass_at("listed.txt")
    check("a changed file of its list that it did not open runs it again",
          (ran["Reads"], ran["Lists"]) == (0, 1), ran)

    answer, ran = pass_at("notes.txt")
    _answer, ran = pass_at(None, "Reads")
    check("one named by `--check` runs, whatever stands",
          "Reads" in reused(answer) and ran["Reads"] == 1, ran)

    use(second)
    _answer, ran = pass_at("notes.txt")
    check("another Python, or another package in it, runs every check again",
          (ran["Reads"], ran["Lists"]) == (1, 1), ran)

    changed = entries(lambda name: f"{plain(name)} again")
    config = os.path.join(root, ".claude/mjolnir.yaml")
    with open(config, encoding="utf-8") as handle:
        stated: reader.Value = json.load(handle)
    whole = reader.as_block(stated)
    whole["host"] = {**reader.as_block(whole["host"]), "checks": [*changed]}
    local_checks.commit_in(root, ".claude/mjolnir.yaml", json.dumps(whole))
    answer, ran = pass_at()
    check("a changed command runs the check again",
          reused(answer) == [] and (ran["Reads"], ran["Lists"]) == (1, 1), ran)
    local_checks.in_repository(root, "checkout", "-q", "-B", "main")
    answer, ran = pass_at("notes.txt")
    check("a push to the base reuses nothing", reused(answer) == [] and ran["Reads"] == 1, ran)

    names.clear()
    names.update({"Breaks": "breaks.py", "Turns": "turns.py"})
    root = project("breaks", entries(plain))
    local_checks.in_repository(root, "checkout", "-q", "-B", BRANCH, "main")
    pass_at("guard.txt")
    answer, ran = pass_at("notes.txt")
    check("a failed result is never reused",
          ran["Breaks"] >= 1 and reused(answer) == ["Turns"], (ran, reused(answer)))
    local_checks.write_in(scratch, "ran-Turns.red", "red\n")
    pass_at(None, "Turns")
    os.unlink(marker("Turns") + ".red")
    answer, ran = pass_at("notes.txt")
    check("and a check that failed since gives up the result kept before it",
          reused(answer) == [] and ran["Turns"] == 1, (ran, reused(answer)))

    pass_at("notes.txt")
    local_checks.write_in(scratch, "ran-Turns.red", "red\n")
    local_checks.write_in(root, "notes.txt", "an edit not committed\n")
    over_an_edit = local_checks.run(reader.load(root), root, ["Turns"])
    os.unlink(marker("Turns") + ".red")
    answer, ran = pass_at("notes.txt")
    check("and so does one that failed over an edit not committed",
          _in(over_an_edit, local_checks.FAILED) == ["Turns"] and reused(answer) == []
          and ran["Turns"] == 1, (ran, reused(answer)))

    names.clear()
    names.update({"Seeks": "seeks.py"})
    root = project("seeks", entries(plain))
    local_checks.in_repository(root, "checkout", "-q", "-B", BRANCH, "main")
    local_checks.commit_in(root, "guard.txt", "the change\n")
    first_pass = local_checks.run(reader.load(root), root, [], in_a_clean_tree=True)
    local_checks.write_in(root, "local.txt", "here now\n")
    answer, ran = pass_at("notes.txt")
    check("a file of the repository that was absent in a clean tree, and is there now, runs the "
          "check that sought it again",
          _in(first_pass, local_checks.PASSED) == ["Seeks"] and reused(answer) == []
          and _in(answer, local_checks.FAILED) == ["Seeks"], (ran, answer["checks"]))

    names.clear()
    names.update({"Reads": "reads.py"})
    root = project("off", entries(plain), mode="none")
    local_checks.in_repository(root, "checkout", "-q", "-B", BRANCH, "main")
    pass_at("notes.txt")
    answer, ran = pass_at("notes.txt")
    kept = [name for name in os.listdir(os.path.dirname(reader.as_text(answer["record"])))
            if name.startswith("reuse-")]
    check("with the setting off nothing is kept or reused",
          ran == {"Reads": 1} and reused(answer) == [] and kept == [], (ran, kept))


def recorded_cases(check: local_checks.Check, scratch: str) -> None:
    tree = os.path.join(scratch, "recorded")
    own = os.path.join(tree, ".git")
    away = os.path.join(scratch, "elsewhere")
    os.makedirs(own)
    os.makedirs(away)
    local_checks.write_in(tree, "page.md", "a page\n")
    places = reusing.Places(tree, own)

    def by_time(processes: dict[str, list[tuple[object, ...]]], prefixes: tuple[str, ...] = (),
                libraries: tuple[str, ...] = (), at: reusing.Places = places,
                words: tuple[str, ...] = ()) -> reusing.Seen:
        with tempfile.TemporaryDirectory(dir=scratch) as folder:
            for name, facts in processes.items():
                with open(os.path.join(folder, f"{name}-a"), "w", encoding="ascii") as out:
                    out.writelines(ascii(fact) + "\n" for fact in facts)
            return reusing.Seen(folder, at, 7, [*prefixes], [*libraries], [*words])

    def seen(*facts: tuple[object, ...]) -> str | None:
        return by_time({"7": [(1, reads.START, "1"),
                              *((2 + place, *fact) for place, fact in enumerate(facts))]}).doubt

    def ran(at: str, *words: str) -> tuple[object, ...]:
        return (reads.RUN, words[0], [*words], at, [])

    page = os.path.join(tree, "page.md")
    kept: list[tuple[str, tuple[object, ...]]] = [
        ("a git command in a folder outside the repository", ran(away, "git", "log")),
        ("git sent to such a folder", ran(tree, "git", "-C", away, "commit")),
        ("a new repository made outside it", ran(tree, "git", "init", os.path.join(away, "new"))),
        ("the list of the tracked files", ran(tree, "git", "ls-files", "-z", "*.md")),
        ("where the repository is", ran(tree, "git", "rev-parse", "--show-toplevel")),
        ("a program that reads no file", ran(tree, "ps", "-p", "1")),
        ("a state file the run made itself", (reads.WROTE, os.path.join(own, "mjolnir/log")))]
    for name, fact in kept:
        check(f"{name} leaves the run recorded whole", seen(fact) is None, seen(fact))
    doubted: list[tuple[str, tuple[object, ...]]] = [
        ("a commit read by git", ran(tree, "git", "show", "HEAD:page.md")),
        ("the content of the tracked files", ran(tree, "git", "ls-files", "-s")),
        ("a file of it handed to a program outside", ran(away, "cat", page)),
        ("and named inside a longer word", ran(away, "sh", "-c", f"cat {page}")),
        ("and handed in the environment", (reads.RUN, "sh", ["sh"], away, [f"PAGE={page}"])),
        ("the repository's own state", (reads.READ, os.path.join(own, "HEAD"))),
        ("a Python that recorded nothing", (reads.PYTHON, "python3")),
        ("another machine", (reads.DOUBT, "it reached another machine")),
        ("a line cut short", ("",)),
        ("a value git reads from a file of settings",
         ran(tree, "git", "config", "--get", "remote.origin.url")),
        ("git sent to the repository by an option",
         ran(away, "git", f"--git-dir={own}", "show", "HEAD:page.md")),
        ("and by a setting", ran(away, "git", "-c", f"core.worktree={tree}", "status"))]
    for name, fact in doubted:
        check(f"{name} makes the run not recorded whole", seen(fact) is not None)
    state = os.path.join(own, "mjolnir/log")
    check("a state file read before the run wrote it is one the run depends on",
          seen((reads.READ, state), (reads.WROTE, state)) is not None)
    child: list[tuple[object, ...]] = [(2, reads.START, "7"), (3, reads.READ, state)]
    own_facts: list[tuple[object, ...]] = [(1, reads.START, "1"), (1, reads.PYTHON, "python3")]
    check("and so is one that a Python it started read before that, whichever is listed first",
          by_time({"7": [*own_facts, (4, reads.WROTE, state)], "8": child}).doubt is not None
          and by_time({"7": [*own_facts, (2, reads.WROTE, state)], "8": child}).doubt is None)

    asked: tuple[str, ...] = ("python3", "-S", "check.py")
    check("a Python it started does not stand for its own, where that one recorded nothing",
          by_time({"8": [(1, reads.START, "7", ["python3", "child.py"])]}, words=asked).doubt
          == reusing.UNREAD
          and by_time({"8": [(1, reads.START, "7", [*asked])]}, words=asked).doubt is None)

    prefix = os.path.join(scratch, "prefix")
    library = os.path.join(prefix, "lib")
    within = os.path.join(prefix, "src")
    installed = os.path.join(library, "site-packages/own.py")
    opened: list[tuple[object, ...]] = [
        (1, reads.START, "1"), (2, reads.READ, os.path.join(library, "json.py")),
        (3, reads.READ, installed), (4, reads.READ, os.path.join(within, "check.py"))]
    apart = reusing.Places(within, os.path.join(within, ".git"))
    found = by_time({"7": opened}, (prefix,), (library,), apart)
    check("a package in the Python and a repository under its prefix are inputs, and the standard "
          "library is not", found.doubt is None
          and found.read == {installed, os.path.join(within, "check.py")}, found.read)
    found = by_time({"7": [*opened, (5, reads.READ, os.path.join(within, ".git/HEAD"))]},
                    (prefix,), (library,), apart)
    check("and the state of a repository under that prefix is still a doubt",
          found.doubt is not None)

    def watched(*events: tuple[str, tuple[object, ...]]) -> reusing.Seen:
        with tempfile.TemporaryDirectory(dir=scratch) as folder:
            watch = reads.Watch(folder)
            for event, given in events:
                watch.hook(event, given)
            return reusing.Seen(folder, places, os.getpid(), [])

    append = ("open", (state, "a", os.O_WRONLY | os.O_APPEND | os.O_CREAT))
    read_back = ("open", (state, "r", os.O_RDONLY))
    check("a file opened to append is not one the run made",
          watched(append).doubt is None and watched(append, read_back).doubt is not None)
    check("one it emptied first is", watched(
        ("open", (state, "w", os.O_WRONLY | os.O_TRUNC | os.O_CREAT)), read_back).doubt is None)
    module, linked = os.path.join(tree, "fast.so"), os.path.join(tree, "linked.so")
    apart_seen = watched(("open", (page, "r", os.O_RDONLY)), ("cpython.run_file", (module,)),
                         ("import", ("fast", linked, None, None, None)))
    check("a file it opens, a script it runs and a module it loads are told apart",
          (apart_seen.opened, apart_seen.ran, apart_seen.read) == ({page}, {module}, {page, module, linked}),
          (apart_seen.opened, apart_seen.ran, apart_seen.read))
    check("a compiled module and a library it loads are inputs", {module, linked} <= watched(
        ("import", ("fast", module, None, None, None)), ("ctypes.dlopen", (linked,)),
        ("ctypes.dlopen", ("libc.dylib",))).read)
    for event in ("socket.connect", "socket.sendto", "socket.sendmsg"):
        check(f"`{event}` to another machine makes it not recorded whole, and to this one not",
              watched((event, (None, ("elsewhere", 53)))).doubt is not None
              and watched((event, (None, ("127." + "0.0.1", 53)))).doubt is None)
    with tempfile.TemporaryDirectory(dir=scratch) as folder:
        watch = reads.Watch(folder)
        os.environ["PLANTED_PAGE"] = page
        try:
            watch.hook("subprocess.Popen", ("/bin/sh", ["sh", "-c", "cat"], away, None))
        finally:
            del os.environ["PLANTED_PAGE"]
        said = reusing.Seen(folder, places, os.getpid(), []).doubt
    check("a path the check put into its own environment counts as handed over",
          "was handed a path" in str(said), said)


def base_cases(check: local_checks.Check, scratch: str) -> None:
    shared: reader.Block = {
        "workflow": "Shared", "triggers": ["pull_request -> *", *PUSHES],
        "jobs": [{"job": "all", reader.STEP: name, "mirrors": f"echo {name}",
                  reader.WATCHES: {"paths": [f"{name.lower()}.py"]}} for name in ("Tool", "Leaf")]}
    root = _project(os.path.join(scratch, "base"), checks=[shared, _entry("User")])
    resolved = reader.load(root)
    sound = local_checks.in_repository(root, "rev-parse", "main")
    local_checks.in_repository(root, "checkout", "-q", "main")
    red = local_checks.commit_in(root, "tool.py", "TOOL = 'broken'\n")
    fix = _changed(root, "leaf.py")
    local_checks.in_repository(root, "checkout", "-q", "-B", "feature/2-apart", sound)
    apart = local_checks.commit_in(root, "leaf.py", "LEAF = 4\n")

    listed: list[reader.Value] = []
    at_head: list[reader.Value] = []
    steps: dict[str, dict[str, str]] = {}
    calls: list[list[str]] = []

    def a_run(ident: int, workflow: str, commit: str, concluded: str | None,
              attempt: int = 1) -> reader.Block:
        return {"databaseId": ident, "workflowName": workflow, "headSha": commit, "attempt": attempt,
                "status": "completed" if concluded else "in_progress", "conclusion": concluded}

    def host(args: list[str], _bound: int) -> tuple[int, str]:
        calls.append(args)
        if args[:2] == ["run", "list"]:
            whole = listed if "--branch" in args else at_head
            return 0, json.dumps(whole[:int(args[args.index("--limit") + 1])])
        if args[:2] == ["run", "view"] and args[2] not in steps:
            return 1, "no answer"
        if args[:2] == ["run", "view"]:
            ended: list[reader.Value] = [
                {"name": name, "status": "completed", "conclusion": concluded}
                for name, concluded in steps[args[2]].items()]
            jobs: reader.Block = {"jobs": [{"steps": ended}], "conclusion": "failure"}
            return 0, json.dumps(jobs)
        return 1, "refused"

    def held(head: str, on: str | None = None) -> list[str]:
        return base_runs.held(resolved, on or root, "main", head, host)

    listed[:] = [a_run(9, "User", red, None), a_run(8, "Shared", red, "failure"),
                 a_run(7, "User", sound, "success"), a_run(6, "Shared", sound, "success")]
    steps["8"] = {"Tool": "failure", "Leaf": "success"}
    found = base_runs.reading(resolved, root, "main", host)
    check("a check red on the base is named with the commit it is red at",
          [(one["check"], one["commit"]) for one in reader.as_blocks(found["red"])]
          == [("Tool", red)], found)
    check("a run not finished is named, and the finished one before it is read",
          [one["workflow"] for one in reader.as_blocks(found["unfinished"])] == ["User"], found)
    said = "\n".join(base_runs.report(found))
    check("the start's reply names the check, the commit and what is not finished",
          f"Tool, at {red[:12]}" in said and "holding nothing: User" in said, said)

    check("a change that does not contain the red commit is held",
          len(held(apart)) == 1 and "does not contain that commit" in held(apart)[0], held(apart))
    at_head[:] = [a_run(12, "Shared", fix, "failure")]
    steps["12"] = {"Tool": "failure", "Leaf": "success"}
    check("one that contains it and does not pass the check is held",
          len(held(fix)) == 1 and "has not passed at its head" in held(fix)[0], held(fix))
    steps["12"] = {"Tool": "success", "Leaf": "failure"}
    check("one that contains it and passes the check is not", held(fix) == [], held(fix))
    steps["12"] = {"Tool": "skipped", "Leaf": "success"}
    check("a check its head did not run is no pass", len(held(fix)) == 1, held(fix))
    at_head[:] = [a_run(12, "Shared", fix, None)]
    check("and neither is a run that has not finished", len(held(fix)) == 1, held(fix))
    check("a head this clone lacks is held, and named so",
          "is not in this clone" in held("a" * 40)[0], held("a" * 40))

    breaks = os.path.join(local_checks._store(resolved, root),  # noqa: SLF001
                          local_checks.BREAKS)
    with open(breaks, encoding="utf-8") as handle:
        recorded = handle.read().splitlines()
    check("each break is recorded once, by commit and check, however often it is read",
          len(recorded) == 1 and '"Tool"' in recorded[0] and red in recorded[0], recorded)

    merges: list[list[str]] = []

    def merged(head: str) -> dict[str, object]:
        def client(argv: Sequence[str], timeout: int) -> tuple[int, str]:
            args = list(argv)[1:]
            if args[:1] == ["api"]:
                change: reader.Block = {"head": {"sha": head}, "base": {"ref": "main"}}
                return 0, json.dumps(change)
            if args[:1] == ["pr"]:
                merges.append(args)
                state: reader.Block = {"state": "MERGED", "mergedAt": "x",
                                       "mergeCommit": {"oid": "b" * 40}}
                return 0, json.dumps(state)
            return host(args, timeout)

        merges.clear()
        args, landing = land.read(["--change", "OWNER/REPO#1", "--method", "squash", "--subject",
                                   "a change (#1)", "--no-item"])
        before = os.getcwd()
        os.chdir(root)
        try:
            return land.land(args, landing, client)
        finally:
            os.chdir(before)

    report = merged(apart)
    check("the merge is refused before anything is merged, naming the check",
          report["landed"] is False and report["exit"] == land.REFUSED and merges == []
          and "`Tool` is red on `main`" in str(report["refused"]), report)
    at_head[:] = [a_run(12, "Shared", fix, "success")]
    steps["12"] = {"Tool": "success", "Leaf": "success"}
    report = merged(fix)
    check("the fix is merged", report["landed"] is True and merges != [], report)

    listed.insert(0, a_run(10, "Shared", fix, "success"))
    check("a later green on the base ends the hold", held(apart) == [], held(apart))
    listed.insert(0, a_run(11, "Shared", fix, "cancelled"))
    check("a cancelled run there answers nothing, and the one before it stands",
          held(apart) == [], held(apart))
    listed[:] = [a_run(8, "Shared", red, "failure")]
    steps["8"] = {"Tool": "skipped", "Leaf": "skipped"}
    found = base_runs.reading(resolved, root, "main", host)
    check("a job that broke before its checks is red by its workflow's name, and a workflow with "
          "no finished run is named",
          [one["check"] for one in reader.as_blocks(found["red"])] == ["Shared"]
          and found["unknown"] == ["User"], found)
    try:
        base_runs.held(resolved, root, "main", apart, lambda _args, _bound: (1, "no answer"))
        unread = ""
    except base_runs.Unread as error:
        unread = str(error)
    check("a host that does not answer is named as not read", "were not read" in unread, unread)

    def names_red() -> list[object]:
        return [one["check"] for one in reader.as_blocks(
            base_runs.reading(resolved, root, "main", host)["red"])]

    steps["8"] = {"Tool": "failure", "Leaf": "success"}
    listed[:] = [a_run(8, "Shared", red, None, 2), a_run(7, "User", red, "success"),
                 a_run(6, "Shared", sound, "success")]
    check("a red run being made again still holds, by the attempt before it",
          names_red() == ["Tool"] and len(held(apart)) == 1, held(apart))
    listed[:] = [a_run(9, "Shared", fix, "failure"), a_run(8, "Shared", red, "failure"),
                 a_run(7, "User", red, "success")]
    steps["9"] = {"Tool": "failure", "Leaf": "skipped"}
    steps["8"] = {"Tool": "success", "Leaf": "failure"}
    check("a check the newest red run did not reach is read at the run before it",
          names_red() == ["Tool", "Leaf"], names_red())
    steps["9"] = {"Tool": "failure", "Leaf": "success"}
    check("and one that run settled is not", names_red() == ["Tool"], names_red())
    del steps["9"]
    try:
        names_red()
        unread = ""
    except base_runs.Unread as error:
        unread = str(error)
    check("a red run whose jobs were not read is a stop, and names no check",
          "run 9 was not read" in unread, unread)

    busy: list[reader.Value] = [a_run(1000 + n, "Another", sound, "success") for n in range(120)]
    steps["8"] = {"Tool": "success", "Leaf": "failure"}
    listed[:] = [*busy, a_run(8, "Shared", red, "failure"), a_run(7, "User", red, "success")]
    calls.clear()
    check("a workflow whose runs the newest listing does not hold is looked for further back, in "
          "one more listing", names_red() == ["Leaf"]
          and sum(one[:2] == ["run", "list"] for one in calls) == 2, calls)
    with open(breaks, "a", encoding="utf-8") as out:
        out.write('{"check": "Us')
    listed[:] = [a_run(5, "User", sound, "failure"), a_run(4, "Shared", sound, "success")]
    check("a line cut short in the record of breaks stops nothing",
          names_red() == ["User"], names_red())
    with open(breaks, encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    check("and the next break starts a line of its own", '"User"' in lines[-1]
          and lines[-1].startswith("{") and "Us" in lines[-2], lines[-2:])

    filtered = _project(os.path.join(scratch, "base-paths"), checks=[_entry("Tool"), local_checks.a_check(
        "Docs", "echo docs", triggers=["pull_request -> *", "push -> main"], paths=["docs/**"])])
    listed[:] = [a_run(3, "Docs", sound, "failure"), a_run(2, "Tool", sound, "success")]
    said_red = base_runs.reading(reader.load(filtered), filtered, "main", host)["red"]
    check("a workflow whose push is filtered by path is read too",
          [one["check"] for one in reader.as_blocks(said_red)] == ["Docs"], said_red)

    listed[:] = [a_run(8, "Shared", red, "failure"), a_run(7, "User", red, "success")]
    steps["8"] = {"Tool": "failure", "Leaf": "success"}
    config = os.path.join(root, ".claude/mjolnir.yaml")
    with open(config, encoding="utf-8") as handle:
        text = handle.read()
    widened = reader.load_text(text.replace('"tool.py"', '"tool.py", "leaf.py"'), root)
    check("a fix whose files do not start the check starts it once it adds them to its lists",
          "Tool" not in host_checks.selected(resolved, "Shared", "pull_request", "main", ["leaf.py"])
          and "Tool" in host_checks.selected(widened, "Shared", "pull_request", "main",
                                             ["leaf.py"])
          and "adds them to its lists" in held(apart)[0], held(apart))

    local_checks.in_repository(root, "checkout", "-q", "main")

    def client(argv: Sequence[str], timeout: int) -> tuple[int, str]:
        args = list(argv)
        if args[0] == "gh":
            return host(args[1:], timeout)
        ran = subprocess.run(args, capture_output=True, text=True)
        return ran.returncode, ran.stdout.strip()

    def locally(branch: str) -> str:
        _args, landing = land.read(["--local", branch, "--root", root, "--no-item"])
        return land.base_refusal(landing, root, client)

    check("a local merge onto the base is held as the host's is",
          "`Tool` is red on `main`" in locally("feature/2-apart"), locally("feature/2-apart"))
    calls.clear()
    _args, landing = land.read(["--change", "ANOTHER/REPO#1", "--method", "squash", "--subject",
                                "a change (#1)", "--no-item"])
    check("a change of a repository the project does not state is not read",
          land.base_refusal(landing, root, client) == "" and calls == [], calls)
    with open(os.path.join(EXAMPLES, "trello.yaml"), encoding="utf-8") as handle:
        several = handle.read()
    line = '        repo: "SITE_OWNER/SITE_REPO"\n'
    whole = reader.load_text(several.replace(line, line + "        selection: {mode: none}\n"),
                             scratch)
    view = base_runs.for_change(whole, "SITE_OWNER/SITE_REPO")
    check("where a project states several code roots, the change's own is the one read",
          line in several and view is not None and not base_runs.applies(view))

    off = _project(os.path.join(scratch, "base-off"), mode="none")
    calls.clear()
    check("with the setting off nothing is read and nothing is held",
          base_runs.held(reader.load(off), off, "main", apart, host) == []
          and base_runs.main(["read", "--root", off, "--skills-root", off], host) == 3
          and calls == [], calls)
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        status = base_runs.main(["read", "--root", root, "--skills-root", root], host)
    check("the start's command exits 1 where a check is red",
          status == 1 and "Red on `main`" in printed.getvalue(), printed.getvalue())


def self_test() -> int:
    failures = 0

    def check(name: str, ok: bool, detail: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        failures += 0 if ok else 1

    with tempfile.TemporaryDirectory() as scratch:
        root = _project(os.path.join(scratch, "on"))
        resolved = reader.load(root)

        def passed(*paths: str) -> tuple[reader.Block, list[str]]:
            _changed(root, *paths)
            answer = local_checks.run(resolved, root, [])
            return answer, _in(answer, local_checks.PASSED)

        for paths, radius, wanted in (
            (("leaf.py",), "small", ["Leaf"]),
            (("settings.yaml",), "small", ["User"]),
            (("notes.txt",), "small", []),
            (("tool.py",), "medium", ["Far", "Tool", "User"]),
            (("a/twin.py",), "medium", ["Twin", "User"]),
            (("guard.txt",), "large", [*WATCHED]),
        ):
            answer, ran = passed(*paths)
            spent = reader.as_block(answer.get("pass"))
            check(f"a {radius} change to {paths[0]} runs {', '.join(wanted) or 'no listed check'} "
                  "and the check that states no list",
                  ran == sorted([*wanted, ALWAYS]) and spent.get("radius") == radius,
                  (ran, spent))
            check("and names every other check as left out",
                  _in(answer, local_checks.LEFT_OUT) == sorted({*EVERY} - {*ran})
                  and spent.get("selected") == len(ran)
                  and spent.get("left_out") == len(EVERY) - len(ran), spent)
        check("the reason a change is large is named, and that nothing was left out",
              any(line.startswith("No check was left out: the change's radius is large")
                  and "guard.txt" in line for line in local_checks.report(answer)),
              local_checks.report(answer))

        answer, ran = passed("leaf.py")
        lines = local_checks.report(answer)
        said = [line for line in lines if "User" in line]
        check("the reply names a check left out with the radius and the reason, and says whether "
              "the pull request starts it",
              len(said) == 1 and "radius is small" in said[0] and "Not run" in said[0]
              and "its pull request starts it" in said[0], lines)
        check("and the number passed does not include it", ": 2. " in lines[0], lines[0])
        away = [line for line in lines if "Tool" in line]
        check("one the pull request does not start either is said so",
              len(away) == 1 and "does not start it either" in away[0], away)
        check("the push is let go with checks left out", local_checks.status_of(answer) == 0)

        named = local_checks.run(resolved, root, ["Tool"])
        check("a check left out and run by its name is shown with what it did",
              "Tool" in _in(named, local_checks.PASSED), _in(named, local_checks.PASSED))

        head = _changed(root, "leaf.py", "far.py")
        unread = local_checks.read_at(resolved, root, head, BRANCH)
        check("a commit no pass was taken at leaves nothing out",
              _in(unread, local_checks.LEFT_OUT) == []
              and _in(unread, local_checks.MISSING) == EVERY, unread)

        answer, ran = passed("leaf.py", "unheard-of.txt")
        check("a file in no list runs every check, and is named",
              ran == EVERY and "`unheard-of.txt`" in str(answer.get("everything")),
              answer.get("everything"))

        odd = _project(os.path.join(scratch, "odd"), checks=[
            *(_entry(name) for name in EVERY),
            local_checks.a_check("Odd", "echo Odd", triggers=[
                {"trigger": "pull_request -> *", "paths": ["app/[id]/page.tsx"]}, *PUSHES])])
        _changed(odd, "leaf.py")
        answer = local_checks.run(reader.load(odd), odd, [])
        check("a list with a pattern that cannot be read leaves nothing out, and is named",
              _in(answer, local_checks.LEFT_OUT) == []
              and "app/[id]/page.tsx" in str(answer.get("everything")), answer.get("everything"))

        _changed(root, "leaf.py")
        local_checks.write_in(root, "tool.py", "TOOL = 9\n")
        shown_plan = io.StringIO()
        with contextlib.redirect_stdout(shown_plan):
            local_checks.main(["plan", "--root", root, "--skills-root", root])
        printed_plan: reader.Value = json.loads(shown_plan.getvalue())
        answers = {reader.as_text(one.get("answer")) for one in
                   reader.as_blocks(reader.as_block(printed_plan).get("checks"))}
        check("a plan over a tree with an edit not committed leaves nothing out",
              answers == {local_checks.RUNS}, answers)
        local_checks.in_repository(root, "checkout", "-q", "--", "tool.py")

        head = _changed(root, "leaf.py")
        kept = selecting.reading_at(resolved, root, BRANCH, "no-such-ref", head)
        found = selecting.Selection(resolved, "main", ["leaf.py"], kept)
        check("a change git cannot answer for is not read as small",
              kept[selecting.RADIUS] != "small", kept)
        gone = selecting.Selection(resolved, "main", ["leaf.py"], None)
        check("a radius that was not read leaves nothing out",
              gone.whole is not None and gone.left_out(resolved.mirrors()[0][reader.WATCHES])
              is None and "not read" in str(gone.whole), (gone.whole, found.whole))

        import _record_store as record_store  # noqa: PLC0415
        import _research_store as research_store  # noqa: PLC0415
        import radius as radius_reader  # noqa: PLC0415

        directory = research_store.item_dir(record_store.record_store(resolved, root), root, "1")
        kept_reading: radius_reader.Reading = {
            "at": "plan", "radius": "large", "because": ["planted"], "files": [], "unread": [],
            "head": head}
        radius_reader.keep_reading(directory, kept_reading)
        larger = selecting.reading_at(resolved, root, BRANCH, "origin/main", head)
        check("the largest radius kept for the item of the branch stands",
              larger[selecting.RADIUS] == "large" and "issue 1" in str(larger["because"]), larger)
        local_checks.write_in(directory, radius_reader.RADIUS_FILE, "no reading")
        broken = selecting.reading_at(resolved, root, BRANCH, "origin/main", head)
        check("readings that cannot be read are no radius", broken[selecting.RADIUS] is None, broken)
        os.unlink(os.path.join(directory, radius_reader.RADIUS_FILE))

        def told(*paths: str) -> str | None:
            at = _changed(root, *paths)
            return selecting.told(resolved, root, BRANCH, "main", "origin/main", at, [*paths])

        check("the affected tests are told the radius, and `large` where nothing is left out",
              [told("leaf.py"), told("tool.py"), told("guard.txt"), told("unheard-of.txt")]
              == ["small", "medium", "large", "large"])

        off: list[tuple[str, Callable[[str], str]]] = [
            ("the setting absent", lambda where: _project(where, mode=None)),
            ("the setting `none`", lambda where: _project(where, mode="none")),
            ("no radius read", lambda where: _project(where, levels="none")),
            ("a check no push to the base starts", lambda where: _project(where, checks=[
                _entry(name, () if name == "Tool" else PUSHES) for name in EVERY])),
            ("a check whose push is for a release branch alone",
             lambda where: _project(where, checks=[
                 _entry(name, ("push -> release/*",) if name == "Tool" else PUSHES)
                 for name in EVERY])),
        ]
        plain = _project(os.path.join(scratch, "plain"), mode=None,
                         checks=[_entry(name, lists=False) for name in EVERY])
        _changed(plain, "leaf.py")
        today = local_checks.run(reader.load(plain), plain, [])
        for index, (name, planted) in enumerate(off):
            there = planted(os.path.join(scratch, f"off-{index}"))
            at = _changed(there, "leaf.py")
            stated = reader.load(there)
            answer = local_checks.run(stated, there, [])
            lines = [line for line in local_checks.report(answer)
                     if not line.startswith("No check was left out")]
            check(f"with {name}, every check runs and the reply is as today",
                  _in(answer, local_checks.PASSED) == EVERY
                  and lines[1:] == local_checks.report(today)[1:]
                  and "radius" not in reader.as_block(answer.get("pass")), lines)
            check("and nothing is kept off the pull request or told to the affected tests",
                  host_checks.kept_off(stated, "main", ["leaf.py"]) == []
                  and host_checks.workflows_kept_off(stated, "main", ["leaf.py"]) == []
                  and selecting.told(stated, there, BRANCH, "main", "origin/main", at,
                                     ["leaf.py"]) is None)

        check("a pull request to a branch no push covers leaves nothing out",
              host_checks.kept_off(resolved, "main", ["leaf.py"]) != []
              and host_checks.kept_off(resolved, "feature/other", ["leaf.py"]) == []
              and "feature/other" in str(host_checks.selection_for(resolved, "feature/other")
                                         ["because"]))
        _changed(root, "leaf.py")
        local_checks.in_repository(root, "checkout", "-q", "-B", "main")
        pushed = local_checks.planned(resolved, "main", "main", ["leaf.py"],
                                      {selecting.RADIUS: "small", selecting.BECAUSE: "planted"})
        check("a push to the base starts every check, whatever its radius",
              [one["answer"] for one in pushed] == [local_checks.RUNS] * len(EVERY), pushed)

        steps: list[reader.Value] = []
        for name in [*WATCHED, ALWAYS]:
            member: reader.Block = {"job": "all", reader.STEP: name, "mirrors": f"echo {name}"}
            if name != ALWAYS:
                read, reached = WATCHED[name]
                member[reader.WATCHES] = {"paths": [*read],
                                          **({"imports": [*reached]} if reached else {})}
            steps.append(member)
        grouped: reader.Block = {"workflow": "Shared", "triggers": ["pull_request -> *", *PUSHES],
                                 "jobs": steps}
        shared = _project(os.path.join(scratch, "shared"), checks=[grouped])
        head = _changed(shared, "leaf.py")

        def selected(*argv: str) -> tuple[int, str, str]:
            out, err = io.StringIO(), io.StringIO()
            before = os.getcwd()
            os.chdir(shared)
            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    status = host_checks.main(["--skills-root", shared, "selected", "--workflow",
                                               "Shared", *argv])
            finally:
                os.chdir(before)
            return status, out.getvalue().strip(), err.getvalue()

        order = [*WATCHED, ALWAYS]
        whole = f"checks={json.dumps(order)}"
        status, printed, _ = selected("--event", "pull_request", "--ref", "main", "--since",
                                      f"{head}^")
        check("a shared job picks the checks that read or reach what changed, "
              "and one that states no list",
              (status, printed) == (0, 'checks=["User", "Leaf", "Always"]'), printed)
        status, printed, _ = selected("--event", "push", "--ref", "main", "--since", f"{head}^")
        check("on a push it picks every check", (status, printed) == (0, whole), printed)
        status, printed, warned = selected("--event", "pull_request", "--ref", "main", "--since",
                                           "0" * 40)
        check("a change it cannot read picks every check, and says so",
              (status, printed) == (0, whole) and "was not read" in warned, (printed, warned))
        status, printed, _ = selected("--event", "pull_request", "--ref", "feature/other",
                                      "--since", f"{head}^")
        check("and one for a base no push covers picks every check",
              (status, printed) == (0, whole), printed)
        check("a workflow with no such step is a stop, not an empty choice",
              selected("--event", "push", "--ref", "main", "--workflow", "Nothing")[0] == 2)

        within = reader.load(shared)
        answer = local_checks.run(within, shared, [])
        check("a check that is a step is selected by its own lists",
              _in(answer, local_checks.PASSED) == ["Always", "Leaf"], answer.get("checks"))

        unmirrored = local_checks.a_check("Elsewhere", None, triggers=[
            {"trigger": "pull_request -> *", "paths": ["tool.py"]}, *PUSHES])
        quiet = _project(os.path.join(scratch, "quiet"),
                         checks=[unmirrored, *(_entry(name) for name in EVERY)])
        _changed(quiet, "leaf.py")
        answer = local_checks.run(reader.load(quiet), quiet, [])
        check("a check with no local command that the pull request leaves out is named as left out",
              "Elsewhere" in _in(answer, local_checks.LEFT_OUT), _in(answer, local_checks.LEFT_OUT))
        away = [line for line in local_checks.report(answer) if "Elsewhere" in line]
        check("and with the change's radius", len(away) == 1 and "radius is small" in away[0], away)
        _changed(quiet, "leaf.py", "unheard-of.txt")
        lines = local_checks.report(local_checks.run(reader.load(quiet), quiet, []))
        check("beside it the reply does not say that no check was left out",
              any("Elsewhere" in line for line in lines)
              and not any("No check was left out" in line for line in lines), lines)

        import local_tests  # noqa: PLC0415

        seen = os.path.join(scratch, "seen")
        suited = _project(os.path.join(scratch, "suited"), more={"test_tiers": {
            "carrier": "list", "tiers": [{
                "tier": "unit", "needs": [], "started": "automatic", "selects": "every case",
                "workflow": "Tool", "affected": {"command": "sh affected.sh"}}]}})
        local_checks.commit_in(suited, "affected.sh", f'echo "$MJOLNIR_RADIUS" > {seen}\n'
                                                      "echo executed 1\n")
        local_checks.in_repository(suited, "push", "-q", "origin", "HEAD:main")
        local_checks.in_repository(suited, "branch", "-f", "main", "HEAD")

        def heard(dirty: bool = False) -> str:
            _changed(suited, "leaf.py")
            if dirty:
                local_checks.write_in(suited, "tool.py", "TOOL = 3\n")
            local_tests.run(reader.load(suited), suited)
            with open(seen, encoding="utf-8") as handle:
                return handle.read().strip()

        check("the affected-tests command is told the radius over a commit, and none over an edited "
              "tree", [heard(), heard(dirty=True)] == ["small", ""])
        reuse_cases(check, os.path.realpath(scratch))
        recorded_cases(check, os.path.realpath(scratch))
        base_cases(check, scratch)

    print(f"{failures} failed" if failures else "every case holds")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
