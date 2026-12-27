#!/usr/bin/env python3

from __future__ import annotations

import concurrent.futures
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from unittest import mock

import _ports as port
import _test_fixtures as fixtures
import _test_transcripts as shapes
import claim
import config
import covers
import holder
import named_work

HERE = Path(__file__).resolve().parent
SKILLS = HERE.parent / "skills"
PARTS = HERE.parent / "config" / "schema"
RULE = "### What a blocked item needs, read before its blocker is related and before it starts"

EXPORTS, IMPORTS, NOTES, BARE, HEADLESS, OTHER, GONE = "7", "8", "9", "10", "11", "12", "13"
FILED = "99"
FIRST, SECOND, THIRD = ("The export screen lists every order.", "A failed export says why.",
                        "The archive section opens from the menu.")
FOURTH = "The import screen refuses a broken file."
REQUEST = f"File an item so item {EXPORTS} can be done in full."
TITLE = "Build the order page"
WORDS = {FIRST: "The admin has a screen that lists every order.",
         SECOND: "Each failure is shown with its reason.",
         THIRD: "An archive section is opened from the main menu."}
SHORT = f"## Outcome\n\nThe admin exists.\n\n## Acceptance check\n\n- {WORDS[FIRST]}\n- {WORDS[SECOND]}\n"
FULL = SHORT + f"- {WORDS[THIRD]}\n"
LEFT = "Out of scope: the archive section."


def _accepting(*criteria: str) -> str:
    return "## Outcome\n\nDone.\n\n## Acceptance check\n\n" + "".join(f"- {one}\n" for one in criteria)


ITEMS: dict[str, tuple[str, str]] = {
    EXPORTS: ("Export the orders", _accepting(FIRST, SECOND, THIRD)),
    IMPORTS: ("Import the orders", _accepting(FOURTH)),
    NOTES: ("An admin in progress", SHORT),
    BARE: ("Nothing under it", "## Outcome\n\nDone.\n\n## Acceptance check\n"),
    HEADLESS: ("No such heading", "## Outcome\n\nDone.\n"),
    OTHER: ("The archive", f"## Outcome\n\n{WORDS[THIRD]}\n"),
}

Check = Callable[[str, bool, str], None]


def _configuration() -> config.Config:
    text = Path(config.EXAMPLES, "github-issues.yaml").read_text(encoding="utf-8")
    return config.load_text(text, config.EXAMPLES)


def _tracker(items: Mapping[str, tuple[str, str]] | None = None, *, reads: bool = True) -> covers.Tracker:
    held = ITEMS if items is None else items

    def read_item(number: str) -> dict[str, object]:
        if number not in held:
            raise port.HostUnavailable(f"no answer for {number}")
        title, body = held[number]
        return {"number": int(number), "title": title, "body": body}

    configuration = _configuration()
    answering = port.Port(configuration, adapter=port.Adapter({"read_item": read_item} if reads else {}))
    return covers.Tracker(configuration, answering, str(HERE))


def _row(criterion: str, answer: str, **more: object) -> dict[str, object]:
    return {"criterion": criterion, "answer": answer, **more}


def _delivers(*criteria: str) -> list[dict[str, object]]:
    return [_row(one, covers.DELIVERS, words=WORDS[one]) for one in criteria]


def _document(*rows: Mapping[str, object], blocked: str = EXPORTS, blocker: str = covers.DRAFT,
              **more: object) -> dict[str, object]:
    pair: dict[str, object] = {"blocked": blocked, "blocker": blocker, "rows": [*rows]}
    return {"title": TITLE, "pairs": [pair], **more}


def _judged(document: Mapping[str, object], *, body: str = FULL, request: str = REQUEST,
            records: Iterable[dict[str, object]] = (), tracker: covers.Tracker | None = None,
            named: Iterable[tuple[str, str]] = (), root: Path = HERE) -> covers.Ruled:
    with tempfile.TemporaryDirectory() as raw:
        base = Path(raw)
        (base / "request").write_text(request, encoding="utf-8")
        (base / "body").write_text(body, encoding="utf-8")
        reading = covers.Reading(tracker or _tracker(), {
            **document, "request": "request", covers.DRAFT: "body"}, base, str(root), [*records])
        return reading.judge(named=named)


def _question(ruled: covers.Ruled) -> dict[str, object]:
    return covers._block(ruled.open[0].get("question")) if ruled.open else {}


def _asked(question: Mapping[str, object]) -> dict[str, object]:
    listed = covers._items(question.get("questions"))
    return covers._block(listed[0]) if listed else {}


def _changed(question: Mapping[str, object], old: str, new: str) -> dict[str, object]:
    parsed: object = json.loads(json.dumps(question).replace(old, new))
    return covers._block(parsed)


def _picked(question: Mapping[str, object], value: str, **mark: str) -> list[dict[str, object]]:
    return [shapes.put_question(question), shapes.answered(question, value, **mark)]


