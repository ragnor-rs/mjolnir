#!/usr/bin/env python3
"""Whether a new item may be filed while this session holds an item, or has landed one.

The rule is `schema.md § Nothing is deferred -> What holds found work to its item`, and none of it is
restated here: work a session finds belongs to the item it holds or has just landed, and is filed as
an item of its own only where the person asked for it. This module is the one reading two of that
rule's three mechanisms share:

- **the port**, whose `create_item` asks `create_verdict` before it creates anything (`port.py`);
- **the question hook**, which asks `question_refusal` before a question reaches the person
  (`named_work.py`).

The third, the `Stop` hook's reopening route, reads `holder.standing` itself, as this does.

⛔ **What the person typed is read off the session's transcript, never off a flag alone.** A role
quotes the words (`--asked`), and the quotation admits a filing only where it stands in a prompt the
harness marks as the person's. A pick from a question's options is no ask, the words being the
role's, and neither is text typed into a question's own free-text answer.

⛔ **The one exception is the question this module writes** (`its_question`). Typed words it does not
know as a request are put to the person with the title, the tracker and the words themselves, and
their pick admits that title on that tracker and nothing else. It is read off the harness's record
of the answer, which has to mark it as the person's (`answers`).

A request that names no work, a bare `file` or a yes to a filing question, is admitted only until the
person types again, and what it was about is printed beside the filing (`asked_report`).

Usage:
    found_work.py --self-test
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TypeVar

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import entering  # noqa: E402 -- the path is set two lines up
import holder  # noqa: E402
import window  # noqa: E402

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all.
CARRIER_CLASS = "guard"

CITATION = "schema § Nothing is deferred → What holds found work to its item"
ANCHOR = "What holds found work to its item"
SURFACE = HERE.parent / "config" / "schema.md"
# The scripts the surface's subsection names as the rule's three mechanisms.
MECHANISMS = ("port.py", "named_work.py", "check_reply_defers_nothing.py")
# What the surface said before the rule: a landed item's found work answered by a new one.
RETIRED = "filed as a new item and started"
# And of a wording the check does not know, before the person was asked about it.
RETIRED_DOUBT = "wording still in doubt is refused"
# What the subsection says of a yes, by its own words.
A_YES = "typed yes"
# And of the reply it answers.
ONE_OPEN = "one question open"
# Of a wording the check does not know, and of the answer to the question it puts.
PUT_TO_THEM = "put to the person, never refused for another one"
COVERS = "What the answer covers"

ASKED_FLAG = "--asked"
# The shortest wording that always admits a filing. Named only where the person cannot be asked.
ENOUGH = "file it"
# The filing role's own name, typed as a slash command: the one ask read in any language.
FILING_SKILL = "file-work-item"


# --- what the person typed ----------------------------------------------------
#
# Measured 2026-12-22 on 250 transcripts of Claude Code 2.1.326 to 2.1.355, by record shape:
#
#   a prompt typed at rest          `user`, `origin.kind: human`, `promptSource: typed` or `queued`
#   a prompt typed while a turn ran  `attachment` of type `queued_command`, `commandMode: prompt`,
#                                    whose own `origin.kind` is `human`
#   a typed slash command           `user` opening on `<command-…>`: `human` on 29, no `origin` on 83
#   a headless run's prompt         `user`, no `origin`, `promptSource: sdk`
#   a question's pick               `user` holding a `tool_result`, no `origin`
#   a skill's body, a hook's text   `isMeta`, or an `attachment` of another type
#   a peer agent's message          `isMeta`, `origin.kind: peer`; queued, `origin.kind: peer`
#   a task notification             `origin.kind: task-notification`
#   a reply's text                  `assistant`, one record to a content part, so its text may run
#                                    over several; a harness's own notice carries `window.SYNTHETIC`
#
# A prompt carries the reply it followed only where nothing stands between them. One queued, either
# way, carries none: it may have been typed before the reply's question was on screen.
#
# ⚠️ A scheduled prompt is unmeasured, and counts only where the harness marks it as the person's.
# The transcript's format is the harness's own and may change: a shape not listed is no typed prompt.

_HUMAN = "human"
_COMMAND = re.compile(r"^\s*<command-(?:name|message|args)>")
_COMMAND_NAME = re.compile(r"<command-name>\s*/?([^<\s]+)\s*</command-name>")
_COMMAND_ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.DOTALL)
_REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.DOTALL)
# Text the person pasted from elsewhere is not their words, unless the whole prompt is the paste.
_PASTED = re.compile(r"<pasted_content\b[^>]*>.*?</pasted_content\b[^>]*>", re.DOTALL)


@dataclass(frozen=True)
class Typed:
    """One prompt the person typed: its words, and the slash command it is, where it is one.

    `reply` is the reply standing straight before it, empty where anything stands between or the
    prompt was queued. `at_rest` is false for a prompt taken into the turn it was typed in: one the
    harness kept until that turn ended opens a turn of its own, so it is at rest and only `queued`.
    `at` is where its record stands in the transcript, so an answer is placed before or after it.
    """

    text: str
    command: str = ""
    reply: str = ""
    at_rest: bool = True
    queued: bool = False
    at: int = 0


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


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


def _said(content: object) -> str:
    """A prompt's text: a string, or its text parts joined."""
    if isinstance(content, str):
        return content
    return "\n".join(_text(_block(part).get("text")) for part in _items(content)
                     if _block(part).get("type") == "text")


def _origin(record: Mapping[str, object]) -> str:
    return _text(_block(record.get("origin")).get("kind"))


def _is_typed(record: dict[str, object], marked: bool) -> bool:
    """Whether a `user` record is a prompt the person typed. `marked` is whether this transcript's
    harness marks where a prompt came from at all; an older one does not, and is read by shape."""
    if not entering.is_person_prompt(record):
        return False
    kind = _origin(record)
    if kind or not marked:
        return kind == _HUMAN if kind else True
    return (record.get("promptSource") == "sdk"
            or bool(_COMMAND.match(_said(_block(record.get("message")).get("content")))))


def _replied(record: Mapping[str, object], before: list[str]) -> list[str]:
    """The reply's text once this `assistant` record is read: a tool call starts it again."""
    message = _block(record.get("message"))
    if message.get("model") == window.SYNTHETIC:
        return before
    content = message.get("content")
    if isinstance(content, str):
        return [*before, content]
    said = before
    for part in (_block(one) for one in _items(content)):
        if part.get("type") == "tool_use":
            said = []
        elif part.get("type") == "text":
            said = [*said, _text(part.get("text"))]
    return said


def typed_prompts(records: Iterable[dict[str, object]]) -> list[Typed]:
    """Every prompt the person typed in the session, in order."""
    read = list(records)
    marked = any(record.get("type") == "user" and _origin(record) for record in read)
    found: list[Typed] = []
    replied: list[str] = []
    for at, record in enumerate(read):
        if record.get("isSidechain"):
            continue
        if record.get("type") == "assistant":
            replied = _replied(record, replied)
            continue
        reply, at_rest = "", True
        waited = record.get("promptSource") == "queued"
        if record.get("type") == "attachment":
            queued = _block(record.get("attachment"))
            if queued.get("type") != "queued_command":
                continue
            replied = []
            if queued.get("commandMode") != "prompt" or _origin(queued) != _HUMAN:
                continue
            said, at_rest, waited = _said(queued.get("prompt")), False, True
        elif record.get("type") == "user":
            if not waited:
                reply = "\n".join(replied)
            replied = []
            if not _is_typed(record, marked):
                continue
            said = _said(_block(record.get("message")).get("content"))
        else:
            continue
        said = _REMINDER.sub("", said)
        name = _COMMAND_NAME.search(said) if _COMMAND.match(said) else None
        if name:
            args = _COMMAND_ARGS.search(said)
            found.append(Typed(f"/{name.group(1)} {args.group(1) if args else ''}".strip(),
                               name.group(1), at_rest=at_rest, queued=waited, at=at))
            continue
        own = _PASTED.sub("\n", said)
        found.append(Typed(own if own.strip() else said, reply=reply, at_rest=at_rest,
                           queued=waited, at=at))
    return found


def _written_at(path: Path) -> float:
    return path.stat().st_mtime


def transcript_of(session: str) -> Path | None:
    """The session's transcript in the harness's own store, or None where there is none.

    ⚠️ Looked for under every project's directory of the store: a session that entered a tree has its
    transcript in that tree's directory and not in the checkout's it opened in. Newest first.
    """
    import load  # noqa: PLC0415 -- the one reading of where the harness keeps its store

    home = load.harness_dir()
    if home is None or not re.fullmatch(r"[A-Za-z0-9_-]+", session):
        return None
    try:
        found = sorted((home / load.SESSIONS_UNDER).glob(f"*/{session}.jsonl"),
                       key=_written_at, reverse=True)
    except OSError:
        return None
    return found[0] if found else None


def read_transcript(path: Path | None) -> list[dict[str, object]] | None:
    """The transcript's records, or None where it could not be read: never read as empty."""
    if path is None:
        return None
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    return entering.records(lines) or None


def opened_in(path: Path | None) -> str | None:
    if path is None:
        return None
    try:
        with path.open(encoding="utf-8", errors="replace") as lines:
            for line in lines:
                for record in entering.records([line]):
                    where = _text(record.get("cwd"))
                    if where:
                        return where
    except OSError:
        return None
    return None


# --- whether the words ask for a filing ---------------------------------------
#
# ⚠️ English, apart from the slash command. A request in another language, in a wording not known
# here, or with two readings is read as none, and the person is then asked whether it is one: that
# error costs a pick, and the other one files the work. ⛔ So no wording is added here to spare the
# pick, a list of wordings being what refused plain requests and admitted remarks (issue 908).

_WORK = r"(?:issue|item|bug|ticket|card|task|story|stories|defect)s?"
# The nouns no product shows: beside `add` or `make`, a card, a task or an item is as often a thing
# on the project's own screen.
_NAMED = r"(?:work\s+item|issue|bug|ticket|defect)s?"
_A_FEW = r"(?:(?!(?:to|in|into|on|for|of|from|at|with|under|by|and|or)\b)[\w'’-]+\s+){0,4}?"
_COUNT = r"(?:an?|another|new|separate|some|one|two|three|four|five|\d+|follow[- ]?up)"
# Where the noun ends its phrase, so *a card component* and *a bug fix release* name neither.
_ENDS = (r"(?=\W*$|\s*[.,;:!?()/—–+&]|\s+(?:for|and|or|to|in|with|about|under|per|now|later|on|as|"
         r"that|which|instead|covering|so|then|first|afterwards|after|please|here|there|from|of|"
         r"by|at|when|where|because|since|against|again|too|also|describing|saying|titled|upstream|"
         r"today|tomorrow|before|once|if|is|are|was|were)\b)")
_THEM = r"(?:it|this|that|these|those|them|both|all|everything|the\s+rest)"
_FILE = (rf"\bfile\s+(?:{_THEM}\b|(?:the|{_COUNT})\s+\w|{_WORK}\b)")
_MAKE = rf"\b(?:create|open|raise|log|report|submit|write\s+up)\s+(?:{_COUNT}\s+){_A_FEW}{_WORK}{_ENDS}"
_WANT = rf"\b(?:add|make|want|need)\s+(?:{_COUNT}\s+){_A_FEW}{_NAMED}{_ENDS}"
_REPORT = rf"\b(?:create|raise|log|report|submit)\s+(?:this|that|these|those)\s+{_A_FEW}{_WORK}{_ENDS}"
_REPORT_AS = (rf"\b(?:raise|log|report|submit|write\s+up)\s+{_THEM}"
              rf"\s+as\s+(?:{_COUNT}\s+)?{_A_FEW}{_WORK}{_ENDS}")
# With no article: *create ticket for the export bug*. ⚠️ `open` only at the head of its clause,
# *the open issues for this release* being a list and not a request.
_BARE = (rf"\b(?:create|raise|submit)\s+{_WORK}(?=\W*$|\s+(?:for|about|covering)\b)"
         rf"|(?:^|(?<=[,;:]\s)|(?<=\band\s)|(?<=\bplease\s)|(?<=\bthen\s)|(?<=\bso\s))"
         rf"open\s+{_WORK}\s+(?:for|about|covering)\b")
_ASKS = re.compile("|".join((_FILE, _MAKE, _WANT, _REPORT, _REPORT_AS, _BARE)), re.IGNORECASE)
# `file` as a noun: *the file a.py*, *read file one two*.
_A_NOUN = re.compile(r"\b(?:the|a|an|this|that|each|every|which|per|of|in|new|source|edit|read|open|"
                     r"config|test)\s+$", re.IGNORECASE)
_CLAUSE = re.compile(r"[,;:—–]|\s-\s|\b(?:but|then|so)\b", re.IGNORECASE)
_NEGATION = (r"(?:do\s*n[o'’]?t|\w+n['’]t|dont|doesnt|didnt|wont|cant|shouldnt|wouldnt|cannot|never|"
             r"not|no|without|avoid|skip|stop|refrain\s+from|against|instead\s+of|rather\s+than)")
_NOT_ASKED = re.compile(
    rf"\b(?:{_NEGATION}|why|did|whether|who|how|should\s+(?:we|i|you|it|they)|"
    r"when\s+(?:do|does|did|will|would|should|can|could|is|are)|if\s+(?:we|i|you)\s+should)\b",
    re.IGNORECASE)
# A negation left hanging by the comma after it still governs what follows: *do not, please, file it*.
_HANGING = re.compile(rf"\b{_NEGATION}(?:\W+(?:please|just|ever|even))*\W*$", re.IGNORECASE)
_SENTENCE = re.compile(r"[^.!?\n]+(?:[.!?](?!\s|$)[^.!?\n]*)*[.!?]*")


# --- a request naming a project's noun with no article, and a bare `file` ---
#
# ⛔ Each is read by what may stand before it, whole: `file` is a noun as often as a verb, so *read
# the file*, *the hook told you to file* and *the tool should just file* are refused, unlisted.

# `then` breaks no clause here: *why did you then file* is one question.
_HEAD_CLAUSE = re.compile(r"[,;—–]|\s-\s|\b(?:but|so)\b", re.IGNORECASE)
# ⚠️ A comma breaks none before a bare `file`: *name, size, file* is a list.
_BARE_CLAUSE = re.compile(r"[;—–]|\s-\s|\b(?:but|so)\b", re.IGNORECASE)
_LEAD = (r"(?:(?:ok(?:ay)?|yes|yep|yeah|right|well|also|and|now|then|so|just|please|"
         r"go\s+ahead\s+and|let['’]?s)\b\W*)*")
_WILL_YOU = r"(?:can|could|will|would)\s+you\s+(?:(?:please|just|also|now)\s+)*"
_INSTRUCTS = re.compile(rf"^\W*{_LEAD}(?:{_WILL_YOU})?$", re.IGNORECASE)
_ASKS_YOU = re.compile(rf"\b{_WILL_YOU}$", re.IGNORECASE)
_TOLD_YOU = re.compile(
    rf"^\W*{_LEAD}i(?:['’](?:ve|d))?\s+(?:(?:already|just|have|had|also|explicitly|clearly)\s+)*"
    r"(?:told|asked|want(?:ed)?|need(?:ed)?|(?:would\s+)?like)\s+you\s+to\s+"
    r"(?:(?:please|just|also)\s+)*$", re.IGNORECASE)
# What stands before the verb of an instruction, whole. *Sessions like to file an issue* is none.
_ORDERED = re.compile(
    r"^\W*(?:(?:when|once|after)\s+you(?:['’]re|\s+are)\s+(?:done|finished|ready)\b\W*)?"
    rf"{_LEAD}(?:{_WILL_YOU})?(?:go\s+)?$", re.IGNORECASE)
_I_WANT = re.compile(rf"^\W*{_LEAD}i\s+(?:(?:also|just|really)\s+)*$", re.IGNORECASE)
_WANTS = re.compile(r"(?:want|need)\b", re.IGNORECASE)
_JOINED = re.compile(r"\b(?:and|then)\s+$", re.IGNORECASE)
_ASKS_KINDLY = re.compile(rf"\bplease\b|\b{_WILL_YOU}$", re.IGNORECASE)
_SO = re.compile(r"\bso\W*$", re.IGNORECASE)
_BREAK_WORD = re.compile(r"\b(?:but|then)\W*$", re.IGNORECASE)
_A_QUESTION_WORD = re.compile(r"^\W*(?:why|did|who|how|whether|should)\b", re.IGNORECASE)
_AND_BEFORE = re.compile(r"\band\s+$", re.IGNORECASE)
_NO_NAME = (r"(?:an?|the|in|into|on|onto|for|of|from|at|with|under|by|to|as|about|and|or|but|nor|"
            r"if|than|that|this|these|those|it|them|existing|old|last|latest|previous|first|second|"
            r"next|same|current|other|my|your|our|their|no|any|every|each|all|both|which|what|"
            r"open|closed)")
