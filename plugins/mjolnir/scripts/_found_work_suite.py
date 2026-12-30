from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _deploy_checks as deploy_checks  # noqa: E402
import holder  # noqa: E402
from _hand_backs import SYNTHETIC  # noqa: E402
from _test_fixtures import plant_repository  # noqa: E402
from _test_transcripts import (  # noqa: E402
    MEASURED, MISREAD, SILENT, TYPED_ANSWER, answered, pick, prompt, put_question, question, replied,
    write_transcript,
)
from found_work import (  # noqa: E402
    ALSO_FLAG, ASKED_FLAG, Asking, DISMISSED, ENOUGH, FILE_ALL, FILE_IT, HERE, LEAVE_ALL, LEAVE_IT,
    NO, NOBODY, NOTHING_BEFORE, OWN_WORDS, Typed, UNMARKED, Verdict, YES, _HUMAN, _OPENING, _SHOWN,
    _THE_ASK, _block, _folded, _forbids, _items, _text, admitted, answered_words, answers,
    asked_report, asks, calls_off, create_verdict, its_question, offers_filing, person_said,
    question_refusal, read_its_question, shown_words, stands_in, transcript_of, typed_prompts,
    typed_request,
)

ANCHOR = "What holds found work to its item"
SURFACE = HERE.parent / "config" / "schema.md"

# The scripts the surface's subsection names as the rule's three mechanisms.
MECHANISMS = ("port.py", "named_work.py", "check_reply_defers_nothing.py")

# What the surface said before the rule: a landed item's found work answered by a new one.
RETIRED = "filed as a new item and started"

# And of the wordings a request was once told by.
RETIRED_LIST = "Three short wordings are requests too"

# What the subsection says decides, how long it holds, what one question covers, and what a quoted
# remark does.
DECIDES = "speaks of filing and does not refuse it"
UNTIL = "until the person calls the filing off"
ONE_QUESTION = "one question for every title"
A_REMARK_FILES = "a remark that is quoted files"
STATED = (DECIDES, UNTIL, ONE_QUESTION, A_REMARK_FILES)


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
    """Whether the surface's subsection names all three mechanisms, what makes a message a request,
    how long it holds and what one question covers, and the old rules are gone."""
    at = surface.find(f"### {ANCHOR}")
    if at < 0 or any(one in _folded(surface) for one in (RETIRED, RETIRED_LIST)):
        return False
    after = surface.find("\n## ", at)
    unit = surface[at:after if after > 0 else len(surface)]
    following = unit.find("\n### ", 1)
    unit = unit[:following] if following > 0 else unit
    return (all(one in _folded(unit) for one in STATED)
            and all(name in unit for name in MECHANISMS))


def _folded_plant(text: str, name: str) -> str:
    """The text with every `name` in it gone, one wrapped over two lines included."""
    return re.sub(r"\s+".join(map(re.escape, name.split())), "a script", text)


A_REMARK = "sessions like to file an issue too early"
_TITLE = "Export drops rows"
_TRACKER_NAME = "a-tracker: OWNER/REPO"
_WHETHER = "The export drops rows. Should I file it?"
_MERGE = "The checks are green. Should I merge it?"
_WORDS = "file an issue for the export bug"

