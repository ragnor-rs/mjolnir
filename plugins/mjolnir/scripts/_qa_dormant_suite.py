from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _planted_ledgers as plants  # noqa: E402
import _qa_dormant as dormancy  # noqa: E402
import config as reader  # noqa: E402
import critic  # noqa: E402
import ledger  # noqa: E402
import qa  # noqa: E402
from _test_results import QAError  # noqa: E402

WORKERS = 4
PERSON = "the person"
READ = "cat guide.md; printf 'executed 2\\n'"
FLAG = "the guide names a flag that the script `example.py` does not have"
MODE = "the guide names a mode that the script `example.py` does not have"


def _finding(ident: str, claim: str, word: str, **more: reader.Value) -> reader.Block:
    return {"id": ident, "claim": claim, "where": "guide.md", "firing": False,
            "dormancy": "nobody has followed the guide yet",
            "probe": {"command": f"grep -q -e {word} guide.md", "expect_exit": 0}, **more}


def _probed(finding: reader.Block, command: str) -> reader.Block:
    probe: reader.Block = {"command": command, "expect_exit": 0}
    return {**finding, "probe": probe}


def _guide(*words: str) -> str:
    return "\n".join(["Run example.py.", *words, ""])


class Work:
    def __init__(self, *findings: reader.Block, words: tuple[str, ...] = ("--fast",)) -> None:
        self.held = tempfile.TemporaryDirectory()
        where = os.path.realpath(self.held.name)
        self.root = plants._scratch_repository(where)  # noqa: SLF001
        self.project = plants._scratch_project(where, self.root,  # noqa: SLF001
                                               os.path.join(where, "store"))
        self.resolved = reader.load(self.project)
        self.config = ledger.config_digest(self.resolved)
        self.commit("guide.md", _guide(*words))
        ledger.init(ledger.path_for(self.resolved, self.root, "7"), "7", ["the guide runs"])
        self.path = qa.path_for(self.resolved, self.root, "7")
        self.take()
        self.document: reader.Block = {"format": critic.FORMAT, "use": "qa", "head": self.head(),
                                       "findings": [*findings]}

    def __enter__(self) -> Work:
        return self

    def __exit__(self, *_: object) -> None:
        self.held.cleanup()

    def head(self) -> str:
        return ledger.head(self.root)

    def commit(self, name: str, text: str) -> None:
        plants._write(self.root, name, text)  # noqa: SLF001
        ledger._git(self.root, "add", "-A")  # noqa: SLF001
        ledger._git(self.root, "commit", "-q", "-m", name)  # noqa: SLF001

    def take(self, command: str = READ, artifact: str | None = None) -> None:
        qa.take(self.path, self.resolved, "7", "c1", self.root, command, artifact)

    def confirm(self, document: reader.Block | None = None,
                timeout: float | None = None, cap: int = qa.DEFAULT_PASSES) -> reader.Block:
        copied: object = json.loads(json.dumps(document or self.document))
        given = reader.as_block(reader.as_value(copied))
        return qa.confirm(self.path, "7", self.root, self.config,
                          critic.reproduce(given, self.root, timeout), cap)

    def fix(self, *words: str) -> None:
        self.commit("guide.md", _guide(*words))
        self.take()

    def settle(self, finding: str, by: str = PERSON) -> reader.Block:
        return qa.settle(self.path, "7", "leave it, the guide goes next month",
                         "the person's message in the review", by, finding, self.root)

    def refused_passes(self) -> int:
        return len(reader.as_blocks(qa.load(self.path, "7").get("passes")))

    def ask(self) -> reader.Block:
        answer = qa.current(self.resolved, self.root, "7")
        answers = [] if answer is None else [answer]
        proven = qa.proven_at(self.resolved, ["7"], self.root, False)[1]
        body = qa.write_into("## Summary\n\nx\n", qa.sections(answers, proven))
        clean = ledger.worktree_digest(self.root) == ledger.CLEAN_WORKTREE
        return {**qa.ask(answers, proven, body, self.head(), self.head(), clean), "body": body}


