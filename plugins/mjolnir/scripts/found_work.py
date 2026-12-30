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
quotes the words (`--asked`), and the quotation admits a filing only where it stands in a prompt, or
in an answer typed into a question, that the harness marks as the person's. A pick from a role's own
options is no ask, the words being the role's.

**The message decides, and not its wording** (`asks`): one that speaks of filing and does not refuse
it is a request, and so is a yes straight after a reply that asked whether to file. It stands until
the person calls the filing off (`calls_off`). ⚠️ So a remark that mentions filing files where a
role quotes it. The filing role quotes none, and the words are printed beside the issue.

Any other message is put to the person once, in the question this module writes (`its_question`), with
every title of the request, the tracker and their own words. The answer is read off the harness's
record of it, which has to mark it as the person's (`answers`).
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

import _deploy_checks as deploy_checks  # noqa: E402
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
    prompt was queued. `at` is where its record stands in the transcript. Words typed as an answer in
    a question carry that question's text as `reply`, and as `asking` what it was about where the
    question is the check's own.
    """

    text: str
    command: str = ""
    reply: str = ""
    at: int = 0
    asking: Asking | None = None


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
        reply = ""
        waited = record.get("promptSource") == "queued"
        if record.get("type") == "attachment":
            queued = _block(record.get("attachment"))
            if queued.get("type") != "queued_command":
                continue
            replied = []
            if queued.get("commandMode") != "prompt" or _origin(queued) != _HUMAN:
                continue
            said = _said(queued.get("prompt"))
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
                               name.group(1), at=at))
            continue
        own = _PASTED.sub("\n", said)
        found.append(Typed(own if own.strip() else said, reply=reply, at=at))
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


# --- the words the check reads by ---------------------------------------------
#
# ⚠️ English, apart from the slash command. The verbs and nouns below are the only vocabulary: which
# of a person's sentences is a request is decided by `asks`, never by a list of wordings.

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
# `file` as a noun: *the file a.py*, *read file one two*.
_A_NOUN = re.compile(r"\b(?:the|a|an|this|that|each|every|which|per|of|in|new|source|edit|read|open|"
                     r"config|test)\s+$", re.IGNORECASE)
_CLAUSE = re.compile(r"[,;:—–]|\s-\s|\b(?:but|then|so)\b", re.IGNORECASE)
_NEGATION = (r"(?:do\s*n[o'’]?t|\w+n['’]t|dont|doesnt|didnt|wont|cant|shouldnt|wouldnt|cannot|never|"
             r"not|no|without|avoid|skip|stop|refrain\s+from|against|instead\s+of|rather\s+than)")
# A negation left hanging by the comma after it still governs what follows: *do not, please, file it*.
_HANGING = re.compile(rf"\b{_NEGATION}(?:\W+(?:please|just|ever|even))*\W*$", re.IGNORECASE)
_SENTENCE = re.compile(r"[^.!?\n]+(?:[.!?](?!\s|$)[^.!?\n]*)*[.!?]*")
_LEAD = (r"(?:(?:ok(?:ay)?|yes|yep|yeah|right|well|also|and|now|then|so|just|please|"
         r"go\s+ahead\s+and|let['’]?s)\b\W*)*")
_QUOTED = re.compile(r"\"([^\"\n]+)\"|“([^”\n]+)”|«([^»\n]+)»|`([^`\n]+)`")


def _ends_asking(sentence: str) -> bool:
    return sentence.rstrip(" \"')”’*_").endswith("?")


def _clause_before(text: str, at: int, breaks: re.Pattern[str] = _CLAUSE,
                   hangs: re.Pattern[str] = _HANGING) -> str:
    """What stands before `at` in its own clause, and in the one before where that ends on a
    negation."""
    start = 0
    for found in breaks.finditer(text, 0, at):
        if not hangs.search(text[start:found.start()]):
            start = found.end()
    return text[start:at]


def _words(text: str) -> list[str]:
    return [found.group(0) for found in re.finditer(r"[\w'’-]+", text)]


def _folded(text: str) -> str:
    return " ".join(text.split())


# --- whether a message asks for a filing --------------------------------------

_FILING = re.compile(
    r"(?<![\w./\\-])(?P<file>fil(?:e[sd]?|ing))\b(?![/\\-]|\.\w|\s+[\w/-]+\.[a-z])"
    rf"|\b(?:create|raise|log|report|submit|write\s+up)\s+{_A_FEW}{_WORK}{_ENDS}"
    rf"|\bopen\s+{_COUNT}\s+{_A_FEW}{_WORK}{_ENDS}"
    rf"|\b(?:add|make|want|need)\s+{_COUNT}\s+{_A_FEW}{_NAMED}{_ENDS}", re.IGNORECASE)
_A_THING = re.compile(r"\b(?:the|an?|each|every|which)\s+$", re.IGNORECASE)
_WHOSE_FILE = re.compile(r"\b(?:this|that|these|those|my|your|our|its|any|some|all|other)\s+$",
                         re.IGNORECASE)
_SENTENCE_END = re.compile(r"[.!?]+(?=[\s\"')\]*_]|$)")
_BREAKS = re.compile(r"[,;:—–\n]|\s-\s|\b(?:but|then|so|please|before|until|unless|after)\b"
                     r"|\band\b(?=\s+(?:just|now)\b)", re.IGNORECASE)
_LEFT_HANGING = re.compile(
    r"\b(?:do\s*n[o'’]?t|\w+n['’]t|never|not|cannot)"
    r"(?:(?:\W+(?:please|just|ever|even))*\W*|\s*,[^,]*)$", re.IGNORECASE)
_LISTED = re.compile(r"\bn?or\s+$", re.IGNORECASE)
_NOT_AGAINST = re.compile(
    r"\b(?:(?:do\s*n[o'’]?t|never|not|(?:should|must)n['’]?t)\s+(?:(?:fail|hesitate|wait)\s+to\b"
    r"|forget(?:\s+(?:to|about))?\b)|(?<!rather you )did(?:\s+not|n['’]?t)\s+$"
    r"|(?:did|have|had|is|are|was|were|should|could|would)n['’]?t\s+(?:i|we|you)\b)", re.IGNORECASE)
_WHY = re.compile(rf"^\W*{_LEAD}why\b", re.IGNORECASE)
_ORDERS_NOT = re.compile(
    r"\b(?:do\s*n[o'’]?t|never|(?:should|must)(?:\s+not|n['’]?t)|not\s+to|no\s+(?:need|reason|point))\b",
    re.IGNORECASE)
_RIGHT_BEFORE = re.compile(
    r"\b(?:not|cannot|wo?n['’]?t|can['’]?t|stop|quit|cancel|avoid|skip|without|against|instead\s+of|"
    r"than(?:\s+to)?|refrain\s+from|forget(?:\s+about)?|hold(?:ing)?\s+off(?:\s+(?:on|from|with))?)"
    r"\s+(?:(?:just|even|ever)\s+)?$", re.IGNORECASE)
_NO_BEFORE = re.compile(r"\bno\s+(?:(?:more|further)\s+)?$", re.IGNORECASE)
_NOT_YET = re.compile(r"(?:\b(?:not|never)|n['’]t)\s+$", re.IGNORECASE)
_NEGATED = re.compile(rf"\b(?:{_NEGATION}|nobody|no\s+one|nothing|none)\b", re.IGNORECASE)
_ASKING_ABOUT_IT = re.compile(r"\bask(?:s|ed|ing)?\b.*\b(?:whether|if|about)\b", re.IGNORECASE)
_ANSWERED_NO = re.compile(
    r"\s*\?[\s\"')\]*_]*(?:no(?!\s+(?:rush|hurry|worries|problem))|nope|nah|never)\b", re.IGNORECASE)
_ITS_OBJECT = re.compile(rf"\s+(?:{_THEM}|(?:{_COUNT}|the)\b|{_WORK}\b)", re.IGNORECASE)
_KIND_OF_FILE = re.compile(
    r"(?:\b(?:the|an?|each|every|which|this|that|these|those|my|your|our|its|any|some|all|other)"
    r"(?:\s+(?!(?:and|or|to|you|please|then|just|now|i|we)\b)[\w.'’-]+){1,2}"
    r"|\b(?:source|config|test|log|lock|text|generated|new|open|edit|read))\s+$", re.IGNORECASE)
_LED_TO = re.compile(
    r"\b(?:to|be|worth|need|want\s+(?:it|this|that|these|those|them))\s+(?:just\s+)?$", re.IGNORECASE)
_NOTHING = re.compile(r"\s+(?:nothing|none|no|neither)\b", re.IGNORECASE)


def _names_a_file(word: str, before: str, after: str) -> bool:
    if word not in ("file", "files") or _ITS_OBJECT.match(after):
        return bool(word in ("file", "files") and _WHOSE_FILE.search(before))
    return bool(word == "files" or _WHOSE_FILE.search(before) or _KIND_OF_FILE.search(before))


def _refuses(word: str, before: str, after: str) -> bool:
    if word in ("file", "filing") and _NOTHING.match(after):
        return True
    if not word and re.search(r"\bno\b", after, re.IGNORECASE):
        return True
    if _WHY.search(before) or word == "filed" and _NOT_YET.search(before):
        return False
    before = _NOT_AGAINST.sub(" ", before)
    return bool(_ORDERS_NOT.search(before) or _RIGHT_BEFORE.search(before)
                or word == "filing" and _NO_BEFORE.search(before)
                or _LED_TO.search(before) and _NEGATED.search(before))


def filing_words(text: str) -> list[bool]:
    found: list[bool] = []
    for one in _FILING.finditer(text):
        ended = [end.end() for end in _SENTENCE_END.finditer(text, 0, one.start())]
        start = ended[-1] if ended else 0
        before = _clause_before(text[start:], one.start() - start, _BREAKS, _LEFT_HANGING)
        word = _text(one.group("file")).lower()
        if _LISTED.search(before):
            before = text[start:one.start()]
        named, after = text[:one.start()], text[one.end():]
        if (_A_THING.search(named) or _names_a_file(word, named, after)
                or _ASKING_ABOUT_IT.search(before)):
            continue
        closes = [close.start() for close in (_BREAKS.search(after), _SENTENCE_END.search(after))
                  if close]
        if word == "filing" and _NEGATED.search(after[:min(closes, default=len(after))]):
            continue
        ends = _SENTENCE_END.search(after)
        found.append(_refuses(word, before, after if word else one.group(0))
                     or bool(ends and _ANSWERED_NO.match(after[ends.start():])))
    return found


_SHOWN_TEXT = re.compile(r"^[ \t]*(```|~~~).*?(?:^[ \t]*\1[^\n]*$|\Z)|^[ \t]*>[^\n]*$",
                         re.MULTILINE | re.DOTALL)
_WRAPPED = re.compile(r"(?<=\S)\n(?=[a-z])")


def _questions(reply: str) -> list[str]:
    said = _WRAPPED.sub(" ", _SHOWN_TEXT.sub("", reply))
    return [one.group(0) for one in _SENTENCE.finditer(said) if _ends_asking(one.group(0))]


def asked_to_file(reply: str) -> bool:
    return any(not all(filing_words(one)) for one in _questions(reply) if filing_words(one))


def _asked_only_to_file(reply: str) -> bool:
    put = [one for one in _questions(reply) if not _OPEN_QUESTION.search(one)]
    return bool(put) and all(filing_words(one) and not all(filing_words(one))
                             and not _A_CHOICE.search(one) for one in put)


_OPEN_QUESTION = re.compile(rf"^\W*{_LEAD}(?:if\s+so\W+)?(?:in\s+|on\s+|under\s+)?"
                            r"(?:which|what|where|who|when|how)\b", re.IGNORECASE)
_A_CHOICE = re.compile(r"\bor\b(?!\s+not\b)", re.IGNORECASE)
_SAYS_YES = re.compile(rf"^\W*{_LEAD}(?:yes|yep|yeah|yup|sure|agreed|of\s+course)\b", re.IGNORECASE)
_ONLY_AGREES = re.compile(
    r"\W*(?:(?:y|yes|ok(?:ay)?|sure|right|well|go(?:\s+(?:ahead|on|for\s+it))?|do|please|thanks|now|then|"
    r"and|also|just|it|that|so|them|these|those|both|all|everything|each|every|of|one|ones|two|three|"
    r"four|five|six|\d+|the|first|second|third|last|other|others|rest)\b\W*)+", re.IGNORECASE)
_ANOTHER_WAY = re.compile(r"\b(?:fix(?:es|ed|ing)?|leave|skip|later|instead|wait|here)\b",
                          re.IGNORECASE)
_NO = r"(?:no|nope|nah|n|neither|none)"
_SAYS_NO = re.compile(rf"^\W*{_LEAD}{_NO}\b", re.IGNORECASE)
_STOPS = re.compile(
    rf"\W*{_LEAD}(?:(?:{_NO}|stop|wait|cancel|hold\s+on|never\s*mind|forget|do\s*n[o'’]?t)\b\W*)+"
    rf"(?:(?:{_THEM}|the\s+filing|(?:the|this|that|these|those)\s+{_WORK}|thanks|thank\s+you|please|now|of|"
    r"about|actually)\b\W*)*", re.IGNORECASE)
_LONGEST_NO_IN_WORDS = 6


def _agrees(said: Typed) -> bool:
    return bool((_SAYS_YES.search(said.text) or _ONLY_AGREES.fullmatch(said.text))
                and not _ends_asking(said.text.strip())
                and not _NEGATED.search(said.text) and not _ANOTHER_WAY.search(said.text)
                and (said.asking is not None or _asked_only_to_file(said.reply)))


def asks(said: Typed) -> bool:
    if said.command.rsplit(":", 1)[-1] == FILING_SKILL:
        return True
    words = filing_words(said.text)
    return not any(words) if words else _agrees(said)


def calls_off(said: Typed) -> bool:
    words = filing_words(said.text)
    if words or said.command:
        return bool(words) and all(words) and not asks(said)
    if asked_to_file(said.reply):
        return bool(_STOPS.fullmatch(said.text) or _SAYS_NO.search(said.text)
                    and len(_words(said.text)) <= _LONGEST_NO_IN_WORDS)
    if not _STOPS.fullmatch(said.text) or _questions(said.reply):
        return False
    return not said.reply.strip() or bool(filing_words(said.reply))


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


def _plainly_off(said: Typed) -> bool:
    spoken = [one.group(0) for one in _SENTENCE.finditer(" ".join(said.text.splitlines()))
              if filing_words(one.group(0))]
    return all(_forbids(one) for one in spoken)


# --- what the person said, and the request it is ------------------------------


def _placed(said: Typed) -> int:
    return said.at


def person_said(records: Iterable[dict[str, object]]) -> list[Typed]:
    read = list(records)
    return sorted([*typed_prompts(read), *answered_words(read)], key=_placed)


def stands_in(words: str, prompts: Iterable[Typed]) -> bool:
    """Whether the words stand verbatim, whitespace folded, in a prompt the person typed."""
    wanted = _folded(words)
    return bool(wanted) and any(wanted in _folded(one.text) for one in prompts)


def _holding(words: str, said: Iterable[Typed]) -> list[Typed]:
    return [one for one in reversed(list(said)) if stands_in(words, [one])]


@dataclass(frozen=True)
class Request:
    """The person's request, and what it was about: what a reader judges the filing by.

    `answer` is what they picked, or typed, on the check's own question, empty for any other.
    """

    about: str
    answer: str = ""


def _last_off(said: Iterable[Typed]) -> Typed | None:
    return next((one for one in reversed(list(said)) if one.asking is None and calls_off(one)), None)


def _since(said: list[Typed], at: int, off: Typed | None) -> list[Typed]:
    cut = max(at, off.at if off else -1)
    return [one for one in said
            if one.at > cut or one is off and off.at > at and not _plainly_off(off)]


def admitted(words: str, said: Iterable[Typed]) -> Request | None:
    """The request the words are, or None: a message they stand in asks for a filing, and the person
    has not called it off since. ⛔ A request is never spent: only their own word ends it."""
    listed = list(said)
    for one in _holding(words, _since(listed, -1, _last_off(listed))):
        if asks(one):
            return Request(_about(_folded(words), one))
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
    if wanted.rstrip(" .!") == text.rstrip(" .!"):
        return _cut(prompt.reply.strip()) or NOTHING_BEFORE
    return text if len(text) <= _SHOWN else _cut(text[:text.rfind(wanted) + len(wanted)])


def asked_report(words: str, request: Request | None) -> dict[str, object]:
    """What the port prints of the words: as the person's only where they are, and then beside what
    they were about."""
    if request is None:
        return {"asked_not_typed_by_the_person": words}
    said: dict[str, object] = {"asked": words, "asked_about": request.about}
    return {**said, "asked_answer": request.answer} if request.answer else said


# --- the question the check puts itself ---------------------------------------
#
# Laid out by § 8: each fact on a line of its own, the ask last and alone. Every value is folded, so
# none runs over its line and the text reads back one way only.

QUESTION_TOOL = "AskUserQuestion"
_OPENING = "Your message does not plainly ask for a filing, so nothing is filed yet."
_THE_ASK = "Do you want this item filed?"
_ASK_ALL = "Do you want these items filed?"
_ITS_HEADER = "File item"
FILE_IT = "File it"
LEAVE_IT = "Do not file it"
FILE_ALL = "File all of them"
LEAVE_ALL = "File none of them"
_HOLDS = "That holds until you call the filing off, and covers no other title and no other tracker."
_FILES = f"Files this item on that tracker. {_HOLDS}"
_FILES_ALL = f"Files every title listed, on that tracker. {_HOLDS}"
_FILES_NOTHING = "Files nothing. You are not asked again unless you type about it later."
_ITS_TEXT = re.compile(
    re.escape(_OPENING) + r"\n\nYour message: \"(?P<words>[^\n]+)\"\nTracker: (?P<tracker>[^\n]+)\n"
    rf"(?P<titles>(?:Title: \"[^\n]+\"\n)+)\n(?:{re.escape(_THE_ASK)}|{re.escape(_ASK_ALL)})")
# How long a message is shown whole.
LONGEST = 300


@dataclass(frozen=True)
class Asking:
    """What one question of the check is about: every title of one request, on one tracker."""

    titles: tuple[str, ...]
    tracker: str
    words: str


def its_question(titles: tuple[str, ...], tracker: str, words: str) -> dict[str, object]:
    """The question tool's whole input, for words that do not plainly ask for a filing."""
    several = len(titles) > 1
    listed = "".join(f'Title: "{_folded(one)}"\n' for one in titles)
    text = (f'{_OPENING}\n\nYour message: "{_folded(words)}"\nTracker: {_folded(tracker)}\n'
            f"{listed}\n{_ASK_ALL if several else _THE_ASK}")
    options: list[object] = [
        {"label": FILE_ALL if several else FILE_IT,
         "description": _FILES_ALL if several else _FILES},
        {"label": LEAVE_ALL if several else LEAVE_IT, "description": _FILES_NOTHING}]
    one: dict[str, object] = {"question": text, "header": _ITS_HEADER, "options": options,
                              "multiSelect": False}
    return {"questions": [one]}


