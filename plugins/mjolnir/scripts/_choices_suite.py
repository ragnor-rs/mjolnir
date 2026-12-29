from __future__ import annotations

import contextlib
import copy
import functools
import io
import json
import os
import sys
import tempfile
from collections.abc import Callable, Sequence
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import choices  # noqa: E402
from _research_store import CHOICES, FILES, ResearchError  # noqa: E402

Check = Callable[[str, bool, str], None]
HEAD, LATER = "a" * 40, "b" * 40


def a_choice(**over: object) -> dict[str, object]:
    given: dict[str, object] = {
        "choice": "How long a kept reading stays fresh", "taken": "Sixty minutes",
        "why": "a working pass is shorter", "at": choices.DESIGN,
        "others": [{"option": "A day", "cost": "an old reading is trusted"}],
        "lines": {
            "subject": {name: "nothing" for name in choices.SUBJECTS},
            "undecided": {"read": ["the acceptance check", "ruling 12"], "against": "nothing"},
            "small": {"changes": ["src/fresh.py"], "rest": "stands"},
            "complete": {"back": "one edit of src/fresh.py", "left": "nothing"}}}
    return {**given, **over}


def with_line(line: str, field: str | None, value: object, **over: object) -> dict[str, object]:
    given = copy.deepcopy(a_choice(**over))
    lines = choices._block(given["lines"])
    lines[line] = value if field is None else {**choices._block(lines[line]), field: value}
    return {**given, "lines": lines}


def refusal(call: Callable[[], object]) -> str:
    try:
        return f"held: {call()}"
    except (choices.ChoiceError, ResearchError) as error:
        return f"refused: {error}"


def _the_record(check: Check) -> None:
    with tempfile.TemporaryDirectory() as where:
        path = os.path.join(where, "item", FILES[CHOICES])
        check("a choice whose four lines hold is kept and nobody is asked",
              choices.take(path, "7", a_choice())["kept"] == "d1", "")
        os.remove(path)
        planted: list[tuple[str, dict[str, object], str]] = [
            *((f"the line `{line}` empty", with_line(line, None, {}), f"lines.{line}")
              for line in choices.LINES),
            *((f"`{line}.{name}` empty", with_line(line, name, [] if (line, name) in choices.LISTED
                                                   else " "), f"lines.{line}.{name}")
              for line in choices.LINES for name in choices.FIELDS[line]),
            ("no other option", a_choice(others=[]), "others"),
            ("another option with no cost", a_choice(others=[{"option": "A day"}]), "others[0].cost"),
            ("no reason", a_choice(why=""), "why"),
            ("a bare yes for the option taken", a_choice(taken="Yes"), "names no option"),
            ("no option taken", a_choice(taken=""), "taken"),
            ("the option taken listed among the others", a_choice(taken="a day"), "also listed"),
            ("a field outside the form", a_choice(risk="low"), "risk"),
            ("a choice over one line", a_choice(choice="x" * 101), "one line"),
            ("a moment outside the two", a_choice(at="later"), "`at`"),
        ]
        for name, given, fragment in planted:
            said = refusal(functools.partial(choices.take, path, "7", given))
            check(f"⛔ a record with {name} is refused, naming it, and nothing is kept",
                  said.startswith("refused") and fragment in said and not os.path.exists(path), said)

        persons: list[tuple[str, dict[str, object], str]] = [
            *((f"about {name.replace('_', ' ')}", with_line("subject", name, "a price changes"),
               name.replace("_", " ")) for name in choices.SUBJECTS),
            ("whose other option rewrites the rest of the plan",
             with_line("small", "rest", "steps 2 to 9 are written again"), "not small"),
            ("a ruling speaks against", with_line("undecided", "against", "ruling 12"),
             "already decides"),
            ("the acceptance check speaks against",
             with_line("undecided", "against", "criterion c2"), "criterion c2"),
            ("whose undoing leaves something behind",
             with_line("complete", "left", "a published name"), "not complete"),
            ("with a line the role cannot answer", with_line("small", "rest", "unknown"), "unknown"),
        ]
        for name, given, fragment in persons:
            answer = choices.take(path, "7", given)
            check(f"⛔ a choice {name} is the person's: asked, not kept, and the line is named",
                  answer["kept"] is None and answer["route"] == choices.ASK
                  and fragment in json.dumps(answer["failed"]) and not os.path.exists(path),
                  str(answer))
        answer = choices.take(path, "7", a_choice(), rejected=["sixty  MINUTES."])
        check("⛔ and so is one whose option the person rejected before",
              answer["kept"] is None and "rejected" in str(answer["failed"]), str(answer))
        late = choices.take(path, "7", with_line("subject", "behaviour", "a flag is renamed",
                                                 at=choices.EDIT))
        check("⛔ one met after the first edit is carried to the merge question, no side picked",
              late["route"] == choices.CARRY and "pick no side" in str(late["says"])
              and not os.path.exists(path), str(late))

        choices.take(path, "7", a_choice())
        choices.take(path, "7", with_line("subject", "behaviour", "it changes",
                                          choice="Which flag starts it"))
        choices.take(path, "7", a_choice(choice="Where the helper is kept", at=choices.EDIT))
        record = choices.load(path)
        check("of two choices, the one that changes behaviour is not on the list",
              [one["id"] for one in choices.standing(record)] == ["d1", "d2"], str(record))
        again = choices.take(path, "7", a_choice(why="another reason"))
        check("a choice taken again replaces its own entry",
              again["kept"] == "d1" and again["replaced"] is True
              and len(choices.standing(choices.load(path))) == 2, str(again))
        moved = choices.take(path, "7", with_line("small", "rest", "written again"))
        check("⛔ a kept choice that fails when read again leaves the list",
              moved["withdrawn"] == "d1"
              and [one["id"] for one in choices.standing(choices.load(path))] == ["d2"], str(moved))
        signed = os.path.join(where, "signed.json")
        choices.take(signed, "7", a_choice(taken="1", others=[{"option": "-1", "cost": "x"}]))
        check("⛔ options that differ in a sign alone are two options",
              choices.answer(signed, "d1", "-1", "minus one", "a-person", HEAD)["stands"] is False, "")
        check("a dropped id is never given again",
              choices.take(path, "7", a_choice())["kept"] == "d3", "")
        check("⛔ a choice is dropped only with a reason",
              "with a reason" in refusal(lambda: choices.drop(path, "d3", " ")), "")
        choices.drop(path, "d3", "the step went")
        check("and is kept under what was dropped",
              [one["id"] for one in choices._dropped(choices.load(path))] == ["d1", "d3"], "")
        with open(path, "w", encoding="utf-8") as out:
            out.write("not a record")
        try:
            choices.load(path)
            said = "it was read"
        except choices.Unreadable as error:
            said = str(error)
        check("⛔ a record that cannot be read is named, never an empty list",
              "could not be read" in said, said)


