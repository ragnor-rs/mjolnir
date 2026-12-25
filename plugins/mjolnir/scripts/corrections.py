#!/usr/bin/env python3
"""A correction to an item's own text: held to its form, recorded, and written once it may be.

The rule is `plugins/mjolnir/config/schema.md § The loop → What an acceptance
condition is written as`, and § 47 → A correction to the item's own text states
the record and the order. Neither is restated here.

⛔ **A library, with no command of its own.** `research.py` carries the commands,
since the record lives beside the item's research documents and holds back its
implementation plan.

⛔ **What needs the person is read off the text, never off the reporter's word
alone.** A correction is asked about where the outcome or the acceptance section
reads differently once it is applied, whatever it was marked as; so is one marked
as changing either, wherever it stands. An item whose sections could not be
located has every correction asked about. ⛔ Where the project maps no heading, the
section names are the reporter's, so a write states them again, as the session
that holds the item read them.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import tempfile
from collections import Counter
from typing import TYPE_CHECKING, Callable, Protocol

if TYPE_CHECKING:
    import config as reader

CITATION = "§ 47 → A correction to the item's own text"
FORMAT = 1
FACT = "fact"
CHANGES: tuple[str, ...] = (FACT, "outcome", "criterion")
CONDITION: tuple[str, ...] = ("outcome", "acceptance")
OPEN, WRITTEN, COMMENTED, DECLINED = "open", "written", "commented", "declined"
# An entry the item no longer carries the old text of, and one a later entry took the place of.
GONE, REPLACED = "gone", "replaced"
PROPOSED, OWN = "proposed", "own"
ANSWERS: tuple[str, ...] = (PROPOSED, OWN, DECLINED)
MARKER = "<!-- mjolnir:item-correction -->"
ENTRY = re.compile(r"^\s{0,3}(?:[-*+]|\d+[.)])\s+\S")
LIST_MARKER = re.compile(r"^((?:\s|>)*)(?:[-*+]|\d+[.)])\s+", re.MULTILINE)

FORM: dict[str, object] = {
    "item": "the item, by identifier",
    "condition": {
        name: f"the heading of the item's own {name} section, as the item words it; null where "
              "the item has none, and then every correction to it is asked about. Read only "
              "where the project maps no heading for it (schema.md § 4.4)"
        for name in CONDITION
    },
    "corrections": "a list of {old, new, where, changes}: `old`, text the item carries exactly "
                   "once; `new`, what it should say; `where`, the file and line, item, or command "
                   "and output that shows it; `changes`, " + " | ".join(CHANGES) + ". Beside them, "
                   "only where a planner's kept report quoted the old text otherwise: "
                   "`reported`, the old text as that report quotes it",
}


class CorrectionError(Exception):
    """A correction the record cannot take, or cannot write, named."""


class Answered(Protocol):
    """What the port answers one operation with, as far as this module reads it."""

    performed: bool
    failed: bool
    refused: bool
    detail: str
    result: object


class Tracker(Protocol):
    """The port, or a stand-in for it."""

    def invoke(self, operation: str, *args: object) -> Answered: ...


def _block(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        return {}
    held: dict[object, object] = value
    return {str(key): one for key, one in held.items()}


def _items(value: object) -> list[object]:
    if not isinstance(value, list):
        return []
    held: list[object] = value
    return held


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def normal(body: str) -> str:
    """The body with one kind of line ending, which is what an old text is looked for in."""
    return body.replace("\r\n", "\n").replace("\r", "\n")


def digest_of(body: str) -> str:
    """What says a body is the one that was read, the differences of storing it aside."""
    import port  # noqa: PLC0415

    return hashlib.sha256(port.folded_body(body).encode("utf-8")).hexdigest()


# --- what a body carries ----------------------------------------------------


def _headings(body: str) -> list[tuple[int, str]]:
    """Every heading outside a fence, in order, as its level and its folded text."""
    import item_sections  # noqa: PLC0415 -- the one reader of an item's sections

    found: list[tuple[int, str]] = []
    fenced: str | None = None
    for line in body.splitlines():
        fence = item_sections.FENCE.match(line)
        if fence:
            marker = str(fence.group(1))[0]
            fenced = None if fenced == marker else (fenced or marker)
            continue
        heading = None if fenced else item_sections.HEADING.match(line)
        if heading:
            found.append((len(str(heading.group(1))), str(heading.group(2)).strip().casefold()))
    return found


def _section(body: str, heading: str | None) -> list[str]:
    import item_sections  # noqa: PLC0415

    if heading is None:
        return []
    return item_sections.sections_of(body).get(heading.strip().casefold(), [])


def _empty_sections(body: str) -> int:
    import item_sections  # noqa: PLC0415

    return sum(1 for lines in item_sections.sections_of(body).values()
               if not any(line.strip() for line in lines))


def criteria_of(body: str, heading: str | None) -> int:
    """How many criteria the acceptance section states: its list entries, else its paragraphs.

    ⛔ With no section located the whole text is counted, so a criterion stated elsewhere is
    not dropped unseen.
    """
    lines = body.splitlines() if heading is None else _section(body, heading)
    listed = sum(1 for line in lines if ENTRY.match(line))
    if listed:
        return listed
    return sum(1 for before, line in zip(["", *lines], lines) if line.strip() and not before.strip())


def headings_for(configuration: reader.Config, document: dict[str, object],
                 body: str) -> dict[str, str | None]:
    """The heading of each section the condition is read from, None where the item has none.

    ⛔ The project's own mapping where it states one, and the document's word otherwise, held to
    the body: a heading the body does not carry would leave its section unguarded.
    """
    import item_sections  # noqa: PLC0415

    mapped = item_sections.semantic_headings(configuration)
    given = _block(document.get("condition"))
    carried = {text for _level, text in _headings(body)}
    found: dict[str, str | None] = {}
    for name in CONDITION:
        if name in mapped and mapped[name].strip().casefold() in carried:
            found[name] = mapped[name]
            continue
        if name in mapped and name not in given:
            found[name] = None
            continue
        if name not in given:
            raise CorrectionError(
                f"the document states no `condition.{name}`, and this project maps no heading "
                f"for it: name the item's own heading, or null where it has none ({CITATION}).")
        stated = given[name]
        if stated is None:
            found[name] = None
            continue
        if not isinstance(stated, str) or stated.strip().casefold() not in carried:
            raise CorrectionError(f"`condition.{name}` names {stated!r}, which is no heading the "
                                  f"item carries ({CITATION}).")
        found[name] = stated.strip()
    if found["outcome"] and (found["acceptance"] or "").casefold() == found["outcome"].casefold():
        raise CorrectionError(f"the outcome and the acceptance section are both named "
                              f"{found['outcome']!r}, and they are two sections ({CITATION}).")
    return found


def _hold_headings(configuration: reader.Config, headings: dict[str, str | None],
                   stated: dict[str, str | None]) -> None:
    """Refuse a write whose caller read the item's condition under other headings.

    ⛔ The record's headings are the reporter's word where the project maps none, and a wrong one
    leaves the real section unguarded. The refusal does not print them: the caller reads the item.
    """
    import item_sections  # noqa: PLC0415

    mapped = item_sections.semantic_headings(configuration)
    for name, heading in headings.items():
        if heading is not None and mapped.get(name, "").casefold() == heading.casefold():
            continue
        if (stated.get(name) or "").strip().casefold() != (heading or "").casefold():
            raise CorrectionError(
                f"the heading handed over for the item's {name} is not the one its corrections were "
                f"recorded under. Read the item. Where the record is wrong, record the corrections "
                f"again with the item's own heading under `condition.{name}` ({CITATION}).")


def applied(body: str, old: str, new: str) -> str:
    """The body with one text replaced, refused where it is not there exactly once."""
    held, wanted = normal(body), normal(old)
    times = held.count(wanted) if wanted.strip() else 0
    if times != 1:
        raise CorrectionError(
            f"the old text {wanted[:80]!r} stands in the item {times} times and a correction "
            f"replaces it once: quote the item's own words, as many as single it out ({CITATION}).")
    return held.replace(wanted, normal(new))


def hold_result(before: str, after: str, headings: dict[str, str | None]) -> None:
    """Refuse a result that lost something the correction did not state (§ 3's rewrite)."""
    lost = len(_headings(before)) - len(_headings(after))
    carried = Counter(text for _level, text in _headings(after))
    renamed = [name for name, heading in headings.items()
               if heading is not None and not carried[heading.casefold()]]
    if lost > 0 or renamed:
        raise CorrectionError("the corrected text loses a heading, and what stood under it with "
                              f"it ({CITATION}).")
    if _empty_sections(after) > _empty_sections(before):
        raise CorrectionError(f"the corrected text leaves a section with nothing in it ({CITATION}).")
    had, has = (criteria_of(text, headings.get("acceptance")) for text in (before, after))
    if has < had:
        raise CorrectionError(
            f"the corrected text states {has} acceptance criteria where the item states {had}: a "
            f"correction rewrites a criterion and drops none ({CITATION}).")


def asks(before: str, after: str, headings: dict[str, str | None], changes: str) -> bool:
    """Whether the person answers before this correction is written."""
    if changes != FACT or any(heading is None for heading in headings.values()):
        return True
    return any(_section(before, heading) != _section(after, heading)
               for heading in headings.values())


# --- the record -------------------------------------------------------------


def load(path: str) -> dict[str, object] | None:
    """The record kept for the item, or None where nothing was ever reported."""
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.loads(handle.read())
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as error:
        raise CorrectionError(f"the record of corrections {path} could not be read ({error}), so "
                              f"whether one is open is not known ({CITATION}).") from error
    record = _block(loaded)
    if not isinstance(record.get("entries"), list):
        raise CorrectionError(f"the record of corrections {path} is not one this carrier wrote "
                              f"({CITATION}).")
    return record


def entries_of(record: dict[str, object] | None) -> list[dict[str, object]]:
    return [_block(one) for one in _items((record or {}).get("entries"))]


def _keep(path: str, record: dict[str, object], entries: list[dict[str, object]]) -> None:
    kept: dict[str, object] = {**record, "entries": entries}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=os.path.dirname(path))
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(kept, out, indent=2, ensure_ascii=False)
    os.replace(temporary, path)


