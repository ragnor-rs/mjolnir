from __future__ import annotations

import re
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from _merge_record import AHEAD_CITATION  # noqa: E402

CITATION = AHEAD_CITATION
STANDS, OPEN, ENDED, NONE = "stands", "open", "ended", "none"
WIDE = "Merge this one, and do not ask again in this session"
ONLY_THIS = "Merge this pull request only"
NOT_NOW = "Not now"
OPTIONS = (
    (WIDE, "Approves this commit, and each later merge of this session once every check on it is "
           "green. It ends with the session, or when you say so."),
    (ONLY_THIS, "Approves this commit alone. The next merge is asked."),
    (NOT_NOW, "Approves nothing. The change stays open."),
)
QUOTED_CHARS = 300
CHANGE, ISSUE, EITHER = "change", "issue", "either"


@dataclass(frozen=True)
class Named:
    kind: str
    number: str
    slug: str = ""


@dataclass(frozen=True)
class Standing:
    state: str = NONE
    words: str = ""
    at: str = ""
    named: tuple[Named, ...] = ()


@dataclass(frozen=True)
class Said:
    state: str
    words: str = ""
    named: tuple[Named, ...] = ()


_FENCED = re.compile(r"```.*?(?:```|\Z)|~~~.*?(?:~~~|\Z)", re.DOTALL)
_BLOCK_QUOTE = re.compile(r"^\s*>.*$", re.MULTILINE)
_QUOTED = re.compile(r"\"[^\"]*\"|“[^”]*”|«[^»]*»|`[^`]*`|(?<!\w)'[^'\n]*'(?!\w)")
_COMMAND = re.compile(r"\A\s*/\S+\s*")
_PASTED = re.compile(r"<pasted_content.*</pasted_content>|<pasted_content.*", re.DOTALL)
_SENTENCE_END = re.compile(r"(?<=[.!?;])\s+|\n+")

_LINK = re.compile(
    r"https?://[^\s/]+/(?P<slug>[\w.-]+/[\w.-]+)/(?P<kind>pull|issues)/(?P<number>\d+)[^\s,;)]*")
_ADDRESS = re.compile(r"(?<![\w./-])(?P<slug>[\w.-]+/[\w.-]+)#(?P<number>\d+)")
_LISTED = re.compile(
    r"\b(?P<kind>pull requests?|prs?|issues?|items?|tickets?)\s*(?:numbers?\s*)?"
    r"(?P<numbers>#?\d+(?:\s*(?:,\s*and|,|and|or|&)\s*#?\d+)*)", re.IGNORECASE)
_KEYED = re.compile(r"\b[A-Z][A-Z0-9]+-\d+\b")
_BARE = re.compile(r"(?<!\w)#(?P<number>\d+)\b")
_REF = " refref "

_NOT_THE_MERGE = re.compile(
    r"\bmerg(?:e|es|ed|ing) (?:origin/)?(?:main|master|the base|upstream)\b"
    r"|\bmerge (?:conflicts?|commits?|asks?|questions?|guards?|records?|offers?|settings?"
    r"|polic(?:y|ies)|queues?|gates?)\b")
_SPEAKS = re.compile(r"\b(?:auto-?)?merg(?:e|es|ed|ing)\b")
_BY_ITSELF = re.compile(r"\bauto-?merg\w*|\bautomatic(?:ally)? (?:\w+ )?merg\w*"
                        r"|\bmerg\w* (?:\w+ )?automatically\b")
_ASKING = re.compile(r"\bask(?:s|ed|ing)?\b|\bquestions?\b|\bconfirm\w*")
_AHEAD = re.compile(r"\b(?:in advance|beforehand|ahead of time|up-?front|up front)\b")
_NEVER_ASK = re.compile(
    r"\b(?:do not|never|no need to|stop|no longer|without|need not|not have to|not need to)"
    r"(?: (?:you|to|ever|even|please|any|me|us|my|further|more|again|have|need|be|the)){0,3}"
    r" (?:ask(?:ing|ed)?|questions?|confirm(?:ation|ing)?)\b"
    r"(?: (?:me|us|again|anything|any ?more|first|every time|each time|for (?:it|them|this|that))\b)*"
    r"(?P<about> (?:about|for|to|before|whether|if|which|what|how|why|when|unless|until|on)\b"
    r"[^,]*)?")
