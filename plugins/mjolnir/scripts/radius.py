#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterable, Sequence
from typing import NamedTuple, Optional, TypedDict

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402
import globs  # noqa: E402

CITATION = "schema.md § 57"
RADII = ("small", "medium", "large")
POINTS = ("item", "plan", "diff")
RADIUS_FILE = "radius.json"
ENTRY_STEMS = ("__init__", "index")
GIT_SECONDS = 30
NAMED_BY_FILE = frozenset((
    ".cfg", ".css", ".csv", ".graphql", ".html", ".ini", ".json", ".less", ".md", ".mdx", ".rst",
    ".sass", ".scss", ".sh", ".sql", ".svg", ".toml", ".txt", ".xml", ".yaml", ".yml"))
NAMED_BY_IMPORT = {
    ".py": "python", ".pyi": "python",
    **dict.fromkeys((".cjs", ".cts", ".js", ".jsx", ".mjs", ".mts", ".svelte", ".ts", ".tsx",
                     ".vue"), "script")}


class Signals(TypedDict):
    files: list[str]
    guarded: list[str]
    irreversible: list[str]
    dependents: dict[str, int]
    unread: list[str]


class Thresholds(NamedTuple):
    small: int
    large: int


class Reading(TypedDict):
    at: str
    radius: str
    because: list[str]
    files: list[str]
    unread: list[str]
    head: str


Runner = Callable[[Sequence[str]], Optional[tuple[int, str]]]


def radius_of(signals: Signals, thresholds: Thresholds) -> tuple[str, list[str]]:
    because = [f"`{path}` matches `{key}`" for key, paths in (
        ("guarded", signals["guarded"]), ("irreversible", signals["irreversible"]))
        for path in paths]
    because += [f"{count} files name `{path}`" for path, count in signals["dependents"].items()
                if count >= thresholds.large]
    if because:
        return "large", because
    most = max(signals["dependents"].values(), default=0)
    if not signals["unread"] and signals["files"] and most <= thresholds.small:
        return "small", [f"no path matched, and no touched file is named by more than {most}"]
    if most > thresholds.small:
        return "medium", [f"{count} files name `{path}`"
                          for path, count in signals["dependents"].items()
                          if count > thresholds.small]
    return "medium", ["a signal was not read, so the change is not taken for a small one"]


def git_runner(root: str) -> Runner:
    def run(words: Sequence[str]) -> Optional[tuple[int, str]]:
        try:
            ran = subprocess.run(["git", "-C", root, *words], capture_output=True, text=True,
                                 errors="replace", timeout=GIT_SECONDS, check=False)
        except (OSError, subprocess.SubprocessError):
            return None
        return ran.returncode, ran.stdout

    return run


def listed(run: Runner, words: Sequence[str]) -> Optional[list[str]]:
    ran = run(words)
    if ran is None or ran[0] != 0:
        return None
    return [one for one in ran[1].split("\0") if one]


def _tracked(run: Runner, revision: str) -> Optional[list[str]]:
    return listed(run, ["ls-tree", "-r", "-z", "--name-only", "--full-tree", revision])


def _escaped(name: str) -> str:
    return re.sub(r"([.^$*+?()\[\]{}|\\])", r"\\\1", name)


def _bounded(name: str) -> str:
    return f"(^|[^A-Za-z0-9_.-]){_escaped(name)}($|[^A-Za-z0-9_-])"


def _python_import(module: str) -> list[str]:
    gap, word = "[[:space:]]", "[A-Za-z0-9_]"
    renamed = f"({gap}+as{gap}+{word}+)?"
    return [f"^{gap}*(from|import){gap}(.*[^A-Za-z0-9_])?{module}($|[^A-Za-z0-9_])",
            f"^{gap}*({word}+{renamed}{gap}*,{gap}*)*{module}{renamed}{gap}*([,)#].*)?$"]


