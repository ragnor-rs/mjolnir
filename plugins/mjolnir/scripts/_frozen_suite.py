from __future__ import annotations

import contextlib
import io
import json
import os
import re
import tempfile
from functools import partial
from typing import Callable
from unittest import mock

import _git_refs as git_refs
import config as reader
import corrections
import frozen
import _record_store as record_store
import named_work
import research
import test_plan
import _planted_ledgers as plants
import try_it
from _test_plan_suite import (FIRST, ITEM, SECOND, Check, _first, _git, _implementation_plan,
                              _plan, _put, _scenario, _second)
from adapters import _policy, jira

PERSON = "A. Person"
SCENARIO = "e2e/test_new.py"
OTHER = "e2e/test_other.py"
WRITTEN = "def test_new():\n    open_page()\n    assert title() == 'Home'\n"
WEAKER = "def test_new():\n    open_page()\n    assert title()\n"
REPAIRED = "def test_new():\n    open_page(wait=True)\n    assert title() == 'Home'\n"
UNIT: reader.Block = {"checks": "a half is rounded down", "critical": "it moves money"}
SOFTER: reader.Block = {"checks": "a half is rounded somehow", "critical": "it moves money"}
MORE: reader.Block = {"checks": "a negative half is rounded down", "critical": "it moves money"}
WHY = "no page shows the amount"
NAMING: reader.Block = {"checks": "`src/app/core.py` rounds a half down", "critical": "it moves money"}
BARRED = ["source_code", "file_paths"]
KINDS = re.compile(r"^ {4}forbid_on_item: \[(?P<kinds>[^\]]*)\]$", re.MULTILINE)
PLANTS = {"source_code": "```\nx = 1\n```", "credentials": "ghp_" + "a" * 36,
          "hosting_details": "https://host.example.com", "file_paths": "src/app/core.py",
          "branch_names": "feature/7-a-name"}
LINE_COMMENT = """<!-- mjolnir:test-change -->
**A change to what was going to be tested was put to a person** (schema § 47 → A kept test plan \
and a written scenario change only on the person's go).

- change: 3e22f6a451ac886f
- answer: approved
- given: "yes, \\"go\\" on"
- by: A. Person
- at: 2026-01-02T03:04:05Z
- about: plan `the amount is right`

What stood:

```
unit test: checks: a half is down
```

What was proposed:

```
unit test: checks: a half is up
```"""
FILE_COMMENT = f"""<!-- mjolnir:test-change -->
**A change to what was going to be tested was put to a person** (schema § 47 → A kept test plan \
and a written scenario change only on the person's go).

- change: abc3929a75b7473a
- answer: approved
- given: "yes, \\"go\\" on"
- by: A. Person
- at: 2026-01-02T03:04:05Z
- about: scenario `e2e/test_new.py`
- digests: {"a" * 64} to {"b" * 64}

What stood:

```
assert 'Home'
```

What was proposed:

```
assert title()
```"""


def _agreed(*units: reader.Block, path: str = SCENARIO, second: str = SECOND) -> reader.Block:
    listed: list[reader.Value] = [*(units or (UNIT,))]
    return _plan(_first(scenarios=[_scenario(path)]),
                 {**_second(units=listed, scenarios=[{**_scenario(OTHER), "does": "pays"}]),
                  "text": second})


def _barring(project: str, kinds: list[str]) -> reader.Config:
    configuration = reader.load(project)
    listed: list[reader.Value] = [*kinds]
    configuration.data["tracker"] = {**reader.as_block(configuration.data.get("tracker")),
                                     "policy": {"forbid_on_item": listed}}
    return configuration


class PolicyTracker(corrections.FakeTracker):
    def __init__(self, configuration: reader.Config) -> None:
        super().__init__("the item")
        self.configuration = configuration

    def invoke(self, operation: str, *args: object) -> corrections._Said:
        if operation == "comment":
            found = _policy.forbidden(str(args[1]), _policy.classes_of(self.configuration),
                                      _policy.prefixes_of(self.configuration))
            if found:
                raise reader.ConfigError("tracker.policy.forbid_on_item", "; ".join(found))
        return super().invoke(operation, *args)


class World:
    configuration: reader.Config | None = None

    def __init__(self, scratch: str, name: str, suite: reader.Block,
                 plan: reader.Block | None = None) -> None:
        where = os.path.join(scratch, name)
        os.makedirs(where)
        self.root = plants._a_repository(where)
        self.directory = os.path.join(where, "kept")
        self.suite = suite
        self.tracker = corrections.FakeTracker("the item")
        kept: dict[str, object] = {
            "format": research.FORMAT, "item": ITEM, "mode": "none", "scripts": research.HERE,
            "skills_root": where, "tree": self.root, "workers": []}
        research.write(self.directory, self.root, ITEM, "plan", json.dumps(kept))
        self.planned = kept
        self.design()
        self.condition(FIRST, SECOND)
        self.tests(plan or _agreed())
        for path, text in ((SCENARIO, WRITTEN), (OTHER, "def test_other():\n    pay()\n")):
            _put(self.root, path, text)

    def design(self) -> None:
        research.write(self.directory, self.root, ITEM, "research", "read app/core.py")
        research.write(self.directory, self.root, ITEM, "implementation", _implementation_plan())

    def condition(self, *texts: str) -> None:
        research.keep_condition(self.directory, self.root, ITEM, "acceptance", [*texts], "none",
                                None, None)

    def tests(self, plan: reader.Block) -> dict[str, object]:
        return research.write(self.directory, self.root, ITEM, "tests", json.dumps(plan),
                              suite=self.suite)

    def record(self) -> None:
        research.record_scenarios(self.directory, self.root, ITEM, "main", self.suite,
                                  self.tracker)

    def put(self, path: str, text: str) -> None:
        _put(self.root, path, text)

    def reading(self) -> frozen.Reading:
        return frozen.reading(self.directory, self.root, ITEM, self.suite,
                              frozen.TreeFiles(self.root), "main", tracker=self.tracker)

    def report(self) -> reader.Block:
        return frozen.report(ITEM, self.reading())

    def waiting(self) -> list[reader.Block]:
        return reader.as_blocks(self.report().get("waiting"))

    def ident(self) -> str:
        return reader.as_text(self.waiting()[0].get("id"))

    def ask(self, why: str = "the rounding moved to the server", ident: str | None = None) \
            -> reader.Block:
        return frozen.ask(self.reading(), ident or self.ident(), why)

    def answer(self, chosen: str, by: str = PERSON, given: str = "yes, go on",
               ident: str | None = None) -> reader.Block:
        return frozen.answer(self.directory, self.root, ITEM, self.reading(), self.suite,
                             self.tracker, ident or self.ident(), chosen, given, by, "main",
                             configuration=self.configuration)

    def repair(self, path: str = SCENARIO, why: str = "the page loads later") -> reader.Block:
        return frozen.repair(self.directory, self.root, ITEM, self.reading(), path, why)


