from __future__ import annotations

import contextlib
import functools
import io
import json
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
import merge_policy  # noqa: E402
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


@contextlib.contextmanager
def _variable(name: str, value: str) -> Iterator[None]:
    before = os.environ.get(name)
    os.environ[name] = value
    try:
        yield
    finally:
        if before is None:
            del os.environ[name]
        else:
            os.environ[name] = before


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
        _unknowns(this, check)
    _runs(check)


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


def _runs(check: Check) -> None:
    with tempfile.TemporaryDirectory() as where:
        this = _Project(where)
        first = this.change("c2.sh", "rm -f other.txt\ngrep -q good b.txt && echo executed 1\n")
        said = ""
        try:
            this.record("c2")
        except ledger.LedgerError as error:
            said = str(error)
        check("⛔ a run that removes a tracked file is refused in words",
              "changed while the command ran" in said, said)
        this.back_to(first)

        with _variable("MJ_WITHHELD", "1"):
            this.change("b.txt", "bad\n")
            this.change("c2.sh", 'case "x$MJ_WITHHELD" in x) echo executed 0; exit 0;; esac\n'
                                 "grep -q good b.txt && echo executed 1\n")
            entry = this.record("c2")
            check("⛔ a run that executed nothing for want of a withheld variable is no pass",
                  entry.get("state") == ledger.FAILING, str(entry))
            once = os.path.join(this.where, "once")
            this.change("c2.sh", f"echo c2 >> '{this.counted}'\n"
                                 f"if [ -e '{once}' ]; then echo done; "
                                 f"else : > '{once}'; echo chance; exit 1; fi\n")
            ledger.classify(this.path, ITEM, "c2", ledger.CHECK_FORM, C2, "the suite")
            this.forget_runs()
            entry = this.record("c2")
            withheld = reader.as_block(reader.as_block(entry.get("evidence")).get("withheld"))
            shown = reader.as_block(this.ledger_read()["c2"].get("withheld"))
            check("⛔ a red run before the one kept stays in the evidence, and the answer shows it",
                  this.runs() == 2 and withheld.get("status") == 1
                  and "chance" in str(withheld.get("output")) and shown.get("status") == 1,
                  str(entry))
            this.record("c2")
            check("and the next record of that command runs it once", this.runs() == 3,
                  str(this.runs()))

    with tempfile.TemporaryDirectory() as where:
        this = _Project(where)
        link = os.path.join(this.root, "current")
        this.plant(".gitignore", "current\n")
        os.symlink("b.txt", link)
        this.change("c2.sh", "grep -q good current && echo executed 1\n")
        this.record("c2")
        os.remove(link)
        os.symlink("other.txt", link)
        this.change("a.txt", "two\nthree\n")
        read = this.ledger_read()["c2"]
        check("⛔ a run that read through a link git ignores is stale after any commit, and says so",
              read.get("reading") == ledger.STALE
              and "a link git ignores" in str(read.get("inputs_unknown")), str(read))

    with tempfile.TemporaryDirectory() as where:
        this = _Project(where)
        this.set_config('inherits: ["PATH", "HOME", "TMPDIR"]', 'inherits: ["HOME"]')
        tools = os.path.join(this.where, "bin")
        os.makedirs(tools)
        fake = os.path.join(tools, "sh")
        with open(fake, "w", encoding="utf-8") as handle:
            handle.write("#!/bin/sh\nexit 9\n")
        os.chmod(fake, 0o755)
        with _variable("PATH", tools + os.pathsep + os.environ["PATH"]):
            entry = this.record("c2")
            inputs = reader.as_block(reader.as_block(entry.get("evidence")).get("inputs"))
            named = [one.get("path") for one in reader.as_blocks(inputs.get("programs"))]
            check("⛔ the program bound is the one the run found, where PATH is withheld",
                  entry.get("state") == ledger.PASSING and bool(named)
                  and os.path.realpath(fake) not in named, str(entry))
            this.change("other.txt", "another\n")
            check("and it still holds at a later commit",
                  this.ledger_read()["c2"].get("reading") == ledger.PASSING,
                  str(this.ledger_read()))


def _both(where: str) -> _Project:
    this = _Project(where)
    for ident, command in (("c1", C1), ("c2", C2)):
        this.record(ident)
        this.take(ident, command)
    return this


