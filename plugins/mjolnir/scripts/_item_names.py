from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple, Optional

CITATION = "schema § 8 → What a reply says below the opening, and where the rest goes"

# What stands in a title's place where the tracker could not be read, so the reference is still
# not bare: the person is told the title exists and was not read, never left with a number alone.
UNREAD = "title unread"

NO_ISSUE = "no issue is behind this change"
_SAYS_NO_ISSUE = re.compile(r"(?i)\b" + r"\s+".join(NO_ISSUE.split()) + r"\b")
_WITHIN = r"(?:[^{}\n]|\n(?!\s*\n))*"
_QUOTED = re.compile("|".join(
    [opening + _WITHIN.replace("{}", closing) + f"[{closing}]"
     for opening, closing in (('"', '"'), ("“", "”"), ("«", "»"), ("„", "“”"), ("‘", "’"))]
    + [r"(?<![\w'])'(?:[^'\n]|\n(?!\s*\n)|'(?=\w))+'(?!\w)"]))
_QUOTE_MARKS = frozenset("\"“”«»„‘’'")

# The words prose puts before a work number. ⚠️ Closed lists, safe in the direction that matters: a
# word they do not carry leaves a bare reference missed, never one invented.
_NOUNS = r"(?:issues?|items?|PRs?|pull\s+requests?|changes?|tickets?|cards?|tasks?|branch(?:es)?)"

# The acts a question offers on work, as in *Take 4*, the form issue 701 measured. ⚠️ A number after
# one of these followed by a noun is a count (*start 2 agents*, *review 3 files*), so only a number
# followed by punctuation, the end, or a joining word reads as work.
_VERBS = r"(?:take|start|claim|land|merge|review|finish|close|reopen)"
_JOINING = r"(?:or|and|now|next|then|first|instead|before|after)"

# ⚠️ Neither a version nor a time: *finish 0.2.0* and *start 10:30* name no work.
_NOT_A_FIGURE = r"\b(?![.:]\d)"

# `#7`, or `owner/repo#7` as a host writes a reference to another repository: the guard stands at
# the start of the whole reference, so `abc#7` and an entity such as `&#39;` are no reference.
_BY_HASH = r"(?<![\w&/#])(?:[\w.-]+/[\w.-]+)?#(?P<hash>\d+)" + _NOT_A_FIGURE
_BY_NOUN = rf"(?P<noun>(?i:\b{_NOUNS}))\s+#?(?P<word>\d+)" + _NOT_A_FIGURE
_A_COUNT = re.compile(rf"\s+(?!(?i:{_JOINING})\b)[a-z]")
_BY_VERB = rf"(?P<act>(?i:\b{_VERBS}))\s+#?(?P<verb>\d+)" + _NOT_A_FIGURE

# A change's address on the host, the form § The loop's merge ask is required to carry. ⚠️ A closed
# list of change-page shapes: only GitHub's `/pull/N` is measured here, and the others are the
# shapes other forges are known to write. A shape missing leaves a reference missed, never one
# invented, and an item's address (`/issues/N`) is no reference at all.
_BY_ADDRESS = (r"\bhttps?://[^\s/]+(?:/[^\s/]+)*?"
               r"/(?:pull|pulls|pull-requests|-/merge_requests)/(?P<address>\d+)(?!\d)")

# More numbers a noun or an act governs, as in *PRs 598 and 599* or *take 580 or 582*: each is a
# reference of its own.
_MORE = re.compile(r"\s*(?:,|&|\band\b|\bor\b)\s*#?(\d+)" + _NOT_A_FIGURE)

# What tells a change from an item is § 8's (CITATION), cited and not restated: these are the
# nouns, the acts and, above, the address shapes that read its forms in prose.
_CHANGE = re.compile(r"(?i)^(?:PRs?|pull\s+requests?|changes?)$")
_MERGE_ACT = re.compile(r"(?i)^(?:merge|land)$")

# The noun a position in a list is written with, as in *item 1 then item 2*: refused like any
# reference, and the refusal says how to reword one.
_LISTED = re.compile(r"(?i)^items?$")

