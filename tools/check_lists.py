#!/usr/bin/env python3
"""Write and hold the lists that say which files each check of this repository watches.

`.claude/mjolnir.yaml` states them, by the plugin's rule *What a check watches, and the change that
starts only some of them*. Two readings make them: what a check's script imports, and what the
check was seen to open while it ran.

  * `paths`: the check's script, the script it tests, each module they reach that has no test of
    its own, each file the check opens, and the workflow file that runs it;
  * `imports`: each module they reach first that has a test of its own, and each script the check
    runs;
  * a file `watched_by_all` holds is in no list, but for the check's own script where nothing else
    is left to name;
  * a folder a check reads whole, and files of one name it reads in every folder, are written as a
    pattern;
  * a check that opens most of the repository gets no list, so it always runs, and neither does
    this one, which has to see a new file.

`write` adds what is missing and takes out what matches no tracked file, so an entry a person added
stays. For a list made anew, delete it and write. The filter of each workflow is written from the
lists, where the configuration turns the selection on. A file nothing reads is named and never
written: put it under `read_by_none`, or into a list.

Held, once a check states a list:

  * a list holds everything its script reaches by the rule above;
  * every tracked file is in a list, under `watched_by_all` or under `read_by_none`;
  * `watched_by_all` holds each file that makes a change large;
  * a test the change touched opens no file its list lacks. A pull request on the host reads this
    here, and the pass before a push reads it of every check it runs.

Usage:
    check_lists.py                      hold the lists
    check_lists.py --changed PATH...    hold them, and run the tests of these files
    check_lists.py write [--check NAME]...
                                        run each check, or those named, and write what it opened
    check_lists.py --self-test          assert each rule over a planted repository, then hold the
                                        lists

Exit status: 0 held or written, 1 a list lacks a file or a check could not be read, 2 the
repository could not be read.
"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, Iterable, List, NamedTuple, Optional, Sequence, Set, Tuple

import yaml

import affected_tests

sys.path.insert(0, os.path.join(affected_tests.ROOT, affected_tests.SCRIPTS))

import _reads as reads  # noqa: E402
import _reuse as reusing  # noqa: E402
import check_host_checks  # noqa: E402
import config as reader  # noqa: E402
import globs  # noqa: E402
import host_checks  # noqa: E402
import local_checks  # noqa: E402
import radius as radius_reader  # noqa: E402

FOLDED = 5
MOST = 0.75
ITSELF = "tools/check_lists.py"
COMMAND = f"python3 {ITSELF} write"

Edges = Dict[str, Set[str]]


class Lists(NamedTuple):
    paths: List[str]
    imports: List[str]


class Reached(NamedTuple):
    paths: Set[str]
    imports: Set[str]


class Watched(NamedTuple):
    opened: List[str]
    ran: List[str]


class Check(NamedTuple):
    name: str
    script: Optional[str]
    lists: Optional[Lists]
    record: reader.Block
    here: bool
    workflow: Optional[str]


class Repository:
    def __init__(self, root: str) -> None:
        self.root = root
        self.resolved = reader.load(root)
        self.project = affected_tests.this_repository(root)
        listed = subprocess.run(["git", "-C", root, "ls-files", "-z"], capture_output=True,
                                text=True, check=True).stdout.split("\0")
        self.tracked = {name for name in listed if name and os.path.lexists(
            os.path.join(root, name))}
        self.scripts = set(affected_tests.scripts_under(root)) & self.tracked
        stated = self.resolved.selection()
        self.watched_by_all = reader.as_texts(stated[reader.WATCHED_BY_ALL])
        self.read_by_none = reader.as_texts(stated[reader.READ_BY_NONE])
        definitions = check_host_checks.read_subject(root).definitions
        self.workflows = {str(one.name): one.path for one in (
            definitions if isinstance(definitions, list) else [])}
        self.checks = [self._check(record) for record in self.resolved.mirrors()]
        self.edges = self._edges()

    def _check(self, record: reader.Block) -> Check:
        words = shlex.split(reader.as_text(record["command"]))
        script = next((word for word in words if word in self.scripts), None)
        watches = record[reader.WATCHES]
        stated = reader.as_block(watches)
        lists = None if watches is None else Lists(
            reader.as_texts(stated[reader.WATCHED_PATHS]),
            reader.as_texts(stated[reader.WATCHED_IMPORTS]))
        return Check(reader.as_text(record["check"]), script, lists, record,
                     local_checks.left_out(self.resolved, record) is None,
                     self.workflows.get(reader.as_text(record["workflow"])))

    def _edges(self) -> Edges:
        importers = affected_tests.importers_of(self.project)
        edges: Edges = {}
        for script in self.scripts:
            name = affected_tests.name_of(script, self.project.packages)
            for importer in importers.get(name, set()):
                edges.setdefault(importer, set()).add(script)
        return edges

    def reached(self, check: Check) -> Reached:
        if check.script is None:
            return Reached(set(), set())
        tested = affected_tests.script_tested_by(check.script)
        paths = {check.script, *({tested} & self.scripts)}
        imports: Set[str] = set()
        waiting = sorted(paths)
        while waiting:
            for target in sorted(self.edges.get(waiting.pop(), set()) - paths - imports):
                if affected_tests.self_tests_of(target, self.project):
                    imports.add(target)
                else:
                    paths.add(target)
                    waiting.append(target)
        return Reached(paths | (self.tracked & {check.workflow or ""}), imports)

    def held(self, patterns: Iterable[str]) -> Set[str]:
        expressions = [globs.glob(one) for one in patterns]
        return {path for path in self.tracked
                if any(one.fullmatch(path) for one in expressions)}

    def large(self) -> List[str]:
        stated = [one for key in (reader.RADIUS_GUARDED, reader.RADIUS_IRREVERSIBLE)
                  for one in reader.as_texts(self.resolved.get(key))]
        return [*stated, *self._named_by_many()]

    def _named_by_many(self) -> List[str]:
        limit = radius_reader.thresholds_of(self.resolved).large
        uncounted = reader.as_texts(self.resolved.get(reader.RADIUS_UNCOUNTED))
        texts: List[bytes] = []
        for path in sorted(self.tracked - self.held(uncounted)):
            if not os.path.isfile(os.path.join(self.root, path)):
                continue
            with open(os.path.join(self.root, path), "rb") as handle:
                texts.append(handle.read())
        run = radius_reader.git_runner(self.root)
        expressions = [globs.glob(one) for one in uncounted]
        found: List[str] = []
        for path in sorted(self.tracked - self.held(uncounted)):
            stem = os.path.splitext(os.path.basename(path))[0].encode("utf-8")
            if sum(stem in text for text in texts) < limit:
                continue
            count, _unread = radius_reader.dependents(run, path, "HEAD", sorted(self.tracked),
                                                      expressions)
            if count is None or count >= limit:
                found.append(path)
        return found


def folded(files: Set[str], tracked: Set[str]) -> List[str]:
    out: List[str] = []

    def whole(pattern: str, among: List[str], left: Set[str]) -> bool:
        if len(among) < FOLDED or not set(among) <= files or not set(among) & left:
            return False
        out.append(pattern)
        left -= set(among)
        return True

    def walk(folder: str, left: Set[str]) -> None:
        inside = [path for path in tracked if path.startswith(folder)]
        if folder and whole(f"{folder}**", inside, left):
            return
        for name in sorted({os.path.basename(path) for path in left}):
            whole(f"{folder}**/{name}",
                  [path for path in inside if os.path.basename(path) == name], left)
        direct = [path for path in inside if "/" not in path[len(folder):]]
        for among, between in ((inside, "**/*"), (direct, "*")):
            for ending in sorted({os.path.splitext(path)[1] for path in among} - {""}):
                whole(f"{folder}{between}{ending}",
                      [path for path in among if path.endswith(ending)], left)
        out.extend(sorted(left & set(direct)))
        below = left - set(direct)
        for name in sorted({path[len(folder):].partition("/")[0] for path in below}):
            walk(f"{folder}{name}/", {path for path in below
                                      if path.startswith(f"{folder}{name}/")})

    walk("", set(files))
    return sorted(out)


def watch(repository: Repository, checks: Sequence[Check]) -> Dict[str, "Watched | str"]:
    if not checks:
        return {}
    root, resolved = repository.root, repository.resolved
    told, unprepared = local_checks.prepare(resolved, root, root)
    if unprepared is not None:
        return {check.name: unprepared for check in checks}
    told = {**told, "GITHUB_EVENT_NAME": "push"}
    with tempfile.TemporaryDirectory() as kept:
        reuse = reusing.Reuse(resolved, root, root, kept, "", told)

        def one(check: Check) -> "Watched | str":
            asked: reader.Block = {"key": check.name, "names": [check.name],
                                   "command": check.record["command"], "runs": check.record["runs"],
                                   reader.COMMAND_ROOT_REF: check.record[reader.COMMAND_ROOT_REF]}
            folder = reuse.folder()
            with tempfile.TemporaryFile() as printed:
                process = subprocess.Popen(
                    reader.as_text(asked["runs"]), shell=True, stdin=subprocess.DEVNULL,
                    cwd=local_checks._runs_at(resolved, root, asked),  # noqa: SLF001
                    env={**told, reads.FOLDER: folder}, stdout=printed,
                    stderr=subprocess.STDOUT)
                status = process.wait()
                printed.seek(0)
                said = printed.read().decode("utf-8", "replace")
            if status:
                return f"it exited {status}: {local_checks.tail(said)}"
            seen = reuse.seen(asked, folder, process.pid)
            if isinstance(seen, str):
                return seen
            if seen.doubt == reusing.UNREAD:
                return reusing.UNREAD
            return Watched(reuse.used(seen.opened), reuse.used(seen.ran))

        try:
            with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as pool:
                return dict(zip([check.name for check in checks], pool.map(one, checks)))
        finally:
            reuse.close()


def made(repository: Repository, check: Check, watched: "Watched | str | None") -> Optional[Lists]:
    if check.script in (None, ITSELF) or (
            check.lists is None and not isinstance(watched, Watched)):
        return check.lists
    reached = repository.reached(check)
    seen = watched if isinstance(watched, Watched) else Watched([], [])
    if check.lists is None and len(seen.opened) >= MOST * len(repository.tracked):
        return None
    before = check.lists or Lists([], [])
    for_all = repository.held(repository.watched_by_all)

    def kept(patterns: List[str]) -> List[str]:
        return [one for one in patterns if repository.held([one])]

    def added(patterns: List[str], files: Set[str], held: Set[str]) -> List[str]:
        more = [one for one in folded(files, repository.tracked - for_all)
                if not repository.held([one]) <= held]
        return sorted({*patterns, *more})

    paths = kept(before.paths)
    paths = added(paths, (reached.paths | set(seen.opened)) - for_all,
                  repository.held(paths) | for_all)
    imports = kept(before.imports)
    away = repository.held([*paths, *imports]) | for_all
    imports = sorted({*imports, *((reached.imports | set(seen.ran)) - away)})
    return Lists(paths or [check.script], imports)


def _word(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def _listed(key: str, values: List[str], indent: int) -> str:
    space = " " * indent
    return f"{space}{key}:\n" + "".join(f"{space}  - {_word(one)}\n" for one in values)


def _both(lists: Lists, indent: int) -> str:
    return _listed(reader.WATCHED_PATHS, lists.paths, indent) + (
        _listed(reader.WATCHED_IMPORTS, lists.imports, indent) if lists.imports else "")


def _items(given: object) -> List[object]:
    held: List[object] = list(given) if isinstance(given, (list, tuple)) else []
    return held


def _of(given: object, name: str) -> object:
    found: object = getattr(given, name, None)
    return found


def _number(given: object) -> int:
    return given if isinstance(given, int) else 0


class Node:
    def __init__(self, given: object) -> None:
        start, end = _of(given, "start_mark"), _of(given, "end_mark")
        value = _of(given, "value")
        self.begins = _number(_of(start, "index"))
        self.column = _number(_of(start, "column"))
        self.ends = _number(_of(end, "index"))
        self.flow = _of(given, "flow_style") is True
        self.name = value if isinstance(value, str) else ""
        self.is_map = type(given).__name__ == "MappingNode"
        self.pairs: List[Tuple[Node, Node]] = []
        self.members: List[Node] = []
        for one in _items(value):
            pair = _items(one)
            if self.is_map and len(pair) == 2:
                self.pairs.append((Node(pair[0]), Node(pair[1])))
            elif not self.is_map:
                self.members.append(Node(one))


class Text:
    def __init__(self, text: str) -> None:
        self.text = text
        self.edits: List[Tuple[int, int, str]] = []
        composed: object = yaml.compose(text)
        self.top = Node(composed)

    def end(self, node: Node) -> int:
        inner = [*node.members, *(value for _name, value in node.pairs)]
        if inner and not node.flow:
            return self.end(inner[-1])
        return len(self.text[:node.ends].rstrip())

    def pair(self, node: Optional[Node], key: str) -> Optional[Tuple[Node, Node]]:
        return next((one for one in (node.pairs if node is not None else [])
                     if one[0].name == key), None)

    def at(self, node: Optional[Node], *keys: str) -> Optional[Node]:
        for key in keys:
            found = self.pair(node, key)
            node = found[1] if found else None
        return node

    def members(self, node: Optional[Node]) -> List[Node]:
        return node.members if node is not None else []

    def state(self, node: Optional[Node], key: str, block: str) -> None:
        if node is None or node.flow or not node.pairs:
            raise reader.ConfigError(key, "is written into a mapping in block form alone")
        found = self.pair(node, key)
        block = block.rstrip("\n")
        if found is None:
            end = self.end(node)
            self.edits.append((end, end, f"\n{block}" if block else ""))
            return
        begins = found[0].begins
        end = max(self.end(found[1]), found[0].ends + 1)
        if not block:
            begins = len(self.text[:begins].rstrip())
        self.edits.append((begins, end, block.lstrip(" ")))

    def written(self) -> str:
        out = self.text
        for begins, end, block in sorted(self.edits, reverse=True):
            out = out[:begins] + block + out[end:]
        return out


def _column(node: Optional[Node]) -> int:
    return node.column if node is not None else 0


def stated(text: str, checks: Dict[str, Lists], for_all: List[str]) -> str:
    held = Text(text)
    host = held.at(held.top, "host")
    loaded: reader.Value = yaml.safe_load(text)
    entries = reader.as_blocks(reader.as_block(reader.as_block(loaded)["host"])["checks"])
    for node, entry in zip(held.members(held.at(host, "checks")), entries):
        jobs = held.members(held.at(node, "jobs"))
        for job, member in zip(jobs, reader.as_blocks(entry.get("jobs"))):
            lists = checks.get(reader.as_text(member.get(reader.STEP)))
            if lists is not None:
                indent = _column(job)
                held.state(job, reader.WATCHES, " " * indent + f"{reader.WATCHES}:\n"
                           + _both(lists, indent + 2))
        lists = checks.get(reader.as_text(entry.get("workflow")))
        if lists is None:
            continue
        indent = _column(node)
        block = " " * indent + "triggers:\n"
        triggers = entry["triggers"]
        for one in triggers if isinstance(triggers, list) else [triggers]:
            pattern = reader.as_text(one["trigger"]) if isinstance(one, dict) else (
                reader.as_text(one))
            parsed = reader.parse_trigger(pattern)
            if parsed is not None and parsed[0] == reader.CHANGE_TRIGGER:
                block += f"{' ' * indent}  - trigger: {_word(pattern)}\n" + _both(lists, indent + 4)
            else:
                block += f"{' ' * indent}  - {_word(pattern)}\n"
        held.state(node, "triggers", block)
    selection = held.at(host, "selection")
    if selection is None:
        indent = _column(host)
        held.state(host, "selection", f"{' ' * indent}selection:\n{' ' * indent}  mode: none\n"
                   + _listed(reader.WATCHED_BY_ALL, for_all, indent + 2))
    else:
        held.state(selection, reader.WATCHED_BY_ALL,
                   _listed(reader.WATCHED_BY_ALL, for_all, _column(selection)))
    return held.written()


def filtered(text: str, patterns: Optional[List[str]]) -> str:
    held = Text(text)
    found = held.pair(held.at(held.top, "on"), reader.CHANGE_TRIGGER)
    if found is None:
        return text
    event, value = found
    indent = event.column + 2
    has = held.pair(value, "paths") is not None
    if patterns is None and not has:
        return text
    if patterns is None and len(value.pairs) == 1:
        held.edits.append((event.ends + 1, held.end(value), ""))
        return held.written()
    block = _listed("paths", patterns, indent) if patterns is not None else ""
    if value.is_map:
        held.state(value, "paths", block)
    else:
        after = event.ends + 1
        held.edits.append((after, after, "\n" + block.rstrip("\n")))
    return held.written()


def _replaced(path: str, text: str) -> bool:
    with open(path, encoding="utf-8") as handle:
        if handle.read() == text:
            return False
    with open(path, "w", encoding="utf-8") as out:
        out.write(text)
    return True


def write(root: str, names: Sequence[str] = ()) -> Tuple[int, List[str]]:
    repository = Repository(root)
    unknown = sorted(set(names) - {check.name for check in repository.checks})
    if unknown:
        return 2, [f"no check of this repository is named {', '.join(unknown)}"]
    large = [one for one in repository.large() if repository.held([one])]
    for_all = [one for one in repository.watched_by_all if repository.held([one])]
    lacking = [one for one in large if not repository.held([one]) <= repository.held(for_all)]
    repository.watched_by_all = sorted({*for_all, *lacking})
    asked = [check for check in repository.checks
             if check.here and (not names or check.name in names)]
    watched = watch(repository, asked)
    said: List[str] = []
    status = 0
    lists: Dict[str, Lists] = {}
    for check in repository.checks:
        seen = watched.get(check.name)
        if isinstance(seen, str):
            status = 1
            said.append(f"{check.name}: what it opens could not be read: {seen}")
        found = made(repository, check, seen)
        if found is not None:
            lists[check.name] = found
        elif isinstance(seen, Watched) and check.script != ITSELF:
            said.append(f"{check.name}: it opens {len(seen.opened)} of {len(repository.tracked)} "
                        "files or runs no script here, so it states no list and always runs")
    path = os.path.join(root, reader.CONFIG_PATH)
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    changed = [reader.CONFIG_PATH] if _replaced(
        path, stated(text, lists, repository.watched_by_all)) else []
    after = Repository(root)
    for run in after.resolved.defined_runs():
        name = after.workflows.get(reader.as_text(run["workflow"]))
        if name is None:
            continue
        wanted = run[reader.CHANGE_PATHS]
        if not reader.states_lists(run):
            continue
        at = os.path.join(root, name)
        with open(at, encoding="utf-8") as handle:
            text = handle.read()
        patterns = None if wanted is None else reader.as_texts(reader.as_block(wanted)["globs"])
        if _replaced(at, filtered(text, patterns)):
            changed.append(name)
    said.append(f"written: {', '.join(changed)}" if changed else "nothing to write")
    unlisted = nowhere(after)
    said += [f"{one}: no check was seen to read it. Put it under `{reader.READ_BY_NONE}`, or into "
             "the list of the check that needs it." for one in unlisted]
    return (1 if unlisted else status), said


def nowhere(repository: Repository) -> List[str]:
    stated_in = [one for check in repository.checks if check.lists is not None
                 for one in (*check.lists.paths, *check.lists.imports)]
    return sorted(repository.tracked - repository.held(
        [*stated_in, *repository.watched_by_all, *repository.read_by_none]))


def problems(repository: Repository) -> List[str]:
    said: List[str] = []
    for_all = repository.held(repository.watched_by_all)
    for check in repository.checks:
        if check.lists is None or check.script is None:
            continue
        if check.script == ITSELF:
            said.append(f"{check.name}: states a list, so a new file outside it would not start "
                        "the check that names it. Take the list out.")
        reached = repository.reached(check)
        read = repository.held(check.lists.paths) | for_all
        lacking = sorted((reached.paths - read) | (
            reached.imports - read - repository.held(check.lists.imports)))
        if lacking:
            said.append(f"{check.name}: its list lacks {', '.join(lacking)}, which it "
                        f"reaches. `{COMMAND} --check {shlex.quote(check.name)}` adds it.")
    said += [f"{path}: is in no check's list, so what a change to it can break is not known. Add "
             f"it to the list of the check that reads it, or to `{reader.READ_BY_NONE}`."
             for path in nowhere(repository)]
    for one in repository.large():
        if not repository.held([one]) <= for_all:
            said.append(f"{one}: makes a change large, and `{reader.WATCHED_BY_ALL}` lacks it.")
    return said


def opened_outside(repository: Repository, changed: Sequence[str]) -> List[str]:
    own = {script for path in changed for script in (
        path, *affected_tests.self_tests_of(path, repository.project))}
    checks = [check for check in repository.checks
              if check.lists is not None and check.script in own and check.here]
    said: List[str] = []
    for name, seen in watch(repository, checks).items():
        lists = next(check.lists for check in checks if check.name == name)
        if isinstance(seen, str) or lists is None:
            said.append(f"{name}: what it opens could not be read: {seen}")
            continue
        lacking = sorted({*seen.opened, *seen.ran} - repository.held(
            [*lists.paths, *lists.imports, *repository.watched_by_all]))
        if lacking:
            said.append(f"{name}: it opens {', '.join(lacking)}, which its list lacks. "
                        f"`{COMMAND} --check {shlex.quote(name)}` adds it.")
    return said


def touched(root: str) -> List[str]:
    if os.environ.get("GITHUB_EVENT_NAME") != host_checks.CHANGE_EVENT:
        return []
    ran = subprocess.run(["git", "-C", root, "diff", "--name-only", "-z", "HEAD^1", "HEAD"],
                         capture_output=True, text=True, check=False)
    if ran.returncode:
        raise OSError(f"the files the change touches could not be read: {ran.stderr.strip()}")
    return [one for one in ran.stdout.split("\0") if one]


def hold(root: str, changed: Optional[Sequence[str]] = None) -> Tuple[int, List[str]]:
    repository = Repository(root)
    if all(check.lists is None for check in repository.checks):
        return 0, ["No check states a list of what it watches, so every check runs and nothing "
                   "is held here."]
    found = problems(repository)
    found += opened_outside(repository, touched(root) if changed is None else changed)
    return (1, found) if found else (0, ["Each list holds what its check reaches, and every file "
                                         "is in one."])


PLANTED = {
    ".gitignore": "__pycache__/\n",
    "tools/one.py": "import helper\nimport other\nimport subprocess, sys\n"
                    "open('docs/page.md').read()\nopen('settings.yaml').read()\n"
                    "subprocess.run([sys.executable, 'tools/started.py'], check=True)\n",
    "tools/helper.py": "import deep\n",
    "tools/deep.py": "",
    "tools/other.py": "import far\n",
    "tools/far.py": "",
    "tools/started.py": "",
    "tools/sweeps.py": "import subprocess\nfor name in subprocess.run(['git', 'ls-files'], "
                       "capture_output=True, text=True).stdout.split():\n    open(name).read()\n",
    "tools/folder.py": "import glob\nfor name in glob.glob('docs/set/*.md'):\n    open(name).read()\n",
    "docs/page.md": "a page\n", "docs/plain.md": "plain\n", "settings.yaml": "a: 1\n",
    "guard.txt": "guard\n",
    **{f"docs/set/{number}.md": f"{number}\n" for number in range(FOLDED)},
}
CHECKS = {"One": "one", "Other": "other", "Folder": "folder", "Sweeps": "sweeps"}
WORKFLOW = """name: {name}