def _kept_apart(check: Check) -> None:
    with tempfile.TemporaryDirectory() as where:
        this = _both(where)
        this.qa_pass("agent-1")
        ledger.classify(this.path, ITEM, "c2", ledger.CHECK_FORM, "sh c2.sh -v", "the suite")
        this.change("other.txt", "another\n")
        answer = this.qa_answer()
        refused = reader.as_blocks(answer.get("refused"))
        check("⛔ a change to one command alone makes that criterion alone stale, naming it",
              [one.get("id") for one in refused] == ["c2"]
              and "command was changed" in str(refused[0].get("why"))
              and _states(this.ledger_read()) == {"c1": ledger.PASSING, "c2": ledger.STATED},
              str(answer))
        this.record("c2")
        refused = reader.as_blocks(this.qa_answer().get("refused"))
        check("⛔ and it stays stale once the ledger holds passing evidence of the new command",
              _states(this.ledger_read()) == {"c1": ledger.PASSING, "c2": ledger.PASSING}
              and [one.get("id") for one in refused] == ["c2"]
              and "command was changed" in str(refused[0].get("why")), str(refused))

    with tempfile.TemporaryDirectory() as where:
        this = _both(where)
        this.qa_pass("agent-1")
        this.change("a.txt", "broken\n")
        ledger.uncover(this.path, ITEM, "c1", "nobody can read it")
        judged = reader.as_block(this.qa_answer().get("critic"))
        check("⛔ a criterion the ledger stands uncovered after the pass is owed the next one",
              judged.get("owed") == ["c1"], str(judged))

    with tempfile.TemporaryDirectory() as where:
        this = _Project(where)
        this.take("c1", C1)
        qa.uncover(this.bundle, ITEM, "c2", "no page shows it", ledger.load(this.path, ITEM))
        this.qa_pass("agent-1")
        this.change("other.txt", "another\n")
        check("a reason holds with the pass while a reading that pass judged holds",
              this.qa_answer()["holds"] is True, str(this.qa_answer()))
        this.change("a.txt", "two\nthree\n")
        judged = reader.as_block(this.qa_answer().get("critic"))
        check("⛔ and is owed the next pass once none of them does",
              judged.get("owed") == ["c1", "c2"], str(judged))

    with tempfile.TemporaryDirectory() as where:
        this = _both(where)
        this.qa_pass("agent-1", "an empty list shows no note")
        this.change("b.txt", "good\nand more\n")
        this.take("c2", C2)
        one = this.qa_pass("agent-2")
        two = this.qa_pass("agent-2")
        check("⛔ a pass recorded again judges no more than it did, beside the earlier one",
              two.get("judged") == one.get("judged") and two.get("earlier") == one.get("earlier")
              and "earlier" in two, str(two))

    with tempfile.TemporaryDirectory() as where:
        this = _Project(where)
        beside = os.path.join(this.where, "beside.txt")
        Path(beside).write_text("good\n", encoding="utf-8")
        this.change("c2.sh", f"echo c2 >> '{this.counted}'\ncat b.txt '{beside}'; echo executed 1\n")
        this.record("c2")
        Path(beside).write_text("bad\n", encoding="utf-8")
        this.forget_runs()
        reading = this.take("c2", C2, ledger.Stated(True, paths=(beside,)))
        check("⛔ a file stated on the reading that the ledger's run is not shown to have read "
              "runs the command again",
              this.runs() == 1 and "bad" in str(reading.get("output")), str(reading))

    with tempfile.TemporaryDirectory() as where:
        this = _Project(where)

        def full(_path: str, _ledger: reader.Block) -> None:
            raise OSError("no space left")

        this.record("c1")
        this.take("c1", C1)
        kept = qa.load(this.bundle, ITEM)
        failed = False
        with mock.patch.object(ledger, "save", full):
            try:
                this.take("c2", C2)
            except OSError:
                failed = True
        check("⛔ a ledger that cannot be written leaves no reading behind",
              failed and qa.load(this.bundle, ITEM) == kept, str(qa.load(this.bundle, ITEM)))

    with tempfile.TemporaryDirectory() as where:
        this = _both(where)
        this.set_config("\ncritics: 1", "\ncritics: 2")
        check("evidence taken at this commit is held from none where only the configuration moved",
              qa.held_from(this.qa_answer()) == [] and this.qa_answer()["refused"] == [],
              str(this.qa_answer()))
        this.set_config("\ncritics: 2", "\ncritics: 1")
        this.qa_pass("agent-1")
        tools = os.path.join(this.where, "bin")
        os.makedirs(tools)
        shutil.copy(shutil.which("sh") or "/bin/sh", os.path.join(tools, "sh"))
        answer = qa.read(qa.load(this.bundle, ITEM), ledger.load(this.path, ITEM), this.now(),
                         ledger.Later(this.root, this.resolved, tools))
        check("a pass at this state is confirmed whatever a later program would be",
              reader.as_block(answer.get("critic")).get("confirmed") is True, str(answer))
        this.change("b.txt", "good\nand more\n")
        this.take("c2", C2)
        this.qa_pass("agent-2")
        answer = qa.read(qa.load(this.bundle, ITEM), ledger.load(this.path, ITEM), this.now(),
                         ledger.Later(this.root, this.resolved, tools))
        check("⛔ the section names the criteria no pass covers, where the newest pass is of this state",
              "does not cover criteria c1" in _rendered(this, answer), _rendered(this, answer))


