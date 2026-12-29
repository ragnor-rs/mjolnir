from __future__ import annotations

import contextlib
import functools
import io
import json
import os
import re
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _merge_record as merge_record  # noqa: E402
import _planted_hosts as planted_hosts  # noqa: E402
import merge_offer  # noqa: E402
from _offer import (  # noqa: E402
    CHECKED_IT, HEADER, LATER, Offer, THE_ASK, UNCHECKED, _block, _digest, _items, _text,
    approval_contradicted, its_question, picked, read_offer, waiver_unproved,
)
from merge_offer import (  # noqa: E402
    CHECK, OfferError, compose, main, question_refusal, record, reworded,
)

if TYPE_CHECKING:
    import config as reader

_CHANGE = "an-owner/a-repository#7"
_ADDRESS = "https://a-host/an-owner/a-repository/pull/7"
_FACTS = (f'Merge PR {_ADDRESS} "A change", for #5 "An item".\n\nRuns:\n- all concluded green')
_TITLED = f'Merge PR {_ADDRESS} "Version 1"'
_NO_ISSUE_FACTS = f"{_TITLED}, no issue is behind this change.\n\nRuns:\n- all concluded green"
_HEAD = "a" * 40
_LATER_HEAD = "b" * 40


def _hold_the_answer(check: Callable[[str, bool, str], None]) -> None:
    offer = its_question(_CHANGE, _HEAD, _FACTS)

    def recorded(records: list[dict[str, object]] | None, change: str = _CHANGE,
                 head: str = _HEAD, code: int = 0) -> tuple[int, list[str], str]:
        sent: list[str] = []

        def host(args: list[str], _timeout: int) -> tuple[int, str]:
            sent.append(Path(args[args.index("--body-file") + 1]).read_text(encoding="utf-8"))
            return code, "an-address"

        said, status = record(change, head, "a-person", records, "2026-01-01T00:00:00Z", host=host)
        return status, sent, said

    def rows(sent: list[str]) -> list[tuple[str, str, str]]:
        return [(row["question"], row["verdict"], row["at commit"])
                for one in sent for row in merge_record.answers_in(one)]

    for label, value, checked, merged in (
        ("checked", CHECKED_IT, "approved", "approved"),
        ("waived", UNCHECKED, "waived", "approved"),
        ("later", LATER, "later", "later"),
    ):
        status, sent, said = recorded(picked(offer, value))
        check(f"{label}: one comment holds both records, at the one commit the offer named",
              status == 0 and len(sent) == 1
              and rows(sent) == [(CHECK, checked, _HEAD), ("merge_now", merged, _HEAD)],
              f"{said} {sent}")
    _, sent, said = recorded(picked(offer, UNCHECKED))
    check("⛔ the waived record says on the change that the check was not made, and who waived it",
          "was not made on this change: a-person waived it" in sent[0]
          and "`waived`" in said and "a-person" in said, sent[0])
    _, sent, _ = recorded(picked(offer, CHECKED_IT))
    check("and a check that was made carries no such line", "waived" not in sent[0], sent[0])
    status, sent, said = recorded(picked(offer, LATER, afkTimeoutMs=60000))
    check("an offer nobody answered is recorded unanswered twice, by nobody",
          status == 0 and [one[1] for one in rows(sent)] == ["unanswered", "unanswered"]
          and "| nobody |" in sent[0], f"{said} {sent}")
    stale = its_question(_CHANGE, _LATER_HEAD, _FACTS)
    elsewhere = its_question("an-owner/a-repository#8", _HEAD, _FACTS)
    changed = reworded(offer, "Records that you made", "Says you made")
    for label, records in (
        ("⛔ a bare typed yes", picked(offer, "yes")),
        ("typed words beside a pick", picked(offer, CHECKED_IT, response="go on")),
        ("a dismissed offer", picked(offer, "", decision="reject", source="user_reject")),
        ("an answer a classifier supplied", picked(offer, CHECKED_IT, source="config")),
        ("a hook's refusal", picked(offer, CHECKED_IT, decision="reject", source="hook")),
        ("a reworded offer", picked(changed, CHECKED_IT)),
        ("an offer at another head", picked(stale, CHECKED_IT)),
        ("an offer on another change", picked(elsewhere, CHECKED_IT)),
        ("a pick a typed answer followed", [*picked(offer, UNCHECKED), *picked(offer, "wait")]),
        ("a transcript with no offer", []),
    ):
        status, sent, said = recorded(records)
        check(f"{label}: nothing is recorded, and the offer is put again",
              status == 3 and not sent and "put the offer again" in said, f"{status} {said}")
    status, sent, said = recorded(None)
    check("⛔ a transcript that cannot be read is unread, never an offer to put again",
          status == 2 and not sent and "could not be read" in said, f"{status} {said}")
    status, _, said = recorded(picked(offer, CHECKED_IT), code=1)
    check("a host that takes no record exits 1, saying neither stands",
          status == 1 and "Nothing was recorded" in said, said)


