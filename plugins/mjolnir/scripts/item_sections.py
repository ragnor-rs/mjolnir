#!/usr/bin/env python3
"""Hold a work item's body to its template's semantic sections and the declared ones.

§ 4.4 names the semantic sections the procedure depends on -- the outcome, the
acceptance condition, the reproduction -- and `work_item.template.declared` is
where a project requires sections of its own, an implementation plan written
from a scan of the code being the measured case. ⛔ **This module states no
rule of its own.** Which sections a template carries, the keys an entry
carries, and what a body owes a section are `../config/schema.md` § 4.4's,
read through the shared reader; what this module owns is reading a body
against them, once, for the filing role that writes a body and for anyone
reading one back.

What it refuses, under `template.carrier: file`, of the semantic sections --
each template's set read off the file `by_type` names, through the headings
`sections` maps:

  * a body carrying **no semantic section at all**;
  * semantic sections carried together that **no one template carries**;
  * a section **the template the body owes carries**, missing -- the one
    `by_type` keys the item's type to where `--type` is given, otherwise what
    every template the body may be using carries;
  * a semantic section **the type's template does not carry**;
  * a semantic section the body carries with **nothing under it**.

What it refuses, per declared section:

  * a **required** section the body does not carry;
  * a section the body carries with **nothing under it** -- required or not,
    since a heading with nothing under it reads as answered;
  * a section whose `source` is `code` that **names no file**, a file being a
    repository-relative path in backticks;
  * given `--code-root`, a named file that **is not there**, or a path that is
    not repository-relative at all.

⚠️ **What it cannot see is whether the files named are the files read.** A
reference to a real file passes whether or not anybody opened it; § 4.4 states
that limit and this module does not narrow it.

It also composes and holds the dated section that § 3's `tracker.duplicate:
append` adds to a confirmed duplicate, under § 4.4's `sections.addendum`. What
it refuses there:

  * a body whose text before the section is **not the existing body exactly**;
  * **no dated section, or more than one**, after the existing body;
  * a heading that is **not the project's wording with a date in it**;
  * a section with **nothing under it**.

`register` reads a body against § 8's item triple instead: every section the
triple governs is read for a fenced block, a span in backticks, a path and an
identifier, each reported as a finding for the filing role to judge. Which
sections are governed, and what the reading cannot see, are § 8's.

Usage:
    item_sections.py [--skills-root DIR]   the sections this project declares
    item_sections.py check --body-file PATH [--code-root DIR] [--type TYPE]
                                           hold a body to its template's
                                           semantic sections and the declared
                                           ones
    item_sections.py addendum --before PATH --material PATH [--date YYYY-MM-DD]
                                           a confirmed duplicate's body with its
                                           dated section added
    item_sections.py appended --before PATH --after PATH
                                           hold that body to the existing one
    item_sections.py register --body-file PATH
                                           read the governed sections for code
    item_sections.py --self-test           assert every answer against planted
                                           bodies, then report this project's own

Exit status: 0 the body holds, 1 it does not, 2 the configuration, the body or
a template file could not be read, 3 this project carries no template file and
declares no section -- or, for `addendum` and
`appended`, states `rewrite`, so there is no dated section to compose or hold --
or, for `register`, states no item audience. ⚠️ The last is § 11's
rule at a command line: *nothing to hold a body to* collapsed into 0 reads as a
body checked and passed, and a filing role reading 3 files as it did before the
key existed.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
from typing import TypedDict

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config  # noqa: E402 -- the one reader of the surface

NOTHING_DECLARED = 3

# An ATX heading at any level, matched on its text: § 4.4 reads a heading as
# § 20 does, the level and the casing being formatting rather than the fact.
HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})")
# A line that carries no claim: blank, a rule, or a comment the host hides.
NOISE = re.compile(r"^\s*(?:-{3,}|\*{3,}|_{3,}|<!--.*-->)?\s*$")
# A file named in backticks. ⚠️ A trailing line reference (`a/b.py:12`, `:3-9`)
# is part of how a file is cited and not part of its path.
CITED = re.compile(r"`([^`\s]+)`")
LINE_REFERENCE = re.compile(r":\d+(?:-\d+)?$")


def _group(match: re.Match[str], group: int) -> str:
    """The text a numbered group of `match` caught."""
    caught: str = match.group(group)
    return caught


def _findall(pattern: re.Pattern[str], text: str) -> list[str]:
    """Every match of a pattern with at most one group, as the text it caught."""
    caught: list[str] = pattern.findall(text)
    return caught


class Problem(TypedDict):
    """One problem `hold` finds, naming the declared section it is about."""

    section: str
    heading: str
    problem: str


class Finding(TypedDict):
    """One code, path or identifier `register_findings` finds in a governed line."""

    section: str
    line: int
    carries: str
    text: str


def declared(configuration: config.Config) -> list[config.Block]:
    """The sections this project declares, `[]` being its stated absence."""
    return config.as_blocks(configuration.get(config.DECLARED))


def sections_of(body: str) -> dict[str, list[str]]:
    """Each heading's text, folded, mapped to the lines under it.

    A section runs to the next heading at its own level or above. ⛔ Lines inside
    a fenced block are content and never headings: a quoted shell comment opens
    with the same character an ATX heading does.
    """
    found: dict[str, list[str]] = {}
    open_sections: list[tuple[int, str]] = []
    fenced = None
    for line in body.splitlines():
        fence = FENCE.match(line)
        if fence:
            marker = _group(fence, 1)[0]
            fenced = None if fenced == marker else (fenced or marker)
        heading = None if fenced or fence else HEADING.match(line)
        if heading:
            level = len(_group(heading, 1))
            open_sections = [(lvl, key) for lvl, key in open_sections if lvl < level]
            key = _group(heading, 2).strip().casefold()
            found.setdefault(key, [])
            open_sections.append((level, key))
            continue
        for _level, key in open_sections:
            found[key].append(line)
    return found


ENTRY = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?(?P<text>.+?)\s*$")


def _listed_and_beside(lines: list[str]) -> tuple[list[str], list[str]]:
    entries: list[str] = []
    paragraphs: list[str] = []
    into = paragraphs
    fenced: str | None = None
    apart = True
    for line in lines:
        fence = FENCE.match(line)
        if fence:
            marker = _group(fence, 1)[0]
            fenced = None if fenced == marker else (fenced or marker)
            apart = True
            continue
        if fenced:
            continue
        if NOISE.match(line):
            apart = True
            continue
        entry = ENTRY.match(line)
        if entry:
            entries.append(str(entry["text"]))
            into = entries
        elif into and (not apart or (into is entries and line[:1] in (" ", "\t"))):
            into[-1] += " " + line.strip()
        else:
            paragraphs.append(line.strip())
            into = paragraphs
        apart = False
    return entries, paragraphs


def criteria_under(body: str, heading: str) -> list[str] | None:
    lines = sections_of(body).get(_fold(heading))
    if lines is None:
        return None
    entries, paragraphs = _listed_and_beside(lines)
    return entries or paragraphs


def beside_the_list(body: str, heading: str) -> list[str]:
    entries, paragraphs = _listed_and_beside(sections_of(body).get(_fold(heading)) or [])
    return [one for one in paragraphs if not one.rstrip("*_ ").endswith(":")] if entries else []


def _content(lines: list[str]) -> list[str]:
    return [line for line in lines if not NOISE.match(line)]


def cited_files(lines: list[str]) -> list[str]:
    """Every path a section names in backticks, in the order it names them.

    A path is a token with a separator or an extension; a backticked word with
    neither is code or a key and not a file.
    """
    files: list[str] = []
    for line in lines:
        for token in _findall(CITED, line):
            path = LINE_REFERENCE.sub("", token)
            if ("/" in path or re.search(r"\.\w+$", path)) and path not in files:
                files.append(path)
    return files


def _outside(path: str) -> bool:
    return os.path.isabs(path) or ".." in path.replace("\\", "/").split("/")


SEMANTIC = ("outcome", "acceptance", "reproduction")
TEMPLATE_CARRIER = "work_item.template.carrier"


class TemplateUnread(Exception):
    """A template file `by_type` names could not be read, which is not a pass."""


def _fold(heading: str) -> str:
    return heading.strip().casefold()


def semantic_headings(configuration: config.Config) -> dict[str, str]:
    """Each of § 4.4's semantic sections `sections` maps, to the heading it maps it to.

    Empty where the project carries no template file: under `carrier: none` the
    filing role chooses its own headings, so there is no heading to hold a body to.
    """
    if configuration.get(TEMPLATE_CARRIER) != "file":
        return {}
    mapped = config.as_block(configuration.get("work_item.template.sections") or {})
    return {name: str(mapped[name]).strip() for name in SEMANTIC
            if isinstance(mapped.get(name), str) and str(mapped[name]).strip()}


def templates(configuration: config.Config) -> dict[str, set[str]]:
    """Each template file `by_type` names, to the semantic sections its headings carry.

    ⛔ Read off the files the configuration names, through the headings `sections`
    maps -- never off a body's own headings -- since which sections a template
    carries is what identifies the template a body uses (§ 4.4). Empty where
    `by_type` names none.
    """
    headings = semantic_headings(configuration)
    directory = str(configuration.get("work_item.template.dir") or "")
    named = config.as_block(configuration.get("work_item.template.by_type") or {})
    carried: dict[str, set[str]] = {}
    for file_name in named.values():
        name = str(file_name)
        if name in carried:
            continue
        path = os.path.join(configuration.skills_root, directory, name)
        try:
            with open(path, encoding="utf-8") as handle:
                found = sections_of(handle.read())
        except (OSError, UnicodeDecodeError) as exc:
            raise TemplateUnread(f"the template {path} could not be read: {exc}") from exc
        carried[name] = {section for section, heading in headings.items()
                         if _fold(heading) in found}
    return carried


PROCEDURES_OWN = {"outcome", "acceptance"}


def template_for(configuration: config.Config, item_type: str | None) -> str | None:
    """The template file `by_type` keys the item's type to, or None where it keys none."""
    if item_type is None:
        return None
    named = config.as_block(configuration.get("work_item.template.by_type") or {})
    chosen = named.get(item_type)
    return str(chosen) if chosen is not None else None


