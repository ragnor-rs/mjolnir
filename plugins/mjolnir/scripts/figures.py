#!/usr/bin/env python3
"""Read a deploy's check figures, and lower an outcome only where a bound says so.

The rule is `plugins/mjolnir/config/schema.md § 33 → A check's figures, and the
bound that lets one decide anything`, which states it. It is not restated here.
⛔ What this file performs:

  every figure a target's `figures` entry names comes back with its value, or
  as **unread** with the reason -- a command that exited non-zero, a line the
  grammar cannot read, one name printed twice, or a figure nobody printed;

  a figure **with a bound** lowers the outcome handed for its check -- `passed`
  to `failed` outside the bound, `passed` to `unread` where the figure is unread
  -- and **no figure without one decides anything**.

⛔ Every value is **read from the configuration**: which checks carry figures,
the command printing each check's figures, the figures expected and the bounds.
No runner, report format or project appears in this file; the command is the
project's own and this file reads only its output, in the form § 33 states.

⚠️ **The commands run through a shell, at the target's code root**, for the
reason `executed.py` gives for § 16's: the contract is a command ending in
whatever turns a runner's output into the stated form, which is a pipeline, and
it is the project's own configuration -- the same trust as `host.checks`.

Usage:
    figures.py --target NAME [--reading CHECK=OUTCOME ...] [--skills-root DIR]
                                read that target's figures and print them with
                                the outcomes to hand to `config.py --advance-for`
    figures.py --self-test      assert each rule reddens on its planted
                                violation and reads real commands, then stop
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Protocol, TypedDict, Union

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader of the surface

UNREAD = reader.ADVANCE_UNREPORTED
PASSED = reader.ADVANCE_RELEASES
FAILED = reader.ADVANCE_DEFAULT_HOLDS

Value = reader.Value
Block = reader.Block


class Figure(TypedDict):
    """One figure as `judge` reports it."""

    check: str
    figure: str
    value: float | None
    unread_because: str | None
    bound: Block | None
    decides: bool


class Verdict(TypedDict):
    """§ 33's verdict over one target's figures, as `judge` hands it back."""

    target: Value
    figures: list[Figure]
    readings: dict[str, str]
    report: list[str]


class _Rooted(Protocol):
    """One root's reading of a loaded configuration."""

    @property
    def code_root(self) -> str: ...


class _Configured(Protocol):
    """The readings `read` takes of a loaded configuration."""

    @property
    def code_root(self) -> str: ...

    def get(self, path: str, default: Value = None) -> Value: ...

    def root(self, key: str) -> _Rooted: ...


KEPT = "figures"


class Unreadable(Exception):
    """A command's figures could not be read, with the reason."""


Printed = dict[str, Union[dict[str, float], Unreadable]]


def run_command(command: str, root: str) -> str:
    """The command's standard output, or `Unreadable` naming why there is none.

    ⚠️ **A non-zero exit refuses the reading**: a verification that failed may
    have printed figures about the part it reached, and reporting them as the
    check's figures would report a number about a run nobody finished.
    """
    try:
        done = subprocess.run(
            command,
            shell=True,
            cwd=root,
            capture_output=True,
            text=True,
            errors="replace",
            check=False,
        )
    except OSError as exc:
        raise Unreadable(f"the command could not be run: {exc}") from exc
    if done.returncode != 0:
        raise Unreadable(f"the command exited {done.returncode}")
    return done.stdout


def parse(output: str) -> dict[str, float]:
    """`<name> <number>` lines into one mapping, or `Unreadable`.

    ⛔ **A line the grammar cannot read refuses the whole output**, and so does
    one name printed twice: a line nobody can parse may be the figure, and two
    values for one name leave which of them is the figure undefined.
    """
    figures: dict[str, float] = {}
    for number, line in enumerate(output.splitlines(), start=1):
        text = line.strip()
        if not text:
            continue
        match = reader.FIGURE_LINE.fullmatch(text)
        if match is None:
            raise Unreadable(
                f"line {number} is not `<name> <number>`: {text[:80]!r}"
            )
        name, value = match.group(1), match.group(2)
        if name in figures:
            raise Unreadable(f"line {number} prints {name!r} a second time")
        # ⚠️ An interpreter that limits integer conversion raises on a figure
        # longer than its limit; that is a figure nobody could read, and it is
        # reported as one rather than as a traceback.
        try:
            figures[name] = float(value) if "." in value else int(value)
        except ValueError as exc:
            raise Unreadable(f"line {number} carries a number this interpreter "
                             f"cannot convert: {exc}") from exc
    return figures