def _hold_the_readings(check: Callable[[str, bool, str], None]) -> None:
    import _test_transcripts as shapes  # noqa: PLC0415
    import try_it  # noqa: PLC0415

    offer = its_question(_CHANGE, _HEAD, _FACTS)
    check("the offer is read back as what it was composed for",
          read_offer(offer) == Offer(_CHANGE, _HEAD, _digest(_CHANGE, _HEAD, _FACTS)), "")
    check("the ask stands last and alone, after the change and the commit",
          _text(_block(_items(offer["questions"])[0])["question"]).endswith(
              f"\n\n{THE_ASK}"), "")
    with tempfile.TemporaryDirectory() as where:
        path = Path(where) / "t.jsonl"

        def proof(records: list[dict[str, object]], head: str = _HEAD) -> str:
            return waiver_unproved(str(shapes.write_transcript(path, records)), _CHANGE, head)

        check("a waiver the transcript shows picked is proved",
              proof(picked(offer, UNCHECKED)) == "", proof(picked(offer, UNCHECKED)))
        for label, said in (
            ("another option picked", proof(picked(offer, CHECKED_IT))),
            ("no offer put", proof(picked(shapes.question("Merge now"), "Merge now"))),
            ("the pick at another head", proof(picked(offer, UNCHECKED), _LATER_HEAD)),
            ("a transcript that is not there", waiver_unproved(str(path) + "x", _CHANGE, _HEAD)),
            ("no transcript named", waiver_unproved("", _CHANGE, _HEAD)),
        ):
            check(f"⛔ {label}: the waiver is not proved", bool(said), said)
    alone = shapes.question("It works", "It does not", text=f"{_CHANGE}: {try_it.RUN_ASK}")
    by_address = shapes.question("It works", "It does not", text=f"{_ADDRESS}: does it work?")
    other = shapes.question("It works", "It does not", text=f"{_ADDRESS}1: does it work?")
    for label, records, refused in (
        ("the offer waived", picked(offer, UNCHECKED), True),
        ("the offer put off", picked(offer, LATER), True),
        ("the offer answered yes in words", picked(offer, "yes"), True),
        ("the offer picked as checked", picked(offer, CHECKED_IT), False),
        ("the check put alone since", [*picked(offer, LATER), *picked(alone, "It works")], False),
        ("the check put alone since, by the change's full address",
         [*picked(offer, LATER), *picked(by_address, "It works")], False),
        ("the check put alone since on another change",
         [*picked(offer, LATER), *picked(other, "It works")], True),
        ("no question on the change", [], False),
    ):
        said = approval_contradicted(records, _CHANGE)
        check(f"an approval written by hand after {label}: {'refused' if refused else 'free'}",
              bool(said) is refused, said)
    check("and an unread transcript refuses none", approval_contradicted(None, _CHANGE) == "", "")

    def put(text: str, *labels: str, header: str = "Merge") -> dict[str, object]:
        listed: list[object] = [{"label": one, "description": ""} for one in labels]
        one: dict[str, object] = {"question": text, "header": header, "options": listed,
                                  "multiSelect": False}
        return {"questions": [one]}

    second = _items(put("Merge it?", "Merge now", "Later")["questions"])
    beside: dict[str, object] = {
        "questions": [*_items(put(try_it.RUN_ASK, "It works", "It does not")["questions"]),
                      *second]}
    described = put(try_it.RUN_ASK, "Yes", "Later")
    _block(_items(_block(_items(described["questions"])[0])["options"])[0])["description"] = (
        "Merges the change")
    crowded: dict[str, object] = {"questions": [*_items(offer["questions"]), *second]}
    for label, planted in (
        ("⛔ the check's closing question beside a merge option",
         put(f"The change runs.\n\n{try_it.RUN_ASK}", "Yes, merge", "No")),
        ("the same under no target", put(try_it.UNSTARTED_ASK, "Merge now", "Later")),
        ("the check named in the line that asks",
         put("Is `human_verification` passed, and does it merge?", "Merge now", "Later")),
        ("a bare yes to a line asking for both",
         put("Is `human_verification` passed, and does this merge now?", "Yes", "Later")),
        ("the merge in an option's description alone", described),
        ("the check and the merge as two questions of one group", beside),
        ("the offer beside another question", crowded),
        ("the offer reworded", reworded(offer, LATER, "Not yet")),
        ("the offer's facts reworded", reworded(offer, "concluded green", "passed")),
    ):
        check(f"{label}: refused", bool(question_refusal(planted)), "admitted")
    for label, planted in (
        ("the composed offer", offer),
        ("the check put alone", put(f"The steps.\n\n{try_it.RUN_ASK}", "It works", "It does not")),
        ("the check alone, one option keeping it from merging",
         put(try_it.RUN_ASK, "It works", "It fails, do not merge")),
        ("a plain merge ask reporting the check as answered",
         put("Done checks:\n- `human_verification`: approved by a person\n\nMerge it now?",
             "Merge now", "Later")),
        ("the check alone, asked as standing before the merge",
         put("Does `human_verification` pass before the merge?", "It works", "It does not")),
        ("a plain merge ask headed as the offer is",
         put("All runs are green. Merge it now?", "Merge now", "Later", header=HEADER)),
        ("an unrelated question", put("Which colour?", "Red", "Blue", header="Colour")),
    ):
        refusal = question_refusal(planted)
        check(f"{label}: admitted", refusal is None, str(refusal))


