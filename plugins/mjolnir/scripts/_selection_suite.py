#!/usr/bin/env python3
"""The self-test of `_selection.py`: which checks a change runs, by how much it can break.

Usage:
    _selection_suite.py --self-test
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
from typing import Callable

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import _selection as selecting  # noqa: E402
import config as reader  # noqa: E402
import host_checks  # noqa: E402
import local_checks  # noqa: E402

BRANCH = "feature/1-a-change"
PUSHES: tuple[str, ...] = ("push -> main",)
FILES = {
    "tool.py": "TOOL = 1\n", "user.py": "import tool\nimport leaf\n", "bare.py": "import tool\n",
    "leaf.py": "LEAF = 1\n", "far.py": "import bare\n", "guard.txt": "a guard\n",
    "settings.yaml": "one: 1\n", "notes.txt": "nobody reads this\n",
    "a/twin.py": "A = 1\n", "b/twin.py": "B = 1\n",
}
WATCHED: dict[str, tuple[list[str], list[str]]] = {
    "Tool": (["tool.py"], []),
    "User": (["user.py", "settings.yaml"], ["tool.py", "leaf.py", "a/twin.py"]),
    "Far": (["far.py", "bare.py"], ["tool.py"]),
    "Leaf": (["leaf.py"], []),
    "Twin": (["a/twin.py", "b/twin.py"], []),
}
ALWAYS = "Always"
EVERY = sorted([*WATCHED, ALWAYS])


def _entry(name: str, pushes: tuple[str, ...] = PUSHES, lists: bool = True) -> reader.Block:
    if name == ALWAYS or not lists:
        return local_checks.a_check(name, f"echo {name}", triggers=["pull_request -> *", *pushes])
    read, reached = WATCHED[name]
    stated: reader.Block = {"trigger": "pull_request -> *", "paths": [*read]}
    if reached:
        stated["imports"] = [*reached]
    return local_checks.a_check(name, f"echo {name}", triggers=[stated, *pushes])


def _project(where: str, *, mode: str | None = "radius", levels: str = "read",
             checks: list[reader.Block] | None = None, more: reader.Block | None = None) -> str:
    host: reader.Block = {}
    if mode is not None:
        host["selection"] = {"mode": mode, "watched_by_all": ["guard.txt"],
                             "read_by_none": ["notes.txt"]}
    return local_checks.a_project(
        where, checks if checks is not None else [_entry(name) for name in EVERY], host,
        {"levels": {"radius": {
            "mode": levels, "guarded": ["guard.txt"], "irreversible": [],
            "uncounted": [".claude/**"], "dependents": {"small": 1, "large": 5}}}, **(more or {})}, FILES)


def _changed(root: str, *paths: str) -> str:
    local_checks.in_repository(root, "checkout", "-q", "-B", BRANCH, "main")
    for path in paths:
        local_checks.write_in(root, path, FILES.get(path, "") + "CHANGED = 2\n")
    local_checks.in_repository(root, "add", "-A")
    local_checks.in_repository(root, "commit", "-qm", "the change")
    return local_checks.in_repository(root, "rev-parse", "HEAD")


def _in(answer: reader.Block, state: str) -> list[str]:
    return sorted(name for check in local_checks.in_state(answer, state)
                  for name in reader.as_texts(check.get("names")))


def self_test() -> int:
    failures = 0

    def check(name: str, ok: bool, detail: object = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        failures += 0 if ok else 1

    with tempfile.TemporaryDirectory() as scratch:
        root = _project(os.path.join(scratch, "on"))
        resolved = reader.load(root)

        def passed(*paths: str) -> tuple[reader.Block, list[str]]:
            _changed(root, *paths)
            answer = local_checks.run(resolved, root, [])
            return answer, _in(answer, local_checks.PASSED)

        for paths, radius, wanted in (
            (("leaf.py",), "small", ["Leaf"]),
            (("settings.yaml",), "small", ["User"]),
            (("notes.txt",), "small", []),
            (("tool.py",), "medium", ["Far", "Tool", "User"]),
            (("a/twin.py",), "medium", ["Twin", "User"]),
            (("guard.txt",), "large", [*WATCHED]),
        ):
            answer, ran = passed(*paths)
            spent = reader.as_block(answer.get("pass"))
            check(f"a {radius} change to {paths[0]} runs {', '.join(wanted) or 'no listed check'} "
                  "and the check that states no list",
                  ran == sorted([*wanted, ALWAYS]) and spent.get("radius") == radius,
                  (ran, spent))
            check("and names every other check as left out",
                  _in(answer, local_checks.LEFT_OUT) == sorted({*EVERY} - {*ran})
                  and spent.get("selected") == len(ran)
                  and spent.get("left_out") == len(EVERY) - len(ran), spent)
        check("the reason a change is large is named, and that nothing was left out",
              any(line.startswith("No check was left out: the change's radius is large")
                  and "guard.txt" in line for line in local_checks.report(answer)),
              local_checks.report(answer))

        answer, ran = passed("leaf.py")
        lines = local_checks.report(answer)
        said = [line for line in lines if "User" in line]
        check("the reply names a check left out with the radius and the reason, and says whether "
              "the pull request starts it",
              len(said) == 1 and "radius is small" in said[0] and "Not run" in said[0]
              and "its pull request starts it" in said[0], lines)
        check("and the number passed does not include it", ": 2. " in lines[0], lines[0])
        away = [line for line in lines if "Tool" in line]
        check("one the pull request does not start either is said so",
              len(away) == 1 and "does not start it either" in away[0], away)
        check("the push is let go with checks left out", local_checks.status_of(answer) == 0)

        named = local_checks.run(resolved, root, ["Tool"])
        check("a check left out and run by its name is shown with what it did",
              "Tool" in _in(named, local_checks.PASSED), _in(named, local_checks.PASSED))

        head = _changed(root, "leaf.py", "far.py")
        unread = local_checks.read_at(resolved, root, head, BRANCH)
        check("a commit no pass was taken at leaves nothing out",
              _in(unread, local_checks.LEFT_OUT) == []
              and _in(unread, local_checks.MISSING) == EVERY, unread)

        answer, ran = passed("leaf.py", "unheard-of.txt")
        check("a file in no list runs every check, and is named",
              ran == EVERY and "`unheard-of.txt`" in str(answer.get("everything")),
              answer.get("everything"))

        odd = _project(os.path.join(scratch, "odd"), checks=[
            *(_entry(name) for name in EVERY),
            local_checks.a_check("Odd", "echo Odd", triggers=[
                {"trigger": "pull_request -> *", "paths": ["app/[id]/page.tsx"]}, *PUSHES])])
        _changed(odd, "leaf.py")
        answer = local_checks.run(reader.load(odd), odd, [])
        check("a list with a pattern that cannot be read leaves nothing out, and is named",
              _in(answer, local_checks.LEFT_OUT) == []
              and "app/[id]/page.tsx" in str(answer.get("everything")), answer.get("everything"))

        _changed(root, "leaf.py")
        local_checks.write_in(root, "tool.py", "TOOL = 9\n")
        shown_plan = io.StringIO()
        with contextlib.redirect_stdout(shown_plan):
            local_checks.main(["plan", "--root", root, "--skills-root", root])
        printed_plan: reader.Value = json.loads(shown_plan.getvalue())
        answers = {reader.as_text(one.get("answer")) for one in
                   reader.as_blocks(reader.as_block(printed_plan).get("checks"))}
        check("a plan over a tree with an edit not committed leaves nothing out",
              answers == {local_checks.RUNS}, answers)
        local_checks.in_repository(root, "checkout", "-q", "--", "tool.py")

        head = _changed(root, "leaf.py")
        kept = selecting.reading_at(resolved, root, BRANCH, "no-such-ref", head)
        found = selecting.Selection(resolved, "main", ["leaf.py"], kept)
        check("a change git cannot answer for is not read as small",
              kept[selecting.RADIUS] != "small", kept)
        gone = selecting.Selection(resolved, "main", ["leaf.py"], None)
        check("a radius that was not read leaves nothing out",
              gone.whole is not None and gone.left_out(resolved.mirrors()[0][reader.WATCHES])
              is None and "not read" in str(gone.whole), (gone.whole, found.whole))

        import _record_store as record_store  # noqa: PLC0415
        import _research_store as research_store  # noqa: PLC0415
        import radius as radius_reader  # noqa: PLC0415

        directory = research_store.item_dir(record_store.record_store(resolved, root), root, "1")
        kept_reading: radius_reader.Reading = {
            "at": "plan", "radius": "large", "because": ["planted"], "files": [], "unread": [],
            "head": head}
        radius_reader.keep_reading(directory, kept_reading)
        larger = selecting.reading_at(resolved, root, BRANCH, "origin/main", head)
        check("the largest radius kept for the item of the branch stands",
              larger[selecting.RADIUS] == "large" and "issue 1" in str(larger["because"]), larger)
        local_checks.write_in(directory, radius_reader.RADIUS_FILE, "no reading")
        broken = selecting.reading_at(resolved, root, BRANCH, "origin/main", head)
        check("readings that cannot be read are no radius", broken[selecting.RADIUS] is None, broken)
        os.unlink(os.path.join(directory, radius_reader.RADIUS_FILE))

        def told(*paths: str) -> str | None:
            at = _changed(root, *paths)
            return selecting.told(resolved, root, BRANCH, "main", "origin/main", at, [*paths])

        check("the affected tests are told the radius, and `large` where nothing is left out",
              [told("leaf.py"), told("tool.py"), told("guard.txt"), told("unheard-of.txt")]
              == ["small", "medium", "large", "large"])

        off: list[tuple[str, Callable[[str], str]]] = [
            ("the setting absent", lambda where: _project(where, mode=None)),
            ("the setting `none`", lambda where: _project(where, mode="none")),
            ("no radius read", lambda where: _project(where, levels="none")),
            ("a check no push to the base starts", lambda where: _project(where, checks=[
                _entry(name, () if name == "Tool" else PUSHES) for name in EVERY])),
            ("a check whose push is for a release branch alone",
             lambda where: _project(where, checks=[
                 _entry(name, ("push -> release/*",) if name == "Tool" else PUSHES)
                 for name in EVERY])),
        ]
        plain = _project(os.path.join(scratch, "plain"), mode=None,
                         checks=[_entry(name, lists=False) for name in EVERY])
        _changed(plain, "leaf.py")
        today = local_checks.run(reader.load(plain), plain, [])
        for index, (name, planted) in enumerate(off):
            there = planted(os.path.join(scratch, f"off-{index}"))
            at = _changed(there, "leaf.py")
            stated = reader.load(there)
            answer = local_checks.run(stated, there, [])
            lines = [line for line in local_checks.report(answer)
                     if not line.startswith("No check was left out")]
            check(f"with {name}, every check runs and the reply is as today",
                  _in(answer, local_checks.PASSED) == EVERY
                  and lines[1:] == local_checks.report(today)[1:]
                  and "radius" not in reader.as_block(answer.get("pass")), lines)
            check("and nothing is kept off the pull request or told to the affected tests",
                  host_checks.kept_off(stated, "main", ["leaf.py"]) == []
                  and host_checks.workflows_kept_off(stated, "main", ["leaf.py"]) == []
                  and selecting.told(stated, there, BRANCH, "main", "origin/main", at,
                                     ["leaf.py"]) is None)

        check("a pull request to a branch no push covers leaves nothing out",
              host_checks.kept_off(resolved, "main", ["leaf.py"]) != []
              and host_checks.kept_off(resolved, "feature/other", ["leaf.py"]) == []
              and "feature/other" in str(host_checks.selection_for(resolved, "feature/other")
                                         ["because"]))
        _changed(root, "leaf.py")
        local_checks.in_repository(root, "checkout", "-q", "-B", "main")
        pushed = local_checks.planned(resolved, "main", "main", ["leaf.py"],
                                      {selecting.RADIUS: "small", selecting.BECAUSE: "planted"})
        check("a push to the base starts every check, whatever its radius",
              [one["answer"] for one in pushed] == [local_checks.RUNS] * len(EVERY), pushed)

        steps: list[reader.Value] = []
        for name in [*WATCHED, ALWAYS]:
            member: reader.Block = {"job": "all", reader.STEP: name, "mirrors": f"echo {name}"}
            if name != ALWAYS:
                read, reached = WATCHED[name]
                member[reader.WATCHES] = {"paths": [*read],
                                          **({"imports": [*reached]} if reached else {})}
            steps.append(member)
        grouped: reader.Block = {"workflow": "Shared", "triggers": ["pull_request -> *", *PUSHES],
                                 "jobs": steps}
        shared = _project(os.path.join(scratch, "shared"), checks=[grouped])
        head = _changed(shared, "leaf.py")

        def selected(*argv: str) -> tuple[int, str, str]:
            out, err = io.StringIO(), io.StringIO()
            before = os.getcwd()
            os.chdir(shared)
            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    status = host_checks.main(["--skills-root", shared, "selected", "--workflow",
                                               "Shared", *argv])
            finally:
                os.chdir(before)
            return status, out.getvalue().strip(), err.getvalue()

        order = [*WATCHED, ALWAYS]
        whole = f"checks={json.dumps(order)}"
        status, printed, _ = selected("--event", "pull_request", "--ref", "main", "--since",
                                      f"{head}^")
        check("a shared job picks the checks that read or reach what changed, "
              "and one that states no list",
              (status, printed) == (0, 'checks=["User", "Leaf", "Always"]'), printed)
        status, printed, _ = selected("--event", "push", "--ref", "main", "--since", f"{head}^")
        check("on a push it picks every check", (status, printed) == (0, whole), printed)
        status, printed, warned = selected("--event", "pull_request", "--ref", "main", "--since",
                                           "0" * 40)
        check("a change it cannot read picks every check, and says so",
              (status, printed) == (0, whole) and "was not read" in warned, (printed, warned))
        status, printed, _ = selected("--event", "pull_request", "--ref", "feature/other",
                                      "--since", f"{head}^")
        check("and one for a base no push covers picks every check",
              (status, printed) == (0, whole), printed)
        check("a workflow with no such step is a stop, not an empty choice",
              selected("--event", "push", "--ref", "main", "--workflow", "Nothing")[0] == 2)

        within = reader.load(shared)
        answer = local_checks.run(within, shared, [])
        check("a check that is a step is selected by its own lists",
              _in(answer, local_checks.PASSED) == ["Always", "Leaf"], answer.get("checks"))

        unmirrored = local_checks.a_check("Elsewhere", None, triggers=[
            {"trigger": "pull_request -> *", "paths": ["tool.py"]}, *PUSHES])
        quiet = _project(os.path.join(scratch, "quiet"),
                         checks=[unmirrored, *(_entry(name) for name in EVERY)])
        _changed(quiet, "leaf.py")
        answer = local_checks.run(reader.load(quiet), quiet, [])
        check("a check with no local command that the pull request leaves out is named as left out",
              "Elsewhere" in _in(answer, local_checks.LEFT_OUT), _in(answer, local_checks.LEFT_OUT))
        away = [line for line in local_checks.report(answer) if "Elsewhere" in line]
        check("and with the change's radius", len(away) == 1 and "radius is small" in away[0], away)
        _changed(quiet, "leaf.py", "unheard-of.txt")
        lines = local_checks.report(local_checks.run(reader.load(quiet), quiet, []))
        check("beside it the reply does not say that no check was left out",
              any("Elsewhere" in line for line in lines)
              and not any("No check was left out" in line for line in lines), lines)

        import local_tests  # noqa: PLC0415

        seen = os.path.join(scratch, "seen")
        suited = _project(os.path.join(scratch, "suited"), more={"test_tiers": {
            "carrier": "list", "tiers": [{
                "tier": "unit", "needs": [], "started": "automatic", "selects": "every case",
                "workflow": "Tool", "affected": {"command": "sh affected.sh"}}]}})
        local_checks.commit_in(suited, "affected.sh", f'echo "$MJOLNIR_RADIUS" > {seen}\n'
                                                      "echo executed 1\n")
        local_checks.in_repository(suited, "push", "-q", "origin", "HEAD:main")
        local_checks.in_repository(suited, "branch", "-f", "main", "HEAD")

        def heard(dirty: bool = False) -> str:
            _changed(suited, "leaf.py")
            if dirty:
                local_checks.write_in(suited, "tool.py", "TOOL = 3\n")
            local_tests.run(reader.load(suited), suited)
            with open(seen, encoding="utf-8") as handle:
                return handle.read().strip()

        check("the affected-tests command is told the radius over a commit, and none over an edited "
              "tree", [heard(), heard(dirty=True)] == ["small", ""])

    print(f"{failures} failed" if failures else "every case holds")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
