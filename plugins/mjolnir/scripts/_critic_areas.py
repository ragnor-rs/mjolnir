from __future__ import annotations

import os
import re
import sys
from collections.abc import Collection, Mapping, Sequence
from typing import NamedTuple

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402
import globs  # noqa: E402
import radius  # noqa: E402

CITATION = "schema.md § 45 → The areas several critics answer for"
AREAS = ("behaviour", "texts", "harm", "structure")
CLASS_LIST = os.path.join(HERE, "..", "skills", "review", "references", "diff.md")
SURFACE_PART = os.path.join(HERE, "..", "config", "schema",
                            "48-s45-the-critic-and-the-reader-that-judges.md")
OPENS = "**The classes the diff is read for"
CLOSES = "Where the diff adds or changes a test"
CLASS = re.compile(r"^- (?:\*\*(?s:.+?)\*\*|.+$)", re.M)
MARKER = re.compile(r"\bArea: `([^`]*)`")
AREA_ROW = re.compile(r"^\| `(\w+)` \| .+ \| .+ \|$", re.M)
AREAS_HEADING = "### The areas several critics answer for"
LINE_OPENS = "Areas: "
SHOWN = 3

READING = r"(?:read|review|judge|check|cover)"
PIECE = (r"(?:rest|remainder|other half|other part|texts|docs?|documents?|documentation|code|"
         r"python|tests?|scripts?|configuration)")
CONFINING = tuple(re.compile(one, re.I) for one in (
    rf"\b{READING} only (?:(?:a|the|your|this|one|these|those) )?(?:first |second |changed )?"
    rf"(?:parts?|half|section|slice|portion|files?|{PIECE})\b",
    r"\byour half\b",
    r"\byour part(?: of (?:the|this) (?:change|diff))? is\b",
    rf"\b(?:other|another|second|first|partner) critic (?:reads|covers|takes|judges|has) "
    rf"(?:the )?(?:changed )?{PIECE}\b",
    rf"\b(?:do not|don't|never|need not|no need to) {READING} (?:any of )?(?:the )?"
    r"(?:rest|remainder|remaining|other half|other part|other files)\b",
    r"\b(?:leave|skip|ignore) the (?:rest|remainder|other half|other part)\b",
    rf"\b(?:limit|confine|restrict) (?:yourself|your (?:{READING}|reading)) to\b",
    r"\b(?:one|a|first|second) half of (?:the|this) (?:change|diff)\b",
))

NEGATED = re.compile(r"\b(?:not|never|don't)(?: to)? $", re.I)


class AreaError(Exception):
    pass


class UnreadError(Exception):
    pass


class Needs(NamedTuple):
    needed: dict[str, list[str]]
    left_out: dict[str, str]


def named(areas: Collection[str]) -> list[str]:
    return [one for one in AREAS if one in areas]


def refused_areas(value: reader.Value) -> str | None:
    if not isinstance(value, list) or not value:
        return "is not a list of one area or more"
    for one in value:
        if not isinstance(one, str) or one not in AREAS:
            return f"names {one!r}, which is not one of {', '.join(AREAS)}"
    return "names an area twice" if len(set(reader.as_texts(value))) != len(value) else None


def classes_of(text: str) -> dict[str, list[str]]:
    listed = text.partition(OPENS)[2].partition(CLOSES)[0]
    opened = list(CLASS.finditer(listed))
    ends = [one.start() for one in opened[1:]] + [len(listed)]
    return {" ".join(listed[one.start() + 2:one.end()].replace("**", "").split()):
            [found.group(1) for found in MARKER.finditer(listed, one.end(), end)]
            for one, end in zip(opened, ends)}