def _a_run(steps: int) -> str:
    return "\n".join([f"The change: {_ADDRESS}.", "Running at:", "- app: http://localhost:18080", "",
                      *(f"{one}. a step at http://localhost:18080/{one} -- observed: 200"
                        for one in range(1, steps + 1))])


def _hold_the_run(check: Callable[[str, bool, str], None],
                  composed: Callable[[str], tuple[dict[str, object] | None, str]],
                  held: dict[str, object]) -> None:
    import config as reader  # noqa: PLC0415
    import try_it  # noqa: PLC0415

    def offered(facts: str = _FACTS) -> tuple[dict[str, object], str, str]:
        put, before = composed(facts)
        listed = _items((put or {}).get("questions"))
        return put or {}, _text(_block(listed[0]).get("question")) if listed else "", before

    held["facts"] = _a_run(3)
    put, said, before = offered()
    check("a run that fits is in the offer whole, and nothing is owed before it",
          _a_run(3) in said and before == "" and try_it.STEPS_BEFORE not in said, said)
    long = held["facts"] = _a_run(200)
    put, said, before = offered()
    lines = said.split("\n")
    check("⛔ a run longer than the tool shows leaves no line of it in the offer, neither a step nor an "
          "address, and is handed over whole for the message before it",
          bool(said) and not {one for one in _a_run(200).split("\n") if one} & set(lines)
          and "localhost" not in said and before == long, said or before)
    check("⛔ and the offer is no longer than the tool shows",
          0 < try_it.dialog_length(said) <= try_it.DIALOG_CHARS, str(try_it.dialog_length(said)))
    held["pointed"] = f"{try_it.STEPS_BEFORE}\nNot every step was run."
    check("⛔ an offer over a run with a step left out says so",
          "Not every step was run." in offered()[1].split("\n"), said)
    held["pointed"] = try_it.STEPS_BEFORE
    held["facts"] = "x" * (try_it.DIALOG_CHARS - try_it.dialog_length(said)
                            + try_it.dialog_length(try_it.STEPS_BEFORE))
    _, full, owed = offered()
    held["facts"] = f"{held['facts']}x"
    _, over_full, over_owed = offered()
    check("⛔ a run that fills the question to its limit is in it, and one character more is not",
          try_it.dialog_length(full) == try_it.DIALOG_CHARS and owed == ""
          and "xx" not in over_full and over_owed == held["facts"], full)
    check("⛔ the offer says once, alone on its line, that the steps are in the message before it",
          lines.count(try_it.STEPS_BEFORE) == 1 and said.count(try_it.STEPS_BEFORE) == 1, said)
    check("⛔ and that offer is the one the hook and the recorder recognise",
          read_offer(put) is not None and question_refusal(put) is None, said)
    check("⛔ the same offer with that line reworded is refused",
          bool(question_refusal(reworded(put, try_it.STEPS_BEFORE, "The steps are above."))), said)
    crowded = _FACTS + "\n- a decision" * 130
    _, _, why = offered(crowded)
    count = re.search(r"by (\d+) characters", why)
    over = int(count[1]) if count else 0
    fits, _, _ = offered(crowded[:-over] if over else crowded)
    short, _, _ = offered(crowded[:1 - over] if over > 1 else crowded)
    check("facts shortened by exactly the count the refusal gives are composed, and by one less are "
          "not", bool(fits) and not short, why)
    with reader.open_surface() as surface:
        rule = " ".join(surface.read().split())
    check("⛔ § 7 quotes the line the offer carries, and no longer says a run is cut at a line",
          f"`{try_it.STEPS_BEFORE}`" in rule and "run is cut at a line" not in rule,
          try_it.STEPS_BEFORE)
    listing = "What is running:\n" + "\n".join(f"- stack-{one}" for one in range(300))
    from unittest import mock  # noqa: PLC0415

    unset: dict[str, object] = {"configured": False, "facts": listing}
    with mock.patch.object(try_it, "decide", return_value=unset):
        _, said, before = offered()
    check("a long listing under no target is pointed at as what is running, and not as steps",
          try_it.RUNNING_BEFORE in said.split("\n") and "stack-" not in said
          and try_it.STEPS_BEFORE not in said and before == listing, said or before)


