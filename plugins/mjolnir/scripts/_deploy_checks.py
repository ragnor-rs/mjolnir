from __future__ import annotations

import contextlib
import json
import os
import re
import sys
from collections.abc import Iterable, Iterator, Sequence
from typing import Optional, TypedDict

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import _record_store as record_store  # noqa: E402
import config  # noqa: E402
from _held_lines import _cell, _mapping, _rows, _text  # noqa: E402

CITATION = "schema.md § 63"
SKILL = "check-and-fix-deploy"
FLAG = "--deploy-check"
SUBDIR = "deploy-checks"
FORMAT = 1
CLEAN, DEFECTS, INCOMPLETE = "clean", "defects", "incomplete"
MOVED, ENVIRONMENT, STOPPED = "moved", "environment", "stopped"
RESULTS = (CLEAN, DEFECTS, INCOMPLETE, MOVED, ENVIRONMENT)
ROUND_MARK = "<!-- mjolnir:deploy-check-round -->"
FIX_MARK = "<!-- mjolnir:deploy-check-fix -->"
LIMIT_MARK = "<!-- mjolnir:deploy-check-limit -->"
END_MARK = "<!-- mjolnir:deploy-check-end -->"
MARKS = (ROUND_MARK, FIX_MARK, LIMIT_MARK, END_MARK)
ROUND_COLUMNS = ("target", "round", "commit", "result")
DEFECT_COLUMNS = ("item", "criterion", "what failed", "where it was seen", "found by")
FIX_COLUMNS = ("target", "round", "merged commit", "what was tried")
LIMIT_COLUMNS = ("target", "rounds allowed")
END_COLUMNS = ("target", "result", "why")
NO_ITEM = "none"


class CheckError(Exception):
    pass


class Unread(CheckError):
    pass


class Count(TypedDict):
    rounds: int
    commit: Optional[str]
    allowed: Optional[int]
    ended: str
    failed: list[config.Block]
    tried: list[config.Block]


def directory(root: str) -> str:
    try:
        return os.path.join(record_store.common_dir(root), record_store.RECORDS, SUBDIR,
                            record_store.repository_key(root))
    except record_store.Unreadable as error:
        raise Unread(f"the record of a deploy check could not be reached: {error}") from error