def class_refusals(text: str) -> list[str]:
    classes = classes_of(text)
    if not classes:
        return [f"the list of classes a diff is read for was not found ({CITATION})."]
    out: list[str] = []
    for name, areas in classes.items():
        if len(areas) != 1:
            said = f"states {len(areas)} areas" if areas else "states no area"
            out.append(f"the class {name!r} {said}, and each belongs to exactly one ({CITATION}).")
        elif areas[0] not in AREAS:
            out.append(f"the class {name!r} names {areas[0]!r}, which is not one of "
                       f"{', '.join(AREAS)} ({CITATION}).")
    return out


def surface_areas(text: str) -> tuple[str, ...]:
    section = text.partition(AREAS_HEADING)[2].partition("\n### ")[0]
    return tuple(one.group(1) for one in AREA_ROW.finditer(section))


def _paths(paths: Sequence[str]) -> str:
    said = ", ".join(f"`{one}`" for one in paths[:SHOWN])
    return said + (f" and {len(paths) - SHOWN} more" if len(paths) > SHOWN else "")


def additions(given: Sequence[str]) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for one in given:
        area, _, why = one.partition("=")
        if area not in AREAS:
            raise AreaError(f"`--add {one}` names no area: one of {', '.join(AREAS)}, then `=` "
                            f"and why ({CITATION}).")
        if not why.strip():
            raise AreaError(f"`--add {one}` gives no reason for {area} ({CITATION}).")
        out.append((area, why.strip()))
    return out


def _outward(run: radius.Runner, config: reader.Config, paths: Sequence[str], base: str,
             head: str) -> list[str]:
    fork = radius.listed(run, ["merge-base", base, head])
    before = radius._tracked(run, fork[0].strip()) if fork else None
    tracked = radius._tracked(run, head)
    if before is None or tracked is None:
        return ["which files the change adds could not be read"]
    uncounted = [globs.glob(one) for one in reader.as_texts(config.get(reader.RADIUS_UNCOUNTED))]
    held = set(before)
    out: list[str] = []
    for path in paths:
        if path in held:
            continue
        count, unread = radius.dependents(run, path, head, tracked, uncounted)
        if count:
            out.append(f"adds or moves `{path}`, which {count} other files name")
        elif count is None or unread is not None:
            out.append(f"adds or moves `{path}`, and what names it could not be counted")
    return out


def needs(run: radius.Runner, config: reader.Config, base: str, head: str,
          added: Sequence[tuple[str, str]]) -> Needs:
    needed: dict[str, list[str]] = {"behaviour": ["every change needs it"]}
    left_out: dict[str, str] = {}
    changed = radius._changed(run, base, head)
    if changed is None:
        for area in list(AREAS)[1:]:
            needed[area] = ["the change's paths could not be read, so no area is left out"]
    else:
        present, gone = changed
        touched = [*present, *gone]
        listed = [globs.glob(one) for one in reader.as_texts(config.get("product_documents.files"))]

        def document(path: str) -> bool:
            return path.lower().endswith(globs.TEXTS) or any(one.fullmatch(path) for one in listed)

        texts = [one for one in touched if document(one)]
        if texts:
            needed["texts"] = [f"touches {_paths(texts)}"]
        else:
            left_out["texts"] = "no touched path is a document"
        keys = (reader.RADIUS_GUARDED, reader.RADIUS_IRREVERSIBLE)
        harm = []
        for key in keys:
            patterns = [globs.glob(one) for one in reader.as_texts(config.get(key))]
            hit = [path for path in touched if any(one.fullmatch(path) for one in patterns)]
            if hit:
                harm.append(f"{_paths(hit)} matches `{key.rpartition('.')[2]}`")
        if harm:
            needed["harm"] = harm
        elif all(config.get(key) is None for key in keys):
            needed["harm"] = ["the project states neither `guarded` nor `irreversible`, so no "
                              "path can rule it out"]
        else:
            left_out["harm"] = "no touched path matches `guarded` or `irreversible`"
        outward = _outward(run, config, [one for one in present if not document(one)], base, head)
        if outward:
            needed["structure"] = outward
        else:
            left_out["structure"] = "no file is added or moved that another file names"
    for area, why in added:
        needed.setdefault(area, []).append(why)
        left_out.pop(area, None)
    return Needs({area: needed[area] for area in named(needed)},
                 {area: left_out[area] for area in named(left_out)})