def _hold_no_issue(check: Callable[[str, bool, str], None], resolved: reader.Config, repo: str,
                   head: str, body: str, offer: dict[str, object],
                   composed: Callable[[reader.Config, str],
                                      tuple[dict[str, object] | None, str]]) -> None:
    import subprocess  # noqa: PLC0415
    from unittest import mock  # noqa: PLC0415

    import _change_issue as change_issue  # noqa: PLC0415
    import _test_transcripts as shapes  # noqa: PLC0415
    import named_work  # noqa: PLC0415
    import proof  # noqa: PLC0415
    from _item_names import NO_ISSUE  # noqa: PLC0415

    on_main: dict[str, object] = {"ref": "main"}
    held: dict[str, object] = {"body": body, "head": on_main}

    def names_nothing(_repo: str, _body: str, _branch: str,
                      _key: str | None) -> list[change_issue.Naming]:
        return []

    def hooked(tool_input: dict[str, object]) -> dict[str, object]:
        return named_work.answer(
            {"tool_name": "AskUserQuestion", "cwd": "/nowhere", "tool_input": tool_input}, key="KEY",
            configured=True, host=lambda _args, _seconds: (0, json.dumps(held)))

    def without_item(facts: str, said: str = body) -> str:
        try:
            compose(resolved, _CHANGE, head, [], repo, said, facts,
                    host=planted_hosts._a_host(head=head), no_item=True)  # noqa: SLF001
        except OfferError as error:
            return str(error)
        return ""

    check("the question hook answers nothing for that offer as printed", hooked(offer) == {},
          str(hooked(offer)))
    plain = hooked(shapes.question("Merge now", "Later", text=f"{_NO_ISSUE_FACTS}\n\nMerge it?"))
    check("nor for a plain merge ask over the same facts", plain == {}, str(plain))
    why = without_item(f"{_TITLED}.")
    check("facts naming no item and without the words are refused, both repairs shown",
          'for #<m> "The item\'s title"`' in why and f'"Its title", {NO_ISSUE}`' in why, why)
    why = without_item(f"Merge PR {_ADDRESS}, {NO_ISSUE}.")
    check("an untitled change with the words is refused for its title",
          "number alone: #7" in why and "for #<m>" not in why, why)
    why = without_item(f'No issue is behind this change: {_TITLED}, after #5 "An item".')
    check("the words before the change is named are refused, saying where they go",
          "before it names any change" in why, why)
    closing = body.replace("# A change\n", "# A change\n\nCloses #12\n", 1)
    why = without_item(_NO_ISSUE_FACTS, closing)
    check("the words over a body with a closing reference are refused, naming it",
          "`Closes #12`" in why and "The facts file says that no issue is behind #7" in why, why)
    with mock.patch.object(change_issue, "named_in", names_nothing):
        check("and composed with the reading of the change planted away",
              without_item(_NO_ISSUE_FACTS, closing) == "", "refused")
    was = subprocess.run(["git", "-C", repo, "symbolic-ref", "--short", "HEAD"], check=True,
                         capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "-C", repo, "checkout", "-q", "-b", "feature/12-x"], check=True)
    why = without_item(_NO_ISSUE_FACTS)
    subprocess.run(["git", "-C", repo, "checkout", "-q", was], check=True)
    check("and so are the words on a branch cut for an item", "`feature/12-x`" in why, why)
    _, why = composed(resolved, _NO_ISSUE_FACTS)
    check("and the words beside a stated item", "`--item 7` was given" in why, why)
    check("the `Evidence` section says it in the same words",
          proof.NO_ISSUE.lower().startswith(NO_ISSUE), proof.NO_ISSUE)