FLAG = "the notes name a flag nothing has"


def _doc(this: _Project, agent: str, *words: str) -> reader.Block:
    found: list[reader.Value] = [{
        "id": f"f{at + 1}", "claim": FLAG, "where": "other.txt", "firing": False,
        "dormancy": "nobody has read the notes",
        "probe": {"command": f"grep -q -e {word} other.txt", "expect_exit": 0}}
        for at, word in enumerate(words)]
    return {"format": critic.FORMAT, "use": "qa", "agent": agent, "head": ledger.head(this.root),
            "findings": found}


def _confirm(this: _Project, document: reader.Block) -> reader.Block:
    copied: object = json.loads(json.dumps(document))
    return qa.confirm(this.bundle, ITEM, this.root, ledger.config_digest(this.resolved),
                      critic.reproduce(reader.as_block(reader.as_value(copied)), this.root),
                      item_ledger=ledger.load(this.path, ITEM), later=this.later())


def _refusal(call: Callable[[], object]) -> str:
    try:
        return f"held: {call()}"
    except qa.QAError as error:
        return f"refused: {error}"


def _dormant_held(check: Check) -> None:
    with tempfile.TemporaryDirectory() as where:
        this = _both(where)
        this.change("other.txt", "--fast\n")
        first = _doc(this, "agent-1", "--fast")
        _confirm(this, first)
        this.change("other.txt", "--fast, and more\n")
        this.forget_runs()
        answer = this.qa_answer()
        check("⛔ a pass that still holds keeps the ask back for the dormant finding it keeps",
              answer["holds"] is True and FLAG in str(_asked(this, answer)["withdrawn"]), str(answer))
        replaced = _refusal(lambda: _confirm(this, _doc(this, "agent-9")))
        check("⛔ and no other pass is confirmed in its place", "would drop them" in replaced, replaced)
        this.change("other.txt", "nothing\n")
        stood = _confirm(this, first)
        verdict = _asked(this, this.qa_answer())
        check("the fix of a file no reading reads is confirmed over the same findings, with nothing run",
              [one.get("id") for one in reader.as_blocks(stood.get("fixed"))] == ["f1"]
              and this.runs() == 0 and FLAG not in str(verdict["withdrawn"])
              and FLAG in str(verdict["disclosed"]), f"{this.runs()} {stood} {verdict}")

    with tempfile.TemporaryDirectory() as where:
        this = _both(where)
        this.change("other.txt", "--fast --mode\n")
        first = _doc(this, "agent-1", "--fast")
        _confirm(this, first)
        this.change("b.txt", "good\nand more\n")
        this.take("c2", C2)
        second = _doc(this, "agent-2", "--mode")
        _confirm(this, second)
        withdrawn = str(_asked(this, this.qa_answer())["withdrawn"])
        check("⛔ a dormant finding of the earlier pass and one of the newest each keep the ask back",
              withdrawn.count(FLAG) == 2, withdrawn)
        verdict_of = merge_policy.bundle_reading(
            {**this.qa_answer(), "holds": True}, qa.load(this.bundle, ITEM), "h", "h", [ITEM])
        check("⛔ and the merge policy refuses both", "f1, f1" in str(verdict_of.get("why")),
              str(verdict_of))
        settle = functools.partial(qa.settle, this.bundle, ITEM, "leave it", "the review", "the person",
                                   "f1", this.root, qa._standing_here(  # noqa: SLF001
                                       this.resolved, this.root, ITEM))
        unnamed = _refusal(settle)
        check("⛔ an answer to an id two passes keep is refused until its pass is named",
              "--pass" in unnamed, unnamed)
        settle(of_pass=critic.claims_digest(first)[:12])
        left = _confirm(this, first)
        withdrawn = str(_asked(this, this.qa_answer())["withdrawn"])
        check("the person leaves the finding of a pass held from an earlier commit",
              [one.get("id") for one in reader.as_blocks(left.get("answered"))] == ["f1"]
              and withdrawn.count(FLAG) == 1, f"{left} {withdrawn}")
        check("⛔ and that pass covers only what it judged, the other beside it",
              [one.get("id") for one in reader.as_blocks(left.get("judged"))] == ["c1"]
              and [[held.get("id") for held in reader.as_blocks(one.get("judged"))]
                   for one in reader.as_blocks(left.get("earlier"))] == [["c2"]], str(left))
        this.change("other.txt", "nothing\n")
        this.forget_runs()
        _confirm(this, second)
        verdict = _asked(this, this.qa_answer())
        check("each pass is confirmed again over its own findings, and nothing is run",
              FLAG not in str(verdict["withdrawn"]) and this.runs() == 0
              and str(verdict["disclosed"]).count(FLAG) == 2, str(verdict))

    with tempfile.TemporaryDirectory() as where:
        this = _both(where)
        this.change("other.txt", "--fast\n")
        first = _doc(this, "agent-1", "--fast")
        _confirm(this, first)
        this.change("b.txt", "good\nand more\n")
        this.change("other.txt", "nothing\n")
        early = _refusal(lambda: _confirm(this, first))
        check("⛔ a reading the fix made stale is taken again first", "taken again first" in early, early)
        this.take("c2", C2)
        this.forget_runs()
        _confirm(this, first)
        answer = this.qa_answer()
        check("and then the pass covers it and the one that held, with no critic and nothing run",
              answer["holds"] is True and this.runs() == 0
              and FLAG not in str(_asked(this, answer)["withdrawn"]), str(answer))


