from __future__ import annotations

import contextlib
import datetime
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config as reader  # noqa: E402
import surface  # noqa: E402
from _planted_ledgers import _scratch_project, _scratch_repository  # noqa: E402
from _record_store import (  # noqa: E402
    HELD, LedgerError, RECORDS, SUBDIR, _adopted_from, _git, binding, common_dir, config_digest,
    file_digests, head, item_file, record_store, repository_key, worktree_digest,
)
from ledger import (  # noqa: E402
    CHECK_FORM, COMMENT_RULE, FAILING, FORM, FORMAT, GRADED_FAILING, Malformed, PASSING,
    READING_FORM, STALE, STATED, TEST_FORM, UNCOVERED, WRITER, _arg, _args, brief, build_parser,
    check_writer, classify, confirm, grade, hand_out, init, iterate, load, main, missed,
    observe_red, path_for, read, record, register_test, run_evidence, test_paths, uncover,
)


def _copy(ledger: reader.Block) -> reader.Block:
    """A deep copy of `ledger`, for a suite arm to edit by hand."""
    loaded: object = json.loads(json.dumps(ledger))
    return reader.as_block(reader.as_value(loaded))


def _quiet_main(argv: list[str]) -> int:
    """`main` with what it prints kept off the suite's own output."""
    with open(os.devnull, "w", encoding="utf-8") as sink:
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            return main(argv)


def _write(path: str, ledger: reader.Block) -> None:
    """Plant a ledger by hand, past `save`'s validation, as an editor would."""
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(ledger, handle)