def path_of(root: str, run: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", run):
        raise CheckError(f"{run!r} names no run of a deploy check ({CITATION})")
    return os.path.join(directory(root), f"{run}.json")


def load(root: str, run: str) -> config.Block:
    path = path_of(root, run)
    try:
        with open(path, encoding="utf-8") as handle:
            read: object = json.load(handle)
        loaded = config.as_value(read)
    except FileNotFoundError:
        raise CheckError(f"no deploy check named {run!r} is kept here ({CITATION})") from None
    except (OSError, ValueError) as error:
        raise Unread(f"the deploy check {run!r} could not be read: {error}") from error
    kept = config.as_block(loaded)
    if kept.get("format") != FORMAT or kept.get("run") != run:
        raise Unread(f"the record {path} is not one this version reads")
    return kept


@contextlib.contextmanager
def alone(root: str, run: str) -> Iterator[None]:
    with record_store._locked(path_of(root, run) + ".step"):
        yield


def save(root: str, run: config.Block) -> None:
    path = path_of(root, config.as_text(run["run"]))
    with record_store._locked(path):
        scratch = f"{path}.{os.getpid()}"
        with open(scratch, "w", encoding="utf-8") as handle:
            json.dump(run, handle, indent=2, ensure_ascii=False)
        os.replace(scratch, path)


def _in_order(name: str) -> tuple[str, int]:
    before, _dash, number = name[:-len(".json")].rpartition("-")
    return before, int(number) if number.isdigit() else 0


def runs(root: str) -> list[config.Block]:
    where = directory(root)
    try:
        names = sorted((name for name in os.listdir(where) if name.endswith(".json")),
                       key=_in_order)
    except FileNotFoundError:
        return []
    except OSError as error:
        raise Unread(f"the deploy checks kept here could not be read: {error}") from error
    return [load(root, name[:-len(".json")]) for name in names]


def is_open(run: config.Block) -> bool:
    return not run.get("ended")


def open_in(session: str, roots: Iterable[object]) -> list[config.Block]:
    found: dict[str, config.Block] = {}
    for root in roots:
        if not session or not root:
            continue
        try:
            where = directory(str(root))
        except Unread:
            continue
        if where in found or not os.path.isdir(where):
            continue
        for one in runs(str(root)):
            if is_open(one) and session in config.as_texts(one.get("sessions")):
                found[where + "/" + config.as_text(one["run"])] = one
    return list(found.values())


def spent_starts(session: str, root: str) -> list[int]:
    spent: list[int] = []
    for one in runs(root):
        start = config.as_block(one.get("start"))
        at = start.get("at")
        if start.get("session") == session and isinstance(at, int):
            spent.append(at)
    return spent


def last_round(run: config.Block) -> Optional[config.Block]:
    rounds = config.as_blocks(run.get("rounds"))
    return rounds[-1] if rounds else None


def found_defects(run: config.Block) -> bool:
    last = last_round(run)
    return last is not None and last.get("result") == DEFECTS


def title_for(target: str) -> str:
    return f"Defects found on {target} after a deploy"


def created(root: str, run: str, item: str, session: str, at: Optional[int]) -> None:
    with alone(root, run):
        kept = load(root, run)
        if kept.get("umbrella"):
            raise CheckError(f"the deploy check {run!r} already has its umbrella item "
                             f"{kept['umbrella']}")
        kept["umbrella"] = item
        if at is not None:
            kept["start"] = {"session": session, "at": at}
        save(root, kept)


def _table(columns: Sequence[str], rows: Iterable[Sequence[object]]) -> list[str]:
    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    return lines + ["| " + " | ".join(_cell(str(one)) for one in row) + " |" for row in rows]


def _comment(mark: str, said: str, *tables: list[str]) -> str:
    parts = [mark, "", said]
    for one in tables:
        parts += ["", *one]
    return "\n".join([*parts, "", f"Counted only from the identity that keeps the run ({CITATION})."])


def _or_none(text: str) -> Optional[str]:
    return None if text == NO_ITEM else text


def render_round(target: str, number: int, one: config.Block) -> str:
    defects = config.as_blocks(one.get("defects"))
    rows = [(entry.get("item") or NO_ITEM, entry.get("criterion") or NO_ITEM, entry["what"],
             entry["seen"], entry["source"]) for entry in defects]
    return _comment(ROUND_MARK, f"Round {number} of the check of the deploy to `{target}`.",
                    _table(ROUND_COLUMNS, [(target, number, one["commit"] or NO_ITEM,
                                            one["result"])]),
                    _table(DEFECT_COLUMNS, rows))


def render_fix(target: str, number: int, commit: str, tried: str) -> str:
    return _comment(FIX_MARK, f"The fix made in round {number} for the deploy to `{target}`.",
                    _table(FIX_COLUMNS, [(target, number, commit, tried)]))


def render_limit(target: str, allowed: int) -> str:
    return _comment(LIMIT_MARK, f"The person allowed {allowed} rounds in all.",
                    _table(LIMIT_COLUMNS, [(target, allowed)]))


def render_end(target: str, result: str, why: str) -> str:
    return _comment(END_MARK, f"The check of the deploy to `{target}` ended.",
                    _table(END_COLUMNS, [(target, result, why)]))


def _whole(text: str, what: str) -> int:
    if not text.isdecimal():
        raise Unread(f"a comment states {text!r} as {what}, which is no number")
    return int(text)


def _none_yet() -> Count:
    return {"rounds": 0, "commit": "", "allowed": None, "ended": "", "failed": [], "tried": []}


def parse(comments: Iterable[object], trusted: Optional[str], target: str) -> Count:
    if not trusted:
        raise Unread("who this tracker authenticates as could not be read, and only that "
                     "identity's comments count, so how many rounds were taken is not known")
    count = _none_yet()
    for entry in (_mapping(one) for one in comments):
        body = _text(entry.get("body")).strip()
        if _text(entry.get("author")) != trusted or not body.startswith(MARKS):
            continue
        if body.startswith(ROUND_MARK):
            for row in _rows(body, ROUND_COLUMNS):
                if row["target"] != target:
                    continue
                if count["ended"] == CLEAN:
                    count = _none_yet()
                count["ended"] = ""
                count["rounds"] = max(count["rounds"], _whole(row["round"], "a round"))
                count["commit"] = _or_none(row["commit"])
                count["failed"] = [
                    {"item": _or_none(one["item"]), "criterion": _or_none(one["criterion"]),
                     "what": one["what failed"], "seen": one["where it was seen"], "source": one["found by"]}
                    for one in _rows(body, DEFECT_COLUMNS)]
        for row in _rows(body, FIX_COLUMNS) if body.startswith(FIX_MARK) else []:
            if row["target"] == target:
                count["tried"].append({"round": _whole(row["round"], "a round"),
                                       "commit": row["merged commit"],
                                       "tried": row["what was tried"]})
        for row in _rows(body, LIMIT_COLUMNS) if body.startswith(LIMIT_MARK) else []:
            if row["target"] == target:
                count["allowed"] = _whole(row["rounds allowed"], "the rounds allowed")
        for row in _rows(body, END_COLUMNS) if body.startswith(END_MARK) else []:
            if row["target"] == target:
                count["ended"] = row["result"]
    return count