_NAME = rf"(?!{_NO_NAME}\b)[\w'’-]+"
_NAMES = rf"{_NAME}\s+(?:{_NAME}\s+)?"
# A tracker by its own name, or a word only a tracker's item carries. ⚠️ Beside `create`, a card, a
# task or an item is a thing on the project's own screen unless one of these stands before it.
_TRACKER = (r"(?:jira|github|gitlab|linear|trello|asana|youtrack|redmine|bugzilla|azure|clickup|"
            r"shortcut|tracker|backlog|upstream|follow[- ]?up|work)")
# *file upload bug* is a bug in the file upload as readily as a request, so it is none.
_OF_A_FILE = (r"(?:uploads?|downloads?|systems?|sizes?|formats?|paths?|names?|types?|handles?|"
              r"handlers?|parsers?|readers?|writers?|locks?|imports?|exports?|pickers?|managers?|"
              r"previews?|syncs?|transfers?|viewers?|browsers?|explorers?|dialogs?|inputs?|"
              r"selectors?|storage|extensions?|headers?|descriptors?|contents?|lists?|trees?|"
              r"watchers?|servers?|shares?|access|cop(?:y|ies)|\w+(?:ing|ion|ment)s?)")
# A noun a verb follows is the subject of a statement: *open github issues are piling up*.
_NOT_A_SUBJECT = r"(?!\s+(?:is|are|was|were|has|have|had|keeps?|still)\b)"
_ONE_OF = r"(?:work\s+item|issue|bug|ticket|defect)"
_NAMED_NOUN = re.compile(
    rf"\b(?:file\s+(?!{_OF_A_FILE}\b){_NAMES}{_WORK}{_NOT_A_SUBJECT}{_ENDS}"
    rf"|(?:create|raise)\s+(?:{_NAMES}{_NAMED}|{_TRACKER}\s+{_WORK}){_NOT_A_SUBJECT}{_ENDS}"
    # *open github issues for this release* is a list, so `open` takes one, and no more after it.
    rf"|open\s+(?:{_NAMES}{_ONE_OF}|{_TRACKER}\s+(?:item|card|task|story))"
    r"(?=\W*$|\s+(?:for|about|covering)\b))", re.IGNORECASE)
_BARE_FILE = re.compile(
    r"(?<![\w./\\-])file(?:\s*,?\s*(?:please|now|too|already))*\s*[.!?]*\s*$", re.IGNORECASE)


def _ends_asking(sentence: str) -> bool:
    return sentence.rstrip(" \"')”’").endswith("?")


def _only_asks(sentence: str, before: str) -> bool:
    """Whether the sentence asks about a filing rather than for one: *should we file?*"""
    if _A_QUESTION_WORD.match(sentence):
        return True
    return _ends_asking(sentence) and not _ASKS_YOU.search(before)


def _told(sentence: str, found: re.Match[str], breaks: re.Pattern[str]) -> bool:
    """Whether the act `found` in a sentence is an instruction, by what stands before it."""
    whole = sentence[:found.start()]
    before = _clause_before(sentence, found.start(), breaks)
    joined = _JOINED.search(whole)
    if joined and not _ORDERED.search(whole):
        # *Fix the reader and file an issue* is told to do both; *sessions find work and file an
        # issue* describes them, and so does *add a page where users sign in and file a bug*.
        clause = _clause_before(sentence, joined.start(), breaks)
        if _words(clause) and not _leads_on(whole[:joined.start() - len(clause)]):
            return False
        opens = _ONE_ACT.search(clause if _words(clause) else whole[:joined.start()])
        if opens is None or _A_QUESTION_WORD.match(sentence) or _NOT_ASKED.search(whole):
            return False
        return bool(opens.group("you")) or not _ends_asking(sentence)
    if _only_asks(sentence, before):
        return False
    if _WANTS.match(found.group(0)):
        return bool(_I_WANT.search(before))
    if _TOLD_YOU.search(before):
        return True
    return bool(_ORDERED.search(before)) and bool(
        _ASKS_KINDLY.search(before) or _leads_on(whole[:len(whole) - len(before)]))


def _leads_on(head: str) -> bool:
    """Whether what stands before a clause leaves it an instruction: nothing but lead words, another
    instruction, or a reason closing on `so`. ⚠️ *Sessions find a bug, file an issue, and move on*
    lists what sessions do, so a statement before a comma leaves the reading open."""
    head = _BREAK_WORD.sub("", head)
    return bool(not _words(head) or _SO.search(head) or _ORDERED.search(head)
                or _ONE_ACT.search(head))


def _names_a_noun(sentence: str) -> bool:
    """Whether a sentence asks for a filing by a project's own noun: *file mjolnir bug*."""
    return any(_told(sentence, found, _HEAD_CLAUSE) for found in _NAMED_NOUN.finditer(sentence))


def _bare_request(sentence: str) -> bool:
    """Whether a sentence closes on `file` as an instruction, naming nothing to file."""
    found = _BARE_FILE.search(sentence)
    if found is None or ":" in sentence[:found.start()]:
        return False
    before = _clause_before(sentence, found.start(), _BARE_CLAUSE)
    if _AND_BEFORE.search(before):
        # `and` joins a noun to a list as readily as it opens an instruction, so it opens one only
        # where nothing but lead words stands before it in the sentence.
        before = sentence[:found.start()]
    return not _only_asks(sentence, before) and bool(
        _INSTRUCTS.search(before) or _TOLD_YOU.search(before))


def _clause_before(text: str, at: int, breaks: re.Pattern[str] = _CLAUSE) -> str:
    """What stands before `at` in its own clause, and in the one before where that ends on a
    negation."""
    start = 0
    for found in breaks.finditer(text, 0, at):
        if not _HANGING.search(text[start:found.start()]):
            start = found.end()
    return text[start:at]


def asks_for_filing(sentence: str) -> bool:
    """Whether a sentence asks for work to be filed, rather than naming, asking about or forbidding
    a filing."""
    return _names_filing(sentence) or _bare_request(sentence)


def _names_filing(sentence: str) -> bool:
    """Whether a sentence asks for a filing and says what of: every request but a bare `file`."""
    for found in _ASKS.finditer(sentence):
        before = _clause_before(sentence, found.start())
        noun = found.group(0).lower().startswith("file") and _A_NOUN.search(before)
        if not noun and _told(sentence, found, _CLAUSE):
            return True
    return _names_a_noun(sentence)


_FILING_WORD = re.compile(r"\bfil(?:e|ing)\b", re.IGNORECASE)
_SAYS_NOT_TO = re.compile(
    rf"^\W*{_LEAD}(?:you\s+)?(?:do\s*n[o'’]?t|never|(?:should|must)(?:\s+not|n['’]?t))"
    r"(?:\W+(?:please|just|ever|even))*\W*$", re.IGNORECASE)
_SAYS_NO_FILING = re.compile(r"\b(?:avoid|stop|no)\s+$", re.IGNORECASE)
_AND_NO_MORE = re.compile(
    rf"\W*(?:(?:{_THEM}|(?:an?|any|the|this|that|another)\s+(?:new\s+)?{_WORK})\b\W*)?"
    r"(?:(?:please|now|yet|here|anywhere|at\s+all|for\s+(?:it|this|that))\b\W*)*", re.IGNORECASE)


def _forbids(sentence: str) -> bool:
    """Whether a sentence plainly says not to file, and nothing after that. ⛔ *Do not file it as a
    bug, put it on the tracker as a story* corrects a filing, so the person is asked."""
    found = list(_FILING_WORD.finditer(sentence))
    if not found or _ends_asking(sentence):
        return False
    if not _AND_NO_MORE.fullmatch(sentence[found[-1].end():]):
        return False
    return all((_SAYS_NOT_TO if one.group(0).lower() == "file" else _SAYS_NO_FILING).search(
        _clause_before(sentence, one.start())) for one in found)


def _folded(text: str) -> str:
    return " ".join(text.split())


# --- a yes, and the question it answers ---------------------------------------

_AGREES = r"(?:yes|yep|yeah|yup|sure|ok(?:ay)?|go\s+ahead|please\s+do|do\s+it)"
_YES = re.compile(rf"\W*{_AGREES}(?:[\s,.!]+(?:{_AGREES}|please|both|all(?:\s+of\s+them)?|thanks))*"
                  r"[\s.!]*", re.IGNORECASE)
_QUOTED = re.compile(r"\"([^\"\n]+)\"|“([^”\n]+)”|«([^»\n]+)»|`([^`\n]+)`")
_FENCED = re.compile(r"^[ \t]*(```|~~~).*?(?:^[ \t]*\1[^\n]*$|\Z)", re.MULTILINE | re.DOTALL)
_QUOTED_LINE = re.compile(r"^[ \t]*>.*$", re.MULTILINE)
_EMPHASIS = re.compile(r"\*|(?<!\w)_|_(?!\w)|^[ \t]*#+", re.MULTILINE)
_WRAPPED = re.compile(r"(?<=\S)\n(?=[a-z])")
_MARK = re.compile(r"\?+(?!\w)")
# How a reply asks whether the role is to act, whole up to the act.
_MAY_I = re.compile(
    rf"^\W*{_LEAD}(?:(?:should|shall|may|can|could)\s+i|"
    r"(?:(?:do|would)\s+you\s+)?(?:want|like|prefer)\s+me\s+to|"
    r"(?:is\s+it\s+)?ok(?:ay)?\s+(?:if\s+i|for\s+me\s+to|to))\s+"
    r"(?:(?:now|also|just|then|please|go\s+ahead\s+and)\s+)*$", re.IGNORECASE)
_ACTS = (r"(?:fix|close|merge|do|start|take|keep|leave|skip|open|reopen|drop|revert|push|deploy|"
         r"release|run|add|make|create|update|change|move|finish|continue|stop|delete|remove|write|"
         r"land|commit|review|rename|refactor|go|carry|mark|assign|link|label|also|then)")
# Before the words saying what the work is. ⚠️ `and` opens another act unless it joins two things
# filed: *the import and export bugs*.
_ANOTHER_ACT = re.compile(
    rf"\b(?:or|then)\b|;|\s/|/\s|,\s*{_ACTS}\b|\band\b(?!\s+(?:the|an?|this|that|these|those|its?|"
    r"their|my|your|our|both|all|another|other|\d+|one|two|three|four|five)\b)"
    rf"(?!\s+(?:(?!{_ACTS}\b)[\w'’-]+\s+){{1,2}}{_WORK}{_ENDS})", re.IGNORECASE)
_GO_AHEAD = re.compile(r"\bgo\s+ahead\s+and\b", re.IGNORECASE)
# ⚠️ Narrower than a person's own request, the question being a role's text: a card, a task or an
# item counts only as a tracker's.
_ON_TRACKER = re.compile(
    rf"\b(?:{_NAMED}|(?:new|separate|another|{_TRACKER})\s+(?:\w+\s+)?{_WORK}|"
    r"on\s+the\s+(?:tracker|backlog))\b", re.IGNORECASE)
# A clause before the question that says when, and not what: *if you agree, should I file it?*
_SAYS_WHEN = re.compile(r"^\W*(?:if|before|after|when|while|once|by|as|since\s+you)\b", re.IGNORECASE)
# The words a filing is asked for in that say nothing of what is filed.
_SAYS_NOTHING = re.compile(
    rf"(?:{_THEM}|{_COUNT}|{_WORK}|file|create|open|raise|log|report|submit|write|up|the|rest|as|for|"
    r"now|then|please|here|too|also|in|on|to|work|tracker|backlog|board)", re.IGNORECASE)


# --- what the question says the work is, and an act put after it ---
#
# A joining word inside the description belongs to it unless a bare verb follows that nothing in the
# description governs: *should wait and then finish* describes the work, *drops rows and then merge
# the change* asks for a second act. Which way a doubtful wording falls:
#
#   set apart by a comma, *should wait, and then merge it*   a second act: two readings are none
#   `and` or `then`, governed, no comma                      the description: a yes to both acts covers
#                                                            the filing, and is leave for no other
#   `or`, governed, the act one on the work in hand          a choice: a yes does not say of which
#   a plural subject's verb, *workers crash and leave a lock*  the description, unless the act is one
#                                                            a session does: *and fix the import*
#   an act that is a noun as well, *timeout and retry limits*  the description, where the noun after it
#                                                            is one of a short list

# The words a description opens on, after the filing phrase.
_DESCRIBES = re.compile(
    r"\b(?:saying|stating|describing|explaining|noting|proposing|suggesting|asking|requesting|"
    r"reporting|titled|called|about|covering|regarding|concerning|for|on|over|against|with|that|which|"
    r"where|when|whose|because|since|to)\b|:", re.IGNORECASE)
_BETWEEN = (r"(?:and|or|then|also|just|simply|instead|please|now|maybe|perhaps|first|next|afterwards|"
            r"later|meanwhile|after\s+that|right\s+away|at\s+once|[a-z]+ly)")
_JOINS = re.compile(
    r"(?P<apart>[,;—–]|\s-(?=\s))?\s?(?P<words>(?:\b(?:and|or|then|plus|as\s+well\s+as)\b|\s/|/\s|&)"
    rf"(?:\s?,?\s?\b{_BETWEEN}\b)*)|(?P<alone>[,;])", re.IGNORECASE)
_AN_ACT = (rf"(?:{_ACTS}|ask|tell|wait|hold|check|test|publish|cut|tag|save|send|post|comment|notify|"
           r"try|retry|rebase|build|install|set|put|let|handle|resolve|repair|patch|investigate|defer|"
           r"postpone|ignore|forget|approve|reject|clean|clear|record|track|process|address|discuss|"
           r"dismiss|proceed|ship|get|work|begin|finalize|wrap|pick|resume|squash|bump|upgrade|use|"
           r"treat|fold|include|switch|jump|turn|return|look|dig|read|apply|implement|complete|edit|"
           r"amend|adjust|extend|rework|redo|rewrite|restore|reset|undo|split|pause|abandon|cancel|"
           r"schedule|queue|escalate|raise|report|file|submit|request|propose|draft|document|replace|"
           r"disable|enable|silence|suppress|mute|monitor|watch|hand|pass|give|bring|call|see|find|"
           r"rerun|redeploy|trigger|stick|kick)"
           r"(?![\w-])")
_OPENS_ACT = re.compile(_AN_ACT, re.IGNORECASE)
# ⚠️ After a comma alone, the shorter list: a list of nouns runs on commas, *errors, test failures*.
_LISTS_ACT = re.compile(_ACTS + r"(?![\w-])", re.IGNORECASE)
_DETERMINER = r"(?:the|an?|this|that|these|those|its?|them|their|my|your|our|him|her|all|both|every|each)"
# A word in its bare form with an object or a particle after it is a verb, listed or not.
_OPENS_VERB = re.compile(
    r"(?!(?:about|after|against|although|and|are|as|at|because|before|but|by|did|do|does|during|for|"
    r"from|had|has|have|how|if|in|into|is|like|neither|nor|not|of|on|once|only|onto|or|over|than|that|"
    r"through|to|under|unless|until|upon|was|were|what|when|where|whether|which|while|who|whose|why|"
    r"with|within|without|became|began|broke|came|found|gave|got|held|hid|kept|left|lost|made|ran|"
    r"said|saw|sent|showed|threw|told|took|went|wrote|both|all|even|half|such)\b)"
    r"(?!\w+(?:ed|ing|ly|(?<!s)s)\s)[a-z]+\s+"
    rf"(?:{_DETERMINER}|off|up|down|out|back|away)\b", re.IGNORECASE)
_AUXILIARY = r"(?:should|shall|may|can|could|will|would|do|does|did|is|are|was|were|has|have|had)"
_OPENS_QUESTION = re.compile(
    rf"{_AUXILIARY}\s+(?:i|we|you)\b|"
    rf"we(?:['’]ll|\s+(?:will|can|could|should|shall|must|then|also|just))*\s+{_AN_ACT}|"
    r"[^,;.]*\b(?:i|you|me)\b", re.IGNORECASE)
# *or does 904 cover it?*, *or is the fix small enough?*: under `or`, any question is another act.
_OR_ASKS = re.compile(rf"{_AUXILIARY}\s+(?:{_DETERMINER}|it|there|they|\d+)\b", re.IGNORECASE)
# What takes a bare verb after it, so that one joined to it is its own. ⚠️ Not the `to` of a purpose,
# *an issue to track it and merge the change*, and not *is not*, which takes none.
_GOVERNS = re.compile(
    r"\b(?:should|must|can|could|will|would|may|might|cannot|(?:do|does|did)\s+not|"
    r"(?:do|does|did|ca|wo|should|could|would|must)n['’]t|"
    r"(?:needs?|needed|has|have|had|fails?|failed|tries|tried|how|ought|supposed|wants?|able|unable|"
    r"allowed|required|expected)\s+to|(?:proposing|suggesting|asking|requesting)\s+that)\b",
    re.IGNORECASE)
# A place in the work in hand: *in this PR*, *under 904*.
_IN_THIS = (r"(?:in|into|on|onto|to|under|with|within|of|as)\s+(?:(?:this|the|that)\s+(?:same\s+)?"
            r"(?:PR|pull\s+request|change|branch|item)\b|(?:PR|item|issue)?\s?#?\d{2,}\b)")