def _refused(call: Callable[[], object], *fragments: str) -> tuple[bool, str]:
    try:
        came = call()
    except (frozen.FrozenError, frozen.Unreadable, research.ResearchError,
            research.Unreadable) as error:
        return all(fragment in str(error) for fragment in fragments), str(error)
    return False, f"not refused: {came!r}"


def _question(asked: reader.Block) -> reader.Block:
    return reader.as_blocks(reader.as_block(asked.get("question")).get("questions"))[0]


def cases(check_that: Check) -> None:
    print("\nWhat stands of the test plan and the scenarios (§ 47):")
    with tempfile.TemporaryDirectory() as scratch:
        project = plants._a_project(scratch, scratch, os.path.join(scratch, "store"),
                                    register_carried=True, e2e_needs="")
        suite = test_plan.suite_of(reader.load(project))
        _the_plan(check_that, scratch, suite)
        _the_files(check_that, scratch, suite)
        _the_question(check_that, scratch, suite)
        _the_answer(check_that, scratch, suite)
        _another_file(check_that, scratch, suite)
        _the_command(check_that, scratch, project)
        _the_policy(check_that, scratch, project, suite)
        _the_same_form(check_that, project)
        _each_kind(check_that, project)
        _a_correction(check_that, scratch, suite)
        _planted(check_that, scratch, suite)
    for operation in ("changed", "ask-change", "answer-change", "repair"):
        command = f"python3 {os.path.join(research.HERE, 'research.py')} {operation} --item {ITEM}"
        check_that(f"⛔ neither a worker nor the planner may run `research.py {operation}`",
                   all(research.refusal(command, research.HERE, agent=who) is not None
                       for who in (research.WORKER, research.PLANNER)))


def _the_plan(check_that: Check, scratch: str, suite: reader.Block) -> None:
    world = World(scratch, "plan", suite)
    world.record()
    check_that("a plan just kept, its scenarios recorded, has nothing waiting",
               world.report().get("holds") is True, repr(world.report()))
    said = world.tests(_agreed(SOFTER))
    waiting = world.waiting()
    shown = frozen.refusal(world.report())
    check_that("⛔ a reworded line waits, and the refusal shows the old line and the new one",
               len(waiting) == 1 and "- unit test: checks: a half is rounded down" in shown
               and "+ unit test: checks: a half is rounded somehow" in shown, shown)
    check_that("and keeping the plan already said so",
               "rounded somehow" in repr(said.get("waiting")), repr(said))
    again = research.read(world.directory, world.root, ITEM)
    check_that("and so does the reading of the documents, which hold all the same",
               "rounded somehow" in repr(again.get("waiting")) and again.get("holds") is True,
               repr(again))
    world.tests(_agreed(UNIT))
    check_that("put back, it waits no longer", not world.waiting())
    world.tests(_plan(_first(scenarios=[_scenario()]), _second(reason="nothing can show it")))
    check_that("⛔ a line removed waits, and is shown",
               "- unit test: checks: a half is rounded down" in frozen.refusal(world.report()))
    world.tests(_agreed(MORE, UNIT))
    check_that("a line added, and the order changed, raise no question", not world.waiting(),
               repr(world.waiting()))
    world.tests(_agreed(UNIT))
    check_that("⛔ and a line added and kept is one that stands from then on",
               "a negative half" in frozen.refusal(world.report()))
    world.tests(_agreed(MORE, UNIT))
    world.put("tests/test_core.py", "def test_value():\n    assert True\n")
    check_that("a unit test edited raises no question", not world.waiting())
    research.write(world.directory, world.root, ITEM, "plan", json.dumps(world.planned))
    world.design()
    world.tests(_agreed(SOFTER))
    check_that("⛔ a new plan does not clear what stands: a line changed across it waits",
               "rounded down" in frozen.refusal(world.report()))

    older = World(scratch, "older", suite)
    os.remove(os.path.join(older.directory, frozen.RECORD))
    older.tests(_agreed(SOFTER))
    check_that("⛔ a plan kept before there was a record stands when it is replaced",
               "rounded down" in frozen.refusal(older.report()))

    reasoned = World(scratch, "reasoned", suite, _plan(
        _first(scenarios=[_scenario()]), _second(reason="nothing can show it")))
    reasoned.tests(_plan(_first(scenarios=[_scenario()]), _second(reason="it is too hard")))
    check_that("⛔ a reason reworded with still no line waits", len(reasoned.waiting()) == 1)
    reasoned.tests(_agreed())
    check_that("and one replaced by lines that show the criterion does not",
               not reasoned.waiting(), repr(reasoned.waiting()))