def read_its_question(tool_input: Mapping[str, object]) -> Asking | None:
    """What the question is about where the input is exactly one the check writes, or None.

    ⛔ An equality and not a likeness: the input is composed again from the values read out of it, so
    a changed label, a third option or a second question is a role's own menu.
    """
    listed = _items(tool_input.get("questions"))
    one = _block(listed[0]) if len(listed) == 1 else {}
    found = _ITS_TEXT.fullmatch(_text(one.get("question")))
    if found is None:
        return None
    titles = tuple(line[len('Title: "'):-1] for line in _text(found["titles"]).splitlines())
    asking = Asking(titles, found["tracker"], found["words"])
    whole: dict[str, object] = {**tool_input, "questions": [{"multiSelect": False, **one}]}
    return asking if whole == its_question(asking.titles, asking.tracker, asking.words) else None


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
    """What came back on one question of the check, `at` being where its record stands and `said`
    what the person typed into it or the option they picked."""

    asking: Asking
    kind: str
    at: int
    text: str
    said: str = ""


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


_FILES_THAT = re.compile(rf"^\W*(?:no\b\W+)?{_LEAD}file\s+(?:it|this|that)\b", re.IGNORECASE)
_FILES_THOSE = re.compile(rf"^\W*(?:no\b\W+)?{_LEAD}file\s+(?:them|these|both|all|everything)\b",
                          re.IGNORECASE)
