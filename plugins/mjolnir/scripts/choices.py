from __future__ import annotations

import datetime
import json
import os
import re
from collections.abc import Iterable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import config as reader

CITATION = "§ The loop → A choice that is easy to undo is taken and listed, never asked"
SECTION = "Choices taken without asking"
NONE_TAKEN = "No choice was taken without asking."
FORMAT = 1
LONGEST = 100
DESIGN, EDIT = "design", "edit"
TIMES: tuple[str, ...] = (DESIGN, EDIT)
ASK, CARRY = "ask", "carry"
HOLDS, FAILS = "holds", "fails"
READINGS: tuple[str, ...] = (HOLDS, FAILS)
NOTHING, STANDS = "nothing", "stands"
SUBJECTS: tuple[str, ...] = ("behaviour", "public_text", "spending", "release")
LINES: tuple[str, ...] = ("subject", "undecided", "small", "complete")
FIELDS: dict[str, tuple[str, ...]] = {
    "subject": SUBJECTS, "undecided": ("read", "against"), "small": ("changes", "rest"),
    "complete": ("back", "left"),
}
WANTED: dict[tuple[str, str], str] = {
    **{("subject", name): NOTHING for name in SUBJECTS},
    ("undecided", "against"): NOTHING, ("small", "rest"): STANDS, ("complete", "left"): NOTHING,
}
BARE = ("yes", "no", "ok", "okay", "y", "n")
DECIDE = "Yours to decide"
LISTED = (("undecided", "read"), ("small", "changes"))
SAID: dict[str, str] = {
    "subject": "it touches a subject the person keeps",
    "undecided": "something already decides it",
    "small": "undoing it is not small",
    "complete": "undoing it is not complete",
}
FORM: dict[str, object] = {
    "choice": f"what was decided, one line of at most {LONGEST} characters",
    "taken": "the option the role recommends and takes",
    "why": "why that option",
    "others": "a list of {option, cost}: every other option, and what it costs",
    "at": f"{DESIGN} before the first edit, {EDIT} after it",
    "lines": {
        "subject": {name: f"what a user would meet differently under another option; "
                          f"`{NOTHING}` where nothing" for name in SUBJECTS},
        "undecided": {"read": "a list: the acceptance check, specification, rulings and answers read",
                      "against": f"which of them points to another option; `{NOTHING}` where none"},
        "small": {"changes": "a list: the files and plan steps another option would change",
                  "rest": f"`{STANDS}` where the rest of the plan stands, else what is written again"},
        "complete": {"back": "the one later change that puts it back",
                     "left": f"what that change cannot take back; `{NOTHING}` where nothing"},
    },
    "id": "only to replace a kept choice: its id",
}


class ChoiceError(Exception):
    pass


class Unreadable(Exception):
    pass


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
    return value.strip() if isinstance(value, str) else ""


def _flat(value: object) -> str:
    return " ".join(_text(value).split())


def _said(value: object) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", _text(value)).split()).casefold()


def _same(value: object) -> str:
    return _flat(value).casefold().strip(" \"'`").rstrip(".!")


def path_of(resolved: reader.Config, root: str, item: str) -> str:
    import _record_store as record_store
    import _research_store as research_store

    try:
        directory = research_store.item_dir(record_store.record_store(resolved, root), root, item)
    except (research_store.Unreadable, research_store.ResearchError,
            record_store.Unreadable, record_store.LedgerError) as error:
        raise Unreadable(str(error)) from error
    return os.path.join(directory, research_store.FILES[research_store.CHOICES])


def load(path: str) -> dict[str, object]:
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.loads(handle.read())
    except FileNotFoundError:
        return {"format": FORMAT, "entries": [], "dropped": []}
    except (OSError, ValueError) as error:
        raise Unreadable(f"the record of choices {path} could not be read ({error}), so which "
                         f"choices were taken without asking is not known ({CITATION}).") from error
    record = _block(loaded)
    if not isinstance(record.get("entries"), list) or not isinstance(record.get("dropped"), list):
        raise Unreadable(f"the record of choices {path} is not one this carrier wrote "
                         f"({CITATION}).")
    return record