def _the_files(check_that: Check, scratch: str, suite: reader.Block) -> None:
    world = World(scratch, "files", suite)
    world.record()
    world.put(SCENARIO, WEAKER)
    shown = frozen.refusal(world.report())
    check_that("⛔ a scenario edited after it was recorded waits by its name, with the old step "
               "and the new one", f"the scenario file {SCENARIO}" in shown
               and "-     assert title() == 'Home'" in shown and "+     assert title()" in shown,
               shown)
    ok, detail = _refused(world.record, SCENARIO, "nothing is recorded over it")
    check_that("⛔ and it cannot be recorded again over the change", ok, detail)
    os.remove(os.path.join(world.root, SCENARIO))
    check_that("⛔ one removed waits by its name",
               [one.get("subject") for one in world.waiting()] == [SCENARIO])
    ok, detail = _refused(world.repair, "no repair")
    check_that("⛔ and a removal is no repair", ok, detail)
    world.put(SCENARIO, REPAIRED)
    ok, detail = _refused(lambda: world.repair(why=" "), "nothing is given")
    check_that("⛔ a repair that does not say what it repaired is refused", ok, detail)
    world.repair()
    said = world.report()
    listed = reader.as_blocks(said.get("repairs"))
    check_that("a repair stated for exactly that edit lets it through, listed with what it changed",
               said.get("holds") is True and len(listed) == 1
               and "open_page(wait=True)" in repr(listed[0].get("new"))
               and listed[0].get("why") == "the page loads later", repr(said))
    world.put(SCENARIO, WEAKER)
    check_that("⛔ an edit made after the repair waits again", len(world.waiting()) == 1)
    world.put(SCENARIO, WRITTEN)
    world.put("e2e/test_beyond.py", "def test_beyond():\n    pass\n")
    check_that("a scenario file added beyond the plan raises no question", not world.waiting(),
               repr(world.waiting()))
    had = _git(world.root, "show", "main:e2e/test_whole.py")
    world.put("e2e/test_whole.py", "def test_all():\n    assert True\n")
    check_that("⛔ a scenario the suite already had waits when it is edited, though no plan names "
               "it", [one.get("subject") for one in world.waiting()] == ["e2e/test_whole.py"])
    unpatterned: reader.Block = {**suite, "cases": None, "globs": []}
    world.suite = unpatterned
    said = world.report()
    check_that("where the project states no pattern, the report says they were not compared",
               said.get("holds") is True and "were not compared" in repr(said.get("notes")),
               repr(said))
    world.suite = suite
    world.put("e2e/test_whole.py", had + "\n")
    _git(world.root, "add", "-A")
    _git(world.root, "commit", "-qm", "the scenarios")
    _git(world.root, "checkout", "-q", "main")
    world.put(SCENARIO, WEAKER)
    world.put("e2e/test_whole.py", "def test_all():\n    assert 1\n")
    _git(world.root, "add", "-A")
    _git(world.root, "commit", "-qm", "somebody else's")
    _git(world.root, "checkout", "-q", "feature")
    _git(world.root, "merge", "-q", "--no-edit", "-X", "theirs", "main")
    said = world.report()
    check_that("what the base branch changed is not this branch's change, and a note says so",
               said.get("holds") is True and SCENARIO in repr(said.get("notes")), repr(said))
    commit = _git(world.root, "rev-parse", "HEAD")
    world.put(SCENARIO, WRITTEN + "\n")
    held = frozen.reading(world.directory, world.root, ITEM, suite,
                          frozen.CommitFiles(world.root, commit), "main", commit, world.tracker)
    check_that("a commit is read as it is, whatever the work tree holds since",
               not held.waiting and len(world.waiting()) == 1, repr(held.waiting))

    linked = World(scratch, "linked", suite)
    linked.record()
    os.symlink("test_new.py", os.path.join(linked.root, "e2e", "test_link.py"))
    _git(linked.root, "add", "-A")
    _git(linked.root, "commit", "-qm", "linked")
    check_that("a link is read as what it points at, in the tree and in a commit alike",
               frozen.TreeFiles(linked.root).read("e2e/test_link.py")
               == frozen.CommitFiles(linked.root, "HEAD").read("e2e/test_link.py")
               == WRITTEN.encode())

    existing = World(scratch, "existing", suite,
                     _agreed(path="e2e/test_flow.py"))
    existing.put("e2e/test_flow.py", "def test_sign_in():\n    pass\n")
    ok, detail = _refused(existing.record, "e2e/test_flow.py")
    check_that("⛔ a planned scenario the suite already had is not recorded with an unasked change",
               ok, detail)
    existing.answer(frozen.APPROVED)
    existing.record()
    check_that("and is once the person approved it", not existing.waiting())