def _hold_the_choices(check: Callable[[str, bool, str], None], resolved: reader.Config, repo: str,
                      head: str) -> None:
    import _choices_suite as taken  # noqa: PLC0415
    import choices  # noqa: PLC0415
    import qa  # noqa: PLC0415

    path = choices.path_of(resolved, repo, "7")
    named = f"{_FACTS}\n- {taken.a_choice()['choice']}"

    def offered(facts: str) -> str:
        body = qa.write_into("# A change\n", qa.sections(*qa.proven_at(resolved, ["7"], repo, False)))
        try:
            compose(resolved, _CHANGE, head, ["7"], repo, body, facts, None,
                    host=planted_hosts._a_host(comments=None, head=head, code=0))  # noqa: SLF001
        except OfferError as error:
            return str(error)
        return "offered"

    choices.take(path, "7", taken.a_choice())
    choices.read_as(path, "d1", choices.HOLDS, head)
    check("⛔ no offer is composed over facts that leave a listed choice out",
          "leaves out" in offered(_FACTS), offered(_FACTS))
    check("and one is over facts that name it", offered(named) == "offered", offered(named))
    choices.read_as(path, "d1", choices.FAILS, head, "subject", "it renames a command")
    said = offered(f"{named}. {choices.DECIDE}")
    check("⛔ nor while a choice the review read as the person's waits for them",
          "question of its own" in said and "renames a command" in said, said)
    os.remove(path)


