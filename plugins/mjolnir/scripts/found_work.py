#!/usr/bin/env python3
"""Whether a new item may be filed while this session holds an item, or has landed one.

The rule is `schema.md § Nothing is deferred -> What holds found work to its item`, and none of it is
restated here: work a session finds belongs to the item it holds or has just landed, and is filed as
an item of its own only where the person typed the request. This module is the one reading two of
that rule's three mechanisms share:

- **the port**, whose `create_item` asks `create_refusal` before it creates anything (`port.py`);
- **the question hook**, which asks `question_refusal` before a question reaches the person
  (`named_work.py`).

The third, the `Stop` hook's reopening route, reads `holder.standing` itself, as this does.

⛔ **What the person typed is read off the session's transcript, never off a flag alone.** A role
quotes the words (`--asked`), and the quotation admits a filing only where it stands in a prompt the
harness marks as the person's. A pick from a question's options is a tool result, so it is no ask,
and neither is text typed into a question's own free-text answer.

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
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import entering  # noqa: E402 -- the path is set two lines up
import holder  # noqa: E402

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

ASKED_FLAG = "--asked"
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
    """One prompt the person typed: its words, and the slash command it is, where it is one."""

    text: str
    command: str = ""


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


def typed_prompts(records: Iterable[dict[str, object]]) -> list[Typed]:
    """Every prompt the person typed in the session, in order."""
    read = list(records)
    marked = any(record.get("type") == "user" and _origin(record) for record in read)
    found: list[Typed] = []
    for record in read:
        if record.get("type") == "attachment":
            queued = _block(record.get("attachment"))
            if (queued.get("type") != "queued_command" or queued.get("commandMode") != "prompt"
                    or _origin(queued) != _HUMAN or record.get("isSidechain")):
                continue
            said = _said(queued.get("prompt"))
        elif _is_typed(record, marked):
            said = _said(_block(record.get("message")).get("content"))
        else:
            continue
        said = _REMINDER.sub("", said)
        name = _COMMAND_NAME.search(said) if _COMMAND.match(said) else None
        if name:
            args = _COMMAND_ARGS.search(said)
            found.append(Typed(f"/{name.group(1)} {args.group(1) if args else ''}".strip(),
                               name.group(1)))
            continue
        own = _PASTED.sub("\n", said)
        found.append(Typed(own if own.strip() else said))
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


# --- whether the words ask for a filing ---------------------------------------
#
# ⚠️ English, apart from the slash command: a request in another language, or in a wording read here
# as none, is not recognised, and the refusal says how it is passed. A sentence with two readings is
# read as no request: that error costs a retype, and the other one files the work.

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


def _clause_before(text: str, at: int) -> str:
    """What stands before `at` in its own clause, and in the one before where that ends on a
    negation."""
    start = 0
    for found in _CLAUSE.finditer(text, 0, at):
        if not _HANGING.search(text[start:found.start()]):
            start = found.end()
    return text[start:at]


def asks_for_filing(sentence: str) -> bool:
    """Whether a sentence asks for work to be filed, rather than naming, asking about or forbidding
    a filing."""
    for found in _ASKS.finditer(sentence):
        before = _clause_before(sentence, found.start())
        noun = found.group(0).lower().startswith("file") and _A_NOUN.search(before)
        if not noun and not _NOT_ASKED.search(before):
            return True
    return False


def _folded(text: str) -> str:
    return " ".join(text.split())


def stands_in(words: str, prompts: Iterable[Typed]) -> bool:
    """Whether the words stand verbatim, whitespace folded, in a prompt the person typed."""
    wanted = _folded(words)
    return bool(wanted) and any(wanted in _folded(one.text) for one in prompts)


def asked(words: str, prompts: Iterable[Typed]) -> bool:
    """Whether the words are the person's, and the sentence they stand in asks for a filing.

    ⛔ The sentence and not the words alone: *file an issue* lifted out of *do not file an issue*
    asks for nothing. One word stands in too many sentences to be a quotation, so two are wanted.
    """
    wanted = _folded(words)
    if not wanted:
        return False
    for prompt in prompts:
        text = _folded(prompt.text)
        if wanted not in text:
            continue
        if prompt.command.rsplit(":", 1)[-1] == FILING_SKILL:
            return True
        if len(wanted.split()) < 2:
            continue
        for line in (_folded(one) for one in prompt.text.splitlines()):
            # A quotation inside one line is held to its own line's sentences; one running over
            # several is held to the prompt whole, below.
            if wanted in line and _asks_around(wanted, line):
                return True
        if not any(wanted in _folded(one) for one in prompt.text.splitlines()):
            if _asks_around(wanted, text):
                return True
    return False


def _asks_around(wanted: str, text: str) -> bool:
    """Whether a sentence of `text` that `wanted` stands in, or runs over, asks for a filing."""
    spans = [found.span() for found in _SENTENCE.finditer(text)]
    at = text.find(wanted)
    while at >= 0:
        end = at + len(wanted)
        if any(asks_for_filing(text[start:stop]) for start, stop in spans
               if start < end and stop > at):
            return True
        at = text.find(wanted, at + 1)
    return False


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


def typed_request(words: str, session: str, transcript: Path | None = None) -> bool:
    """Whether `words` are a request the person typed in this session: what the port prints them as."""
    records = read_transcript(transcript or transcript_of(session)) if session else None
    return records is not None and asked(words, typed_prompts(records))


def belongs(stood: holder.Stood) -> str:
    """The sentence naming the item found work belongs to, and what is done with it there."""
    if stood.held:
        return (f"This session holds item {stood.item} (`{stood.branch}`), so work found here "
                f"belongs to item {stood.item} and is done under it.")
    return (f"Item {stood.item} (`{stood.branch}`) landed in this session, so work found since "
            f"belongs to item {stood.item}: it is reopened (`port.py --revert-on "
            f"work_added_under_a_finished_item --argument {stood.item}`), taken again through the "
            "starting role, and the work is done there.")


# --- the port's refusal -------------------------------------------------------

_HOW = (f"Where the person typed a request to file this, pass their words as they typed them: "
        f"`{ASKED_FLAG} '<the words>'`. A pick from a question's options, or text typed into a "
        "question, is not such a request: they type it as a prompt.")


def create_refusal(words: str | None, *, session: str, cwd: str | Path,
                   skills_root: str | Path = "", transcript: Path | None = None) -> str | None:
    """Why `create_item` is refused, or None where it goes on.

    Refused while the session holds an item or has landed one, unless `words` are the person's and
    ask for the filing. ⛔ A transcript that cannot be read is no ask: it refuses, saying so. ⚠️ A
    call with no readable session is refused only from a tree whose claim a session holds, an
    unreadable identity being never the holder (§ 10).
    """
    if not session:
        for place in (cwd, skills_root):
            path = holder.record_path(place) if place else None
            who = _text((holder.read_record(path) or {}).get("session")) if path else ""
            if who:
                return (f"this call carries no readable session identity ({holder.SESSION_ENV} "
                        f"unset) and stands in a tree whose claim session {holder.short(who)} "
                        f"holds, so whose filing this is cannot be told ({CITATION})")
        return None
    records = read_transcript(transcript or transcript_of(session))
    stood = standing_for(session, cwd, skills_root, records)
    if not stood:
        damaged = holder.unread(session, _roots(cwd, skills_root, records))
        if damaged is None:
            return None
        under = (f"What this session took is kept in {damaged.name} under the clone's "
                 f"{'/'.join(holder.SESSIONS_DIR)}, which could not be read, so whether it holds or "
                 "landed an item is not known.")
    else:
        under = belongs(stood[0])
    opening = f"a new item is not filed for work found under another. {under}"
    if records is None:
        return (f"{opening} What the person typed in this session could not be read, so no request "
                f"of theirs is established, and a filing is never admitted on one nobody read "
                f"({CITATION})")
    if words is None:
        return f"{opening} {_HOW} ({CITATION})"
    prompts = typed_prompts(records)
    if asked(words, prompts):
        return None
    if stands_in(words, prompts):
        return (f"{opening} The words passed as `{ASKED_FLAG}` are the person's, and the sentence "
                f"they stand in asks for no filing. {_HOW} ({CITATION})")
    return (f"{opening} The words passed as `{ASKED_FLAG}` stand in no prompt the person typed in "
            f"this session. {_HOW} ({CITATION})")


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


_QUOTED = re.compile(r"\"([^\"\n]+)\"|“([^”\n]+)”|«([^»\n]+)»|`([^`\n]+)`")


def _quotes(tool_input: Mapping[str, object]) -> list[str]:
    said = [_text(_block(one).get("question")) for one in _items(tool_input.get("questions"))]
    return [found.group(0)[1:-1] for text in said for found in _QUOTED.finditer(text)]


def question_refusal(payload: Mapping[str, object]) -> str | None:
    """Why a question is refused for what its options offer, or None where it goes on.

    ⛔ The options are read first and the session only where one matches, so a question offering
    nothing of the kind costs no read. A question quoting the person's own typed request is
    admitted, by the check the port holds a create to.
    """
    tool_input = _block(payload.get("tool_input"))
    offered = offers_filing(tool_input)
    session = holder.identity(payload, env={})
    if not offered or not session:
        return None
    named = _text(payload.get("transcript_path"))
    records = read_transcript(Path(named) if named else None)
    stood = standing_for(session, _text(payload.get("cwd")) or ".", "", records)
    if not stood:
        return None
    quotes = _quotes(tool_input)
    if quotes and records is not None:
        prompts = typed_prompts(records)
        if any(asked(words, prompts) for words in quotes):
            return None
    listed = ", ".join(f'"{label}"' for label in offered)
    return (f"This question offers to file work found in this session, or to leave it: {listed}. "
            f"{belongs(stood[0])} Neither is an option to put to the person: offer the ways of "
            f"doing the work under item {stood[0].item}, or do it without asking. Where the person "
            "typed a request to file it, quote their words in the question's text "
            f"({CITATION}).")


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


def queued(text: str, kind: str) -> dict[str, object]:
    origin: dict[str, object] = {"kind": kind}
    attached: dict[str, object] = {"type": "queued_command", "commandMode": "prompt",
                                   "prompt": text, "origin": origin}
    return {"type": "attachment", "attachment": attached}


def question(*options: str, text: str = "What is done with this?",
             described: str = "") -> dict[str, object]:
    """The question tool's input, one question carrying the options named."""
    listed: list[object] = [{"label": one, "description": described} for one in options]
    one_question: dict[str, object] = {"question": text, "header": "Work", "options": listed,
                                       "multiSelect": False}
    return {"questions": [one_question]}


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
    """Whether the surface's subsection names all three mechanisms and the old route is gone."""
    at = surface.find(f"### {ANCHOR}")
    if at < 0 or RETIRED in _folded(surface):
        return False
    after = surface.find("\n## ", at)
    unit = surface[at:after if after > 0 else len(surface)]
    following = unit.find("\n### ", 1)
    unit = unit[:following] if following > 0 else unit
    return all(name in unit for name in MECHANISMS)