_NOT_ALL = re.compile(r"\b(?:but|except|only|not)\b", re.IGNORECASE)
_SOME_OF = re.compile(r"\b(?:one|first|second|third|last|other|rest|\d+)\b", re.IGNORECASE)


def _typed_kind(said: Typed, titles: tuple[str, ...]) -> str:
    spoken = [one.group(0) for one in _SENTENCE.finditer(said.text) if _words(one.group(0))]
    opens = spoken[0] if spoken else ""
    words = filing_words(said.text)
    part = len(titles) > 1 and (_NOT_ALL.search(opens) or _SOME_OF.search(opens))
    if (not _ends_asking(opens) and not any(words) and not any(map(_STOPS.fullmatch, spoken[1:]))
            and (_FILES_THAT.search(opens) and not part
                 or _FILES_THOSE.search(opens) and not _NOT_ALL.search(opens))):
        return YES
    if not words and _agrees(said) and not (len(titles) > 1 and _SOME_OF.search(said.text)):
        return YES
    if calls_off(said) or not words and _SAYS_NO.search(said.text):
        return NO
    return OWN_WORDS


def answers(records: Iterable[Mapping[str, object]]) -> list[Answer]:
    """Every answer to a question of the check, in order."""
    read = list(records)
    typed = {one.at: one for one in answered_words(read) if one.asking}
    found: list[Answer] = []
    for asking, kind, at, text in results(read, read_its_question, {
            FILE_IT: YES, LEAVE_IT: NO, FILE_ALL: YES, LEAVE_ALL: NO}):
        own = typed.get(at) if kind == OWN_WORDS else None
        several = len(asking.titles) > 1
        picked = {YES: FILE_ALL if several else FILE_IT,
                  NO: LEAVE_ALL if several else LEAVE_IT}.get(kind, "")
        found.append(Answer(asking, _typed_kind(own, asking.titles) if own else kind, at, text,
                            _folded(own.text) if own else picked))
    return found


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
                    found.append(Typed(own, reply=text, at=at,
                                       asking=read_its_question({"questions": asked_with})))
    return found