def _hold_the_rows(check: Check) -> None:
    print("\nwhat a filing owes, and a reading of it:")
    tracker = _tracker()
    owed = covers.owed(tracker, REQUEST, TITLE, SHORT, [EXPORTS], [], {})
    check("⛔ the planted request lists every criterion of the item it unblocks",
          json.dumps(owed).count('"criterion"') == 3 and THIRD in json.dumps(owed), json.dumps(owed))
    key = "-".join(("ABC", "12"))
    unnamed = covers.owed(tracker, f"{REQUEST} See #8 and {key}.", TITLE, SHORT, [], [], {})
    check("⛔ an item the request names and no flag does is listed, however it is written",
          unnamed["named_and_not_related"] == [EXPORTS, IMPORTS, key], json.dumps(unnamed))
    missing = _document(*_delivers(FIRST, SECOND))
    ruled = _judged(missing, body=SHORT)
    check("⛔ a criterion with no row is refused, named word for word",
          ruled.code == covers.REFUSED and THIRD in str(ruled.refused), str(ruled.report()))
    gap = _document(*_delivers(FIRST, SECOND), _row(THIRD, covers.GAP))
    ruled = _judged(gap, body=SHORT)
    text = str(_asked(_question(ruled)).get("question"))
    check("⛔ one called a gap is asked about, the question naming the criterion and both items",
          ruled.code == covers.OPEN and all(one in text for one in (
              THIRD, f"tem {EXPORTS} \"{ITEMS[EXPORTS][0]}\"", TITLE)), text)
    check("every open answer says what a run with no person does not do",
          ruled.report().get("alone") == covers.ALONE, "")
    check("⛔ no option is marked as the default",
          "recommend" not in json.dumps(_question(ruled)).casefold()
          and "default" not in json.dumps(_question(ruled)).casefold(), text)
    full = _judged(_document(*_delivers(FIRST, SECOND, THIRD)))
    check("a reading whose rows all hold passes, with its table",
          full.code == covers.HOLDS and THIRD in str(full.report()["table"]), str(full.report()))
    refusals: tuple[tuple[str, dict[str, object], str], ...] = (
        ("words the blocker does not hold", _row(THIRD, covers.DELIVERS, words="It opens an archive"),
         "stand nowhere"),
        ("no words", _row(THIRD, covers.DELIVERS), "stand nowhere"),
        ("a file that is not there", _row(THIRD, covers.EXISTS, cite={"path": "absent.py"}),
         "does not exist"),
        ("no citation", _row(THIRD, covers.EXISTS), "`cite`"),
        ("words nobody typed", _row(THIRD, covers.LEFT_OUT, said="leave the archive out"),
         "nor in anything the person typed"),
        ("the request's words, which leave nothing out",
         _row(THIRD, covers.LEFT_OUT, said="so item 7 can be done"), "nothing about leaving it out"),
        ("its own work, with no reason", _row(THIRD, covers.OWN_WORK), "no `why`"),
        ("another item whose text does not hold the words",
         _row(THIRD, covers.OTHER_ITEM, item=IMPORTS, words=WORDS[THIRD]), "stand nowhere"),
        ("another item that is the blocked one",
         _row(THIRD, covers.OTHER_ITEM, item=EXPORTS, words=THIRD), "one of the two"),
        ("another item that cannot be read",
         _row(THIRD, covers.OTHER_ITEM, item=GONE, words=WORDS[THIRD]), "could not be read"),
        ("an answer that is none", _row(THIRD, "covered"), "is none of"),
    )
    for label, row, why in refusals:
        ruled = _judged(_document(*_delivers(FIRST, SECOND), row))
        check(f"⛔ refused: {label}", ruled.code == covers.REFUSED and why in str(ruled.refused)
              and THIRD in str(ruled.refused), str(ruled.report()))
    ruled = _judged(_document(*_delivers(FIRST, SECOND, THIRD), _row("Another thing.", covers.GAP)))
    check("⛔ refused: a row for a criterion the item does not state", ruled.code == covers.REFUSED
          and "Another thing." in str(ruled.refused), str(ruled.refused))
    ruled = _judged(_document(
        *_delivers(FIRST, SECOND), _row(THIRD, covers.DELIVERS, words="the archive section")),
        body=SHORT + f"\n{LEFT}\n")
    check("⛔ an exclusion's own words deliver nothing", ruled.code == covers.REFUSED
          and THIRD in str(ruled.refused), str(ruled.report()))
    held: tuple[tuple[str, dict[str, object], str], ...] = (
        ("a file that is there", _row(THIRD, covers.EXISTS, cite={"path": "covers.py:1"}), "covers.py"),
        ("left out in the request's words",
         _row(THIRD, covers.LEFT_OUT, said="skip the archive menu"), "skip the archive"),
        ("the blocked item's own work", _row(THIRD, covers.OWN_WORK, why="item 7 builds the menu"),
         "builds the menu"),
        ("covered by another item",
         _row(THIRD, covers.OTHER_ITEM, item=OTHER, words=WORDS[THIRD]), ITEMS[OTHER][0]),
    )
    for label, row, shown in held:
        ruled = _judged(_document(*_delivers(FIRST, SECOND), row), body=SHORT,
                        request=f"{REQUEST} Skip the archive menu.")
        last = ruled.rows[-1] if ruled.rows else {}
        check(f"holds and asks nothing: {label}", ruled.code == covers.HOLDS and not ruled.open
              and last.get("answer") == row["answer"] and shown in str(last.get("by")),
              str(ruled.report()))

    noted = _tracker({**ITEMS, EXPORTS: (ITEMS[EXPORTS][0], _accepting(FIRST, SECOND, THIRD).replace(
        "check\n\n", "check\n\nAll of these hold:\n\nThe export runs every night.\n\n"))})
    ruled = _judged(_document(*_delivers(FIRST, SECOND, THIRD)), tracker=noted)
    check("⛔ a paragraph beside the list is shown as not read, and never dropped",
          ruled.code == covers.HOLDS and "every night" in str(ruled.report()["table"])
          and "All of these" not in str(ruled.report()), str(ruled.report()))
    ruled = _judged(_document(*_delivers(FIRST, SECOND, THIRD),
                              _row("The export runs every night.", covers.GAP)), tracker=noted)
    check("and is answered as a criterion where a row reads it", ruled.code == covers.OPEN,
          str(ruled.report()))

    print("\nanother item's reading, and one that cannot be read:")
    both = [(EXPORTS, covers.DRAFT), (IMPORTS, covers.DRAFT)]
    ruled = _judged(_document(*_delivers(FIRST, SECOND, THIRD)), named=both)
    check("⛔ a second blocked item is not covered by the first one's entry, and its criteria are named",
          ruled.code == covers.REFUSED and FOURTH in str(ruled.refused)
          and ITEMS[IMPORTS][0] in str(ruled.refused), str(ruled.refused))
    reasons: dict[str, str] = {}
    for name, made in ((BARE, tracker), (HEADLESS, tracker), (GONE, tracker),
                       (EXPORTS, _tracker(reads=False))):
        ruled = _judged(_document(blocked=name), tracker=made)
        why = str(ruled.unread[0]["why"]) if ruled.unread else ""
        reasons[name] = why
        check(f"item {name} is unread with its reason, and never covered", bool(why)
              and "unread, so not known to be covered" in str(ruled.report()["table"])
              and not ruled.rows, str(ruled.report()))
    check("each of the four reasons is its own", len(set(reasons.values())) == 4, str(reasons))
    ruled = _judged({"title": TITLE, "pairs": [
        {"blocked": EXPORTS, "blocker": covers.DRAFT, "unread": "it states none"}]})
    check("⛔ an item whose criteria can be listed is not called unread",
          ruled.code == covers.REFUSED and THIRD in str(ruled.refused), str(ruled.refused))
    named = _judged({"title": TITLE, "pairs": [
        {"blocked": HEADLESS, "blocker": covers.DRAFT, "heading": "Outcome",
         "rows": [_row("Done.", covers.OWN_WORK, why="it is its outcome")]}]})
    check("a heading named for an item that has no known one is read", named.code == covers.HOLDS,
          str(named.report()))
    ruled = _judged({"title": TITLE, "pairs": [
        {"blocked": EXPORTS, "blocker": covers.DRAFT, "heading": "Outcome", "rows": []}]})
    check("⛔ a heading named beside the one that states the criteria is refused",
          ruled.code == covers.REFUSED, str(ruled.refused))