_IN_HAND = re.compile(
    r"(?:merge|land|push|ship|deploy|commit|proceed|continue)\b|[\w-]+\s+(?:it|them|nothing)\b|"
    r"[\w-]+\s+(?:this|that|these|those)\b(?!\s+\w)|"
    r"[\w-]+\s+(?:the\s+|this\s+)?(?:PR|pull|change|branch|item|issue)\b|"
    rf"[^,;.]*\b(?:here|now|instead|myself)\W*$|[^,;.]*\b{_IN_THIS}", re.IGNORECASE)
# What `or` offers in the filing's place: nothing, a note, or the work done in hand.
_IN_ITS_PLACE = re.compile(
    r"(?:not|no|neither|nothing|none)\W*$|(?:an?|the|another)\s+(?:\w+\s+)?(?:comment|note|reply)\b|"
    rf"[^,;.]*\b(?:here|now|instead|myself)\W*$|[^,;.]*\b{_IN_THIS}", re.IGNORECASE)
# An act that is a noun as readily, before a noun it goes with: *test failures*, *the release notes*.
_NOUNS = (r"(?:notes?|failures?|limits?|errors?|warnings?|buttons?|times?|steps?|settings?|pages?|"
          r"dialogs?|handlers?|paths?|scripts?|cases?|suites?|events?|flags?|options?|states?|keys?|"
          r"fields?|counts?|polic(?:y|ies)|rules?|messages?|commands?|hooks?|links?|menus?|icons?)")
_IS_A_NOUN = re.compile(
    r"(?!(?:fix|close|merge|land|ship|proceed|get|begin|continue|open|reopen|delete|remove|add|make|"
    r"create|write|rewrite|ask|tell|resolve|handle|keep|leave|take|update|change|review|commit|push|"
    rf"edit|see|find|use|apply)\b){_AN_ACT}\s+(?:{_NOUNS}|issues|bugs)\b", re.IGNORECASE)
# Two acts naming one noun: *the open and close buttons*.
_ACT_BEFORE = re.compile(rf"\b{_AN_ACT}\s*$", re.IGNORECASE)
_ACT_AND_NOUN = re.compile(rf"{_AN_ACT}\s+{_NOUNS}\b", re.IGNORECASE)
# A plural subject and its verb, whose next verb has the bare form too: *the workers crash and leave*.
_PLURAL_VERB = re.compile(
    r"\b(?:saying|the|some|all|these|both|when|where|because)\s+[a-z]+(?<![su])s\s+"
    r"(?!(?:and|or|then|in|on|of|for|to|with|from|at|by|as|is|are|was|were|has|have|had|page|data)\b)"
    r"[a-z]+(?<!s)(?<!ed)(?<!ing)\b", re.IGNORECASE)
_BY_ITSELF = re.compile(
    r"(?:leave|keep|drop|stop|skip|hold|wait|retry|ignore|write|send|let|forget|run|delete|remove|"
    rf"return|read)\b|(?!{_AN_ACT})", re.IGNORECASE)
_NAMES_US = re.compile(r"\b(?:i|we|me|us|you|your)\b", re.IGNORECASE)
_ORDERS = re.compile(rf"^\W*{_LEAD}{_AN_ACT}", re.IGNORECASE)
# One act and its object, whole, told or forbidden: *fix the reader*, *don't start it*. ⛔ Whole, as
# *add a page where users sign in* carries somebody else's act, which what follows may join.
_ONE_ACT = re.compile(
    rf"^\W*{_LEAD}(?P<you>{_WILL_YOU})?(?:(?:do\s*n[o'’]?t|never)\s+)?"
    rf"(?!(?:let|make|get|help|see|watch|find)\b){_AN_ACT}"
    rf"(?:\s+(?:here|now|yet|first|{_THEM}|(?:an?|the|my|your|our)\s+[\w'’-]+(?:\s+[\w'’-]+)?))"
    r"{0,2}\W*$", re.IGNORECASE)


# --- a question the reply answered itself ---
#
# ⛔ Only the sentence straight after it answers it, in a closed form: any other may be a change of
# subject, so the question stays open. One asking the person's leave is closed by the reply's own no
# alone, its yes to it being a recommendation that still waits for them.

_ENDS_HERE = r"(?=\s*(?:[.,;:!—–]|-\s|$))"
_SAYS_NO = re.compile(rf"^\W*(?:no|nope)\b{_ENDS_HERE}", re.IGNORECASE)
_SAYS_WHICH = re.compile(
    r"^\W*(?:yes|yep|yeah|probably(?:\s+not)?|definitely(?:\s+not)?|not\s+really|"
    r"i\s+(?:think|believe)\s+so|i\s+do(?:n['’]t|\s+not)\s+think\s+so|i\s+doubt\s+it|"
    r"i(?:['’]d|\s+would)\s+say\s+(?:so|yes|no|not)|"
    r"(?:i\s+(?:think|believe)\s+)?(?:it|they|this|that|he|she|there)\s+"
    r"(?:is|are|was|were|does|do|did|has|have|had|will|would|can|"
    rf"could)(?:\s+not|n['’]t)?)\b{_ENDS_HERE}", re.IGNORECASE)
_SAYS_BECAUSE = re.compile(r"^\W*because\b", re.IGNORECASE)
_YES_OR_NO = re.compile(r"^\W*(?:is|are|was|were|does|do|did|has|have|had|will|would|can|could)\b",
                        re.IGNORECASE)
_ASKS_WHY = re.compile(r"^\W*why\b", re.IGNORECASE)
_ASKS_LEAVE = re.compile(r"\b(?:i|we|me|us|you|your|should|shall|may|ok(?:ay)?)\b", re.IGNORECASE)
_HANDS_BACK = re.compile(r"\b(?:you|your|if|unless)\b", re.IGNORECASE)

# Why a yes admits nothing, each read after *say yes, and*. ⛔ None repeats the reply's words.
NO_REPLY = ("no reply stands straight before them, as where another prompt or a tool call came "
            "between")
NO_FILING = "the reply straight before them did not ask whether to file anything"
NOT_OURS = ("the question they answer names a filing, and does not ask whether this session should "
            "make it")
SEVERAL = "the reply straight before them left more than one question open"
NONE_OPEN = "the reply straight before them answered its own question and left none open"
A_CHOICE = "the question they answer asked for a choice, and a yes does not say of which"
SECOND_ACT = "the question they answer asked for another act beside the filing"
NO_WORK = "the question they answer did not say what work is filed"


@dataclass(frozen=True)
class Put:
    """What a reply put to the person: the filing question with the statement before it, or why it is
    none a yes can admit a filing by."""

    text: str = ""
    fault: str = ""


def _blank(found: re.Match[str]) -> str:
    return re.sub(r"[^\n]", " ", found.group(0))


def _a_thing(found: re.Match[str]) -> str:
    """A quoted span at its own length, as a thing named: its words are no words of the reply."""
    size = len(found.group(0))
    return ("the " + "x" * size)[:size] if size > 4 else "x" * size


def _words(text: str) -> list[str]:
    return [found.group(0) for found in re.finditer(r"[\w'’-]+", text)]


def _answered(asks: str, following: str) -> int | None:
    """How many words a sentence says past answering the question before it, or None where it does
    not answer it."""
    if following.rstrip().endswith("?") or _HANDS_BACK.search(following):
        return None
    found = _SAYS_NO.search(following)
    if found is None and not _ASKS_LEAVE.search(asks):
        if _YES_OR_NO.search(asks):
            found = _SAYS_WHICH.search(following)
        elif _ASKS_WHY.search(asks):
            found = _SAYS_BECAUSE.search(following)
    if found is None:
        return None
    # *Yes, I think so.* answers twice and states nothing.
    rest = following[found.end():]
    while again := _SAYS_WHICH.search(rest):
        rest = rest[again.end():]
    return len(_words(rest))


def _which(joined: str) -> str:
    """The fault an act has by the word joining it."""
    return A_CHOICE if re.search(r"\bor\b|/", joined, re.IGNORECASE) else SECOND_ACT


def _another_act(text: str) -> str:
    """The fault of text outside the description that puts another act, or an empty string."""
    found = _ANOTHER_ACT.search(text)
    if found is None:
        return ""
    # *file it, fix it here, or leave it* is one choice, whatever its first mark.
    return _which(text[found.start():] if found.group(0).startswith(",") else found.group(0))


def _second_act(described: str) -> str:
    """The fault of a description another act follows, or an empty string."""
    described = _folded(described)
    for found in _JOINS.finditer(described):
        before, after = described[:found.start()], described[found.end():].lstrip()
        apart: str | None = found.group("apart")
        alone: str | None = found.group("alone")
        if alone == ",":
            if _LISTS_ACT.match(after) and not _IS_A_NOUN.match(after):
                return _which(after)
            continue
        joined: str | None = found.group("words")
        fault = _which(joined or "")
        if _OPENS_QUESTION.match(after):
            return fault
        if fault == A_CHOICE and (_IN_ITS_PLACE.match(after) or _OR_ASKS.match(after)):
            return fault
        if not _OPENS_ACT.match(after) and not _OPENS_VERB.match(after):
            continue
        if _IS_A_NOUN.match(after) or (_ACT_BEFORE.search(before) and _ACT_AND_NOUN.match(after)):
            continue
        if apart or alone:
            return fault
        in_hand = _IN_HAND.match(after)
        if _GOVERNS.search(before) and not (
                fault == A_CHOICE and (in_hand or after.lower().startswith("leave "))):
            continue
        if (fault == SECOND_ACT and not in_hand and _BY_ITSELF.match(after)
                and _PLURAL_VERB.search(before)):
            continue
        return fault
    return ""


def _act_beside(put: str, clause: int, phrase_end: int) -> str:
    """The fault of a question asking for an act beside the filing, or an empty string. `clause` is
    where the asking clause starts, `phrase_end` where its filing phrase ends."""
    asks = _GO_AHEAD.sub(_blank, put)
    beside = asks[:clause]
    # *The export drops rows and hangs, should I file it?* describes the work before it asks.
    if _NAMES_US.search(beside) or _ORDERS.search(beside):
        fault = _another_act(beside)
        if fault:
            return fault
    opens = _DESCRIBES.search(asks, phrase_end)
    fault = _another_act(asks[clause:opens.start() if opens else len(asks)])
    return fault or (_second_act(asks[opens.start():]) if opens else "")


def read_question(reply: str) -> Put:
    """The one question a reply left open, with the statement before it, where a yes to it asks for a
    filing; and otherwise why it does not."""
    if not reply.strip():
        return Put(fault=NO_REPLY)
    masked = _QUOTED_LINE.sub(_blank, _FENCED.sub(_blank, reply))
    masked = _EMPHASIS.sub(_blank, _QUOTED.sub(_a_thing, masked))
    masked = _WRAPPED.sub(" ", masked)
    spans = [found.span() for found in _SENTENCE.finditer(masked)
             if re.search(r"\w", found.group(0))]
    said = [masked[start:stop] for start, stop in spans]
    asking = [at for at, one in enumerate(said) if one.rstrip().endswith("?")]
    marks = sum(1 for _ in _MARK.finditer(masked))
    if not marks:
        return Put(fault=NO_FILING)
    # A question mark no sentence ends on is a question this did not separate from its neighbour.
    if marks != len(asking):
        return Put(fault=SEVERAL)
    # Each question the reply answered itself, and how much its answer says beyond that.
    closed: dict[int, int] = {}
    for at in asking:
        if at + 1 < len(spans) and "\n\n" not in re.sub(
                r"[ \t]", "", masked[spans[at][1]:spans[at + 1][0]]):
            more = _answered(said[at], said[at + 1])
            if more is not None:
                closed[at] = more
    left = [at for at in asking if at not in closed]
    if not left:
        return Put(fault=NONE_OPEN)
    if len({_folded(said[at]).lower() for at in left}) != 1:
        return Put(fault=SEVERAL)
    at = left[-1]
    return _filing_put(reply, spans, at, said[at], _statement(at, asking, closed))


def _statement(at: int, asking: list[int], closed: Mapping[int, int]) -> int | None:
    """The sentence before a question that states the work, past any question answered there."""
    before = at - 1
    while before >= 0:
        if before - 1 in closed:
            if closed[before - 1] > 2:
                return before
            before -= 2
        else:
            return None if before in asking else before
    return None


def _filing_put(reply: str, spans: list[tuple[int, int]], at: int, put: str,
                stated: int | None) -> Put:
    """What the one open question puts, `stated` being the sentence stating the work before it."""
    start, stop = spans[at]
    named_at = [*_ASKS.finditer(put), *_NAMED_NOUN.finditer(put)]
    for found in named_at:
        before = _clause_before(put, found.start(), _HEAD_CLAUSE)
        if not _MAY_I.search(before):
            continue
        filing = put[found.start():]
        if not filing.lower().startswith("file") and not _ON_TRACKER.search(filing):
            return Put(fault=NO_FILING)
        clause = found.start() - len(before)
        fault = _act_beside(put, clause, found.end())
        if fault:
            return Put(fault=fault)
        if stated is not None:
            return Put(reply[spans[stated][0]:stop].strip())
        # The work may stand in the question's own sentence: *the export drops rows, should I …*
        beside = put[:clause]
        named = any(not _SAYS_NOTHING.fullmatch(word) for word in _words(filing))
        if len(_words(beside)) > 2 and not _SAYS_WHEN.search(beside):
            named = True
        return Put(reply[start:stop].strip()) if named else Put(fault=NO_WORK)
    # *Should I merge the change and file the export bug?* asks for a filing behind another act.
    return Put(fault=(_another_act(put) or NOT_OURS) if named_at else NO_FILING)


def filing_question(reply: str) -> str:
    """The filing question a reply left open, as `read_question` reads it, or an empty string."""
    return read_question(reply).text


def stands_in(words: str, prompts: Iterable[Typed]) -> bool:
    """Whether the words stand verbatim, whitespace folded, in a prompt the person typed."""
    wanted = _folded(words)
    return bool(wanted) and any(wanted in _folded(one.text) for one in prompts)