_ABOUT_MERGING = re.compile(r"\bmerg|\b(?:about|for) (?:it|this|that|them|each|every)\b")
_LEADS = (r"(?:^|[,:(–—-] ?|\b(?:and|so|ok|okay|yes|also|then|please|but|btw) )"
          r"(?:(?:and|so|ok|okay|yes|also|then|please|but|btw),? )*")
_BETWEEN = (r"(?: (?:the|all|any|every|each|your|these|those|of|to|for|a|an|you|session|sessions|"
            r"future|later|further|next|automatic|automatically|pull|request|requests|prs?|"
            r"changes?|everything|in|advance|beforehand|now|already|them|being|it|this|that|"
            r"issues?|items?|refref|and refref|,)){0,9}?")
_APPROVES = re.compile(
    _LEADS + r"(?:(?:i|we) (?:(?:hereby|also|already|fully|now|do) )?(?:pre-?)?"
    r"(?:approve|authori[sz]e|allow|permit)" + _BETWEEN + r" (?:auto-?)?merg(?:e|es|ing)\b"
    r"|you (?:can|may|are allowed to|are free to) (?:just |now |always )?(?:auto-?)?merge\b"
    r"|(?:feel free to|go ahead and) (?:auto-?)?merge\b"
    r"|(?:auto-?)?merge (?:all|everything|each|every|any)\b"
    r"|(?:the |all |any )?merg(?:e|es|ing)(?: (?:of|for|all|the|every|prs?|refref))* "
    r"(?:is|are) (?:pre-?)?approved\b)")
_SAYS_ONLY_THAT = frozenset(
    "i we you me us my our your yourself can may do does are is be it its them they this that these "
    "those the all any every each both of to for a an in on at from into with and or but so then "
    "also just please ok okay yes btw hereby already fully always freely directly here now "
    "approve approves approved approving authorize authorise authorized authorised allow allowed "
    "permit permitted pre-approve pre-approved preapproved free feel go ahead continue proceed merge "
    "merges merging auto-merge automerge automatic automatically pull request requests pr prs change "
    "changes everything session session's sessions future later further next advance beforehand time "
    "up-front upfront up front issue issues item items refref main master again anymore more "
    "whole entire remaining rest as well too will have been".split())
_NARROWS = re.compile(r"\b(?:only|just|leave|skip|keep|hold|not|except|without|but)\b.*\brefref\b"
                      r"|\brefref\b.*\b(?:only|alone|open|first|later|except)\b")
_MERGE_WORD = re.compile(r"\b(?:auto-?)?(?:merge|merges|merging)\b")
_RESTRICTS = re.compile(r"\b(?:i|me|my|we|us|our|myself|first)\b")
_ASKS_WHY = re.compile(r"^(?:and |but |so )?(?:why|what|when|where|how|who|which|is|are|was|were|did|"
                       r"does|do|has|have|had)\b")
_POINTS = re.compile(
    r"\bmerg(?:e|es|ing) (?:of )?(?:this|that|it)\b(?! session)"
    r"|\b(?:this|that|the current) (?:issue|item|pr|pull request|change|branch|one|merge)\b"
    r"|\b(?:approve|authori[sz]e|allow|permit) (?:this|that|it)\b(?! session)")

_GREEN = re.compile(
    r"\b(?:but )?(?:only )?(?:if|when|once|after|whenever|as soon as|as long as|provided(?: that)?) "
    r"(?:(?:all|the|its|every|each|your|of|ci|host|unit) )*"
    r"(?:checks?|tests?|ci|runs?|builds?|pipelines?)(?: (?:and|or) (?:checks?|tests?|ci|builds?))?"
    r"(?: (?:are|is|have|has|all|finished|completed|and|conclude|concluded|turned|turn|go|goes|"
    r"on (?:it|them)))*"
    r" (?:green|pass(?:es|ed|ing)?|succeed(?:s|ed)?|successful)\b")
