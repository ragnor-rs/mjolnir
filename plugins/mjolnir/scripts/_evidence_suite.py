from __future__ import annotations

import contextlib
import io
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Callable, Iterator
from unittest import mock

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _evidence_inputs as evidence_inputs  # noqa: E402
import _planted_ledgers as plants  # noqa: E402
import config as reader  # noqa: E402
import critic  # noqa: E402
import ledger  # noqa: E402
import proof  # noqa: E402
import qa  # noqa: E402
from _test_results import FAILING, PASSING  # noqa: E402

Check = Callable[[str, bool, str], None]
WHOLE = ledger.Stated(self_contained=True)
ITEM = "7"
NOT_RUN = ("  not run: this file system does not record that a file was read, so what a run reads "
           "is planted here")
C1 = "sh c1.sh"
C2 = "sh c2.sh"
C3 = "python3 c3.py"
READ_BY = {C1: {"c1.sh", "a.txt"}, C2: {"c2.sh", "b.txt"},
           C3: {"c3.py", "helper.py", "nested.sh", "deep.txt"}}


def _records(where: str) -> bool:
    probe = os.path.join(where, "probe.txt")
    with open(probe, "w", encoding="utf-8") as handle:
        handle.write("probe\n")
    held = os.stat(probe)
    os.utime(probe, ns=(held.st_mtime_ns - evidence_inputs.SET_BACK_NS, held.st_mtime_ns))
    before = os.stat(probe).st_atime_ns
    with open(probe, "rb") as handle:
        handle.read()
    return os.stat(probe).st_atime_ns != before


@contextlib.contextmanager
def _patched(owner: object, **values: object) -> Iterator[None]:
    with contextlib.ExitStack() as held:
        for name, value in values.items():
            held.enter_context(mock.patch.object(owner, name, value))
        yield