def _yes_stands(answer: Answer, said: Iterable[Typed]) -> bool:
    """Whether an answer is a yes, and the person has not called the filing off since."""
    off = _last_off(said)
    return answer.kind == YES and (off is None or off.at < answer.at)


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
    """The person's message `words` stand in, in a session nothing is asked of, or None: what
    `asked_report` prints them as."""
    records = read_transcript(transcript or transcript_of(session)) if session else None
    held = _holding(words, person_said(records)) if records is not None else []
    return Request(_about(_folded(words), held[0])) if held else None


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

ALSO_FLAG = "--also-title"
_HOW = (f"Where the person typed a message asking for this, as a prompt or as their own answer in a "
        f"question, pass their words as they typed them: `{ASKED_FLAG} '<the words>'`. Where that "
        "message does not plainly ask for a filing, the create files nothing and prints a question "
        "to put to them. An option they picked in any other question is no request.")
_ANSWERED = {
    OWN_WORDS: " The person answered this question in words of their own: act on those first, pass "
               f"them as `{ASKED_FLAG}` where they ask for a filing, and put it again only where they "
               "still want this one.",
    NOBODY: " The last time it was put, it closed with nobody answering.",
}


@dataclass(frozen=True)
class Verdict:
    """What a create is answered: a refusal, a question to put to the person first, with why, or
    neither, and then the request that admits it where one was needed."""
    refusal: str = ""
    question: dict[str, object] | None = None
    why: str = ""
    request: Request | None = None
    start: int | None = None