def self_test() -> int:
    failures = 0

    def check(label: str, held: bool, detail: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'}  {label}" + ("" if held else f": {detail}"))
        failures += 0 if held else 1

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
          asked("these two: file them", typed_prompts([prompt("about these two:\nfile them")])))

    with tempfile.TemporaryDirectory() as raw:
        scratch = Path(raw)
        main_checkout, tree = holder.plant_repository(scratch)
        elsewhere = scratch / "elsewhere"
        elsewhere.mkdir()
        holder.record(tree, "session-a")
        typed = write_transcript(scratch / "typed.jsonl", [
            prompt(f"{words}.", cwd=str(main_checkout)), prompt("go on", cwd=str(tree))])
        picked = write_transcript(scratch / "picked.jsonl", [prompt("go on"), pick(words)])

        def refused(said: str | None, transcript: Path, session: str = "session-a",
                    cwd: Path = main_checkout) -> str:
            return create_refusal(said, session=session, cwd=cwd, transcript=transcript) or ""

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
                check(f"{state}: a question quoting the typed request is admitted",
                      not put(question("File it as one item", "File it as two",
                                       text=f'You asked to "{words}". One item or two?'), typed))

        print("\nA filing while the item is held:")
        assert_create("held")
        assert_question("held", True)
        check("a call naming no session, from the held tree, is refused",
              "no readable session" in refused(None, typed, session="", cwd=tree))
        check("and from anywhere else it is admitted", not refused(None, typed, session=""))
        import subprocess  # noqa: PLC0415 -- the suite alone removes a tree

        subprocess.run(["git", "-C", str(main_checkout), "worktree", "remove", "--force",
                        str(tree)], check=True, capture_output=True)
        print("\nAnd once it has landed and its tree is gone:")
        assert_create("landed")
        assert_question("landed", True)
        check("landed: the refusal says the item is reopened",
              "reopened" in refused(None, typed), refused(None, typed))
        print("\nAnd where no item was ever held:")
        assert_question("nothing held", False)
        check("words nobody typed are not printed as the person's, though nothing is refused",
              not refused("words nobody typed", picked, session="session-b")
              and not typed_request("words nobody typed", "session-b", picked)
              and typed_request(words, "session-b", typed))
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
    check("a planted surface carrying the old route is not read as stating it",
          not states_the_rule(surface + f"\nThe work is {RETIRED}.\n"))
    for name in MECHANISMS:
        at = surface.find(f"### {ANCHOR}")
        planted = surface[:at] + surface[at:].replace(name, "a script")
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
    sys.exit(main(sys.argv[1:]))