def _names(path: str, tracked: Sequence[str]) -> tuple[list[str], Optional[str]]:
    base = os.path.basename(path)
    stem, extension = os.path.splitext(base)
    extension = extension.lower()
    language = NAMED_BY_IMPORT.get(extension)
    others = [one for one in tracked if one != path]
    patterns = [_bounded(path)]
    if any(os.path.basename(one) == base for one in others):
        narrower = "/".join(path.split("/")[-2:])
        if "/" in path and not any(
                one == narrower or one.endswith("/" + narrower) for one in others):
            patterns.append(_bounded(narrower))
        return patterns, f"all that depends on `{path}`: another file carries the same name"
    patterns.append(_bounded(base))
    if language is None and extension not in NAMED_BY_FILE:
        return patterns, (f"all that depends on `{path}`: nothing here reads that for its kind "
                          "of file")
    if language == "python":
        patterns += _python_import(_escaped(stem))
    elif language == "script":
        patterns.append(f"['\"]([^'\"]*/)?{_escaped(stem)}([.][cm]?[jt]sx?)?['\"]")
    if language is not None and stem in ENTRY_STEMS:
        return patterns, (f"all that depends on `{path}`: a package's entry file is imported by "
                          "its directory")
    return patterns, None


def dependents(run: Runner, path: str, revision: str, tracked: Sequence[str],
               uncounted: Sequence[re.Pattern[str]]) -> tuple[Optional[int], Optional[str]]:
    patterns, unread = _names(path, tracked)
    words = ["grep", "-l", "-z", "-I", "-E", "--full-name"]
    for pattern in patterns:
        words += ["-e", pattern]
    ran = run([*words, revision, "--", ":/"])
    if ran is None or ran[0] not in (0, 1):
        return None, f"what depends on `{path}`: the search failed or ran out of time"
    found = {one.removeprefix(f"{revision}:") for one in ran[1].split("\0") if one} - {path}
    return (sum(not any(glob.fullmatch(one) for glob in uncounted) for one in found), unread)


ADDRESS = re.compile(r"\w+://\S+")
FILE_WORD = re.compile(r"[\w@.-]+(?:/[\w@.-]+)*")
PLAN_FILES = re.compile(r"\bFiles?:(.*?)(?=\bCheck:|$)", re.M)


def once(words: Iterable[str]) -> list[str]:
    out: list[str] = []
    for word in words:
        if word not in out:
            out.append(word)
    return out


def named_files(text: str, tracked: Sequence[str],
                planned: bool) -> tuple[list[str], list[str]]:
    held = set(tracked)
    files: list[str] = []
    unread: list[str] = []
    words: list[str] = FILE_WORD.findall(ADDRESS.sub(" ", text))
    for word in once(words):
        name = word.rstrip(".").removeprefix("./")
        extension = os.path.splitext(name)[1].lower()
        if not extension and name not in held and not (planned and "/" in name):
            continue
        ending = [name] if name in held else [one for one in tracked if one.endswith("/" + name)]
        if len(ending) == 1:
            files.append(ending[0])
        elif ending:
            unread.append(f"which file `{name}` means: {len(ending)} tracked files carry it")
        elif planned or "/" in name:
            files.append(name)
        elif extension in NAMED_BY_FILE or extension in NAMED_BY_IMPORT:
            unread.append(f"whether `{name}` is a file to add: no tracked file carries it")
    return once(files), unread


def _changed(run: Runner, base: str, head: str) -> Optional[tuple[list[str], list[str]]]:
    words = listed(run, ["diff", "--name-status", "-z", "-M", f"{base}...{head}"])
    if words is None:
        return None
    present: list[str] = []
    gone: list[str] = []
    rest = iter(words)
    for status in rest:
        first = next(rest, "")
        if status[:1] in ("R", "C"):
            if status[:1] == "R":
                gone.append(first)
            first = next(rest, "")
        (gone if status[:1] == "D" else present).append(first)
    return present, gone


