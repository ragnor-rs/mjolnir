from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from collections.abc import Callable, Mapping
from dataclasses import replace
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import holder  # noqa: E402
from _hand_backs import SYNTHETIC  # noqa: E402
from _test_fixtures import plant_repository  # noqa: E402
from _test_transcripts import (  # noqa: E402
    MEASURED, MISREAD, OBSERVED, answered, pick, prompt, put_question, question, replied,
    write_transcript,
)
from found_work import (  # noqa: E402
    ASKED_FLAG, A_CHOICE, Asking, DISMISSED, ENOUGH, FILE_IT, HERE, LEAVE_IT, NO, NOBODY, NONE_OPEN,
    NOTHING_BEFORE, NOT_OURS, NO_FILING, NO_REPLY, NO_WORK, OWN_WORDS, SECOND_ACT, SEVERAL,
    TITLE_APART, UNMARKED, Verdict, YES, _ANOTHER_ACT, _HUMAN, _OPENING, _SHOWN, _THE_ASK, _block,
    _folded, _forbids, _items, _text, admitted, answered_words, answers, asked, asked_report,
    asks_for_filing, create_verdict, fits, its_question, offers_filing, question_refusal,
    read_its_question, shown_words, stands_in, transcript_of, typed_prompts, typed_request,
)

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


def queued(text: str, kind: str) -> dict[str, object]:
    origin: dict[str, object] = {"kind": kind}
    attached: dict[str, object] = {"type": "queued_command", "commandMode": "prompt",
                                   "prompt": text, "origin": origin}
    return {"type": "attachment", "attachment": attached}


def called(text: str = "") -> dict[str, object]:
    """An `assistant` record calling a tool, after any text named."""
    record = replied(*([text] if text else []))
    _items(_block(record["message"])["content"]).append(
        {"type": "tool_use", "id": "q", "name": "Bash", "input": {}})
    return record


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
    _block(notice["message"])["model"] = SYNTHETIC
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
        main_checkout, tree = plant_repository(scratch)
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
        import _harness_store as harness_store  # noqa: PLC0415 -- the suite's

        previous = os.environ.get(harness_store.CONFIG_DIR)
        os.environ[harness_store.CONFIG_DIR] = str(home)
        try:
            check("a transcript is found under whichever project's directory holds it",
                  str(transcript_of("session-a") or "").endswith("/-a-tree/session-a.jsonl"))
            check("and a session id that is a path finds none", transcript_of("../x") is None)
        finally:
            if previous is None:
                os.environ.pop(harness_store.CONFIG_DIR, None)
            else:
                os.environ[harness_store.CONFIG_DIR] = previous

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


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, self_test))