class _Project:
    def __init__(self, where: str) -> None:
        where = os.path.realpath(where)
        self.where = where
        self.root = plants._scratch_repository(where)  # noqa: SLF001
        self.project = plants._scratch_project(where, self.root,  # noqa: SLF001
                                               os.path.join(where, "store"))
        self.config_file = os.path.join(self.project, ".claude", "mjolnir.yaml")
        self.set_config("inherits: []", 'inherits: ["PATH", "HOME", "TMPDIR"]')
        self.counted = os.path.join(where, "runs.txt")
        self.recorded = _records(where)
        self.plant("c1.sh", f"echo c1 >> '{self.counted}'\ngrep -q two a.txt && echo executed 1\n")
        self.plant("c2.sh", f"echo c2 >> '{self.counted}'\ngrep -q good b.txt && echo executed 1\n")
        self.plant("b.txt", "good\n")
        self.plant("other.txt", "other\n")
        self.commit("the tests")
        self.path = ledger.path_for(self.resolved, self.root, ITEM)
        self.bundle = qa.path_for(self.resolved, self.root, ITEM)
        ledger.init(self.path, ITEM, ["a.txt says two", "b.txt says good"])
        ledger.classify(self.path, ITEM, "c1", ledger.TEST_FORM)
        ledger.classify(self.path, ITEM, "c2", ledger.CHECK_FORM, C2, "the suite")
        files = ledger.file_digests(self.root, ["c1.sh"])
        digest = ledger.config_digest(self.resolved)
        ledger.register_test(self.path, ITEM, "c1", self.root, files, C1,
                             ledger.observe_red(self.root, digest, files, C1))
        ledger.confirm(self.path, ITEM, "c1", self.root,
                       {"format": critic.FORMAT, "use": "test", "head": ledger.head(self.root),
                        "criterion": "c1", "findings": []})
        self.plant("a.txt", "two\n")
        self.commit("the work")
        self.forget_runs()

    @property
    def resolved(self) -> reader.Config:
        return reader.load(self.project)

    def set_config(self, before: str, after: str) -> None:
        with open(self.config_file, encoding="utf-8") as handle:
            text = handle.read()
        if before not in text:
            raise AssertionError(before)
        with open(self.config_file, "w", encoding="utf-8") as handle:
            handle.write(text.replace(before, after, 1))

    def plant(self, name: str, text: str) -> None:
        with open(os.path.join(self.root, name), "w", encoding="utf-8") as handle:
            handle.write(text)

    def commit(self, said: str) -> str:
        plants._git(self.root, "add", "-A")  # noqa: SLF001
        plants._git(self.root, "commit", "-q", "-m", said)  # noqa: SLF001
        return ledger.head(self.root)

    def change(self, name: str, text: str) -> str:
        self.plant(name, text)
        return self.commit(f"change {name}")

    def back_to(self, commit: str) -> None:
        plants._git(self.root, "reset", "-q", "--hard", commit)  # noqa: SLF001

    def runs(self) -> int:
        try:
            with open(self.counted, encoding="utf-8") as handle:
                return len(handle.readlines())
        except FileNotFoundError:
            return 0

    def forget_runs(self) -> None:
        with contextlib.suppress(FileNotFoundError):
            os.remove(self.counted)

    @contextlib.contextmanager
    def reading(self, command: str) -> Iterator[None]:
        if self.recorded:
            yield
            return

        def set_back(watch: evidence_inputs._Watch) -> None:
            watch.times = {name: 0 for name in watch.files}

        def planted_read(_watch: evidence_inputs._Watch) -> set[str]:
            return READ_BY[command]

        with _patched(evidence_inputs._Watch, set_back=set_back,  # noqa: SLF001
                      read=planted_read):
            yield

    def record(self, ident: str, stated: ledger.Stated = WHOLE) -> reader.Block:
        with self.reading(C1 if ident == "c1" else C2):
            return ledger.record(self.path, ITEM, ident, self.root,
                                 ledger.config_digest(self.resolved), resolved=self.resolved,
                                 stated=stated)

    def take(self, ident: str, command: str, stated: ledger.Stated = WHOLE) -> reader.Block:
        with self.reading(command if command in READ_BY else C2):
            return qa.take(self.bundle, self.resolved, ITEM, ident, self.root, command,
                           stated=stated)

    def now(self) -> reader.Block:
        return ledger.binding(self.root, ledger.config_digest(self.resolved))

    def later(self) -> ledger.Later:
        return ledger.Later(self.root, self.resolved, os.environ.get("PATH"))

    def ledger_read(self, held: reader.Block | None = None) -> dict[str, reader.Block]:
        kept = held if held is not None else ledger.load(self.path, ITEM)
        answer = ledger.read(kept, self.now(), self.later())
        return {reader.as_text(one.get("id")): one for one in reader.as_blocks(answer["criteria"])}

    def qa_answer(self) -> reader.Block:
        return qa.read(qa.load(self.bundle, ITEM), ledger.load(self.path, ITEM), self.now(),
                       self.later())

    def qa_pass(self, agent: str, dormant: str = "") -> reader.Block:
        found: list[reader.Value] = [{
            "id": "f1", "claim": dormant, "where": "c1", "firing": False,
            "dormancy": "no page has one", "probe": {"command": "true", "expect_exit": 0}}] \
            if dormant else []
        findings: reader.Block = {"format": critic.FORMAT, "use": "qa", "agent": agent,
                                  "head": ledger.head(self.root), "findings": found}
        return qa.confirm(self.bundle, ITEM, self.root, ledger.config_digest(self.resolved),
                          critic.reproduce(findings, self.root), item_ledger=ledger.load(
                              self.path, ITEM), later=self.later())


def _states(read: dict[str, reader.Block]) -> dict[str, reader.Value]:
    return {ident: one.get("reading") for ident, one in read.items()}