Wording = tuple[str, str, bool]
WORDINGS: tuple[Wording, ...] = (
    *((said, "", True) for said in MISREAD),
    ("create 0.2.2, file there", _WHETHER, True),
    ("file it", "", True), ("file", "", True), ("File.", "", True), ("no, file it", "", True),
    ("don't fix it here, just file it", "", True), ("stop asking me and just file it", "", True),
    ("don't forget to file it", "", True), ("why don't you file it", "", True),
    ("didn't I tell you to file it", "", True), ("no, I want you to file it", "", True),
    ("you still have not filed it", "", True), ("you did not file it", "", True),
    ("the export does not work file it", "", True),
    ("the filing check does not know this, file it", "", True),
    ("create issues for both gaps", "", True), ("raise a bug for this", "", True),
    ("I want an issue for the slow export", "", True), ("ok, please\nfile them", "", True),
    (TYPED_ANSWER, "", True), (A_REMARK, "", True),
    ("yes", _WHETHER, True), ("go ahead", _WHETHER, True), ("all three", _WHETHER, True),
    ("both", _WHETHER, True), ("yes, all of them", _WHETHER, True),
    ("yes", "**Should I file it?**", True),
    ("yes", "Filed one. Do you want me to\ncreate issues for the other two?", True),
    ("go on", "", False), ("fix the bug", "", False), ("edit the file a.py", "", False),
    ("open the\nfile", "", False), ("do not touch these files", "", False),
    ("take the open item", "", False), ("add a card to the dashboard", "", False),
    ("do not file it", "", False), ("do not\nfile", "", False), ("do not, please, file it", "", False),
    ("yes, but do not file it", _WHETHER, False), ("don't file two, file one", "", False),
    ("do not file it, I will file it myself", "", False),
    ("I didn't ask you to file it", "", False), ("it does not need to be filed", "", False),
    ("file nothing", "", False), ("no filing", "", False), ("create no new item", "", False),
    ("yes", "", False), ("yes", _MERGE, False), ("yes", "Should I fix it here, not file it?", False),
    ("yes", f"```\n{_WHETHER}\n```\nDone.", False), ("yes", f"> {_WHETHER}", False),
    ("yes?", _WHETHER, False), ("fix it here", _WHETHER, False), ("later", _WHETHER, False),
    ("no", _WHETHER, False),
    ("don't merge before you file it", "", True), ("no need to ask, file them", "", True),
    ("you do not need to ask me before filing it", "", True),
    ("you must not forget to file it", "", True), ("read the log file and file a bug", "", True),
    ("stop asking me whether to file it, just file it", "", True),
    ("take the second one and file it", "", True), ("y", _WHETHER, True), ("ok do it", _WHETHER, True),
    ("yes", "Should I file these? If so, in which milestone?", True),
    ("hold off on filing it", "", False), ("cancel filing it", "", False), ("no more filing", "", False),
    ("nothing here should be filed", "", False), ("nobody asked you to file it", "", False),
    ("I would rather you fix it than file it", "", False),
    ("I'd rather you did not file it", "", False),
    ("that is why I said not to file it", "", False), ("this is why you must not file it", "", False),
    ("do not commit, push or file anything", "", False),
    ("do not, under any circumstances, file it", "", False),
    ("File it? No, fix it here.", "", False), ("stop asking me whether to file it", "", False),
    ("do it here, in this change", _WHETHER, False), ("go on with the export", _WHETHER, False),
    ("yes", "The config file is stale. Should I delete the config file?", False),
    ("yes", "The export drops rows. Should I fix it here or file it?", False),
    ("yes", f"{_WHETHER} {_MERGE}", False),
)


def misread_wordings(table: Sequence[Wording]) -> list[Wording]:
    return [one for one in table if asks(Typed(one[0], reply=one[1])) is not one[2]]


def assert_wordings(check: Callable[[str, bool, object], None]) -> None:
    print("\nWhich messages ask for a filing:")
    wrong = misread_wordings(WORDINGS)
    check(f"each of the {len(WORDINGS)} wordings reads as the table states", not wrong, wrong)
    for at, (said, reply, wanted) in enumerate(WORDINGS):
        turned = (said, reply, not wanted)
        planted = misread_wordings([*WORDINGS[:at], turned, *WORDINGS[at + 1:]])
        check(f"{'asks' if wanted else '⛔ does not ask'}: {said!r}"
              + (f" after {reply!r}" if reply else "") + ", and turned round it is what is named",
              planted == [turned], planted)
    print("\nWhich messages call the filing off:")
    for said, reply, wanted in (
        ("do not file it", "", True), ("never mind", "", True), ("wait", "", True), ("no", "", True),
        ("I didn't ask you to file it", "", True), ("file nothing", "", True),
        ("no", _WHETHER, True), ("no", "Filed the export bug.", True),
        ("no", _MERGE, False), ("no", f"Filed the export bug. {_MERGE}", False),
        ("go on", "", False), ("no, file it", "", False), ("don't file two, file one", "", False),
        ("now the import", "", False), ("no, the import comes first and then the export", "", False),
        ("do not touch these files", "", False), ("do not touch the config file", "", False),
        ("do not commit generated files", "", False), ("stop the dev server", "", False),
        ("wait for the checks", "", False), ("do not merge it until you file it", "", False),
        ("hold off on filing it", "", True), ("cancel the filing", "", True),
        ("File it? No, fix it here.", "", True), ("nah", _WHETHER, True),
        ("none of them", _WHETHER, True), ("don't", _WHETHER, True),
    ):
        check(f"{'calls it off' if wanted else '⛔ does not'}: {said!r}"
              + (f" after {reply!r}" if reply else ""),
              calls_off(Typed(said, reply=reply)) is wanted, "")