def _hold_what_the_text_leaves_out(check: Check) -> None:
    print("\nan exclusion, a mirror, and a filing that owes nothing:")
    plain = _judged({"title": TITLE, "pairs": []}, request="File an item for the order page.")
    quiet = covers.owed(_tracker(), "File an item for the order page.", TITLE, FULL, [], [], {})
    check("⛔ an item that unblocks and mirrors nothing owes nothing and asks nothing",
          quiet["owed"] is False and plain.code == covers.HOLDS and not plain.open, json.dumps(quiet))
    for body, said in ((LEFT, LEFT), ("## Out of scope\n\n- the archive\n", "the archive"),
                       ("Not covered:\n\n- the archive\n", "the archive"),
                       ("The archive section is excluded.", "The archive section is excluded.")):
        check(f"read as an exclusion: {body.splitlines()[0]!r}", covers.exclusions(body) == [said],
              str(covers.exclusions(body)))
    lists: tuple[tuple[str, str, list[str]], ...] = (
        ("a paragraph under a bold label", "**Out of scope**\n\nThe archive.\n\n**Then**\n\nThe list.\n",
         ["The archive."]),
        ("a paragraph under a label ending in a colon", "Out of scope:\n\nThe archive.\n\nThe list.\n",
         ["The archive."]),
        ("a paragraph beside the bullets under a heading",
         "## Out of scope\n\nThe archive.\n\n- the menu\n\n## Then\n\nThe list.\n",
         ["The archive.", "the menu"]),
        ("an entry whose words stand inside another", "## Out of scope\n\n- the archive menu\n- the archive\n",
         ["the archive menu", "the archive"]),
        ("wrapped entries, indented or not", "Out of scope:\n\n- the archive,\n  with filters\n- the menu,\n"
         "with icons\n- the footer\n", ["the archive, with filters", "the menu, with icons", "the footer"]),
        ("the entries under one entry, and none after it", "- Out of scope:\n  - the archive\n- The list.\n",
         ["the archive"]),
        ("a sentence before a line that introduces what is built",
         "The archive is out of scope. What is built:\n\n- The list.\n", ["The archive is out of scope."]),
        ("a section that says none", "## Out of scope\n\nNone.\n", []),
    )
    for label, body, wanted in lists:
        check(f"⛔ read whole: {label}", covers.exclusions(body) == wanted
              and not any(covers.stands(one, covers._delivering(body)) for one in wanted)
              and ("The list." in covers._delivering(body)) == ("The list." in body),
              str(covers._divided(body)))
    for body in ("```\nOut of scope: x\n```\n", "The preview is left out where no change exists.",
                 "The archive section is included."):
        check(f"and not: {body.splitlines()[-1]!r}", covers.exclusions(body) == [],
              str(covers.exclusions(body)))
    body = FULL + f"\n{LEFT}\n"
    document: dict[str, object] = {"title": TITLE, "pairs": []}
    ruled = _judged(document, body=body)
    question = _question(ruled)
    check("⛔ an exclusion the request does not state is asked about, the question naming the line",
          ruled.code == covers.OPEN and LEFT in str(_asked(question).get("question")),
          str(ruled.report()))
    for label, records, code in (
        ("the pick to leave it out closes it", _picked(question, covers.LEAVE), covers.HOLDS),
        ("⛔ the pick to cover it does not", _picked(question, covers.COVER), covers.OPEN),
        ("⛔ a dismissal does not", _picked(question, "", decision="reject", source="user_reject"),
         covers.OPEN),
        ("⛔ words of their own do not", _picked(question, "hm, maybe"), covers.OPEN),
        ("⛔ an answer nobody is shown to have given does not",
         _picked(question, covers.LEAVE, source="config"), covers.OPEN),
        ("⛔ nor a question put and not answered", [shapes.put_question(question)], covers.OPEN),
    ):
        ruled = _judged(document, body=body, records=records)
        check(label, ruled.code == code, str(ruled.report()))
    line: dict[str, object] = {"line": LEFT}
    excused = {**document, "exclusions": [{**line, "not_exclusion": "it is a note"}]}
    check("an exclusion that is none is held with why", _judged(
        excused, body=body).code == covers.HOLDS, "")
    check("⛔ and not once the person picked to cover it", _judged(
        excused, body=body, records=_picked(question, covers.COVER)).code == covers.OPEN, "")
    own = "leave the archive for later"
    quoted = {**document, "exclusions": [{**line, "said": own}]}
    check("⛔ words typed as the answer to the question are the person's, and can be quoted", _judged(
        quoted, body=body, records=_picked(question, own)).code == covers.HOLDS, "")
    check("⛔ words typed before a pick to cover it do not undo the pick", _judged(
        quoted, body=body, records=[shapes.prompt(own), *_picked(question, covers.COVER)]
    ).code == covers.REFUSED, "")
    check("and words typed after it do", _judged(
        quoted, body=body, records=[*_picked(question, covers.COVER), shapes.prompt(own)]
    ).code == covers.HOLDS, "")
    other = _judged(document, body=FULL + "\nOut of scope: the menu itself.\n",
                    records=_picked(question, covers.LEAVE))
    check("⛔ a pick made on one line does not close another", other.code == covers.OPEN, "")
    stated = {**document, "exclusions": [{"line": LEFT, "said": "leave the archive for later"}]}
    check("one the request states is held", _judged(
        stated, body=body, request=REQUEST + " Leave the archive for later.").code == covers.HOLDS, "")
    check("and one the person typed", _judged(
        stated, body=body, records=[shapes.prompt("leave the archive for later")]
    ).code == covers.HOLDS, "")
    check("⛔ words that stand nowhere are refused", _judged(stated, body=body).code == covers.REFUSED, "")

    asks = "File an item for the invoice page. It mirrors the order page."
    parts: list[object] = [{"part": "the list", "path": "covers.py", "same": "port.py"},
                           {"part": "the archive", "path": "built.py"}]
    entry: dict[str, object] = {"sentence": "It mirrors the order page.", "original": "the order page"}
    check("⛔ a mirror nobody read is refused", _judged(document, request=asks).code == covers.REFUSED, "")
    ruled = _judged({**document, "mirrors": [{**entry, "parts": parts}]}, request=asks)
    check("⛔ a part whose difference nothing answers is asked about, by name", ruled.code == covers.OPEN
          and "the archive" in str(_asked(_question(ruled)).get("question")), str(ruled.report()))
    check("and with every part answered it holds", _judged(
        {**document, "mirrors": [{**entry, "parts": parts[:1]}]}, request=asks).code == covers.HOLDS, "")