def _not_admitted(check: Check) -> None:
    with tempfile.TemporaryDirectory() as where:
        this = _both(where)
        first = _doc(this, "agent-1")
        _confirm(this, first)
        this.take("c2", "sh c2.sh again")
        _confirm(this, first)
        judged = reader.as_block(this.qa_answer().get("critic"))
        check("⛔ a pass recorded again at its commit does not cover a reading taken after it",
              judged.get("owed") == ["c2"], str(judged))

    with tempfile.TemporaryDirectory() as where:
        this = _both(where)
        head = this.change("other.txt", "--fast\n")
        first = _doc(this, "agent-1", "--fast")
        _confirm(this, {key: value for key, value in first.items() if key != "agent"})
        named = _refusal(lambda: _confirm(this, first))
        check("a pass recorded before its critic was named is recorded again with the name",
              named.startswith("held"), named)
        other = _refusal(lambda: _confirm(this, _doc(this, "agent-1")))
        check("⛔ other findings under the same critic's name do not replace the ones that wait",
              "would drop them" in other, other)
        this.plant("other.txt", "nothing\n")
        for ident, command in (("c1", C1), ("c2", C2)):
            this.take(ident, command)
        _refusal(lambda: _confirm(this, first))
        this.back_to(head)
        judged = reader.as_block(this.qa_answer().get("critic"))
        check("⛔ a pass confirmed over uncommitted work holds nowhere else",
              judged.get("confirmed") is False, str(judged))

    with tempfile.TemporaryDirectory() as where:
        this = _Project(where)
        for ident in ("c1", "c2"):
            qa.uncover(this.bundle, ITEM, ident, "nobody can read it", ledger.load(this.path, ITEM))
        first = _doc(this, "agent-1")
        _confirm(this, first)
        this.change("a.txt", "broken\n")
        carried = _refusal(lambda: _confirm(this, first))
        check("⛔ a pass over reasons alone is not carried to a later commit by recording it again",
              carried.startswith("refused"), carried)

    with tempfile.TemporaryDirectory() as where:
        this = _both(where)
        this.change("other.txt", "--fast\n")
        first = _doc(this, "agent-1", "--fast")
        _confirm(this, first)
        this.change("b.txt", "good\nand more\n")
        this.take("c2", C2)
        firing: reader.Block = {**_doc(this, "agent-2"), "findings": [{
            "id": "f1", "claim": "b is wrong", "where": "b.txt", "firing": True,
            "probe": {"command": "true", "expect_exit": 0}}]}
        _refusal(lambda: _confirm(this, firing))
        waits = _refusal(lambda: _confirm(this, first))
        check("⛔ after a refused pass the earlier one is not confirmed again", "refused since" in waits,
              waits)
        this.change("b.txt", "good\nand yet more\n")
        this.take("c2", C2)
        _confirm(this, _doc(this, "agent-3"))
        this.change("other.txt", "nothing\n")
        stood = _refusal(lambda: _confirm(this, first))
        check("until a pass confirmed after that refusal stands beside it",
              stood.startswith("held") and FLAG not in str(
                  _asked(this, this.qa_answer())["withdrawn"]), stood)


def qa_cases(check: Check) -> None:
    _kept_apart(check)
    _dormant_held(check)
    _not_admitted(check)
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
    proven = _proven(this)
    return qa.ask([answer], proven, qa.write_into("", qa.sections([answer], proven)), head, head,
                  True)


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
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, self_test))
