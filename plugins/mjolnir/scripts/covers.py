#!/usr/bin/env python3
"""Hold what a blocked item needs against what its blocker covers, before either is acted on.

The rule is `plugins/mjolnir/config/schema/06-s3-tracker-port.md`, in its section on what a blocked
item needs, and it is not restated here.

Usage:
    covers.py form                    the two files a role writes, and the answers a row takes
    covers.py owed --request F --title T [--body-file F] [--blocks N]... [--blocked-by N]...
                   [--heading N=TEXT]...
                                      what a filing has to answer: the criteria of each blocked item,
                                      each exclusion in the body and each mirrored part in the request
    covers.py check --file F [--blocks N]... [--blocked-by N]...
                                      hold a reading to the items as they stand, and print its table
                                      or the questions to put
    covers.py relies --file F         hold what an item is done through against the code
    covers.py --self-test

Exit status: 0 owed, or the reading holds; 1 the reading is refused; 2 a file, the configuration or
an argument could not be read; 3 nothing is owed; 5 something is open, and a person is asked first.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import built  # noqa: E402
import config  # noqa: E402
import found_work  # noqa: E402
import holder  # noqa: E402
import item_sections  # noqa: E402
import port  # noqa: E402

HOLDS, REFUSED, UNREADABLE, NOTHING, OPEN = 0, 1, 2, 3, 5
CITATION = ("schema § 3 → What a blocked item needs, read before its blocker is related and before "
            "it starts")
FLAG = "--covers"
DRAFT = "draft"

DELIVERS, EXISTS, LEFT_OUT = "delivers", "exists", "left_out"
OWN_WORK, OTHER_ITEM, GAP = "own_work", "other_item", "gap"
ANSWERS: dict[str, str] = {
    DELIVERS: "`words`: the blocker's own words that deliver it",
    EXISTS: "`cite`: {path | commit | change: value}, where it is already",
    LEFT_OUT: "`said`: the words of the request, or that the person typed, leaving it out",
    OWN_WORK: "`why` it is the blocked item's own work",
    OTHER_ITEM: "`item` that covers it, and `words` of that item that do",
    GAP: "nothing: the person is asked, and their pick to leave it out closes it",
}
RELIES: dict[str, str] = {
    "found": "{path | commit | change: value}",
    "missing": "what was read and did not hold it",
    "unestablished": "why it could not be told",
    "built_here": "the criterion of the same item that builds it",
}

ALONE = ("A run with no person to ask files nothing, writes no relation, changes no item and picks "
         "no option itself.")
NOBODYS = "not covered, and nobody has said it may be left out"


class Unreadable(Exception):
    pass


class Refusal(Exception):
    pass


def _block(value: object) -> dict[str, object]:
    if isinstance(value, dict):
        pairs: dict[str, object] = value
        return pairs
    return {}


def _items(value: object) -> list[object]:
    if isinstance(value, list):
        listed: list[object] = value
        return listed
    return []


def _text(value: object) -> str:
    if isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    return value.strip() if isinstance(value, str) else ""


_MARKS = re.compile(r"[*_`~]+")


def folded(text: str) -> str:
    return " ".join(_MARKS.sub("", text).split()).casefold()


LEAST = 8


def stands(words: str, text: str) -> bool:
    wanted = folded(words)
    return len(wanted) >= LEAST and wanted in folded(text)


def _cut(text: str, most: int = 300) -> str:
    one_line = " ".join(text.split())
    return one_line if len(one_line) <= most else one_line[:most - 1] + "…"


_EXCLUDING_HEADING = re.compile(
    r"^\W*(?:out[ -]of[ -]scope|not in scope|non[- ]goals?|exclusions?|excluded|not included|"
    r"not covered|left out|what (?:this|it)\b.*\b(?:not|leaves out)\b.*)\W*$", re.IGNORECASE)
_EXCLUDING = re.compile(
    r"\b(?:out[ -]of[ -]scope|not (?:in|within) (?:the )?scope|outside (?:the|this|its) (?:scope|item)|"
    r"non-goals?|(?:is|are|be|stays?|remains?) (?:excluded|left out|not (?:included|covered|built))"
    r"(?=\W*$|\s+(?:here|from this|of this|of it|in this|by this)\b)|"
    r"not part of (?:this|the) (?:item|issue|change|work|ticket|card|task)|"
    r"(?:this|the) (?:item|issue|change|work|ticket|card|task) (?:does|do|will) not (?:cover|include|"
    r"touch|build|add|deliver)|(?:this|the) (?:item|issue|ticket|card|task) (?:excludes|leaves out)|"
    r"left (?:to|for) (?:another|a separate|a later|a follow[- ]?up|item|issue|#)|"
    r"(?:handled|covered|done|filed|tracked) (?:separately|later|elsewhere))",
    re.IGNORECASE)
_MIRRORING = re.compile(
    r"\b(?:mirror(?:s|ed|ing)?|parity with|(?:same|identical|equivalent) (?:as|to) the|"
    r"just like the|(?:copy|clone|counterpart) of the|works? like the)\b", re.IGNORECASE)
_SENTENCE = re.compile(r"[^.!?]+(?:[.!?](?!\s|$)[^.!?]*)*[.!?]*")
_NAMED_ITEM = re.compile(r"(?<![\w/&#])#(\d+)\b|\b([A-Z][A-Z0-9]+-\d+)\b|"
                         r"\b(?i:items?|issues?|tickets?|cards?|tasks?) (\d+)\b")
_ACCEPTING = re.compile(r"\b(?:accept\w*|criteri\w+|definition of done)\b", re.IGNORECASE)


def _prose(body: str) -> list[str]:
    lines: list[str] = []
    fenced = ""
    for line in body.splitlines():
        fence = item_sections.FENCE.match(line)
        if fence:
            marker = str(fence.group(1))[0]
            fenced = "" if fenced == marker else (fenced or marker)
            lines.append("")
        else:
            lines.append("" if fenced else line)
    return lines


@dataclass
class _Part:
    text: str
    kind: str
    depth: int


_TITLED, _ENTRY, _TEXT = "heading", "entry", "text"


def _parts(body: str) -> list[_Part]:
    found: list[_Part] = []
    apart = True
    for line in _prose(body):
        heading, entry = item_sections.HEADING.match(line), item_sections.ENTRY.match(line)
        indent = len(line) - len(line.lstrip())
        if heading:
            found.append(_Part(str(heading.group(2)).strip(), _TITLED, len(str(heading.group(1)))))
        elif entry:
            found.append(_Part(str(entry["text"]), _ENTRY, indent))
        elif not item_sections.NOISE.match(line):
            if apart or not found:
                found.append(_Part(line.strip(), _TEXT, indent))
            else:
                found[-1].text += " " + line.strip()
        apart = bool(heading) or bool(item_sections.NOISE.match(line))
    return [one for part in found for one in _introducing(part)]


def _split(text: str) -> list[str]:
    return [one.group(0).strip() for one in _SENTENCE.finditer(text) if one.group(0).strip()]


def _introducing(part: _Part) -> list[_Part]:
    said = _split(part.text)
    if part.kind != _TEXT or len(said) < 2 or not said[-1].rstrip("*_ ").endswith(":"):
        return [part]
    return [_Part(" ".join(said[:-1]), _TEXT, part.depth), _Part(said[-1], _TEXT, part.depth)]


def _sentences(text: str) -> list[str]:
    return [one for part in _parts(text) if part.kind != _TITLED for one in _split(part.text)]


_NOTHING_THERE = re.compile(r"^\W*(?:none|nothing|n/?a)?\W*$", re.IGNORECASE)
_BOLD = re.compile(r"^(\*\*|__)(?!\s)[^*_]+\1$")


class _Leaving:
    def __init__(self) -> None:
        self.under = 0
        self.titled = self.listing = self.awaiting = False
        self.above = -1

    def _closed(self) -> None:
        self.titled = self.listing = self.awaiting = False
        self.above = -1

    def opens(self, part: _Part) -> bool:
        bare = part.text.strip("*_ ")
        titled = bool(_EXCLUDING_HEADING.match(bare)) and bare[-1:] not in (".", "!", "?")
        if part.kind == _TITLED:
            if not self.under or part.depth <= self.under:
                self.under = part.depth if titled else 0
            self._closed()
            return True
        colon = bare.endswith(":")
        if colon and (titled or _EXCLUDING.search(bare)) or titled and part.kind == _ENTRY:
            self._closed()
            self.awaiting = True
            self.above = part.depth if part.kind == _ENTRY else -1
            return True
        if titled:
            self._closed()
            self.titled = True
            return True
        if self.titled and _BOLD.match(part.text):
            self._closed()
        if colon and part.kind == _TEXT:
            within = bool(self.under or self.titled or self.awaiting)
            if not within:
                self._closed()
            return within
        return False

    def holds(self, part: _Part) -> bool:
        if self.under or self.titled:
            return True
        if part.kind == _ENTRY and (self.awaiting or self.listing) and part.depth > self.above:
            self.listing, self.awaiting = True, False
            return True
        held = self.awaiting and part.kind == _TEXT
        self._closed()
        return held


def _divided(body: str) -> tuple[list[str], list[str]]:
    left: dict[str, str] = {}
    kept: list[str] = []
    leaving = _Leaving()
    for part in _parts(body):
        if leaving.opens(part):
            continue
        whole = leaving.holds(part)
        for one in [part.text] if whole else _split(part.text):
            if not whole and not _EXCLUDING.search(one):
                kept.append(one)
            elif not _NOTHING_THERE.match(one):
                left.setdefault(folded(one), one)
    return list(left.values()), kept


def exclusions(body: str) -> list[str]:
    return _divided(body)[0]


def mirrored(request: str) -> list[str]:
    return [one for one in _sentences(request) if _MIRRORING.search(one)]


def _delivering(body: str) -> str:
    return " ".join(_divided(body)[1])


_LEAVING_OUT = re.compile(
    r"\b(?:not|no|never|without|skip\w*|except|excluding|exclude\w*|leav\w+|left|later|omit\w*|"
    r"drop\w*|ignor\w+|separate\w*|out of scope|only|just|instead|\w+n['’]t|dont|wont)\b",
    re.IGNORECASE)


@dataclass(frozen=True)
class Item:
    name: str
    title: str
    body: str
    criteria: list[str]
    unread: str = ""
    readable: bool = True
    beside: list[str] = field(default_factory=list)

    @property
    def shown(self) -> str:
        if self.name == DRAFT:
            return f'the item being filed, "{_cut(self.title, 200)}"'
        titled = f' "{_cut(self.title, 200)}"' if self.title else ", title unread"
        return f"item {self.name}{titled}"


def _heading_of(configuration: config.Config, body: str, named: str) -> tuple[list[str], str]:
    carried = item_sections.sections_of(body)
    mapped = item_sections.semantic_headings(configuration).get("acceptance", "")
    own = [mapped.casefold()] if mapped.casefold() in carried and mapped else [
        one for one in carried if _ACCEPTING.search(one)]
    if named and named.strip().casefold() not in carried:
        raise Refusal(f"the heading {named!r} is no heading the item carries: "
                      f"{', '.join(carried) or 'it carries none'}")
    if own:
        if named and named.strip().casefold() not in own:
            raise Refusal(f"the heading {named!r} is named, and the item states its criteria under "
                          f"{', '.join(repr(one) for one in own)}")
        return own, ""
    if named:
        return [named], ""
    return [], ("no heading of it is known to state criteria; it carries: "
                f"{', '.join(repr(one) for one in carried)}" if carried else "it carries no heading")


def _listed(configuration: config.Config, name: str, title: str, body: str, heading: str) -> Item:
    headings, why = _heading_of(configuration, body, heading)
    criteria: dict[str, str] = {}
    beside: dict[str, str] = {}
    for one in headings:
        for entry in item_sections.criteria_under(body, one) or []:
            criteria.setdefault(folded(entry), entry)
        for text in item_sections.beside_the_list(body, one):
            beside.setdefault(folded(text), text)
    if headings and not criteria:
        why = f"it states no criteria under {', '.join(repr(one) for one in headings)}"
    return Item(name, title, body, list(criteria.values()), why, beside=list(beside.values()))


class Tracker:
    def __init__(self, configuration: config.Config, answering: port.Port,
                 skills_root: str = ".") -> None:
        self.configuration = configuration
        self.answering = answering
        self.skills_root = skills_root
        self._read: dict[str, tuple[str, str, str]] = {}

    def identifier(self, name: str) -> str:
        import claim  # noqa: PLC0415

        bare = name.strip().removeprefix("#")
        try:
            return str(claim.tracker_identifier(bare, skills_root=self.skills_root))
        except claim.ClaimError as error:
            raise Unreadable(str(error)) from error

    def _fetched(self, name: str) -> tuple[str, str, str]:
        if name not in self._read:
            try:
                outcome = self.answering.invoke("read_item", name)
            except config.ConfigError as error:
                raise Unreadable(str(error)) from error
            if outcome.performed:
                result = _block(outcome.result)
                body = result.get("body")
                self._read[name] = (_text(result.get("title")), str(body or ""), "")
            elif outcome.failed:
                self._read[name] = ("", "", f"reading it failed: {outcome.detail}")
            else:
                self._read[name] = ("", "", f"this tracker reads no item: {outcome.detail}")
        return self._read[name]

    def item(self, name: str, heading: str = "") -> Item:
        title, body, why = self._fetched(name)
        if why:
            return Item(name, "", "", [], why, readable=False)
        return _listed(self.configuration, name, title, body, heading)

    def under_way(self, name: str) -> str:
        import claim  # noqa: PLC0415

        try:
            root = self.configuration.code_root
            held = claim.status_for_item(root, name).contending()
        except (claim.ClaimError, config.ConfigError, OSError, TypeError) as error:
            return f"whether work on it is under way could not be read ({_cut(str(error), 120)})"
        branches = ", ".join(f"`{branch}`" for branch, _ in held)
        return f"work on it is already under way, on {branches}" if branches else ""


COVER, LEAVE, OTHER = "Cover it", "Leave it out", "Another item covers it"
GO_LEAVE, GO_TAKE = "Leave the item", "Take it as it stands"
PICKS = {one: one for one in (COVER, LEAVE, OTHER, GO_LEAVE, GO_TAKE)}
CLOSES = {COVER: (DELIVERS, LEFT_OUT), OTHER: (OTHER_ITEM, DELIVERS, LEFT_OUT)}
HEADER, GO_HEADER = "Covers", "Missing: go?"
_REFERENCE = re.compile(r"\nReading: (?P<key>[0-9a-f]{12})-(?P<seal>[0-9a-f]{12})\n\n[^\n]+\Z")


def _digest(*parts: str) -> str:
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()[:12]


def _sealed(question: Mapping[str, object], text: str) -> str:
    offered = [_block(one) for one in _items(question.get("options"))]
    return _digest(text, str(question.get("header")), str(question.get("multiSelect") or False),
                   *(f"{one.get('label')}\x1e{one.get('description')}" for one in offered))


def composed(key: str, header: str, facts: str, ask: str,
             options: Sequence[tuple[str, str]]) -> dict[str, object]:
    offered: list[object] = [{"label": label, "description": said} for label, said in options]
    one: dict[str, object] = {"header": header, "options": offered, "multiSelect": False}
    blank = f"{facts}\nReading: {key}-{'0' * 12}\n\n{ask}"
    one["question"] = blank.replace("0" * 12, _sealed(one, blank))
    return {"questions": [one]}


def read_question(tool_input: Mapping[str, object]) -> str | None:
    listed = _items(tool_input.get("questions"))
    one = _block(listed[0]) if len(listed) == 1 else {}
    text = one.get("question")
    found = _REFERENCE.search(text) if isinstance(text, str) else None
    if found is None or not isinstance(text, str):
        return None
    seal = str(found["seal"])
    blank = text[:found.start("seal")] + "0" * 12 + text[found.end("seal"):]
    return str(found["key"]) if seal == _sealed(one, blank) else None


def _own_words(record: Mapping[str, object], asked: str) -> list[str]:
    result = _block(record.get("toolUseResult"))
    noted = _block(_block(result.get("annotations")).get(asked))
    return [one for one in (_text(_block(result.get("answers")).get(asked)),
                            _text(result.get("response")), _text(noted.get("notes")))
            if one and one not in PICKS]


@dataclass
class Ruled:
    refused: list[str] = field(default_factory=list)
    rows: list[dict[str, object]] = field(default_factory=list)
    unread: list[dict[str, object]] = field(default_factory=list)
    open: list[dict[str, object]] = field(default_factory=list)
    beside: list[dict[str, object]] = field(default_factory=list)

    @property
    def code(self) -> int:
        return REFUSED if self.refused else OPEN if self.open else HOLDS

    def report(self) -> dict[str, object]:
        said: dict[str, object] = {"holds": self.code == HOLDS, "refused": self.refused,
                                   "open": self.open, "unread": self.unread, "rows": self.rows,
                                   "table": table(self.rows, self.unread, self.beside)}
        if self.open:
            said["alone"] = ALONE
            said["next"] = ("Put each `question` exactly as printed, one to a call, then run this "
                            f"command again: the answer is read from the session's record "
                            f"({CITATION}).")
        return said


def _cell(value: object) -> str:
    return " ".join(str(value).split()).replace("|", "\\|")


def table(rows: Iterable[Mapping[str, object]], unread: Iterable[Mapping[str, object]],
          beside: Iterable[Mapping[str, object]]) -> str:
    lines = ["| for | what is needed | answer | shown by |", "|---|---|---|---|"]
    lines += [f"| {_cell(one['for'])} | {_cell(one['needs'])} | {_cell(one['answer'])} | "
              f"{_cell(one['by'])} |" for one in rows]
    lines += [f"| {_cell(one['for'])} | its criteria | unread, so not known to be covered | "
              f"{_cell(one['why'])} |" for one in unread]
    lines += [f"| {_cell(one['for'])} | {_cell(one['needs'])} | not read as a criterion | "
              "it stands beside the item's list |" for one in beside]
    return "\n".join(lines) if len(lines) > 2 else ""


class Reading:
    def __init__(self, tracker: Tracker, document: Mapping[str, object], base: Path, root: str,
                 records: list[dict[str, object]] | None) -> None:
        self.tracker = tracker
        self.document = document
        self.root = root
        self.title = _text(document.get("title"))
        self.request = self._file(base, "request")
        self.body = self._file(base, DRAFT)
        self.records = records or []
        self.typed = [(one.at, one.text) for one in found_work.typed_prompts(self.records)]
        self.picks: dict[str, str] = {}
        self.picked_at: dict[str, int] = {}
        for key, kind, at, asked in found_work.results(self.records, read_question, PICKS):
            self.picks[key], self.picked_at[key] = kind, at
            if kind == found_work.OWN_WORDS:
                self.typed += [(at, one) for one in _own_words(self.records[at], asked)]
        self.pairs = [_block(one) for one in _items(document.get("pairs"))]
        self.ruled = Ruled()

    def _file(self, base: Path, key: str) -> str:
        named = _text(self.document.get(key))
        if not named:
            return ""
        try:
            return (base / named).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            raise Unreadable(f"the reading's `{key}` could not be read: {error}") from error

    def _side(self, name: str, heading: str = "") -> Item:
        if name != DRAFT:
            return self.tracker.item(self.tracker.identifier(name), heading)
        if not self.title or not self.body.strip():
            raise Refusal("an entry names `draft`, and the reading states no `title` or no `draft` "
                          "file with text in it")
        return _listed(self.tracker.configuration, DRAFT, self.title, self.body, heading)

    def unsaid(self, words: str, key: str) -> str:
        pick = self.picks.get(key, "")
        since = self.picked_at[key] if pick in CLOSES else -1
        held = [text for at, text in self.typed if at > since]
        if not any(stands(words, one) for one in (held if pick in CLOSES else [self.request, *held])):
            return (f'the person picked "{pick}", and its `said` is nothing they typed since'
                    if pick in CLOSES else
                    "its `said` stands neither in the request nor in anything the person typed")
        return "" if _LEAVING_OUT.search(words) else "its `said` says nothing about leaving it out"

    def _key(self, whose: str, needs: str, blocker: Item) -> str:
        named = blocker.title if blocker.name == DRAFT else blocker.name
        return _digest(whose, folded(named), folded(needs))

    def _cited(self, value: object) -> str:
        cite = _block(value)
        if len(cite) != 1 or next(iter(cite)) not in built.CITE_CHECKS:
            raise Refusal("its `cite` is one of `path`, `commit` or `change`, with its value")
        kind, named = next(iter(cite.items()))
        try:
            return built.CITE_CHECKS[kind](self.root, config.as_value(named))
        except built.FindingError as error:
            raise Refusal(str(error)) from error

    def _shown_by(self, row: Mapping[str, object], blocked: Item | None, blocker: Item,
                  key: str) -> str:
        answer, words, why = _text(row.get("answer")), _text(row.get("words")), _text(row.get("why"))
        closing = CLOSES.get(self.picks.get(key, ""), tuple(ANSWERS))
        if answer in ANSWERS and answer not in closing:
            raise Refusal(f'the person picked "{self.picks[key]}", which `{answer}` does not close: '
                          f"it takes {' or '.join(f'`{one}`' for one in closing)}")
        if answer == DELIVERS:
            if not blocker.readable:
                raise Refusal(f"it is answered `{DELIVERS}`, and {blocker.shown} could not be read: "
                              f"{blocker.unread}")
            if not stands(words, _delivering(blocker.body)):
                raise Refusal(f"it is answered `{DELIVERS}`, and its `words` stand nowhere in what "
                              f"{blocker.shown} says it does")
            return f'{blocker.shown}: "{_cut(words)}"'
        if answer == EXISTS:
            return self._cited(row.get("cite"))
        if answer == LEFT_OUT:
            said = _text(row.get("said"))
            wrong = self.unsaid(said, key)
            if wrong:
                raise Refusal(f"it is answered `{LEFT_OUT}`, and {wrong}. Answer `{GAP}`, and the "
                              "question to put is printed")
            return f'the person: "{_cut(said)}"'
        if answer == OWN_WORK:
            if not why:
                raise Refusal(f"it is answered `{OWN_WORK}` with no `why`")
            return _cut(why)
        if answer == OTHER_ITEM:
            named = _text(row.get("item"))
            if not named:
                raise Refusal(f"it is answered `{OTHER_ITEM}` and names no `item`")
            other = self._side(named)
            if other.name in (blocker.name, blocked.name if blocked else ""):
                raise Refusal(f"it is answered `{OTHER_ITEM}` with one of the two items it is about")
            if not other.readable:
                raise Refusal(f"{other.shown} could not be read: {other.unread}")
            if not stands(words, _delivering(other.body)):
                raise Refusal(f"it is answered `{OTHER_ITEM}`, and its `words` stand nowhere in what "
                              f"{other.shown} says it does")
            return f'{other.shown}: "{_cut(words)}"'
        raise Refusal(f"its answer {answer!r} is none of {', '.join(ANSWERS)}")

    def _ask(self, whose: str, needs: str, blocker: Item, opening: str, *,
             elsewhere: bool = True) -> None:
        key = self._key(whose, needs, blocker)
        picked = self.picks.get(key, "")
        if picked == LEAVE:
            self.ruled.rows.append({"for": whose, "needs": needs, "answer": LEFT_OUT,
                                    "by": f"the person's pick: {LEAVE}"})
            return
        entry: dict[str, object] = {"for": whose, "needs": needs, "why": NOBODYS}
        self.ruled.open.append(entry)
        if picked == COVER:
            entry["answered"] = (
                f"The person chose to cover it. Write it into {blocker.shown}, then answer "
                f"`{DELIVERS}` with the words written there."
                if elsewhere else "The person chose to cover it. Take the exclusion out of the body "
                "and write what it covers.")
            return
        if picked == OTHER:
            entry["answered"] = (f"The person said another item covers it. Answer `{OTHER_ITEM}` with "
                                 "that item and its words.")
            return
        if picked == found_work.OWN_WORDS:
            entry["answered"] = ("The person answered in words of their own: act on those first. Where "
                                 "they leave this out, quote them as `said`.")
        entry["question"] = self._question(key, needs, blocker, opening, elsewhere)

    def _question(self, key: str, needs: str, blocker: Item, opening: str,
                  elsewhere: bool) -> dict[str, object]:
        state = "" if blocker.name == DRAFT else self.tracker.under_way(blocker.name)
        note = f" {state[0].upper()}{state[1:]}, so its scope changes there." if state else ""
        facts = f'{opening}\n\nNeeded: "{_cut(needs)}"\nBlocker: {blocker.shown}'
        if state:
            facts += f"\nState: {state}"
        if not elsewhere:
            return composed(key, HEADER, facts, "Is this left out, or covered?", (
                (LEAVE, "The item is filed with this exclusion, as yours."),
                (COVER, "The exclusion is taken out, and the item covers it.")))
        return composed(key, HEADER, facts, "What covers this?", (
            (COVER, f"It is written into {blocker.shown}.{note}"),
            (LEAVE, "Nothing covers it, and it is shown as left out by you."),
            (OTHER, "The blocker is not widened. The other item is named, and read for it.")))

    def _pair(self, entry: Mapping[str, object]) -> None:
        blocked = self._side(_text(entry.get("blocked")), _text(entry.get("heading")))
        blocker = self._side(_text(entry.get("blocker")))
        if blocked.name == blocker.name:
            raise Refusal(f"an entry names {blocked.shown} as its own blocker")
        rows = [_block(one) for one in _items(entry.get("rows"))]
        claimed = _text(entry.get("unread"))
        if blocked.unread:
            if rows:
                raise Refusal(f"{blocked.shown} is answered in rows, and its criteria could not be "
                              f"listed: {blocked.unread}")
            self.ruled.unread.append({"for": blocked.shown, "why": blocked.unread})
            return
        if claimed:
            raise Refusal(f"{blocked.shown} is called unread, and it states: "
                          + "; ".join(f'"{one}"' for one in blocked.criteria))
        answered: dict[str, dict[str, object]] = {}
        stated = {folded(one) for one in [*blocked.criteria, *blocked.beside]}
        for row in rows:
            key = folded(_text(row.get("criterion")))
            if key not in stated:
                self.ruled.refused.append(f"{blocked.shown} states no such criterion: "
                                          f'"{_text(row.get("criterion"))}"')
            elif key in answered:
                self.ruled.refused.append(f"{blocked.shown}: two rows answer one criterion: "
                                          f'"{_text(row.get("criterion"))}"')
            answered[key] = row
        for criterion in [*blocked.criteria, *blocked.beside]:
            row = answered.get(folded(criterion), {})
            if not row and criterion in blocked.beside:
                self.ruled.beside.append({"for": blocked.shown, "needs": criterion})
                continue
            if not row:
                self.ruled.refused.append(f'{blocked.shown}: no row answers "{criterion}"')
                continue
            self._row(row, blocked.shown, criterion, blocker, blocked,
                      f"{blocked.shown[0].upper()}{blocked.shown[1:]} needs something that nothing "
                      "is shown to cover.")

    def _row(self, row: Mapping[str, object], whose: str, needs: str, blocker: Item,
             blocked: Item | None, opening: str) -> None:
        if _text(row.get("answer")) == GAP:
            self._ask(whose, needs, blocker, opening)
            return
        try:
            by = self._shown_by(row, blocked, blocker, self._key(whose, needs, blocker))
        except Refusal as error:
            self.ruled.refused.append(f'{whose}: "{needs}": {error}')
            return
        self.ruled.rows.append({"for": whose, "needs": needs, "answer": _text(row.get("answer")),
                                "by": by})

    def _exclusions(self, body: str) -> None:
        found = exclusions(body)
        entries = {folded(_text(one.get("line"))): one
                   for one in map(_block, _items(self.document.get("exclusions")))}
        carried = {folded(one) for one in found}
        for key, stale in entries.items():
            if key not in carried:
                self.ruled.refused.append("the body carries no such exclusion: "
                                          f'"{_text(stale.get("line"))}"')
        for line in found:
            entry = entries.get(folded(line), {})
            said, why = _text(entry.get("said")), _text(entry.get("not_exclusion"))
            whose, draft = "an exclusion in the body", Item(DRAFT, self.title, body, [])
            key = self._key(whose, line, draft)
            wrong = self.unsaid(said, key) if said else ""
            if wrong:
                self.ruled.refused.append(f'{whose}: "{line}": {wrong}')
            elif said or (why and self.picks.get(key) != COVER):
                self.ruled.rows.append({
                    "for": whose, "needs": line, "answer": LEFT_OUT if said else "not an exclusion",
                    "by": f'the person: "{_cut(said)}"' if said else _cut(why)})
            else:
                self._ask(whose, line, draft,
                          "The item leaves something out, and the request does not say so.",
                          elsewhere=False)

    def _mirrors(self) -> None:
        entries = {folded(_text(one.get("sentence"))): one
                   for one in map(_block, _items(self.document.get("mirrors")))}
        for sentence in mirrored(self.request):
            entry = entries.get(folded(sentence))
            if entry is None:
                self.ruled.refused.append(f'the request says one part mirrors another, and no '
                                          f'`mirrors` entry reads it: "{sentence}"')
                continue
            why, original = _text(entry.get("not_mirror")), _text(entry.get("original"))
            if why:
                self.ruled.rows.append({"for": "the request", "needs": sentence,
                                        "answer": "not a mirror", "by": _cut(why)})
                continue
            parts = [_block(one) for one in _items(entry.get("parts"))]
            if not original or not parts:
                self.ruled.refused.append(f'"{sentence}": its entry names no `original` or lists none '
                                          "of its `parts`")
                continue
            for part in parts:
                self._part(original, part)

    def _part(self, original: str, part: Mapping[str, object]) -> None:
        name, whose = _text(part.get("part")), f"a part of {original}"
        try:
            if not name:
                raise Refusal("a part carries no name")
            where = self._cited({"path": part.get("path")})
            same = self._cited({"path": part.get("same")}) if part.get("same") else ""
        except Refusal as error:
            self.ruled.refused.append(f'{whose}: "{name}": {error}')
            return
        if same:
            self.ruled.rows.append({"for": whose, "needs": name, "answer": "same",
                                    "by": f"{where}, mirrored at {same}"})
            return
        self._row({"answer": GAP, **part}, whose, name, self._side(DRAFT), None,
                  f"{_cut(original, 120)} has a part that its mirror is not shown to get.")

    def judge(self, body: str | None = None, *, named: Iterable[tuple[str, str]] = (),
              only: Mapping[str, object] | None = None) -> Ruled:
        if body is not None:
            self.body = body
        if only is None:
            self._named(named)
            if self.body:
                self._exclusions(self.body)
            self._mirrors()
        for entry in self.pairs if only is None else [only]:
            try:
                self._pair(entry)
            except Refusal as error:
                self.ruled.refused.append(str(error))
        return self.ruled

    def _identity(self, name: str) -> str:
        return name if name == DRAFT or not name else self.tracker.identifier(name)

    def _named(self, named: Iterable[tuple[str, str]]) -> None:
        held = {(self._identity(_text(one.get("blocked"))), self._identity(_text(one.get("blocker"))))
                for one in self.pairs}
        for blocked, blocker in named:
            pair = (self._identity(blocked), self._identity(blocker))
            if pair in held:
                continue
            item = self._side(pair[0])
            listed = "; ".join(f'"{one}"' for one in item.criteria) or item.unread
            self.ruled.refused.append(f"no entry reads {item.shown} against its blocker, and one read "
                                      f"for another item does not stand for it. It states: {listed}")

    def pair_for(self, blocked: str, blocker: str) -> dict[str, object] | None:
        wanted = (self._identity(blocked), self._identity(blocker))
        for entry in self.pairs:
            sides = [_text(entry.get("blocked")), _text(entry.get("blocker"))]
            resolved = [self._identity(one) for one in sides]
            if DRAFT in sides:
                at = sides.index(DRAFT)
                filed = self.tracker.item(wanted[at])
                if not filed.readable or folded(filed.title) != folded(self.title):
                    continue
                if resolved[1 - at] == wanted[1 - at]:
                    self.body = filed.body
                    return entry
            elif tuple(resolved) == wanted:
                return entry
        return None


def _loaded(path: str) -> dict[str, object]:
    try:
        parsed: object = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise Unreadable(f"{path} could not be read: {error}") from error
    if not isinstance(parsed, dict):
        raise Unreadable(f"{path} holds no reading: it is one JSON object")
    return _block(parsed)


def _records() -> list[dict[str, object]] | None:
    session = holder.identity()
    return found_work.read_transcript(found_work.transcript_of(session)) if session else None


def _reading(path: str, answering: port.Port, skills_root: str) -> Reading:
    configuration = answering.config
    try:
        root = configuration.code_root
    except (TypeError, config.ConfigError):
        root = skills_root
    return Reading(Tracker(configuration, answering, skills_root), _loaded(path),
                   Path(path).resolve().parent, root, _records())


def _why(ruled: Ruled) -> str:
    left = [*ruled.refused, *(f'{one["for"]}: "{one["needs"]}": {one["why"]}' for one in ruled.open)]
    return (f"{'; '.join(left)}. Run `covers.py check` on the reading, and put each question it "
            f"prints. {ALONE} ({CITATION})")


def create_refusal(path: str | None, title: str, body: str, answering: port.Port | None,
                   skills_root: str) -> str:
    if path is None:
        left = exclusions(body)
        if not left:
            return ""
        listed = "; ".join(f'"{one}"' for one in left)
        return (f"the body leaves something out, and nothing shows that the person said so: {listed}. "
                f"Read it with `covers.py check`, and pass the reading with `{FLAG}`. {ALONE} "
                f"({CITATION})")
    if answering is None:
        return ""
    try:
        reading = _reading(path, answering, skills_root)
        if folded(reading.title) != folded(title):
            return f"the reading is of {reading.title!r}, and this create names {title!r} ({CITATION})"
        ruled = reading.judge(body)
    except (Unreadable, Refusal) as error:
        return f"{error} ({CITATION})"
    return _why(ruled) if ruled.code else ""


NO_READING = (f"a relation is written once what the blocked item needs was read against its blocker. "
              f"Read the two with `covers.py check`, and pass the reading with `{FLAG}`. {ALONE} "
              f"({CITATION})")


def link_verdict(path: str, blocked: str, blocker: str, answering: port.Port,
                 skills_root: str) -> tuple[str, dict[str, object]]:
    try:
        reading = _reading(path, answering, skills_root)
        entry = reading.pair_for(blocked, blocker)
        if entry is None:
            stated = reading.tracker.item(reading.tracker.identifier(blocked))
            listed = "; ".join(f'"{one}"' for one in stated.criteria) or stated.unread
            return (f"the reading holds no entry for {stated.shown} against item {blocker}, and one "
                    f"read for another item does not stand for it. It states: {listed} ({CITATION})",
                    {})
        ruled = reading.judge(only=entry)
    except (Unreadable, Refusal) as error:
        return f"{error} ({CITATION})", {}
    if ruled.code:
        return _why(ruled), {}
    if ruled.unread:
        return "", {"coverage": "unread", "coverage_why": ruled.unread[0]["why"]}
    return "", {"coverage": "read", "coverage_table": table(ruled.rows, [], ruled.beside)}


def owed(tracker: Tracker, request: str, title: str, body: str, blocks: Sequence[str],
         blocked_by: Sequence[str], headings: Mapping[str, str]) -> dict[str, object]:
    pairs: list[dict[str, object]] = []
    sides = [*((tracker.identifier(one), DRAFT) for one in blocks),
             *((DRAFT, tracker.identifier(one)) for one in blocked_by)]
    for blocked, blocker in sides:
        heading = headings.get(blocked, "")
        item = (_listed(tracker.configuration, DRAFT, title, body, heading) if blocked == DRAFT
                else tracker.item(blocked, heading))
        pair: dict[str, object] = {"blocked": blocked, "blocker": blocker, "title": item.title}
        if heading:
            pair["heading"] = heading
        if item.unread:
            pair["unread"] = item.unread
        else:
            pair["rows"] = [{"criterion": one, "answer": ""} for one in item.criteria]
            if item.beside:
                pair["beside"] = item.beside
        pairs.append(pair)
    passed = {one for pair in sides for one in pair}
    named = {str(found.group(1) or found.group(2) or found.group(3)) for found in
             _NAMED_ITEM.finditer(f"{request}\n{body}")}
    left, mirrors = exclusions(body), mirrored(request)
    return {"owed": bool(pairs or left or mirrors), "pairs": pairs,
            "exclusions": [{"line": one} for one in left],
            "mirrors": [{"sentence": one} for one in mirrors],
            "named_and_not_related": sorted(named - passed)}


def relies(tracker: Tracker, document: Mapping[str, object], root: str,
           picks: Mapping[str, str]) -> tuple[int, dict[str, object]]:
    entries = [_block(one) for one in _items(document.get("on"))]
    if not entries:
        return NOTHING, {"holds": True, "report": []}
    item = tracker.item(tracker.identifier(_text(document.get("item"))),
                        _text(document.get("heading")))
    if not item.readable:
        raise Unreadable(f"{item.shown} could not be read: {item.unread}")
    stated = {folded(one): one for one in item.criteria}
    refused: list[str] = []
    said: list[dict[str, object]] = []
    absent: list[str] = []
    for entry in entries:
        thing, quoted = _text(entry.get("thing")), _text(entry.get("criterion"))
        answered = [one for one in RELIES if entry.get(one)]
        known = folded(quoted) in stated if stated else stands(quoted, item.body)
        by = ""
        if not thing or len(answered) != 1:
            refused.append(f"{thing or 'an entry'}: it names a `thing` and one of {', '.join(RELIES)}")
        elif not known:
            refused.append(f'{thing}: {item.shown} does not state "{quoted}"')
        else:
            kind, value = answered[0], entry.get(answered[0])
            by = _text(value)
            try:
                if kind == "found":
                    cite = _block(value)
                    if len(cite) != 1 or next(iter(cite)) not in built.CITE_CHECKS:
                        raise Refusal("`found` is one of `path`, `commit` or `change`, with its value")
                    by = built.CITE_CHECKS[next(iter(cite))](
                        root, config.as_value(next(iter(cite.values()))))
                elif not by:
                    raise Refusal(f"`{kind}` states nothing: it carries {RELIES[kind]}")
                elif kind == "built_here" and folded(by) not in stated:
                    raise Refusal(f'`built_here` names a criterion the item does not state: "{by}"')
            except (Refusal, built.FindingError) as error:
                refused.append(f"{thing}: {error}")
                continue
            said.append({"thing": thing, "criterion": quoted, "answer": kind, "by": by})
            if kind in ("missing", "unestablished"):
                word = "is not in the code" if kind == "missing" else "could not be established"
                absent.append(f'- {_cut(thing, 100)} {word}. Needed for: "{_cut(quoted, 160)}". '
                              f"{'Read' if kind == 'missing' else 'Why'}: {_cut(by, 200)}")
    report: dict[str, object] = {"holds": not refused and not absent, "refused": refused,
                                 "item": item.name, "title": item.title, "report": said}
    if refused:
        return REFUSED, report
    if not absent:
        return HOLDS, report
    shown, more = absent[:3], len(absent) - 3
    facts = (f"{item.shown[0].upper()}{item.shown[1:]} is done through something the code does not "
             "have.\n\n" + "\n".join(shown) + (f"\n- and {more} more, in the reply" if more > 0 else ""))
    key = _digest("relies", item.name, *absent)
    picked = picks.get(key, "")
    if picked in (GO_LEAVE, GO_TAKE):
        report["answered"] = picked
        return (HOLDS if picked == GO_TAKE else OPEN), report
    report["question"] = composed(key, GO_HEADER, facts, "Is the item started as it stands?", (
        (GO_LEAVE, "Ends this start. Nothing is claimed."),
        (GO_TAKE, "Claims the item. What is missing is then part of its work.")))
    report["alone"] = "A run with no person to ask claims nothing, and names the item and this."
    return OPEN, report


def form() -> dict[str, object]:
    return {
        "check": {
            "request": "the file holding the request, word for word",
            "title": "the title of the item being filed",
            DRAFT: "the file holding its body; `title` and this are left out where nothing is filed",
            "pairs": [{"blocked": f"an item, or `{DRAFT}`", "blocker": f"an item, or `{DRAFT}`",
                       "heading": "the blocked item's heading its criteria stand under, where no "
                                  "heading of it is known",
                       "rows": [{"criterion": "as the item words it, or a text `owed` lists under "
                                     "`beside` that states a condition",
                        "answer": "one of `answers`"}]}],
            "exclusions": [{"line": "as `owed` printed it", "said": "the person's words, or",
                            "not_exclusion": "why it leaves nothing out; neither ⇒ it is asked"}],
            "mirrors": [{"sentence": "as `owed` printed it", "original": "what is mirrored",
                         "parts": [{"part": "its name", "path": "where the original has it",
                                    "same": "where the mirror has it, or an `answer`"}],
                         "not_mirror": "why it is none, in place of `original` and `parts`"}],
        },
        "answers": {**ANSWERS},
        "relies": {"item": "the item", "heading": "as above",
                   "on": [{"thing": "a screen, section, command or service", "criterion":
                           "the criterion it was read off", **RELIES}]},
        "relies_note": "each entry of `on` carries one of " + ", ".join(RELIES),
    }


def _print(said: Mapping[str, object]) -> None:
    print(json.dumps(said, indent=2, ensure_ascii=False))


class _Arguments(argparse.Namespace):
    skills_root: str
    self_test: bool
    what: str | None
    request: str
    title: str
    body_file: str | None
    blocks: list[str]
    blocked_by: list[str]
    heading: list[str]
    file: str


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    commands = parser.add_subparsers(dest="what")
    commands.add_parser("form")
    owing = commands.add_parser("owed")
    owing.add_argument("--request", required=True)
    owing.add_argument("--title", required=True)
    owing.add_argument("--body-file")
    owing.add_argument("--heading", action="append", default=_none_yet(), metavar="N=TEXT")
    checking = commands.add_parser("check")
    checking.add_argument("--file", required=True)
    for one in (owing, checking):
        one.add_argument("--blocks", action="append", default=_none_yet(), metavar="N")
        one.add_argument("--blocked-by", action="append", default=_none_yet(), metavar="N")
    commands.add_parser("relies").add_argument("--file", required=True)
    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        import _covers_suite  # noqa: PLC0415

        return _covers_suite.self_test()
    if args.what is None:
        parser.print_usage(sys.stderr)
        return UNREADABLE
    if args.what == "form":
        _print(form())
        return HOLDS
    try:
        answering = port.load(args.skills_root)
        if args.what == "owed":
            return _owed(args, answering)
        reading = _reading(args.file, answering, args.skills_root)
        if args.what == "relies":
            code, said = relies(reading.tracker, reading.document, reading.root, reading.picks)
            _print(said)
            return code
        ruled = reading.judge(named=[*((one, DRAFT) for one in args.blocks),
                                     *((DRAFT, one) for one in args.blocked_by)])
        _print(ruled.report())
        return ruled.code
    except Refusal as error:
        _print({"holds": False, "refused": [str(error)]})
        return REFUSED
    except (Unreadable, config.ConfigError) as error:
        print(str(error), file=sys.stderr)
        return UNREADABLE


def _none_yet() -> list[str]:
    return []


def _owed(args: _Arguments, answering: port.Port) -> int:
    try:
        request = Path(args.request).read_text(encoding="utf-8")
        body = Path(args.body_file).read_text(encoding="utf-8") if args.body_file else ""
    except (OSError, UnicodeDecodeError) as error:
        raise Unreadable(f"the request or the draft could not be read: {error}") from error
    tracker = Tracker(answering.config, answering, args.skills_root)
    headings: dict[str, str] = {}
    for one in args.heading:
        name, _, text = one.partition("=")
        if not text.strip():
            raise Unreadable(f"--heading {one!r} is not N=TEXT")
        headings[name if name == DRAFT else tracker.identifier(name)] = text.strip()
    said = owed(tracker, request, args.title, body, args.blocks, args.blocked_by, headings)
    _print(said)
    return HOLDS if said["owed"] else NOTHING


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