def _hold_the_composing(check: Callable[[str, bool, str], None]) -> None:
    import _product_documents_suite  # noqa: PLC0415
    import config as reader  # noqa: PLC0415
    import _planted_ledgers as plants  # noqa: PLC0415
    import ledger  # noqa: PLC0415
    import qa  # noqa: PLC0415
    import try_it  # noqa: PLC0415

    from unittest import mock  # noqa: PLC0415

    with tempfile.TemporaryDirectory() as made:
        where = os.path.realpath(made)
        repo = plants._scratch_repository(where)  # noqa: SLF001
        project = plants._scratch_project(where, repo, os.path.join(where, "store"))  # noqa: SLF001
        stated = Path(project) / ".claude" / "mjolnir.yaml"
        text = stated.read_text(encoding="utf-8")

        def with_done(*checks: str) -> reader.Config:
            listed = "".join(f'  - {{ check: {name}, answered_by: {who}, stop: "x" }}\n'
                             for name, who in (*((one, "human") for one in checks),
                                               ("merged", "procedure")))
            stated.write_text(re.sub(r"(?ms)^done:.*?(?=^\S)", f"done:\n{listed}", text, count=1),
                              encoding="utf-8")
            return reader.load(project)

        head = ledger.head(repo)
        section = qa.section(*qa.proven_at(reader.load(project), ["7"], repo, False))
        body = qa.write_into("# A change\n", qa.sections(
            *qa.proven_at(reader.load(project), ["7"], repo, False)))

        def composed(resolved: reader.Config, facts: str = _FACTS, at: str = head,
                     comments: list[str] | None = None, on_host: str = head,
                     code: int = 0, run: object = None) -> tuple[dict[str, object] | None, str]:
            host = planted_hosts._a_host(comments=comments, head=on_host, code=code)  # noqa: SLF001
            try:
                return compose(resolved, _CHANGE, at, ["7"], repo, body, facts, run, host=host)
            except (OfferError, qa.Unreadable) as error:
                return None, f"{type(error).__name__}: {error}"

        resolved = with_done(CHECK)
        put, why = composed(resolved)
        check("⛔ no offer is composed where nobody read the documents that describe the product",
              put is None and "§ 62" in why, why)
        for shape, fragment in ((None, "no review"), ("open", "left open")):
            _product_documents_suite.plant(resolved, repo, "7", review=shape)
            put, why = composed(resolved)
            check(f"⛔ nor where the reading of them has {fragment}", put is None and fragment in why, why)
        _product_documents_suite.plant(resolved, repo, "7")
        put, why = composed(resolved)
        said = _text(_block(_items((put or {}).get("questions"))[0]).get("question")) if put else ""
        check("the offer carries the change's address, the evidence summary, what runs and the ask",
              _ADDRESS in said and section.splitlines()[0] in said
              and "No target is configured" in said and said.endswith(THE_ASK), why or said)
        words = "The bundle holds. Evidence held from an earlier commit: c1 from `aaaaaaaaaaaa`."

        def held_ask(*_given: object, **_named: object) -> reader.Block:
            return {"put": True, "offer": True, "summary": words, "choices": []}

        with mock.patch.object(qa, "asked", held_ask):
            held_put, held_why = composed(resolved)
        held_said = _text(_block(_items((held_put or {}).get("questions"))[0]).get("question")) \
            if held_put else ""
        check("and it names what is held from an earlier commit in the ask's own words",
              words in held_said, held_why or held_said)
        check("and what it prints is what the hook and the recorder recognise",
              put is not None and read_offer(put) == Offer(_CHANGE, head, _digest(
                  _CHANGE, head, said.split("\n\nChange: ")[0])), why)
        _hold_the_choices(check, resolved, repo, head)
        answered = merge_record.record_body(CHECK, "it works", "a-person", "x", head, merge_record.APPROVED)
        declined = merge_record.record_body(CHECK, "it fails", "a-person", "x", head, "declined")
        for label, attempt, fragment in (
            ("a head that is not the change's", composed(resolved, on_host=_LATER_HEAD),
             "withdrawn"),
            ("evidence at another commit", composed(resolved, at=_LATER_HEAD, on_host=_LATER_HEAD),
             "withdrawn"),
            ("a check already answered at the head", composed(resolved, comments=[answered]),
             "plain merge ask"),
            ("a check a person declined at the head", composed(resolved, comments=[declined]),
             "withdrawn"),
            ("a project stating no such check", composed(with_done()), "plain merge ask"),
            ("⛔ another person check still unanswered",
             composed(with_done(CHECK, "checklist_ticked")), "checklist_ticked"),
            ("⛔ facts leaving the run no room in the question the tool shows",
             composed(with_done(CHECK), _FACTS + "\n- a decision" * 130), "shorten the facts"),
            ("facts naming no address", composed(with_done(CHECK), "Merge it."), "no address"),
            ("facts whose one address is another page's",
             composed(with_done(CHECK), "See https://a-host/another/page/7 for it."), "no address"),
            ("facts naming work by number alone",
             composed(with_done(CHECK), f"Merge {_ADDRESS}, for #5."), "number alone"),
            ("a host that does not answer", composed(with_done(CHECK), code=1), "Unreadable"),
        ):
            check(f"{label}: no offer is composed, saying why",
                  attempt[0] is None and fragment in attempt[1], f"{attempt}")

        none_behind = qa.write_into("# A change\n", qa.sections(
            *qa.proven_at(reader.load(project), [], repo, True)))
        put, _before = compose(with_done(CHECK), _CHANGE, head, [], repo, none_behind,
                               _NO_ISSUE_FACTS, host=planted_hosts._a_host(head=head),  # noqa: SLF001
                               no_item=True)
        check("a change with no item behind it is offered over the section that says so",
              read_offer(put) is not None, str(put))
        _hold_no_issue(check, with_done(CHECK), repo, head, none_behind, put, composed)
        body_file, facts_file = Path(where) / "body.md", Path(where) / "facts.md"
        body_file.write_text(none_behind, encoding="utf-8")
        facts_file.write_text(_NO_ISSUE_FACTS, encoding="utf-8")
        handed: list[tuple[list[str], bool]] = []

        def noting(_resolved: reader.Config, _change: str, _head: str, items: list[str], _root: str,
                   _body: str, _facts: str, _run: object = None, *,
                   no_item: bool = False) -> tuple[dict[str, object], str]:
            handed.append((items, no_item))
            return {}, ""

        with (mock.patch.object(merge_offer, "compose", noting),
              contextlib.redirect_stdout(io.StringIO())):
            main(["--skills-root", project, "compose", "--change", _CHANGE, "--head", head,
                  "--no-item", "--root", repo, "--body", str(body_file), "--facts",
                  str(facts_file)])
        check("and `compose --no-item` hands that over, with no item named",
              handed == [([], True)], str(handed))

        ran: dict[str, object] = {"head": head}
        named: dict[str, object] = {"configured": True}
        held: dict[str, object] = {"facts": "1. health: a command -- expected 200; observed: 200",
                                   "pointed": try_it.STEPS_BEFORE}
        with (mock.patch.object(try_it, "decide", return_value=named),
              mock.patch.object(try_it, "check", return_value=held)):
            resolved = with_done(CHECK)
            put, why = composed(resolved, run=ran)
            said = json.dumps(put)
            check("where a target is named the offer carries what the run observed and its steps",
                  "observed: 200" in said and "a command" in said, why)
            _hold_the_run(check, lambda facts: composed(resolved, facts, run=ran), held)
            host = planted_hosts._a_host(head=head)  # noqa: SLF001
            over_a_host = functools.partial(compose, host=host)
            body_file.write_text(body, encoding="utf-8")
            facts_file.write_text(_FACTS, encoding="utf-8")
            run_file = Path(where) / "run.json"
            run_file.write_text(json.dumps(ran), encoding="utf-8")
            for label, steps, owed in (("a run that fits prints no `before`", 2, False),
                                       ("a run that does not prints it whole", 200, True)):
                held["facts"] = _a_run(steps)
                out = io.StringIO()
                with (mock.patch.object(merge_offer, "compose", over_a_host),
                      contextlib.redirect_stdout(out)):
                    main(["--skills-root", project, "compose", "--change", _CHANGE, "--head", head,
                          "--item", "7", "--root", repo, "--body", str(body_file), "--facts",
                          str(facts_file), "--run", str(run_file)])
                loaded: object = json.loads(out.getvalue())
                printed = _block(loaded)
                check(label, printed.get("put") is True and ("before" in printed) is owed
                      and printed.get("before", held["facts"]) == held["facts"], out.getvalue())
            for label, attempt, fragment in (
                ("⛔ a target and no run record", composed(resolved), "--run"),
                ("a run at another head", composed(resolved, run={"head": _LATER_HEAD}),
                 "the run record is of"),
            ):
                check(f"{label}: no offer is composed, saying why",
                      attempt[0] is None and fragment in attempt[1], f"{attempt}")


def self_test() -> int:
    failures = 0

    def check(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail[:600]}"))
        failures += 0 if ok else 1

    _hold_the_answer(check)
    _hold_the_readings(check)
    _hold_the_composing(check)
    print(f"{'FAILED' if failures else 'passed'}: {failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