_CONDITION = re.compile(r"\b(?:if|when|once|after|unless|until|except|excluding|provided|only|"
                        r"as long as|as soon as|whenever|while|apart from|other than|but not)\b")
_CONDITION_ALONE = re.compile(r"^(?:and |but )?(?:only|unless|except|but not|not|provided|subject to|"
                              r"pending|as long as|stop|wait|ask|hold|pause)\b")
_NEGATED = re.compile(r"\b(?:not|never|no|nothing|none|neither|nor)\b")

_ENDS = (
    re.compile(r"\bask\b.*\b(?:before|prior to)\b.*\bmerg"),
    re.compile(r"\b(?:before|prior to)\b.*\bmerg.*\b(?:ask|check with|wait for|tell|show)\b"),
    re.compile(r"\b(?:me|i|my|us|we)\b.*\bbefore\b.*\bmerg"),
    re.compile(r"\b(?:not|never|no|stop|nothing)\b(?: [\w']+){0,6} (?:auto-?)?"
               r"(?:merge|merges|merging)\b"),
    re.compile(r"\b(?:not|never|no|nothing)(?: \w+)? (?:be|is|gets?|getting|to be) merged\b"),
    re.compile(r"\bmerg(?:e|ing) (?:nothing|none)\b"),
    re.compile(r"\bhold (?:off )?(?:on |with )?(?:the |all |any )*merg"),
    re.compile(r"\b(?:i|we) (?:will|shall) (?:\w+ )?merge\b"),
    re.compile(r"\b(?:i|we) (?:want|would like|need|prefer) to be asked\b"),
    re.compile(r"\bask me (?:again|first|every time|each time)\b"),
    re.compile(r"\b(?:withdraw|revoke|cancel|take back|end)\b.*\b(?:approval|merg)"),
    re.compile(r"\bno longer (?:approve|authori[sz]e|allow)"),
    re.compile(r"\b(?:i|we) (?:do )?not (?:approve|authori[sz]e|allow)\b"),
    re.compile(r"\bmerg(?:e|es|ing)\b.*\b(?:only|after|until|unless|once)\b.*\b(?:i|me|my|we|us)\b"),
    re.compile(r"\b(?:merg\w*|land)\b.*\b(?:myself|ourselves|by hand|manually)\b"),
    re.compile(r"(?:^|, ?|\b(?:please|and|but|so|now|just|always|on|you) )ask(?: me| us)?"
               r"(?: (?:again|first|always|instead|please|now|from now on|next time))*$"),
    re.compile(r"\b(?:not|never|no|stop|nothing)\b(?: [\w']+){0,4} (?:land|lands|landing|landed)\b"),
    re.compile(r"\b(?:not|never|stop|nothing)\b.*\bpush\w*\b.*\b(?:main|master)\b"),
    re.compile(r"\bunmerged\b"),
    re.compile(r"\b(?:leave|keep)\b.*\b(?:prs?|pull requests?|changes?|it|them|refref)\b.*"
               r"\bopen\b"),
    re.compile(r"\b(?:hold|skip)\b.*\b(?:prs?|pull requests?|refref)\b"),
    re.compile(r"\b(?:wait|delay|postpone)\b.*\bmerg"),
    re.compile(r"\b(?:i|me|we|us)\b.*\b(?:look|review|check|inspect)\b.*\b(?:first|before)\b"),
    re.compile(r"\b(?:i|me|we|us) (?:(?:will|would|want to|need to|like to|have to|must) )*"
               r"(?:review|look at|check|inspect)\b.*\b(?:prs?|pull requests?|merg\w*|refref)\b"),
    re.compile(r"\bchanged my mind\b"),
    re.compile(r"\bshould have asked\b|\bshould not have merged\b"),
    re.compile(r"\b(?:revert|undo|roll back)\b.*\bmerg"),
)
_BLAMES = re.compile(r"\bwhy did (?:you|it)\b.*\bmerg")
_LEAD = r"^(?:(?:please|ok|okay|now|and|then|just|you|can|could|would|will|must) )*"
_STOPS = re.compile(
    _LEAD + r"(?:halt|stop|pause|freeze|abort|cancel)(?: (?:all|the|this|your|any))*"
    r" (?:work|working|session|everything|immediately)\b")