def open_entries(record: dict[str, object] | None) -> list[dict[str, object]]:
    return [one for one in entries_of(record) if one.get("state") == OPEN]


def quotes_of(record: dict[str, object] | None) -> set[str]:
    """Every old text the record answers for, as kept and as a report quoted it."""
    return {_text(quote) for one in entries_of(record)
            for quote in (one.get("old"), *_items(one.get("reported")))}


def waits(entry: dict[str, object]) -> bool:
    """Whether an open entry waits on the person rather than on the session."""
    return entry.get("asks") is not False and not _block(entry.get("answer"))


def standing(record: dict[str, object] | None) -> list[str]:
    """Each open correction with whose move it is, for a refusal or a report."""
    return [f"{one.get('id')} ({'the person has not answered' if waits(one) else 'not written yet'}"
            f"): {_text(one.get('old'))[:80]!r}" for one in open_entries(record)]


def _record_headings(record: dict[str, object]) -> dict[str, str | None]:
    held = _block(record.get("condition"))
    return {name: _text(held.get(name)) or None for name in CONDITION}


def add(path: str, configuration: reader.Config, item: str, body: str,
        document: object) -> dict[str, object]:
    """Keep what the research found wrong, each entry open until it is written or declined."""
    given = _block(document)
    unknown = sorted(set(given) - set(FORM))
    reported = _items(given.get("corrections"))
    if not given or unknown:
        raise CorrectionError(f"the document is not the form `research.py form` prints"
                              f"{': ' + ', '.join(unknown) if unknown else ''} ({CITATION}).")
    if given.get("item") != item:
        raise CorrectionError(f"the document names item {given.get('item')!r} and this record is "
                              f"item {item}'s ({CITATION}).")
    if not reported:
        raise CorrectionError(f"the document reports no correction, so there is nothing to keep: an "
                              f"item with nothing wrong has no record ({CITATION}).")
    headings = headings_for(configuration, given, body)
    record = load(path) or {"format": FORMAT, "item": item}
    entries = entries_of(record)
    earlier = open_entries(record)
    after, added = normal(body), []
    for at, one in enumerate(reported, start=1):
        entry = _block(one)
        fields = {name: _text(entry.get(name)) for name in ("old", "new", "where", "changes")}
        missing = [name for name in ("old", "new", "where") if not fields[name].strip()]
        quoted = _text(entry.get("reported"))
        if missing or set(entry) - set(fields) - {"reported"}:
            raise CorrectionError(f"correction {at} carries no {', '.join(missing) or 'known form'}: "
                                  "each states the old text, the new text and where the evidence was "
                                  f"read ({CITATION}).")
        if fields["changes"] not in CHANGES:
            raise CorrectionError(f"correction {at} changes {fields['changes']!r}, which is none of "
                                  f"{', '.join(CHANGES)} ({CITATION}).")
        if normal(fields["old"]).strip() == normal(fields["new"]).strip():
            raise CorrectionError(f"correction {at} changes nothing ({CITATION}).")
        same = next((kept for kept in entries if kept.get("old") == fields["old"]
                     and kept.get("new") == fields["new"]
                     and kept.get("state") not in (GONE, REPLACED)), None)
        if same is not None:
            same["reported"] = [*_items(same.get("reported")), *([quoted] if quoted else [])]
            continue
        alone = applied(body, fields["old"], fields["new"])
        hold_result(normal(body), alone, headings)
        after = applied(after, fields["old"], fields["new"])
        # ⛔ A longer quote of the same text takes the earlier entry's place, and its need for
        # an answer with it.
        replaced = [kept for kept in entries if kept.get("state") == OPEN
                    and any(kept.get("id") == before.get("id") for before in earlier)
                    and normal(_text(kept.get("old"))) in normal(fields["old"])]
        for kept in replaced:
            kept["state"] = REPLACED
        entries.append({"id": f"c{len(entries) + 1}", **fields,
                        "reported": [quoted] if quoted else [],
                        "asks": asks(normal(body), alone, headings, fields["changes"])
                        or any(kept.get("asks") is not False for kept in replaced),
                        "digest": digest_of(body), "state": OPEN, "answer": None})
        added.append(str(entries[-1]["id"]))
    hold_result(normal(body), after, headings)
    _keep(path, {**record, "condition": dict(headings)}, entries)
    return {"item": item, "added": added, **report(load(path))}