def hold_template(configuration: config.Config, found: dict[str, list[str]],
                  item_type: str | None = None) -> list[Problem]:
    """Every problem a body has against the semantic sections its template owes.

    Where the item's type is given and `by_type` keys it, that template owes its
    sections, and a semantic section it does not carry is a type the body does
    not agree with. Otherwise the templates a body may be using are those
    carrying every semantic section it carries, and it owes each section all of
    them carry. Where `by_type` names no file, the outcome and the acceptance
    condition are owed, being the procedure's rather than a template's. Each
    section it carries holds something, and a body carrying none is a note
    rather than work (§ 4.4).
    """
    headings = semantic_headings(configuration)
    if not headings:
        return []
    problems: list[Problem] = []
    carried = {name for name, heading in headings.items() if _fold(heading) in found}
    if not carried:
        return [{"section": ", ".join(headings), "heading": " | ".join(headings.values()),
                 "problem": "the body carries no section of any template, which is a note "
                            "rather than work"}]
    owed = carried | (PROCEDURES_OWN & set(headings))
    known = templates(configuration)
    typed = template_for(configuration, item_type)
    if typed is not None and typed in known:
        owed = known[typed] | carried
        for name in SEMANTIC:
            if name in carried and name not in known[typed]:
                problems.append({"section": name, "heading": headings[name],
                                 "problem": f"carried, and {typed}, the template the type "
                                            f"{item_type!r} uses, does not carry it"})
    elif known:
        candidates = [name for name, sections in known.items() if carried <= sections]
        if not candidates:
            names = ", ".join(name for name in SEMANTIC if name in carried)
            return [{"section": names,
                     "heading": " | ".join(headings[name] for name in SEMANTIC
                                           if name in carried),
                     "problem": f"carried together, which no one template carries "
                                f"({', '.join(sorted(known))})"}]
        owed = set.intersection(*(known[name] for name in candidates))
    for name in SEMANTIC:
        if name not in owed:
            continue
        key = _fold(headings[name])
        if key not in found:
            problems.append({"section": name, "heading": headings[name],
                             "problem": "the template this body uses carries it, and the "
                                        "body does not"})
        elif not _content(found[key]):
            problems.append({"section": name, "heading": headings[name],
                             "problem": "carried with nothing under it, which reads as "
                                        "answered"})
    return problems


def hold(configuration: config.Config, body: str,
         code_root: str | None = None, item_type: str | None = None) -> list[Problem]:
    """Every problem a body has against its template's sections and the declared ones.

    `[]` where it holds. Raises `TemplateUnread` where a template file the
    configuration names cannot be read.
    """
    found = sections_of(body)
    problems: list[Problem] = hold_template(configuration, found, item_type)

    def problem(entry: config.Block, what: str) -> None:
        problems.append({"section": config.as_text(entry["name"]),
                         "heading": config.as_text(entry["heading"]), "problem": what})

    for entry in declared(configuration):
        key = config.as_text(entry["heading"]).strip().casefold()
        if key not in found:
            if entry["required"]:
                problem(entry, "required, and the body does not carry it")
            continue
        content = _content(found[key])
        if not content:
            problem(entry, "carried with nothing under it, which reads as answered")
            continue
        if entry["source"] != "code":
            continue
        files = cited_files(content)
        if not files:
            problem(entry, "sourced from the code and names no file it read, as a "
                           "repository-relative path in backticks")
            continue
        if code_root is None:
            continue
        for path in files:
            if _outside(path):
                problem(entry, f"names {path!r}, which is not a repository-relative path")
            elif not os.path.exists(os.path.join(code_root, path)):
                problem(entry, f"names {path!r}, which is not in {code_root}")
    return problems


# --- § 3's append mode -----------------------------------------------------

APPEND = "append"


def duplicate_mode(configuration: config.Config) -> str:
    """§ 3's `tracker.duplicate`, with the default the reader applies."""
    return str(configuration.get("tracker.duplicate"))