_HALTS = re.compile(
    _LEAD + r"(?:halt|stop|pause|freeze|abort|cancel|wait|hold)"
    r"(?: (?:all|the|this|your|any|everything|it|that|work|working|session|immediately|now|here|"
    r"please|right|away|today|for|at|once|on|off|what|you|are|doing|a|minute|moment|second|me))*$")
_DECLINES = re.compile(r"^(?:no|not|later|wait|do not|leave|keep|hold|cancel|stop|nothing|skip|never)\b"
                       r"|\b(?:do|does|will) not (?:merge|land)\b|\bnot (?:now|yet)\b|, not merg")


def _part(match: re.Match[str], name: str | int) -> str:
    found: object = match[name]
    return found if isinstance(found, str) else ""


def own_words(text: str) -> str:
    said = _COMMAND.sub("", text)
    for quoted in (_PASTED, _FENCED, _BLOCK_QUOTE, _QUOTED):
        said = quoted.sub(" ", said)
    return said


def _with_references(text: str) -> tuple[str, list[Named]]:
    found: list[Named] = []

    def link(match: re.Match[str]) -> str:
        kind = CHANGE if _part(match, "kind") == "pull" else ISSUE
        found.append(Named(kind, _part(match, "number"), _part(match, "slug").lower()))
        return _REF

    def address(match: re.Match[str]) -> str:
        found.append(Named(EITHER, _part(match, "number"), _part(match, "slug").lower()))
        return _REF

    def listed(match: re.Match[str]) -> str:
        kind = CHANGE if _part(match, "kind").lower().startswith("p") else ISSUE
        numbers: list[str] = re.findall(r"\d+", _part(match, "numbers"))
        found.extend(Named(kind, number) for number in numbers)
        return _REF

    def keyed(match: re.Match[str]) -> str:
        found.append(Named(ISSUE, _part(match, 0).lower()))
        return _REF

    def bare(match: re.Match[str]) -> str:
        found.append(Named(EITHER, _part(match, "number")))
        return _REF

    for pattern, reads in ((_LINK, link), (_ADDRESS, address), (_LISTED, listed), (_KEYED, keyed),
                           (_BARE, bare)):
        text = pattern.sub(reads, text)
    return text, found


def _plain(text: str) -> str:
    said = " ".join(text.lower().replace("’", "'").split())
    said = re.sub(r"\b(?:don't|dont|don t)\b", "do not", said)
    said = re.sub(r"\bcan't\b|\bcannot\b", "can not", said)
    said = re.sub(r"\bwon't\b", "will not", said)
    said = re.sub(r"\bi'll\b", "i will", said)
    said = re.sub(r"\bi'd\b", "i would", said)
    said = re.sub(r"n't\b", " not", said)
    said = re.sub(r"\b(?:do|does|did) not stop\b", "go on", said)
    return _NOT_THE_MERGE.sub("other work", said).strip(" .!;")


@dataclass(frozen=True)
class _Sentence:
    own: str
    plain: str
    asks: bool
    named: tuple[Named, ...]


def _sentences(text: str) -> list[_Sentence]:
    found: list[_Sentence] = []
    masked, dotted = text, {_part(match, 0) for match in _LINK.finditer(text)}
    for one in dotted:
        masked = masked.replace(one, one.replace("?", "\0"))
    pieces: list[str] = _SENTENCE_END.split(masked)
    for own in pieces:
        own = own.replace("\0", "?").strip()
        if not own:
            continue
        referred, named = _with_references(own)
        found.append(_Sentence(own, _plain(referred), own.rstrip(" )").endswith("?"), tuple(named)))
    return found