def _the_question(check_that: Check, scratch: str, suite: reader.Block) -> None:
    world = World(scratch, "question", suite)
    world.record()
    world.tests(_agreed(SOFTER))
    asked = world.ask()
    question = _question(asked)
    text = reader.as_text(question.get("question"))
    labels = [reader.as_text(one.get("label")) for one in
              reader.as_blocks(question.get("options"))]
    check_that("the question on a plan line carries the old line, the proposed one, the reason and "
               "the three answers, rejecting both last",
               text.index("a half is rounded down") < text.index("a half is rounded somehow")
               and "the rounding moved to the server" in text and len(labels) == 3
               and labels[-1].startswith("None"), text)
    ok, detail = _refused(lambda: world.ask(" "), "no reason is given")
    check_that("⛔ a question with no reason is refused", ok, detail)
    waiting = world.waiting()
    check_that("⛔ a question put and not answered leaves the change waiting", len(waiting) == 1)

    def admitted(tool_input: reader.Value) -> bool:
        payload: dict[str, object] = {"tool_name": named_work.QUESTION_TOOL, "cwd": world.root,
                                      "tool_input": tool_input}
        return not named_work.answer(payload, configured=True)

    check_that("the question passes the check every question to a person passes",
               admitted(asked.get("question")), repr(asked))
    world.tests(_agreed())
    world.put(SCENARIO, WEAKER)
    text = reader.as_text(_question(world.ask("the title is translated")).get("question"))
    check_that("the question on a scenario carries the old step, the proposed one and the reason",
               text.index("assert title() == 'Home'") < text.rindex("assert title()")
               and "the title is translated" in text and SCENARIO in text, text)
    check_that("a change that fits is whole in the question, and no message is owed before it",
               "message" not in world.ask("the title is translated")
               and frozen.TEXTS_BEFORE not in text, text)
    many = "\n".join(f"    step({at})  # see #{at} and item {at}" for at in range(400))
    world.put(SCENARIO, f"def test_new():\n{many}\n")
    asked = world.ask("every step moved")
    text = reader.as_text(_question(asked).get("question"))
    message = reader.as_text(asked.get("message"))
    check_that("⛔ a change too long for the question leaves no line of either text in it, and it says "
               "that both are in the message before it",
               "step(" not in text and "assert title()" not in text
               and text.split("\n").count(frozen.TEXTS_BEFORE) == 1
               and "every step moved" in text and SCENARIO in text
               and try_it.dialog_length(text) <= try_it.DIALOG_CHARS
               and admitted(asked.get("question")), text)
    check_that("⛔ and the message holds both whole, repeating no line of the question",
               all(f"    step({at})  # see" in message for at in range(400))
               and "assert title() == 'Home'" in message
               and not {one for one in text.split("\n") if one} & set(message.split("\n")),
               message[:300])
    long: reader.Block = {**UNIT, "checks": "a half is rounded down " + "and so on " * 200}
    world.put(SCENARIO, WRITTEN)
    world.tests(_agreed(long))
    asked = world.ask()
    text, message = (reader.as_text(_question(asked).get("question")),
                     reader.as_text(asked.get("message")))
    check_that("one long line is folded in the message, once for each text, and is not in the question",
               message.count("a half is rounded down") == 2
               and max(map(len, message.split("\n"))) <= 100
               and "a half is rounded down" not in text
               and try_it.dialog_length(text) <= try_it.DIALOG_CHARS, message)
    ok, detail = _refused(lambda: world.ask("why " * 600), "what the change is about")
    check_that("⛔ a reason too long for the question is refused, naming both texts that fill it and by "
               "how much", ok and "characters" in detail, detail)