def shared_out(needed: Sequence[str], critics: int) -> list[list[str]]:
    if critics < 1:
        raise AreaError(f"`--critics {critics}` is no count of critics ({CITATION}).")
    held: list[list[str]] = [[] for _ in range(critics)]
    for index in range(max(critics, len(needed))):
        held[index % critics].append(needed[index % len(needed)])
    return [named(one) for one in held]


def areas_line(areas: Sequence[str]) -> str:
    return (f"{LINE_OPENS}{', '.join(areas)}. Start with them, read the whole change, and report "
            "whatever else you see.")


def reply_line(read: Needs) -> str:
    needed = "; ".join(f"{area} ({', '.join(why)})" for area, why in read.needed.items())
    left = "; ".join(f"{area} ({why})" for area, why in read.left_out.items())
    return f"Areas read: {needed}. Left out: {left or 'none'}."


def answer(read: Needs) -> reader.Block:
    return {
        "needed": [{"area": area, "why": list[reader.Value](why)}
                   for area, why in read.needed.items()],
        "left_out": [{"area": area, "why": why} for area, why in read.left_out.items()],
        "reply_line": reply_line(read),
    }


def change_commits(run: radius.Runner, base: str, head: str) -> set[str]:
    ran = run(["rev-list", f"{base}..{head}"])
    if ran is None or ran[0] != 0:
        raise UnreadError(f"the commits between `{base}` and `{head}` could not be read, so no "
                        f"report is known to be about this change ({CITATION}).")
    return set(ran[1].split())


def covered(needed: Sequence[str], reports: Mapping[str, reader.Block],
            commits: Collection[str]) -> tuple[list[str], list[reader.Value]]:
    seen: set[str] = set()
    read: list[reader.Value] = []
    for name, document in reports.items():
        areas = reader.as_texts(document.get("areas"))
        why = ("states no area" if not areas
               else "was read at a commit that is not one of this change's"
               if document.get("head") not in commits else "")
        if why:
            read.append({"report": name, "covers": [], "why": why})
            continue
        seen.update(areas)
        read.append({"report": name, "covers": list[reader.Value](areas)})
    return [area for area in needed if area not in seen], read


def confined(text: str) -> list[str]:
    plain = " ".join(re.sub(r"[*_`]", "", text).split())
    return [found.group(0) for one in CONFINING for found in one.finditer(plain)
            if NEGATED.search(plain[:found.start()]) is None]


def brief_departures(briefs: Sequence[str], by_change: bool) -> list[reader.Value]:
    out: list[reader.Value] = []
    bodies: list[str] = []
    for index, text in enumerate(briefs, start=1):
        lines = text.splitlines()
        stated = [one for one in lines if one.startswith(LINE_OPENS)]
        bodies.append("\n".join(one for one in lines if one not in stated))
        if stated and not by_change:
            out.append({"brief": index, "why": "states areas, and the project's setting gives "
                        "every critic the same brief", "words": stated[0]})
        if by_change:
            areas = stated[0][len(LINE_OPENS):].partition(". ")[0].split(", ") if stated else []
            if len(stated) != 1 or refused_areas(reader.as_value(areas)) is not None \
                    or stated[0] != areas_line(areas):
                out.append({"brief": index, "why": "does not carry the one areas line `critic.py "
                            "areas` printed", "words": stated[0] if stated else ""})
        for words in confined(text):
            out.append({"brief": index, "why": "confines the critic to part of the change",
                        "words": words})
        if bodies[index - 1] != bodies[0]:
            out.append({"brief": index, "why": "is not the brief the first critic is given"
                        + (", its areas line apart" if by_change else ""), "words": ""})
    return out