def signals_of(run: Runner, config: reader.Config, present: Sequence[str], gone: Sequence[str],
               head: str, base: Optional[str], unread: Sequence[str]) -> Signals:
    def stated(key: str) -> list[re.Pattern[str]]:
        return [globs.glob(one) for one in reader.as_texts(config.get(key))]

    files = [*present, *gone]
    out: Signals = {"files": files, "guarded": [], "irreversible": [], "dependents": {},
                    "unread": list(unread)}
    out["guarded"] = [path for path in files
                      if any(one.fullmatch(path) for one in stated(reader.RADIUS_GUARDED))]
    out["irreversible"] = [path for path in files if any(
        one.fullmatch(path) for one in stated(reader.RADIUS_IRREVERSIBLE))]
    if not files:
        out["unread"].append("the files the change touches: none was named")
    uncounted = stated(reader.RADIUS_UNCOUNTED)
    for revision, paths in ((head, present), (base, gone)):
        if not paths or revision is None:
            continue
        tracked = _tracked(run, revision)
        if tracked is None:
            out["unread"].append("what depends on the touched files: git did not list the tree")
            continue
        for path in paths:
            if any(glob.fullmatch(path) for glob in uncounted):
                out["dependents"][path] = 0
                continue
            count, missing = dependents(run, path, revision, tracked, uncounted)
            if missing is not None:
                out["unread"].append(missing)
            if count is not None:
                out["dependents"][path] = count
    return out


def read_at(run: Runner, config: reader.Config, point: str, text: str, base: str,
            head: str) -> Signals:
    if point == "diff":
        changed = _changed(run, base, head)
        fork = listed(run, ["merge-base", base, head])
        if changed is None or fork is None:
            return signals_of(run, config, [], [], head, None,
                              [f"the paths between `{base}` and `{head}`: git did not answer"])
        return signals_of(run, config, *changed, head, fork[0].strip(), [])
    tracked = _tracked(run, head)
    if tracked is None:
        return signals_of(run, config, [], [], head, None,
                          ["the files the text names: git did not list the tree"])
    if point == "plan":
        stated: list[str] = PLAN_FILES.findall(text)
        text = "\n".join(stated) or text
        files, unread = named_files(text, tracked, bool(stated))
    else:
        files, unread = named_files(text, tracked, False)
    return signals_of(run, config, files, [], head, None, unread)


def whole_number(value: reader.Value, otherwise: int) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else otherwise


def thresholds_of(config: reader.Config) -> Thresholds:
    return Thresholds(whole_number(config.get(reader.RADIUS_SMALL), 0),
                      whole_number(config.get(reader.RADIUS_LARGE), 1))


def kept_readings(directory: str) -> list[Reading]:
    try:
        with open(os.path.join(directory, RADIUS_FILE), encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except FileNotFoundError:
        return []
    except (OSError, ValueError) as error:
        raise ValueError(f"the readings kept for the item could not be read: {error}") from error
    out: list[Reading] = []
    for one in reader.as_blocks(reader.as_block(reader.as_value(loaded)).get("readings")):
        radius, at = reader.as_text(one.get("radius")), reader.as_text(one.get("at"))
        if radius not in RADII or at not in POINTS:
            raise ValueError(f"the readings kept for the item hold {radius!r} at {at!r}, which "
                             f"is no reading ({CITATION}).")
        out.append({"at": at, "radius": radius, "because": reader.as_texts(one.get("because")),
                    "files": reader.as_texts(one.get("files")),
                    "unread": reader.as_texts(one.get("unread")),
                    "head": reader.as_text(one.get("head"))})
    return out


def keep_reading(directory: str, reading: Reading) -> list[Reading]:
    readings = [*kept_readings(directory), reading]
    os.makedirs(directory, exist_ok=True)
    document: dict[str, object] = {"readings": readings}
    handle, temporary = tempfile.mkstemp(dir=directory)
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(document, out, indent=2, ensure_ascii=False)
    os.replace(temporary, os.path.join(directory, RADIUS_FILE))
    return readings


def rank(reading: Reading) -> int:
    return RADII.index(reading["radius"])


def standing(readings: Sequence[Reading]) -> Reading:
    return max(reversed(readings), key=rank)