def _keep(path: str, record: dict[str, object]) -> None:
    import _research_store as research_store

    research_store._replace(path, json.dumps(record, indent=2, ensure_ascii=False))  # noqa: SLF001


def standing(record: dict[str, object]) -> list[dict[str, object]]:
    return [_block(one) for one in _items(record.get("entries"))]


def _dropped(record: dict[str, object]) -> list[dict[str, object]]:
    return [_block(one) for one in _items(record.get("dropped"))]


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _filled(value: object, listed: bool) -> bool:
    if listed:
        given = _items(value)
        return bool(given) and all(_text(one) for one in given)
    return bool(_text(value))


def _missing(given: dict[str, object]) -> list[str]:
    missing = [name for name in ("choice", "taken", "why") if not _text(given.get(name))]
    others = [_block(one) for one in _items(given.get("others"))]
    if not others:
        missing.append("others")
    missing += [f"others[{at}].{name}" for at, one in enumerate(others)
                for name in ("option", "cost") if not _text(one.get(name))]
    lines = _block(given.get("lines"))
    for line in LINES:
        held = _block(lines.get(line))
        if not held:
            missing.append(f"lines.{line}")
            continue
        missing += [f"lines.{line}.{name}" for name in FIELDS[line]
                    if not _filled(held.get(name), (line, name) in LISTED)]
    return missing


def _unknown(given: dict[str, object]) -> list[str]:
    lines = _block(given.get("lines"))
    return sorted([*(set(given) - set(FORM)), *(f"lines.{one}" for one in set(lines) - set(LINES)),
                   *(f"lines.{line}.{name}" for line in LINES
                     for name in set(_block(lines.get(line))) - set(FIELDS[line]))])


def failed_lines(given: dict[str, object]) -> list[dict[str, str]]:
    lines = _block(given.get("lines"))
    return [{"line": line, "field": name, "why": f"{SAID[line]}: {name.replace('_', ' ')} reads "
                                                 f"{_flat(_block(lines.get(line)).get(name))!r}"}
            for (line, name), wanted in WANTED.items()
            if _said(_block(lines.get(line)).get(name)) != wanted]