def addendum_heading(configuration: config.Config) -> str:
    """§ 4.4's `sections.addendum`, carrying `{date}` once by the reader's rule."""
    return str(configuration.get(config.ADDENDUM))


def _level(body: str) -> int:
    """The level of the body's first heading outside a fence, `##` where it has none."""
    fenced = None
    for line in body.splitlines():
        fence = FENCE.match(line)
        if fence:
            marker = _group(fence, 1)[0]
            fenced = None if fenced == marker else (fenced or marker)
            continue
        heading = None if fenced else HEADING.match(line)
        if heading:
            return len(_group(heading, 1))
    return 2


def _spaced(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def _dated(configuration: config.Config, line: str) -> str | None:
    """The date a line carries where it is the project's dated heading, else None.

    Matched as § 4.4 matches a heading: the text alone, at any level and in any
    case, a run of spaces being formatting rather than wording.
    """
    heading = HEADING.match(line)
    if not heading:
        return None
    before, after = addendum_heading(configuration).split(config.DATE_SLOT)
    pattern = (re.escape(_spaced(before).lstrip()) + r"(\d{4}-\d{2}-\d{2})"
               + re.escape(_spaced(after).rstrip()))
    found = re.fullmatch(pattern, _spaced(_group(heading, 2).strip()), re.IGNORECASE)
    return _group(found, 1) if found else None


def compose(configuration: config.Config, before: str, material: str, date: str) -> str:
    """The existing body byte for byte, then one dated section carrying `material`."""
    heading = addendum_heading(configuration).replace(config.DATE_SLOT, date)
    if not before or before.endswith("\n\n"):
        gap = ""
    elif before.endswith("\n"):
        gap = "\n"
    else:
        gap = "\n\n"
    return f"{before}{gap}{'#' * _level(before)} {heading}\n\n{material.strip()}\n"


def hold_appended(configuration: config.Config, before: str, after: str) -> list[str]:
    """Every problem `after` has as `before` with one dated section added; `[]` holds."""
    if not after.startswith(before):
        return ["the text before the dated section is not the existing body exactly, "
                "so what was accepted has changed"]
    lines = after[len(before):].splitlines()
    content = [line for line in lines if not NOISE.match(line)]
    if not content:
        return ["nothing follows the existing body, so no dated section was added"]
    problems: list[str] = []
    if _dated(configuration, content[0]) is None:
        problems.append(f"what follows the existing body opens with {content[0].strip()!r}, "
                        "which is not the project's dated heading")
    dated = [i for i, line in enumerate(lines) if _dated(configuration, line) is not None]
    if len(dated) > 1:
        problems.append(f"{len(dated)} dated sections follow the existing body, and one "
                        "filing adds one")
    for index in dated[:1]:
        stamp = _dated(configuration, lines[index])
        if stamp is None:
            continue
        try:
            datetime.date.fromisoformat(stamp)
        except ValueError:
            problems.append(f"the heading's date {stamp!r} is not a calendar date")
        if not [line for line in lines[index + 1:] if not NOISE.match(line)]:
            problems.append("the dated section has nothing under it, which reads as "
                            "material added")
    return problems


# --- who the governed sections are written for (§ 8) ------------------------

NO_AUDIENCE = 3

INLINE_CODE = re.compile(r"`[^`]+`")
# A URL, an autolink and a link's target are not prose and § 8 keeps them as
# they are, so each is taken out before a path or an identifier is looked for.
URL = re.compile(r"<[^>\s]+>|\]\([^)]*\)|\b[a-z][a-z0-9+.-]*://\S+", re.IGNORECASE)
PATH = re.compile(r"(?<![\w/])(?:~|\.{1,2})?/?(?:[\w.-]+/)+[\w-]+\.\w+\b")
IDENTIFIERS = (
    ("a name joined by underscores", re.compile(r"\b[A-Za-z0-9]+(?:_[A-Za-z0-9]+)+\b")),
    ("a name with a capital inside a lowercase word",
     re.compile(r"\b[a-z][a-z0-9]*[A-Z][A-Za-z0-9]*\b")),
    ("a name followed by ()", re.compile(r"\b[A-Za-z_][\w.]*\(\)")),
)


def audience(configuration: config.Config) -> config.Block | None:
    """§ 8's item triple, or None where the project states no reader for an item."""
    triple = configuration.get(config.ITEM_AUDIENCE)
    return dict(triple) if isinstance(triple, dict) else None


def exempt_headings(configuration: config.Config) -> set[str]:
    """The headings, folded, of the sections the triple does not govern."""
    triple: config.Block = audience(configuration) or {}
    headings = config.item_section_headings(configuration.data)
    return {headings[name.strip()].casefold() for name in config.as_texts(triple.get("exempt"))
            if headings.get(name.strip())}


PROSE, OPENS, FENCED = "prose", "opens", "fenced"


def governed_lines(body: str, exempt: set[str]) -> list[tuple[str, int, str, str]]:
    """(the section's heading, the line number, the line, its state) per governed line.

    The state is `opens` on the line opening a fenced block, `fenced` on every
    line inside one and on its closing line, and `prose` otherwise. ⛔ A block is
    closed only by its own marker, so a `~~~` line inside a backtick block is
    content. A line is exempt where any heading open above it is exempt, so a
    section's subsections go with it. Heading lines are the template's and not
    read here.
    """
    lines: list[tuple[str, int, str, str]] = []
    open_sections: list[tuple[int, str]] = []
    fenced = None
    for number, line in enumerate(body.splitlines(), start=1):
        fence = FENCE.match(line)
        heading = None if fenced or fence else HEADING.match(line)
        if heading:
            level = len(_group(heading, 1))
            open_sections = [(lvl, text) for lvl, text in open_sections if lvl < level]
            open_sections.append((level, _group(heading, 2).strip()))
            continue
        state = FENCED if fenced else PROSE
        if fence:
            marker = _group(fence, 1)[0]
            if fenced is None:
                fenced, state = marker, OPENS
            elif fenced == marker:
                fenced = None
        if any(text.casefold() in exempt for _lvl, text in open_sections):
            continue
        where = open_sections[-1][1] if open_sections else "(before the first heading)"
        lines.append((where, number, line, state))
    return lines


def register_findings(configuration: config.Config, body: str) -> list[Finding]:
    """Every code, path or identifier a governed section carries; `[]` where none."""
    findings: list[Finding] = []

    def finding(section: str, number: int, what: str, text: str) -> None:
        findings.append({"section": section, "line": number, "carries": what, "text": text})

    for section, number, line, state in governed_lines(body, exempt_headings(configuration)):
        # ⚠️ One finding per block, at its opening line, rather than one per line.
        if state == OPENS:
            finding(section, number, "a fenced block", line.strip())
        if state != PROSE:
            continue
        for span in _findall(INLINE_CODE, line):
            finding(section, number, "a span in backticks", span)
        prose = URL.sub(" ", INLINE_CODE.sub(" ", line))
        for path in _findall(PATH, prose):
            finding(section, number, "a path", path)
        prose = PATH.sub(" ", prose)
        for what, pattern in IDENTIFIERS:
            for match in _findall(pattern, prose):
                finding(section, number, f"an identifier: {what}", match)
    return findings


# --- the suite -------------------------------------------------------------


def _child(block: config.Block, key: str) -> config.Block:
    """The mapping under `key`, set to an empty one where none is there yet."""
    child = block.get(key)
    if not isinstance(child, dict):
        child = {}
        block[key] = child
    return child


def _a_project(tmp: str, entries: list[config.Value] | None = None,
               addendum: str | None = None,
               triple: config.Block | None = None, *,
               template_files: dict[str, str] | None = None,
               carrier_none: bool = False,
               sections: dict[str, str] | None = None) -> config.Config:
    """A loadable configuration in a tree of its own, declaring `entries` or nothing.

    Built from an example rather than written here, for the reason the sibling
    consumers' fixtures are: a configuration the shared reader would refuse makes
    every answer below an answer about nothing.
    """
    example = os.path.join(config.EXAMPLES, "github-issues.yaml")
    with open(example, encoding="utf-8") as handle:
        data = config.as_block(config._load_yaml(handle.read(), example))
    data["roots"] = {"code": "."}
    template = _child(_child(data, "work_item"), "template")
    if entries is None:
        template.pop("declared", None)
    else:
        template["declared"] = entries
    if addendum is not None:
        _child(data, "tracker")["duplicate"] = "append"
        _child(template, "sections")["addendum"] = addendum
    if triple is not None:
        language = config.as_block(data["language"])
        _child(language, "artifacts")["work_item"] = {
            "language": language["work_item"], **triple}
    if sections is not None:
        _child(template, "sections").update(sections)
    if carrier_none:
        template.clear()
        template.update({"carrier": "none", "absent_reason": "planted"})
        if entries is not None:
            template["declared"] = entries
    os.makedirs(os.path.join(tmp, ".claude", "templates"), exist_ok=True)
    for name, text in (TEMPLATE_FILES if template_files is None else template_files).items():
        with open(os.path.join(tmp, ".claude", "templates", name), "w",
                  encoding="utf-8") as handle:
            handle.write(text)
    with open(os.path.join(tmp, config.CONFIG_PATH), "w", encoding="utf-8") as handle:
        handle.write(config._dump_yaml(data, allow_unicode=True))
    return config.load(tmp)


def _write(path: str, text: str) -> bool:
    """Write `text` to `path`, true so a check can do it inline."""
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return True


# The example's two template files, as a project carrying them would write them:
# the defect template carries a reproduction and the feature template does not,
# which is § 4.4's measured shape.
TEMPLATE_FILES = {
    "bug.md": "### Reproduction\n\n1.\n\n### Outcome\n\n\n### Acceptance check\n\n- \n",
    "feature.md": "### Outcome\n\n\n### Acceptance check\n\n- \n",
}


A_PLAN: config.Block = {
    "name": "plan",
    "heading": "Implementation plan",
    "fills": "the steps the work takes, read off a scan of the code",
    "source": "code",
    "required": True,
}
A_NOTE: config.Block = {
    "name": "notes",
    "heading": "Notes from the requester",
    "fills": "anything the person added that is not the outcome",
    "source": "request",
    "required": False,
}

A_BODY = """### Outcome

Something is possible.

### Implementation plan

1. Change the reader, read from `lib/reader.py:40-60`.
2. Then the consumer in `lib/consumer.py`.

### Acceptance check

- It holds.
"""


def self_test() -> int:  # noqa: C901 -- one assertion per property, read in order
    """Assert every answer against planted bodies, then report this project's own."""
    import tempfile

    failures: list[str] = []
    ran = 0

    def check(label: str, condition: bool, detail: str = "") -> None:
        nonlocal ran
        ran += 1
        print(f"  {'ok  ' if condition else 'FAIL'}  {label}"
              + (f": {detail}" if detail and not condition else ""))
        if not condition:
            failures.append(label)

    def problems_of(project: config.Config, body: str, root: str | None = None) -> list[str]:
        return [each["problem"] for each in hold(project, body, root)]

    print("the facts this module reads rather than carries")
    check(
        "the reader this module loaded is the one beside it",
        os.path.dirname(os.path.abspath(config.__file__)) == HERE,
        f"imported {config.__file__}, which is not in this tree",
    )

    print("\nthe criteria listed under one heading")
    listed = ("## Accept\n\n- [ ] one\n  goes on\n* two\nlazily\n1. three\n2) four\n\n"
              "```\n- not one\n```\n\nA note after them.\n\n## Other\n\n- elsewhere\n")
    check("⛔ every entry, bulleted or numbered, with its continuation and nothing fenced or beside",
          criteria_under(listed, "accept") == ["one goes on", "two lazily", "three", "four"],
          str(criteria_under(listed, "accept")))
    check("⛔ a paragraph beside the entries is given apart, and a line introducing them is not",
          beside_the_list("Accept:\n" + listed.replace("## Accept\n", "## Accept\n\nAll hold:\n"), "accept")
          == ["A note after them."] and beside_the_list("# A\n\nFirst.\n", "A") == [])
    check("each paragraph where there is no entry",
          criteria_under("# A\n\nFirst\nline.\n\n<!-- x -->\n\nSecond.\n", "A")
          == ["First line.", "Second."])
    check("a heading the body lacks is None, and one with nothing under it is empty",
          criteria_under(listed, "Absent") is None and criteria_under("# A\n\n# B\n", "A") == [])

    with tempfile.TemporaryDirectory() as tmp:
        project = _a_project(tmp, [A_PLAN, A_NOTE])
        check("a project's declared sections are read through the shared reader",
              [each["name"] for each in declared(project)] == ["plan", "notes"],
              str(declared(project)))

        print()
        print("a body holding every declared section")
        check("a body carrying the required section, filled and citing files, holds",
              problems_of(project, A_BODY) == [], str(hold(project, A_BODY)))
        check("an optional section the body leaves out is not a problem",
              problems_of(project, A_BODY) == [])
        check("the heading is matched at another level and in another case",
              problems_of(project, A_BODY.replace("### Implementation plan",
                                                  "## IMPLEMENTATION Plan")) == [])

        print()
        print("planted violations, each refused")
        missing = A_BODY.replace("### Implementation plan", "### Something else")
        check("a required section the body does not carry is refused",
              problems_of(project, missing) == ["required, and the body does not carry it"],
              str(hold(project, missing)))
        empty = "### Implementation plan\n\n---\n\n### Acceptance check\n\n- It holds.\n"
        check("a required section with nothing but a rule under it is refused",
              any("nothing under it" in p for p in problems_of(project, empty)),
              str(hold(project, empty)))
        empty_note = A_BODY + "\n### Notes from the requester\n\n<!-- none -->\n"
        check("an optional section carried empty is refused too",
              problems_of(project, empty_note)
              == ["carried with nothing under it, which reads as answered"],
              str(hold(project, empty_note)))
        uncited = A_BODY.replace("`lib/reader.py:40-60`", "the reader").replace(
            "`lib/consumer.py`", "the consumer")
        check("a code-sourced section naming no file is refused",
              any("names no file" in p for p in problems_of(project, uncited)),
              str(hold(project, uncited)))
        keyword = A_BODY.replace("`lib/reader.py:40-60`", "`declared`").replace(
            "`lib/consumer.py`", "`hold`")
        check("a backticked word with no separator or extension is not a file",
              any("names no file" in p for p in problems_of(project, keyword)),
              str(hold(project, keyword)))
        request_sourced = _a_project(os.path.join(tmp, "r"),
                                     [{**A_PLAN, "source": "request"}])
        check("a request-sourced section owes no file",
              problems_of(request_sourced, uncited) == [], str(hold(request_sourced, uncited)))
        nested = A_BODY.replace("2. Then", "#### Detail\n\n2. Then")
        check("a deeper heading inside a section stays part of it",
              problems_of(project, nested) == [], str(hold(project, nested)))
        fenced = ("### Implementation plan\n\n```sh\n# a comment, not a heading\n```\n"
                  "Read `lib/reader.py`.\n\n### Outcome\n\nIt works.\n\n"
                  "### Acceptance check\n\n- It holds.\n")
        check("a line inside a fenced block is not read as a heading",
              problems_of(project, fenced) == [], str(hold(project, fenced)))
        sibling = A_BODY.replace("1. Change", "### Acceptance check\n\n1. Change")
        check("a sibling heading closes the section, so content after it is not the section's",
              problems_of(project, sibling)
              == ["carried with nothing under it, which reads as answered"],
              str(hold(project, sibling)))

        print()
        print("files named, checked against a code root where one is given")
        root = os.path.join(tmp, "code")
        os.makedirs(os.path.join(root, "lib"))
        for name in ("reader.py", "consumer.py"):
            with open(os.path.join(root, "lib", name), "w", encoding="utf-8") as handle:
                handle.write("")
        check("files present in the code root hold",
              problems_of(project, A_BODY, root) == [], str(hold(project, A_BODY, root)))
        os.remove(os.path.join(root, "lib", "consumer.py"))
        check("a named file absent from the code root is refused",
              problems_of(project, A_BODY, root)
              == [f"names 'lib/consumer.py', which is not in {root}"],
              str(hold(project, A_BODY, root)))
        escaping = A_BODY.replace("`lib/consumer.py`", "`../elsewhere/secret.py`")
        check("a path climbing out of the code root is refused",
              any("not a repository-relative path" in p
                  for p in problems_of(project, escaping, root)),
              str(hold(project, escaping, root)))
        check("without a code root, presence is not asked",
              problems_of(project, A_BODY) == [])

        print()
        print("the command line")
        body_file = os.path.join(tmp, "body.md")
        with open(body_file, "w", encoding="utf-8") as handle:
            handle.write(A_BODY)
        check("a holding body exits 0",
              main(["check", "--skills-root", tmp, "--body-file", body_file]) == 0)
        with open(body_file, "w", encoding="utf-8") as handle:
            handle.write(missing)
        check("a body that does not hold exits 1",
              main(["check", "--skills-root", tmp, "--body-file", body_file]) == 1)
        check("a body that cannot be read exits 2 rather than reading as empty",
              main(["check", "--skills-root", tmp, "--body-file",
                    os.path.join(tmp, "absent.md")]) == 2)
        bare = os.path.join(tmp, "bare")
        _a_project(bare, carrier_none=True)
        check("a project carrying no template file and declaring none exits 3 and files "
              "as before",
              main(["check", "--skills-root", bare, "--body-file", body_file])
              == NOTHING_DECLARED)
        check("and its declared list reads as empty rather than absent",
              declared(config.load(bare)) == [])
        undeclared = os.path.join(tmp, "undeclared")
        _a_project(undeclared)
        with open(body_file, "w", encoding="utf-8") as handle:
            handle.write("### Implementation plan\n\nRead `lib/reader.py`.\n")
        check("a project declaring none but carrying template files still holds a body to "
              "them, exiting 1",
              main(["check", "--skills-root", undeclared, "--body-file", body_file]) == 1)
        check("and exits 0 on a body its template holds",
              _write(body_file, A_BODY)
              and main(["check", "--skills-root", undeclared, "--body-file", body_file]) == 0)
        unreadable = os.path.join(tmp, "unreadable")
        _a_project(unreadable, template_files={"bug.md": TEMPLATE_FILES["bug.md"]})
        check("a template file the configuration names and nobody can read exits 2, "
              "not a pass",
              main(["check", "--skills-root", unreadable, "--body-file", body_file]) == 2)

        print()
        print("the semantic sections the template a body uses carries (§ 4.4)")
        semantic = _a_project(os.path.join(tmp, "semantic"))
        check("each template's semantic sections are read off the file `by_type` names",
              templates(semantic) == {"bug.md": {"reproduction", "outcome", "acceptance"},
                                      "feature.md": {"outcome", "acceptance"}},
              str(templates(semantic)))
        blank_acceptance = A_BODY.replace("- It holds.", "")
        check("an empty acceptance section is refused, naming the section and its heading",
              hold(semantic, blank_acceptance)
              == [{"section": "acceptance", "heading": "Acceptance check",
                   "problem": "carried with nothing under it, which reads as answered"}],
              str(hold(semantic, blank_acceptance)))
        no_acceptance = A_BODY.replace("### Acceptance check\n\n- It holds.\n", "")
        check("a missing acceptance section is refused, every template carrying one",
              hold(semantic, no_acceptance)
              == [{"section": "acceptance", "heading": "Acceptance check",
                   "problem": "the template this body uses carries it, and the body does "
                              "not"}],
              str(hold(semantic, no_acceptance)))
        no_outcome = A_BODY.replace("### Outcome\n\nSomething is possible.\n", "")
        check("a missing outcome section is refused the same way",
              [each["section"] for each in hold(semantic, no_outcome)] == ["outcome"],
              str(hold(semantic, no_outcome)))
        blank_outcome = A_BODY.replace("Something is possible.", "<!-- fill -->")
        check("an outcome section holding only a hidden comment is refused as empty",
              [each["section"] for each in hold(semantic, blank_outcome)] == ["outcome"],
              str(hold(semantic, blank_outcome)))
        defect = "### Reproduction\n\n1. Run it.\n\n" + A_BODY
        check("a defect body carrying a filled reproduction holds",
              hold(semantic, defect) == [], str(hold(semantic, defect)))
        blank_steps = defect.replace("1. Run it.", "")
        check("an empty reproduction on a defect body is refused",
              [each["section"] for each in hold(semantic, blank_steps)] == ["reproduction"],
              str(hold(semantic, blank_steps)))
        check("a feature body owes no reproduction, its template carrying none",
              hold(semantic, A_BODY) == [], str(hold(semantic, A_BODY)))
        reproduction_only = "### Reproduction\n\n1. Run it.\n"
        check("a body carrying a reproduction owes what the defect template carries",
              [each["section"] for each in hold(semantic, reproduction_only)]
              == ["outcome", "acceptance"], str(hold(semantic, reproduction_only)))
        templateless = "### Something\n\nWords.\n"
        check("a body carrying no section of any template is refused",
              [each["problem"] for each in hold(semantic, templateless)]
              == ["the body carries no section of any template, which is a note rather "
                  "than work"], str(hold(semantic, templateless)))
        apart = _a_project(os.path.join(tmp, "apart"), template_files={
            "bug.md": "### Reproduction\n\n### Acceptance check\n",
            "feature.md": "### Outcome\n\n### Acceptance check\n"})
        mixed = "### Reproduction\n\n1. Run it.\n\n### Outcome\n\nIt works.\n"
        check("sections carried together that no one template carries are refused",
              [each["problem"] for each in hold(apart, mixed)]
              == ["carried together, which no one template carries (bug.md, feature.md)"],
              str(hold(apart, mixed)))
        none_carried = _a_project(os.path.join(tmp, "none"), carrier_none=True)
        check("a project with `template.carrier: none` holds a body to no template",
              hold(none_carried, templateless) == [], str(hold(none_carried, templateless)))

        print()
        print("the item's type, read through `by_type`, deciding the template")
        check("a defect body leaving the reproduction out is refused once its type is given",
              hold(semantic, A_BODY, item_type="bug")
              == [{"section": "reproduction", "heading": "Reproduction",
                   "problem": "the template this body uses carries it, and the body does "
                              "not"}],
              str(hold(semantic, A_BODY, item_type="bug")))
        check("the same body holds as a feature, whose template carries no reproduction",
              hold(semantic, A_BODY, item_type="feature") == [],
              str(hold(semantic, A_BODY, item_type="feature")))
        check("a section the type's template does not carry is refused as a mismatch",
              [each["problem"] for each in hold(semantic, defect, item_type="chore")]
              == ["carried, and feature.md, the template the type 'chore' uses, does not "
                  "carry it"], str(hold(semantic, defect, item_type="chore")))
        check("a type `by_type` keys no template to falls back to what the body carries",
              hold(semantic, A_BODY, item_type="epic") == [],
              str(hold(semantic, A_BODY, item_type="epic")))
        with open(body_file, "w", encoding="utf-8") as handle:
            handle.write(A_BODY)
        check("`check --type` holds the body to that type's template, exiting 1",
              main(["check", "--skills-root", os.path.join(tmp, "semantic"),
                    "--body-file", body_file, "--type", "bug"]) == 1)

        print()
        print("a template set the configuration states no file for, or cannot decode")
        untyped = os.path.join(tmp, "untyped")
        _a_project(untyped)
        untyped_path = os.path.join(untyped, config.CONFIG_PATH)
        with open(untyped_path, encoding="utf-8") as handle:
            untyped_data = config.as_block(config._load_yaml(handle.read(), untyped_path))
        _child(_child(untyped_data, "work_item"), "template").pop("by_type", None)
        _write(untyped_path, config._dump_yaml(untyped_data, allow_unicode=True))
        check("with no `by_type`, a body carrying only an outcome owes the acceptance "
              "condition",
              [each["section"] for each in hold(config.load(untyped),
                                                "### Outcome\n\nIt works.\n")]
              == ["acceptance"], str(hold(config.load(untyped), "### Outcome\n\nIt works.\n")))
        undecodable = os.path.join(tmp, "undecodable")
        _a_project(undecodable)
        with open(os.path.join(undecodable, ".claude", "templates", "feature.md"),
                  "wb") as raw:
            raw.write(b"\xff\xfe### Outcome\n")
        check("a template file that is not UTF-8 exits 2, not a body that does not hold",
              main(["check", "--skills-root", undecodable, "--body-file", body_file]) == 2)

        print()
        print("the adopter shape the defect was measured on, planted")
        adopter = _a_project(os.path.join(tmp, "adopter"), [
            {"name": "desired", "heading": "Желаемое поведение", "fills": "x",
             "source": "request", "required": False},
            {"name": "actual", "heading": "Фактическое поведение", "fills": "x",
             "source": "request", "required": False},
        ], template_files={
            "bug.md": "### Шаги воспроизведения\n### Ожидаемое поведение\n"
                      "### Фактическое поведение\n### Критерии приёмки\n",
            "feature.md": "### Критерии приёмки\n",
        }, sections={"outcome": "Ожидаемое поведение", "acceptance": "Критерии приёмки",
                     "reproduction": "Шаги воспроизведения"})
        improvement = ("### Желаемое поведение\n\nВидно.\n\n### Фактическое поведение\n\n"
                       "Не видно.\n\n### Критерии приёмки\n\n")
        check("an Improvement body with an empty acceptance section is refused",
              [each["heading"] for each in hold(adopter, improvement)]
              == ["Критерии приёмки"], str(hold(adopter, improvement)))
        check("a body with no template section at all is refused",
              any("no section of any template" in each["problem"]
                  for each in hold(adopter, "### Фактическое поведение\n\nНе видно.\n")))
        bug = ("### Шаги воспроизведения\n\n\n### Ожидаемое поведение\n\nВидно.\n\n"
               "### Фактическое поведение\n\nНе видно.\n\n### Критерии приёмки\n\n- Видно.\n")
        check("an empty reproduction on a Bug body is refused",
              [each["heading"] for each in hold(adopter, bug)] == ["Шаги воспроизведения"],
              str(hold(adopter, bug)))

        print()
        print("§ 3's append mode, composed and held")
        appending = _a_project(os.path.join(tmp, "a"), addendum="Addendum of {date}")
        check("a project stating nothing rewrites, the reader's default",
              duplicate_mode(config.load(bare)) == "rewrite",
              duplicate_mode(config.load(bare)))
        check("a project stating append reads as append", duplicate_mode(appending) == APPEND)
        material = "#### User story\n\nAs a requester I see the new case.\n"
        composed = compose(appending, A_BODY, material, "2026-11-27")
        check("the composed body opens with the existing body byte for byte",
              composed.startswith(A_BODY), composed)
        check("the dated section sits at the level of the body's first heading",
              "\n### Addendum of 2026-11-27\n" in composed, composed)
        check("the composed body holds", hold_appended(appending, A_BODY, composed) == [],
              str(hold_appended(appending, A_BODY, composed)))
        unterminated = "Accepted text with no heading and no newline"
        joined = compose(appending, unterminated, material, "2026-11-27")
        check("a body with no heading and no final newline gains a `##` section after a gap",
              joined == unterminated + "\n\n## Addendum of 2026-11-27\n\n" + material.strip()
              + "\n" and hold_appended(appending, unterminated, joined) == [], repr(joined))
        check("the heading is matched in another case and at another level",
              hold_appended(appending, A_BODY, A_BODY + "\n# ADDENDUM  of 2026-11-27\n\nNew.\n")
              == [])

        print()
        print("planted violations of the append mode, each refused")
        edited = composed.replace("Something is possible.", "Something else is possible.")
        check("an existing body changed by one word is refused",
              any("not the existing body exactly" in p
                  for p in hold_appended(appending, A_BODY, edited)),
              str(hold_appended(appending, A_BODY, edited)))
        trimmed = A_BODY + "  \n" + composed[len(A_BODY):]
        check("whitespace added to the end of the existing body is refused too",
              any("not the existing body exactly" in p
                  for p in hold_appended(appending, A_BODY + "\n", trimmed)),
              str(hold_appended(appending, A_BODY + "\n", trimmed)))
        check("an existing body with nothing added is refused",
              hold_appended(appending, A_BODY, A_BODY + "\n\n")
              == ["nothing follows the existing body, so no dated section was added"])
        undated = A_BODY + "\n### Addendum\n\nNew.\n"
        check("a section under the wording with no date is refused",
              any("not the project's dated heading" in p
                  for p in hold_appended(appending, A_BODY, undated)),
              str(hold_appended(appending, A_BODY, undated)))
        reworded = A_BODY + "\n### Update 2026-11-27\n\nNew.\n"
        check("a dated section under another wording is refused",
              any("not the project's dated heading" in p
                  for p in hold_appended(appending, A_BODY, reworded)),
              str(hold_appended(appending, A_BODY, reworded)))
        twice = composed + "\n### Addendum of 2026-11-28\n\nMore.\n"
        check("two dated sections from one filing are refused",
              any("2 dated sections" in p for p in hold_appended(appending, A_BODY, twice)),
              str(hold_appended(appending, A_BODY, twice)))
        hollow = A_BODY + "\n### Addendum of 2026-11-27\n\n---\n"
        check("a dated section with nothing under it is refused",
              any("nothing under it" in p for p in hold_appended(appending, A_BODY, hollow)),
              str(hold_appended(appending, A_BODY, hollow)))
        impossible = A_BODY + "\n### Addendum of 2026-13-45\n\nNew.\n"
        check("a heading whose date is no calendar date is refused",
              any("not a calendar date" in p
                  for p in hold_appended(appending, A_BODY, impossible)),
              str(hold_appended(appending, A_BODY, impossible)))
        loose = A_BODY + "\nA paragraph first.\n\n### Addendum of 2026-11-27\n\nNew.\n"
        check("material written before the dated heading is refused",
              any("opens with 'A paragraph first.'" in p
                  for p in hold_appended(appending, A_BODY, loose)),
              str(hold_appended(appending, A_BODY, loose)))

        print()
        print("the append mode at the command line")
        before_file = os.path.join(tmp, "before.md")
        material_file = os.path.join(tmp, "material.md")
        after_file = os.path.join(tmp, "after.md")
        for path, text in ((before_file, A_BODY), (material_file, material),
                           (after_file, composed)):
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)
        root_a = os.path.join(tmp, "a")
        check("a composed body that holds exits 0",
              main(["appended", "--skills-root", root_a, "--before", before_file,
                    "--after", after_file]) == 0)
        with open(after_file, "w", encoding="utf-8") as handle:
            handle.write(edited)
        check("an edited existing body exits 1",
              main(["appended", "--skills-root", root_a, "--before", before_file,
                    "--after", after_file]) == 1)
        check("a date that is no calendar date exits 2 and composes nothing",
              main(["addendum", "--skills-root", root_a, "--before", before_file,
                    "--material", material_file, "--date", "2026-02-30"]) == 2)
        check("a compact date some interpreters read as ISO exits 2 too",
              main(["addendum", "--skills-root", root_a, "--before", before_file,
                    "--material", material_file, "--date", "20261127"]) == 2)
        check("a rewriting project exits 3 for either command",
              main(["addendum", "--skills-root", bare, "--before", before_file,
                    "--material", material_file]) == NOTHING_DECLARED
              and main(["appended", "--skills-root", bare, "--before", before_file,
                        "--after", after_file]) == NOTHING_DECLARED)
        print()
        print("who the governed sections are written for (§ 8)")
        reader: config.Block = {"register": "business", "audience": "whoever ordered the work"}
        held = _a_project(os.path.join(tmp, "audience"), [A_PLAN],
                          triple={**reader, "exempt": ["plan"]})

        def carried(project: config.Config, body: str) -> list[tuple[str, str]]:
            return [(each["section"], each["carries"])
                    for each in register_findings(project, body)]

        check("a body whose governed sections are plain words, its plan exempt, has no finding",
              carried(held, A_BODY) == [], str(register_findings(held, A_BODY)))
        check("a subsection of the exempt plan is exempt with it",
              carried(held, A_BODY.replace("2. Then", "#### Detail\n\n2. Then")) == [])
        span = A_BODY.replace("Something is possible.", "Something calls `hold`.")
        check("a span in backticks in a governed section is a finding",
              carried(held, span) == [("Outcome", "a span in backticks")],
              str(register_findings(held, span)))
        path = A_BODY.replace("Something is possible.", "Edit lib/reader.py to do it.")
        check("a bare path in a governed section is a finding",
              carried(held, path) == [("Outcome", "a path")], str(register_findings(held, path)))
        for label, words, what in (
            ("a name joined by underscores", "Set the work_item key.",
             "an identifier: a name joined by underscores"),
            ("a name with a capital inside a lowercase word", "Call readBlockers first.",
             "an identifier: a name with a capital inside a lowercase word"),
            ("a name followed by ()", "Then run hold() on it.",
             "an identifier: a name followed by ()"),
        ):
            planted = A_BODY.replace("- It holds.", f"- {words}")
            check(f"{label} in a governed section is a finding",
                  carried(held, planted) == [("Acceptance check", what)],
                  str(register_findings(held, planted)))
        fence = A_BODY.replace("Something is possible.",
                               "Something is possible.\n\n```sh\nrun it\nand this\n```")
        check("a fenced block in a governed section is one finding, at its opening line",
              carried(held, fence) == [("Outcome", "a fenced block")],
              str(register_findings(held, fence)))
        nested_fence = A_BODY.replace(
            "Something is possible.",
            "Something is possible.\n\n```text\nfirst\n~~~\nsecond\n```\n\n"
            "```sh\nagain\n```")
        check("a fence closes only on its own marker, and two blocks are two findings",
              [(each["line"], each["carries"]) for each in register_findings(held, nested_fence)]
              == [(5, "a fenced block"), (11, "a fenced block")],
              str(register_findings(held, nested_fence)))
        subsection = A_BODY.replace("Something is possible.",
                                    "Something is possible.\n\n#### Why\n\nSee `x`.")
        check("a subsection of a governed section is governed",
              carried(held, subsection) == [("Why", "a span in backticks")],
              str(register_findings(held, subsection)))
        linked = A_BODY.replace("Something is possible.",
                                "See https://example.com/a/b.py and [the page](docs/a.md).")
        check("a URL and a link's target are not read as a path",
              carried(held, linked) == [], str(register_findings(held, linked)))
        prose = A_BODY.replace("Something is possible.", "Open and/or close it, e.g. now.")
        check("a slash between words and an abbreviation are not findings",
              carried(held, prose) == [], str(register_findings(held, prose)))
        preamble = "Read `x` first.\n\n" + A_BODY
        check("text before the first heading is governed",
              carried(held, preamble) == [("(before the first heading)", "a span in backticks")],
              str(register_findings(held, preamble)))
        governs_all = _a_project(os.path.join(tmp, "audience-all"), [A_PLAN], triple=reader)
        check("with nothing exempt, the plan's own citations are findings",
              {what for _s, what in carried(governs_all, A_BODY)} == {"a span in backticks"}
              and {s for s, _w in carried(governs_all, A_BODY)} == {"Implementation plan"},
              str(register_findings(governs_all, A_BODY)))

        print()
        print("the register command line")
        held_root = os.path.join(tmp, "audience")
        with open(body_file, "w", encoding="utf-8") as handle:
            handle.write(A_BODY)
        check("a body with no finding exits 0",
              main(["register", "--skills-root", held_root, "--body-file", body_file]) == 0)
        with open(body_file, "w", encoding="utf-8") as handle:
            handle.write(span)
        check("a body with a finding exits 1",
              main(["register", "--skills-root", held_root, "--body-file", body_file]) == 1)
        check("a body that cannot be read exits 2",
              main(["register", "--skills-root", held_root, "--body-file",
                    os.path.join(tmp, "absent.md")]) == 2)
        check("a project stating no item audience exits 3, reading nothing",
              main(["register", "--skills-root", bare, "--body-file", body_file])
              == NO_AUDIENCE)
        check("and its triple reads as absent", audience(config.load(bare)) is None)

    print()
    print("this project's own declaration, read rather than assumed")
    live = config.load(config.REPO_ROOT)
    check("the live configuration loads and its declared list is a list",
          isinstance(declared(live), list))

    print()
    check(
        "this run executed assertions rather than reporting a green nothing",
        ran > 1,
        "a suite that executes no case and exits zero is the degradation every "
        "check here is written against",
    )
    print()
    if failures:
        print(f"{len(failures)} check(s) failed:")
        for label in failures:
            print(f"  - {label}")
        return 1
    print(f"every check passed ({ran} assertions).")
    return 0