def _what_is_shown(check: Check) -> None:
    import proof  # noqa: PLC0415
    import qa  # noqa: PLC0415

    with tempfile.TemporaryDirectory() as where:
        path = os.path.join(where, FILES[CHOICES])
        choices.take(path, "7", a_choice())
        choices.take(path, "7", a_choice(choice="Where the helper is kept", taken="In the module",
                                         others=[{"option": "In its own file", "cost": "a file"}],
                                         at=choices.EDIT))

        def entries() -> list[dict[str, object]]:
            return choices.standing(choices.load(path))

        shown = choices.rendered(entries())
        wanted = ("Sixty minutes", "a working pass is shorter", "A day", "an old reading is trusted",
                  "ruling 12", "src/fresh.py", "one edit of src/fresh.py", "In its own file", "spending")
        check("the section holds each option taken, its reason, the others with their cost, the "
              "four answers and what undoing takes",
              all(one in shown for one in wanted), shown)
        check("and says so where nothing was chosen this way",
              choices.rendered([]) == choices.NONE_TAKEN, "")

        def proven() -> proof.Proof:
            return proof.Proof(HEAD, choices=tuple(entries()))

        def body_now() -> str:
            return qa.write_into("## Summary\n\nx\n\n## Open items\n\nNone.\n",
                                 qa.sections([], proven()))

        names = "How long a kept reading stays fresh; Where the helper is kept"

        def ask(facts: str | None = names, head: str = HEAD, body: str | None = None,
                mode: str | None = None, question: bool = True) -> tuple[bool, str]:
            verdict = qa.ask([], proven(), body or body_now(), head, head, True, facts=facts,
                             mode=mode, question=question)
            return verdict["put"] is True, str(verdict["withdrawn"])

        body = body_now()
        lines = body.splitlines()
        at = next(place for place, line in enumerate(lines) if line.startswith("- **d2"))
        short = "\n".join([*lines[:at], *lines[lines.index("## Open items") - 1:]])
        rendered = qa.sections([], proven())
        check("a body holding the section as rendered is let through",
              qa.apart(body, rendered) == "", qa.apart(body, rendered))
        check("⛔ a body with one choice removed is refused, naming it",
              "d2: Where the helper is kept" in qa.apart(short, rendered), qa.apart(short, rendered))
        check("⛔ and so is one with a changed line",
              qa.apart(body.replace("Sixty", "Ninety"), rendered) != "", "")
        check("⛔ and one without the section",
              f"no `{choices.SECTION}`" in qa.apart(qa.into("x\n", rendered[qa.SECTION]), rendered), "")

        put, why = ask()
        check("⛔ the merge question is withdrawn where the review read no choice at this commit",
              not put and "has not read" in why, why)
        for ident in ("d1", "d2"):
            choices.read_as(path, ident, choices.HOLDS, HEAD)
        put, why = ask()
        check("read and named, the question is put, the one met after the first edit shown as taken",
              put and "In the module" in str(choices.lines(entries())[1]["line"]), why)
        put, why = ask(facts="How long a kept reading stays fresh")
        check("⛔ a question that leaves one out is withdrawn, naming it",
              not put and "leaves out" in why and "d2" in why, why)
        check("⛔ and so is one whose text was not given", not ask(facts=None)[0], "")
        for mode in ("auto_when_proven", "person_on_host"):
            check(f"under `{mode}` no text is owed for a choice that holds",
                  ask(facts=None, mode=mode)[0], ask(facts=None, mode=mode)[1])
        check("no text is owed where the merge was approved in advance and no question is put",
              ask(facts=None, question=False)[0], ask(facts=None, question=False)[1])
        check("⛔ and a choice the review has not read at this commit still holds that merge",
              "has not read" in ask(facts=None, head=LATER, question=False)[1], "")
        check("⛔ a reading taken at an earlier commit holds nothing",
              not ask(head=LATER)[0] and "has not read" in ask(head=LATER)[1], "")

        check("⛔ a failing reading names the line and why",
              "names the line" in refusal(lambda: choices.read_as(path, "d1", choices.FAILS, HEAD)), "")
        choices.read_as(path, "d1", choices.FAILS, HEAD, "subject", "it renames a command")
        put, why = ask(facts=names.replace(";", ". Yours to decide: it renames a command."))
        first = choices.lines(entries())[0]
        check("⛔ one that renames a command is the person's in the section and in the question",
              put and first["decide"] is True and "Yours to decide" in str(first["line"])
              and "yours to decide" in choices.rendered(entries()), f"{first} {why}")

        check("⛔ a question that shows it as taken is withdrawn",
              not ask()[0] and "as taken" in ask()[1], ask()[1])
        for name, call in (
            ("drops", lambda: choices.drop(path, "d1", "not needed")),
            ("replaces", lambda: choices.take(path, "7", a_choice())),
        ):
            check(f"⛔ and no role {name} it", f"no role {name} it" in refusal(call), refusal(call))
        put, why = ask(facts=None, mode="person_on_host")
        check("⛔ where the person merges on the host it holds the change until it is answered",
              not put and "on its own" in why, why)
        said = choices.answer(path, "d1", "A day", "make it a day", "a-person", HEAD)
        put, why = ask()
        check("⛔ an answer that picks another option withdraws the question and sends the work back",
              said["stands"] is False and "done again" in str(said["says"]) and not put
              and "A day" in why, f"{said} {why}")
        put, why = ask(head=LATER)
        check("⛔ at a new commit the review reads it again before the question is put",
              not put and "has not read" in why, why)
        choices.read_as(path, "d2", choices.HOLDS, LATER)
        choices.read_as(path, "d1", choices.FAILS, LATER, why="it still says sixty")
        put, why = ask(head=LATER)
        check("⛔ and stays withdrawn where the review finds the work was not done that way",
              not put and "still says sixty" in why, why)
        choices.read_as(path, "d1", choices.HOLDS, LATER)
        check("and then it is put, the section naming what the person chose",
              ask(head=LATER)[0] and "chose another option: A day" in choices.rendered(entries()), "")
        for name, call in (
            ("replaced", lambda: choices.take(path, "7", a_choice())),
            ("dropped", lambda: choices.drop(path, "d1", "x")),
        ):
            check(f"⛔ a choice the person answered is never {name} by a role",
                  "the person has answered" in refusal(call), "")
        kept = choices.answer(path, "d2", "in the module", "fine", "a-person", HEAD)
        check("an answer picking the option taken lets it stand", kept["stands"] is True, str(kept))