def assert_replies(check: Callable[[str, bool], None]) -> None:
    opened = prompt("go on")

    def reads(words: str, *records: dict[str, object]) -> bool:
        return admitted(words, person_said([opened, *records])) is not None

    print("\nA yes, by what stands between it and the reply:")
    check("straight after it", reads("yes", replied(_WHETHER), prompt("yes")))
    for label, between in (
        ("another prompt", prompt("the import too")), ("a tool call", called()),
        ("a prompt queued mid-turn", queued("the import too", _HUMAN)), ("a pick", pick("One")),
        ("a slash command", prompt("<command-name>/model</command-name>")),
    ):
        check(f"⛔ not with {label} between",
              not reads("yes", replied(_WHETHER), between, prompt("yes")))
    check("⛔ nor where the yes was queued",
          not reads("yes", replied(_WHETHER), prompt("yes", promptSource="queued")))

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

    print("\nHow long a request stands, and what is printed of it:")
    for said, before in ((ENOUGH, []), ("file", []), ("yes", [replied(_WHETHER)])):
        check(f"{said!r} stands after a message about other work",
              reads(said, *before, prompt(said), prompt("now the import")))
        for back in ("do not file it", "never mind"):
            check(f"⛔ and not after {back!r}", not reads(said, *before, prompt(said), prompt(back)))
            check(f"while one typed after {back!r} asks again",
                  reads(ENOUGH, *before, prompt(said), prompt(back), prompt(ENOUGH)))

    def about(words: str, *records: dict[str, object]) -> object:
        return asked_report(words, admitted(words, person_said(records))).get("asked_about")

    described = "also start should decline if an issue is already in flight. file"
    check("a yes prints the reply it answers", about("yes", replied(_WHETHER), prompt("yes"))
          == _WHETHER)
    check("words out of a message print the message", about("flight. file", prompt(described))
          == described)
    check("or that no reply stood there", about("file", prompt("file")) == NOTHING_BEFORE)
    long = "The export drops rows. " * 60
    shown = str(about("file", replied(long), prompt("file")))
    check("what is too long to print says it is cut", shown.startswith("(cut")
          and len(shown) < _SHOWN + 40)
    check("words nobody typed are printed as that, and as about nothing",
          asked_report("file it", None) == {"asked_not_typed_by_the_person": "file it"})