# --- the command line ------------------------------------------------------


def _dump(report: dict[str, object]) -> str:
    """A report as the JSON every command here prints."""
    return json.dumps(report, indent=2, ensure_ascii=False)


def _read(path: str) -> str | None:
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            return handle.read()
    except OSError as exc:
        print(f"{path} could not be read: {exc}", file=sys.stderr)
        return None


def _append_command(configuration: config.Config, args: _Arguments) -> int:
    """`addendum` and `appended`: § 3's append mode at a command line."""
    mode = duplicate_mode(configuration)
    if mode != APPEND:
        print(_dump({
            "mode": mode, "holds": None, "problems": [],
            "report": [f"This project states `tracker.duplicate: {mode}`, so a confirmed "
                       "duplicate is rewritten and gains no dated section to compose or "
                       "hold (§ 3)."],
        }))
        return NOTHING_DECLARED
    before = _read(args.before)
    if before is None:
        return 2
    if args.what == "addendum":
        material = _read(args.material)
        if material is None:
            return 2
        date = args.date or datetime.date.today().isoformat()
        # ⛔ The shape first: from 3.11 `fromisoformat` also takes `20261127`,
        # which would write a heading `appended` refuses.
        try:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
                raise ValueError(date)
            datetime.date.fromisoformat(date)
        except ValueError:
            print(f"--date {date!r} is not a YYYY-MM-DD calendar date", file=sys.stderr)
            return 2
        if not material.strip():
            print("the material is empty, and a dated section with nothing under it reads "
                  "as material added (§ 3)", file=sys.stderr)
            return 1
        sys.stdout.write(compose(configuration, before, material, date))
        return 0
    after = _read(args.after)
    if after is None:
        return 2
    problems = hold_appended(configuration, before, after)
    print(_dump({"mode": mode, "holds": not problems, "problems": problems}))
    return 1 if problems else 0