def _the_answer(check_that: Check, scratch: str, suite: reader.Block) -> None:
    world = World(scratch, "answer", suite)
    world.record()
    world.tests(_agreed(SOFTER))
    first = world.ident()
    for name, by, given, fragment in (
            ("the session", "the session", "yes", "names the route"),
            ("a role", "the implementing role", "yes", "names the route"),
            ("a model", "Claude", "yes", "names the route"),
            ("nobody", " ", "yes", "one of the two is empty"),
            ("a person whose words are not given", PERSON, " ", "one of the two is empty")):
        ok, detail = _refused(partial(world.answer, frozen.APPROVED, by, given), fragment)
        check_that(f"⛔ an approval given by {name} is refused, and nothing is recorded",
                   ok and not world.tracker.comments and len(world.waiting()) == 1, detail)
    broken = corrections.FakeTracker("the item", comments="failed")
    held = world.reading()
    ok, detail = _refused(lambda: frozen.answer(
        world.directory, world.root, ITEM, held, suite, broken, first, frozen.APPROVED, "yes",
        PERSON, "main"), "could not be read")
    check_that("⛔ an answer the item does not carry afterwards leaves the change waiting",
               ok and len(world.waiting()) == 1, detail)
    unread = corrections.FakeTracker("the item")

    def lost(operation: str, *given: object) -> object:
        came = corrections.FakeTracker.invoke(unread, operation, *given)
        if operation == "comment":
            unread.answers = "failed"
        return came

    held = world.reading()
    with mock.patch.object(unread, "invoke", lost):
        ok, detail = _refused(lambda: frozen.answer(
            world.directory, world.root, ITEM, held, suite, unread, first, frozen.APPROVED, "yes",
            PERSON, "main"), "could not be read back")
    check_that("⛔ nor does one sent to the item and not read back settle it",
               ok and len(unread.comments) == 1 and len(world.waiting()) == 1, detail)
    world.answer(frozen.APPROVED, given="fine by me")
    body = repr(world.tracker.comments)
    record = repr(frozen.load(world.directory, ITEM))
    check_that("an approval lets the line through, and the record and the item hold the words, who "
               "gave them and both texts", not world.waiting() and all(
                   part in body and part in record for part in
                   ("fine by me", PERSON, "a half is rounded down", "a half is rounded somehow")),
               body)
    third: reader.Block = {**UNIT, "checks": "a half is rounded, or not"}
    world.tests(_agreed(third))
    shown = frozen.refusal(world.report())
    check_that("⛔ a later version is not covered, and the approved line is the old one",
               "- unit test: checks: a half is rounded somehow" in shown
               and "+ unit test: checks: a half is rounded, or not" in shown, shown)
    ok, detail = _refused(lambda: world.answer(frozen.APPROVED, ident=first), "no change")
    check_that("⛔ nor does the first answer's change answer it", ok, detail)
    world.answer(frozen.REJECTED, given="no, neither")
    ok, detail = _refused(world.ask, "already answered")
    check_that("⛔ a text the person rejected still waits, and is not put again",
               ok and len(world.waiting()) == 1, detail)
    fourth: reader.Block = {**UNIT, "checks": "a half is rounded up"}
    world.tests(_agreed(fourth))
    world.answer(frozen.KEPT, given="keep it")
    plan = repr(test_plan._load(os.path.join(world.directory, test_plan.TESTS)))
    check_that("keeping what stands puts the kept plan's line back, and nothing waits",
               not world.waiting() and "rounded somehow" in plan and "rounded up" not in plan, plan)

    world.put(SCENARIO, WEAKER)
    world.answer(frozen.APPROVED)
    check_that("an approved scenario stands at its new text", not world.waiting())
    world.put(SCENARIO, REPAIRED)
    check_that("⛔ and edited again after it, waits by its name",
               [one.get("subject") for one in world.waiting()] == [SCENARIO])
    came = world.answer(frozen.KEPT, given="as it was")
    with open(reader.as_text(came.get("from")), encoding="utf-8") as handle:
        copy = handle.read()
    ok, detail = _refused(world.repair, "answered this very change")
    check_that("⛔ a scenario the person kept waits until it is put back, its text is handed over, "
               "and it is no repair", ok and copy == WEAKER and len(world.waiting()) == 1, detail)
    world.put(SCENARIO, copy)
    check_that("and put back, it waits no longer", not world.waiting())

    kept = list(world.tracker.comments)
    world.tracker.comments = []
    said = world.report()
    check_that("⛔ an approval whose comment is gone from the item is not relied on",
               said.get("holds") is False and "not relied on" in repr(said.get("notes")),
               repr(said))
    edited: list[object] = [{**reader.as_block(reader.as_value(one)), "edited": "later"}
                            for one in kept]
    world.tracker.comments = edited
    check_that("⛔ nor one whose comment was edited", world.report().get("holds") is False)
    world.tracker.comments = kept
    check_that("with the comments as they were given, it is", world.report().get("holds") is True)
    world.tracker.answers = "failed"
    ok, detail = _refused(world.report, "unread")
    check_that("⛔ where the answers cannot be read, nothing holds and it says so", ok, detail)

    bare = World(scratch, "bare", suite)
    bare.record()
    bare.tests(_agreed(SOFTER))
    bare.tracker.answers = "absent"
    bare.answer(frozen.APPROVED)
    said = bare.report()
    check_that("where the tracker holds no comments, the clone's record alone settles it, and a "
               "note says so", said.get("holds") is True
               and "own record alone" in repr(said.get("notes")), repr(said))

    secret = World(scratch, "secret", suite)
    secret.record()
    secret.put(SCENARIO, WRITTEN + "TOKEN = 'ghp_" + "a" * 36 + "'\n@fixture\n```\n")
    secret.answer(frozen.APPROVED)
    body = repr(secret.tracker.comments)
    check_that("⛔ a credential in a scenario is withheld from the item, and the text stands in a "
               "code block it cannot close", "ghp_" not in body and "````" in body
               and "@fixture" in body, body)

    dropped = World(scratch, "dropped", suite)
    dropped.record()
    dropped.tests(_plan(_first(units=[UNIT], no_scenario="no page shows it"),
                        *reader.as_blocks(_agreed().get("criteria"))[1:]))
    dropped.answer(frozen.APPROVED)
    os.remove(os.path.join(dropped.root, SCENARIO))
    check_that("a scenario whose line the person let go no longer stands", not dropped.waiting(),
               repr(dropped.waiting()))


def _another_file(check_that: Check, scratch: str, suite: reader.Block) -> None:
    there = "e2e/test_moved.py"
    world = World(scratch, "another-file", suite)
    world.record()
    world.tests(_agreed(path=there))
    unwritten = world.ident()
    os.remove(os.path.join(world.root, SCENARIO))
    world.put(there, WEAKER)
    waiting = world.waiting()
    asked = reader.as_text(_question(world.ask()).get("question"))
    check_that("⛔ a scenario moved to another file is one change, and the question shows what the "
               "file said and what the new one says", len(waiting) == 1
               and "assert title() == 'Home'" in asked and "    assert title()\n" in asked
               and world.ident() != unwritten, asked)
    world.answer(frozen.APPROVED)
    check_that("once approved, the new file stands and the old one does not", not world.waiting(),
               repr(world.waiting()))
    world.put(there, WRITTEN)
    check_that("⛔ and an edit to the new file waits",
               [one.get("subject") for one in world.waiting()] == [there])

    kept = World(scratch, "another-file-kept", suite)
    kept.record()
    kept.tests(_agreed(path=there))
    os.remove(os.path.join(kept.root, SCENARIO))
    kept.answer(frozen.KEPT)
    check_that("⛔ kept, the file that stood is still missed",
               [one.get("subject") for one in kept.waiting()] == [SCENARIO], repr(kept.waiting()))