def _where_answers_are_kept(check: Check) -> None:
    import _planted_ledgers as plants  # noqa: PLC0415
    import _ports as ports  # noqa: PLC0415
    import _research_store as research_store  # noqa: PLC0415
    import approach  # noqa: PLC0415
    import config as reader  # noqa: PLC0415
    import ledger  # noqa: PLC0415
    import qa  # noqa: PLC0415
    import research  # noqa: PLC0415

    with tempfile.TemporaryDirectory() as made:
        where = os.path.realpath(made)
        repo = plants._scratch_repository(where)  # noqa: SLF001
        project = plants._scratch_project(where, repo, os.path.join(where, "store"))  # noqa: SLF001
        resolved = reader.load(project)
        path = choices.path_of(resolved, repo, "7")
        directory = os.path.dirname(path)

        def run(call: Callable[[list[str]], int], *argv: str) -> tuple[int, str]:
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                code = call(["--skills-root", project, *argv, "--item", "7", "--root", repo])
            return code, out.getvalue()

        def handed(given: dict[str, object]) -> str:
            file = os.path.join(where, "given.json")
            with open(file, "w", encoding="utf-8") as out:
                json.dump(given, out)
            return file

        code, said = run(research.main, "choice", "--file",
                         handed(with_line("subject", "release", "a tag moves")))
        check("`choice` exits 3 on one that is the person's", code == 3 and '"route": "ask"' in said,
              said)
        code, said = run(research.main, "choice", "--file", handed(a_choice(why="")))
        check("⛔ and 1 on one that leaves a part out", code == 1 and "why" in said, said)
        code, said = run(research.main, "choice", "--file", handed(a_choice()))
        check("and 0 on one it keeps", code == 0 and '"kept": "d1"' in said, said)
        code, said = run(research.main, "choices")
        check("`choices` lists it", code == 0 and "Sixty minutes" in said, said)

        step = "Files: a.txt. Check: true"
        with open(os.path.join(directory, research_store.FILES["plan"]), "w", encoding="utf-8") as out:
            out.write("{}")
        with open(os.path.join(directory, research_store.FILES["research"]), "w",
                  encoding="utf-8") as out:
            out.write("read")

        def a_plan(*_args: object) -> dict[str, object]:
            return {}

        def asks(*_args: object) -> dict[str, object]:
            return {"runs": True}

        with mock.patch.object(research, "_plan_at", a_plan):
            said = refusal(lambda: research.write(directory, repo, "7", "implementation",
                                                  f"1. edit a.txt. {step}"))
            check("⛔ a plan that leaves out a choice taken at the design is refused",
                  "names no d1" in said, said)
            said = refusal(lambda: research.write(directory, repo, "7", "implementation",
                                                  f"1. edit a.txt, by d1. {step}"))
            check("and one that names it is kept", said.startswith("held"), said)

        asking = reader.load(project)
        asking.data["approach_ask"] = {"asked": "before_first_edit"}
        check("with the approval of the plan turned on, the question about the plan is still put",
              approach.decide(asking)["runs"] is True, str(approach.decide(asking)))
        tracker = approach._FakeTracker()  # noqa: SLF001
        plan = f"1. edit a.txt, by d1. {step}"
        check("⛔ a choice kept is no go on the plan",
              approach.read(tracker, "7", plan)["writes"] is False, "")
        approach.record(tracker, "7", approach.APPROVED, "go ahead", "a-person", kept=plan)
        check("the go given on the plan as it stands is",
              approach.read(tracker, "7", plan)["writes"] is True, "")
        check("⛔ and it does not cover the plan with another choice written into it",
              approach.read(tracker, "7", f"{plan}\n2. edit b.txt, by d2. {step}")["writes"] is False,
              "")

        class Tracker:
            def invoke(self, *_args: object) -> object:
                raise AssertionError("the answer reached the tracker")

        places: list[tuple[str, Callable[[list[str]], int], list[str]]] = [
            ("the settled answers", qa.main,
             ["settle", "--record", "the reply", "--by", "a-person", "--answer"]),
            ("the go on the plan", approach.main,
             ["record", "--answer", "approved", "--by", "a-person", "--given"]),
            ("the answer after a deeper round", research.main, ["answer", "--option"]),
            ("the answer about a changed test plan", research.main,
             ["answer-change", "--change", "x", "--as", "approved", "--by", "a-person", "--given"]),
            ("the answer about a correction", research.main,
             ["answer-correction", "--id", "c1", "--as", "proposed", "--by", "a-person", "--given"]),
        ]
        ledger.init(ledger.path_for(resolved, repo, "7"), "7", ["a line"])
        with mock.patch.object(approach, "decide", asks), \
                mock.patch.object(ports, "load", return_value=Tracker()):
            for name, call, argv in places:
                texts = ["sixty minutes.", "d1"]
                if argv[-1] != "--given":
                    texts.append("It stays fresh for sixty minutes")
                for words in texts:
                    code, said = run(call, *argv, words)
                    check(f"⛔ {words!r}, which a role took, is refused by {name}",
                          code == 1 and "never recorded as the person's answer" in said, said)
            code, said = run(qa.main, "settle", "--record", "the reply", "--by", "a-person",
                             "--answer", "keep it for one shift")
            check("any other answer is recorded", code == 0, said)
            code, said = run(research.main, "answer-choice", "--id", "d1", "--option",
                             "Sixty minutes", "--given", "yes", "--by", "the session")
            check("⛔ an answer given by the route is no answer",
                  code == 1 and "names the route" in said, said)
            code, said = run(research.main, "answer-choice", "--id", "d1", "--option",
                             "Sixty minutes", "--given", "yes, an hour", "--by", "a-person")
            check("`answer-choice` keeps the person's words", code == 0, said)
            code, said = run(qa.main, "settle", "--record", "the reply", "--by", "a-person",
                             "--answer", "Sixty minutes")
            check("and once the person answered the choice, its option may be recorded too",
                  code == 0, said)