def ledger_cases(check: Check) -> None:
    print("\nEvidence at a later commit, held while none of its inputs changed:")
    with tempfile.TemporaryDirectory() as where:
        this = _Project(where)
        if not this.recorded:
            print(NOT_RUN)
        taken = this.now()["head"]
        for ident in ("c1", "c2"):
            this.record(ident)
        kept_runs = this.runs()
        clean = this.now()["head"]
        carried = this.change("other.txt", "another\n")
        read = this.ledger_read()
        check("after a commit no test reads, both criteria read passing",
              _states(read) == {"c1": ledger.PASSING, "c2": ledger.PASSING}, str(read))
        check("and the answer names the commit it was taken at and the one it holds at",
              read["c1"].get("taken_at") == taken and read["c1"].get("held_at") == carried,
              str(read["c1"]))
        check("and no test was run again", this.runs() == kept_runs, str(this.runs()))
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            exited = ledger.main(["--skills-root", this.project, "read", "--item", ITEM, "--root",
                                  this.root])
        check("the command line says the same, exit 0",
              exited == 0 and f'"held_at": "{carried}"' in printed.getvalue(), printed.getvalue())
        this.plant("other.txt", "loose\n")
        check("⛔ uncommitted work reads both stale",
              set(_states(this.ledger_read()).values()) == {ledger.STALE}, "")

        this.back_to(reader.as_text(clean))
        this.change("a.txt", "two\nthree\n")
        read = this.ledger_read()
        check("⛔ a commit to a file one test reads makes that criterion alone stale, naming it",
              _states(read) == {"c1": ledger.STALE, "c2": ledger.PASSING}
              and read["c1"].get("changed") == ["a.txt"], str(read))
        this.back_to(reader.as_text(clean))
        this.change("c2.sh", "grep -q good b.txt # read again\n")
        read = this.ledger_read()
        check("⛔ a change to one test alone makes that criterion alone stale, naming it",
              _states(read) == {"c1": ledger.PASSING, "c2": ledger.STALE}
              and read["c2"].get("changed") == ["c2.sh"], str(read))
        this.back_to(reader.as_text(clean))
        this.change("other.txt", "another\n")
        edited = ledger.load(this.path, ITEM)
        reader.as_block(reader.as_blocks(edited["criteria"])[1]["check"])["command"] = "sh c2.sh -v"
        read = this.ledger_read(edited)
        check("⛔ a change to one command alone makes that criterion alone stale, naming it",
              _states(read) == {"c1": ledger.PASSING, "c2": ledger.STALE}
              and read["c2"].get("changed") == ["the command"], str(read))

        this.record("c2", ledger.Stated(True, keys=("qa_passes",)))
        this.change("other.txt", "once more\n")
        this.set_config("\ncritics: 1", "\ncritics: 2")
        check("a configuration key no criterion depends on leaves both holding",
              _states(this.ledger_read()) == {"c1": ledger.PASSING, "c2": ledger.PASSING},
              str(this.ledger_read()))
        this.set_config("\nqa_passes: 3", "\nqa_passes: 4")
        read = this.ledger_read()
        check("⛔ a configuration key one criterion depends on makes it alone stale, naming it",
              _states(read) == {"c1": ledger.PASSING, "c2": ledger.STALE}
              and read["c2"].get("changed") == ["the configuration key qa_passes"], str(read))
        this.set_config('"TMPDIR"]', '"TMPDIR", "LANG"]')
        check("⛔ a key the carrier applies to every run makes every criterion stale",
              set(_states(this.ledger_read()).values()) == {ledger.STALE}, "")

        this.set_config(', "LANG"]', "]")
        this.set_config("\nqa_passes: 4", "\nqa_passes: 3")
        this.change("added.txt", "new\n")
        read = this.ledger_read()
        check("⛔ a file added makes every criterion stale, and the answer names it",
              set(_states(read).values()) == {ledger.STALE}
              and read["c1"].get("changed") == ["added.txt (added)"], str(read))

        this.back_to(reader.as_text(clean))
        tools = os.path.join(this.where, "bin")
        os.makedirs(tools)
        shutil.copy(shutil.which("sh") or "/bin/sh", os.path.join(tools, "sh"))
        other_sh = ledger.Later(this.root, this.resolved, tools)
        this.change("other.txt", "another\n")
        answer = ledger.read(ledger.load(this.path, ITEM), this.now(), other_sh)
        check("⛔ another program under the same name makes the criterion stale",
              "the program sh" in reader.as_texts(reader.as_blocks(answer["criteria"])[0]
                                                  .get("changed")), str(answer))

        this.change("b.txt", "bad\n")
        failing = this.record("c2")
        this.change("other.txt", "after a failure\n")
        read = this.ledger_read()
        check("⛔ a failing record is not held at a later commit, whatever its inputs",
              failing.get("state") == ledger.FAILING and read["c2"].get("reading") == ledger.STALE,
              str(read["c2"]))
        check("⛔ and evidence no input is kept for reads as it did before inputs were kept",
              ledger.read(ledger.load(this.path, ITEM), this.now())["open"] == ["c1", "c2"], "")
        _unknowns(this, check)