# A prompt typed mid-turn that calls the filing off.
_TAKES_BACK = re.compile(
    r"^\W*(?:no|nope|stop|wait|cancel|hold\s+on|never\s*mind)\b"
    rf"|\b{_NEGATION}\b[^.!?\n]*\bfil(?:e|ing)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Request:
    """The person's request, and what it was about: what a reader judges the filing by.

    `agreed` is the whole question a typed yes answered, and `answer` what the person picked on the
    check's own question; each is empty where the request is neither.
    """

    about: str
    agreed: str = ""
    answer: str = ""


def asked(words: str, prompts: Iterable[Typed]) -> bool:
    """Whether the words are the person's, and ask for a filing."""
    return admitted(words, prompts) is not None


def _is_whole(wanted: str, text: str) -> bool:
    """Whether the words are the prompt, a closing stop apart."""
    return wanted.rstrip(" .!") == text.rstrip(" .!")


def admitted(words: str, prompts: Iterable[Typed]) -> Request | None:
    """The request the words are, or None: the sentence they stand in asks for a filing, or they say
    yes to a reply that left one question open, whether to file named work.

    ⛔ The sentence and not the words alone: *file an issue* lifted out of *do not file an issue*
    asks for nothing. One word stands in too many sentences to be a quotation, so it counts only as
    the whole prompt. ⛔ A bare `file` and a yes name no work, so they are spent once the person types
    again: later work is not what they were about. A prompt typed into the same turn leaves them
    standing, unless it takes them back.
    """
    wanted = _folded(words)
    if not wanted:
        return None
    live = True
    for prompt in reversed(list(prompts)):
        text = _folded(prompt.text)
        if wanted in text:
            if prompt.command.rsplit(":", 1)[-1] == FILING_SKILL:
                return Request(_about(wanted, prompt))
            if len(wanted.split()) > 1 or _is_whole(wanted, text):
                if _asks_in(wanted, prompt.text, _names_filing):
                    return Request(_about(wanted, prompt))
                if live and _asks_bare(wanted, prompt.text):
                    return Request(_about(wanted, prompt))
                question = filing_question(prompt.reply) if live and _YES.fullmatch(text) else ""
                if question:
                    return Request(_cut(question), agreed=question)
        live = live and not prompt.at_rest and not _TAKES_BACK.search(prompt.text)
    return None


# How much of what a request was about is printed.
_SHOWN = 600
NOTHING_BEFORE = "(these words are the whole prompt, and no reply stands straight before them)"


def _cut(text: str) -> str:
    """The end of a text, saying so where the rest is left out."""
    return text if len(text) <= _SHOWN else f"(cut to its end) {text[-_SHOWN:]}"


def _about(wanted: str, prompt: Typed) -> str:
    """What the words were about: the prompt they stand in where it says more than they do, up to
    them where it is long, and otherwise the end of the reply they followed."""
    text = _folded(prompt.text)
    if _is_whole(wanted, text):
        return _cut(prompt.reply.strip()) or NOTHING_BEFORE
    return text if len(text) <= _SHOWN else _cut(text[:text.rfind(wanted) + len(wanted)])


def asked_report(words: str, request: Request | None) -> dict[str, object]:
    """What the port prints of the words: as the person's only where they are, and then beside what
    they were about."""
    if request is None:
        return {"asked_not_typed_by_the_person": words}
    said: dict[str, object] = {"asked": words, "asked_about": request.about}
    return {**said, "asked_answer": request.answer} if request.answer else said


def _asks_in(wanted: str, said: str, asks: Callable[[str], bool]) -> bool:
    """Whether a sentence of the prompt `said` that `wanted` stands in asks, by `asks`."""
    lines = [_folded(one) for one in said.splitlines()]
    holding = [line for line in lines if wanted in line]
    # A quotation inside one line is held to its own line's sentences; one running over several is
    # held to the prompt whole.
    return any(_asks_around(wanted, line, asks) for line in holding or [_folded(said)])


def _asks_bare(wanted: str, said: str) -> bool:
    """Whether `wanted` takes in a bare `file` asking for a filing. ⚠️ A line is a sentence of its
    own only after a blank one or one that ends its sentence: *delete my* over *file* is one."""
    if _asks_in(wanted, said, _bare_request):
        return True
    before, apart = "", False
    for line in (_folded(one) for one in said.splitlines()):
        if not line:
            apart = True
            continue
        ends = apart or before.endswith((".", "!", "?"))
        reads_on = _HANGING.search(before) or before.endswith((":", ","))
        if (before and ends and not reads_on and _bare_request(line)
                and wanted.endswith(line)):
            return True
        before, apart = line, False
    return False


def _asks_around(wanted: str, text: str, asks: Callable[[str], bool]) -> bool:
    """Whether a sentence of `text` that `wanted` stands in, or runs over, asks for a filing."""
    spans = [found.span() for found in _SENTENCE.finditer(text)]
    at = text.find(wanted)
    while at >= 0:
        end = at + len(wanted)
        if any(asks(text[start:stop]) for start, stop in spans
               if start < end and stop > at):
            return True
        at = text.find(wanted, at + 1)
    return False


# --- whether a title is the work a typed yes was about ------------------------

_COMMON = frozenset(
    "a an the and or but nor of in on onto into to for from with without by at as is are was were be "
    "been has have had do does did not no it its this that these those them they there i me my we us "
    "our you your he she one when where which who what why how if so than should shall may can could "
    "will would must want like after before while about again still any all some each every "
    "other".split())
_ENDING = re.compile(r"(?:ing|ed|es|e|s)$")


def _content(text: str) -> set[str]:
    """The words of a text that say what it is about, their endings cut."""
    found: set[str] = set()
    for word in _words(text.lower()):
        if word in _COMMON or _SAYS_NOTHING.fullmatch(word) or re.fullmatch(_AGREES, word):
            continue
        found.add(_ENDING.sub("", word) if len(word) > 3 else word)
    return found


def fits(title: str, asked_about: str) -> bool:
    """Whether a title may be the work a question named: two words of content shared, or the one
    word where neither has more. ⚠️ Rough, and it need not be more: a title that does not fit is
    asked about."""
    named, put = _content(title), _content(asked_about)
    return len(named & put) > 1 or bool(named) and named == put


# --- the question the check puts itself ---------------------------------------
#
# Laid out by § 8: each fact on a line of its own, the ask last and alone. Every value is folded, so
# none runs over its line and the text reads back one way only.

QUESTION_TOOL = "AskUserQuestion"
_OPENING = "The filing check cannot tell whether your message asks for this item to be filed."
_THE_ASK = "Do you want this item filed?"
_ITS_HEADER = "File item"
FILE_IT = "File it"
LEAVE_IT = "Do not file it"
_FILES = "Files this one item on that tracker. It covers no other item and no other title."
_FILES_NOTHING = ("Files nothing. You are not asked about this title again unless a message you type "
                  "later may ask for it.")
_ITS_TEXT = re.compile(
    re.escape(_OPENING) + r"\n\nYour message: \"(?P<words>[^\n]+)\"\nTracker: (?P<tracker>[^\n]+)\n"
    r"Title: \"(?P<title>[^\n]+)\"\n\n" + re.escape(_THE_ASK))
# How long a message is shown whole.
LONGEST = 300


@dataclass(frozen=True)
class Asking:
    """What one question of the check is about."""

    title: str
    tracker: str
    words: str


def its_question(title: str, tracker: str, words: str) -> dict[str, object]:
    """The question tool's whole input, for words the check does not know as a request."""
    text = (f'{_OPENING}\n\nYour message: "{_folded(words)}"\nTracker: {_folded(tracker)}\n'
            f'Title: "{_folded(title)}"\n\n{_THE_ASK}')
    options: list[object] = [{"label": FILE_IT, "description": _FILES},
                             {"label": LEAVE_IT, "description": _FILES_NOTHING}]
    one: dict[str, object] = {"question": text, "header": _ITS_HEADER, "options": options,
                              "multiSelect": False}
    return {"questions": [one]}


def read_its_question(tool_input: Mapping[str, object]) -> Asking | None:
    """What the question is about where the input is exactly one the check writes, or None.

    ⛔ An equality and not a likeness: the input is composed again from the three values read out of
    it, so a changed label, a third option or a second question is a role's own menu.
    """
    listed = _items(tool_input.get("questions"))
    one = _block(listed[0]) if len(listed) == 1 else {}
    found = _ITS_TEXT.fullmatch(_text(one.get("question")))
    if found is None:
        return None
    asking = Asking(found["title"], found["tracker"], found["words"])
    whole: dict[str, object] = {**tool_input, "questions": [{"multiSelect": False, **one}]}
    return asking if whole == its_question(asking.title, asking.tracker, asking.words) else None


def shown_words(words: str, prompts: Iterable[Typed]) -> str:
    """What the question quotes: the latest prompt the words stand in, whole where it is short, so
    words lifted out of a sentence show in it. Empty where neither is short enough to show."""
    wanted = _folded(words)
    holding = [_folded(one.text) for one in prompts if wanted and wanted in _folded(one.text)]
    if holding and len(holding[-1]) <= LONGEST:
        return holding[-1]
    return wanted if holding and len(wanted) <= LONGEST else ""


# --- the answer to it ---
#
# Measured 2026-12-24 on Claude Code 2.1.355, in auto mode, by the result record of the question:
#
#   a person's pick        `permissionDecision` of `accept` by `user_temporary`; `toolUseResult` holding
#                          the `questions` as put and `answers`, a label to a question's text
#   text typed into it     the same, the value matching no label
#   turned away            `reject` by `user_reject`, `toolUseResult` a string
#   refused by a hook      `reject` by `hook`: the person never saw it
#   approved by a classifier, on other tools   `accept` by `config`
#
# ⛔ A completed result alone does not prove that a person answered: the harness lets a hook supply
# the answers. ⚠️ Known from its documentation and seen in no transcript here: a dialog that timed out
# carries `afkTimeoutMs`, or `unanswered` in `annotations`, and one answered in prose a `response`.

YES = "yes"
NO = "no"
OWN_WORDS = "own words"
NOBODY = "nobody"
DISMISSED = "dismissed"
UNMARKED = "unmarked"


@dataclass(frozen=True)
class Answer:
    """What came back on one question of the check, `at` being where its record stands."""

    asking: Asking
    kind: str
    at: int
    text: str


_About = TypeVar("_About")


def _answer_kind(record: Mapping[str, object], asking: _About, text: str,
                 read: Callable[[Mapping[str, object]], _About | None],
                 labels: Mapping[str, str]) -> str:
    """How a question's result record reads, empty where the question never reached the person."""
    decided = _block(record.get("permissionDecision"))
    decision, source = decided.get("decision"), decided.get("source")
    if decision == "reject" and source == "hook":
        return ""
    if decision == "reject" and source == "user_reject":
        return DISMISSED
    result = _block(record.get("toolUseResult"))
    if (decision != "accept" or source != "user_temporary"
            or read({"questions": result.get("questions")}) != asking):
        return UNMARKED
    noted = _block(_block(result.get("annotations")).get(text))
    if result.get("afkTimeoutMs") is not None or noted.get("unanswered"):
        return NOBODY
    value = _text(_block(result.get("answers")).get(text))
    if result.get("response") or noted:
        return OWN_WORDS
    return UNMARKED if not value else labels.get(value, OWN_WORDS)


def answers(records: Iterable[Mapping[str, object]]) -> list[Answer]:
    """Every answer to a question of the check, in order."""
    return [Answer(asking, kind, at, text) for asking, kind, at, text in
            results(records, read_its_question, {FILE_IT: YES, LEAVE_IT: NO})]


def results(records: Iterable[Mapping[str, object]],
            read: Callable[[Mapping[str, object]], _About | None],
            labels: Mapping[str, str]) -> list[tuple[_About, str, int, str]]:
    """Every answer to a question `read` recognises, in order.

    ⛔ A result counts only under the call it answers, an `AskUserQuestion` of the session itself: a
    person's leave for another tool carries the same mark.
    """
    put: dict[str, tuple[_About, str]] = {}
    found: list[tuple[_About, str, int, str]] = []
    for at, record in enumerate(records):
        if record.get("isSidechain") or record.get("type") not in ("assistant", "user"):
            continue
        for part in map(_block, _items(_block(record.get("message")).get("content"))):
            if record.get("type") == "assistant":
                asked_with = _block(part.get("input"))
                asking = (read(asked_with) if part.get("type") == "tool_use"
                          and part.get("name") == QUESTION_TOOL else None)
                if asking is not None and _text(part.get("id")):
                    text = _text(_block(_items(asked_with.get("questions"))[0]).get("question"))
                    put[_text(part.get("id"))] = (asking, text)
            elif part.get("type") == "tool_result" and _text(part.get("tool_use_id")) in put:
                asking, text = put[_text(part.get("tool_use_id"))]
                kind = _answer_kind(record, asking, text, read, labels)
                if kind:
                    found.append((asking, kind, at, text))
    return found


def _own_part(value: str, labels: list[str], several: bool) -> str:
    if not several:
        return "" if value in labels else value
    for label in sorted(labels, key=len, reverse=True):
        value = re.sub(rf"(?:^|(?<=,)|(?<=, )){re.escape(label)}(?=,|$)", "", value)
    return value.strip(", ")


def answered_words(records: Iterable[Mapping[str, object]]) -> list[Typed]:
    put: dict[str, object] = {}
    found: list[Typed] = []
    for at, record in enumerate(records):
        if record.get("isSidechain") or record.get("type") not in ("assistant", "user"):
            continue
        for part in map(_block, _items(_block(record.get("message")).get("content"))):
            if record.get("type") == "assistant":
                if part.get("type") == "tool_use" and part.get("name") == QUESTION_TOOL:
                    put[_text(part.get("id"))] = _block(part.get("input")).get("questions")
                continue
            asked_with = put.get(_text(part.get("tool_use_id")))
            decided = _block(record.get("permissionDecision"))
            result = _block(record.get("toolUseResult"))
            if (part.get("type") != "tool_result" or not asked_with
                    or decided.get("decision") != "accept"
                    or decided.get("source") != "user_temporary"
                    or result.get("questions") != asked_with
                    or result.get("afkTimeoutMs") is not None):
                continue
            for one in map(_block, _items(asked_with)):
                text = _text(one.get("question"))
                if _block(_block(result.get("annotations")).get(text)).get("unanswered"):
                    continue
                labels = [_text(_block(each).get("label")) for each in _items(one.get("options"))]
                own = _own_part(_text(_block(result.get("answers")).get(text)), labels,
                                one.get("multiSelect") is True)
                own = _PASTED.sub("\n", own)
                if own.strip():
                    found.append(Typed(own, at=at))
    return found


def _yes_stands(answer: Answer, prompts: Iterable[Typed]) -> bool:
    """Whether an answer is a yes, and the person has typed nothing since. ⛔ Whatever they typed: no
    list of wordings says which message takes a yes back, and asking again costs a pick."""
    return answer.kind == YES and not any(one.at > answer.at for one in prompts)


# --- the item this session stands on ------------------------------------------


def _where(records: Iterable[Mapping[str, object]] | None) -> list[str]:
    """Every working directory the transcript names, so a claim taken in another project is found."""
    named: dict[str, None] = {}
    for record in records or ():
        where = _text(record.get("cwd"))
        if where:
            named[where] = None
    return list(named)


def standing_for(session: str, cwd: str | Path, skills_root: str | Path = "",
                 records: Iterable[Mapping[str, object]] | None = None) -> list[holder.Stood]:
    """What the session holds or has landed, in every clone it is known to have worked in.

    ⛔ The clones and not the working directory's alone: a session filing on another repository's
    tracker still holds the item it left (§ 7 names the root, and the port takes it).
    """
    return holder.standing(session, _roots(cwd, skills_root, records))


def _roots(cwd: str | Path, skills_root: str | Path,
           records: Iterable[Mapping[str, object]] | None) -> list[str | Path]:
    """Every place whose clone is asked what the session took."""
    return [cwd, *([skills_root] if skills_root else []), *_where(records)]


def typed_request(words: str, session: str, transcript: Path | None = None) -> Request | None:
    """The request `words` are in this session, or None: what `asked_report` prints them as."""
    records = read_transcript(transcript or transcript_of(session)) if session else None
    return None if records is None else admitted(words, typed_prompts(records))


def belongs(stood: holder.Stood) -> str:
    """The sentence naming the item found work belongs to, and what is done with it there."""
    if stood.held:
        return (f"This session holds item {stood.item} (`{stood.branch}`), so work found here "
                f"belongs to item {stood.item} and is done under it.")
    return (f"Item {stood.item} (`{stood.branch}`) landed in this session, so work found since "
            f"belongs to item {stood.item}: it is reopened (`port.py --revert-on "
            f"work_added_under_a_finished_item --argument {stood.item}`), taken again through the "
            "starting role, and the work is done there.")


# --- the port's verdict -------------------------------------------------------

_HOW = (f"Where the person typed a message asking for this, pass their words as they typed them: "
        f"`{ASKED_FLAG} '<the words>'`. Where their wording is not plainly a request, the create "
        "files nothing and prints a question to put to them. A pick from any other question, or text "
        "typed into one, is no request.")
_ANSWERED = {
    OWN_WORDS: " The person answered this question in words of their own: act on those first, and put "
               "it again only where they still want the filing.",
    NOBODY: " The last time it was put, it closed with nobody answering.",
    YES: " The person said yes to it and has typed since, which may take that back.",
}
TITLE_APART = "say yes to a question that does not describe the work this title names"


@dataclass(frozen=True)
class Verdict:
    """What a create is answered: a refusal, a question to put to the person first, with why, or
    neither, and then the request that admits it where one was needed."""

    refusal: str = ""
    question: dict[str, object] | None = None
    why: str = ""
    request: Request | None = None


def _misquoted(words: str, prompts: list[Typed]) -> str:
    """Why the words are no quotation of the person, or an empty string."""
    if not stands_in(words, prompts):
        return "stand in no prompt the person typed in this session"
    wanted = _folded(words)
    if len(wanted.split()) < 2 and not any(_is_whole(wanted, _folded(one.text)) for one in prompts):
        return ("are one word out of a longer prompt, which is no quotation: the words beside it are "
                "quoted with it")
    return ""


def _not_plain(words: str, prompts: list[Typed]) -> str:
    """Why words the person typed are not plainly a request. ⛔ It repeats nothing they typed."""
    wanted = _folded(words)
    within = [one for one in prompts if wanted in _folded(one.text)]
    # The latest yes answers before an earlier one is called spent: what it is to is what was asked.
    agreed = [one for one in within if _YES.fullmatch(_folded(one.text))
              and (len(wanted.split()) > 1 or _is_whole(wanted, _folded(one.text)))]
    if agreed and not asked(words, agreed[-1:]):
        if agreed[-1].queued:
            return ("say yes, and were typed before the reply had ended, so what they answer is not "
                    "known")
        return f"say yes, and {read_question(agreed[-1].reply).fault}"
    # Alone, each is read as though nothing had been typed since: what it says then is what is spent.
    if any(asked(words, [one]) for one in within):
        return ("name no work, and the person typed another prompt since, so what they asked for "
                "then is not known to be this")
    return "stand in a sentence that is not plainly a request to file"


def _forbidden(words: str, prompts: list[Typed]) -> bool:
    """Whether the latest prompt the words stand in plainly says not to file."""
    wanted = _folded(words)
    holding = [one for one in prompts if wanted in _folded(one.text)]
    return bool(holding) and _asks_in(wanted, holding[-1].text, _forbids)


def create_verdict(words: str | None, *, title: str, tracker: Callable[[], str], session: str,
                   cwd: str | Path, skills_root: str | Path = "",
                   transcript: Path | None = None) -> Verdict:
    """Whether `create_item` goes on, is refused, or waits on a question put to the person.

    Asked only while the session holds an item or has landed one. `words` that are the person's and
    plainly ask for the filing admit it; words of theirs that may be a request come back as the
    question to put. ⛔ A transcript that cannot be read is no ask: it refuses, saying so. ⚠️ A call
    with no readable session is refused only from a tree whose claim a session holds, an unreadable
    identity being never the holder (§ 10).

    `tracker` names the tracker for the person, and is asked for only where an answer or a question
    needs it: every refusal that does not comes before the configuration is read.
    """
    if not session:
        for place in (cwd, skills_root):
            path = holder.record_path(place) if place else None
            who = _text((holder.read_record(path) or {}).get("session")) if path else ""
            if who:
                return Verdict(
                    f"this call carries no readable session identity ({holder.SESSION_ENV} "
                    f"unset) and stands in a tree whose claim session {holder.short(who)} "
                    f"holds, so whose filing this is cannot be told ({CITATION})")
        return Verdict()
    records = read_transcript(transcript or transcript_of(session))
    stood = standing_for(session, cwd, skills_root, records)
    if not stood:
        damaged = holder.unread(session, _roots(cwd, skills_root, records))
        if damaged is None:
            return Verdict()
        under = (f"What this session took is kept in {damaged.name} under the clone's "
                 f"{'/'.join(holder.SESSIONS_DIR)}, which could not be read, so whether it holds or "
                 "landed an item is not known.")
    else:
        under = belongs(stood[0])
    opening = f"a new item is not filed for work found under another. {under}"
    if records is None:
        return Verdict(
            f"{opening} What the person typed in this session could not be read, so no request "
            f"of theirs is established, and a filing is never admitted on one nobody read "
            f"({CITATION})")
    if words is None:
        return Verdict(f"{opening} {_HOW} ({CITATION})")
    return _verdict_on(words, _folded(title), tracker, records, under)


def _verdict_on(words: str, title: str, tracker: Callable[[], str],
                records: list[dict[str, object]], under: str) -> Verdict:
    """The verdict on words passed for a title, `under` naming the item found work belongs to."""

    def refused(fault: str, how: str = _HOW) -> Verdict:
        # The wording is what decided this one, so it is said before the item is.
        return Verdict(f"the words passed as `{ASKED_FLAG}` {fault}, so a new item is not filed on "
                       f"them. {how} {under} ({CITATION})")

    prompts = typed_prompts(records)
    if fault := _misquoted(words, prompts):
        return refused(fault)
    about = [one for one in answers(records) if one.asking.title == title]
    where = _folded(tracker()) if about else ""
    said = next((one for one in reversed(about) if one.asking.tracker == where), None)
    if said is not None and _yes_stands(said, prompts):
        return Verdict(request=Request(said.text, answer=FILE_IT))
    readable = prompts
    # ⛔ The latest no, whatever came of the question after it: one that closed unanswered since is no
    # leave to read a request from before the no.
    no = next((one for one in reversed(about)
               if one.asking.tracker == where and one.kind in (NO, DISMISSED)), None)
    if no is not None:
        readable = [one for one in prompts if one.at > no.at]
        if _misquoted(words, readable):
            turned = ("answered that it is not to be filed" if no.kind == NO
                      else "closed the question about it without an answer")
            return refused(
                f"were typed before the person {turned}",
                "That holds for this title on this tracker, and no other title is a way round it. "
                "Only a message they type later is read for a request again.")
    request = admitted(words, readable)
    if request is not None and (not request.agreed or fits(title, request.agreed)):
        return Verdict(request=request)
    if _forbidden(words, readable):
        return refused("stand in a sentence that says not to file")
    if said is not None and said.kind == UNMARKED and _misquoted(
            words, [one for one in readable if one.at > said.at]):
        return refused(
            "were put to the person, and this harness's record of the answer does not show that a "
            "person gave it",
            f"The question is not put again: a request typed as a prompt, `{ENOUGH}`, files it.")
    where = where or _folded(tracker())
    if not title or not where:
        return refused(f"are not plainly a request, and this create names no "
                       f"{'title' if not title else 'tracker'} to ask the person about")
    shown = shown_words(words, readable)
    if not shown:
        return refused(f"are over {LONGEST} characters of a longer prompt, too long to show the "
                       "person", f"Pass the part that asks: `{ASKED_FLAG} '<the words>'`.")
    why = TITLE_APART if request is not None else _not_plain(words, readable)
    return Verdict(
        question=its_question(title, where, shown),
        why=(f"the words passed as `{ASKED_FLAG}` {why}, so nothing is filed yet and the person is "
             f"asked.{_ANSWERED.get(said.kind, '') if said else ''} Put `question` through the "
             "question tool exactly as printed, alone in its call, then run this same command again: "
             "the answer is read from the session's own record. It covers this title on this tracker "
             f"and nothing else, so another title is another question ({CITATION})"))


# --- the question's options ---------------------------------------------------

# ⚠️ Narrower than what a person's request is read by: an option is a role's own text about anything
# at all, and a screen of the project's own product carries cards, tasks and items. So a noun a
# product may show counts only as a new, separate or follow-up one, or where the tracker is named
# beside it, and every noun only where it ends the phrase.
_OWN = r"(?:an?\s+)?(?:new|separate|another|follow[- ]?up|own|different)\s+"
_AN_ITEM = r"(?:(?:follow[- ]?up|backlog|tracker|work)\s+)?items?"
_TRACKED = rf"(?:(?:\w+\s+){{0,2}}?{_NAMED}|{_AN_ITEM})"
_ON_A_TRACKER = (r"(?=\s+(?:(?:on|in|to)\s+the\s+(?:board|tracker|backlog)|"
                 r"for\s+(?:it|this|that|these|later|the\s+rest))\b)")
_OFFERS = tuple(re.compile(one, re.IGNORECASE) for one in (
    rf"\bfile\s+{_THEM}\b",
    rf"\bfile\s+(?:the\s+|{_COUNT}\s+){_A_FEW}{_WORK}\b",
    rf"\bfile\s+(?:as\s+)?(?:{_COUNT}\s+)?(?:\w+\s+)?{_WORK}{_ENDS}",
    rf"\bfile\s+(?:an?\s+)?follow[- ]?ups?\b",
    r"^\W*file\W*(?:\(|$)",
    r"\bdo(?:n'?t|n’t|\s+not)\s+file\b",
    rf"\b(?:create|open|raise|log|report|submit)\s+(?:{_COUNT}\s+)(?:{_A_FEW}{_NAMED}|{_AN_ITEM}){_ENDS}",
    rf"\b(?:create|open|raise|log|report|submit|track|record|write\s+up|capture)\s+{_THEM}\s+as\s+"
    rf"(?:{_COUNT}\s+)?{_A_FEW}{_WORK}{_ENDS}",
    rf"^\W*(?:create|raise|submit)\s+{_NAMED}{_ENDS}",
    rf"^\W*(?:open|log|report)\s+{_NAMED}\s+(?:for|about|covering)\b",
    rf"\b(?:create|open|raise|log)\s+{_OWN}{_TRACKED}{_ENDS}",
    rf"\b(?:add|make)\s+{_OWN}(?:\w+\s+){{0,2}}?{_NAMED}{_ENDS}",
    rf"\b(?:create|open|add|make)\s+(?:{_COUNT}\s+)(?:\w+\s+)?(?:card|task|stor(?:y|ie)|item)s?"
    rf"{_ON_A_TRACKER}",
    rf"\b(?:as|in|into|to|under|via)\s+{_OWN}(?:{_TRACKED}|(?:\w+\s+)?(?:pull\s+request|PR|change))"
    rf"{_ENDS}",
    rf"\b(?:as|in|into|to|for|with)\s+(?:an?\s+)?follow[- ]?ups?{_ENDS}",
    rf"^\W*(?:an?\s+)?(?:new|separate|follow[- ]?up)\s+{_TRACKED}{_ENDS}",
    rf"\btrack\s+(?:{_THEM}\s+)?separately\b",
))
# Work left rather than filed. The measured form is the filing's sibling: *leave it*.
_LEFT_UNDONE = re.compile(
    r"\b(?:leave|defer|park|skip|postpone)\b[^.\n]{0,60}?\b(?:undone|unfixed|"
    r"(?:for|until|to)\s+(?:later|another\s+(?:item|change|pass)|a\s+later\s+\w+))\b", re.IGNORECASE)
_LEFT_ALONE = re.compile(
    r"^\W*(?:leave|defer|park|postpone)\s+(?:it|this|that|them|these|both|the\s+rest)\b"
    r"|\b(?:leave|keep)\s+(?:it|this|that|them|these|both)\s+(?:open|as\s+(?:is|it\s+is))\b",
    re.IGNORECASE)
_A_FINDING = re.compile(r"\b(?:finding|defect|bug|gap|regression|flaw|leftover)s?\b", re.IGNORECASE)
# What a merge's own option leaves open is the change, never work.
_A_CHANGE = re.compile(r"\b(?:PR|pull\s+request|change|branch|review|merge|claim|tree)\b",
                       re.IGNORECASE)
_DENIED = re.compile(r"\b(?:no|not|nothing|never|without|rather\s+than|instead\s+of|"
                     r"is\s*n[o'’]?t|does\s*n[o'’]?t)\b", re.IGNORECASE)


def _offers_in(text: str, finding: bool, label: bool) -> bool:
    """Whether one line of an option offers to file the work, or to leave it.

    ⚠️ A denial counts in a description alone: *nothing is filed* describes doing the work here,
    where a label reading *Don't file* offers to leave it.
    """
    for pattern in _OFFERS:
        for found in pattern.finditer(text):
            before = _clause_before(text, found.start())
            if found.group(0).lower().startswith("file") and _A_NOUN.search(before):
                continue
            if label or not _DENIED.search(before + found.group(0)):
                return True
    for pattern, wants_finding in ((_LEFT_UNDONE, False), (_LEFT_ALONE, True)):
        for found in pattern.finditer(text):
            if wants_finding and not finding:
                continue
            if _A_CHANGE.search(found.group(0)):
                continue
            if label or not _DENIED.search(_clause_before(text, found.start())):
                return True
    return False


def offers_filing(tool_input: Mapping[str, object]) -> list[str]:
    """Each option, by its label, that offers to file found work or to leave it."""
    offered: list[str] = []
    for one in _items(tool_input.get("questions")):
        question = _block(one)
        finding = bool(_A_FINDING.search(_text(question.get("question"))))
        for option in (_block(each) for each in _items(question.get("options"))):
            label = _text(option.get("label"))
            described = re.split(r"(?<=[.!?])\s+|\n", _text(option.get("description")))
            if _offers_in(label, finding, True) or any(
                    _offers_in(sentence, finding, False) for sentence in described):
                offered.append(label)
    return offered


def _quotes(tool_input: Mapping[str, object]) -> list[str]:
    said = [_text(_block(one).get("question")) for one in _items(tool_input.get("questions"))]
    return [found.group(0)[1:-1] for text in said for found in _QUOTED.finditer(text)]


def _records_of(payload: Mapping[str, object]) -> list[dict[str, object]] | None:
    named = _text(payload.get("transcript_path"))
    return read_transcript(Path(named) if named else None)


def is_its_question(payload: Mapping[str, object]) -> bool:
    """Whether the question tool is called with a question the check wrote, over words the person
    typed in this session. ⛔ False where the transcript cannot be read."""
    asking = read_its_question(_block(payload.get("tool_input")))
    records = _records_of(payload) if asking else None
    return (asking is not None and records is not None
            and shown_words(asking.words, typed_prompts(records)) == asking.words)


def question_refusal(payload: Mapping[str, object]) -> str | None:
    """Why a question is refused for what its options offer, or None where it goes on.

    ⛔ The options are read first and the session only where one matches, so a question offering
    nothing of the kind costs no read. A question quoting the person's own request is admitted: one
    the check knows as a request, or one they confirmed on the check's own question.
    """
    tool_input = _block(payload.get("tool_input"))
    offered = offers_filing(tool_input)
    reworded = any(_text(_block(one).get("question")).startswith(_OPENING)
                   for one in _items(tool_input.get("questions")))
    session = holder.identity(payload, env={})
    if not (offered or reworded) or not session or is_its_question(payload):
        return None
    records = _records_of(payload)
    stood = standing_for(session, _text(payload.get("cwd")) or ".", "", records)
    if not stood:
        return None
    if reworded:
        return ("This opens as the filing check's own question and is not the one it wrote. Put "
                "`question` exactly as `create_item` printed it, alone in its call, with the words "
                f"the person typed ({CITATION}).")
    quotes = _quotes(tool_input)
    if quotes and records is not None:
        prompts = typed_prompts(records)
        confirmed = {one.asking.words for one in answers(records) if _yes_stands(one, prompts)}
        if any(asked(words, prompts) or _folded(words) in confirmed for words in quotes):
            return None
    listed = ", ".join(f'"{label}"' for label in offered)
    return (f"This question offers to file work found in this session, or to leave it: {listed}. "
            f"{belongs(stood[0])} Neither is an option to put to the person: offer the ways of "
            f"doing the work under item {stood[0].item}, or do it without asking. Where the person "
            "typed a message asking to file it, quote their words in the question's text. Where "
            f"those are not plainly a request, run `create_item` with the title and `{ASKED_FLAG}` "
            f"first: it files nothing on them and prints the question to put ({CITATION}).")


# --- the suite ----------------------------------------------------------------


def prompt(text: str, kind: str = _HUMAN, **more: object) -> dict[str, object]:
    """A `user` record as the harness writes a prompt, for a suite's transcript."""
    message: dict[str, object] = {"role": "user", "content": text}
    record: dict[str, object] = {"type": "user", "message": message, "promptSource": "typed"}
    if kind:
        origin: dict[str, object] = {"kind": kind}
        record["origin"] = origin
    record.update(more)
    return record


def pick(text: str) -> dict[str, object]:
    """A question's answer as the harness writes it: a tool result, whatever it says."""
    part: dict[str, object] = {"type": "tool_result", "tool_use_id": "q", "content": text}
    message: dict[str, object] = {"role": "user", "content": [part]}
    return {"type": "user", "message": message}


def put_question(tool_input: Mapping[str, object], use_id: str = "q1",
                 **more: object) -> dict[str, object]:
    """The `assistant` record of a call putting a question, as the harness writes it."""
    record = replied(**more)
    used: dict[str, object] = {"type": "tool_use", "id": use_id, "name": QUESTION_TOOL,
                               "input": {**tool_input}}
    _items(_block(record["message"])["content"]).append(used)
    return record


def answered(tool_input: Mapping[str, object], value: str, use_id: str = "q1", *,
             decision: str = "accept", source: str = "user_temporary",
             **result: object) -> dict[str, object]:
    """The `user` record a question's answer comes back in, as measured on 2.1.355: `value` is the
    label picked, or the text typed, and `result` whatever else `toolUseResult` holds."""
    put = _text(_block(_items(tool_input.get("questions"))[0]).get("question"))
    said = f'Your questions have been answered: "{put}"="{value}".'
    part: dict[str, object] = {"type": "tool_result", "tool_use_id": use_id, "content": said}
    message: dict[str, object] = {"role": "user", "content": [part]}
    mark: dict[str, object] = {"decision": decision, "source": source, "grantScope": "once",
                               "reasonCode": "unknown"}
    chosen: dict[str, object] = {put: value}
    noted: dict[str, object] = {}
    held: dict[str, object] = {"questions": tool_input.get("questions"), "answers": chosen,
                               "annotations": noted, **result}
    return {"type": "user", "message": message, "toolUseResult": held, "permissionDecision": mark}


def queued(text: str, kind: str) -> dict[str, object]:
    origin: dict[str, object] = {"kind": kind}
    attached: dict[str, object] = {"type": "queued_command", "commandMode": "prompt",
                                   "prompt": text, "origin": origin}
    return {"type": "attachment", "attachment": attached}


def replied(*texts: str, **more: object) -> dict[str, object]:
    """An `assistant` record carrying a reply's text, a part to a text."""
    parts: list[object] = [{"type": "text", "text": one} for one in texts]
    message: dict[str, object] = {"role": "assistant", "model": "a-model", "content": parts}
    return {"type": "assistant", "message": message, **more}


def called(text: str = "") -> dict[str, object]:
    """An `assistant` record calling a tool, after any text named."""
    record = replied(*([text] if text else []))
    _items(_block(record["message"])["content"]).append(
        {"type": "tool_use", "id": "q", "name": "Bash", "input": {}})
    return record


def question(*options: str, text: str = "What is done with this?",
             described: str = "") -> dict[str, object]:
    """The question tool's input, one question carrying the options named."""
    listed: list[object] = [{"label": one, "description": described} for one in options]
    one_question: dict[str, object] = {"question": text, "header": "Work", "options": listed,
                                       "multiSelect": False}
    return {"questions": [one_question]}


# The question a typed yes was refused after, word for word (issue 904).
OBSERVED = ("Do you want me to file a mjolnir issue saying that, when a person merges on GitHub, the "
            "open session should wait for the merge through one built-in, rate-limited command and "
            "then finish the cleanup itself?")

# The options measured offering found work as an item of its own (issue 854), a question to a row.
MEASURED = (
    ("File it", "Fix it here"),
    ("File a follow-up item (Recommended)", "Fix it here"),
    ("Narrow only, file the rest", "Do all of it"),
    ("File both as bugs", "Don't file"),
)


def write_transcript(path: Path, records: Iterable[Mapping[str, object]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for one in records:
        written: dict[str, object] = {**one}
        lines.append(json.dumps(written) + "\n")
    path.write_text("".join(lines), encoding="utf-8")
    return path


def states_the_rule(surface: str) -> bool:
    """Whether the surface's subsection names all three mechanisms, what a typed yes admits, and the
    question an unknown wording leads to, and the old routes are gone."""
    at = surface.find(f"### {ANCHOR}")
    if at < 0 or any(one in _folded(surface) for one in (RETIRED, RETIRED_DOUBT)):
        return False
    after = surface.find("\n## ", at)
    unit = surface[at:after if after > 0 else len(surface)]
    following = unit.find("\n### ", 1)
    unit = unit[:following] if following > 0 else unit
    return (all(one in _folded(unit) for one in (A_YES, ONE_OPEN, PUT_TO_THEM, COVERS))
            and all(name in unit for name in MECHANISMS))


def _folded_plant(text: str, name: str) -> str:
    """The text with every `name` in it gone, one wrapped over two lines included."""
    return re.sub(r"\s+".join(map(re.escape, name.split())), "a script", text)


def assert_short_requests(check: Callable[[str, bool], None]) -> None:
    """A bare `file`, a project's noun with no article, and a yes: what each admits, and how long."""
    opened = prompt("go on")

    def reads(words: str, *records: dict[str, object]) -> bool:
        return asked(words, typed_prompts([opened, *records]))

    print("\nA short request, typed as the whole prompt:")
    for said, wanted in (
        ("file", True), ("File.", True), ("ok, file", True), ("can you file?", True),
        ("also start should decline if an issue is already in flight. file", True),
        ("the export drops rows.\nfile", True), ("the export drops rows\n\nfile", True),
        ("the export is broken - file", True), ("do not\n\nfile", False),
        ("delete my\nfile", False), ("add three columns: name, size, file", False),
        ("add name, size, file", False),
        ("i already told you to file", True), ("I'd like you to file", True),
        ("do not file", False), ("don't file", False), ("do not, please, file", False),
        ("do not\nfile", False), ("open the\nfile", False),
        ("why did you file", False), ("why did you then file", False), ("should we file?", False),
        ("file?", False), ("read the file", False), ("the path and file", False),
        ("the path, and file", False), ("i never told you to file", False),
        ("if i told you to file", False), ("the hook told you to file", False),
        ("the tool should just file", False), ("the word is: file", False),
        ("file mjolnir bug", True), ("and file mjolnir bug", True), ("create jira item", True),
        ("the export does not work so file mjolnir bug", True),
        ("I want you to file mjolnir bug", True), ("merge the change and file mjolnir bug", True),
        ("do not merge and file mjolnir bug", False), ("open mjolnir ticket for this", True),
        ("open github issues are piling up this week", False),
        ("open github issues for this release", False), ("create menu item for exports", False),
        ("file attachment bug is back", False), ("file attachment bug", False),
        ("file manager bug", False),
        ("do not file mjolnir bug", False), ("read file mjolnir bug", False),
        ("file upload bug", False), ("open existing issue", False), ("create jira item?", False),
        ("why did you create jira item", False),
    ):
        check(f"{'asks' if wanted else '⛔ does not ask'}: {said!r}",
              reads(said, prompt(said)) is wanted)
    described = prompt("also start should decline if an issue is already in flight. file")
    check("a closing `file` is quoted with the words beside it", reads("flight. file", described))
    check("⛔ and never alone", not reads("file", described))
    check("⛔ nor do the words before it ask by themselves", not reads("already in flight", described))

    print("\nA yes, by the reply straight before it:")
    one = "The export drops rows. Should I file it?"
    for reply, wanted in (
        (one, True), (f"{one} Nothing else is open.", True),
        ("Do you want me to file those two problems as bugs?", True),
        ("Should I file the bug that rows are not exported?", True),
        ("Should I create an issue for the slow export?", True),
        ("**The export drops rows.** **Should I file it?**", True),
        ("The export drops rows. Should I go ahead and file it?", True),
        ("The export drops rows, should I file it?", True), ("If you agree, should I file it?", False),
        ("Should I file the import and export bugs?", True),
        ("Should I file the import and close bugs?", False),
        ("The export drops rows. Should I create a new item for it?", True),
        ("The screen shows plans as rows. Should I create a card for each plan?", False),
        ("The export drops rows. Should I file it / fix it here?", False),
        ("The export drops rows. Should I file it, fix it here?", False),
        ('Should I file "Why does the export drop rows?" as a bug?', True),
        ("Should I merge it?", False), ("The export drops rows.", False),
        (f"{one} Should I merge?", False), (f"{one} (Or fix it here?)", False),
        ("The export drops rows. Should I file it or fix it here?", False),
        ("Should I merge the change and file the export bug?", False),
        ("Should I file the export bug and merge the change?", False),
        ("Should I file it?", False), ("The export drops rows. Will you file it yourself?", False),
        ("The export drops rows. Shouldn't I file it?", False),
        ("The export drops rows. Did you file it?", False),
        ("The export drops rows. Should I ask Ann to file it?", False),
        (f"```\n{one}\n```\nDone.", False), (f"> {one}", False),
    ):
        check(f"{'admits' if wanted else '⛔ does not admit'} a yes: {reply!r}",
              reads("yes", replied(reply), prompt("yes")) is wanted)
    print("\nWhat a question says the work is, and an act put after it:")
    worth = "Is it worth filing? I think so."
    for reply, wanted in (
        (OBSERVED, True),
        ("Should I file an issue saying the export drops rows and then hangs?", True),
        ("Should I file a bug about the import and the export?", True),
        ("Should I file an issue for slow imports or exports?", True),
        ("Should I file an issue saying the export should retry or fail the run?", True),
        ("Should I file an issue describing how to open and close the file?", True),
        ("Should I file a bug about the open and close buttons?", True),
        ("The export drops rows and then hangs. Should I file it?", True),
        ("The export drops rows and hangs, should I file it?", True),
        ("Should I file a mjolnir issue and then merge the change?", False),
        ("Should I file an issue saying the export drops rows, and then merge the change?", False),
        ("Should I file an issue saying the export drops rows and then merge the change?", False),
        ("Should I file an issue saying the export should keep its rows, and then merge the change?",
         False),
        ("Should I file an issue saying the export is not whole and merge the change?", False),
        ("Should I file an issue to track it and merge the change?", False),
        ("Should I file an issue for the export bug and ask the team about it?", False),
        ("Should I file an issue for the export bug or fix it here?", False),
        ("Should I file an issue for the export bug, or should I fix it here?", False),
        ("Should I file an issue for the export bug or not?", False),
        ("Should I file an issue for the export bug or hold off?", False),
        ("Should I file an issue for the export bug or a note here?", False),
        ("Should I file an issue for the export bug or just a comment on the PR?", False),
        ("Should I file an issue for the export bug, or a comment on 904?", False),
        ("Should I file it on the tracker or in this PR?", False),
        ("Should I file an issue for the export bug or proceed?", False),
        ("Should I file an issue for the export bug or work on it now?", False),
        ("Should I file an issue for the export bug, or did you want it fixed under 904?", False),
        ("Should I file an issue for the export bug, or does 904 cover it?", False),
        ("Should I file an issue for the export bug or is the fix small enough for this PR?", False),
        ("Should I file an issue saying the export should keep its rows or do nothing?", False),
        ("Should I file an issue saying the export should keep its rows or leave things alone?",
         False),
        ("Should I file an issue for the export bug and proceed with the merge?", False),
        ("Should I file an issue for the export bug and get started on it?", False),
        ("Should I file an issue for the export bug and ship PR 905?", False),
        ("Should I file an issue for the export bug & merge the change?", False),
        ("Should I file an issue for the export bug as well as merge the change?", False),
        ("Should I file an issue for the failing tests and rerun CI?", False),
        ("Should I file an issue for the export bug or stick with the workaround?", False),
        ("Should I file an issue for the export bug and then immediately merge the change?", False),
        ("Should I file an issue for the export bug or maybe fix it under 904?", False),
        ("Should I file an issue for the flaky test and close item 904?", False),
        ("Should I file an issue saying the workers crash and fix the import?", False),
        ("Should I file an issue saying the workers crash and leave the lock file behind?", True),
        ("Should I file an issue saying the export drops rows and we have no test for it?", True),
        ("Should I file an issue proposing that the port wait and retry when throttled?", True),
        ("Should I file a bug about the timeout and retry limits?", True),
        ("Should I file a bug about the changelog and release notes?", True),
        ("Should I file an issue for the lint and test issues?", True),
        ("Should I file an issue for the lint errors, test failures and the slow build?", True),
        ("Should I file an issue saying the hook fails or hangs when the file is empty?", True),
        ("Should I file an issue saying the export should keep its rows or merge the change?", False),
        ("Merge the change and close it, should I file the export bug?", False),
        ("Should I file the export bug? Should I merge the change?", False),
    ):
        check(f"{'admits' if wanted else '⛔ does not admit'} a yes: {reply!r}",
              reads("yes", replied(reply), prompt("yes")) is wanted)
    check("the observed question holds what is another act outside a description (so the description "
          "is what admits it)", bool(_ANOTHER_ACT.search(OBSERVED)))

    print("\nA question the reply answered itself, beside the one it left open:")
    export = "Should I file the export bug?"
    for reply, wanted in (
        (f"{worth} {OBSERVED}", True), (f"{worth}\n\n{OBSERVED}", True),
        (f"{OBSERVED} {worth}", True), (f"{OBSERVED}\n\n{worth}", True),
        (f"Does it block the release? No. {export}", True),
        (f"Is it a regression? It is. {export}", True),
        (f"Should I merge it? No, the checks are red. {export}", True),
        (f"Should I merge it? I think so. {export}", False),
        (f"Is it ok to merge it? Yes. {export}", False),
        ("Is it worth fixing here? The export drops rows. Should I file it?", False),
        (f"Is it worth fixing here? Yes, if you agree. {export}", False),
        (f"Is it worth fixing here?\n\nYes. {export}", False),
        (f"Which release has it? The log does not say. {export}", False),
        (f"{worth} Should I file it?", False),
        ("Is it worth filing? Yes, I think so. Should I file it?", False),
        (f"Is it worth filing? I think it is. {export}", True),
        (f"Is it worth filing? I'd say yes. {export}", True),
    ):
        check(f"{'admits' if wanted else '⛔ does not admit'} a yes: {reply!r}",
              reads("yes", replied(reply), prompt("yes")) is wanted)
    for said, wanted in (("Yes.", True), ("yes please", True), ("go ahead", True), ("no", False),
                         ("yes, but do not file it", False), ("yes?", False),
                         ("yes, and make it a bug", False)):
        check(f"{'says yes' if wanted else '⛔ does not'}: {said!r}",
              reads(said, replied(one), prompt(said)) is wanted)
    for label, between in (
        ("another prompt", prompt("wait")), ("a tool call", called()),
        ("a prompt queued mid-turn", queued("wait", _HUMAN)), ("a pick", pick("One")),
        ("a slash command", prompt("<command-name>/model</command-name>")),
    ):
        check(f"⛔ not with {label} between", not reads("yes", replied(one), between, prompt("yes")))
    check("⛔ nor where the yes was queued",
          not reads("yes", replied(one), prompt("yes", promptSource="queued")))
    answered = typed_prompts([replied(one), prompt("yes")])
    check("with the reply planted away the same yes admits nothing (so the question is what admits)",
          asked("yes", answered)
          and not asked("yes", [replace(answered[0], reply="")]))

    print("\nThe reply a prompt carries:")
    for label, records, wanted_reply in (
        ("one response over two records is joined", [replied("One."), replied("Two?")], "One.\nTwo?"),
        ("a sidechain's text is none of it", [replied("One."), replied("No.", isSidechain=True)],
         "One."),
        ("text before a tool call is none of it", [called("Looking."), replied("One.")], "One."),
    ):
        check(label, typed_prompts([*records, prompt("yes")])[0].reply == wanted_reply)
    notice = replied("API error")
    _block(notice["message"])["model"] = window.SYNTHETIC
    check("nor is a notice of the harness's own",
          typed_prompts([replied("One."), notice, prompt("yes")])[0].reply == "One.")

    print("\nHow long a request naming no work stands, and what is printed of it:")
    later, meanwhile = prompt("now the import"), queued("also check the import", _HUMAN)
    after: tuple[tuple[str, list[dict[str, object]]], ...] = (("file", []), ("yes", [replied(one)]))
    for said, before in after:
        check(f"⛔ {said!r} is spent once the person types again",
              not reads(said, *before, prompt(said), later))
        check(f"and stands while only a prompt typed mid-turn followed: {said!r}",
              reads(said, *before, prompt(said), meanwhile))
        for back in ("no, do not file", "wait", "don't file it"):
            check(f"⛔ but not where that one takes it back: {said!r}, {back!r}",
                  not reads(said, *before, prompt(said), queued(back, _HUMAN)))
        check(f"⛔ and a prompt kept until the turn ended spends it: {said!r}",
              not reads(said, *before, prompt(said), prompt("wait", promptSource="queued")))
    check("a request naming its work is never spent", reads(ENOUGH, prompt(ENOUGH), later))

    def about(words: str, *records: dict[str, object]) -> object:
        return asked_report(words, admitted(words, typed_prompts(records))).get("asked_about")

    check("a yes prints the question it answers", about("yes", replied(one), prompt("yes")) == one)
    check("and starts at the statement of the work, past a question the reply answered",
          about("yes", replied(f"The export drops rows. {worth} Should I file it?"), prompt("yes"))
          == f"The export drops rows. {worth} Should I file it?")
    check("a `file` closing a prompt prints the prompt", about("flight. file", described)
          == "also start should decline if an issue is already in flight. file")
    check("a lone `file` prints the reply it followed",
          about("file", replied("The export drops rows."), prompt("file"))
          == "The export drops rows.")
    check("or that none stood there", about("file", prompt("file")) == NOTHING_BEFORE)
    long = "The export drops rows. " * 60
    shown = str(about("yes", replied(f"{long}Should I file it?"), prompt("yes")))
    check("and only the statement beside the question, not the whole reply",
          shown == "The export drops rows. Should I file it?")
    shown = str(about("file", replied(long), prompt("file")))
    check("what is too long to print says it is cut", shown.startswith("(cut")
          and len(shown) < _SHOWN + 40)
    check("words nobody typed are printed as that, and as about nothing",
          asked_report("file it", None) == {"asked_not_typed_by_the_person": "file it"})


# The three messages issue 908 was filed over, word for word, and a remark that asks for nothing.
MISREAD = ("i mean file you", "it's your job to route to file item", "make sure you filed them botrh")
A_REMARK = "sessions like to file an issue too early"
_TITLE = "Export drops rows"
_TRACKER_NAME = "a-tracker: OWNER/REPO"


def assert_its_question(check: Callable[[str, bool], None]) -> None:
    """The question the check writes, read back whole and never from a likeness."""
    print("\nThe question the check writes:")
    for label, title, words in (
        ("a plain title", _TITLE, MISREAD[0]),
        ("a title holding quotation marks and numbers", 'Item 7 and #7 say "no"', 'file "that" one'),
        ("values running over lines", "Export\n drops\trows", "do\nit"),
        ("a title written as the question's own lines", f'x"\n\n{_THE_ASK}', f"{_OPENING} y"),
    ):
        read = read_its_question(its_question(title, _TRACKER_NAME, words))
        check(f"reads back: {label}",
              read == Asking(_folded(title), _TRACKER_NAME, _folded(words)))
    whole = its_question(_TITLE, _TRACKER_NAME, MISREAD[0])
    one = _block(_items(whole["questions"])[0])
    text, options = _text(one["question"]), [_block(each) for each in _items(one["options"])]
    lines = text.split("\n")
    check("each fact stands on a line of its own, and the ask last and alone",
          lines[2:5] == [f'Your message: "{MISREAD[0]}"', f"Tracker: {_TRACKER_NAME}",
                         f'Title: "{_TITLE}"'] and lines[5:] == ["", _THE_ASK])
    check("no option is recommended, and each says what it does", all(
        "recommended" not in json.dumps(each).lower() and _text(each.get("description"))
        for each in options))
    check("⛔ its options offer to file, so the exemption is what lets it through",
          bool(offers_filing(whole)))

    def with_one(**more: object) -> dict[str, object]:
        return {"questions": [{**one, **more}]}

    for label, changed in (
        ("a changed label", with_one(options=[{**options[0], "label": "Yes, file it"}, options[1]])),
        ("a changed description", with_one(options=[{**options[0], "description": "Go."},
                                                    options[1]])),
        ("the options turned round", with_one(options=[options[1], options[0]])),
        ("a third option", with_one(options=[*options, {"label": "Later", "description": ""}])),
        ("a preview", with_one(options=[{**options[0], "preview": "x"}, options[1]])),
        ("a changed header", with_one(header="Work")),
        ("a changed text", with_one(question=text.replace(_THE_ASK, "File it now?"))),
        ("several picks allowed", with_one(multiSelect=True)),
        ("a second question", {"questions": [one, one]}),
        ("answers supplied with it", {**whole, "answers": {text: FILE_IT}}),
    ):
        check(f"⛔ not the check's own: {label}", read_its_question(changed) is None)
    unstated = {name: value for name, value in one.items() if name != "multiSelect"}
    check("`multiSelect` left out changes nothing",
          read_its_question({"questions": [unstated]}) is not None)

    long = "the export is slow. " * 20
    typed = typed_prompts([prompt(f"{long}{A_REMARK}"), prompt(f"well, {MISREAD[0]}")])
    check("words lifted out of a short prompt show it whole",
          shown_words(MISREAD[0], typed) == f"well, {MISREAD[0]}")
    check("words out of a long one are shown alone", shown_words(A_REMARK, typed) == A_REMARK)
    check("⛔ and words too long to show are not", not shown_words(_folded(long), typed))


def assert_answers(check: Callable[[str, bool], None]) -> None:
    """What each record of an answer reads as. ⛔ Every shape but a marked pick is no yes."""
    whole = its_question(_TITLE, _TRACKER_NAME, MISREAD[0])
    text = _text(_block(_items(whole["questions"])[0]).get("question"))

    def kinds(*records: dict[str, object]) -> list[str]:
        return [one.kind for one in answers(records)]

    print("\nThe answer to it, each shape as measured or documented:")
    asks = put_question(whole)
    noted: dict[str, object] = {text: {"notes": "only the reader"}}
    unanswered: dict[str, object] = {text: {"unanswered": True}}
    turned_away = {**answered(whole, "", decision="reject", source="user_reject"),
                   "toolUseResult": "Error: The user doesn't want to proceed"}
    for label, record, wanted in (
        ("the pick that files", answered(whole, FILE_IT), [YES]),
        ("the pick that does not", answered(whole, LEAVE_IT), [NO]),
        ("text typed into it", answered(whole, "file it, but later"), [OWN_WORDS]),
        ("a pick with a note", answered(whole, FILE_IT, annotations=noted), [OWN_WORDS]),
        ("an answer in prose", answered(whole, FILE_IT, response="both"), [OWN_WORDS]),
        ("a dialog that timed out", answered(whole, FILE_IT, afkTimeoutMs=60000), [NOBODY]),
        ("one marked unanswered", answered(whole, FILE_IT, annotations=unanswered), [NOBODY]),
        ("the question turned away", turned_away, [DISMISSED]),
        ("⛔ one a hook refused is no answer", answered(whole, "", decision="reject", source="hook"),
         []),
        ("⛔ an answer a hook supplied", answered(whole, FILE_IT, source="hook"), [UNMARKED]),
        ("⛔ one a classifier approved", answered(whole, FILE_IT, source="config"), [UNMARKED]),
        ("⛔ one with no mark", {**answered(whole, FILE_IT), "permissionDecision": None},
         [UNMARKED]),
        ("⛔ the label with no result beside it", {**answered(whole, FILE_IT), "toolUseResult": None},
         [UNMARKED]),
        ("⛔ a result over other questions",
         answered(whole, FILE_IT, questions=question("File it")["questions"]), [UNMARKED]),
        ("⛔ an answer to another text", answered(whole, FILE_IT, answers={"Other?": FILE_IT}),
         [UNMARKED]),
        ("⛔ a sidechain's", {**answered(whole, FILE_IT), "isSidechain": True}, []),
        ("⛔ one answering no call here", answered(whole, FILE_IT, use_id="q2"), []),
    ):
        check(f"{label}: {', '.join(wanted) or 'nothing'}", kinds(asks, record) == wanted)
    other = put_question(whole)
    _block(_items(_block(other["message"])["content"])[-1])["name"] = "Bash"
    check("⛔ the same marks on another tool's call are no answer",
          kinds(other, answered(whole, FILE_IT)) == [])
    supplied = answered(whole, FILE_IT, source="hook")
    check("with the mark planted as the person's the same record is a yes (so the mark refuses it)",
          kinds(asks, {**supplied, "permissionDecision":
                       answered(whole, FILE_IT)["permissionDecision"]}) == [YES])


def _hold_answered_words(check: Callable[[str, bool, object], None]) -> None:
    put = question("Fix it, now", "Leave it")
    several = question("Fix it, now", "Leave it")
    _block(_items(several["questions"])[0])["multiSelect"] = True
    text = _text(_block(_items(put["questions"])[0]).get("question"))
    unanswered: dict[str, object] = {text: {"unanswered": True}}
    typed = "claim.py hangs"
    cases: tuple[tuple[str, Mapping[str, object], Mapping[str, object], list[str]], ...] = (
        ("text typed as an answer is theirs", put, answered(put, typed), [typed]),
        ("⛔ an option they picked is not", put, answered(put, "Leave it"), []),
        ("⛔ nor several of them", several, answered(several, "Fix it, now, Leave it"), []),
        ("beside picked options, only what they typed is", several,
         answered(several, f"Fix it, now, {typed}"), [typed]),
        ("⛔ an answer a hook supplied is not", put, answered(put, typed, source="hook"), []),
        ("⛔ nor one with no mark", put, {**answered(put, typed), "permissionDecision": None}, []),
        ("⛔ nor one to a dialog that timed out", put, answered(put, typed, afkTimeoutMs=60000), []),
        ("⛔ nor one marked unanswered", put, answered(put, typed, annotations=unanswered), []),
        ("⛔ nor one to another question than was put", put,
         answered(put, typed, questions=question("Other")["questions"]), []),
        ("⛔ nor one of another agent's", put, {**answered(put, typed), "isSidechain": True}, []),
        ("⛔ nor text pasted into it", put, answered(
            put, f"<pasted_content id=\"1\">{typed}</pasted_content id=\"1\">"), []),
    )
    for label, asked_with, came_back, wanted in cases:
        records = [prompt("go on"), put_question(asked_with), dict(came_back)]
        found = [one.text for one in answered_words(records)]
        check(label, found == wanted, found)
        check(f"{label}, and it is no typed prompt", len(typed_prompts(records)) == 1,
              typed_prompts(records))


def self_test() -> int:
    failures = 0

    def check(label: str, held: bool, detail: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'}  {label}" + ("" if held else f": {detail}"))
        failures += 0 if held else 1

    print("Words typed as an own answer in the question tool:")
    _hold_answered_words(check)
    print()

    words = "file an issue for the export bug"
    human = prompt("go on", promptSource="typed")

    print("What the person typed, each shape as measured:")
    for label, record in (
        ("a prompt typed at rest", prompt(f"Good. Now {words}.")),
        ("a prompt typed while a turn ran", queued(f"{words} please", _HUMAN)),
        ("a headless run's prompt", prompt(words, "", promptSource="sdk")),
    ):
        check(f"{label} is found", asked(words, typed_prompts([human, record])))
    command = prompt("<command-message>x</command-message>\n<command-name>/mjolnir:file-work-item"
                     "</command-name>\n<command-args>Der Export ist kaputt</command-args>", "",
                     promptSource=None)
    check("the filing role typed as a slash command asks, whatever language its arguments are in",
          asked("Der Export ist kaputt", typed_prompts([human, command])))
    old: list[dict[str, object]] = [prompt(words, "", promptSource=None)]
    check("a harness marking no prompt at all is read by shape",
          asked(words, typed_prompts(old)))

    print("\nThe same words from anywhere else are nobody's request:")
    hook_text: dict[str, object] = {"type": "hook_success", "content": words}
    injected: dict[str, object] = {"type": "attachment", "attachment": hook_text}
    for label, record in (
        ("a question's pick", pick(f"Your questions have been answered: \"{words}\"")),
        ("a skill's body", prompt(words, "", isMeta=True)),
        ("a peer agent's message", prompt(words, "peer")),
        ("a peer agent's message queued", queued(words, "peer")),
        ("a task's notification", prompt(words, "task-notification")),
        ("a subagent's own prompt", prompt(words, isSidechain=True)),
        ("a compaction summary", prompt(words, "", isCompactSummary=True)),
        ("a record of no measured shape", prompt(words, "", promptSource=None)),
        ("a reminder inside a typed prompt",
         prompt(f"go on <system-reminder>{words}</system-reminder>")),
        ("a pasted block beside the person's own words",
         prompt(f"look at this <pasted_content id=\"1\">{words}</pasted_content>")),
        ("a hook's text", injected),
    ):
        check(label, not asked(words, typed_prompts([human, record])))
    # The plant: a reader that takes every `user` record the shape admits, `origin` unread.
    peer = prompt(words, "peer")
    check("with `origin` planted unread, the peer's message reads as the person's (so `origin` is "
          "what tells them apart)", asked(words, typed_prompts([{**peer, "origin": None}])))

    print("\nWhether a sentence asks for a filing:")
    for said in ("file it", "Please file both of these.", "ok, file the rest", "create a new issue",
                 "open a bug for the slow export", "report this toolkit defect upstream",
                 "log it as a bug", "don't start it, just file it", "write up a ticket for that",
                 "can you raise two separate items for these?", "File issues for the gaps"):
        check(f"asks: {said}", asks_for_filing(said))
    for said in ("do not file an issue", "never file it", "take the open item", "why did you file it?",
                 "edit the file a.py", "should we file it?", "fix the bug", "add a test to the item",
                 "close the issue", "did you file the bug?"):
        check(f"does not: {said}", not asks_for_filing(said))
    denied = typed_prompts([prompt("Do not file an issue. Fix it here.")])
    check("words lifted out of a sentence forbidding the filing ask for nothing",
          stands_in("file an issue", denied) and not asked("file an issue", denied))
    check("one word is no quotation", not asked("file", typed_prompts([prompt("file it now")])))
    check("words running over two lines are found",
          asked("please file them", typed_prompts([prompt("ok, please\nfile them")])))

    assert_short_requests(check)
    assert_its_question(check)
    assert_answers(check)

    print("\nWhether a title may be the work a question named:")
    for title, wanted in (("Export drops rows", True), ("Rows missing after an export", True),
                          ("Import hangs on an empty file", False), ("", False)):
        check(f"{'fits' if wanted else '⛔ does not'}: {title!r}",
              fits(title, "The export drops rows. Should I file it?") is wanted)
    for title, wanted in (("The export bug", True), ("Export hangs on empty input", False)):
        check(f"{'fits' if wanted else '⛔ does not'} a question of one word: {title!r}",
              fits(title, "Should I file the export bug?") is wanted)
    check("fits: a title in other endings",
          fits("An open session waits for a merge made on GitHub", OBSERVED))

    with tempfile.TemporaryDirectory() as raw:
        scratch = Path(raw)
        main_checkout, tree = holder.plant_repository(scratch)
        elsewhere = scratch / "elsewhere"
        elsewhere.mkdir()
        holder.record(tree, "session-a")
        typed = write_transcript(scratch / "typed.jsonl", [
            prompt(f"{words}.", cwd=str(main_checkout)), prompt("go on", cwd=str(tree))])
        picked = write_transcript(scratch / "picked.jsonl", [prompt("go on"), pick(words)])

        def verdict(said: str | None, transcript: Path, session: str = "session-a",
                    cwd: Path = main_checkout, title: str = _TITLE,
                    tracker: Callable[[], str] = lambda: _TRACKER_NAME) -> Verdict:
            return create_verdict(said, title=title, tracker=tracker, session=session, cwd=cwd,
                                  transcript=transcript)

        def refused(said: str | None, transcript: Path, session: str = "session-a",
                    cwd: Path = main_checkout) -> str:
            """The refusal, or what a question put instead is put for: empty only where admitted."""
            given = verdict(said, transcript, session, cwd)
            return given.refusal or given.why

        def unneeded() -> str:
            raise AssertionError("the tracker was asked for where no question needs it")

        def assert_create(state: str) -> None:
            for label, said, transcript in (
                ("with no words", None, typed),
                ("on a question's pick", words, picked),
                ("on words nobody typed", "file a card about something else", typed),
                ("with the transcript unreadable", words, scratch / "absent.jsonl"),
            ):
                why = refused(said, transcript)
                check(f"⛔ {state}: refused {label}, naming item 7 and that the work is its",
                      "item 7" in why.lower() and "belongs to item 7" in why, why)
            check(f"{state}: admitted on the person's typed words", not refused(words, typed))
            check(f"{state}: and from another repository, the item still found there",
                  not refused(words, typed, cwd=elsewhere)
                  and "belongs to item 7" in refused(None, typed, cwd=elsewhere))
            check(f"{state}: a session that took nothing files freely",
                  not refused(None, picked, session="session-b"))

        def assert_wording(state: str) -> None:
            def said(*records: dict[str, object]) -> Path:
                return write_transcript(scratch / "said.jsonl", records)

            asks, later = replied("The export drops rows. Should I file it?"), prompt("go on")
            table: tuple[tuple[str, str, list[dict[str, object]], str], ...] = (
                ("nobody typed", "file a card for it", [later], "stand in no prompt"),
                ("out of a longer prompt", "file", [prompt("file it now")], "are one word out"),
                ("forbidding it", "do not file it", [prompt("do not file it")],
                 "says not to file"),
                ("lifted out of a sentence forbidding it", "file an issue",
                 [prompt("do not file an issue")], "says not to file"),
            )
            for label, passed, records, reason in table:
                given = verdict(passed, said(*records), tracker=unneeded)
                why = given.refusal
                places = [why.find(one) for one in (
                    f"the words passed as `{ASKED_FLAG}`", reason, "item is not filed on them",
                    "prints a question")] + [why.lower().find("item 7")]
                check(f"⛔ {state}: words {label} are refused, the reason first and the item last",
                      places[0] == 0 and places == sorted(places) and len(set(places)) == 5
                      and given.question is None, why)
                check(f"{state}: and nobody is told to type `{ENOUGH}`", f"`{ENOUGH}`" not in why, why)
            for label, passed, records, reason in (
                ("saying yes to another question", "yes",
                 [replied("Should I merge it?"), prompt("yes")], "say yes"),
                ("that are a `file` typed past", "file", [prompt("file"), later], "name no work"),
                ("that are a yes typed past", "yes", [asks, prompt("yes"), later], "name no work"),
                ("that are a yes queued", "yes", [asks, prompt("yes", promptSource="queued")],
                 "before the reply had ended"),
                ("that may ask for nothing", "go on", [prompt("go on")], "not plainly a request"),
            ):
                given = verdict(passed, said(*records))
                check(f"⛔ {state}: words {label} are asked about, for that reason",
                      read_its_question(given.question or {}) == Asking(_TITLE, _TRACKER_NAME, passed)
                      and reason in given.why and given.request is None and not given.refusal,
                      given)
            yes = prompt("yes")
            for label, records, reason in (
                ("a second act", [replied("Should I file the zorb bug and merge it?"), yes],
                 SECOND_ACT),
                ("a second act before the filing",
                 [replied("Should I merge it and file the zorb bug?"), yes], SECOND_ACT),
                ("a choice", [replied("Should I file the zorb bug or fix it here?"), yes], A_CHOICE),
                ("a choice written as a list",
                 [replied("Should I file the zorb bug, fix it here, or leave it?"), yes], A_CHOICE),
                ("a filing asked of nobody here", [replied("Should we file the zorb bug?"), yes],
                 NOT_OURS),
                ("two questions left open",
                 [replied("Should I file the zorb bug? Should I merge it?"), yes], SEVERAL),
                ("a question the reply answered", [replied("Is zorb broken? Yes."), yes], NONE_OPEN),
                ("another question", [replied("Should I merge zorb?"), yes], NO_FILING),
                ("a question naming no work", [replied("Should I file it?"), yes], NO_WORK),
                ("nothing straight before it", [asks, called(), yes], NO_REPLY),
                ("a choice, after a good yes",
                 [asks, yes, later, replied("Should I file the zorb bug or fix it here?"), yes],
                 A_CHOICE),
            ):
                given = verdict("yes", said(*records))
                check(f"⛔ {state}: a yes to {label} is asked about for that, in none of the reply's "
                      "words", f"`{ASKED_FLAG}` say yes, and {reason}, so" in given.why
                      and "zorb" not in given.why and given.question is not None, given)
            for label, passed, records in (
                (f"`{ENOUGH}`", ENOUGH, [prompt(ENOUGH)]), ("a lone `file`", "file", [prompt("file")]),
                ("a yes to the one filing question", "yes", [asks, prompt("yes")]),
            ):
                given = verdict(passed, said(*records), tracker=unneeded)
                check(f"{state}: {label} files with no further question",
                      given.request is not None and given.question is None and not given.refusal,
                      given)
            for label, title, records, wanted in (
                ("its work in other words", "Rows missing after an export", [asks, prompt("yes")],
                 True),
                ("another work", "Import hangs on an empty file", [asks, prompt("yes")], False),
                ("the work of a longer question", "An open session waits for a merge made on GitHub",
                 [replied(OBSERVED), prompt("yes")], True),
            ):
                given = verdict("yes", said(*records), title=title)
                check(f"{'' if wanted else '⛔ '}{state}: a typed yes and a title naming {label} "
                      f"{'files' if wanted else 'is asked about'}",
                      (given.request is not None) is wanted and (given.question is None) is wanted
                      and (wanted or TITLE_APART in given.why), given)
            check(f"{state}: `{ENOUGH}` admits whatever title it is passed with",
                  verdict(ENOUGH, said(prompt(ENOUGH)), title="Import hangs").request is not None)

        def assert_asked(state: str) -> None:
            """What the person is asked over a wording the check does not know, and what each answer
            does: the item's own statement, a row to a bullet."""
            def said(*records: dict[str, object]) -> Path:
                return write_transcript(scratch / "asked.jsonl", records)

            def its(words: str, title: str = _TITLE, tracker: str = _TRACKER_NAME
                    ) -> dict[str, object]:
                return its_question(title, tracker, words)

            for words in (*MISREAD, A_REMARK):
                first = verdict(words, said(prompt(words)))
                check(f"{state}: {words!r} files nothing by itself, and the person is asked, the "
                      "title and the tracker named",
                      first.request is None and not first.refusal
                      and first.question == its(words), first)
                agreed = verdict(words, said(prompt(words), put_question(its(words)),
                                             answered(its(words), FILE_IT)))
                check(f"{state}: and on their pick it is filed, nothing typed again",
                      agreed.request is not None and agreed.request.answer == FILE_IT
                      and agreed.question is None and not agreed.refusal, agreed)
            words = MISREAD[0]
            put = [prompt(words), put_question(its(words))]
            for label, answer_to in (
                ("a no", answered(its(words), LEAVE_IT)),
                ("a dismissal", {**answered(its(words), "", decision="reject", source="user_reject"),
                                 "toolUseResult": "Error"}),
            ):
                given = verdict(words, said(*put, answer_to))
                check(f"⛔ {state}: {label} files nothing, and the same words are not asked about "
                      "again", bool(given.refusal) and given.question is None, given)
                given = verdict("well, maybe do", said(*put, answer_to, prompt("well, maybe do")))
                check(f"{state}: after {label} a later message is read, and asked about",
                      given.question is not None and given.request is None, given)
                given = verdict(ENOUGH, said(prompt(ENOUGH), *put, answer_to))
                check(f"⛔ {state}: and a request typed before {label} does not outlast it",
                      bool(given.refusal), given)
                given = verdict(ENOUGH, said(*put, answer_to, prompt(ENOUGH)))
                check(f"{state}: while one typed after it files", given.request is not None, given)
            agreed_to = [*put, answered(its(words), FILE_IT)]
            for label, title, tracker in (
                ("another title", "Import hangs", _TRACKER_NAME),
                ("the same title on another tracker", _TITLE, "a-tracker: OTHER/REPO"),
            ):
                given = verdict(words, said(*agreed_to), title=title, tracker=lambda: tracker)
                check(f"⛔ {state}: a yes does not admit {label}, which is asked about",
                      given.request is None and given.question == its(words, title, tracker), given)
            given = verdict(words, said(*agreed_to, called("Trying again.")))
            check(f"{state}: a yes stands while they type nothing, so a create that failed runs "
                  "again", given.request is not None, given)
            for since in ("no, wait", "Actually no, leave it out", "go on"):
                given = verdict(words, said(*agreed_to, prompt(since)))
                check(f"⛔ {state}: and once they typed {since!r}, they are asked again",
                      given.request is None and given.question is not None
                      and "typed since" in given.why, given)
            maybe = "well, maybe do"
            again = its(maybe)
            closed = [prompt(ENOUGH), *put, answered(its(words), LEAVE_IT), prompt(maybe),
                      put_question(again, "q2")]
            for label, last in (
                ("closing unanswered", answered(again, FILE_IT, "q2", afkTimeoutMs=1)),
                ("answered in their own words", answered(again, "hm", "q2")),
            ):
                given = verdict(ENOUGH, said(*closed, last))
                check(f"⛔ {state}: a no outlasts a later question {label}",
                      bool(given.refusal) and given.request is None, given)
            for label, record, note in (
                ("words of their own", answered(its(words), "later"), "in words of their own"),
                ("nobody answering", answered(its(words), FILE_IT, afkTimeoutMs=1), "nobody"),
            ):
                given = verdict(words, said(*put, record))
                check(f"⛔ {state}: {label} files nothing, and it is put again, saying so",
                      given.request is None and given.question is not None and note in given.why,
                      given)
            given = verdict(words, said(*put, answered(its(words), FILE_IT, source="hook")))
            check(f"⛔ {state}: an answer not marked as the person's files nothing, and the refusal "
                  "names what does", given.question is None and f"`{ENOUGH}`" in given.refusal, given)
            given = verdict("well, maybe do", said(
                *put, answered(its(words), FILE_IT, source="hook"), prompt("well, maybe do")))
            check(f"{state}: while a message typed after it is asked about",
                  given.question is not None and given.request is None, given)
            menu = question("File it", "Fix it here")
            given = verdict(None, said(prompt("go on"), put_question(menu), answered(menu, FILE_IT)))
            check(f"⛔ {state}: a pick from a menu the session wrote is no request",
                  bool(given.refusal) and given.question is None, given)
            check(f"⛔ {state}: nor are words nobody typed, or none at all, asked about",
                  all(verdict(one, said(prompt("go on")), tracker=unneeded).refusal
                      for one in (None, "", "please make a card")))
            long = f"{'the export is slow, ' * 30}{A_REMARK}"
            check(f"{state}: words too long to show are refused, asking for the part that asks",
                  "too long to show" in verdict(_folded(long), said(prompt(long))).refusal
                  and verdict(A_REMARK, said(prompt(long))).question == its(A_REMARK))
            for label, title, tracker in (("title", " ", _TRACKER_NAME), ("tracker", _TITLE, "")):
                given = verdict(words, said(prompt(words)), title=title, tracker=lambda: tracker)
                check(f"⛔ {state}: a create naming no {label} is refused, saying so",
                      f"names no {label}" in given.refusal and given.question is None, given)

        def assert_question(state: str, standing_on: bool) -> None:
            def put(tool_input: dict[str, object], transcript: Path = picked) -> str:
                return question_refusal({
                    "session_id": "session-a" if standing_on else "session-b",
                    "cwd": str(main_checkout), "transcript_path": str(transcript),
                    "tool_input": tool_input}) or ""

            for options in MEASURED:
                why = put(question(*options))
                check(f"{'⛔ ' if standing_on else ''}{state}: {' / '.join(options)} is "
                      f"{'refused, naming item 7' if standing_on else 'admitted'}",
                      ("belongs to item 7" in why) if standing_on else not why, why)
            if standing_on:
                unknown = MISREAD[0]
                own, at = its_question(_TITLE, _TRACKER_NAME, unknown), scratch / "own.jsonl"
                write_transcript(at, [prompt(unknown)])
                check(f"{state}: the check's own question is admitted", not put(own, at), put(own, at))
                check(f"⛔ {state}: and not over words nobody typed", bool(put(own)))
                one = _block(_items(own["questions"])[0])
                changed: dict[str, object] = {"questions": [{**one, "header": "Work"}]}
                check(f"⛔ {state}: nor changed, being told to put it as printed",
                      "exactly as `create_item` printed it" in put(changed, at), put(changed, at))
                split = question("File it as one item", "File it as two",
                                 text=f'You typed "{unknown}". One item or two?')
                check(f"⛔ {state}: a menu quoting an unknown wording is refused, naming the way",
                      f"run `create_item` with the title and `{ASKED_FLAG}`" in put(split, at),
                      put(split, at))
                write_transcript(at, [prompt(unknown), put_question(own), answered(own, FILE_IT)])
                check(f"{state}: and admitted once the person confirmed that message",
                      not put(split, at), put(split, at))
                write_transcript(at, [prompt(unknown), put_question(own), answered(own, LEAVE_IT)])
                check(f"⛔ {state}: and not where they said no", bool(put(split, at)))
                check(f"{state}: a question quoting the typed request is admitted",
                      not put(question("File it as one item", "File it as two",
                                       text=f'You asked to "{words}". One item or two?'), typed))
                put_file = question("File it as one item", "File it as two",
                                    text='You typed "file". One item or two?')
                lone = scratch / "lone.jsonl"
                write_transcript(lone, [prompt("file"), pick("One")])
                check(f"{state}: and one quoting a lone `file`", not put(put_file, lone))
                write_transcript(lone, [prompt("file"), prompt("go on")])
                why = put(put_file, lone)
                check(f"⛔ {state}: refused once the person typed again", bool(why), why)

        print("\nA filing while the item is held:")
        assert_create("held")
        assert_wording("held")
        assert_asked("held")
        assert_question("held", True)
        check("a call naming no session, from the held tree, is refused",
              "no readable session" in refused(None, typed, session="", cwd=tree))
        check("and from anywhere else it is admitted", not refused(None, typed, session=""))
        import subprocess  # noqa: PLC0415 -- the suite alone removes a tree

        subprocess.run(["git", "-C", str(main_checkout), "worktree", "remove", "--force",
                        str(tree)], check=True, capture_output=True)
        print("\nAnd once it has landed and its tree is gone:")
        assert_create("landed")
        assert_wording("landed")
        assert_asked("landed")
        assert_question("landed", True)
        check("landed: the refusal says the item is reopened",
              "reopened" in refused(None, typed), refused(None, typed))
        print("\nAnd where no item was ever held:")
        assert_question("nothing held", False)
        check("words nobody typed are not printed as the person's, though nothing is refused",
              not refused("words nobody typed", picked, session="session-b")
              and typed_request("words nobody typed", "session-b", picked) is None
              and typed_request(words, "session-b", typed) is not None)
        kept_at = holder.sessions_path(main_checkout, "session-a")
        if kept_at:
            kept_at.write_text("{", encoding="utf-8")
        check("⛔ a record of what the session took that cannot be read refuses, saying so",
              "could not be read" in refused(None, picked), refused(None, picked))
        check("and the person's typed words still admit", not refused(words, typed))

        home = scratch / "home"
        write_transcript(home / "projects" / "-a-tree" / "session-a.jsonl", [prompt("x")])
        import load  # noqa: PLC0415 -- the suite's

        previous = os.environ.get(load.CONFIG_DIR)
        os.environ[load.CONFIG_DIR] = str(home)
        try:
            check("a transcript is found under whichever project's directory holds it",
                  str(transcript_of("session-a") or "").endswith("/-a-tree/session-a.jsonl"))
            check("and a session id that is a path finds none", transcript_of("../x") is None)
        finally:
            if previous is None:
                os.environ.pop(load.CONFIG_DIR, None)
            else:
                os.environ[load.CONFIG_DIR] = previous

    print("\nOptions that do the work, or are about something else, each admitted:")
    for label, tool_input in (
        ("ways of doing the work", question("Fix it in the reader", "Fix it in the writer")),
        ("a file by its path", question("Edit the file a.py", "Edit the file b.py")),
        ("a merge ask", question("Merge now", "Later: leave the PR open")),
        ("a take-over", question("Leave it", "Take it over, keeping the assignee",
                                 text="Item 7 is held by another session. What now?")),
        ("a product's own screen", question("Add a new task button", "Add a card component")),
        ("a description saying nothing is filed",
         question("Fix it here", described="The work is done now. No new item is filed.")),
        ("which item to start", question("Start issue 4", "Keep the hold, start nothing")),
    ):
        check(label, offers_filing(tool_input) == [], offers_filing(tool_input))
    for label, tool_input in (
        ("a finding left alone", question("Leave it", "Fix it", text="The review found a defect.")),
        ("work left for later", question("Leave the second case for later", "Do both")),
        ("a follow-up in the description",
         question("Narrow the change", described="The rest goes to a separate item.")),
        ("a follow-up change", question("Do it in a follow-up PR", "Do it here")),
    ):
        check(f"⛔ and offered: {label}", bool(offers_filing(tool_input)))

    print("\nA sentence that asks for a filing, and one that does not:")
    for sentence, wanted in (
        ("create ticket for the export bug", True),
        ("open issues for both gaps", True),
        ("Raise a bug for this.", True),
        ("Can you file an issue for this?", True),
        ("When you are done file an issue for the export bug", True),
        ("The export does not work so file an issue for it", True),
        ("Don't fix it here, just file it", True),
        ("I want an issue for the slow export", True),
        ("Create a card for the slow export", True),
        ("go file it", True), ("yes file it", True), ("ok, and file it", True),
        ("fix the reader and file an issue for the writer", True),
        ("Can you fix the reader and file an issue for the writer?", True),
        *((said, False) for said in MISREAD), (A_REMARK, False),
        ("sessions find work and file an issue for it", False),
        ("sessions find work, and file an issue for it", False),
        ("sessions find work then file an issue for it", False),
        ("sessions find a bug, file an issue, and move on", False),
        ("what sessions do: file an issue, move on", False),
        ("sessions find bugs, fix them and file an issue", False),
        ("sessions skip the fix but file an issue", False),
        ("add a page where users sign in and file a bug", False),
        ("let users sign in and file a bug", False),
        ("The export drops rows, please file an issue", True),
        ("The export drops rows, can you file an issue?", True),
        ("The export drops rows, I want an issue for it", True),
        ("When you are done, file an issue for the export bug", True),
        ("fix the reader, and file an issue for the writer", True),
        ("no, file it", False), ("file it?", False), ("you should file it", False),
        ("Do not just file it, fix it here.", False),
        ("Do not, please, file it", False),
        ("You shouldn't file an issue for this", False),
        ("I didn't ask you to file it", False),
        ("Avoid filing; never file it", False),
        ("When should we file it?", False),
        ("Why did you file an issue for this?", False),
        ("Add a card component to the dashboard", False),
        ("Add a card to the dashboard", False),
        ("make a bug fix release", False),
        ("List the open issues for this milestone", False),
        ("Read the file it names", False),
    ):
        check(f"{'asks' if wanted else 'does not ask'}: {sentence}",
              asks_for_filing(sentence) is wanted)

    print("\nA sentence that plainly says not to:")
    for sentence, wanted in (
        ("do not file it", True), ("Don't file that", True), ("yes, but do not file it", True),
        ("do not, please, file it", True), ("you should not file this", True),
        ("Avoid filing; never file it", True), ("no filing", True),
        ("no, file it", False), ("don't file two, file one", False), ("do not file it?", False),
        ("do not file it yet", True), ("do not file it as a bug", False),
        ("do not file it as a bug, put it on the app tracker as a story", False),
        ("don't file it on that tracker", False),
        ("I didn't ask you to file it", False), (MISREAD[0], False), ("fix it here", False),
    ):
        check(f"{'forbids' if wanted else 'does not'}: {sentence}", _forbids(sentence) is wanted)

    print("\nAn option, label by label:")
    for option, wanted in (
        ("File as a bug", True), ("File bugs for both", True), ("Log it as a bug", True),
        ("Create tickets for the rest", True), ("Create a new item", True),
        ("Create a card for the rest", True), ("Track it separately", True),
        ("Add a separate card for totals", False), ("Add a new menu item", False),
        ("Create a menu item for exports", False), ("Show open issues only", False),
        ("Handle both separately", False), ("Save the file as a card", False),
    ):
        check(f"{'offered' if wanted else 'admitted'}: {option}",
              bool(offers_filing(question(option, "Fix it here"))) is wanted)

    print("\nThe surface:")
    try:
        import config  # noqa: PLC0415 -- the one reader of the surface's parts

        surface = config.read_surface(str(SURFACE))
    except Exception:  # noqa: BLE001 -- an unreadable surface states nothing
        surface = ""
    check(f"the subsection `{ANCHOR}` names all three mechanisms, and the old route is gone",
          states_the_rule(surface))
    for gone in (RETIRED, RETIRED_DOUBT):
        check(f"a planted surface saying *{gone}* is not read as stating it",
              not states_the_rule(surface + f"\nIt is {gone}.\n"))
    for name in (*MECHANISMS, A_YES, ONE_OPEN, PUT_TO_THEM, COVERS):
        at = surface.find(f"### {ANCHOR}")
        planted = surface[:at] + _folded_plant(surface[at:], name)
        check(f"nor is one whose subsection does not name {name}", not states_the_rule(planted))

    print(f"\n{'FAILED' if failures else 'passed'}: {failures} failure(s).")
    return 1 if failures else 0


class _Arguments(argparse.Namespace):
    self_test: bool = False


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        return self_test()
    parser.print_help()
    return 2


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