def _the_start(records: Iterable[dict[str, object]], spent: Iterable[int]) -> Typed | None:
    used = set(spent)
    return next((one for one in reversed(typed_prompts(records))
                 if one.command.rsplit(":", 1)[-1] == deploy_checks.SKILL and one.at not in used),
                None)


def _umbrella_verdict(run: str, title: str, session: str, root: str | Path,
                      records: list[dict[str, object]] | None) -> Verdict | None:
    """The verdict on the umbrella item of `run`, or None where the words typed decide it."""
    try:
        kept = deploy_checks.load(str(root or "."), run)
        spent = deploy_checks.spent_starts(session, str(root or "."))
    except deploy_checks.CheckError as error:
        return Verdict(f"`{deploy_checks.FLAG}` names a run that is not established: {error}")
    refusal = ""
    if not deploy_checks.is_open(kept) or session not in _items(kept.get("sessions")):
        refusal = "is no open run of this session"
    elif kept.get("umbrella"):
        refusal = (f"already has its umbrella item {kept['umbrella']}, and every other defect goes "
                   "into that one")
    elif not deploy_checks.found_defects(kept):
        refusal = "has no closed round with a defect in it, so there is nothing to file"
    elif title.strip() != deploy_checks.title_for(_text(kept.get("target"))):
        refusal = (f"admits one item, titled {deploy_checks.title_for(_text(kept.get('target')))!r}, "
                   "and this is another")
    if refusal:
        return Verdict(f"the deploy check {run!r} {refusal} ({deploy_checks.CITATION})")
    start = _the_start(records, spent) if records is not None else None
    return Verdict(request=Request(start.text), start=start.at) if start else None