def self_test() -> int:
    import critic  # noqa: E402

    failures = 0

    def check_that(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        if not ok:
            failures += 1

    def refused(call: Callable[[], object], fragment: str) -> tuple[bool, str]:
        try:
            answer = call()
        except LedgerError as error:
            return fragment in str(error), str(error)
        return False, f"held: {answer}"

    def malformed(call: Callable[[], object], fragment: str) -> tuple[bool, str]:
        try:
            answer = call()
        except Malformed as error:
            return fragment in str(error), str(error)
        return False, f"held: {answer}"

    def reading_of(ledger: reader.Block, now: reader.Block, index: int = 0) -> reader.Value:
        return reader.as_blocks(read(ledger, now)["criteria"])[index]["reading"]

    def state_of(index: int = 0) -> reader.Value:
        return reader.as_blocks(load(path, "7").get("criteria"))[index].get("state")

    def test_of(index: int = 0) -> reader.Block:
        return reader.as_block(reader.as_blocks(load(path, "7").get("criteria"))[index].get("test"))

    def plant(relative: str, text: str) -> None:
        with open(os.path.join(root, relative), "w", encoding="utf-8") as handle:
            handle.write(text)

    def a_pass(findings: list[reader.Value] | None = None, at: str | None = None) -> reader.Block:
        """The test critic's pass, read at the head now unless `at` names another."""
        return {"format": critic.FORMAT, "use": "test", "head": at or head(root),
                "criterion": "c1", "findings": findings or []}

    def register(ident: str, files: list[str], command: str, base: str | None = None) -> None:
        held = file_digests(root, files)
        register_test(path, "7", ident, root, held,
                      command, observe_red(root, config, held, command, base))

    config = hashlib.sha256(b"a configuration").hexdigest()
    other_config = hashlib.sha256(b"another configuration").hexdigest()

    print("The test writer's tool list:")
    with open(WRITER, encoding="utf-8") as handle:
        shipped = check_writer(handle.read())
    check_that("the shipped test writer holds a writer and nothing that reads",
               shipped == [], f"{shipped}")
    for name, frontmatter_text, fragment in (
        ("a definition naming no tools, which inherits every tool", "name: w\n", "inherits"),
        ("an empty tool list", "name: w\ntools: []\n", "is empty"),
        ("a reader beside the writer", "name: w\ntools: Write, Read\n", "`Read` is not"),
        ("an editor, which reads before it writes", "name: w\ntools: Edit\n", "`Edit` is not"),
        ("a shell hidden on a continuation line", "name: w\ntools: Write,\n  Bash\n",
         "`Bash` is not"),
        ("a search tool in a block list", "name: w\ntools:\n- Write\n- Grep\n", "`Grep` is not"),
    ):
        reasons = check_writer(f"---\n{frontmatter_text}---\nbody\n")
        check_that(f"⛔ {name} is refused", any(fragment in reason for reason in reasons),
                   f"{reasons}")

    with tempfile.TemporaryDirectory() as scratch:
        root = _scratch_repository(scratch)
        first_commit = head(root)
        store = os.path.join(scratch, "store")
        path = item_file(store, repository_key(root), "7")

        print("\nOpening the ledger:")
        opened = init(path, "7", ["a.txt says two", "the guide says so"])
        check_that("every criterion opens `stated`",
                   [reader.as_text(entry.get("state")) for entry in reader.as_blocks(opened.get("criteria"))]
                   == [STATED, STATED], f"{opened}")
        first = read(load(path, "7"), binding(root, config))
        check_that("⛔ a ledger with every criterion stated does not hold",
                   first["holds"] is False and first["open"] == ["c1", "c2"], f"{first}")
        ok, said = refused(lambda: init(path, "7", ["again"]), "never reopened")
        check_that("⛔ an existing ledger is never reopened", ok, said)
        ok, said = refused(lambda: item_file(store, "r", "../7"), "not an identifier")
        check_that("an item that is no identifier names no file", ok, said)
        second_tree = os.path.join(scratch, "second-tree")
        _git(root, "worktree", "add", "-q", "-b", "second", second_tree)
        check_that("a second work tree of the repository keys the same ledger",
                   repository_key(second_tree) == repository_key(root),
                   f"{repository_key(second_tree)} against {repository_key(root)}")

        print("\nThe form a criterion is read in, said before any writer is briefed:")
        ok, said = refused(lambda: brief(load(path, "7"), "c1", "x", root, ["checks/c1.sh"]),
                           "not classified")
        check_that("⛔ a criterion nobody classified is briefed to no writer", ok, said)
        classify(path, "7", "c1", TEST_FORM)
        classify(path, "7", "c2", TEST_FORM)
        check_that("a criterion classified `test` keeps its state and carries the form",
                   state_of() == STATED and reader.as_blocks(load(path, "7").get("criteria"))[0]
                   .get("form") == TEST_FORM)

        print("\nWhat the test writer is handed:")
        handed = brief(load(path, "7"), "c1", "a.txt is read with grep", root, ["checks/c1.sh"])
        check_that("the brief carries the criterion as the ledger holds it, and the path to write",
                   handed.get("text") == "a.txt says two" and handed.get("write") == ["checks/c1.sh"],
                   f"{handed}")
        ok, said = refused(lambda: brief(load(path, "7"), "c1", "x", root, ["a.txt"]),
                           "already exists")
        check_that("⛔ a path the tree holds is refused, since the writer cannot read to replace it",
                   ok, said)
        ok, said = refused(lambda: brief(load(path, "7"), "c1", "x", root, ["../out.sh"]),
                           "outside the tree")
        check_that("⛔ a path outside the tree is refused", ok, said)

        def carries_rule(given: reader.Block) -> bool:
            stated = surface.whole_unit(COMMENT_RULE)
            return reader.as_block(given.get("comments")).get("rule") == stated

        check_that("the brief carries the rule on comments in code as the surface states it",
                   carries_rule(handed), f"{handed}")
        check_that("⛔ a brief with the rule left out does not carry it",
                   not carries_rule({key: value for key, value in handed.items()
                                     if key != "comments"}))
        check_that("⛔ a brief whose rule was reworded does not carry it",
                   not carries_rule({**handed, "comments": {
                       "rule": "Comment every function.\n", "asked": []}}))
        check_that("with nothing asked for, the brief says so",
                   reader.as_block(handed.get("comments")).get("asked") == [], f"{handed}")
        asked_for = brief(load(path, "7"), "c1", "x", root, ["checks/c1.sh"],
                          asked=["the unit beside each timeout"])
        check_that("and what somebody asked for goes with it in its own words",
                   reader.as_block(asked_for.get("comments")).get("asked")
                   == ["the unit beside each timeout"], f"{asked_for}")
        surface_project = os.path.join(scratch, "own-surface")
        own_copy = os.path.join(surface_project, reader.PLUGIN_IN_REPO, "config",
                                os.path.basename(reader.SURFACE))
        os.makedirs(os.path.dirname(own_copy))
        planted_rule = ("### A comment in code is written where somebody asked for it or a tool "
                        "reads it\n\nplanted\n")
        with open(own_copy, "w", encoding="utf-8") as handle:
            handle.write(f"# Planted\n\n{planted_rule}")
        from_own = brief(load(path, "7"), "c1", "x", root, ["checks/c1.sh"],
                         skills_root=surface_project)
        check_that("the rule is read from the skills root's own surface, never from a copy here",
                   reader.as_block(from_own.get("comments")).get("rule") == planted_rule,
                   f"{from_own}")

        print("\nThe red a test is registered on:")
        plant("check1.sh", "grep -q two a.txt\n")
        plant("check0.sh", "grep -q one a.txt\n")
        ok, said = refused(lambda: record(path, "7", "c1", root, config), "no registered test")
        check_that("⛔ a criterion with no test cannot be recorded", ok, said)
        ok, said = refused(lambda: register("c1", ["check0.sh"], "sh check0.sh"),
                           "no red was observed")
        check_that("⛔ a test that passes where its behaviour is absent is never registered",
                   ok and "test" not in reader.as_blocks(load(path, "7").get("criteria"))[0], said)
        ok, said = refused(lambda: observe_red(root, config, file_digests(root, ["check1.sh"]),
                                               "sleep 5", None, 0.5), "timed out")
        check_that("⛔ a test that timed out observed no red", ok, said)
        ok, said = refused(lambda: file_digests(root, ["absent.sh"]), "not a file")
        check_that("a test file the tree does not hold is refused", ok, said)
        with open(os.path.join(root, ".git", "info", "exclude"), "a", encoding="utf-8") as handle:
            handle.write("ignored.sh\n")
        plant("ignored.sh", "true\n")
        ok, said = refused(lambda: file_digests(root, ["ignored.sh"]), "ignores")
        check_that("⛔ a test file the repository ignores is refused, the binding not reading it",
                   ok, said)
        os.remove(os.path.join(root, "ignored.sh"))
        plant("helper.sh", "exit 1\n")
        ok, said = refused(lambda: register("c1", ["check1.sh"], "sh check1.sh && sh helper.sh"),
                           "does not register")
        check_that("⛔ a command running an untracked file the test does not register is refused",
                   ok, said)
        ok, said = refused(lambda: register("c1", ["check1.sh"], "false"), "names none")
        check_that("⛔ a command that runs none of the test's files is refused", ok, said)
        os.remove(os.path.join(root, "helper.sh"))
        register("c1", ["check1.sh"], "sh check1.sh")
        test = test_of()
        check_that("a test red at the head is registered with its red, and the criterion stays stated",
                   state_of() == STATED and reader.as_block(test.get("red")).get("at") == "head"
                   and reader.as_block(test.get("red")).get("status") == 1
                   and "confirmed" not in test, f"{test}")
        ok, said = refused(lambda: record(path, "7", "c1", root, config), "never confirmed")
        check_that("⛔ a criterion cannot reach failing on a test no critic confirmed",
                   ok and state_of() == STATED, said)

        print("\nThe test critic's confirmation:")
        ok, said = refused(lambda: confirm(path, "7", "c1", root, {**a_pass(), "use": "diff"}),
                           "only by the `test` use")
        check_that("⛔ a pass of another use confirms nothing", ok, said)
        ok, said = refused(
            lambda: confirm(path, "7", "c1", root, {**a_pass(), "criterion": "c2"}), "not c1")
        check_that("⛔ a pass over another criterion's test confirms nothing here", ok, said)
        ok, said = refused(lambda: confirm(path, "7", "c1", root, a_pass(at="0" * 40)),
                           "not at the head")
        check_that("⛔ a pass read at another head confirms nothing", ok, said)
        derived: reader.Block = {"id": "f1", "claim": "the test asserts what the code prints, not the criterion",
                   "where": "check1.sh:1", "firing": True,
                   "probe": {"command": "true", "expect_exit": 0}}
        ok, said = refused(lambda: confirm(path, "7", "c1", root, a_pass([derived])),
                           "were not run")
        check_that("⛔ a pass whose probe was never run confirms nothing", ok, said)
        caught = critic.reproduce(a_pass([derived]), root)
        ok, said = refused(lambda: confirm(path, "7", "c1", root, caught),
                           "reproduced against this test")
        check_that("⛔ a test the critic caught -- its finding reproduced -- is not confirmed",
                   ok and "confirmed" not in test_of(), said)
        hardening: reader.Block = {
            "id": "f2", "claim": "a mutation reading `twox` would pass the test",
            "where": "check1.sh:1", "firing": False,
            "dormancy": "a.txt holds no such word, so no defect of that shape is in the tree",
            "probe": {"command": "true", "expect_exit": 0}}
        caught_both = critic.reproduce(a_pass([derived, hardening]), root)
        ok, said = refused(lambda: confirm(path, "7", "c1", root, caught_both), "['f1']")
        check_that("⛔ beside a dormant one, a firing finding still refuses, and only it is named",
                   ok and "f2" not in said, said)
        check_that("only the firing finding goes to the next writer, never a dormant one",
                   missed(caught_both) == [{"claim": derived["claim"], "where": derived["where"]}],
                   f"{missed(caught_both)}")
        confirm(path, "7", "c1", root, critic.reproduce(a_pass([hardening]), root))
        kept = reader.as_block(test_of().get("confirmed"))
        check_that("a dormant finding that reproduced confirms the test, and is kept on the "
                   "confirmation with why it is dormant",
                   kept.get("dormant") == [{"id": "f2", "claim": hardening["claim"],
                                            "dormancy": hardening["dormancy"]}], f"{kept}")
        plant("check1.sh", "grep -q two a.txt # edited\n")
        ok, said = refused(lambda: confirm(path, "7", "c1", root, a_pass()), "changed since")
        check_that("⛔ a test edited since its red cannot be confirmed", ok, said)
        plant("check1.sh", "grep -q two a.txt\n")
        cleared = critic.reproduce(
            a_pass([{**derived, "probe": {"command": "false", "expect_exit": 0}}]), root)
        check_that("what a refused test missed is each finding that reproduced, and no other",
                   missed(caught) == [{"claim": derived["claim"], "where": derived["where"]}]
                   and missed(cleared) == [], f"{missed(caught)} {missed(cleared)}")
        again = brief(load(path, "7"), "c1", "x", root, ["checks/c1.sh"], missed(caught))
        check_that("and it goes with the brief for the test written in its place",
                   again.get("missed") == missed(caught) and "missed" not in handed, f"{again}")
        confirm(path, "7", "c1", root, cleared)
        check_that("a pass whose every probe ran and none reproduced confirms the test",
                   isinstance(test_of().get("confirmed"), dict), f"{test_of()}")

        print("\nEvidence, read off the confirmed test, and the head it is bound to:")
        failing = record(path, "7", "c1", root, config)
        check_that("the confirmed test exiting non-zero records `failing`",
                   failing["state"] == FAILING, f"{failing}")
        with open(os.path.join(root, "a.txt"), "a", encoding="utf-8") as handle:
            handle.write("two\n")
        check_that("⛔ an uncommitted change after the evidence reads it stale",
                   reading_of(load(path, "7"), binding(root, config)) == STALE)
        passing = record(path, "7", "c1", root, config)
        check_that("the same test exiting zero records `passing`",
                   passing["state"] == PASSING
                   and reader.as_block(passing.get("evidence")).get("files") == test_of().get("files"),
                   f"{passing}")
        _git(root, "commit", "-q", "-am", "two")
        later = read(load(path, "7"), binding(root, config))
        c1 = reader.as_blocks(later["criteria"])[0]
        check_that("⛔ evidence taken at an earlier head reads stale, not passing",
                   c1["reading"] == STALE and "head" in reader.as_texts(c1.get("moved"))
                   and later["holds"] is False, f"{later}")
        record(path, "7", "c1", root, config)
        check_that("the same test run again at the new head reads passing",
                   reading_of(load(path, "7"), binding(root, config)) == PASSING)
        check_that("⛔ evidence taken under another configuration reads stale",
                   reading_of(load(path, "7"), binding(root, other_config)) == STALE)
        plant("new.txt", "untracked\n")
        check_that("⛔ an untracked file added after the evidence reads it stale",
                   reading_of(load(path, "7"), binding(root, config)) == STALE)
        os.remove(os.path.join(root, "new.txt"))
        plant("check1.sh", "grep -q . a.txt\n")
        ok, said = refused(lambda: record(path, "7", "c1", root, config), "changed since")
        check_that("⛔ a test edited after its confirmation is not run: passing is read off that "
                   "same test", ok, said)
        check_that("and the edit reads the passing evidence stale",
                   reading_of(load(path, "7"), binding(root, config)) == STALE)
        plant("check1.sh", "grep -q two a.txt\n")

        sub = os.path.join(root, "sub")
        os.makedirs(sub)
        with open(os.path.join(sub, "kept.txt"), "w", encoding="utf-8") as handle:
            handle.write("kept\n")
        _git(root, "add", "sub")
        _git(root, "commit", "-q", "-m", "sub")
        with open(os.path.join(sub, "loose.txt"), "w", encoding="utf-8") as handle:
            handle.write("first\n")
        from_sub = worktree_digest(sub)
        with open(os.path.join(sub, "loose.txt"), "w", encoding="utf-8") as handle:
            handle.write("second\n")
        check_that("⛔ read from a subdirectory, an untracked file's content still binds",
                   worktree_digest(sub) != from_sub)
        before_outside = worktree_digest(sub)
        plant("outside.txt", "outside\n")
        check_that("⛔ read from a subdirectory, an untracked file outside it still binds",
                   worktree_digest(sub) != before_outside)
        check_that("a subdirectory and the tree's top read one binding",
                   worktree_digest(sub) == worktree_digest(root))
        os.remove(os.path.join(root, "outside.txt"))
        os.remove(os.path.join(sub, "loose.txt"))

        ok, said = refused(
            lambda: run_evidence(root, config, ["echo moved >> a.txt"]), "changed while")
        check_that("⛔ evidence over a tree that changed while the commands ran is refused",
                   ok, said)
        _git(root, "checkout", "-q", "--", "a.txt")
        ok, said = refused(lambda: record(path, "7", "c9", root, config), "no criterion")
        check_that("evidence for a criterion the ledger does not carry is refused", ok, said)

        print("\nA test written after the work, its red observed at the base:")
        ok, said = refused(lambda: register("c1", ["check1.sh"], "sh check1.sh"),
                           "no red was observed")
        check_that("⛔ once the work is in, the test gives no red at the head", ok, said)
        register("c1", ["check1.sh"], "sh check1.sh", first_commit)
        test = test_of()
        red = reader.as_block(test.get("red"))
        check_that("its red is observed at the base it shares with the work, the test laid over it",
                   red.get("at") == "base" and red.get("commit") == first_commit
                   and red.get("status") == 1, f"{red}")
        check_that("⛔ registering a test again drops its confirmation and its evidence",
                   state_of() == STATED and "confirmed" not in test
                   and "evidence" not in reader.as_blocks(load(path, "7").get("criteria"))[0],
                   f"{load(path, '7')}")
        confirm(path, "7", "c1", root, a_pass())
        check_that("confirmed again, the same test green at the head records passing",
                   record(path, "7", "c1", root, config)["state"] == PASSING)

        print("\nA criterion with no test form:")
        ok, said = refused(lambda: uncover(path, "7", "c2", "  "), "no written reason")
        check_that("⛔ uncovered with no written reason is refused", ok, said)
        check_that("and the refused request wrote nothing", state_of(1) == STATED)
        uncover(path, "7", "c2", "prose for a person; no command reads whether a guide is clear")
        held = read(load(path, "7"), binding(root, config))
        check_that("uncovered with a reason stands, and with c1 passing the ledger holds",
                   held["holds"] is True and held["open"] == [], f"{held}")

        print("\nGrading a tree by the ledger's checks (§ 50):")
        with open(path, "rb") as raw:
            before_grade = raw.read()
        graded = grade(load(path, "7"), root, config)
        check_that("the tree the confirmed test passes in holds every criterion",
                   graded["held"] == 2 and graded["of"] == 2 and graded["ungraded"] == [],
                   f"{graded}")
        elsewhere = grade(load(path, "7"), second_tree, config)
        readings = [reader.as_block(row).get("reading")
                    for row in reader.as_list(elsewhere.get("criteria"))]
        check_that("⛔ a tree lacking the registered test file grades that criterion failing, "
                   "the uncovered one holding alike", readings == [GRADED_FAILING, UNCOVERED]
                   and elsewhere["held"] == 1, f"{elsewhere}")
        with open(path, "rb") as raw:
            check_that("⛔ and grading wrote nothing to the ledger", raw.read() == before_grade)
        check_that("every registered test file is named once",
                   test_paths(load(path, "7")) == sorted(
                       {reader.as_text(f.get("path")) for f in reader.as_blocks(test_of().get("files"))}),
                   f"{test_paths(load(path, '7'))}")

        print("\nA ledger edited by hand, read back off the file:")
        good = load(path, "7")
        planted_path = item_file(store, repository_key(root), "8")

        def planted(edit: Callable[[reader.Block], object], fragment: str, name: str) -> None:
            ledger = _copy(good)
            ledger["item"] = "8"
            edit(ledger)
            _write(planted_path, ledger)
            ok, said = malformed(lambda: load(planted_path, "8"), fragment)
            check_that(f"⛔ {name} is refused when read", ok, said)

        def entry(ledger: reader.Block, index: int) -> reader.Block:
            return reader.as_blocks(ledger.get("criteria"))[index]

        def evidence_of(ledger: reader.Block) -> reader.Block:
            return reader.as_block(entry(ledger, 0).get("evidence"))

        def test_in(ledger: reader.Block) -> reader.Block:
            return reader.as_block(entry(ledger, 0).get("test"))

        planted(lambda ledger: entry(ledger, 1).pop("reason"), "no written reason",
                "an uncovered criterion whose reason was deleted")

        def failing_written_passing(ledger: reader.Block) -> None:
            reader.as_blocks(evidence_of(ledger).get("commands"))[0]["status"] = 1

        planted(failing_written_passing, "never written over it",
                "`passing` written over a command that exited non-zero")
        planted(lambda ledger: entry(ledger, 0).pop("evidence"), "carries no evidence",
                "`passing` with no evidence")
        planted(lambda ledger: evidence_of(ledger).pop("head"), "no `head`",
                "evidence bound to no head")
        planted(lambda ledger: test_in(ledger).pop("confirmed"), "no confirmed test",
                "`passing` over a test no critic confirmed")
        planted(lambda ledger: entry(ledger, 0).pop("test"), "no confirmed test",
                "`passing` with no test at all")

        def another_command(ledger: reader.Block) -> None:
            reader.as_blocks(evidence_of(ledger).get("commands"))[0]["command"] = "true"

        planted(another_command, "that same test", "`passing` read off a command other than the test")

        def another_file(ledger: reader.Block) -> None:
            reader.as_blocks(evidence_of(ledger).get("files"))[0]["digest"] = "0" * 64

        planted(another_file, "that same test", "`passing` read off files other than the test's")

        def green_red(ledger: reader.Block) -> None:
            reader.as_block(test_in(ledger).get("red"))["status"] = 0

        planted(green_red, "never one written over a pass", "a red written as exit 0")
        planted(lambda ledger: test_in(ledger).pop("red"), "no observed red",
                "a test with no observed red")

        def moved_evidence(ledger: reader.Block) -> None:
            moved = _copy(evidence_of(ledger))
            entry(ledger, 1).pop("reason")
            entry(ledger, 1)["state"] = PASSING
            entry(ledger, 1)["evidence"] = moved

        planted(moved_evidence, "another criterion",
                "one criterion's evidence copied onto another")

        def reworded(ledger: reader.Block) -> None:
            entry(ledger, 0)["text"] = "an easier criterion"

        planted(reworded, "another wording", "a criterion reworded over its evidence")
        planted(lambda ledger: entry(ledger, 0).update({"state": "done"}), "is not one of",
                "a state outside the four")
        planted(lambda ledger: ledger.update({"format": True}), "format",
                "a format written as `true`")
        planted(lambda ledger: ledger.update({"format": f"{FORMAT}"}), "format",
                "a format written as text")
        check_that("⛔ the format `form` prints is the one a ledger is held to",
                   reader.as_block(FORM["fields"]).get("format") == FORMAT,
                   f"{reader.as_block(FORM['fields']).get('format')!r}")
        planted(lambda ledger: ledger.update({"format": 1}), "format",
                "a ledger of the format before tests were registered")
        planted(lambda ledger: ledger.update({"verdict": "fine"}), "the format does not",
                "a key the format does not carry")
        planted(lambda ledger: reader.as_block(test_in(ledger).get("confirmed")).update(
            {"dormant": "f2"}), "is not a list", "a confirmation's dormant findings not a list")
        planted(lambda ledger: reader.as_block(test_in(ledger).get("confirmed")).update(
            {"dormant": [{"id": "f2", "claim": "c"}]}), "`dormancy`",
                "a dormant finding kept with no dormancy")
        planted(lambda ledger: entry(ledger, 0).update({"form": "lint"}), "is not one of",
                "a form outside the three")
        planted(lambda ledger: entry(ledger, 0).update({"form": READING_FORM}),
                "stands uncovered", "a person's reading standing passing")
        planted(lambda ledger: entry(ledger, 0).update({"form": CHECK_FORM}), "carries no check",
                "a check criterion carrying no check")
        planted(lambda ledger: entry(ledger, 0).update(
            {"check": {"command": "true", "source": "ci"}}), "exactly where the form is `check`",
                "a test criterion carrying a check")
        planted(lambda ledger: entry(ledger, 0).update({"briefed": "checks/c1.sh"}),
                "not a list of paths", "briefed paths not a list")
        ok, said = malformed(lambda: load(path, "8"), "read as item")
        check_that("⛔ a ledger read for another item is refused", ok, said)
        os.remove(planted_path)

        print("\nA check the repository already runs, and a person's reading:")
        forms = item_file(store, repository_key(root), "9")
        init(forms, "9", ["the test says so", "the lint says so", "it looks like the mock-up"])
        ok, said = refused(lambda: classify(forms, "9", "c2", CHECK_FORM, "test -f a.txt"),
                           "where it runs it")
        check_that("⛔ a check naming no place the repository runs it is refused", ok, said)
        classify(forms, "9", "c2", CHECK_FORM, "test -f a.txt", "the lint workflow")
        ok, said = refused(lambda: brief(load(forms, "9"), "c2", "x", root, ["checks/n2.sh"]),
                           "only a test criterion")
        check_that("⛔ a check criterion is briefed to no writer", ok, said)
        plant("n2.sh", "exit 1\n")
        ok, said = refused(lambda: register_test(
            forms, "9", "c2", root, file_digests(root, ["n2.sh"]), "sh n2.sh",
            observe_red(root, config, file_digests(root, ["n2.sh"]), "sh n2.sh")),
            "only a test criterion")
        check_that("⛔ and registers no test", ok, said)
        os.remove(os.path.join(root, "n2.sh"))
        checked = record(forms, "9", "c2", root, config)
        check_that("a check is recorded by running it, with no red and no critic",
                   checked.get("state") == PASSING
                   and reader.as_block(checked.get("evidence")).get("files") == [], f"{checked}")
        ok, said = refused(lambda: uncover(forms, "9", "c2", "a reason"), "classify")
        check_that("⛔ a check criterion is not stood uncovered behind its check", ok, said)
        ok, said = refused(lambda: classify(forms, "9", "c3", READING_FORM), "who reads it")
        check_that("⛔ a person's reading with no reason is refused", ok, said)
        classify(forms, "9", "c3", READING_FORM, reason="the person, on the deploy target")
        read_forms = read(load(forms, "9"), binding(root, config))
        rows = reader.as_blocks(read_forms["criteria"])
        check_that("a reading stands uncovered with its reason; the check reads passing",
                   [row.get("reading") for row in rows] == [STATED, PASSING, UNCOVERED]
                   and rows[1].get("form") == CHECK_FORM and read_forms["open"] == ["c1"],
                   f"{read_forms}")
        graded_forms = grade(load(forms, "9"), root, config)
        check_that("grading runs the check too", [reader.as_block(row).get("reading") for row in
                   reader.as_list(graded_forms.get("criteria"))][1] == PASSING, f"{graded_forms}")

        print("\nA test written again over the criterion's own path:")
        classify(forms, "9", "c1", TEST_FORM)
        hand_out(forms, "9", "c1", "x", root, ["n1.sh"])
        plant("n1.sh", "exit 1\n")
        ok, said = refused(lambda: hand_out(forms, "9", "c1", "x", root, ["n1.sh", "a.txt"]),
                           "a.txt already exists")
        check_that("⛔ a path the tree holds that is not the criterion's own is refused, and "
                   "nothing is given back", ok and os.path.isfile(os.path.join(root, "n1.sh")),
                   said)
        with open(own_copy, "w", encoding="utf-8") as handle:
            handle.write("# Planted\n\n### Another rule\n\nplanted\n")
        ok, said = refused(lambda: hand_out(forms, "9", "c1", "x", root, ["n1.sh"],
                                            skills_root=surface_project), COMMENT_RULE)
        check_that("⛔ a surface stating no rule on comments is refused by name, and nothing is "
                   "given back", ok and os.path.isfile(os.path.join(root, "n1.sh")), said)
        again_out = hand_out(forms, "9", "c1", "x", root, ["n1.sh"])
        check_that("a path an earlier brief handed out is given back for the writer to write",
                   again_out.get("replaced") == ["n1.sh"]
                   and not os.path.exists(os.path.join(root, "n1.sh")), f"{again_out}")
        plant("n1.sh", "exit 1\n")
        n1 = file_digests(root, ["n1.sh"])
        register_test(forms, "9", "c1", root, n1, "sh n1.sh",
                      observe_red(root, config, n1, "sh n1.sh"))
        hand_out(forms, "9", "c1", "x", root, ["n1.sh"])
        check_that("giving back a registered test's file drops the registration",
                   "test" not in reader.as_blocks(load(forms, "9").get("criteria"))[0]
                   and not os.path.exists(os.path.join(root, "n1.sh")))
        classify(forms, "9", "c3", TEST_FORM)
        ok, said = refused(lambda: hand_out(forms, "9", "c3", "x", root, ["n1.sh"]),
                           "another criterion's")
        check_that("⛔ a path another criterion's brief holds is briefed to no second criterion, "
                   "so giving it back never removes another's test", ok, said)
        os.remove(forms)
        early = item_file(store, repository_key(root), "10")
        init(early, "10", ["registered before it was classified"])
        plant("n3.sh", "exit 1\n")
        n3 = file_digests(root, ["n3.sh"])
        register_test(early, "10", "c1", root, n3, "sh n3.sh",
                      observe_red(root, config, n3, "sh n3.sh"))
        classify(early, "10", "c1", TEST_FORM)
        check_that("a first classification as `test` keeps a test registered before it",
                   "test" in reader.as_blocks(load(early, "10").get("criteria"))[0])
        os.remove(early)
        os.remove(os.path.join(root, "n3.sh"))

        print("\nThe iteration count, across windows:")
        check_that("the first iteration counts one", iterate(path, "7") == 1)
        check_that("the second counts two", iterate(path, "7") == 2)
        # A second process loads the ledger's own file rather than a module found by
        # name, so what it runs is the code under test and never a sibling copy.
        loading = (
            "import importlib.util, sys\n"
            "spec = importlib.util.spec_from_file_location('ledger_under_test', sys.argv[1])\n"
            "ledger = importlib.util.module_from_spec(spec)\n"
            "spec.loader.exec_module(ledger)\n"
        )
        this_file = str(HERE / "ledger.py")
        script = loading + "print(ledger.iterate(sys.argv[2], '7'))\n"
        fresh_window = subprocess.run([sys.executable, "-c", script, this_file, path],
                                      capture_output=True, text=True, check=False)
        said_count = fresh_window.stdout.strip()
        check_that("⛔ a fresh process — a new window — counts on from two, not from zero",
                   said_count == "3", f"{said_count!r} {fresh_window.stderr.strip()}")
        ok, said = refused(lambda: init(path, "7", ["a reset"]), "never reopened")
        check_that("⛔ and no reopening resets it",
                   ok and load(path, "7").get("iterations") == 3, said)
        # Every racer waits for one shared start, so the four overlap rather than
        # finishing one after another while the next interpreter is still starting.
        racing = loading + (
            "import time\n"
            "time.sleep(max(0.0, float(sys.argv[3]) - time.time()))\n"
            "for _ in range(100): ledger.iterate(sys.argv[2], '7')\n"
        )
        start = f"{datetime.datetime.now().timestamp() + 1.5:.3f}"
        racers = [subprocess.Popen([sys.executable, "-c", racing, this_file, path, start])
                  for _ in range(4)]
        for racer in racers:
            racer.wait()
        check_that("⛔ four windows counting at once lose no iteration",
                   load(path, "7").get("iterations") == 403,
                   f"{load(path, '7').get('iterations')}")

        print("\nThe command line:")
        for argv, operation in (
            (["record", "--item", "7", "--criterion", "c1"], "record"),
            (["init", "--item", "7", "--criterion", "a", "--criterion", "b"], "init"),
            (["test", "--item", "7", "--criterion", "c1", "--file", "t", "--command", "c"], "test"),
            (["confirm", "--item", "7", "--criterion", "c1", "--findings", "f"], "confirm"),
            (["brief", "--item", "7", "--criterion", "c1", "--interface", "i", "--path", "p"],
             "brief"),
            (["uncover", "--item", "7", "--criterion", "c1", "--reason", "r"], "uncover"),
            (["read", "--item", "7"], "read"),
            (["iterate", "--item", "7"], "iterate"),
            (["writer"], "writer"),
        ):
            parsed = build_parser().parse_args(argv)
            check_that(f"`{argv[0]}` is read as the `{operation}` operation",
                       _arg(parsed, "operation") == operation, f"{parsed}")
        testing = build_parser().parse_args(
            ["test", "--item", "7", "--criterion", "c1", "--file", "a", "--file", "b",
             "--command", "c"])
        check_that("`test`'s command is kept apart from the operation's name",
                   _args(testing, "file") == ["a", "b"] and _arg(testing, "command") == "c",
                   f"{testing}")

        check_that("`writer` over the shipped definition exits 0", _quiet_main(["writer"]) == 0)
        reader_agent = os.path.join(scratch, "reader.md")
        with open(reader_agent, "w", encoding="utf-8") as handle:
            handle.write("---\nname: w\ntools: Write, Read\n---\n")
        check_that("`writer` over a definition holding a reader exits 1",
                   _quiet_main(["writer", "--file", reader_agent]) == 1)
        check_that("`writer` over no definition exits 2",
                   _quiet_main(["writer", "--file", os.path.join(scratch, "absent.md")]) == 2)

        project = _scratch_project(scratch, root, os.path.join(scratch, "cli-store"))
        common = ["--skills-root", project]
        at = ["--item", "9", "--root", root]
        check_that("`init` exits 0",
                   _quiet_main([*common, "init", *at, "--criterion", "a.txt holds three"]) == 0)
        check_that("`read` over a stated criterion exits 1",
                   _quiet_main([*common, "read", *at]) == 1)
        interface = os.path.join(scratch, "interface.txt")
        with open(interface, "w", encoding="utf-8") as handle:
            handle.write("a.txt is a text file at the tree's top\n")
        check_that("`brief` over a criterion nobody classified exits 1",
                   _quiet_main([*common, "brief", *at, "--criterion", "c1", "--interface",
                                interface, "--path", "cli.sh"]) == 1)
        check_that("`classify` naming a check with no place it runs exits 1",
                   _quiet_main([*common, "classify", *at, "--criterion", "c1", "--form",
                                "check", "--command", "true"]) == 1)
        check_that("`classify` as a test exits 0",
                   _quiet_main([*common, "classify", *at, "--criterion", "c1", "--form",
                                "test"]) == 0)
        check_that("`brief` exits 0",
                   _quiet_main([*common, "brief", *at, "--criterion", "c1", "--interface",
                                interface, "--path", "cli.sh"]) == 0)
        refusal = os.path.join(scratch, "refusal.json")
        _write(refusal, caught)
        check_that("`brief` handed the findings a refused test drew exits 0",
                   _quiet_main([*common, "brief", *at, "--criterion", "c1", "--interface",
                                interface, "--path", "cli.sh", "--findings", refusal]) == 0)
        check_that("`brief` naming a path the tree holds exits 1",
                   _quiet_main([*common, "brief", *at, "--criterion", "c1", "--interface",
                                interface, "--path", "a.txt"]) == 1)
        plant("cli.sh", "grep -q three a.txt\n")
        plant("cli0.sh", "true\n")
        check_that("`test` over a test that passes already exits 1",
                   _quiet_main([*common, "test", *at, "--criterion", "c1", "--file", "cli0.sh",
                                "--command", "sh cli0.sh"]) == 1)
        os.remove(os.path.join(root, "cli0.sh"))
        check_that("`test` over a test red at the head exits 0",
                   _quiet_main([*common, "test", *at, "--criterion", "c1", "--file", "cli.sh",
                                "--command", "sh cli.sh"]) == 0)
        check_that("`record` before any confirmation exits 1",
                   _quiet_main([*common, "record", *at, "--criterion", "c1"]) == 1)
        findings = os.path.join(scratch, "findings.json")
        _write(findings, a_pass())
        check_that("`confirm` over a pass that counted nothing exits 0",
                   _quiet_main([*common, "confirm", *at, "--criterion", "c1",
                                "--findings", findings]) == 0)
        _write(findings, {"format": critic.FORMAT, "use": "test"})
        check_that("`confirm` over a findings file that does not hold to its format exits 2",
                   _quiet_main([*common, "confirm", *at, "--criterion", "c1",
                                "--findings", findings]) == 2)
        check_that("`record` over the confirmed test failing exits 1",
                   _quiet_main([*common, "record", *at, "--criterion", "c1"]) == 1)
        with open(os.path.join(root, "a.txt"), "a", encoding="utf-8") as handle:
            handle.write("three\n")
        check_that("`record` over the confirmed test passing exits 0",
                   _quiet_main([*common, "record", *at, "--criterion", "c1"]) == 0)
        check_that("`read` over fresh passing evidence exits 0",
                   _quiet_main([*common, "read", *at]) == 0)
        check_that("`uncover` with a blank reason exits 1",
                   _quiet_main([*common, "uncover", *at, "--criterion", "c1",
                                "--reason", " "]) == 1)
        resolved = reader.load(project)
        cli_path = path_for(resolved, root, "9")
        before_edit = config_digest(resolved)
        with open(os.path.join(project, ".claude", "mjolnir.yaml"), "a", encoding="utf-8") as handle:
            handle.write("# one more line\n")
        check_that("⛔ a configuration file changed by one line moves its digest",
                   config_digest(reader.load(project)) != before_edit)
        check_that("⛔ and the evidence recorded under the old file reads stale through `read`",
                   _quiet_main([*common, "read", *at]) == 1
                   and reading_of(load(cli_path, "9"),
                                  binding(root, config_digest(reader.load(project)))) == STALE)
        with open(cli_path, encoding="utf-8") as handle:
            on_disk: object = json.load(handle)
        broken = _copy(reader.as_block(reader.as_value(on_disk)))
        reader.as_blocks(broken.get("criteria"))[0]["state"] = UNCOVERED
        _write(cli_path, broken)
        check_that("⛔ `read` over a ledger that does not hold to the format exits 2",
                   _quiet_main([*common, "read", *at]) == 2)
        check_that("`read` with no ledger kept exits 2",
                   _quiet_main([*common, "read", "--item", "10", "--root", root]) == 2)

        print("\nThe ledger beside the item's test plan (§ 47):")
        import test_plan

        planned_for: reader.Block = {"format": 1, "item": "20", "criteria": [
            {"id": "c1", "text": "one", "units": [{"checks": "the parse"}]},
            {"id": "c2", "text": "two", "checks": [{"command": "make lint", "source": "ci.yml"}]},
            {"id": "c3", "text": "three", "readings": [{"who": "The owner", "at": "the page"}]},
            {"id": "c4", "text": "four", "reason": "nothing can show it"}]}
        plan_file = os.path.join(record_store(resolved, root), test_plan.SUBDIR,
                                 repository_key(root), "20", test_plan.TESTS)
        os.makedirs(os.path.dirname(plan_file), exist_ok=True)

        def keep_plan(document: reader.Block) -> None:
            with open(plan_file, "w", encoding="utf-8") as handle:
                json.dump(document, handle)

        keep_plan(planned_for)
        beside = ["--item", "20", "--root", root]

        def started(*texts: str) -> int:
            return _quiet_main([*common, "init", *beside,
                                *(part for text in texts for part in ("--criterion", text))])

        def classed(ident: str, form: str, *more: str) -> int:
            return _quiet_main([*common, "classify", *beside, "--criterion", ident, "--form", form,
                                *more])

        def stood(ident: str) -> int:
            return _quiet_main([*common, "uncover", *beside, "--criterion", ident, "--reason",
                                "no form fits"])

        def apart() -> list[str]:
            return test_plan.ledger_disagreements(planned_for,
                                                  load(path_for(resolved, root, "20"), "20"))

        check_that("⛔ `init` over criteria the test plan states otherwise is refused",
                   started("one", "two", "another", "four") == 1
                   and started("one", "two", "three") == 1)
        check_that("and over the plan's own criteria it opens the ledger",
                   started("one", "two", "three", "four") == 0)
        check_that("⛔ a form other than the test plan's is refused",
                   classed("c1", "check", "--command", "make lint", "--source", "ci.yml") == 1)
        check_that("⛔ a check the test plan does not name is refused",
                   classed("c2", "check", "--command", "make other", "--source", "ci.yml") == 1)
        check_that("⛔ a reading naming another person than the test plan is refused",
                   classed("c3", "reading", "--reason", "a tester reads the page") == 1)
        check_that("⛔ `uncover` of a criterion the test plan shows by a test is refused",
                   stood("c1") == 1)
        check_that("each criterion classified as the test plan reads it is taken",
                   classed("c1", "test") == 0 and classed("c4", "test") == 0 and stood("c4") == 0
                   and classed("c2", "check", "--command", "make lint", "--source", "ci.yml") == 0
                   and classed("c3", "reading", "--reason", "The owner reads the page") == 0
                   and apart() == [], repr(apart()))
        reader.as_blocks(planned_for.get("criteria"))[1].update(
            {"checks": [{"command": "make types", "source": "ci.yml"}]})
        keep_plan(planned_for)
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            exited = main([*common, "read", *beside])
        answered: object = json.loads(printed.getvalue())
        disagrees = reader.as_texts(reader.as_block(reader.as_value(answered)).get("disagrees"))
        check_that("⛔ a test plan changed after classification is named by `read`, which exits 1",
                   exited == 1 and len(disagrees) == 1 and "make lint" in disagrees[0],
                   repr(disagrees))
        os.remove(plan_file)
        check_that("⛔ a test held for a criterion the plan says nothing can show disagrees",
                   any("says nothing can show it" in one for one in test_plan.ledger_disagreements(
                       {"criteria": [{"id": "c1", "text": "x", "reason": "nothing can"}]},
                       {"criteria": [{"id": "c1", "text": "x", "form": "test", "state": PASSING,
                                      "test": {}}]})))
        check_that("with no test plan kept, a form is compared with nothing",
                   classed("c1", "check", "--command", "make lint", "--source", "ci.yml") == 0)

        print("\nWhere the ledger is kept:")
        records = os.path.join(common_dir(root), RECORDS)
        old_store = os.path.join(scratch, "cli-store")
        key = repository_key(root)
        check_that("⛔ the store is the clone's common git directory, never the configured one",
                   cli_path.startswith(os.path.join(records, SUBDIR) + os.sep)
                   and not cli_path.startswith(old_store + os.sep), cli_path)
        check_that("a linked tree and the main checkout reach one ledger",
                   path_for(resolved, second_tree, "9") == cli_path,
                   path_for(resolved, second_tree, "9"))
        before_keep = worktree_digest(root)
        init(path_for(resolved, root, "11"), "11", ["kept outside the tree"])
        check_that("⛔ keeping a record moves no binding: the store is outside the work tree",
                   worktree_digest(root) == before_keep)

        print("\nWhat an earlier version kept in the configured store:")
        left_behind = init(item_file(old_store, key, "12"), "12", ["one", "two", "three"])
        old_ledger = item_file(old_store, key, "12")
        os.utime(old_ledger, (1_000_000_000, 1_000_000_000))
        old_research = os.path.join(old_store, "research", key, "12")
        os.makedirs(old_research)
        with open(os.path.join(old_research, "research.md"), "w", encoding="utf-8") as handle:
            handle.write("# research\n")
        with open(cli_path, encoding="utf-8") as handle:
            kept_text = handle.read()
        stale_copy = item_file(old_store, key, "9")
        os.makedirs(os.path.dirname(stale_copy), exist_ok=True)
        with open(stale_copy, "w", encoding="utf-8") as handle:
            handle.write("{}")
        os.utime(stale_copy, (1_000_000_000, 1_000_000_000))
        adopted = path_for(resolved, root, "12")
        check_that("⛔ a ledger left in the old store is moved, with its criteria and its time",
                   os.path.isfile(adopted) and not os.path.exists(old_ledger)
                   and len(reader.as_blocks(load(adopted, "12").get("criteria")))
                   == len(reader.as_blocks(left_behind.get("criteria")))
                   and int(os.stat(adopted).st_mtime) == 1_000_000_000, adopted)
        check_that("a research directory is moved whole",
                   os.path.isfile(os.path.join(records, "research", key, "12", "research.md"))
                   and not os.path.exists(old_research))
        superseded = cli_path + ".superseded-1"
        with open(cli_path, encoding="utf-8") as handle:
            check_that("⛔ an older old copy that differs leaves the new one named, and is kept "
                       "beside it rather than deleted",
                       handle.read() == kept_text and not os.path.exists(stale_copy)
                       and os.path.isfile(superseded), superseded)
        later_copy = item_file(old_store, key, "11")
        new_eleven = path_for(resolved, root, "11")
        with open(new_eleven, encoding="utf-8") as handle:
            eleven_text = handle.read()
        os.utime(new_eleven, (1_000_000_000, 1_000_000_000))
        with open(later_copy, "w", encoding="utf-8") as handle:
            handle.write("{\"written\": \"after the move, by the old code\"}")
        record_store(resolved, root)
        with open(new_eleven, encoding="utf-8") as handle:
            took_name = handle.read()
        with open(new_eleven + ".superseded-1", encoding="utf-8") as handle:
            kept_beside = handle.read()
        check_that("⛔ an old copy written after the move takes the name, the new one kept beside "
                   "it: nothing a session on the old code wrote is lost",
                   "after the move" in took_name and kept_beside == eleven_text, took_name)
        os.makedirs(os.path.dirname(stale_copy), exist_ok=True)
        with open(stale_copy, "w", encoding="utf-8") as handle:
            handle.write(kept_text)
        record_store(resolved, root)
        check_that("an old copy with the same bytes is dropped, nothing kept beside it",
                   not os.path.exists(stale_copy) and not os.path.exists(cli_path
                                                                         + ".superseded-2"))
        both_research = os.path.join(old_store, "research", key, "12")
        os.makedirs(both_research)
        with open(os.path.join(both_research, "implementation.md"), "w",
                  encoding="utf-8") as handle:
            handle.write("1. a step\n")
        record_store(resolved, root)
        merged = os.path.join(records, "research", key, "12")
        check_that("⛔ an item directory at both places is merged, every document kept",
                   os.path.isfile(os.path.join(merged, "research.md"))
                   and os.path.isfile(os.path.join(merged, "implementation.md"))
                   and not os.path.exists(os.path.join(both_research, "implementation.md")))
        crossing = os.path.join(old_store, "ties", key)
        os.makedirs(crossing)
        with open(os.path.join(crossing, "13.json"), "w", encoding="utf-8") as handle:
            handle.write("{\"crossed\": true}")
        os.utime(os.path.join(crossing, "13.json"), (1_000_000_000, 1_000_000_000))
        crossing_dir = os.path.join(old_store, "research", key, "14")
        os.makedirs(crossing_dir)
        with open(os.path.join(crossing_dir, "research.md"), "w", encoding="utf-8") as handle:
            handle.write("# crossed\n")
        os.utime(os.path.join(crossing_dir, "research.md"), (1_000_000_000, 1_000_000_000))
        real_rename = os.rename
        crossed: list[str] = []

        def across_filesystems(source: str, target: str) -> None:
            if source.startswith(old_store + os.sep):
                crossed.append(source)
                import errno  # noqa: PLC0415

                raise OSError(errno.EXDEV, "Invalid cross-device link")
            real_rename(source, target)

        from unittest import mock  # noqa: PLC0415 -- the suite's one planted cross-device rename

        with mock.patch.object(os, "rename", across_filesystems):
            record_store(resolved, root)
        crossed_file = os.path.join(records, "ties", key, "13.json")
        crossed_dir_file = os.path.join(records, "research", key, "14", "research.md")
        check_that("⛔ a file on another filesystem is copied with its time, then removed from "
                   "the old store",
                   bool(crossed) and os.path.isfile(crossed_file)
                   and int(os.stat(crossed_file).st_mtime) == 1_000_000_000
                   and not os.path.exists(os.path.join(crossing, "13.json")), crossed_file)
        check_that("⛔ a directory on another filesystem is copied whole with its files' times, "
                   "then removed",
                   os.path.isfile(crossed_dir_file)
                   and int(os.stat(crossed_dir_file).st_mtime) == 1_000_000_000
                   and not os.path.exists(crossing_dir), crossed_dir_file)
        unset_at = os.path.join(scratch, "unset")
        os.makedirs(unset_at)
        unset = reader.load(_scratch_project(unset_at, root, "$MJOLNIR_846_UNSET/store"))
        os.environ.pop("MJOLNIR_846_UNSET", None)
        check_that("an old store that cannot be resolved adopts nothing and the path still answers",
                   path_for(unset, root, "9") == cli_path, path_for(unset, root, "9"))

        # ⛔ Issue 850: once the configuration drops the directory, the store it named is still
        # adopted from, since `run_record_store` then answers the system temporary directory.
        check_that("the configured store is listed among the stores adopted from",
                   old_store in _adopted_from(records), repr(_adopted_from(records)))
        dropped_at = os.path.join(scratch, "dropped")
        os.makedirs(dropped_at)
        dropped = reader.load(_scratch_project(dropped_at, root, None))
        late_critic = os.path.join(old_store, "critics", key, "15.json")
        late_handback = os.path.join(old_store, "handbacks", key, "16.json")
        for late in (late_critic, late_handback):
            os.makedirs(os.path.dirname(late), exist_ok=True)
            with open(late, "w", encoding="utf-8") as handle:
                handle.write("{\"left\": \"by an earlier version\"}")
        check_that("with the directory dropped, run records no longer name the old store",
                   reader.run_record_store(dropped) != old_store,
                   reader.run_record_store(dropped))
        record_store(dropped, root)
        check_that("⛔ and a critic and a hand-back left there are still moved into the records",
                   os.path.isfile(os.path.join(records, "critics", key, "15.json"))
                   and os.path.isfile(os.path.join(records, "handbacks", key, "16.json"))
                   and not os.path.exists(late_critic) and not os.path.exists(late_handback))
        listed_once = _adopted_from(records)
        record_store(dropped, root)
        check_that("and each old store is listed once, however often the store resolves",
                   _adopted_from(records) == listed_once
                   and len(listed_once) == len(set(listed_once)), repr(listed_once))
        import announce  # noqa: PLC0415
        import local_checks  # noqa: PLC0415
        import handback  # noqa: PLC0415 -- each carrier keeping a record that crosses windows
        import local_tests  # noqa: PLC0415
        import _deploy_checks as deploy_checks  # noqa: PLC0415
        import merge_policy  # noqa: PLC0415
        import milestone  # noqa: PLC0415
        import performance  # noqa: PLC0415
        import practices  # noqa: PLC0415
        import product_documents  # noqa: PLC0415
        import qa  # noqa: PLC0415
        import release_runs  # noqa: PLC0415
        import _research_store as research_store  # noqa: PLC0415
        import ties  # noqa: PLC0415

        subdirs = {SUBDIR, announce.SUBDIR, deploy_checks.SUBDIR, handback.SUBDIR,
                   local_checks.SUBDIR, local_tests.SUBDIR,
                   merge_policy.SUBDIR, milestone.SUBDIR, performance.SUBDIR, practices.SUBDIR,
                   product_documents.SUBDIR, qa.SUBDIR, release_runs.SUBDIR, research_store.SUBDIR,
                    ties.SUBDIR, ties.SCENARIOS_SUBDIR}
        check_that("⛔ every carrier's record kind is one the store adopts",
                   subdirs == set(HELD), f"{sorted(subdirs ^ set(HELD))}")

    import _evidence_suite  # noqa: PLC0415

    _evidence_suite.ledger_cases(check_that)
    if failures:
        print(f"\n{failures} assertion(s) did not hold.")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, self_test))