def take(path: str, item: str, document: object, rejected: Iterable[str] = (),
         now: str | None = None) -> dict[str, object]:
    given = _block(document)
    unknown = _unknown(given)
    if not given or unknown:
        raise ChoiceError("the document is not the form `research.py form` prints under `choice`"
                          f"{': ' + ', '.join(unknown) if unknown else ''} ({CITATION}).")
    missing = _missing(given)
    if missing:
        raise ChoiceError(f"the choice leaves out {', '.join(missing)}, so nothing was kept "
                          f"({CITATION}).")
    choice, at = _text(given.get("choice")), given.get("at")
    if "\n" in choice or len(choice) > LONGEST:
        raise ChoiceError(f"`choice` is one line of at most {LONGEST} characters, and this one has "
                          f"{len(choice)} ({CITATION}).")
    if at not in TIMES:
        raise ChoiceError(f"`at` reads {at!r} and is one of {', '.join(TIMES)} ({CITATION}).")
    others = [{name: _text(_block(one).get(name)) for name in ("option", "cost")}
              for one in _items(given.get("others"))]
    if _same(given.get("taken")) in BARE:
        raise ChoiceError(f"`taken` reads {_text(given.get('taken'))!r}, which answers a question "
                          f"and names no option: say what is done ({CITATION}).")
    if _same(given.get("taken")) in [_same(one["option"]) for one in others]:
        raise ChoiceError(f"`taken` is also listed in `others`, so the option taken has no other "
                          f"beside it ({CITATION}).")
    record = load(path)
    entries, dropped = standing(record), _dropped(record)
    ident = _text(given.get("id"))
    before = next((one for one in entries if (one.get("id") == ident if ident else
                                              _same(one.get("choice")) == _same(choice))), None)
    if ident and before is None:
        raise ChoiceError(f"no standing choice is kept as {ident!r} ({CITATION}).")
    if before is not None and before.get("answer"):
        raise ChoiceError(f"the person has answered {before.get('id')}, so no role replaces it "
                          f"({CITATION}).")
    if before is not None:
        _hold_undecided(before, "replaces")
    failed = failed_lines(given)
    if _same(given.get("taken")) in {_same(one) for one in rejected}:
        failed.append({"line": "undecided", "field": "against",
                       "why": "something already decides it: the person rejected this option"})
    if failed:
        route = ASK if at == DESIGN else CARRY
        if before is not None:
            entries = [one for one in entries if one is not before]
            dropped.append({**before, "dropped": now or _now(),
                            "reason": "read again, and a line of the test fails"})
            _keep(path, {**record, "entries": entries, "dropped": dropped})
        return {"item": item, "kept": None, "choice": choice, "route": route, "failed": failed,
                "says": ("the choice is the person's: put it to them before the first edit"
                         if route == ASK else
                         "the choice is the person's: carry it to the merge question and pick no "
                         "side"),
                **({"withdrawn": before.get("id")} if before is not None else {})}
    numbers = [int(str(one.get("id"))[1:]) for one in [*entries, *dropped]
               if re.fullmatch(r"d[1-9][0-9]*", str(one.get("id")))]
    kept_as = str(before.get("id")) if before is not None else f"d{max(numbers, default=0) + 1}"
    entry: dict[str, object] = {
        "id": kept_as, "choice": choice, "taken": _text(given.get("taken")),
        "why": _text(given.get("why")), "others": others, "at": at,
        "lines": _block(given.get("lines")), "recorded": now or _now(),
        "reading": None, "answer": None}
    entries = [entry if one is before else one for one in entries]
    if before is None:
        entries.append(entry)
    _keep(path, {**record, "format": FORMAT, "item": item, "entries": entries, "dropped": dropped})
    return {"item": item, "kept": kept_as, "choice": choice, "taken": entry["taken"],
            "replaced": before is not None,
            "says": "the choice is taken and listed, and nobody is asked about it", "path": path}


def _entry(entries: list[dict[str, object]], ident: str) -> dict[str, object]:
    found = next((one for one in entries if one.get("id") == ident), None)
    if found is None:
        raise ChoiceError(f"no standing choice is kept as {ident!r} ({CITATION}).")
    return found


def _hold_undecided(entry: dict[str, object], act: str) -> None:
    if is_the_persons(entry):
        raise ChoiceError(f"the review read {entry.get('id')} as the person's to decide, so no role "
                          f"{act} it: it is put in the merge question, and `research.py "
                          f"answer-choice` keeps the answer ({CITATION}).")


def drop(path: str, ident: str, why: str, now: str | None = None) -> dict[str, object]:
    record = load(path)
    entries = standing(record)
    entry = _entry(entries, ident)
    if not why.strip():
        raise ChoiceError(f"a choice is dropped with a reason, and none is given ({CITATION}).")
    if entry.get("answer"):
        raise ChoiceError(f"the person has answered {ident}, so no role drops it ({CITATION}).")
    _hold_undecided(entry, "drops")
    _keep(path, {**record, "entries": [one for one in entries if one is not entry],
                 "dropped": [*_dropped(record), {**entry, "dropped": now or _now(),
                                                 "reason": why.strip()}]})
    return {"dropped": ident, "reason": why.strip()}