def _the_command(check_that: Check, scratch: str, project: str) -> None:
    where = os.path.join(scratch, "command")
    os.makedirs(where)
    root = plants._a_repository(where)
    directory = research.item_dir(record_store.record_store(reader.load(project), root), root, ITEM)

    def run(operation: str, *given: str) -> tuple[int, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = research.main(["--skills-root", project, operation, "--item", ITEM, "--root",
                                  root, *given])
        return code, out.getvalue() + err.getvalue()

    code, said = run("changed")
    check_that("`research.py changed` exits 0 for an item with no kept test plan, and says so",
               code == 0 and "no test plan is kept" in said, said)
    _put(root, "e2e/test_whole.py", "def test_all():\n    assert True\n")
    code, said = run("changed")
    check_that("and holds no scenario of the suite for it", code == 0, said)
    _git(root, "checkout", "--", "e2e/test_whole.py")
    os.makedirs(directory)
    condition = test_plan.condition_of(ITEM, "acceptance", [FIRST, SECOND])
    for name, held in (("condition.json", condition), (test_plan.TESTS, _agreed())):
        with open(os.path.join(directory, name), "w", encoding="utf-8") as out:
            json.dump(held, out)
    frozen.freeze(directory, ITEM, None, _agreed())
    code, said = run("changed")
    check_that("⛔ a branch that names itself as its base is unread, which exits 2",
               code == 2 and "its own base" in said, said)
    _git(root, "config", f"branch.feature.{git_refs.BASE_KEY}", "main")
    code, said = run("changed")
    check_that("with nothing changed it exits 0", code == 0, said)
    with open(os.path.join(directory, test_plan.TESTS), "w", encoding="utf-8") as out:
        json.dump(_agreed(SOFTER), out)
    code, said = run("changed")
    check_that("⛔ and with a reworded line it exits 1, showing the old line and the new one",
               code == 1 and "- unit test: checks: a half is rounded down" in said
               and "+ unit test: checks: a half is rounded somehow" in said, said)


def _held(scratch: str, name: str, suite: reader.Block, project: str) -> World:
    world = World(scratch, name, suite)
    world.configuration = _barring(project, BARRED)
    world.tracker = PolicyTracker(world.configuration)
    world.record()
    return world


def _written(world: World) -> str:
    return reader.as_text(reader.as_block(reader.as_value(world.tracker.comments[-1])).get("body"))


def _answers(world: World) -> list[reader.Block]:
    return reader.as_blocks((frozen.load(world.directory, ITEM) or {}).get("answers"))


def _shown_right(world: World) -> bool:
    body, kept = _written(world), _answers(world)[-1]
    texts = ["\n".join(reader.as_text(one) for one in reader.as_list(kept.get(name)))
             for name in ("old", "new")]
    return (not _policy.forbidden(body, BARRED, []) and "```" not in body
            and body.endswith(frozen.ELSEWHERE) and frozen.RECORD in frozen.ELSEWHERE
            and all(frozen.digest_of(text.encode()) in body and text not in body
                    for text in texts))


def _the_policy(check_that: Check, scratch: str, project: str, suite: reader.Block) -> None:
    def edit(world: World, kind: str) -> None:
        if kind == frozen.PLAN:
            world.tests(_agreed(NAMING))
        else:
            world.put(SCENARIO, WEAKER)

    def put_back(world: World, kind: str) -> None:
        if kind == frozen.PLAN:
            world.tests(_agreed())
        else:
            world.put(SCENARIO, WRITTEN)

    for kind, name in ((frozen.PLAN, "a line naming a file"), (frozen.SCENARIO, "a scenario file")):
        approved = _held(scratch, f"barred-{kind}-approved", suite, project)
        edit(approved, kind)
        approved.answer(frozen.APPROVED, given="fine, src/app/core.py it is", by="A. Person, a/b/c")
        kept = _answers(approved)[-1]
        check_that(f"where source code and paths are barred, an approval of {name} is on the item "
                   "and nothing waits", not approved.waiting() and len(approved.tracker.comments) == 1,
                   repr(approved.waiting()))
        check_that("⛔ the comment carries no fence and no path, the words and the giver included, and "
                   "says where the texts are, by the digests of what the record holds",
                   _shown_right(approved) and "core.py" not in _written(approved)
                   and frozen.digest_of(b"fine, src/app/core.py it is") in _written(approved)
                   and frozen.digest_of(b"A. Person, a/b/c") in _written(approved),
                   _written(approved))
        check_that("and the record holds the texts, the words and who gave them whole",
                   kept.get("given") == "fine, src/app/core.py it is"
                   and kept.get("by") == "A. Person, a/b/c"
                   and ("src/app/core.py" if kind == frozen.PLAN else "assert title()")
                   in repr(kept.get("new")), repr(kept))
        comments = list(approved.tracker.comments)
        body = _written(approved)
        approved.tracker.comments = [{"body": body, "edited": "later"}]
        check_that(f"⛔ edited afterwards, that approval of {name} settles nothing",
                   len(approved.waiting()) == 1)
        approved.tracker.comments = []
        check_that("⛔ nor does it once removed", len(approved.waiting()) == 1)
        approved.tracker.comments = [{"body": jira.as_text(jira.as_document(body))}]
        check_that("and read back through a tracker that keeps documents, it still settles it",
                   not approved.waiting(), repr(approved.tracker.comments))
        approved.tracker.comments = comments

        stays = _held(scratch, f"barred-{kind}-kept", suite, project)
        edit(stays, kind)
        change = stays.ident()
        stays.answer(frozen.KEPT)
        on_item = (change, frozen.KEPT) in (frozen._on_the_item(stays.tracker, ITEM) or set())
        still = len(stays.waiting())
        if kind == frozen.SCENARIO:
            put_back(stays, kind)
        check_that(f"`kept` for {name} is on the item, and nothing waits once what stood is back",
                   on_item and _shown_right(stays) and still == (kind == frozen.SCENARIO)
                   and not stays.waiting(), _written(stays))

        for ending in ("put back", "another text approved"):
            turned = _held(scratch, f"barred-{kind}-{ending[:3]}", suite, project)
            edit(turned, kind)
            change = turned.ident()
            turned.answer(frozen.REJECTED)
            on_item = (change, frozen.REJECTED) in (frozen._on_the_item(turned.tracker, ITEM)
                                                    or set())
            still, shown, body = len(turned.waiting()), _shown_right(turned), _written(turned)
            if ending == "put back":
                put_back(turned, kind)
            elif kind == frozen.PLAN:
                turned.tests(_agreed(SOFTER))
                turned.answer(frozen.APPROVED)
            else:
                turned.put(SCENARIO, REPAIRED)
                turned.answer(frozen.APPROVED)
            check_that(f"`rejected` for {name} is on the item, and it waits until {ending}",
                       on_item and still == 1 and not turned.waiting(), repr(turned.waiting()))
            check_that(f"⛔ and that comment for {name}, until {ending}, carries no fence and no path, "
                       "and says where the texts are, by the digests of what the record holds",
                       shown, body)

    secret = _held(scratch, "barred-secret", suite, project)
    secret.tests(_agreed(NAMING))
    ok, detail = _refused(lambda: secret.answer(
        frozen.APPROVED, given=f"src/app/core.py {PLANTS['credentials']}"), "a credential")
    check_that("⛔ a credential in the person's words still refuses the answer, beside a path too, and "
               "nothing is written", ok and not secret.tracker.comments and not _answers(secret),
               detail)

    earlier = World(scratch, "barred-earlier", suite)
    earlier.record()
    earlier.tests(_agreed(NAMING))
    earlier.answer(frozen.APPROVED)
    body = _written(earlier)
    earlier.configuration = _barring(project, BARRED)
    later = PolicyTracker(earlier.configuration)
    later.comments = earlier.tracker.comments
    earlier.tracker = later
    check_that("a comment written before the project barred anything is still relied on",
               "```" in body and not earlier.waiting(), body)
    _the_barred_command(check_that, scratch, project)


def _the_barred_command(check_that: Check, scratch: str, project: str) -> None:
    import _ports

    where = os.path.join(scratch, "barred-command")
    os.makedirs(where)
    root = plants._a_repository(where)
    _git(root, "config", f"branch.feature.{git_refs.BASE_KEY}", "main")
    configuration = _barring(project, BARRED)
    directory = research.item_dir(record_store.record_store(configuration, root), root, ITEM)
    os.makedirs(directory)
    condition = test_plan.condition_of(ITEM, "acceptance", [FIRST, SECOND])
    for name, held in (("condition.json", condition), (test_plan.TESTS, _agreed(NAMING))):
        with open(os.path.join(directory, name), "w", encoding="utf-8") as out:
            json.dump(held, out)
    frozen.freeze(directory, ITEM, None, _agreed())
    tracker = PolicyTracker(configuration)

    def run(operation: str, *given: str) -> tuple[int, str]:
        out, err = io.StringIO(), io.StringIO()
        with (contextlib.redirect_stdout(out), contextlib.redirect_stderr(err),
              mock.patch.object(reader, "load", return_value=configuration),
              mock.patch.object(_ports, "Port", return_value=tracker)):
            code = research.main(["--skills-root", project, operation, "--item", ITEM, "--root",
                                  root, *given])
        return code, out.getvalue() + err.getvalue()

    before, said = run("changed")
    found = re.search(r'"id": "([0-9a-f]{16})"', said)
    answered, told = run("answer-change", "--change", str(found.group(1)) if found else "", "--as",
                         frozen.APPROVED, "--given", "yes", "--by", PERSON)
    after, last = run("changed")
    check_that("⛔ `research.py answer-change` records it where the project bars both, and `changed` "
               "goes from exit 1 to exit 0", (before, answered, after) == (1, 0, 0)
               and len(tracker.comments) == 1, said + told + last)


def _samples() -> tuple[frozen.Change, frozen.Change]:
    return (frozen.Change(frozen.PLAN, "the amount is right", ["unit test: checks: a half is down"],
                          ["unit test: checks: a half is up"], []),
            frozen.Change(frozen.SCENARIO, SCENARIO, ["assert 'Home'"], ["assert title()"], [],
                          old_digest="a" * 64, new_digest="b" * 64))


def _the_same_form(check_that: Check, project: str) -> None:
    others = ["credentials", "hosting_details", "branch_names"]
    for name, configuration in (("no policy", None), ("an empty policy", _barring(project, [])),
                                ("a policy on the other three kinds", _barring(project, others))):
        came = [frozen.comment(one, frozen.APPROVED, 'yes, "go" on', PERSON, "2026-01-02T03:04:05Z",
                               configuration) for one in _samples()]
        check_that(f"with {name}, the comment is the one written before, character for character",
                   came == [LINE_COMMENT, FILE_COMMENT], "\n".join(came))


def _reaching(project: str, kinds: list[str]) -> list[str]:
    configuration = _barring(project, kinds)
    prefixes = _policy.prefixes_of(configuration)
    reached: list[str] = []
    for kind in kinds:
        planted = PLANTS[kind]
        parts = ("old", "new") if kind == "credentials" else ("old", "new", "subject", "given", "by")
        for sample in _samples():
            for part in parts:
                texts = {"old": sample.old, "new": sample.new}
                if part in texts:
                    texts[part] = [*texts[part], *planted.split("\n")]
                change = frozen.Change(
                    sample.kind, planted if part == "subject" else sample.subject, texts["old"],
                    texts["new"], [], old_digest=sample.old_digest, new_digest=sample.new_digest)
                body = frozen.comment(
                    change, frozen.APPROVED, planted if part == "given" else "yes",
                    planted if part == "by" else PERSON, "2026-01-02T03:04:05Z", configuration)
                if _policy.forbidden(body, kinds, prefixes):
                    reached.append(f"{kind} in {part} of a {sample.kind}")
    return reached


def _each_kind(check_that: Check, project: str) -> None:
    where = os.path.join(research.HERE, "..", "config", "schema", "06-s3-tracker-port.md")
    with open(where, encoding="utf-8") as handle:
        stated = KINDS.search(handle.read())
    kinds = [one.strip() for one in str(stated.group("kinds")).split(",")] if stated else []
    check_that("⛔ each kind the setting is documented to take has a text planted for it here",
               bool(kinds) and set(kinds) == set(PLANTS), repr(kinds))
    for barred in (*([one] for one in kinds), kinds):
        reached = _reaching(project, barred)
        check_that(f"with {', '.join(barred)} barred, the comment passes the policy whichever part "
                   "carries it", not reached, repr(reached))
    words = "yes\n/etc/hosts"
    body = frozen.comment(_samples()[0], frozen.APPROVED, words, PERSON, "2026-01-02T03:04:05Z",
                          _barring(project, ["file_paths"]))
    check_that("⛔ a path opening a later line of the person's words is replaced too",
               "etc" not in body and frozen.digest_of(words.encode()) in body, body)

    def unheld(_text: str, _configuration: reader.Config) -> list[str]:
        return []

    with mock.patch.object(_policy, "barred", unheld):
        check_that("⛔ planted: a comment that leaves the barred texts in it is caught",
                   bool(_reaching(project, ["source_code"])))


def _a_correction(check_that: Check, scratch: str, suite: reader.Block) -> None:
    better = "the amount is rounded to the nearest even"

    def corrected(name: str) -> World:
        world = World(scratch, name, suite)
        world.record()
        world.condition(FIRST, better)
        return world

    world = corrected("correction")
    ok, detail = _refused(world.ask, "keep the plan again")
    check_that("⛔ a corrected criterion waits before its lines are written again",
               ok and len(world.waiting()) == 1, detail)
    world.tests(_agreed(second=better))
    waiting = world.waiting()
    check_that("⛔ its lines and its scenario read as out of date though none was edited, and the "
               "other criterion's stand", len(waiting) == 1
               and waiting[0].get("corrected") is True and waiting[0].get("subject") == better
               and SECOND in repr(waiting[0].get("old")), repr(waiting))
    ok, detail = _refused(lambda: world.repair(OTHER), "was corrected")
    check_that("⛔ and no repair is stated for that scenario", ok, detail)
    before = world.ident()
    world.put(OTHER, "def test_other():\n    pay(even=True)\n")
    waiting = world.waiting()
    check_that("⛔ the scenario edited for it is in the same change, which is another one now",
               len(waiting) == 1 and "pay(even=True)" in repr(waiting[0].get("new"))
               and world.ident() != before, repr(waiting))
    world.answer(frozen.APPROVED)
    check_that("once the person answered for it, nothing waits", not world.waiting(),
               repr(world.waiting()))
    world.tracker.comments = []
    check_that("⛔ and with that answer gone from the item, it waits again",
               [one.get("subject") for one in world.waiting()] == [better], repr(world.waiting()))

    same = corrected("same")
    same.tests(_agreed(SOFTER, second=better))
    same.answer(frozen.KEPT)
    plan = repr(test_plan._load(os.path.join(same.directory, test_plan.TESTS)))
    check_that("what stood kept for the corrected criterion stands under its new wording",
               not same.waiting() and "rounded down" in plan and better in plan, plan)

    moved = World(scratch, "moved", suite)
    moved.record()
    moved.condition(SECOND, FIRST)
    entries = reader.as_blocks(_agreed().get("criteria"))
    moved.tests(_plan({**entries[1], "id": "c1"}, {**entries[0], "id": "c2"}))
    check_that("criteria in another order are the same criteria", not moved.waiting(),
               repr(moved.waiting()))


def _caught(scratch: str, name: str, suite: reader.Block) -> tuple[bool, bool]:
    world = World(scratch, name, suite)
    world.record()
    world.tests(_agreed(SOFTER))
    line = any(one.get("kind") == frozen.PLAN for one in world.waiting())
    world.tests(_agreed(SOFTER))
    world.put(SCENARIO, WEAKER)
    return line, any(one.get("kind") == frozen.SCENARIO for one in world.waiting())


def _planted(check_that: Check, scratch: str, suite: reader.Block) -> None:
    def nothing(*_given: object) -> list[frozen.Change]:
        return []

    check_that("the probe of both comparisons finds a changed line and a changed scenario",
               _caught(scratch, "probe", suite) == (True, True))
    with mock.patch.object(frozen, "plan_changes", nothing):
        check_that("⛔ planted: a comparison letting a changed line through is caught",
                   _caught(scratch, "probe-plan", suite) == (False, True))
    with mock.patch.object(frozen, "file_changes", nothing):
        check_that("⛔ planted: and one letting a changed scenario through",
                   _caught(scratch, "probe-files", suite) == (True, False))