on:
  pull_request:
  push:
    branches: [main]

jobs:
  it:
    runs-on: ubuntu-latest
    steps:
      - run: python3 tools/{script}.py --self-test
"""


def _planted(where: str) -> str:
    entries = [local_checks.a_check(name, f"python3 tools/{script}.py --self-test",
                                    triggers=["pull_request -> *", "push -> main"])
               for name, script in CHECKS.items()]
    flows = {f".github/workflows/{script}.yml": WORKFLOW.format(name=name, script=script)
             for name, script in CHECKS.items()}
    root = local_checks.a_project(where, entries, {"local_environment": None}, {
        "levels": {"radius": {"mode": "read", "guarded": ["guard.txt"], "irreversible": [],
                              "uncounted": [], "dependents": {"small": 1, "large": 40}}}},
        {**PLANTED, **flows})
    path = os.path.join(root, reader.CONFIG_PATH)
    with open(path, encoding="utf-8") as handle:
        loaded: reader.Value = json.load(handle)
    whole = reader.as_block(loaded)
    host = reader.as_block(whole["host"])
    del host["local_environment"]
    whole["host"] = host
    dumped: str = yaml.safe_dump(whole, sort_keys=False)
    local_checks.write_in(root, reader.CONFIG_PATH, dumped)
    return root


def self_test() -> int:
    failures = 0

    def check(name: str, ok: bool, detail: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        failures += 0 if ok else 1

    tracked = {f"a/{name}" for name in ("1.md", "2.md", "3.md", "4.md", "5.md", "x.py")} | {"b.md"}
    documents = {path for path in tracked if path.startswith("a/") and path.endswith(".md")}
    check("a folder read whole is one pattern, and its files of one kind are too",
          folded(documents | {"a/x.py"}, tracked) == ["a/**"]
          and folded(documents, tracked) == ["a/**/*.md"], folded(documents, tracked))
    entries = {f"b/{number}/SAME.md" for number in range(FOLDED)}
    check("files of one name in several folders, all read, are one pattern",
          folded(entries, entries | {"b/0/other.md", "b.md"}) == ["**/SAME.md"])
    check("a folder read in part is named file by file",
          folded({"a/1.md", "b.md"}, tracked) == ["a/1.md", "b.md"])

    with tempfile.TemporaryDirectory() as scratch:
        python = os.path.join(scratch, "python")
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", python], check=True)
        beside = os.path.join(python, "bin")
        subprocess.run([os.path.join(beside, "python3"), os.path.join(
            affected_tests.ROOT, affected_tests.SCRIPTS, "_reads.py"), "--install"], check=True)
        before = os.environ["PATH"]
        os.environ["PATH"] = beside + os.pathsep + before
        try:
            _cases(check, _planted(os.path.join(scratch, "planted")))
        finally:
            os.environ["PATH"] = before
    print(f"{failures} failed" if failures else "every case held")
    return failures


def _cases(check: local_checks.Check, root: str) -> None:
    def text(name: str = reader.CONFIG_PATH) -> str:
        with open(os.path.join(root, name), encoding="utf-8") as handle:
            return handle.read()

    def lists(name: str) -> Optional[Lists]:
        return next(one.lists for one in Repository(root).checks if one.name == name)

    def edit(name: str, old: str, new: str) -> None:
        whole = text(name)
        check(f"the planted edit finds its place in {name}", old in whole, old)
        local_checks.write_in(root, name, whole.replace(old, new, 1))

    status, said = hold(root)
    check("with no list stated the check says so and passes", status == 0 and "nothing" in said[0],
          said)

    def selected(changed: str) -> Dict[str, object]:
        resolved = reader.load(root)
        reading: reader.Block = {"radius": "medium", "because": "planted"}
        return {name: one["answer"] for one in local_checks.planned(
            resolved, "feature/1-a-change", "main", [changed], reading)
            for name in reader.as_texts(one["names"])}

    check("and every check runs for a change to the configuration alone",
          set(selected(reader.CONFIG_PATH).values()) == {local_checks.RUNS})

    status, said = write(root)
    one = lists("One")
    check("the script, a module with no test of its own, what the test opens and the workflow file "
          "that runs it are its paths", one is not None and one.paths == [
              ".github/workflows/one.yml", "docs/page.md", "settings.yaml", "tools/deep.py", "tools/helper.py", "tools/one.py"],
          one)
    check("a module with a test of its own and a script it starts are its imports, and what lies "
          "past them is in neither",
          one is not None and one.imports == ["tools/other.py", "tools/started.py"], one)
    folder = lists("Folder")
    check("a folder a check reads whole is written as a pattern",
          folder is not None and folder.paths == [
              ".github/workflows/folder.yml", "docs/set/**", "tools/folder.py"], folder)
    check("a check that opens the whole repository states no list, and is named",
          lists("Sweeps") is None and any(line.startswith("Sweeps: it opens") for line in said), said)
    check("a file no check reads is named and not written", status == 1
          and any(line.startswith("docs/plain.md: ") for line in said)
          and "docs/plain.md" not in text(), said)
    first = text()
    check("the selection is written as off, with the files that make a change large, and no "
          "workflow gets a filter",
          reader.load(root).selection()["mode"] == "none"
          and Repository(root).watched_by_all == ["guard.txt"]
          and "paths:" not in text(".github/workflows/one.yml"), first)
    write(root)
    check("a second run changes nothing", text() == first)

    nowhere_now = nowhere(Repository(root))
    edit(reader.CONFIG_PATH, "    mode: none\n", "    mode: radius\n    read_by_none:\n" + "".join(
        f"    - {json.dumps(name)}\n" for name in nowhere_now if name != "docs/plain.md"))
    status, said = hold(root, [])
    check("a tracked file in no list turns the check red and is named",
          status == 1 and [line.partition(":")[0] for line in said] == ["docs/plain.md"], said)
    edit(reader.CONFIG_PATH, "    read_by_none:\n", "    read_by_none:\n    - docs/plain.md\n")
    status, said = hold(root, [])
    check("and named as read by no check, it passes", status == 0, said)

    edit(reader.CONFIG_PATH, '"docs/page.md"\n', '"docs/page.md"\n          - "docs/plain.md"\n')
    status, said = write(root)
    one = lists("One")
    check("an entry a person added to a list is kept", status == 0 and one is not None
          and "docs/plain.md" in one.paths, (said, one))
    problems_now = check_host_checks.check_every_filter_of_a_change_is_what_its_checks_watch(
        check_host_checks.read_subject(root))
    check("with the selection on, each workflow gets the filter its lists state, under "
          "`pull_request` alone",
          problems_now == [] and '- "docs/set/**"' in text(".github/workflows/folder.yml")
          and "paths:" not in text(".github/workflows/sweeps.yml"), problems_now)
    after = [text(), *(text(f".github/workflows/{name}.yml") for name in CHECKS.values())]
    write(root)
    check("and a second run changes neither the lists nor a filter", after == [
        text(), *(text(f".github/workflows/{name}.yml") for name in CHECKS.values())])

    status, said = hold(root, ["tools/one.py"])
    check("a test that opens what its list holds passes", status == 0, said)
    local_checks.write_in(root, "docs/plain.md", "plain\n")
    edit("tools/folder.py", "import glob\n", "import glob\nopen('docs/page.md').read()\n")
    status, said = hold(root, ["tools/folder.py"])
    check("a test edited to open a file its list lacks turns the check red and names the file",
          status == 1 and len(said) == 1 and said[0].startswith("Folder: it opens docs/page.md, "),
          said)
    status, said = hold(root, ["tools/other.py"])
    check("and is not run where the change touched another test", status == 0, said)
    status, said = write(root, ["Folder"])
    folder = lists("Folder")
    check("writing that check's list alone adds it", folder is not None
          and "docs/page.md" in folder.paths and hold(root, ["tools/folder.py"])[0] == 0, said)

    edit("tools/other.py", "import far\n", "import far\nimport helper\n")
    status, said = hold(root, [])
    check("a new import a list lacks turns the check red with no test run", status == 1
          and said[0].startswith("Other: its list lacks tools/deep.py, tools/helper.py"), said)
    write(root, ["Other"])
    edit(reader.CONFIG_PATH, "guarded:\n", "guarded:\n        - docs/page.md\n") if (
        "guarded:\n        " in text()) else edit(
        reader.CONFIG_PATH, "    guarded:\n", "    guarded:\n    - docs/page.md\n")
    status, said = hold(root, [])
    check("a file that makes a change large and is not watched by all turns it red", status == 1
          and said == ["docs/page.md: makes a change large, and `watched_by_all` lacks it."], said)
    write(root)

    repository = Repository(root)
    repository.watched_by_all = ["tools/**", ".github/**"]
    alone = next(one for one in repository.checks if one.name == "Other")
    found = made(repository, alone._replace(lists=None), Watched([], []))
    check("a check whose every file is watched by all lists its own script, so no list is empty",
          found is not None and (found.paths, found.imports) == (["tools/other.py"], []), found)

    itself = alone._replace(script=ITSELF, lists=None)
    check("this check gets no list, whatever it opens",
          made(repository, itself, Watched(["docs/page.md"], [])) is None)
    repository.checks = [itself._replace(lists=Lists([ITSELF], []))]
    check("and one that states a list turns it red",
          any(line.startswith("Other: states a list") for line in problems(repository)))

    edit(reader.CONFIG_PATH, "        paths:\n", f"        paths:\n          - {reader.CONFIG_PATH}\n")
    listed = [name for name in CHECKS if (held := lists(name)) is not None
              and reader.CONFIG_PATH in held.paths]
    answers = selected(reader.CONFIG_PATH)
    ran = sorted(name for name, answer in answers.items() if answer == local_checks.RUNS)
    check("a change to the configuration alone selects each check whose list holds it, and the one "
          "with no list, and leaves the others out",
          len(listed) == 1 and ran == sorted([*listed, "Sweeps"])
          and local_checks.LEFT_OUT in answers.values(), (listed, answers))


def main(argv: List[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    acts: List[str] = ["write"]
    parser.add_argument("act", nargs="?", choices=acts)
    nothing: List[str] = []
    parser.add_argument("--check", action="append", default=nothing, metavar="NAME")
    parser.add_argument("--changed", nargs="+", default=None, metavar="PATH")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    act: object = args.act
    named: object = args.check
    changed: object = args.changed
    testing: object = args.self_test
    names = [str(one) for one in named] if isinstance(named, list) else []
    if names and act != "write":
        parser.error("--check goes with `write`")
    failures = self_test() if testing else 0
    try:
        status, said = write(affected_tests.ROOT, names) if act == "write" else hold(
            affected_tests.ROOT,
            [str(one) for one in changed] if isinstance(changed, list) else None)
    except (OSError, subprocess.CalledProcessError, reader.ConfigError) as error:
        print(str(error), file=sys.stderr)
        return 2
    print("\n".join(said))
    return 1 if failures else status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