def _hold_the_picks(check: Check) -> None:
    print("\nan existing blocker, and what a pick closes:")
    gap = _document(*_delivers(FIRST, SECOND), _row(THIRD, covers.GAP), blocker=NOTES)
    going = mock.Mock(contending=lambda: [("feature/9-admin", None)])
    free = mock.Mock(contending=lambda: [])

    def under(answer: object) -> covers.Ruled:
        outcomes: list[object] = [answer]
        with mock.patch.object(claim, "status_for_item", side_effect=outcomes):
            return _judged(gap)

    for label, answer, said, silent in (
        ("⛔ work under way is said in the question and in its first option, with the branch", going,
         "feature/9-admin", False),
        ("a claim that cannot be read is said to be unread", claim.ClaimError("no remote"),
         "could not be read", False),
        ("and none is not mentioned", free, "under way", True),
    ):
        ruled = under(answer)
        one = _asked(_question(ruled))
        options = covers._items(one.get("options"))
        first = json.dumps(options[0], ensure_ascii=False) if options else ""
        text = str(one.get("question"))
        check(label, ruled.code == covers.OPEN and (
            said not in text + first if silent else said in text and said in first), text + first)
    question = _question(under(going))
    with mock.patch.object(claim, "status_for_item", return_value=free):
        for label, value, code in (
            ("⛔ the pick to widen closes nothing while the tracker's text lacks it", covers.COVER,
             covers.OPEN),
            ("nor does another item, until it is named", covers.OTHER, covers.OPEN),
            ("the pick to leave it out does, though the claim has moved since", covers.LEAVE,
             covers.HOLDS)):
            ruled = _judged(gap, records=_picked(question, value))
            check(label, ruled.code == code and not (ruled.open and ruled.open[0].get("question")),
                  str(ruled.report()))
        for label, value, other in (
            ("⛔ nor can the item's own work be answered in its place", covers.COVER,
             _row(THIRD, covers.OWN_WORK, why="x")),
            ("⛔ nor a file that is there", covers.OTHER,
             _row(THIRD, covers.EXISTS, cite={"path": "covers.py"}))):
            ruled = _judged(_document(*_delivers(FIRST, SECOND), other, blocker=NOTES),
                            records=_picked(question, value))
            check(label, ruled.code == covers.REFUSED and value in str(ruled.refused),
                  str(ruled.report()))
        wide = _tracker({**ITEMS, NOTES: (ITEMS[NOTES][0], FULL)})
        check("and once the tracker's text delivers it, it holds", _judged(_document(
            *_delivers(FIRST, SECOND, THIRD), blocker=NOTES), tracker=wide).code == covers.HOLDS, "")
        elsewhere = _document(*_delivers(FIRST, SECOND), _row(THIRD, covers.GAP))
        check("⛔ a pick made for one blocker does not close the gap in another", _judged(
            elsewhere, records=_picked(question, covers.LEAVE)).code == covers.OPEN, "")

    print("\nthe question at the hook:")
    with tempfile.TemporaryDirectory() as raw:
        checkout, tree = fixtures.plant_repository(Path(raw))
        holder.record(tree, "session-a")
        transcript = shapes.write_transcript(Path(raw) / "t.jsonl", [shapes.prompt("go on")])

        def put(tool_input: Mapping[str, object]) -> dict[str, object]:
            return named_work.answer(
                {"tool_name": named_work.QUESTION_TOOL, "cwd": str(checkout),
                 "session_id": "session-a", "transcript_path": str(transcript),
                 "tool_input": tool_input}, key="", configured=True)

        check("admitted as composed, while the session holds an item", put(question) == {},
              json.dumps(put(question)))
        changed = _changed(question, covers.LEAVE, "Leave it as a gap for later")
        check("⛔ and refused with one option reworded", bool(put(changed))
              and covers.read_question(changed) is None, json.dumps(put(changed)))
        check("⛔ a changed fact is no longer the question composed", covers.read_question(
            _changed(question, THIRD, FOURTH)) is None, "")