def _limit(bound: Block, key: str) -> Optional[float]:
    """A bound's `min` or `max` where it states a number there."""
    stated = bound.get(key)
    return stated if isinstance(stated, (int, float)) else None


def outside(value: float, bound: Block) -> bool:
    """Whether a value falls outside a bound's `min` and `max`, both inclusive."""
    low, high = _limit(bound, "min"), _limit(bound, "max")
    return (low is not None and value < low) or (
        high is not None and value > high
    )


def judge(entry: Block, readings: dict[str, str], printed: Printed) -> Verdict:
    """§ 33's verdict over one target's figures.

    `printed` maps each `figures` entry's check to what its command printed,
    or to the `Unreadable` it raised. ⛔ **A bound only ever lowers an outcome**,
    and a check handed no outcome is handed none still.
    """
    figures: list[Figure] = []
    out = dict(readings)
    report: list[str] = []
    for block in reader.as_blocks(entry.get(reader.FIGURES)):
        check = reader.as_text(block["check"])
        got = printed[check]
        failure = str(got) if isinstance(got, Unreadable) else None
        values: dict[str, float] = {} if isinstance(got, Unreadable) else got
        bounds = {
            reader.as_text(bound["figure"]): bound
            for bound in reader.as_blocks(block.get(reader.FIGURE_BOUNDS))
        }
        names = reader.as_texts(block["names"])
        lowered_to: str | None = None
        for name in names:
            value = values.get(name)
            bound = bounds.get(name)
            if value is None:
                why = failure or "the command did not print it"
                state = UNREAD
            else:
                why = None
                state = "outside" if bound and outside(value, bound) else "read"
            figures.append({
                "check": check,
                "figure": name,
                "value": value,
                "unread_because": why,
                "bound": {k: v for k, v in (bound or {}).items() if k != "figure"} or None,
                "decides": bound is not None,
            })
            if bound is None:
                continue
            if state == "outside":
                lowered_to = FAILED
            elif state == UNREAD and lowered_to is None:
                lowered_to = UNREAD
        for name, value in values.items():
            if name not in names:
                figures.append({
                    "check": check, "figure": name, "value": value,
                    "unread_because": None, "bound": None, "decides": False,
                })
        if lowered_to and out.get(check) == PASSED:
            out[check] = lowered_to
            report.append(
                f"{check!r} was handed `passed` and a bounded figure reads "
                + ("outside its bound" if lowered_to == FAILED else "unread")
                + f", so it is handed on as `{lowered_to}` (§ 33)."
            )
        elif lowered_to and check not in out:
            report.append(
                f"{check!r} has a bounded figure reading "
                + ("outside its bound" if lowered_to == FAILED else "unread")
                + " and was handed no outcome; it is handed none still, which "
                "`--advance-for` reads as `unread` (§ 33)."
            )
        if failure:
            report.append(f"{check!r}: every figure is unread, because {failure}.")
    if not entry.get(reader.FIGURES):
        report.append(
            f"The target {entry.get('name')!r} states no `figures`, so no figure is "
            "read and every outcome is handed on as it came (§ 33) -- which says "
            "nothing about whether a check reported any."
        )
    return {
        "target": entry.get("name"),
        "figures": figures,
        "readings": out,
        "report": report,
    }


def _where_kept(root: str) -> Path | None:
    common = reader.common_directory(root)
    return Path(common) / "mjolnir" / "records" / KEPT if common else None


def keep(verdict: Verdict, root: str) -> str | None:
    import _hand_back_store as hand_backs  # noqa: PLC0415 -- its locked monthly append

    try:
        where = _where_kept(root)
        if where is None:
            return "the code root is in no repository"
        head = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True,
                              text=True, check=False)
        at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        lines: list[dict[str, object]] = [
            {"at": at, "target": verdict["target"], "commit": head.stdout.strip(),
             "check": one["check"], "figure": one["figure"], "value": one["value"],
             "bound": one["bound"]} for one in verdict["figures"]]
        return None if hand_backs._append(where, lambda _read: lines) else "its log is held"
    except Exception as exc:  # noqa: BLE001 -- keeping a figure never changes what it decides
        return type(exc).__name__


