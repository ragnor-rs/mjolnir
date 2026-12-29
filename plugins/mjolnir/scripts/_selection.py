#!/usr/bin/env python3
from __future__ import annotations

import os
import re
import sys
from collections.abc import Callable, Sequence

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import _record_store as record_store  # noqa: E402
import _research_store as research_store  # noqa: E402
import config as reader  # noqa: E402
import holder  # noqa: E402
import host_checks  # noqa: E402
import radius as radius_reader  # noqa: E402

SMALL, MEDIUM, LARGE = radius_reader.RADII
RADIUS, BECAUSE = "radius", "because"


def _unread(why: object) -> reader.Block:
    return {RADIUS: None, BECAUSE: str(why)}


def reading_at(resolved: reader.Config, root: str, branch: str, base: str,
               commit: str) -> reader.Block:
    try:
        signals = radius_reader.read_at(radius_reader.git_runner(root), resolved, "diff", "", base,
                                        commit)
        found, because = radius_reader.radius_of(signals, radius_reader.thresholds_of(resolved))
        item = holder.item_of(branch)
        kept = radius_reader.kept_readings(research_store.item_dir(
            record_store.record_store(resolved, root), root, item)) if item else []
    except (OSError, ValueError, reader.ConfigError, research_store.ResearchError,
            research_store.Unreadable, record_store.Unreadable) as error:
        return _unread(error)
    said = "; ".join(because)
    if signals["unread"]:
        said += f" (not read: {'; '.join(signals['unread'])})"
    if kept:
        largest = radius_reader.standing(kept)
        if radius_reader.rank(largest) > radius_reader.RADII.index(found):
            return {RADIUS: largest["radius"], BECAUSE: (
                f"read at the {largest['at']} of issue {item}: {'; '.join(largest['because'])}")}
    return {RADIUS: found, BECAUSE: said}


def at_today(resolved: reader.Config, root: str, base: str) -> Callable[[str], str | None]:
    asked = radius_reader.git_runner(root)
    answers: dict[tuple[str, ...], tuple[int, str] | None] = {}

    def run(words: Sequence[str]) -> tuple[int, str] | None:
        key = tuple(words)
        if key not in answers:
            answers[key] = asked(words)
        return answers[key]

    def radius(head: str) -> str | None:
        changed = radius_reader._changed(run, base, head)  # noqa: SLF001
        if changed is None:
            return None
        signals = radius_reader.signals_of(run, resolved, [*changed[0], *changed[1]], [], "HEAD",
                                           None, [])
        return radius_reader.radius_of(signals, radius_reader.thresholds_of(resolved))[0]

    return radius


def _lists(resolved: reader.Config) -> list[reader.Block]:
    stated = [run[reader.WATCHES] for run in resolved.defined_runs()]
    stated += [command[reader.WATCHES] for run in resolved.defined_runs()
               for command in reader.as_blocks(run["commands"])]
    return [reader.as_block(one) for one in stated if one is not None]


EXPRESSIONS: dict[str, re.Pattern[str] | None] = {}


def _expression(glob: str) -> re.Pattern[str] | None:
    if glob not in EXPRESSIONS:
        EXPRESSIONS[glob] = host_checks._glob(glob)  # noqa: SLF001 -- § 2's one reading of a glob
    return EXPRESSIONS[glob]


def _held(globs: reader.Value, path: str) -> bool:
    found = [_expression(one) for one in reader.as_texts(globs)]
    return any(one is not None and one.match(path) is not None for one in found)


class Selection:
    def __init__(self, resolved: reader.Config, base: str, paths: list[str],
                 reading: reader.Block | None) -> None:
        stated = resolved.selection()
        self.stated = stated["mode"] != reader.SELECTION_MODES[0]
        self.paths = paths
        self.reading = reading or _unread("no reading of it is kept for this commit")
        self.radius = self.reading.get(RADIUS)
        self.lists = _lists(resolved) if self.stated else []
        stop = host_checks.selection_for(resolved, base)[BECAUSE]
        self.read = {path for path in paths
                     if any(_held(one[reader.WATCHED_PATHS], path) for one in self.lists)}
        self.whole = reader.as_text(stop) if stop is not None else self._whole(stated)

    def _whole(self, stated: reader.Block) -> str | None:
        because = reader.as_text(self.reading.get(BECAUSE))
        if self.radius not in radius_reader.RADII:
            return f"how much the change can break was not read: {because}"
        if self.radius == LARGE:
            return f"the change's radius is {LARGE}: {because}"
        if not self.paths:
            return "which files the change touches is not known"
        globs = [stated[reader.WATCHED_BY_ALL], *(
            one[key] for one in self.lists for key in (reader.WATCHED_PATHS, reader.WATCHED_IMPORTS))]
        for glob in (glob for stated_globs in globs for glob in reader.as_texts(stated_globs)):
            if _expression(glob) is None:
                return f"`{glob}` cannot be read as a pattern, so what it covers is not known"
        for path in self.paths:
            if _held(stated[reader.WATCHED_BY_ALL], path):
                return f"every check watches `{path}`"
            if path not in self.read and not _held(
                    stated[reader.READ_BY_NONE], path) and not any(
                    _held(one[reader.WATCHED_IMPORTS], path) for one in self.lists):
                return f"`{path}` is in no check's list, so what it reaches is not known"
        return None

    def left_out(self, watched: reader.Value) -> str | None:
        if self.whole is not None or watched is None:
            return None
        one = reader.as_block(watched)
        for path in self.paths:
            if _held(one[reader.WATCHED_PATHS], path):
                return None
            if (self.radius != SMALL or path not in self.read) and _held(one[reader.WATCHED_IMPORTS], path):
                return None
        return (f"the change's radius is {self.radius}, and it changes no file this check "
                + ("reads" if self.radius == SMALL else "reads or reaches directly"))


def told(resolved: reader.Config, root: str, branch: str, base: str, ref: str, commit: str,
         paths: list[str]) -> str | None:
    if host_checks.selection_for(resolved, base)[BECAUSE] is not None:
        return None
    made = Selection(resolved, base, paths, reading_at(resolved, root, branch, ref, commit))
    return LARGE if made.whole is not None else reader.as_text(made.radius)