def report(record: dict[str, object] | None) -> dict[str, object]:
    """Every correction kept, and which of them wait on the person."""
    entries = entries_of(record)
    return {"corrections": entries, "condition": (record or {}).get("condition"),
            "ask": [one.get("id") for one in open_entries(record) if waits(one)],
            "write": [one.get("id") for one in open_entries(record) if not waits(one)]}


def answer(path: str, body: str | None, ident: str, chosen: str, given: str, by: str,
           text: str | None = None, now: str | None = None) -> dict[str, object]:
    """Keep what the person answered about one correction. `body` is read for their own text only."""
    import approach  # noqa: PLC0415 -- the one reading of a name that is the route's

    record = load(path) or {}
    entries = entries_of(record)
    entry = next((one for one in entries if one.get("id") == ident), None)
    if entry is None or entry.get("state") != OPEN:
        raise CorrectionError(f"no open correction is kept as {ident!r} ({CITATION}).")
    if chosen not in ANSWERS:
        raise CorrectionError(f"the answer {chosen!r} is none of {', '.join(ANSWERS)} ({CITATION}).")
    if not given.strip() or not by.strip():
        raise CorrectionError("an answer states the person's words and who gave it, and one of the "
                              f"two is empty ({CITATION}).")
    route = approach.names_the_route(by)
    if route:
        raise CorrectionError(
            f"the answer is recorded as given by {by!r}, and `{route}` names the route rather than "
            f"a person. A run that cannot reach one stops at this correction ({CITATION}).")
    if (chosen == OWN) != bool((text or "").strip()):
        raise CorrectionError(f"`{OWN}` carries the person's own text, and no other answer does "
                              f"({CITATION}).")
    if chosen == OWN:
        after = applied(body or "", _text(entry.get("old")), text or "")
        hold_result(normal(body or ""), after, _record_headings(record))
    when = now or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    entry["answer"] = {"as": chosen, "given": given, "by": by, "at": when,
                       **({"text": text} if chosen == OWN else {})}
    if chosen == DECLINED:
        entry["state"] = DECLINED
    _keep(path, record, entries)
    return {"answered": ident, "as": chosen, **report(load(path))}