def _register(configuration: config.Config, body_file: str) -> int:
    triple = audience(configuration)
    if triple is None:
        print(_dump({
            "audience": None, "findings": [],
            "report": ["No item audience is configured (`language.artifacts.work_item` is "
                       "absent), so no section is held to a reader and the item is filed "
                       "as it was before the key existed (§ 8)."],
        }))
        return NO_AUDIENCE
    try:
        with open(body_file, encoding="utf-8") as handle:
            body = handle.read()
    except OSError as exc:
        print(f"the body could not be read: {exc}", file=sys.stderr)
        return 2
    findings = register_findings(configuration, body)
    print(_dump({
        "audience": {key: triple.get(key) for key in ("register", "audience")},
        "exempt": config.as_list(triple.get("exempt")),
        "findings": findings,
        "report": ["⚠️ A finding is for the filing role to judge, not a refusal: a product "
                   "name can read as an identifier, and a detail written in plain words "
                   "reads as nothing (§ 8)."],
    }))
    return 1 if findings else 0


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument."""

    skills_root: str
    self_test: bool
    what: str | None
    body_file: str
    code_root: str | None
    item_type: str | None
    before: str
    material: str
    date: str | None
    after: str


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Hold a work item's body to its template's semantic sections and the "
                    "sections this project declares.",
    )
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="what")
    reading = sub.add_parser("check", help="hold a body to its template's semantic sections "
                                           "and the declared ones")
    reading.add_argument("--skills-root", default=".")
    reading.add_argument("--body-file", required=True)
    reading.add_argument("--code-root", default=None,
                         help="where a code-sourced section's files must exist")
    reading.add_argument("--type", dest="item_type", default=None,
                         help="the item's type, whose `by_type` template decides what "
                              "the body owes")
    composing = sub.add_parser("addendum", help="a duplicate's body with its dated section")
    composing.add_argument("--skills-root", default=".")
    composing.add_argument("--before", required=True, help="the existing body, as read")
    composing.add_argument("--material", required=True, help="the new material")
    composing.add_argument("--date", default=None, help="YYYY-MM-DD; today where omitted")
    holding = sub.add_parser("appended", help="hold a duplicate's body to the existing one")
    holding.add_argument("--skills-root", default=".")
    holding.add_argument("--before", required=True, help="the existing body, as read")
    holding.add_argument("--after", required=True, help="the body about to be written")
    register = sub.add_parser("register", help="read the governed sections for code, "
                                               "a path or an identifier (§ 8)")
    register.add_argument("--skills-root", default=".")
    register.add_argument("--body-file", required=True)

    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        return self_test()

    try:
        configuration = config.load(args.skills_root)
    except (config.ConfigError, OSError) as exc:
        print(exc, file=sys.stderr)
        return 2

    if args.what == "register":
        return _register(configuration, args.body_file)
    if args.what in ("addendum", "appended"):
        return _append_command(configuration, args)

    entries = declared(configuration)
    if args.what != "check":
        print(_dump({"declared": entries}))
        return 0 if entries else NOTHING_DECLARED

    if not entries and not semantic_headings(configuration):
        print(_dump({
            "holds": None, "problems": [],
            "report": ["This project carries no template file and declares no section "
                       "beyond the procedure's, so a body is held to nothing here and "
                       "files as it did before either key existed (§ 4.4)."],
        }))
        return NOTHING_DECLARED
    try:
        with open(args.body_file, encoding="utf-8") as handle:
            body = handle.read()
    except OSError as exc:
        print(f"the body could not be read: {exc}", file=sys.stderr)
        return 2
    try:
        problems = hold(configuration, body, args.code_root, args.item_type)
    except TemplateUnread as exc:
        print(exc, file=sys.stderr)
        return 2
    print(_dump({"holds": not problems, "problems": problems}))
    return 1 if problems else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, main))