def self_test() -> int:  # noqa: PLR0915
    said_here = threading.local()
    failed: list[str] = []

    def say(line: str) -> None:
        lines: list[str] = said_here.lines
        lines.append(line)

    def check(name: str, ok: bool, detail: object = "") -> None:
        say(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        if not ok:
            failed.append(name)

    def run(section: Callable[[], None]) -> list[str]:
        lines: list[str] = []
        said_here.lines = lines
        try:
            section()
        except Exception as error:  # noqa: BLE001
            check(f"{section.__name__} runs to its end", False, repr(error))
        return lines

    def refused(name: str, call: Callable[[], object], fragment: str) -> None:
        try:
            said = f"held: {call()}"
            ok = False
        except QAError as error:
            said, ok = str(error), fragment in str(error)
        check(name, ok, said)

    def ids(record: reader.Block, kind: str) -> list[str]:
        return [reader.as_text(entry.get("id")) for entry in reader.as_blocks(record.get(kind))]

    flag, mode = _finding("f1", FLAG, "--fast"), _finding("f2", MODE, "--mode")

    def held() -> None:
        say("a dormant finding holds the ask until it is fixed")
        with Work(flag) as work:
            kept = work.confirm()
            read_at = work.head()
            check("a pass whose only finding is dormant is confirmed, and counts no refused pass",
                  ids(kept, "dormant") == ["f1"] and work.refused_passes() == 0, kept)
            asked = work.ask()
            withdrawn = reader.as_texts(asked["withdrawn"])
            check("⛔ the ask is withdrawn for that finding alone, by its id and claim",
                  asked["put"] is False and len(withdrawn) == 1 and "f1" in withdrawn[0]
                  and FLAG in withdrawn[0], withdrawn)
            check("and the finding is still disclosed", FLAG in str(asked["disclosed"]), asked)
            work.confirm(timeout=0.000001)
            check("⛔ a probe that settles nothing at the same commit leaves it withdrawn",
                  work.ask()["put"] is False, work.ask())
            work.fix()
            check("the fix alone does not put the ask: the pass is confirmed again first",
                  work.ask()["put"] is False, work.ask())
            stood = work.confirm()
            asked = work.ask()
            check("⛔ once fixed, the one critic pass already made puts the ask, though the fix changed "
                  "a file the reading uses", asked["put"] is True, asked["withdrawn"])
            check("the finding is kept as fixed, with the commit the critic read and the path changed",
                  ids(stood, "fixed") == ["f1"] and "dormant" not in stood
                  and stood.get("read_at") == read_at and stood.get("touched") == ["guide.md"], stood)
            said = str(asked["disclosed"])
            check("the ask and the section say all three",
                  all(part in said and part in reader.as_text(asked["body"])
                      for part in (FLAG, read_at, "guide.md")), asked)
            check("no refused pass is recorded for it", work.refused_passes() == 0)
            work.commit("notes.txt", "more\n")
            work.take()
            refused("⛔ a later commit that fixed no kept finding owes a new pass", work.confirm,
                    "no dormant finding it keeps was fixed")
            check("and that refusal counts no pass", work.refused_passes() == 0)

    def unsettled() -> None:
        say("a probe that settles nothing at the later commit")
        for shape, late in (("times out", "test -e slow && sleep 5; grep -q -e --mode guide.md"),
                            ("the shell cannot run", "./probe.sh")):
            hung = _probed(mode, late)
            with Work(flag, hung, words=("--fast", "--mode")) as work:
                plants._write(work.root, "probe.sh", "#!/bin/sh\nexit 0\n")  # noqa: SLF001
                os.chmod(os.path.join(work.root, "probe.sh"), 0o755)
                ledger._git(work.root, "add", "-A")  # noqa: SLF001
                ledger._git(work.root, "commit", "-q", "-m", "probe")  # noqa: SLF001
                work.take()
                work.document["head"] = work.head()
                check(f"both findings are kept before the fix, where one later {shape}",
                      ids(work.confirm(), "dormant") == ["f1", "f2"])
                os.remove(os.path.join(work.root, "probe.sh"))
                work.commit("slow", "x\n")
                work.fix()
                stood = work.confirm(timeout=1.0)
                asked = work.ask()
                check(f"⛔ a probe that {shape} leaves its finding dormant and the ask withdrawn",
                      ids(stood, "dormant") == ["f2"] and ids(stood, "fixed") == ["f1"]
                      and asked["put"] is False and "f2" in str(asked["withdrawn"]), (stood, asked))

    def left_by_the_person() -> None:
        say("a dormant finding the person decided to leave")
        with Work(flag, mode, words=("--fast", "--mode")) as work:
            refused("an answer before any pass keeps the finding is refused",
                    lambda: work.settle("f1"), "no finding the answer")
            work.confirm()
            refused("⛔ an answer the route gave itself is refused",
                    lambda: work.settle("f1", "the reviewing role"), "names the route")
            refused("an answer against a finding the pass does not keep is refused",
                    lambda: work.settle("f9"), "f9")
            check("the ask stays withdrawn for both", len(reader.as_list(work.ask()["withdrawn"])) == 2)
            settled = work.settle("f2")
            left = work.confirm()
            asked = work.ask()
            check("the finding is kept as answered, and withdraws nothing",
                  ids(left, "answered") == ["f2"] and "f2" not in str(asked["withdrawn"])
                  and len(reader.as_list(asked["withdrawn"])) == 1, (left, asked))
            check("the ask still names it, with where the answer was given",
                  MODE in str(asked["disclosed"])
                  and reader.as_text(settled.get("record")) in str(asked["disclosed"]), asked)
            work.fix("--mode")
            stood = work.confirm()
            asked = work.ask()
            check("⛔ the answer still holds at the commit that fixes the other finding",
                  ids(stood, "answered") == ["f2"] and ids(stood, "fixed") == ["f1"]
                  and asked["put"] is True and MODE in str(asked["disclosed"]), (stood, asked))
            twice: reader.Block = {**mode, "claim": f"{MODE}, twice"}
            other: reader.Block = {**work.document, "head": work.head(), "findings": [twice]}
            again = work.confirm(other)
            check("⛔ an answer kept on one critic's pass clears nothing on another's",
                  ids(again, "dormant") == ["f2"] and work.ask()["put"] is False, again)
        with Work(flag) as work:
            work.confirm()
            work.settle("f1")
            work.confirm()
            check("with the one finding left by the person, the ask is put",
                  work.ask()["put"] is True, work.ask()["withdrawn"])

    def one_after_another() -> None:
        say("two findings fixed one commit after the other, and one that comes back")
        with Work(flag, mode, words=("--fast", "--mode")) as work:
            work.confirm()
            work.fix("--mode")
            work.confirm()
            check("after the first fix, the ask waits on the second alone",
                  "f2" in str(work.ask()["withdrawn"]) and "f1" not in str(work.ask()["withdrawn"]),
                  work.ask())
            work.fix()
            stood = work.confirm()
            check("⛔ two fixes in two commits need no second critic pass",
                  ids(stood, "fixed") == ["f1", "f2"] and work.ask()["put"] is True, stood)
        with Work(flag, mode, words=("--fast", "--mode")) as work:
            work.confirm()
            work.fix("--mode")
            work.confirm()
            work.fix("--fast")
            stood = work.confirm()
            check("⛔ a fixed finding that reproduces again is dormant again",
                  ids(stood, "dormant") == ["f1"] and work.ask()["put"] is False, stood)

    def owing() -> None:
        say("what still owes a new pass, each on its own")

        def owed(name: str, fragment: str, change: Callable[[Work], object],
                 *findings: reader.Block) -> None:
            with Work(*(findings or (flag,))) as one:
                one.confirm()
                edited = change(one)
                refused(f"⛔ {name}", lambda: one.confirm(
                    reader.as_block(reader.as_value(edited)) if isinstance(edited, dict) else None),
                    fragment)
                check("and the ask stays withdrawn", one.ask()["put"] is False, one.ask())

        def not_taken(one: Work) -> None:
            one.commit("guide.md", _guide())

        def another_command(one: Work) -> None:
            one.fix()
            one.take(READ + " # again")

        def edited_probe(one: Work) -> reader.Block:
            one.fix()
            return {**one.document, "findings": [_finding("f1", FLAG, "--gone")]}

        def uncommitted(one: Work) -> None:
            one.commit("guide.md", _guide())
            plants._write(one.root, "stray.txt", "x\n")  # noqa: SLF001
            one.take()

        def refused_after(one: Work) -> None:
            firing = {key: value for key, value in mode.items() if key != "dormancy"}
            firing.update({"firing": True, "probe": {"command": "true", "expect_exit": 0}})
            try:
                one.confirm({**one.document, "findings": [firing]})
            except QAError:
                pass
            one.fix()

        def uncovered(one: Work) -> None:
            one.fix()
            kept = ledger.load(ledger.path_for(one.resolved, one.root, "7"), "7")
            qa.uncover(one.path, "7", "c1", "no command shows it", kept)

        with Work(flag) as work:
            plants._write(work.root, "stray.txt", "x\n")  # noqa: SLF001
            work.take()
            work.confirm()
            work.fix()
            refused("⛔ a tree with uncommitted changes where the pass was confirmed", work.confirm,
                    "not committed")

        owed("a criterion uncovered since", "as they were when the pass judged them", uncovered)
        owed("a reading not taken again", "taken again first", not_taken)
        owed("a reading taken by another command", "`command` differs", another_command)
        owed("an edited probe", "another state of the work", edited_probe)
        owed("a tree with uncommitted changes", "not committed", uncommitted)
        owed("a pass refused since", "refused since", refused_after)
        owed("a finding that reproduces here and was not kept", "did not keep", lambda one: one.fix(
            "--mode"), flag, mode)

    def measures() -> None:
        say("and each reading that is not the one the pass judged")
        count = "cat count.txt; true"
        for name, before, after, fragment in (
                ("a reading with another state", "executed 2", "executed 0", "`state` differs"),
                ("a reading that executed fewer", "executed 2", "executed 1", "fewer than"),):
            with Work(flag) as work:
                work.commit("count.txt", f"{before}\n")
                work.take(count)
                work.document["head"] = work.head()
                work.confirm()
                work.commit("count.txt", f"{after}\n")
                work.fix()
                work.take(count)
                refused(f"⛔ {name}", work.confirm, fragment)
        with Work(flag) as work:
            shot = os.path.join(os.path.dirname(work.root), "shot.txt")
            drawn = f"date > {shot}; echo $$ >> {shot}; printf 'executed 1\\n'"
            work.take(drawn, shot)
            work.confirm()
            work.fix()
            work.take(drawn)
            refused("⛔ a reading that kept no artifact where the pass judged one", work.confirm,
                    "no artifact")
            work.take(drawn, shot)
            check("and with the artifact kept again the pass stands",
                  ids(work.confirm(), "fixed") == ["f1"])

    def older() -> None:
        say("a pass kept before these keys, and one edited by hand")
        with Work(flag) as work:
            work.confirm()
            bundle = qa.load(work.path, "7")
            kept = reader.as_block(bundle.get("confirmed"))
            older: reader.Block = {key: value for key, value in kept.items()
                                   if key not in ("wrote", "seen")}
            qa.save(work.path, {**bundle, "confirmed": older})
            check("a pass with neither still reads, and its dormant finding withdraws the ask",
                  work.ask()["put"] is False)
            edits: tuple[tuple[str, reader.Block, str], ...] = (
                ("`fixed` with no commit the critic read", {"fixed": []}, "only"),
                ("`seen` that is no count", {"seen": -1}, "`seen`"),
                ("`touched` that is no list of paths",
                 {"fixed": [], "read_at": work.head(), "touched": [1]}, "`touched`"))
            for shape, edit, fragment in edits:
                planted: reader.Block = {**bundle, "confirmed": {**kept, **edit}}
                refused(f"a pass carrying {shape} is refused",
                        lambda: qa.validate(planted), fragment)
            work.fix()
            refused("and it stands at no later commit", work.confirm, "another state of the work")

    def once_more() -> None:
        say("the pass confirmed again, or replaced, at the commit it was confirmed at")
        firing: reader.Block = {"id": "f3", "claim": "the guide runs the wrong script",
                                "where": "guide.md", "firing": True,
                                "probe": {"command": "grep -q Run guide.md", "expect_exit": 0}}
        with Work(flag) as work:
            work.confirm()
            refused("another pass refuses on a firing finding",
                    lambda: work.confirm({**work.document, "findings": [firing]}), "f3")
            work.confirm()
            work.fix()
            refused("⛔ confirming the first pass once more does not forget that refusal",
                    work.confirm, "refused since")
        with Work(flag) as work:
            work.confirm()
            work.settle("f1")
            work.confirm()
            again = work.confirm(timeout=0.000001)
            check("⛔ a finding the person left stays named where its probe settles nothing",
                  ids(again, "answered") == ["f1"] and FLAG in str(work.ask()["disclosed"]), again)
        with Work(flag) as work:
            work.confirm()
            other: reader.Block = {**work.document, "findings": []}
            refused("⛔ another pass does not replace one whose dormant finding waits",
                    lambda: work.confirm(other), "would drop them")
            check("and the ask still names it", FLAG in str(work.ask()["withdrawn"]), work.ask())
            work.settle("f1")
            work.confirm()
            check("and it does once the person left that finding", "dormant" not in work.confirm(other))

    def shows_no_fix() -> None:
        say("a probe that can show no fix")
        ended = _probed(flag, "test -e marker && kill -9 $$; grep -q -e --fast guide.md")
        with Work(ended) as work:
            work.confirm()
            work.commit("marker", "x\n")
            work.take()
            refused("⛔ one a signal ended does not show its finding fixed", work.confirm,
                    "no dormant finding it keeps was fixed")
        with Work(flag) as work:
            shot = os.path.join(os.path.dirname(work.root), "shot.txt")
            drawn = f"cp guide.md {shot}; printf 'executed 1\\n'"
            work.take(drawn, shot)
            entry = reader.as_blocks(qa.load(work.path, "7").get("criteria"))[0]
            kept = reader.as_block(reader.as_blocks(entry.get("readings"))[-1].get("artifact"))
            copied = _probed(flag, f"grep -q -e --fast {kept.get('path')}")
            work.document["findings"] = [copied]
            work.confirm()
            work.commit("guide.md", _guide())
            work.take(drawn, shot)
            refused("one that reads a kept artifact is refused by that reason", work.confirm,
                    "read an artifact kept from an earlier")

    def carried() -> None:
        say("a firing finding the person carried")
        firing: reader.Block = {"id": "f3", "claim": "the guide runs the wrong script",
                                "where": "guide.md", "firing": True,
                                "probe": {"command": "test -e slow && sleep 5; grep -q Run guide.md",
                                          "expect_exit": 0}}
        for name, slow, text in (("shown gone", False, "Nothing.\n"),
                                 ("whose probe times out", True, _guide())):
            with Work(flag, firing) as work:
                refused(f"one {name}: the pass refuses first", lambda: work.confirm(cap=1), "f3")
                qa.answer_at_cap(work.path, "7", work.root, qa.CARRY, PERSON, 1)
                work.confirm(cap=1)
                again = work.confirm(timeout=0.000001, cap=1)
                check("it stays carried where its probe settles nothing at the same commit",
                      ids(again, "carried") == ["f3"] and again.get("carried_by") == PERSON, again)
                work.confirm(cap=1)
                if slow:
                    work.commit("slow", "x\n")
                work.commit("guide.md", text)
                work.take()
                if slow:
                    stood = work.confirm(timeout=1.0)
                    check("⛔ and at the commit of the fix, with the ask put",
                          ids(stood, "carried") == ["f3"] and ids(stood, "fixed") == ["f1"]
                          and work.ask()["put"] is True, stood)
                else:
                    refused("⛔ a carried finding shown gone owes a new pass", work.confirm,
                            "the person carried no longer reproduce")

    def shown_paths() -> None:
        reading: reader.Block = {"confirmed": True, "read_at": "a" * 40, "fixed": [],
                                 "touched": [f"p{n}" for n in range(7)]}
        lines = dormancy.fixed_lines(reading)
        check("past five paths the rest are counted", "`p4` and 2 more" in lines[-1], lines)

    with ThreadPoolExecutor(WORKERS) as pool:
        for lines in pool.map(run, (held, unsettled, left_by_the_person, one_after_another, owing,
                                    measures, older, once_more, shows_no_fix, carried,
                                    shown_paths)):
            print("\n".join(lines))
    print(f"{'FAILED' if failed else 'passed'}: {len(failed)} failure(s)")
    return 1 if failed else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