def _new_text(entry: dict[str, object]) -> str:
    """What is written: the person's own text where they gave one, else the proposed text."""
    return _text(_block(entry.get("answer")).get("text")) or _text(entry.get("new"))


# --- the write --------------------------------------------------------------


def body_of(tracker: Tracker, item: str) -> str:
    """The item's body as the tracker holds it now."""
    outcome = tracker.invoke("read_item", item)
    result = _block(outcome.result)
    if not outcome.performed or "body" not in result:
        raise CorrectionError(f"the text of item {item} could not be read ({outcome.detail}), and an "
                              f"unread text is not one to correct ({CITATION}).")
    return _text(result.get("body"))


def _quoted(text: str) -> str:
    """The old text as a quote. ⛔ A credential it carries is left out, never written again."""
    import boundary  # noqa: PLC0415

    lines = ["…" if boundary.credentials(line) else line
             for line in normal(text).strip().splitlines()]
    if boundary.credentials("\n".join(lines)):
        lines = ["…"]
    return "\n".join(f"> {line}".rstrip() for line in lines)


def _material(entries: list[dict[str, object]]) -> str:
    """What the dated section carries. ⛔ The item's words and no others: its language is its own."""
    return "\n\n".join(f"{_quoted(_text(one.get('old')))}\n\n{normal(_new_text(one)).strip()}"
                       for one in entries)


def _comment(entries: list[dict[str, object]]) -> str:
    """The note on the item: each old text, its new text, and where the evidence was read."""
    parts = [MARKER, "**The text of this item is corrected**, by what the research before the work "
                     f"found (schema {CITATION}). Read each quoted text as the text under it."]
    for one in entries:
        said = _block(one.get("answer"))
        parts += [_quoted(_text(one.get("old"))), normal(_new_text(one)).strip(),
                  f"- evidence: {_text(one.get('where'))}"
                  + (f"\n- answered by: {_text(said.get('by'))}, {_text(said.get('at'))}"
                     if said else "")]
    return "\n\n".join(parts)


def _refusal() -> type[Exception]:
    """What a tracker raises for a text its policy or its own limit does not admit."""
    import config  # noqa: PLC0415

    return config.ConfigError


def _noted(tracker: Tracker, item: str, text: str) -> tuple[bool, str]:
    """Whether the item carries the note, posting it where it does not. ⛔ Never posted twice."""
    def folded(value: object) -> str:
        # A tracker holding a rich document answers a note with its spacing and its list
        # markers its own way.
        return " ".join(LIST_MARKER.sub(r"\1", normal(_text(value))).split())

    def carries(read: Answered) -> bool:
        return any(folded(_block(one).get("body")) == folded(text)
                   for one in _items(_block(read.result).get("comments")))

    first = tracker.invoke("read_comments", item)
    if first.failed:
        return False, ("the item's comments could not be read, so whether it carries the note is "
                       f"not known and nothing was posted: {first.detail}")
    if carries(first):
        return True, "the item already carries it"
    try:
        posted = tracker.invoke("comment", item, text)
    except _refusal() as error:
        return False, str(error)
    again = tracker.invoke("read_comments", item)
    shown = carries(again)
    if not again.performed:
        return posted.performed, posted.detail
    return shown, "read back" if shown else f"not on the item after the call: {posted.detail}"