def _hold_the_start(check: Check) -> None:
    print("\nwhat an item is done through, read at the start:")

    def ruled(*entries: Mapping[str, object], picks: Mapping[str, str] | None = None
              ) -> tuple[int, dict[str, object]]:
        return covers.relies(_tracker(), {"item": EXPORTS, "on": [*entries]}, str(HERE), picks or {})

    screen: dict[str, object] = {"thing": "the archive section", "criterion": THIRD}
    code, said = ruled({**screen, "missing": "searched every menu entry"})
    question = covers._block(said.get("question"))
    one = _asked(question)
    text = str(one.get("question"))
    check("⛔ a screen the code lacks is reported with the item, the criterion and what was read",
          code == covers.OPEN and all(part in text for part in (
              ITEMS[EXPORTS][0], "the archive section", THIRD, "searched every menu entry")), text)
    check("its question is one that can end the work", named_work.declared_ending(one), str(one))
    key = covers.read_question(question) or ""
    check("the pick to take it lets the start go on, and the pick to leave it does not",
          ruled({**screen, "missing": "searched every menu entry"},
                picks={key: covers.GO_TAKE})[0] == covers.HOLDS
          and ruled({**screen, "missing": "searched every menu entry"},
                    picks={key: covers.GO_LEAVE})[0] == covers.OPEN, "")
    for label, entry, wanted in (
        ("⛔ missing, with nothing said of what was read", {"missing": " "}, covers.REFUSED),
        ("⛔ found, at a path that is not there", {"found": {"path": "absent.py"}}, covers.REFUSED),
        ("⛔ built by a criterion the item does not state", {"built_here": FOURTH}, covers.REFUSED),
        ("found in the code", {"found": {"path": "covers.py"}}, covers.HOLDS),
        ("built by another criterion of the item", {"built_here": FIRST}, covers.HOLDS),
        ("not established is asked about too", {"unestablished": "the menu is generated"}, covers.OPEN),
    ):
        code, said = ruled({**screen, **entry})
        check(label, code == wanted, json.dumps(said))
    check("⛔ a criterion the item does not state is refused",
          ruled({"thing": "x", "criterion": FOURTH, "found": {"path": "covers.py"}})[0]
          == covers.REFUSED, "")
    code, said = ruled()
    check("an item done through nothing says nothing", code == covers.NOTHING and not said["report"], "")