def _what_holds_the_landing(check: Check) -> None:
    import land  # noqa: PLC0415

    args, landing = land.read(["--change", "o/r#7", "--method", "squash", "--item", "12"])
    with tempfile.TemporaryDirectory() as where:
        path = os.path.join(where, FILES[CHOICES])
        choices.take(path, "12", a_choice())

        def attempt(at: str = HERE) -> tuple[bool, int, str]:
            asked: list[str] = []

            def run(argv: Sequence[str], _timeout: int) -> tuple[int, str]:
                asked.append(argv[2])
                return 0, '{"state": "MERGED", "mergedAt": "x", "mergeCommit": null}'

            with mock.patch.object(choices, "path_of", return_value=path), \
                    mock.patch.object(os, "getcwd", return_value=at):
                report = land.land(args, landing, run)
            return report["exit"] == land.LANDED, len(asked), str(report.get("refused"))

        check("a choice a role took, that nobody questions, holds no landing", attempt()[0], "")
        choices.read_as(path, "d1", choices.FAILS, HEAD, "subject", "it renames a command")
        landed, asked, why = attempt()
        check("⛔ one the review read as the person's holds it, and the host is asked nothing",
              not landed and asked == 0 and "to decide" in why, why)
        check("and a directory of no project has no record to hold it", attempt(where)[0], "")
        choices.answer(path, "d1", "A day", "make it a day", "a-person", HEAD)
        choices.read_as(path, "d1", choices.HOLDS, HEAD)
        landed, asked, why = attempt()
        check("⛔ and so does another option the person chose, until the work was done that way",
              not landed and asked == 0 and "A day" in why, why)
        choices.read_as(path, "d1", choices.HOLDS, LATER)
        check("which the review says of a later commit", attempt()[0], "")
        with open(path, "w", encoding="utf-8") as out:
            out.write("not a record")
        landed, asked, why = attempt()
        check("⛔ a record that cannot be read holds it too",
              not landed and asked == 0 and "could not be read" in why, why)


def cases(check: Check) -> None:
    print("the choices a role takes without asking")
    _the_record(check)
    _what_is_shown(check)
    _where_answers_are_kept(check)
    _what_holds_the_landing(check)


def self_test() -> int:
    failures = 0

    def check(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        failures += not ok

    cases(check)
    print(f"{'FAILED' if failures else 'passed'}: {failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