def read_as(path: str, ident: str, reading: str, head: str, line: str | None = None,
            why: str | None = None, now: str | None = None) -> dict[str, object]:
    record = load(path)
    entries = standing(record)
    entry = _entry(entries, ident)
    if reading not in READINGS:
        raise ChoiceError(f"a reading is one of {', '.join(READINGS)}, not {reading!r} "
                          f"({CITATION}).")
    if reading == FAILS and not (why or "").strip() and overturned(entry):
        raise ChoiceError(f"a reading that the person's option was not carried out says why "
                          f"({CITATION}).")
    if reading == FAILS and not overturned(entry) and (
            line not in LINES or not (why or "").strip()):
        raise ChoiceError(f"a choice that fails names the line, one of {', '.join(LINES)}, and why "
                          f"({CITATION}).")
    if reading == HOLDS and (line or why):
        raise ChoiceError(f"a choice that holds names no line and no reason ({CITATION}).")
    entry["reading"] = {"as": reading, "head": head, "at": now or _now(),
                        **({"line": line, "why": (why or "").strip()} if reading == FAILS else {})}
    _keep(path, {**record, "entries": entries})
    return {"read": ident, "as": reading, "head": head, "decide": is_the_persons(entry)}


def answer(path: str, ident: str, option: str, given: str, by: str, head: str,
           now: str | None = None) -> dict[str, object]:
    record = load(path)
    entries = standing(record)
    entry = _entry(entries, ident)
    if not all(one.strip() for one in (option, given, by)):
        raise ChoiceError("an answer states the option, the person's words and who gave it, and one "
                          f"of the three is empty ({CITATION}).")
    stands = _same(option) == _same(entry.get("taken"))
    entry["answer"] = {"option": option.strip(), "stands": stands, "given": given.strip(),
                       "by": by.strip(), "head": head, "at": now or _now()}
    _keep(path, {**record, "entries": entries})
    return {"answered": ident, "option": option.strip(), "stands": stands,
            "says": ("the option taken stands" if stands else
                     "the change is not merged: the work goes back to the implementing role, and "
                     f"is done again with this option: {_flat(option)}")}


def is_the_persons(entry: dict[str, object]) -> bool:
    return _block(entry.get("reading")).get("as") == FAILS and not entry.get("answer")


def overturned(entry: dict[str, object]) -> bool:
    held = _block(entry.get("answer"))
    return bool(held) and held.get("stands") is not True


def undecided(entry: dict[str, object]) -> str:
    said, read = _block(entry.get("answer")), _block(entry.get("reading"))
    if is_the_persons(entry):
        return f"the choice {named(entry)} is the person's to decide, and no answer is kept"
    if overturned(entry) and (read.get("as") != HOLDS or read.get("head") == said.get("head")):
        return (f"the person chose another option on {named(entry)}: {_flat(said.get('option'))}, "
                "and no review has read the work done that way")
    return ""


def named(entry: dict[str, object]) -> str:
    item = entry.get("item")
    return f"{entry.get('id')}{f' of issue {item}' if item else ''} ({_flat(entry.get('choice'))})"


def withheld(entries: Iterable[dict[str, object]], head: str) -> list[str]:
    out: list[str] = []
    for one in entries:
        said, read = _block(one.get("answer")), _block(one.get("reading"))
        if overturned(one) and said.get("head") == head:
            out.append(f"the person chose another option on {named(one)}: {_flat(said.get('option'))}. "
                       "The work is done again that way, and nothing merges before it")
        elif read.get("head") != head:
            out.append(f"the review has not read the choice {named(one)} at {head[:12]}: "
                       "`research.py read-choice` keeps its reading")
        elif overturned(one) and read.get("as") == FAILS:
            out.append(f"{undecided(one)}: {_flat(read.get('why'))}")
    return out


def left_out(entries: Iterable[dict[str, object]], text: str) -> list[str]:
    listed, told = list(entries), f" {_said(text)} "
    places = [told.find(f" {_said(one.get('choice'))} ") for one in listed]
    out: list[str] = []
    for one, at in zip(listed, places):
        after = min((other for other in places if other > at), default=len(told))
        if at < 0:
            out.append(f"the text of the merge question leaves out the choice {named(one)}")
        elif is_the_persons(one) and f" {_said(DECIDE)} " not in told[at:after]:
            out.append(f"the text of the merge question shows the choice {named(one)} as taken, and "
                       f"the review found it is the person's: it says `{DECIDE}` beside it")
    return out