def _unknowns(this: _Project, check: Check) -> None:
    print("\nInputs that are not known, each with its reason:")
    plants._git(this.root, "clean", "-qfdx")  # noqa: SLF001
    this.plant("helper.py", "import subprocess\nsubprocess.run(['sh', 'nested.sh'], check=True)\n")
    this.plant("nested.sh", "cat deep.txt >/dev/null\n")
    this.plant("deep.txt", "deep\n")
    this.plant("c3.py", "import helper\nprint('executed 1')\n")
    this.plant("empty.txt", "")
    this.plant(".gitignore", "*.cache\n.pytest_cache/\n")
    this.commit("more")

    def run_of(command: str, tests: list[str], stated: ledger.Stated = WHOLE, clean: bool = True
               ) -> reader.Block:
        def run(extra: dict[str, str]) -> int:
            return ledger._shell(this.root, command, None, extra, None)[0]  # noqa: SLF001

        with this.reading(command if command in READ_BY else C2):
            return evidence_inputs.observe(this.root, this.resolved, command, tests, clean, stated,
                                           os.environ.get("PATH"), run)[1]

    known = run_of(C3, ["c3.py"])
    named = {entry.get("path") for entry in reader.as_blocks(known.get("files"))}
    check("a file read by a program the test starts, and a module it imports, are inputs",
          "unknown" not in known and {"helper.py", "nested.sh", "deep.txt"} <= named, str(known))
    check("and an empty file is one whether or not it was seen read", "empty.txt" in named,
          str(named))
    check("and a file nothing read is none", "other.txt" not in named, str(named))

    this.plant("made.cache", "made\n")
    os.makedirs(os.path.join(this.root, ".pytest_cache"))
    this.plant(".pytest_cache/last", "c1\n")
    with ledger._locked(os.path.join(this.where, "unused")):  # noqa: SLF001
        unknown: list[tuple[str, reader.Block, str]] = [
            ("a record with no statement that the command is self-contained",
             run_of(C2, ["c2.sh"], ledger.Stated()), "nobody stated"),
            ("evidence over uncommitted work", run_of(C2, ["c2.sh"], clean=False), "uncommitted"),
        ]
    with evidence_inputs._tree_lock(ledger.top(this.root)):  # noqa: SLF001
        unknown.append(("a second observed run in the same tree", run_of(C2, ["c2.sh"]),
                        "another observed run"))
    with _patched(evidence_inputs, FILE_LIMIT=2):
        unknown.append(("a tree over the limit", run_of(C2, ["c2.sh"]), "more than 2 files"))

    def nothing_moved(_watch: evidence_inputs._Watch, _name: str) -> bool:
        return False

    with _patched(evidence_inputs._Watch, _moved=nothing_moved):  # noqa: SLF001
        if this.recorded:
            unknown.append(("a file system that records no read", run_of(C2, ["c2.sh"]),
                            evidence_inputs.UNRECORDED))
    if this.recorded:
        unknown += [
            ("a run that read a file git ignores", run_of("cat c2.sh b.txt made.cache", ["c2.sh"]),
             "made.cache, which git ignores"),
            ("a run that read git's own files", run_of("cat c2.sh b.txt; git log -1", ["c2.sh"]),
             "git's own"),
            ("a run that did not open its test", run_of("cat b.txt", ["c2.sh"]), "did not open"),
            ("a run that read nothing beyond its test", run_of("cat c2.sh", ["c2.sh"]),
             "no file of the tree beyond"),
            ("a run whose cases an earlier run's cache chose",
             run_of("cat c2.sh b.txt .pytest_cache/last # --lf", ["c2.sh"]), "chose its cases"),
        ]
        held = run_of("cat c2.sh b.txt .pytest_cache/last", ["c2.sh"])
        check("a run that only opened that cache keeps its inputs", "unknown" not in held, str(held))
    nested = os.path.join(this.root, "inner.cache")
    os.makedirs(nested)
    plants._git(nested, "init", "-q")  # noqa: SLF001
    plants._git(nested, "-c", "user.name=s", "-c", "user.email=s", "-c",  # noqa: SLF001
                "commit.gpgsign=false", "commit", "-q", "--allow-empty", "-m", "inner")
    unknown.append(("a tree holding another work tree", run_of(C2, ["c2.sh"]),
                    "another work tree"))
    shutil.rmtree(nested)
    this.back_to(ledger.head(this.root))
    base = {**this.now(), "head": ledger.head(this.root)}
    this.change("other.txt", "unrelated\n")
    later = this.later()
    for name, inputs, fragment in unknown:
        why = reader.as_text(inputs.get("unknown"))
        standing = later.standing({**base, "inputs": inputs}, this.now())
        check(f"⛔ {name} is stale after an unrelated commit, and says why",
              fragment in why and standing.unknown == why and not standing.holds
              and "files" not in standing.changed, f"{inputs} {standing}")
        check("  and its record holds to the format", evidence_inputs.malformed(inputs) == "",
              evidence_inputs.malformed(inputs))
    standing = later.standing(base, this.now())
    check("⛔ a record kept with no inputs is stale after an unrelated commit",
          standing.unknown == evidence_inputs.NO_INPUTS, str(standing))
    whole = later.standing({**base, "inputs": known}, this.now())
    check("while the same commit leaves one whose inputs are known standing", whole.holds,
          str(whole))
    for name, inputs in (("no file", {**known, "files": []}),
                         ("a digest that is none", {**known, "listing": "x"}),
                         ("a part left out", {part: held for part, held in known.items()
                                              if part != "programs"}),
                         ("a key of its own", {**known, "extra": 1})):
        check(f"⛔ inputs with {name} are refused", evidence_inputs.malformed(inputs) != "", "")
    for name, stated in (("a key the configuration does not state",
                          ledger.Stated(True, keys=("no.such.key",))),
                         ("a file that is not there", ledger.Stated(True, paths=("gone.txt",)))):
        try:
            answer = str(run_of(C2, ["c2.sh"], stated))
        except ledger.LedgerError:
            answer = ""
        check(f"⛔ {name}, stated as an input, is refused", answer == "", answer)