def _root_of(config: _Configured, target: str) -> str:
    entry = next(e for e in reader.as_blocks(config.get("deploy")) if e.get("name") == target)
    return (config.root(reader.as_text(entry["code_root"])).code_root
            if entry.get("code_root") else config.code_root)


def read(
    config: _Configured, target: str, readings: dict[str, str], grouping: str | None = None
) -> Verdict:
    """Run the target's figure commands at its code root and judge them.

    `grouping` is the grouping value the go named, placed where a `reads` states
    `{deploy:grouping}` and refused by the reader's own rule (§ 33).
    """
    stated = [
        e for e in reader.as_list(config.get("deploy"))
        if isinstance(e, dict) and e.get("name") == target
    ]
    if not stated:
        raise reader.ConfigError(
            "deploy", f"names no target {target!r} (§ 33), so there are no figures to read."
        )
    entry = stated[0]
    for name, outcome in readings.items():
        if outcome not in reader.ADVANCE_OUTCOMES:
            raise reader.ConfigError(
                f"deploy[{target}].{reader.FIGURES}",
                f"was handed {outcome!r} for {name!r}; the outcomes § 33 states are "
                f"{' | '.join(reader.ADVANCE_OUTCOMES)}.",
            )
    root = _root_of(config, target)
    value = reader._grouping_word(target, entry, grouping)
    printed: Printed = {}
    for block in reader.as_blocks(entry.get(reader.FIGURES)):
        check = reader.as_text(block["check"])
        command = reader._place_grouping(
            reader.as_text(block["reads"]), value, f"deploy[{target}].{reader.FIGURES}.{block['check']}"
        )
        try:
            printed[check] = parse(run_command(command, root))
        except Unreadable as exc:
            printed[check] = exc
    return judge(entry, readings, printed)


# --------------------------------------------------------------------------
# Self-test
# --------------------------------------------------------------------------