STAND_IN = """#!/bin/sh
echo "$@" >> "{at}/reached"
if [ "$1 $2" = "issue view" ]; then
  [ -f "{at}/items/$3" ] || exit 1
  exec cat "{at}/items/$3"
fi
case "$*" in *--jq*) echo 1234 ;; *) echo '[]' ;; esac
"""


class _Host:
    def __init__(self, at: Path, scripts: Path = HERE) -> None:
        self.at, self.scripts = at, scripts
        self.project, self.home = at / "project", at / "home"
        (at / "items").mkdir(parents=True)
        (at / "bin").mkdir()
        command = at / "bin" / "gh"
        command.write_text(STAND_IN.format(at=at), encoding="utf-8")
        command.chmod(0o755)
        for number, (title, body) in {**ITEMS, FILED: (TITLE, FULL)}.items():
            self.item(number, title, body)
        stated = self.project / config.CONFIG_PATH
        stated.parent.mkdir(parents=True)
        shutil.copy(Path(config.EXAMPLES, "github-issues.yaml"), stated)
        subprocess.run(["git", "init", "-q", str(self.project)], check=True, capture_output=True)

    def item(self, number: str, title: str, body: str) -> None:
        held: dict[str, object] = {"number": int(number), "title": title, "body": body,
                                   "state": "OPEN", "labels": [], "assignees": [],
                                   "url": f"https://example.invalid/OWNER/REPO/issues/{number}"}
        (self.at / "items" / number).write_text(json.dumps(held), encoding="utf-8")

    def reading(self, document: Mapping[str, object], body: str = FULL) -> str:
        (self.at / "request").write_text(REQUEST, encoding="utf-8")
        (self.at / "body").write_text(body, encoding="utf-8")
        path = self.at / "reading.json"
        held: dict[str, object] = {**document, "request": "request", covers.DRAFT: "body"}
        path.write_text(json.dumps(held), encoding="utf-8")
        return str(path)

    def claims(self, *branches: str) -> None:
        def git(*words: str) -> None:
            subprocess.run(["git", "-C", str(self.project), "-c", "user.name=a", "-c",
                            "user.email=", *words], check=True, capture_output=True)

        remote = str(self.at / "remote")
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", remote], check=True, capture_output=True)
        git("remote", "add", "origin", remote)
        git("commit", "-q", "--allow-empty", "-m", "base")
        git("push", "-q", "origin", "HEAD:refs/heads/main")
        for branch in branches:
            git("push", "-q", "origin", f"HEAD:refs/heads/{branch}")

    def port(self, operation: str, *arguments: str, reading: str = "",
             more: Iterable[str] = ()) -> tuple[int, str, bool]:
        return self.run("port.py", "--no-check-paths", "--invoke", operation,
                        *(part for one in arguments for part in ("--argument", one)),
                        *(["--covers", reading] if reading else []), *more)

    def run(self, script: str, *words: str) -> tuple[int, str, bool]:
        reached = self.at / "reached"
        reached.unlink(missing_ok=True)
        done = subprocess.run(
            [sys.executable, str(self.scripts / script), "--skills-root", str(self.project), *words],
            capture_output=True, text=True, timeout=60, check=False, cwd=str(self.project),
            env={**os.environ, holder.SESSION_ENV: "session-a", "CLAUDE_CONFIG_DIR": str(self.home),
                 "PATH": os.pathsep.join([str(self.at / "bin"), os.environ.get("PATH", "")])})
        calls = reached.read_text(encoding="utf-8").splitlines() if reached.exists() else []
        return (done.returncode, done.stdout + done.stderr,
                any(not one.startswith("issue view") for one in calls))