def _without_asking(plain: str) -> tuple[str, bool, bool]:
    left, ahead, other = plain, bool(_AHEAD.search(plain)), False
    for match in _NEVER_ASK.finditer(plain):
        about = _part(match, "about")
        if about and not _ABOUT_MERGING.search(about):
            other = True
        else:
            ahead = True
        left = left.replace(_part(match, 0), " ", 1)
    return " ".join(left.split()), ahead, other


def _halts(plain: str) -> bool:
    clauses: list[str] = re.split(r"[,:–—]| - ", plain)
    return any(_HALTS.match(clause.strip()) or _STOPS.match(clause.strip()) for clause in clauses)


def _ends(left: str, asks: bool) -> bool:
    if asks and _ASKS_WHY.match(left):
        return bool(_BLAMES.search(left))
    return any(rule.search(left) for rule in _ENDS) or _halts(left)


def _says_more(left: str) -> bool:
    words = (word.strip("'\"/,:()|&–—-") for word in left.split())
    return any(word and word not in _SAYS_ONLY_THAT for word in words)


def said_in(text: str) -> Said:
    sentences = _sentences(own_words(text))
    approving: list[_Sentence] = []
    advancing: list[_Sentence] = []
    ends = unclear = speaks = asking = by_itself = other = restricts = False
    for one in sentences:
        plain = _GREEN.sub(" ", one.plain)
        left, ahead, elsewhere = _without_asking(plain)
        merging = bool(_SPEAKS.search(one.plain))
        approves = bool(_APPROVES.search(left)) and not one.asks
        more = _says_more(left)
        ahead = ahead and (merging or approves or not more or bool(_NEVER_ASK.search(plain)))
        ends = ends or _ends(left, one.asks)
        restricts = restricts or (not one.asks and not approves and bool(
            _MERGE_WORD.search(left) and (_CONDITION.search(left) or _NEGATED.search(left)
                                          or _RESTRICTS.search(left))))
        speaks = speaks or merging
        asking = asking or bool(_ASKING.search(one.plain) or _AHEAD.search(one.plain))
        by_itself = by_itself or bool(_BY_ITSELF.search(one.plain))
        other = other or elsewhere
        if ahead and not one.asks:
            advancing.append(one)
        if approves:
            approving.append(one)
        if merging or approves or ahead:
            unclear = unclear or one.asks or bool(
                _CONDITION.search(plain) or _NEGATED.search(left)
                or ((approves or ahead) and more)
                or _NARROWS.search(left)
                or (_POINTS.search(left) and not one.named))
        else:
            unclear = unclear or bool(_CONDITION_ALONE.search(plain) or _NARROWS.search(plain))
    plainly = bool(approving and advancing) and not unclear and not other
    if ends:
        return Said(OPEN if approving and advancing else ENDED)
    if plainly:
        quoted = [one for one in sentences if one in approving or one in advancing]
        words = " ".join(" ".join(one.own for one in quoted).split())
        if len(words) > QUOTED_CHARS:
            words = words[:QUOTED_CHARS - 1].rstrip() + "…"
        return Said(STANDS, words, tuple(ref for one in quoted for ref in one.named))
    if restricts or (speaks and (asking or by_itself or advancing)):
        return Said(OPEN)
    return Said(NONE)


def _holds_the_wide_option(tool_input: Mapping[str, object]) -> bool | None:
    from found_work import _block, _items, _text  # noqa: PLC0415

    listed = _items(tool_input.get("questions"))
    if len(listed) != 1:
        return None
    labels = [_text(_block(one).get("label")) for one in _items(_block(listed[0]).get("options"))]
    return True if WIDE in labels else None


def _asks_about_merging(tool_input: Mapping[str, object]) -> bool | None:
    from found_work import _block, _items, _text  # noqa: PLC0415

    listed = _items(tool_input.get("questions"))
    if not listed or _holds_the_wide_option(tool_input):
        return None
    put = _block(listed[0])
    asked = _plain(f"{_text(put.get('header'))} {_text(put.get('question'))}")
    return True if _SPEAKS.search(asked) else None