def unnamed(record: dict[str, object], plan: str) -> list[str]:
    return [str(one.get("id")) for one in standing(record) if one.get("at") == DESIGN
            and not re.search(rf"\b{re.escape(str(one.get('id')))}\b", plan)]


def _others(entry: dict[str, object]) -> list[str]:
    return [_flat(_block(one).get("option")) for one in _items(entry.get("others"))]


def line_of(entry: dict[str, object]) -> str:
    said, read = _block(entry.get("answer")), _block(entry.get("reading"))
    line = (f"{_flat(entry.get('choice'))}. Taken: {_flat(entry.get('taken'))}. "
            f"Not taken: {'; '.join(_others(entry))}.")
    if overturned(entry):
        return f"{line} The person chose: {_flat(said.get('option'))}."
    if is_the_persons(entry):
        return f"{line} {DECIDE}: {_flat(read.get('why'))}."
    return line


def lines(entries: Iterable[dict[str, object]]) -> list[dict[str, object]]:
    return [{**({"item": one.get("item")} if one.get("item") else {}), "id": one.get("id"),
             "line": line_of(one), "decide": is_the_persons(one)} for one in entries]


def _listed(value: object) -> str:
    return "; ".join(_flat(one) for one in _items(value))


def rendered(entries: Iterable[dict[str, object]]) -> str:
    out: list[str] = []
    for one in entries:
        held = {line: _block(_block(one.get("lines")).get(line)) for line in LINES}
        said, read = _block(one.get("answer")), _block(one.get("reading"))
        out.append(f"- **{one.get('id')}: {_flat(one.get('choice'))}**"
                   + (f" (issue {one.get('item')})" if one.get("item") else ""))
        if overturned(one):
            out.append(f"  - The person chose another option: {_flat(said.get('option'))}")
        elif is_the_persons(one):
            out.append(f"  - The review found this one is yours to decide: {SAID[str(read.get('line'))]}. "
                       f"{_flat(read.get('why'))}")
        out.append(f"  - Taken: {_flat(one.get('taken'))}. Why: {_flat(one.get('why'))}")
        out += [f"  - Not taken: {_flat(_block(other).get('option'))}. Cost: "
                f"{_flat(_block(other).get('cost'))}" for other in _items(one.get("others"))]
        out += [
            "  - What another option changes for a person: " + ", ".join(
                f"{name.replace('_', ' ')}: {_flat(held['subject'].get(name))}" for name in SUBJECTS),
            f"  - Read for a decision already made: {_listed(held['undecided'].get('read'))}. "
            f"Against this option: {_flat(held['undecided'].get('against'))}",
            f"  - Undoing it changes: {_listed(held['small'].get('changes'))}. The rest of the plan: "
            f"{_flat(held['small'].get('rest'))}",
            f"  - What puts it back: {_flat(held['complete'].get('back'))}. Left behind: "
            f"{_flat(held['complete'].get('left'))}",
        ]
    return "\n".join(out) if out else NONE_TAKEN


def refuse_as_answer(path: str, words: str, within: bool = True) -> None:
    given, told = _same(words), f" {_said(words)} "
    for one in standing(load(path)):
        taken = _said(one.get("taken"))
        inside = within and " " in taken and f" {taken} " in told
        if not one.get("answer") and (inside or given in (_same(one.get("taken")),
                                                          _same(one.get("id")))):
            raise ChoiceError(
                f"{words.strip()!r} is what a role took for {named(one)}, and a role's choice is "
                "never recorded as the person's answer. Where the person did answer it, record "
                f"their words with `research.py answer-choice` first ({CITATION}).")


def hold_answer(resolved: reader.Config, root: str, item: str, words: str,
                within: bool = True) -> None:
    refuse_as_answer(path_of(resolved, root, item), words, within)


def of_items(resolved: reader.Config, root: str, items: Iterable[str]) -> list[dict[str, object]]:
    listed = list(items)
    return [{**one, **({"item": item} if len(listed) > 1 else {})}
            for item in listed for one in standing(load(path_of(resolved, root, item)))]