def _hold_the_port(check: Check, scratch: Path) -> None:
    grouped = ("--grouping-value", "0.1.0")
    full = _document(*_delivers(FIRST, SECOND, THIRD))
    gap = _document(*_delivers(FIRST, SECOND), _row(THIRD, covers.GAP))
    invented = _document(*_delivers(FIRST, SECOND), _row(THIRD, covers.LEFT_OUT, said="skip the archive"))

    Ran = tuple[int, str, bool]

    def create(name: str, body: str, document: Mapping[str, object] | None) -> Ran:
        host = _Host(scratch / name)
        path = host.reading(document, body) if document is not None else ""
        return host.port("create_item", TITLE, body, reading=path, more=grouped)

    def link(name: str, document: Mapping[str, object] | None, blocked: str = EXPORTS,
             blocker: str = FILED, scripts: Path = HERE) -> Ran:
        host = _Host(scratch / name, scripts)
        path = host.reading(document) if document is not None else ""
        return host.port("link_dependency", blocked, blocker, reading=path)

    def altered(name: str, script: str, old: str, new: str) -> Path:
        plugin = scratch / name
        shutil.copytree(HERE, plugin / "scripts")
        for beside in ("config", "agents"):
            shutil.copytree(HERE.parent / beside, plugin / beside)
        copy = plugin / "scripts" / script
        text = copy.read_text(encoding="utf-8")
        if text.count(old) != 1:
            raise AssertionError(f"what the copy of {script} takes out is not where it was")
        copy.write_text(text.replace(old, new), encoding="utf-8")
        return copy.parent

    def unguarded() -> Ran:
        return link("copy", None, scripts=altered(
            "plugin", "port.py", "if invoked == LINK_DEPENDENCY and covers_reading is None:", "if False:"))

    def uncompared() -> Ran:
        host = _Host(scratch / "copy2", altered(
            "plugin2", "covers.py", """self.ruled.refused.append(f'{blocked.shown}: no row answers""",
            """str(f'{blocked.shown}: no row answers"""))
        return host.port("create_item", TITLE, SHORT, more=grouped, reading=host.reading(
            _document(*_delivers(FIRST, SECOND)), SHORT))

    def gapped(name: str, *branches: str, remote: bool = True) -> Ran:
        host = _Host(scratch / name)
        if remote:
            host.claims(*branches)
        else:
            subprocess.run(["git", "-C", str(host.project), "remote", "add", "origin",
                            str(host.at / "absent")], check=True, capture_output=True)
        path = host.reading(_document(*_delivers(FIRST, SECOND), _row(THIRD, covers.GAP), blocker=NOTES))
        ran, asked = (host.port("link_dependency", EXPORTS, NOTES, reading=path),
                      host.run("covers.py", "check", "--file", path))
        return ran[0], ran[1] + asked[1], ran[2] or asked[2]

    def command(name: str, *words: str, document: Mapping[str, object] | None = None,
                body: str = SHORT) -> Ran:
        host = _Host(scratch / name)
        path = host.reading(document or {}, body)
        given = {"READING": path, "REQUEST": str(host.at / "request"), "BODY": str(host.at / "body")}
        return host.run("covers.py", *(given.get(one, one) for one in words))

    def exits(code: int, *named: str) -> Callable[[Ran], bool]:
        return lambda ran: (ran[0] == code and not ran[2] and "Traceback" not in ran[1]
                            and all(one in ran[1] for one in named))

    def refused(*named: str) -> Callable[[Ran], bool]:
        return lambda ran: (ran[0] == 2 and "Refused: " in ran[1] and not ran[2]
                            and all(one in ran[1] for one in named))

    def written(*named: str) -> Callable[[Ran], bool]:
        return lambda ran: ran[0] == 0 and ran[2] and all(one in ran[1] for one in named)

    def went_on(ran: Ran) -> bool:
        return ran[2] and "Refused" not in ran[1] and "Traceback" not in ran[1]

    left = FULL + f"\n{LEFT}\n"
    runs: tuple[tuple[str, Callable[[], Ran], Callable[[Ran], bool]], ...] = (
        ("⛔ a create over a missed criterion is refused, naming it, and nothing is created",
         lambda: create("c1", SHORT, _document(*_delivers(FIRST, SECOND))), refused(THIRD)),
        ("and over a body that delivers it goes on to the host",
         lambda: create("c2", FULL, full), went_on),
        ("⛔ a create over an exclusion and no reading is refused, naming the line",
         lambda: create("c3", left, None), refused(LEFT)),
        ("⛔ and with a reading that leaves it open",
         lambda: create("c4", left, full), refused(LEFT)),
        ("a create that leaves nothing out needs no reading",
         lambda: create("c5", FULL, None), went_on),
        ("⛔ a relation with no reading is refused, and none is written",
         lambda: link("l1", None), refused("covers.py check")),
        ("with that refusal removed from a copy of the port the relation is written",
         unguarded, written()),
        ("⛔ a relation over an open gap is refused", lambda: link("l2", gap), refused(THIRD)),
        ("⛔ and over a gap answered in words nobody typed",
         lambda: link("l3", invented), refused(THIRD, "typed")),
        ("⛔ a second item is not related on the first one's reading, and its criteria are named",
         lambda: link("l4", full, blocked=IMPORTS), refused(FOURTH)),
        ("a relation whose reading holds is written, the table beside it",
         lambda: link("l5", full), written('"coverage": "read"')),
        ("⛔ a reading of another title is not a reading of the item filed",
         lambda: link("l6", {**full, "title": "Another title"}), refused(THIRD)),
        ("an unread item is related, and said to be unread with its reason",
         lambda: link("l7", _document(blocked=BARE), blocked=BARE),
         written('"coverage": "unread"', "states no criteria")),
        ("with the comparison removed from a copy of the script the missed criterion goes through",
         uncompared, went_on),
        ("⛔ a gap over work under way writes no relation, and its question names the branch",
         lambda: gapped("g1", "feature/9-admin"), refused("under way, on `feature/9-admin`")),
        ("⛔ nor over work nobody holds, and says nothing of it",
         lambda: gapped("g2"), lambda ran: refused(THIRD)(ran) and "under way" not in ran[1]),
        ("⛔ nor where the claim cannot be read, and says so",
         lambda: gapped("g3", remote=False), refused("under way could not be read")),
        ("`owed` over nothing to answer exits 3",
         lambda: command("w1", "owed", "--request", "REQUEST", "--title", TITLE, "--body-file", "BODY"),
         exits(3, '"owed": false')),
        ("`owed` over a blocked item and a named heading exits 0", lambda: command(
            "w2", "owed", "--request", "REQUEST", "--title", TITLE, "--blocks", EXPORTS,
            "--blocked-by", OTHER, "--blocks", HEADLESS, "--heading", f"{HEADLESS}=Outcome"),
         exits(0, THIRD, '"criterion": "Done."', f'"blocker": "{OTHER}"')),
        ("⛔ and a heading with no text exits 2", lambda: command(
            "w3", "owed", "--request", "REQUEST", "--title", TITLE, "--heading", "7"), exits(2)),
        ("`check` exits 0 on a reading that holds", lambda: command(
            "w4", "check", "--file", "READING", "--blocks", EXPORTS, document=full, body=FULL),
         exits(0, '"holds": true')),
        ("⛔ 1 on an item it was named and the reading lacks", lambda: command(
            "w5", "check", "--file", "READING", "--blocks", IMPORTS, document=full, body=FULL),
         exits(1, FOURTH)),
        ("⛔ 5 on a gap", lambda: command("w6", "check", "--file", "READING", document=gap),
         exits(5, THIRD, '"question"')),
        ("⛔ and 2 on a reading that is not there", lambda: command("w7", "check", "--file", "absent"),
         exits(2)),
        ("`relies` exits 3 over nothing", lambda: command(
            "w8", "relies", "--file", "READING", document={"item": EXPORTS, "on": []}), exits(3)),
        ("⛔ and 5 over a missing screen", lambda: command(
            "w9", "relies", "--file", "READING", document={"item": EXPORTS, "on": [
                {"thing": "the archive", "criterion": THIRD, "missing": "the menu"}]}),
         exits(5, covers.GO_HEADER)),
        ("`form` exits 0", lambda: command("w10", "form"), exits(0, "not_exclusion")),
        ("⛔ the reading is refused beside any other operation",
         lambda: _Host(scratch / "o1").port("read_item", EXPORTS, reading="x"), refused("--covers")),
    )
    def run(one: tuple[str, Callable[[], Ran], Callable[[Ran], bool]]) -> Ran:
        return one[1]()

    print("\nthe port, as a child process over a stand-in host:")
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        ended: list[Ran] = list(pool.map(run, runs))
    for (label, _, holds), ran in zip(runs, ended):
        check(label, holds(ran), f"{ran[0]} {ran[2]} {ran[1][-500:]}")