def _declining_labels(records: Iterable[Mapping[str, object]]) -> dict[str, str]:
    from found_work import QUESTION_TOOL, _block, _items, _text  # noqa: PLC0415

    found: dict[str, str] = {}
    for record in records:
        if record.get("type") != "assistant":
            continue
        for part in map(_block, _items(_block(record.get("message")).get("content"))):
            if part.get("name") != QUESTION_TOOL:
                continue
            for one in map(_block, _items(_block(part.get("input")).get("questions"))):
                labels = [_text(_block(each).get("label")) for each in _items(one.get("options"))]
                found.update({label: ENDED for label in labels if _DECLINES.search(_plain(label))})
    return found


def _in_order(one: tuple[int, int, Said]) -> tuple[int, int]:
    return one[0], one[1]


def standing(records: Iterable[Mapping[str, object]]) -> Standing:
    import found_work  # noqa: PLC0415

    read: list[dict[str, object]] = [{**one} for one in records]

    def when(at: int) -> str:
        stamp = read[at].get("timestamp")
        return stamp.strip() if isinstance(stamp, str) else ""

    told: list[tuple[int, int, Said]] = []
    for typed in [*found_work.typed_prompts(read), *found_work.answered_words(read)]:
        said = said_in(typed.text)
        unproven = read[typed.at].get("promptSource") == "sdk"
        told.append((typed.at, 1, Said(OPEN) if unproven and said.state == STANDS else said))
    for _, kind, at, _ in found_work.results(
            read, _holds_the_wide_option, {WIDE: STANDS, ONLY_THIS: ENDED, NOT_NOW: ENDED}):
        told.append((at, 0, Said(STANDS, WIDE) if kind == STANDS else Said(ENDED)))
    for _, kind, at, _ in found_work.results(read, _asks_about_merging, _declining_labels(read)):
        if kind in (ENDED, found_work.DISMISSED):
            told.append((at, 0, Said(ENDED)))
    now = Standing()
    for at, _, said in sorted(told, key=_in_order):
        if said.state == NONE:
            continue
        if said.state == STANDS and when(at):
            now = Standing(STANDS, said.words, when(at), said.named)
        else:
            now = Standing(OPEN if said.state == STANDS else said.state)
    return now


def covers(approval: Standing, change: str, items: Sequence[str]) -> tuple[bool, str]:
    if not approval.named:
        return True, ""
    slug, _, number = change.lower().rpartition("#")
    carried = {one.lower().lstrip("#") for one in items}
    for one in approval.named:
        if one.slug and one.slug != slug:
            continue
        if one.kind != ISSUE and one.number == number:
            return True, ""
        if one.kind != CHANGE and one.number in carried:
            return True, one.number
    return False, ""


_ISSUE_MARK = ", for issue "


def answer(approval: Standing, issue: str = "") -> str:
    return (f'"{approval.words}", typed {approval.at}, given in advance for this session'
            + (f"{_ISSUE_MARK}{issue}" if issue else ""))


def unproved(transcript: str, change: str, head: str, record: Mapping[str, str]) -> str:
    import found_work  # noqa: PLC0415

    if record.get("at commit") != head:
        return (f"it was written at {record.get('at commit') or 'no commit'}, and an approval "
                "given in advance is recorded again for each commit")
    records = found_work.read_transcript(Path(transcript)) if transcript else None
    if records is None:
        return ("this session's own record of what was typed could not be read, so no words of "
                "the person's are shown")
    now = standing(records)
    if now.state != STANDS:
        return "no approval in advance stands in this session now"
    given, quoted = record.get("answer", ""), " ".join(answer(now).split())
    issue = given.removeprefix(quoted).removeprefix(_ISSUE_MARK)
    if given not in (quoted, f"{quoted}{_ISSUE_MARK}{issue}"):
        return "the words it quotes are not the ones that stand in this session"
    if not covers(now, change, [issue] if issue else [])[0]:
        return f"the words name another change or issue than {change}"
    return ""