# A title is quoted as the tracker holds it, so an opening quote is what follows a titled
# reference, after at most a separator; or what closes just before it, `"Title" (#7)`. A straight
# single quote counts only after a space or a separator, so a possessive (`#7's`) is no title.
_TITLE_AFTER = re.compile(r"^\s*[:,(\-–—]?\s*(?:[\"“«„‘]|\(?\s*" + UNREAD + r")"
                          r"|^(?:\s+|\s*[:,(\-–—]\s*)'[^'\n]+'")
_TITLE_BEFORE = re.compile(r"[\"”»’]\s*[(\[]?\s*$|[^\s']'\s*[(\[]?\s*$")

# Code is not prose put to a person: a fence or a span is skipped. ⚠️ A span holding a reference
# and nothing else (`` `#4` ``) is how prose formats a number, so it is read as prose.
_CODE = re.compile(r"```.*?```|`[^`\n]*`", re.DOTALL)
_ONLY_A_REFERENCE = re.compile(r"`(?:[\w.-]+/[\w.-]+)?#\d+`|`[A-Z][A-Z0-9]+-\d+`")


def _blanked(match: re.Match[str]) -> str:
    """Code replaced by as many spaces, so every later position still indexes the same text.

    A span that is a reference alone keeps the reference, only its backticks blanked.
    """
    span = match.group(0)
    if _ONLY_A_REFERENCE.fullmatch(span):
        return " " + span[1:-1] + " "
    return " " * len(span)


def _position_titled(text: str, at: int) -> bool:
    """Whether `at` is on a line of the position statement that § 8 makes the naming itself.

    The statement (§ 8 → Where the item stands) carries the item's quoted title on its `Work` line
    and the identifier on the `Item` line under it, and the change's full address on its `PR` line.
    """
    whole = text[:at].split("\n")
    line = whole[-1].lstrip("*_ -")
    above = whole[-2].lstrip("*_ -") if len(whole) > 1 else ""
    rest = line + text[at:].split("\n", 1)[0]
    if line.startswith("Item:"):
        return above.startswith("Work:") and bool(re.search(r'["“«„]', above))
    return line.startswith("PR:") and "://" in rest


def _pattern(key: Optional[str]) -> re.Pattern[str]:
    parts = [_BY_ADDRESS, _BY_HASH, _BY_NOUN, _BY_VERB]
    if key:
        parts.append(rf"\b(?P<key>{re.escape(key)}-\d+)\b")
    return re.compile("|".join(parts))


class Occurrence(NamedTuple):
    """One place a text names work: the identifier, where it ends, and how it is named there."""

    identifier: str
    end: int
    titled: bool
    change: bool
    listed: bool = False


def occurrences(text: str, key: Optional[str] = None) -> list[Occurrence]:
    """Every place the text names work by number, in order, each read for a title beside it."""
    plain = _CODE.sub(_blanked, text)
    found: list[Occurrence] = []

    def add(one: str, start: int, end: int, change: bool, listed: bool) -> None:
        titled = bool(_TITLE_AFTER.match(plain[end:]) or _TITLE_BEFORE.search(plain[:start])
                      or _position_titled(plain, start))
        found.append(Occurrence(one, end, titled, change, listed))

    for match in _pattern(key).finditer(plain):
        one = (match.group("address") or match.group("hash") or match.group("word")
               or match.group("verb") or match.group("key"))
        if not one:
            continue
        noun = match.group("noun")
        act = match.group("act")
        change = bool(noun and _CHANGE.match(noun) or act and _MERGE_ACT.match(act)
                      or match.group("address"))
        listed = bool(noun and _LISTED.match(noun))
        group = [(one, match.start(), match.end())]
        if noun or match.group("verb"):
            at = match.end()
            while more := _MORE.match(plain, at):
                group.append((more.group(1), more.start(1), more.end()))
                at = more.end()
        # A list after an act whose last number a noun follows is a count, *start 2 or 3 agents*.
        # ⚠️ A number written with `#` is never a count: *merge #108 into main* names work.
        if match.group("verb"):
            last = group[-1][1] if len(group) > 1 else match.start("verb")
            if plain[last - 1:last] != "#" and _A_COUNT.match(plain, group[-1][2]):
                continue
        for number, start, end in group:
            add(number, start, end, change, listed)
    return found