def create_verdict(words: str | None, *, title: str, tracker: Callable[[], str], session: str,
                   cwd: str | Path, skills_root: str | Path = "",
                   transcript: Path | None = None, also: tuple[str, ...] = (),
                   deploy_check: str | None = None) -> Verdict:
    """Whether `create_item` goes on, is refused, or waits on a question put to the person.

    Asked only while the session holds an item or has landed one. `words` out of a message of the
    person's that asks for a filing admit it; out of any other message of theirs they come back as the
    question to put, `also` being the other titles of the same request it lists. ⛔ A transcript that
    cannot be read is no ask: it refuses, saying so. ⚠️ A call with no readable session is refused
    only from a tree whose claim a session holds, an unreadable identity being never the holder (§
    10).

    `deploy_check` names the run of § 63 the create is the umbrella item of. The person's own start of
    that skill admits it, once; a start that is not read as theirs is judged by the words, as any
    other create is. While such a run is open every other create is judged by the words too.

    `tracker` names the tracker for the person, and is asked for only where an answer or a question
    needs it: every refusal that does not comes before the configuration is read.
    """
    if not session:
        if deploy_check is not None:
            return Verdict(f"this call carries no readable session identity ({holder.SESSION_ENV} "
                           f"unset), so whose run {deploy_check!r} is cannot be told "
                           f"({deploy_checks.CITATION})")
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
    if deploy_check is not None:
        given = _umbrella_verdict(deploy_check, title, session, skills_root or cwd, records)
        if given is not None:
            return given
    stood = standing_for(session, cwd, skills_root, records)
    try:
        checking = deploy_checks.open_in(session, _roots(cwd, skills_root, records))
    except deploy_checks.CheckError as error:
        return Verdict(f"whether this session is checking a deploy is not known: {error}")
    if not stood and checking:
        under = (f"This session is checking the deploy to {checking[0]['target']}, whose start "
                 "admits one umbrella item and no other, so work found in it goes into that item.")
    elif not stood:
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
    return _verdict_on(words, tuple(map(_folded, (title, *also))), tracker, records, under)