def _self_test() -> int:
    failures: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}")
        if not ok:
            failures.append(f"{name}: {detail}")

    def entry(**block: Value) -> Block:
        base: Block = {"check": "smoke", "reads": "unused", "names": ["cases", "score"]}
        base.update(block)
        return {"name": "staging", reader.FIGURES: [base]}

    print("§ 33, the figure line's grammar:")
    check("two figures, an integer and a decimal, are read",
          parse("cases 12\nscore 0.75\n") == {"cases": 12, "score": 0.75})
    check("blank lines are read as nothing", parse("\ncases 3\n\n") == {"cases": 3})
    for label, text in (
        ("a line with no number refuses the output", "cases twelve\n"),
        ("a line with two numbers refuses the output", "cases 1 2\n"),
        ("a name of two words refuses the output", "case count 3\n"),
        ("one name printed twice refuses the output", "cases 1\ncases 2\n"),
    ):
        try:
            parse(text)
        except Unreadable:
            check(label, True)
        else:
            check(label, False, "read")
    # ⚠️ Answered both ways on purpose: an interpreter with no conversion limit
    # reads the figure, and one with a limit must refuse it rather than raise.
    huge = "9" * 5000
    try:
        read_huge = parse(f"cases {huge}\n") == {"cases": int(huge)}
    except Unreadable:
        read_huge = True
    except ValueError:
        read_huge = False
    check("a figure longer than the interpreter converts is unread, never a crash",
          read_huge, "raised ValueError")

    print("\n§ 33, what a figure does to an outcome:")
    plain = judge(entry(), {"smoke": "passed"}, {"smoke": {"cases": 0, "score": 0.1}})
    check("no figure without a bound decides anything, even zero cases",
          plain["readings"] == {"smoke": "passed"}, f"{plain['readings']}")
    check("every named figure is reported with its value",
          [(f["figure"], f["value"]) for f in plain["figures"]]
          == [("cases", 0), ("score", 0.1)], f"{plain['figures']}")
    missing = judge(entry(), {"smoke": "passed"}, {"smoke": {"cases": 4}})
    unread = [f for f in missing["figures"] if f["value"] is None]
    check("a named figure the command did not print is reported unread, with why",
          bool(len(unread) == 1 and unread[0]["figure"] == "score"
               and unread[0]["unread_because"]), f"{missing['figures']}")
    extra = judge(entry(), {}, {"smoke": {"cases": 4, "score": 1, "flaky": 2}})
    check("a printed figure the entry does not name is reported and decides nothing",
          any(f["figure"] == "flaky" and not f["decides"] for f in extra["figures"]),
          f"{extra['figures']}")
    refused = judge(entry(), {"smoke": "passed"}, {"smoke": Unreadable("the command exited 2")})
    check("an unreadable command leaves every named figure unread with its reason",
          all(f["value"] is None and "exited 2" in (f["unread_because"] or "")
              for f in refused["figures"]), f"{refused['figures']}")

    bounded = entry(bounds=[{"figure": "cases", "min": 10}])
    low = judge(bounded, {"smoke": "passed"}, {"smoke": {"cases": 3, "score": 1}})
    check("a passed check whose bounded figure is below its min is handed on failed",
          low["readings"]["smoke"] == FAILED, f"{low['readings']}")
    high = judge(entry(bounds=[{"figure": "score", "max": 0.5}]), {"smoke": "passed"},
                 {"smoke": {"cases": 3, "score": 0.9}})
    check("a passed check whose bounded figure is above its max is handed on failed",
          high["readings"]["smoke"] == FAILED, f"{high['readings']}")
    inside = judge(bounded, {"smoke": "passed"}, {"smoke": {"cases": 10, "score": 1}})
    check("a bounded figure on its bound keeps the outcome",
          inside["readings"]["smoke"] == PASSED, f"{inside['readings']}")
    gone = judge(bounded, {"smoke": "passed"}, {"smoke": {"score": 1}})
    check("a passed check whose bounded figure is unread is handed on unread",
          gone["readings"]["smoke"] == UNREAD, f"{gone['readings']}")
    kept = judge(bounded, {"smoke": "skipped"}, {"smoke": {"cases": 3}})
    check("a bound never changes an outcome that was not passed",
          kept["readings"]["smoke"] == "skipped", f"{kept['readings']}")
    unhanded = judge(bounded, {}, {"smoke": {"cases": 3}})
    check("a check handed no outcome is handed none still",
          "smoke" not in unhanded["readings"], f"{unhanded['readings']}")
    both = judge(entry(bounds=[{"figure": "cases", "min": 1},
                               {"figure": "score", "min": 0.5}]),
                 {"smoke": "passed"}, {"smoke": {"cases": 5}})
    check("one bounded figure unread and another inside lowers to unread",
          both["readings"]["smoke"] == UNREAD, f"{both['readings']}")
    worse = judge(entry(bounds=[{"figure": "cases", "min": 10},
                                {"figure": "score", "min": 0.5}]),
                  {"smoke": "passed"}, {"smoke": {"cases": 5}})
    check("a figure outside its bound outweighs another that is unread",
          worse["readings"]["smoke"] == FAILED, f"{worse['readings']}")
    other = judge(bounded, {"smoke": "passed", "e2e": "passed"}, {"smoke": {"cases": 1}})
    check("a bound lowers its own check and no other",
          other["readings"]["e2e"] == PASSED, f"{other['readings']}")
    none = judge({"name": "staging"}, {"smoke": "passed"}, {})
    check("a target stating no figures hands every outcome on as it came, and says so",
          none["readings"] == {"smoke": "passed"} and none["figures"] == []
          and any("states no `figures`" in line for line in none["report"]),
          f"{none}")

    print("\n§ 33, real commands run in a directory this suite builds:")
    with tempfile.TemporaryDirectory() as root:
        with open(os.path.join(root, "report.txt"), "w", encoding="utf-8") as handle:
            handle.write("cases 42\nscore 0.9\n")
        check("a command reading a file at the root it runs in is read",
              parse(run_command("cat report.txt", root)) == {"cases": 42, "score": 0.9})
        try:
            run_command("cat report.txt; exit 3", root)
        except Unreadable as exc:
            check("a command exiting non-zero is unread, whatever it printed",
                  "exited 3" in str(exc), str(exc))
        else:
            check("a command exiting non-zero is unread, whatever it printed", False, "read")

        scratch = root

        class _Loaded:
            """The readings `read` takes of a loaded configuration; no entry
            here states a `code_root`, so `root` answers with this one."""
            code_root = scratch

            def root(self, key: str) -> _Rooted:
                return self

            def get(self, path: str, default: Value = None) -> Value:
                return [{"name": "staging", reader.FIGURES: [{
                    "check": "smoke", "reads": "cat report.txt",
                    "names": ["cases", "score"],
                    reader.FIGURE_BOUNDS: [{"figure": "cases", "min": 100}],
                }]}] if path == "deploy" else None

        whole = read(_Loaded(), "staging", {"smoke": "passed"})
        check("a target's own command is run at its code root and its bound applied",
              whole["readings"] == {"smoke": FAILED}
              and [f["value"] for f in whole["figures"]] == [42, 0.9], f"{whole}")
        try:
            read(_Loaded(), "staging", {"smoke": "green"})
        except reader.ConfigError:
            check("an outcome outside § 33's table is refused rather than read", True)
        else:
            check("an outcome outside § 33's table is refused rather than read", False, "read")

        # ⛔ The grouping value the go named reaches a figure command as it reaches
        # every other command the target states (§ 33).
        with open(os.path.join(root, "report-5.7.txt"), "w", encoding="utf-8") as handle:
            handle.write("cases 7\n")

        class _Grouped(_Loaded):
            def get(self, path: str, default: Value = None) -> Value:
                return [{"name": "staging", "grouping": "a-release", reader.FIGURES: [{
                    "check": "smoke", "reads": "cat report-{deploy:grouping}.txt",
                    "names": ["cases"],
                }]}] if path == "deploy" else None

        grouped = read(_Grouped(), "staging", {"smoke": "passed"}, "5.7")
        check("a figure command is handed the grouping value the go named",
              [f["value"] for f in grouped["figures"]] == [7], f"{grouped}")
        try:
            read(_Grouped(), "staging", {"smoke": "passed"})
        except reader.ConfigError as exc:
            check("one placing it with no value handed is refused rather than run",
                  "deploy:grouping" in str(exc), str(exc))
        else:
            check("one placing it with no value handed is refused rather than run",
                  False, "read")

    print()
    print("§ 61, a figure is kept for the review:")
    import _hand_back_store as hand_backs  # noqa: PLC0415 -- the suite's reading of what was kept
    with tempfile.TemporaryDirectory() as scratch:
        subprocess.run(["git", "init", "-q", scratch], check=True)
        verdict = judge(entry(bounds=[{"figure": "cases", "min": 10}]), {},
                        {"smoke": {"cases": 12}})
        why = keep(verdict, scratch)
        where = Path(scratch, ".git", "mjolnir", "records", KEPT)
        lines = hand_backs.events(where)[0]
        check("each figure is kept with its bound, one nobody printed as unread",
              why is None and [(one.get("figure"), one.get("value"), one.get("bound"))
                               for one in lines]
              == [("cases", 12, {"min": 10}), ("score", None, None)], f"{why} {lines}")
        shutil.rmtree(where)
        where.write_text("", encoding="utf-8")
        check("a store that cannot be written is said and raises nothing",
              keep(verdict, scratch) is not None)
    if failures:
        print(f"{len(failures)} failure(s):")
        for failure in failures:
            print(f"  - {failure}")
        return 1
    print("every check passed")
    return 0


class _Arguments:
    """What `main`'s parser hands back, an attribute per argument."""

    target: str | None
    reading: list[str]
    grouping_value: str | None
    skills_root: str
    self_test: bool


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--target", help="one of § 33's deploy targets, by name")
    parser.add_argument(
        "--reading", action="append", default=list[str](), metavar="CHECK=OUTCOME",
        help="one check's outcome as the verification reported it, repeated per check",
    )
    parser.add_argument(
        "--grouping-value", default=None, metavar="VALUE",
        help="the grouping's own value the go names, for a `reads` placing "
        "{deploy:grouping} (§ 33)",
    )
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        return _self_test()
    if not args.target:
        parser.error("--target is required")
    try:
        config = reader.load(args.skills_root)
        readings = reader._parse_readings(args.reading)
        answer = read(config, args.target, readings, args.grouping_value)
        unkept = keep(answer, _root_of(config, args.target)) if answer["figures"] else None
        if unkept:
            print(f"the figures were not kept for the review (§ 61): {unkept}", file=sys.stderr)
    except reader.ConfigError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(answer, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