def write(path: str, tracker: Tracker, configuration: reader.Config, item: str,
          read: str | None = None, today: str | None = None,
          stated: dict[str, str | None] | None = None) -> dict[str, object]:
    """Write every correction that may be written, and say what still waits on the person.

    `read` is the digest of a body that changed since the corrections were reported, given back
    by a caller that has now read it. The answer's `moved` is True where the body is not one the
    caller read, and then nothing was written and the body is in the answer. `stated` is the
    heading of each section of the condition as the caller read the item. The answer's `gone`
    names each entry closed because the item no longer carries its old text.
    """
    import boundary  # noqa: PLC0415
    import item_sections  # noqa: PLC0415
    import port  # noqa: PLC0415

    record = load(path) or {}
    entries = entries_of(record)
    ready = [one for one in entries if one.get("state") == OPEN and not waits(one)]
    if not ready:
        return {"item": item, "wrote": [], "detail": "nothing may be written, so the item was not "
                "touched", **report(record)}
    held = body_of(tracker, item)
    stands = digest_of(held)
    if stands != read and any(one.get("digest") != stands for one in ready):
        return _moved(item, held, record)
    headings = _record_headings(record)
    _hold_headings(configuration, headings, stated or {})
    gone = [one for one in entries if one.get("state") == OPEN
            and normal(_text(one.get("old"))) not in normal(held)]
    for one in gone:
        one["state"] = GONE
    closed: dict[str, object] = {"gone": [one.get("id") for one in gone]} if gone else {}
    after, writing = normal(held), []
    for one in ready:
        # One standing in the item and no longer in `after` lies inside another of this write.
        if one.get("state") == GONE or normal(_text(one.get("old"))) not in after:
            continue
        step = applied(after, _text(one.get("old")), _new_text(one))
        if not _block(one.get("answer")) and asks(after, step, headings, _text(one.get("changes"))):
            one["asks"] = True
            continue
        after = step
        writing.append(one)
    hold_result(normal(held), after, headings)
    if not writing:
        _keep(path, record, entries)
        return {"item": item, "wrote": [], **closed, "detail": "nothing was written: the text that "
                "was wrong is gone from the item, or it now stands in the item's condition and the "
                "person answers first", **report(load(path))}
    appended = item_sections.duplicate_mode(configuration) == item_sections.APPEND
    if appended:
        day = today or datetime.date.today().isoformat()
        after = item_sections.compose(configuration, held, _material(writing), day)
        problems = item_sections.hold_appended(configuration, held, after)
        if problems:
            raise CorrectionError(f"the dated section does not hold: {'; '.join(problems)} (§ 3).")
    note = _comment(writing)
    # ⛔ What the write brings in, never what the item already carries: taking a credential out
    # is a correction too.
    if boundary.credentials(note) or len(boundary.credentials(after)) > len(
            boundary.credentials(held)):
        raise CorrectionError("the corrected text carries what reads as a credential, so nothing was "
                              "written (§ 14).")
    said: dict[str, object] = {"item": item, **closed}
    outcome: Answered | None = None
    try:
        outcome = tracker.invoke(port.WRITE_BODY, item, after, held)
        absent = outcome.detail
    except _refusal() as error:
        absent = str(error)
    if outcome is not None and outcome.refused:
        return _moved(item, body_of(tracker, item), record)
    if outcome is not None and (outcome.performed or outcome.failed):
        # ⛔ A write that answered was read back by the port. A failed one may have landed all the
        # same, so it is read here before anything is said about it.
        now = _text(_block(outcome.result).get("body")) if outcome.performed \
            else body_of(tracker, item)
        landed = outcome.performed or port.same_body(now, after)
        if landed and appended:
            landed = not item_sections.hold_appended(
                configuration, port.folded_body(held), port.folded_body(now))
        if not landed:
            raise CorrectionError(f"the item does not show the correction, so it stays open: "
                                  f"{outcome.detail}")
        state = WRITTEN
        if appended:
            noted, why = _noted(tracker, item, note)
            said["comment"] = why if noted else f"the source was not noted on the item: {why}"
    else:
        noted, why = _noted(tracker, item, note)
        if not noted:
            raise CorrectionError(f"this tracker writes no body for the item ({absent}), and "
                                  f"the comment in its place did not land ({why}), so the correction "
                                  "stays open.")
        now, state = held, COMMENTED
        said["fallback"] = absent
    for one in writing:
        one["state"] = state
    for one in entries:
        # The write just made is this session's own, so it is no edit to read again.
        if one.get("state") == OPEN and one.get("digest") in (stands, read):
            one["digest"] = digest_of(now)
    _keep(path, record, entries)
    return {**said, "wrote": [one.get("id") for one in writing], "state": state,
            **report(load(path))}


# --- the suite, run by `research.py --self-test` -----------------------------


class _Said:
    """One answer of the stand-in tracker below, in the port's shape."""

    def __init__(self, performed: bool, result: object = None, *, failed: bool = False,
                 refused: bool = False, detail: str = "as asked") -> None:
        self.performed, self.failed, self.refused = performed, failed, refused
        self.detail, self.result = detail, result


class FakeTracker:
    """One item with its comments, and what a write of its body comes to."""

    def __init__(self, body: str, *, writes: str = "yes", comments: str = "as sent") -> None:
        self.body, self.writes, self.answers = body, writes, comments
        self.comments: list[object] = []
        self.calls: list[str] = []

    def invoke(self, operation: str, *args: object) -> _Said:
        import port  # noqa: PLC0415

        self.calls.append(operation)
        if operation == "read_item":
            return _Said(True, {"body": self.body})
        if operation == "read_comments":
            if self.answers == "failed":
                return _Said(False, failed=True, detail="timed out")
            shown = [{"body": re.sub(r"(?m)^((?:> )?)\d+\. ", r"\g<1>1. ",
                                     _text(_block(one).get("body")))}
                     for one in self.comments] if self.answers == "renumbered" else self.comments
            return _Said(True, {"comments": list(shown)})
        if operation == "comment":
            self.comments.append({"body": args[1]})
            return _Said(True, {})
        if operation != port.WRITE_BODY:
            raise AssertionError(f"the stand-in was asked for {operation}")
        if self.writes == "absent":
            return _Said(False, detail="this tracker writes no body")
        if self.writes == "too long":
            raise _refusal()("tracker.operations.write_body", "was handed a body that is too long")
        if not port.same_body(self.body, args[2]):
            return _Said(False, refused=True)
        if self.writes == "lost":
            return _Said(False, failed=True, detail="timed out")
        self.body = _text(args[1])
        if self.writes == "landed, unanswered":
            return _Said(False, failed=True, detail="timed out")
        return _Said(True, {"body": self.body})