def _verdict_on(words: str, titles: tuple[str, ...], tracker: Callable[[], str],
                records: list[dict[str, object]], under: str) -> Verdict:
    """The verdict on words passed for the first of `titles`, the rest being the same request's, and
    `under` naming the item found work belongs to."""

    def refused(fault: str, how: str = _HOW) -> Verdict:
        # The wording is what decided this one, so it is said before the item is.
        return Verdict(f"the words passed as `{ASKED_FLAG}` {fault}, so a new item is not filed on "
                       f"them. {how} {under} ({CITATION})")

    said = person_said(records)
    if not stands_in(words, said):
        return refused("stand in nothing the person typed in this session")
    title, every = titles[0], answers(records)
    where = _folded(tracker()) if any(title in one.asking.titles for one in every) else ""
    put = [one for one in every if title in one.asking.titles and one.asking.tracker == where]
    settled = next((one for one in reversed(put) if one.kind in (YES, NO, DISMISSED)), None)
    if settled is not None and _yes_stands(settled, said):
        return Verdict(request=Request(settled.text, answer=settled.said))
    turned = settled if settled is not None and settled.kind != YES else None
    off = _last_off(said)
    readable = _since(said, turned.at if turned else -1, off)
    held = _holding(words, readable)
    if not held:
        later = "Only a message they type later is read for a request again."
        if off is not None and (turned is None or off.at > turned.at):
            return refused("stand in a message that says not to file" if stands_in(words, [off])
                           else "were typed before the person called the filing off", later)
        no = turned is not None and turned.kind == NO
        return refused(
            "were typed before the person " + ("answered that it is not to be filed" if no else
                                               "closed the question about it without an answer"),
            f"That holds for this title on this tracker, and no other title is a way round it. {later}")
    asking = next((one for one in held if asks(one)), None)
    if asking is not None:
        return Verdict(request=Request(_about(_folded(words), asking)))
    last = put[-1] if put else None
    if last is not None and last.kind == UNMARKED and held[0].at < last.at:
        return refused(
            "were put to the person, and this harness's record of the answer does not show that a "
            "person gave it",
            f"The question is not put again: a request typed as a prompt, `{ENOUGH}`, files it.")
    where = where or _folded(tracker())
    if not title or not where:
        return refused(f"do not plainly ask for a filing, and this create names no "
                       f"{'title' if not title else 'tracker'} to ask the person about")
    shown = shown_words(words, readable)
    if not shown:
        return refused(f"are over {LONGEST} characters of a longer prompt, too long to show the "
                       "person", f"Pass the part that asks: `{ASKED_FLAG} '<the words>'`.")
    answered = {name for one in every if one.asking.tracker == where
                and one.kind in (YES, NO, DISMISSED)
                and (one.at > held[0].at or _yes_stands(one, said)) for name in one.asking.titles}
    listed = [title]
    for one in titles[1:]:
        if one and one not in answered and one not in listed:
            listed.append(one)
    why = ("speak against the filing in part" if filing_words(held[0].text)
           else "stand in a message that says nothing of filing")
    other = (" Another message the person typed asks for a filing: where it asks for this work, pass "
             f"its words as `{ASKED_FLAG}` and put no question." if any(map(asks, readable)) else "")
    return Verdict(
        question=its_question(tuple(listed), where, shown),
        why=(f"the words passed as `{ASKED_FLAG}` {why}, so nothing is filed yet and the person is "
             f"asked.{other}{_ANSWERED.get(last.kind, '') if last else ''} Put `question` through the "
             "question tool exactly as printed, alone in its call, then run this same command again: "
             "the answer is read from the session's own record. It covers every title it lists on "
             "this tracker, until the person calls the filing off, so the other items of one request "
             f"are named beside this one with `{ALSO_FLAG}` ({CITATION})"))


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
            and shown_words(asking.words, person_said(records)) == asking.words)


def question_refusal(payload: Mapping[str, object]) -> str | None:
    """Why a question is refused for what its options offer, or None where it goes on.

    ⛔ The options are read first and the session only where one matches, so a question offering
    nothing of the kind costs no read. A question quoting the person's own request is admitted: a
    message that asks for a filing, or one they confirmed on the check's own question.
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
        said = person_said(records)
        confirmed = {one.asking.words for one in answers(records) if _yes_stands(one, said)}
        if any(admitted(words, said) or _folded(words) in confirmed for words in quotes):
            return None
    listed = ", ".join(f'"{label}"' for label in offered)
    return (f"This question offers to file work found in this session, or to leave it: {listed}. "
            f"{belongs(stood[0])} Neither is an option to put to the person: offer the ways of "
            f"doing the work under item {stood[0].item}, or do it without asking. Where the person "
            "typed a message asking to file it, quote their words in the question's text. Where "
            f"those do not plainly ask for a filing, run `create_item` with the title and `{ASKED_FLAG}` "
            f"first: it files nothing on them and prints the question to put ({CITATION}).")