def assert_its_question(check: Callable[[str, bool], None]) -> None:
    """The question the check writes, read back whole and never from a likeness."""
    print("\nThe question the check writes:")
    for label, title, words in (
        ("a plain title", _TITLE, SILENT[0]),
        ("a title holding quotation marks and numbers", 'Item 7 and #7 say "no"', 'file "that" one'),
        ("values running over lines", "Export\n drops\trows", "do\nit"),
        ("a title written as the question's own lines", f'x"\n\n{_THE_ASK}', f"{_OPENING} y"),
    ):
        for titles in ((title,), (title, "Import hangs", "The word list is slow")):
            read = read_its_question(its_question(titles, _TRACKER_NAME, words))
            check(f"reads back over {len(titles)} title(s): {label}",
                  read == Asking(tuple(map(_folded, titles)), _TRACKER_NAME, _folded(words)))
    three = its_question((_TITLE, "Import hangs", "The word list is slow"), _TRACKER_NAME, SILENT[0])
    listed = _block(_items(three["questions"])[0])
    asked_of = _text(listed["question"])
    check("each title of several stands on a line of its own, and the picks speak of them all",
          asked_of.split("\n")[4:7] == [f'Title: "{_TITLE}"', 'Title: "Import hangs"',
                                        'Title: "The word list is slow"']
          and [_block(each).get("label") for each in _items(listed["options"])]
          == [FILE_ALL, LEAVE_ALL])
    fewer = asked_of.replace('Title: "Import hangs"\nTitle: "The word list is slow"\n', "")
    check("⛔ with all titles but one removed and the picks left it is not the check's own",
          read_its_question({"questions": [{**listed, "question": fewer}]}) is None)
    changed_title = read_its_question({"questions": [
        {**listed, "question": asked_of.replace("Import hangs", "Import stops")}]})
    check("⛔ and with a title changed it is about the changed one, and no longer the one composed",
          changed_title is not None and "Import hangs" not in changed_title.titles)
    whole = its_question((_TITLE,), _TRACKER_NAME, SILENT[0])
    one = _block(_items(whole["questions"])[0])
    text, options = _text(one["question"]), [_block(each) for each in _items(one["options"])]
    lines = text.split("\n")
    check("each fact stands on a line of its own, and the ask last and alone",
          lines[2:5] == [f'Your message: "{SILENT[0]}"', f"Tracker: {_TRACKER_NAME}",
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
    typed = typed_prompts([prompt(f"{long}{A_REMARK}"), prompt(f"ok, {SILENT[0]}")])
    check("words lifted out of a short prompt show it whole",
          shown_words(SILENT[0], typed) == f"ok, {SILENT[0]}")
    check("words out of a long one are shown alone", shown_words(A_REMARK, typed) == A_REMARK)
    check("⛔ and words too long to show are not", not shown_words(_folded(long), typed))


def assert_answers(check: Callable[[str, bool], None]) -> None:
    """What each record of an answer reads as. ⛔ Every shape but a marked pick is no yes."""
    whole = its_question((_TITLE,), _TRACKER_NAME, SILENT[0])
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
        *((f"typed into it, {said!r}", answered(whole, said), [wanted]) for said, wanted in (
            (TYPED_ANSWER, YES), ("file it", YES), ("ok, file this", YES), ("no, file it", YES),
            ("yes", YES), ("yes, go ahead", YES), ("no, fix it here", NO), ("no", NO),
            ("do not file it", NO), ("never mind", NO), ("later", OWN_WORDS), ("file it?", OWN_WORDS),
            ("yes, but later", OWN_WORDS), ("do it here, in this change", OWN_WORDS),
            ("go on with the export", OWN_WORDS),
            ("file it. Actually no, do not file it.", OWN_WORDS),
            ("file it. Never mind.", OWN_WORDS))),
        ("⛔ text a hook supplied", answered(whole, "file it", source="hook"), [UNMARKED]),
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
    several = its_question((_TITLE, "Import hangs"), _TRACKER_NAME, SILENT[0])
    for said, wanted_kind in ((FILE_ALL, YES), (LEAVE_ALL, NO), ("file both", YES), ("yes", YES),
                              ("file it", YES), ("file both but the second", OWN_WORDS),
                              ("file them, not the import", OWN_WORDS), ("the first one", OWN_WORDS),
                              ("file this one, not the import", OWN_WORDS),
                              ("file both. Do not file the second one.", OWN_WORDS), ("no", NO)):
        check(f"over two titles, {said!r}: {wanted_kind}",
              kinds(put_question(several), answered(several, said)) == [wanted_kind])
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
    carried = answered_words([put_question(put), answered(put, typed)])
    check("typed words carry the question they answer, and no title where it is a role's own",
          [(one.reply, one.asking) for one in carried] == [(text, None)], carried)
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


def assert_deploy_check(check: Callable[[str, bool, object], None], root: Path,
                        scratch: Path) -> None:
    print("\nA run of the check of a deploy, and the one item its start admits:")
    typed = f"<command-name>/mjolnir:{deploy_checks.SKILL}</command-name>"
    started = write_transcript(scratch / "started.jsonl", [prompt(typed), prompt("go on")])
    unstarted = write_transcript(scratch / "unstarted.jsonl", [prompt("check what we deployed")])
    asked = write_transcript(scratch / "asked.jsonl", [prompt("file an issue for the export")])

    def verdict(transcript: Path, run: str | None = "staging-1", words: str | None = None,
                session: str = "session-d",
                title: str = deploy_checks.title_for("staging")) -> Verdict:
        return create_verdict(words, title=title, tracker=lambda: _TRACKER_NAME, session=session,
                              cwd=root, skills_root=root, transcript=transcript, deploy_check=run)

    def kept(result: str, umbrella: str | None = None, ended: bool = False,
             run: str = "staging-1") -> None:
        deploy_checks.save(str(root), {
            "format": deploy_checks.FORMAT, "run": run, "target": "staging",
            "sessions": ["session-d"], "umbrella": umbrella, "start": None,
            "ended": {"result": "clean"} if ended else None, "rounds": [{"result": result}]})

    check("no run, no change: a session that took nothing files freely",
          verdict(started, run=None) == Verdict(), verdict(started, run=None))
    check("⛔ a run nobody opened admits nothing", bool(verdict(started).refusal), "")
    kept(deploy_checks.CLEAN)
    check("⛔ a run with no defect admits nothing",
          "no closed round with a defect" in verdict(started).refusal, verdict(started))
    kept(deploy_checks.DEFECTS)
    first = verdict(started)
    check("the person's own start admits the umbrella item",
          not first.refusal and first.question is None and first.request is not None
          and deploy_checks.SKILL in first.request.about, first)
    check("⛔ under no other title than the umbrella item's",
          "and this is another" in verdict(started, title=_TITLE).refusal,
          verdict(started, title=_TITLE))
    other = verdict(started, run=None)
    check("⛔ and no other item: a create without the flag is refused while the run is open",
          "one umbrella item and no other" in other.refusal, other)
    check("the person's typed words still admit another",
          not verdict(asked, run=None, words="file an issue for the export").refusal, "")
    check("⛔ a start that is not the person's is refused without words",
          bool(verdict(unstarted).refusal), verdict(unstarted))
    put = verdict(unstarted, words="check what we deployed")
    check("⛔ and with them it is asked, nothing being filed",
          put.question is not None and put.request is None, put)
    check("⛔ a transcript nobody could read is no start",
          bool(verdict(scratch / "absent.jsonl", words="check").refusal), "")
    check("⛔ nor is a run another session holds",
          "no open run of this session" in verdict(started, session="session-e").refusal, "")
    deploy_checks.created(str(root), "staging-1", "12", "session-d", first.start)
    check("⛔ the second item of the run is refused, naming the first",
          "umbrella item 12" in verdict(started).refusal, verdict(started))
    kept(deploy_checks.DEFECTS, run="staging-2")
    check("⛔ one start admits one item over a second run too",
          bool(verdict(started, run="staging-2").refusal), verdict(started, run="staging-2"))
    for run in ("staging-1", "staging-2"):
        kept(deploy_checks.CLEAN, ended=True, run=run)
    check("an ended run changes nothing",
          verdict(started, run=None) == Verdict(), verdict(started, run=None))


def self_test() -> int:
    failures = 0

    def check(label: str, held: bool, detail: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'}  {label}" + ("" if held else f": {detail}"))
        failures += 0 if held else 1

    print("Words typed as an own answer in the question tool:")
    _hold_answered_words(check)
    print()

    words = _WORDS

    def asked(said: str, prompts: list[Typed]) -> bool:
        return admitted(said, prompts) is not None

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

    denied = typed_prompts([prompt("Do not file an issue. Fix it here.")])
    check("words lifted out of a message forbidding the filing ask for nothing",
          stands_in("file an issue", denied) and not asked("file an issue", denied))
    check("one word is a quotation, the message it stands in deciding",
          asked("file", typed_prompts([prompt("file it now")]))
          and not asked("file", typed_prompts([prompt("do not file it")])))

    assert_wordings(check)
    assert_replies(check)
    assert_its_question(check)
    assert_answers(check)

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
                    tracker: Callable[[], str] = lambda: _TRACKER_NAME,
                    also: tuple[str, ...] = ()) -> Verdict:
            return create_verdict(said, title=title, tracker=tracker, session=session, cwd=cwd,
                                  transcript=transcript, also=also)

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

            for words_typed in ("create 0.2.2, file there", "i mean file you",
                                "make sure you filed them botrh", "yes", "go ahead", "all three"):
                given = verdict(words_typed, said(replied(_WHETHER), prompt(words_typed)),
                                tracker=unneeded)
                check(f"{state}: {words_typed!r} after a reply asking whether to file files with no "
                      "further question", given.request is not None and given.question is None
                      and not given.refusal, given)
            for label, records in (("the merge", [replied(_MERGE), prompt("yes")]),
                                   ("a filing, a tool call between",
                                    [replied(_WHETHER), called(), prompt("yes")])):
                given = verdict("yes", said(*records))
                check(f"⛔ {state}: a yes after a reply asking about {label} is asked about",
                      given.request is None and given.question is not None, given)
            table: tuple[tuple[str, str, list[dict[str, object]], str], ...] = (
                ("nobody typed", "file a card for it", [prompt("go on")], "stand in nothing"),
                ("forbidding it", "do not file it", [prompt("do not file it")], "says not to file"),
                ("lifted out of a message forbidding it", "file an issue",
                 [prompt("do not file an issue")], "says not to file"),
                ("typed before they called it off", ENOUGH, [prompt(ENOUGH), prompt("never mind")],
                 "called the filing off"),
            )
            for label, passed, records, reason in table:
                given = verdict(passed, said(*records), tracker=unneeded)
                why = given.refusal
                places = [why.find(one) for one in (
                    f"the words passed as `{ASKED_FLAG}`", reason, "item is not filed on them")
                    ] + [why.lower().find("item 7")]
                check(f"⛔ {state}: words {label} are refused, the reason first and the item last",
                      places[0] == 0 and places == sorted(places) and len(set(places)) == 4
                      and given.question is None, why)
                check(f"{state}: and nobody is told to type `{ENOUGH}`", f"`{ENOUGH}`" not in why, why)
            given = verdict(ENOUGH, said(prompt("do not file it"), prompt(ENOUGH)))
            check(f"{state}: a request typed after a message against the filing files",
                  given.request is not None, given)
            given = verdict(ENOUGH, said(prompt(ENOUGH), replied(_MERGE), prompt("no")))
            check(f"{state}: a no to the merge ends no request", given.request is not None, given)
            for label, passed in (
                ("saying nothing of filing", SILENT[1]),
                ("against the filing in part",
                 "do not file it as a bug, put it on the app tracker as a story"),
            ):
                given = verdict(passed, said(prompt(passed)))
                check(f"⛔ {state}: words {label} are asked about",
                      read_its_question(given.question or {}) == Asking((_TITLE,), _TRACKER_NAME, passed)
                      and given.request is None and not given.refusal
                      and "asks for a filing: where" not in given.why, given)
                given = verdict(passed, said(prompt(passed), prompt(ENOUGH)))
                check(f"{state}: and beside a message that asks, the role is sent to that one",
                      given.question is not None and "asks for a filing: where" in given.why, given)
            given = verdict(None, said(prompt(A_REMARK)), tracker=unneeded)
            check(f"⛔ {state}: a remark mentioning filing files nothing by itself",
                  bool(given.refusal) and given.question is None, given)
            remark = f"{A_REMARK}, look into it"
            given = verdict(A_REMARK, said(prompt(remark)))
            check(f"{state}: quoted all the same it files, and its message is printed beside it",
                  asked_report(A_REMARK, given.request)
                  == {"asked": A_REMARK, "asked_about": remark}, given)

        def assert_asked(state: str) -> None:
            """What the person is asked over a message that says nothing of filing, and what each
            answer does."""
            def said(*records: dict[str, object]) -> Path:
                return write_transcript(scratch / "asked.jsonl", records)

            def its(words: str, *titles: str, tracker: str = _TRACKER_NAME) -> dict[str, object]:
                return its_question(titles or (_TITLE,), tracker, words)

            other, third = "Import hangs", "The word list is slow"
            words = SILENT[0]
            first = verdict(words, said(prompt(words)))
            check(f"{state}: {words!r} files nothing by itself, and the person is asked, the title "
                  "and the tracker named",
                  first.request is None and not first.refusal and first.question == its(words), first)
            put = [prompt(words), put_question(its(words))]
            for label, value, printed in (("their pick", FILE_IT, FILE_IT),
                                          ("the answer issue 990 quotes", TYPED_ANSWER, TYPED_ANSWER),
                                          ("a typed yes", "yes", "yes")):
                agreed = verdict(words, said(*put, answered(its(words), value)))
                check(f"{state}: and on {label} it is filed, nothing typed again, the answer printed",
                      agreed.request is not None and agreed.request.answer == printed
                      and agreed.question is None and not agreed.refusal, agreed)
            quoted = verdict("file this bug too", said(*put, answered(its(words), TYPED_ANSWER)),
                             title=other)
            check(f"{state}: words of that answer asking for one more thing file it",
                  quoted.request is not None and quoted.question is None, quoted)
            for label, answer_to in (
                ("a no", answered(its(words), LEAVE_IT)),
                ("a typed no", answered(its(words), "no, fix it here")),
                ("a dismissal", {**answered(its(words), "", decision="reject", source="user_reject"),
                                 "toolUseResult": "Error"}),
            ):
                given = verdict(words, said(*put, answer_to))
                check(f"⛔ {state}: {label} files nothing, and the same words are not asked about "
                      "again", bool(given.refusal) and given.question is None, given)
                given = verdict(SILENT[1], said(*put, answer_to, prompt(SILENT[1])))
                check(f"{state}: after {label} a later message is read, and asked about",
                      given.question is not None and given.request is None, given)
                given = verdict(ENOUGH, said(prompt(ENOUGH), *put, answer_to))
                check(f"⛔ {state}: and a request typed before {label} does not outlast it",
                      bool(given.refusal), given)
                given = verdict(ENOUGH, said(*put, answer_to, prompt(ENOUGH)))
                check(f"{state}: while one typed after it files", given.request is not None, given)
                given = verdict(ENOUGH, said(prompt(ENOUGH), *put, answer_to), title=other)
                check(f"{state}: and {label} ends nothing for a title it did not list",
                      given.request is not None, given)

            both = its(words, _TITLE, other)
            given = verdict(words, said(prompt(words)), also=(other, _TITLE, other))
            check(f"{state}: the titles of one request are asked about together, each once",
                  given.question == both, given)
            asked_both = [prompt(words), put_question(both)]
            agreed_to = [*asked_both, answered(both, FILE_ALL)]
            for title in (_TITLE, other):
                for label, since in (("at once", []), ("after a message about other work",
                                                       [prompt("now the import"), prompt("go on")])):
                    given = verdict(words, said(*agreed_to, *since), title=title)
                    check(f"{state}: one yes admits {title!r} {label}", given.request is not None
                          and given.question is None, given)
                for off in ("do not file it", "never mind"):
                    given = verdict(words, said(*agreed_to, prompt(off)), title=title)
                    check(f"⛔ {state}: and no longer {title!r} after {off!r}",
                          given.request is None, given)
                given = verdict(words, said(*asked_both, answered(both, LEAVE_ALL)), title=title)
                check(f"⛔ {state}: one no refuses {title!r}", bool(given.refusal), given)
            for label, title, tracker in (
                ("another title", third, _TRACKER_NAME),
                ("the same title on another tracker", _TITLE, "a-tracker: OTHER/REPO"),
            ):
                given = verdict(words, said(*agreed_to), title=title, tracker=lambda: tracker)
                check(f"⛔ {state}: a yes does not admit {label}, which is asked about",
                      given.request is None and given.question == its(words, title, tracker=tracker),
                      given)
            given = verdict(words, said(*agreed_to), title=third, also=(_TITLE,))
            check(f"{state}: a title already answered is not put again beside another",
                  given.question == its(words, third), given)
            again = its(SILENT[1], _TITLE, other)
            given = verdict(SILENT[1], said(*asked_both, answered(both, LEAVE_ALL), prompt(SILENT[1])),
                            also=(other,))
            check(f"{state}: two titles refused once are asked about together after a later message",
                  given.question == again, given)
            again = its(SILENT[1])
            closed = [prompt(ENOUGH), *put, answered(its(words), LEAVE_IT), prompt(SILENT[1]),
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
            for value in (FILE_IT, "file it"):
                given = verdict(words, said(*put, answered(its(words), value, source="hook")))
                check(f"⛔ {state}: {value!r} not marked as the person's files nothing, and the "
                      "refusal names what does",
                      given.question is None and f"`{ENOUGH}`" in given.refusal, given)
            given = verdict(SILENT[1], said(
                *put, answered(its(words), FILE_IT, source="hook"), prompt(SILENT[1])))
            check(f"{state}: while a message typed after it is asked about",
                  given.question is not None and given.request is None, given)
            menu = question("File it", "Fix it here")
            for passed in (None, "File it"):
                given = verdict(passed, said(prompt("go on"), put_question(menu),
                                             answered(menu, "File it")), tracker=unneeded)
                check(f"⛔ {state}: a pick from a menu the session wrote is no request, passed as "
                      f"{passed!r}", bool(given.refusal) and given.question is None, given)
            check(f"⛔ {state}: nor are words nobody typed, or none at all, asked about",
                  all(verdict(one, said(prompt("go on")), tracker=unneeded).refusal
                      for one in (None, "", "please make a card")))
            given = verdict("go on", said(prompt("go on")))
            check(f"⛔ {state}: and a quoted `go on` files nothing", given.request is None, given)
            long = f"{'the export is slow, ' * 30}{SILENT[0]}"
            check(f"{state}: words too long to show are refused, asking for the part that asks",
                  "too long to show" in verdict(_folded(long), said(prompt(long))).refusal
                  and verdict(SILENT[0], said(prompt(long))).question == its(SILENT[0]))
            for label, title, tracker in (("title", " ", _TRACKER_NAME), ("tracker", _TITLE, "")):
                given = verdict(words, said(prompt(words)), title=title, tracker=lambda: tracker)
                check(f"⛔ {state}: a create naming no {label} is refused, saying so",
                      f"names no {label}" in given.refusal and given.question is None, given)
            check(f"{state}: what a question is put with names the flag for the other titles",
                  f"`{ALSO_FLAG}`" in first.why, first.why)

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
                unknown = SILENT[0]
                own, at = its_question((_TITLE,), _TRACKER_NAME, unknown), scratch / "own.jsonl"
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
                write_transcript(lone, [prompt("file"), prompt("never mind")])
                why = put(put_file, lone)
                check(f"⛔ {state}: refused once the person called it off", bool(why), why)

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

        assert_deploy_check(check, main_checkout, scratch)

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
    for gone in (RETIRED, RETIRED_LIST):
        check(f"a planted surface saying *{gone}* is not read as stating it",
              not states_the_rule(surface + f"\nIt is {gone}.\n"))
    for name in (*MECHANISMS, *STATED):
        at = surface.find(f"### {ANCHOR}")
        planted = surface[:at] + _folded_plant(surface[at:], name)
        check(f"nor is one whose subsection does not name {name}", not states_the_rule(planted))

    print(f"\n{'FAILED' if failures else 'passed'}: {failures} failure(s).")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, self_test))