SAMPLE = """### Outcome

The export keeps every row.

### The gap

The reader is `lib/old.py`, and it drops the last row.

### Acceptance check

- An export of 3 rows carries 3.
- The reader is named in `lib/old_test.py`.
"""


def suite(check: Callable[[str, bool, str], None], mapped: reader.Config,
          bare: reader.Config, appending: reader.Config) -> None:
    """Each property of the record, over a project mapping its headings and one mapping none."""
    condition = {"outcome": "Outcome", "acceptance": "Acceptance check"}
    path_fix = ("`lib/old.py`", "`lib/new.py`")
    fewer = "- An export of 3 rows carries 3.\n- The reader is named in `lib/old_test.py`."

    def reported(old: str, new: str, changes: str = FACT, **more: object) -> dict[str, object]:
        entry = {"old": old, "new": new, "where": "lib/new.py:1", "changes": changes, **more}
        return {"item": "7", "condition": dict(condition), "corrections": [entry]}

    def refused(call: Callable[[], object], fragment: str) -> tuple[bool, str]:
        try:
            came = call()
        except CorrectionError as error:
            return fragment in str(error), str(error)
        return False, f"held: {came}"

    with tempfile.TemporaryDirectory() as scratch:
        numbers = iter(range(1000))

        def fresh() -> str:
            return os.path.join(scratch, str(next(numbers)), "corrections.json")

        def kept(document: object, configuration: reader.Config = bare, body: str = SAMPLE) -> str:
            path = fresh()
            add(path, configuration, "7", body, document)
            return path

        def adding(document: object, body: str = SAMPLE) -> Callable[[], object]:
            return lambda: add(fresh(), bare, "7", body, document)

        for label, document, fragment in (
            ("no evidence", reported(*path_fix, where=" "), "carries no where"),
            ("no old text", reported("", "x"), "carries no old"),
            ("no new text", reported("the last row", ""), "carries no new"),
            ("an old text the item does not carry", reported("lib/none.py", "x"), "0 times"),
            ("an old text it carries twice", reported("The reader is", "It is"), "2 times"),
            ("no change at all", reported("the last row", "the last row "), "changes nothing"),
            ("a kind of change the form does not name", reported(*path_fix, "typo"), "none of"),
            ("a dropped criterion", reported(fewer, "- An export of 3 rows carries 3."),
             "drops none"),
            ("a dropped criterion called a change to one",
             reported(fewer, "- An export of 3 rows carries 3.", "criterion"), "drops none"),
            ("a lost heading", reported("### The gap\n\nThe reader", "The reader"), "loses a heading"),
            ("a section left with nothing in it",
             reported("### Outcome\n\nThe export keeps every row.", "Rows.\n\n### Outcome"),
             "a section with nothing in it"),
            ("nothing to correct", {**reported("a", "b"), "corrections": []}, "no correction"),
            ("another item's document", {**reported(*path_fix), "item": "8"}, "names item"),
            ("no heading for the condition",
             {**reported(*path_fix), "condition": {"outcome": "Outcome"}}, "condition.acceptance"),
            ("a heading the item does not carry",
             {**reported(*path_fix), "condition": {**condition, "outcome": "Goal"}}, "no heading the"),
        ):
            check(f"⛔ a correction is refused for {label}", *refused(adding(document), fragment))

        def put(path: str, tracker: Tracker, configuration: reader.Config,
                **more: str) -> dict[str, object]:
            """A write by a session that read the item under the headings the sample has."""
            return write(path, tracker, configuration, "7", read=more.get("read"),
                         today=more.get("today"), stated=dict(condition))

        planted_drop = applied(SAMPLE, fewer, "- An export of 3 rows carries 3.")
        check("and with the count of criteria left unread the drop would pass (so it is what holds)",
              refused(lambda: hold_result(SAMPLE, planted_drop,
                                          {**condition, "acceptance": "The gap"}), "")[1]
              == "held: None", "")
        unlocated = {"outcome": "Outcome", "acceptance": None}
        check("⛔ a dropped criterion is refused where no acceptance section is located", *refused(
            adding({**reported(fewer, "- An export of 3 rows carries 3.", "criterion"),
                    "condition": unlocated}), "drops none"))
        check("⛔ one section named as both the outcome and the acceptance section is refused",
              *refused(adding({**reported(*path_fix), "condition": {
                  "outcome": "The gap", "acceptance": "The gap"}}), "two sections"))

        # --- what is asked, and what is written without asking
        path, tracker = kept(reported(*path_fix)), FakeTracker(SAMPLE)
        came = put(path, tracker, bare)
        check("a path corrected outside the condition is written with no question",
              came["wrote"] == ["c1"] and came["ask"] == []
              and tracker.body == SAMPLE.replace("lib/old.py", "lib/new.py"), str(came))
        check("⛔ and every line outside the correction is still there",
              [line for line in SAMPLE.splitlines() if line not in tracker.body.splitlines()]
              == ["The reader is `lib/old.py`, and it drops the last row."], tracker.body)
        tracker.calls.clear()
        put(path, tracker, bare)
        check("a second run finds nothing to write and does not touch the item",
              tracker.calls == [], str(tracker.calls))
        none_kept = FakeTracker(SAMPLE)
        put(fresh(), none_kept, bare)
        check("⛔ an item with nothing to correct is not called on at all", none_kept.calls == [],
              str(none_kept.calls))

        criterion = ("`lib/old_test.py`", "`lib/new_test.py`")
        for label, document, configuration in (
            ("in a project that maps the headings", reported(*criterion, "criterion"), mapped),
            ("in a project that maps none", reported(*criterion, "criterion"), bare),
            ("marked as a fact", reported(*criterion), bare),
            ("of the outcome, marked as a fact", reported("every row", "most rows"), bare),
            ("outside both, marked as changing one", reported(*path_fix, "outcome"), bare),
            ("of an item whose condition could not be located",
             {**reported(*path_fix), "condition": {"outcome": None, "acceptance": None}}, bare),
        ):
            tracker = FakeTracker(SAMPLE)
            path = kept(document, configuration)
            came = write(path, tracker, configuration, "7", stated=_record_headings(load(path) or {}))
            check(f"⛔ a correction {label} waits for the person", came["wrote"] == []
                  and came["ask"] == ["c1"] and tracker.body == SAMPLE, str(came))

        path, tracker = kept(reported(*criterion, "criterion")), FakeTracker(SAMPLE)
        whole = kept(reported(fewer, fewer.replace("old_test", "new_test"), "criterion"))
        for label, call, fragment in (
            ("given by the route", lambda: answer(path, None, "c1", PROPOSED, "yes", "the agent"),
             "names the route"),
            ("with no words", lambda: answer(path, None, "c1", PROPOSED, " ", "a person"), "empty"),
            ("of their own with no text", lambda: answer(path, None, "c1", OWN, "so", "a person"),
             "own text"),
            ("of their own that drops a criterion",
             lambda: answer(whole, SAMPLE, "c1", OWN, "so", "a person",
                            "- An export of 3 rows carries 3."), "drops none"),
            ("to a correction nobody reported",
             lambda: answer(path, None, "c9", PROPOSED, "yes", "a person"), "no open correction"),
        ):
            check(f"⛔ an answer {label} is refused", *refused(call, fragment))
        answer(path, None, "c1", PROPOSED, "yes", "a person")
        came = put(path, tracker, bare)
        check("the person's yes lets the proposed text be written", came["wrote"] == ["c1"]
              and "lib/new_test.py" in tracker.body, str(came))
        path, tracker = kept(reported(*criterion, "criterion")), FakeTracker(SAMPLE)
        answer(path, SAMPLE, "c1", OWN, "use mine", "a person", "`lib/third_test.py`")
        put(path, tracker, bare)
        check("the person's own text is what is written, never the proposal",
              "lib/third_test.py" in tracker.body and "new_test" not in tracker.body, tracker.body)
        path = kept(reported(*criterion, "criterion"))
        said = answer(path, None, "c1", DECLINED, "leave it", "a person")
        check("a declined correction is closed and written nowhere",
              said["ask"] == [] and standing(load(path)) == [], str(said))

        # --- a body somebody edited, and a write that did not answer
        edited = SAMPLE.replace("keeps every row", "keeps each row")
        path, tracker = kept(reported(*path_fix)), FakeTracker(edited)
        came = put(path, tracker, bare)
        check("⛔ a body edited since it was read is not written over, and is handed back to read",
              came.get("moved") is True and tracker.body == edited and came["body"] == edited,
              str(came))
        came = put(path, tracker, bare, read=str(came["digest"]))
        check("and once it was read the correction is made over it, the edit kept",
              came["wrote"] == ["c1"] and "each row" in tracker.body
              and "lib/new.py" in tracker.body, str(came))
        crlf = FakeTracker(SAMPLE.replace("\n", "\r\n"))
        came = put(kept(reported(*path_fix), body=crlf.body), crlf, bare)
        check("a body stored with other line endings is corrected all the same",
              came["wrote"] == ["c1"], str(came))
        both = {**reported(*path_fix), "corrections": [
            *_items(reported(*path_fix)["corrections"]),
            *_items(reported(*criterion, "criterion")["corrections"])]}
        path, tracker = kept(both), FakeTracker(SAMPLE)
        first = put(path, tracker, bare)
        answer(path, None, "c2", PROPOSED, "yes", "a person")
        second = put(path, tracker, bare)
        check("a fact is written while a criterion waits, and that write is no edit to read again",
              first["wrote"] == ["c1"] and first["ask"] == ["c2"] and second["wrote"] == ["c2"],
              f"{first} then {second}")
        path, tracker = kept(reported(*path_fix)), FakeTracker(SAMPLE, writes="lost")
        check("a failed write that did not land leaves the correction open",
              refused(lambda: put(path, tracker, bare), "stays open")[0]
              and len(open_entries(load(path))) == 1, "")
        path = kept(reported(*path_fix))
        came = put(path, FakeTracker(SAMPLE, writes="landed, unanswered"), bare)
        check("and one that landed without answering is read back as written",
              came["state"] == WRITTEN, str(came))
        secret = reported("the last row", "the row " + "gh" + "p_" + "A" * 36)
        path, tracker = kept(secret), FakeTracker(SAMPLE)
        check("⛔ a credential in the new text is never written",
              refused(lambda: put(path, tracker, bare), "credential")[0]
              and tracker.body == SAMPLE and not tracker.comments, "")

        # --- a tracker that writes no body, and a body that is kept as it stood
        path, tracker = kept(reported(*path_fix)), FakeTracker(SAMPLE, writes="absent")
        came = put(path, tracker, bare)
        note = _text(_block(tracker.comments[0]).get("body")) if tracker.comments else ""
        check("a tracker that writes no body takes one comment with old, new and evidence",
              came["state"] == COMMENTED and len(tracker.comments) == 1 and tracker.body == SAMPLE
              and all(part in note for part in (*path_fix, "lib/new.py:1")), note)
        path, tracker = kept(reported(*path_fix), appending), FakeTracker(SAMPLE)
        came = put(path, tracker, appending, today="2026-01-02")
        added = tracker.body[len(SAMPLE):]
        check("⛔ under `append` the text stays as it was and one dated section is added",
              came["wrote"] == ["c1"] and tracker.body.startswith(SAMPLE)
              and added.count("2026-01-02") == 1 and all(part in added for part in path_fix), added)
        check("and its source is noted on the item", len(tracker.comments) == 1, str(came))

        # --- a record that has to find its way forward
        wrong = {**reported("carries 3.", "carries 1."),
                 "condition": {"outcome": "Outcome", "acceptance": "The gap"}}
        path, tracker = kept(wrong), FakeTracker(SAMPLE)
        check("⛔ a criterion recorded under another section's heading is not written unasked",
              refused(lambda: put(path, tracker, bare), "not the one")[0]
              and tracker.body == SAMPLE, tracker.body)
        add(path, bare, "7", SAMPLE, {**wrong, "condition": dict(condition)})
        came = put(path, tracker, bare)
        check("and recorded again under its own, it waits for the person",
              came["ask"] == ["c1"] and tracker.body == SAMPLE, str(came))
        moved = SAMPLE.replace("lib/old.py", "lib/moved.py")
        path, tracker = kept(reported("lib/old.py", "lib/new.py")), FakeTracker(moved)
        add(path, bare, "7", moved, reported("lib/moved.py", "lib/new.py"))
        came = put(path, tracker, bare)
        came = put(path, tracker, bare, read=str(came["digest"]))
        check("an old text gone from the item closes its entry by name, and the others are written",
              came["gone"] == ["c1"] and came["wrote"] == ["c2"]
              and standing(load(path)) == [], str(came))
        path = kept(reported("lib/old.py", "lib/new.py", "outcome"))
        add(path, bare, "7", SAMPLE, reported(*path_fix))
        came = report(load(path))
        check("⛔ a longer quote replaces an open entry, and still waits where that one did",
              came["ask"] == ["c2"] and came["write"] == [], str(came))
        path = kept(reported("The gap\n\nThe reader", "The gap\n\nIts reader",
                             reported="The reader"))
        check("the quote a report carried is answered for by the entry recorded for it",
              "The reader" in quotes_of(load(path)), str(load(path)))
        token = "gh" + "p_" + "A" * 36
        for label, configuration in (("rewrite", bare), ("append", appending)):
            holding = FakeTracker(SAMPLE.replace("the last row", token))
            came = put(kept(reported(token, "the last row"), configuration, holding.body), holding,
                       configuration)
            check(f"⛔ under `{label}` a credential in the old text is no refusal, and is not repeated",
                  came["wrote"] == ["c1"] and holding.body.count(token) == (label == "append")
                  and token not in str(holding.comments), holding.body)

        # --- a note, and a tracker that holds or refuses it its own way
        unread = FakeTracker(SAMPLE, writes="absent", comments="failed")
        check("⛔ comments that could not be read are not posted to",
              refused(lambda: put(kept(reported(*path_fix)), unread, bare), "stays open")[0]
              and not unread.comments, str(unread.comments))
        listed = SAMPLE.replace("The reader is `lib/old.py`", "1. A step\n2. The reader is `lib/old.py`")
        numbered = FakeTracker(listed, writes="absent", comments="renumbered")
        path = kept(reported("2. The reader is", "2. Its reader is"), body=listed)
        came = put(path, numbered, bare)
        check("a note whose list the tracker numbers again is read back as there",
              came["state"] == COMMENTED and len(numbered.comments) == 1, str(came))
        full = FakeTracker(SAMPLE, writes="too long")
        came = put(kept(reported(*path_fix)), full, bare)
        check("a text the tracker does not admit as a body goes on the item as a comment",
              came["state"] == COMMENTED and "too long" in str(came["fallback"])
              and len(full.comments) == 1, str(came))


def _moved(item: str, body: str, record: dict[str, object]) -> dict[str, object]:
    return {"item": item, "moved": True, "wrote": [], "digest": digest_of(body), "body": body,
            "detail": "the item's text changed since the corrections were reported, so nothing was "
                      "written. Read `body`; where the corrections still hold over it, run this "
                      "again with `--read` and the digest", **report(record)}