class Unnamed(NamedTuple):
    """One reference a text does not name as § 8 asks, and the part of the naming it misses.

    `part` is `title` where no occurrence of it carries a title, and `item` where it is a change
    whose title is present and which has neither a titled item beside it nor § 8's words that it has
    none.
    """

    identifier: str
    part: str
    change: bool
    listed: bool
    without_issue: bool = False


def _spaces(match: re.Match[str]) -> str:
    return " " * len(match.group(0))


def _changes_outside_quotes(text: str, prose: str, key: Optional[str]) -> list[Occurrence]:
    seen = occurrences(text, key)
    changes = {one.identifier for one in seen if one.change}
    return [one for one in seen if one.identifier in changes and prose[one.end - 1] != " "]


def _prose(text: str) -> str:
    return _QUOTED.sub(_spaces, _CODE.sub(_blanked, text))


def _statements(text: str, key: Optional[str]) -> list[Optional[str]]:
    prose = _prose(text)
    changes = any(one.change for one in occurrences(text, key))
    named_outside = _changes_outside_quotes(text, prose, key)
    found: list[Optional[str]] = []
    for said in _SAYS_NO_ISSUE.finditer(prose):
        if _QUOTE_MARKS & {text[said.start() - 1:said.start()], text[said.end():said.end() + 1]}:
            continue
        before = [one.identifier for one in named_outside if one.end <= said.start()]
        stands_for = before[-1] if before else None
        if changes and stands_for not in found:
            found.append(stands_for)
    return found


def without_issue(text: str, key: Optional[str] = None) -> list[str]:
    return [one for one in _statements(text, key) if one is not None]


def misplaced(text: str, subject: str, key: Optional[str] = None) -> str:
    if None not in _statements(text, key):
        return ""
    return (f"{subject} says `{NO_ISSUE}` before it names any change, so the words stand for none "
            f"({CITATION}). Put them after the title of the change they are about -- "
            f'`PR #<n> "Its title", {NO_ISSUE}`.')


def unnamed(text: str, key: Optional[str] = None) -> list[Unnamed]:
    """Each reference the text makes without the naming § 8 asks of it, in first-occurrence order.

    `#7`, `PR 7` and `item #7` are one reference, `7`: on a host where items and changes share a
    sequence they are one number, and on one where they do not, a title tells them apart. A
    reference counts as titled where any occurrence carries a title. A change -- told from an item
    by the three forms § 8 states -- counts as named only where the text also names, titled,
    work that is no change: the item it is for, or says in § 8's words that it has none. A change
    that only the quoted title of another one names owes neither.
    """
    seen = occurrences(text, key)
    titled = {one.identifier for one in seen if one.titled}
    changes = {one.identifier for one in seen if one.change}
    listed = {one.identifier for one in seen if one.listed}
    itemless = without_issue(text, key)
    outside = {one.identifier for one in _changes_outside_quotes(text, _prose(text), key)}
    found: list[Unnamed] = []
    order: list[str] = []
    for one in seen:
        if one.identifier not in order:
            order.append(one.identifier)
    for identifier in order:
        change = identifier in changes
        if identifier not in titled:
            part = "title"
        elif (change and identifier not in itemless and not titled - changes
              and (identifier in outside or not outside)):
            part = "item"
        else:
            continue
        found.append(Unnamed(identifier, part, change, identifier in listed,
                             identifier in itemless))
    return found


def bare(text: str, key: Optional[str] = None) -> list[str]:
    """The references the text does not name as § 8 asks: untitled, or a change with no item."""
    return [one.identifier for one in unnamed(text, key)]


def _shown(identifier: str) -> str:
    return f"#{identifier}" if identifier.isdigit() else identifier


