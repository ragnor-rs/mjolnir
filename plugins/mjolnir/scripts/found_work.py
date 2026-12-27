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
"""

from __future__ import annotations

import re
import sys
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import entering  # noqa: E402 -- the path is set two lines up
import holder  # noqa: E402
from _hand_backs import SYNTHETIC  # noqa: E402

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all.
CARRIER_CLASS = "guard"

CITATION = "schema § Nothing is deferred → What holds found work to its item"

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
#                                    over several; a harness's own notice carries `_hand_backs.SYNTHETIC`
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
    if message.get("model") == SYNTHETIC:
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
    import _harness_store as harness_store  # noqa: PLC0415 -- the one reading of where the harness keeps its store

    home = harness_store.harness_dir()
    if home is None or not re.fullmatch(r"[A-Za-z0-9_-]+", session):
        return None
    try:
        found = sorted((home / harness_store.SESSIONS_UNDER).glob(f"*/{session}.jsonl"),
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