def _hold_the_texts(check: Check) -> None:
    print("\nthe roles, and the surface:")
    script = '/scripts/covers.py" '

    def before(text: str, first: str, then: str) -> bool:
        return first in text and then in text and text.index(first) < text.rindex(then)

    filing = (SKILLS / "file-work-item" / "SKILL.md").read_text(encoding="utf-8")
    reference = (SKILLS / "file-work-item" / "references" / "covers.md").read_text(encoding="utf-8")
    starting = (SKILLS / "start" / "SKILL.md").read_text(encoding="utf-8")
    relying = (SKILLS / "start" / "references" / "relies.md").read_text(encoding="utf-8")
    closing = config.role_text(str(SKILLS / "close-out"))
    create, take = "## 5. Write it, and record the relations", 'scripts/claim.py" take'
    probes: tuple[tuple[str, str, str, Callable[[str], bool]], ...] = (
        ("the filing role runs `owed` before its create", filing, f"{script}owed",
         lambda text: before(text, f"{script}owed", create)),
        ("and passes the reading", filing, "--covers", lambda text: "--covers" in text),
        ("its reference runs `check`", reference, f"{script}check",
         lambda text: f"{script}check" in text),
        ("and puts the question before an existing blocker's body is written", reference,
         "put the question", lambda text: before(text, "put the question", "write_body")),
        ("the starting role reads what an item is done through before the claim", starting,
         "references/relies.md", lambda text: before(text, "references/relies.md", take)),
        ("its reference runs `relies`", relying, f"{script}relies",
         lambda text: f"{script}relies" in text),
        ("the close-out role passes a reading with a relation", closing, "--covers",
         lambda text: "--covers" in text),
    )
    for label, text, phrase, holds in probes:
        check(label, holds(text), "")
        check("  and reddens where it is deleted", not holds(text.replace(phrase, "")), phrase)
    step = next((part for part in starting.split("\n\n") if "references/relies.md" in part), "")
    check("the starting role's step does not hang on the built check's points",
          bool(step) and "built.py" not in step and "whatever `built_check.points` names" in starting, step)
    parts = [one.read_text(encoding="utf-8") for one in sorted(PARTS.glob("*.md"))]

    def stated(texts: Iterable[str]) -> int:
        return sum(text.splitlines().count(RULE) for text in texts)

    check("the rule is stated once on the surface", stated(parts) == 1, str(stated(parts)))
    check("  and a second statement is seen", stated([*parts, RULE]) == 2, "")


def self_test() -> int:
    failures: list[str] = []

    def check(label: str, holds: bool, detail: str) -> None:
        print(f"  {'ok  ' if holds else 'FAIL'}  {label}" + ("" if holds else f": {detail[:700]}"))
        if not holds:
            failures.append(label)

    _hold_the_rows(check)
    _hold_what_the_text_leaves_out(check)
    _hold_the_picks(check)
    _hold_the_start(check)
    with tempfile.TemporaryDirectory() as raw:
        _hold_the_port(check, Path(raw))
    _hold_the_texts(check)
    print(f"\n{f'{len(failures)} assertion(s) did not hold.' if failures else 'every check passed.'}")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, self_test))