def qa_cases(check: Check) -> None:
    print("\nOne run for the ledger and the reading, and both at a later commit:")
    with tempfile.TemporaryDirectory() as where:
        this = _Project(where)
        if not this.recorded:
            print(NOT_RUN)
        this.record("c1", ledger.Stated())
        read_off = this.take("c1", C1)
        check("a criterion recorded and then read with the same command here is run once",
              this.runs() == 1 and read_off.get("run_by") == qa.BY_LEDGER
              and read_off.get("state") == PASSING, f"{this.runs()} {read_off}")
        check("and what is stated on the reading holds for that one run",
              "unknown" not in reader.as_block(read_off.get("inputs")), str(read_off.get("inputs")))
        this.record("c1")
        this.forget_runs()
        this.take("c2", C2)
        check("a reading taken first is the ledger's evidence too, by one run",
              this.runs() == 1 and _states(this.ledger_read())["c2"] == ledger.PASSING,
              f"{this.runs()} {this.ledger_read()}")
        this.take("c2", "sh c2.sh again")
        check("another command is run", this.runs() == 2, str(this.runs()))
        this.take("c2", C2)

        first = this.now()["head"]
        this.qa_pass("agent-1", "an empty list shows no note")
        check("the pass confirms both", this.qa_answer()["holds"] is True, str(this.qa_answer()))
        this.forget_runs()
        second = this.change("other.txt", "another\n")
        answer = this.qa_answer()
        judged = reader.as_block(answer.get("critic"))
        shown = reader.as_blocks(answer["criteria"])[0]
        check("after a commit no reading reads, each reading and the pass hold, naming both commits",
              answer["holds"] is True and judged.get("confirmed") is True
              and judged.get("head") == first and judged.get("held_at") == second
              and shown.get("held_from") == first and shown.get("held_at") == second, str(answer))
        check("and nothing was run", this.runs() == 0, str(this.runs()))

        this.change("b.txt", "good\nand more\n")
        answer = this.qa_answer()
        judged = reader.as_block(answer.get("critic"))
        check("⛔ a commit to a file one reading reads refuses it alone, and the pass confirms no "
              "more", answer["open"] == ["c2"] and judged.get("confirmed") is False, str(answer))
        check("and the next pass is owed that criterion alone", judged.get("owed") == ["c2"],
              str(judged))
        withdrawn = str(_asked(this, answer)["withdrawn"])
        check("and the ask is withdrawn over it",
              "criterion c2's reading is stale" in withdrawn and "QA critic's pass" in withdrawn,
              withdrawn)
        this.take("c2", C2)
        check("⛔ an input that changed runs the command again", this.runs() == 1, str(this.runs()))
        check("the reading taken again is still owed a pass",
              reader.as_block(this.qa_answer().get("critic")).get("owed") == ["c2"],
              str(this.qa_answer()))
        third = this.now()["head"]
        this.qa_pass("agent-2")
        answer = this.qa_answer()
        judged = reader.as_block(answer.get("critic"))
        kept = reader.as_block(qa.load(this.bundle, ITEM).get("confirmed"))
        check("a pass over that criterion alone confirms the bundle, beside the earlier one",
              answer["holds"] is True and judged.get("agent") == "agent-2"
              and [one.get("id") for one in reader.as_blocks(kept.get("judged"))] == ["c2"]
              and [one.get("agent") for one in reader.as_blocks(judged.get("earlier"))]
              == ["agent-1"], str(judged))
        check("and a finding the earlier pass kept is still disclosed",
              any("an empty list shows no note" in line for line in qa.disclosed(judged)),
              str(qa.disclosed(judged)))
        none_yet = [one for one in reader.as_blocks(_asked(this, answer)["held_from"])
                    if one.get("id") == "c2"]
        check("a criterion whose evidence was taken at the head is named as held from none",
              none_yet == [], str(none_yet))

        last = this.change("other.txt", "yet another\n")
        answer = this.qa_answer()
        verdict = _asked(this, answer)
        said = str(verdict["summary"])
        check("the ask names each criterion held from an earlier commit, with its own commit",
              verdict["held_from"] == [{"id": "c1", "commit": first}, {"id": "c2", "commit": third}]
              and f"c1 from `{str(first)[:12]}`" in said and f"c2 from `{str(third)[:12]}`" in said,
              f"{last} {verdict}")
        check("and so does the section the change's body carries",
              f"passing, held from {str(first)[:12]}" in _rendered(this, answer),
              _rendered(this, answer))

        for ident, command in (("c1", C1), ("c2", C2)):
            this.record(ident)
            this.take(ident, command)
        this.qa_pass("agent-3")
        answer = this.qa_answer()
        verdict = _asked(this, answer)
        check("an ask whose evidence was all taken at the head names none",
              verdict["held_from"] == [] and "earlier commit" not in str(verdict["summary"])
              and "earlier" not in reader.as_block(answer["critic"]), str(verdict))

        this.change("b.txt", "bad\n")
        this.forget_runs()
        this.record("c2")
        failed_runs = this.runs()
        failing = this.take("c2", C2)
        check("⛔ a failing run is never read off, so the reading runs the command again",
              failing.get("state") == FAILING and this.runs() == failed_runs + 1
              and "run_by" not in failing, f"{this.runs()} {failing}")

        only = qa.load(this.bundle, ITEM)
        only["criteria"] = [{"id": "c1", "reason": "nobody can read it"},
                            {"id": "c2", "reason": "nobody can read it"}]
        qa.save(this.bundle, only)
        this.qa_pass("agent-4")
        at_head = this.qa_answer()["holds"]
        this.change("other.txt", "after the reasons\n")
        check("⛔ a pass that judged reasons alone holds at its own commit and at no other",
              at_head is True and this.qa_answer()["holds"] is False, str(this.qa_answer()))


def _proven(this: _Project) -> proof.Proof:
    return qa.proven_at(this.resolved, [ITEM], this.root, False)[1]


def _rendered(this: _Project, answer: reader.Block) -> str:
    return qa.section([answer], _proven(this))


def _asked(this: _Project, answer: reader.Block) -> reader.Block:
    head = ledger.head(this.root)
    return qa.ask([answer], _proven(this), qa.into("", _rendered(this, answer)), head, head, True)


def self_test() -> int:
    failures = 0

    def check(name: str, ok: bool, detail: str) -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        failures += 0 if ok else 1

    chosen = sys.argv[1:]
    if "--qa" not in chosen:
        ledger_cases(check)
    if "--ledger" not in chosen:
        qa_cases(check)
    print(f"failures: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(self_test())