def refusal(found: list[Unnamed], subject: str) -> str:
    """What a refusal says about `found`: each reference under the part of its naming it misses.

    `subject` is what holds the references, as in `This question`. Empty where `found` is.
    """
    sentences: list[str] = []
    untitled = [one for one in found if one.part == "title"]
    itemless = [one for one in found if one.part == "item"]
    if untitled:
        listed = ", ".join(_shown(one.identifier) for one in untitled)
        sentences.append(
            f"{subject} names work by number alone: {listed}. A person reading it cannot tell "
            f"what is meant ({CITATION}). Put each one's title next to it, quoted as the tracker "
            f'or host holds it -- `#7 "Its title"` -- reading it through the tracker port\'s '
            f"`read_item` or the host, or write `({UNREAD})` where it could not be read.")
        if any(one.change and not one.without_issue for one in untitled):
            sentences.append(
                'A change also names the item it is for: `PR #<n> "Its title", for #<m> "The '
                "item's title\"`; or says that it has none: `PR #<n> \"Its title\", "
                f"{NO_ISSUE}`.")
        if any(one.listed for one in untitled):
            sentences.append(
                "Where `item N` is a position in a list rather than a tracker's item, reword it "
                "(`the first`, `1.`); a tracker's item is titled.")
    if itemless:
        listed = ", ".join(_shown(one.identifier) for one in itemless)
        first = itemless[0].identifier
        # ⚠️ Where an untitled reference stands beside the change, it may be the item it is for:
        # the item is then present and only its title is missing, which no grammar tells apart.
        state, repair = (("missing or untitled", "add that item beside it, titled, or title it "
                          "where it is already named")
                         if untitled else ("missing", "add that item beside it, titled"))
        sentences.append(
            f"{subject} names a change whose title is present and whose item is {state}: "
            f"{listed}. A change is named by its title and the item it is for, or by its title and "
            f"the words that say it has none ({CITATION}). Where an issue is behind it, {repair} -- "
            f'`PR {_shown(first)} "Its title", for #<m> "The item\'s title"`. Where none is, say so '
            f'after its title -- `PR {_shown(first)} "Its title", {NO_ISSUE}`. '
            "Keep the change's number and its address as they are.")
    return " ".join(sentences)


def title_part(title: Optional[str], why: Optional[str] = None) -> str:
    """What follows a work number for the person: `"Its title"`, or the title said to be unread."""
    if title:
        return f'"{title}"'
    return f"({UNREAD}{': ' + why if why else ''})"


def named(identifier: str, title: Optional[str], why: Optional[str] = None) -> str:
    """One item named for the person: `#7 "Its title"`, or the title said to be unread."""
    shown = f"#{identifier}" if identifier.isdigit() else identifier
    return f"{shown} {title_part(title, why)}"


def titled_text(text: str, title_of: Callable[[str], str], key: Optional[str] = None) -> str:
    """`text` with `title_of(identifier)` written after every place it names work untitled.

    The grammar is the one `bare` reads, so `bare` finds no reference in what this returns that is
    missing its title. ⚠️ A change it titles still needs the item it is for, or § 8's words that it
    has none, which no title of the change's own supplies: `Merge 5 now` comes back as
    `Merge 5 "T" now`, and `bare` still names `5` until the text carries one of the two.
    """
    said = text
    for one in reversed(occurrences(text, key)):
        if not one.titled:
            said = f"{said[:one.end]} {title_of(one.identifier)}{said[one.end:]}"
    return said


def tracker_key(skills_root: str | Path) -> str | None:
    """The key this project's tracker puts in front of an item's number, or None where it puts none."""
    import claim as carrier  # noqa: PLC0415
    import config  # noqa: PLC0415

    try:
        named = carrier.tracker_identifier("1", skills_root=skills_root)
    except (carrier.ClaimError, config.ConfigError):
        return None
    match = carrier.KEYED_ITEM.match(named)
    return named.rsplit("-", 1)[0] if match else None


def project_key(root: Optional[str]) -> Optional[str]:
    """The key this project's tracker puts before a number, or None."""
    try:
        return tracker_key(root or ".")
    except Exception:  # noqa: BLE001 -- no key read means numbers alone are found
        return None
