#!/usr/bin/env python3
"""Whether a tier's needs are established, read before any suite of it is launched.

§ 31's `needs` is a closed set of things a suite lacks, and `establish` is how
each one is read. ⛔ **This module is the reading, and the reviewing leg is what
launches**: it starts no suite, asks no person and spends nothing, so what it
answers is whether a launch would measure anything at all.

⛔ **What this module states nothing about is `../config/schema.md § 31`'s own
rules, cited and not copied here.** What it owns is the order and the readings:

  * **The refusal first.** A suite the reader answers `refused` against the
    target asked about is reported refused and **nothing of it runs**, no
    preflight included -- a suite run first has already spent what the refusal
    was protecting.
  * **`deploy` by identity.** The commit the stated target serves is read
    through § 41's `verify.identity` (`verify.served_commit`, the one reader of
    it), and the need is established only where that commit **contains** the
    head. An older commit is reported naming both. An end-to-end suite is read
    otherwise: no target establishes it while `test_tiers.remote_end_to_end` is
    off, and with it on only a target that is not live and serves **exactly**
    the head does. For a release, `--release`, every suite is held to exactly
    the commit released.
  * **Every other need by its preflight**, a command whose exit status answers.
    A non-zero exit reports the need unestablished with the tail of what the
    command printed. A credential reaches it through the environment the role
    already holds, never an argument (§ 14).
  * **A need with no stated way** is reported unestablished, exactly as § 31
    has it with no `establish` at all.

Usage:
    needs.py establish --tier NAME --head REF   every suite of that tier, each
      [--against-target NAME] [--release]       need read, refusal first
    needs.py --self-test                        assert every answer against
                                                planted repositories

Exit status: 0 every suite of the tier has every need established and none is
refused, 1 at least one suite is refused or has a need unestablished, 2 the
configuration or the arguments could not be read, 3 there is nothing to
establish -- the facet stated absent, no suite of that tier stated, or the
person-judged tier, which nothing launches. ⚠️ 3 is not 0: a tier with nothing
to establish is not a tier whose needs are met, and § 11 keeps the two apart.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from typing import Callable, Optional, Protocol, TypedDict

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config  # noqa: E402 -- the one reader of the surface
import spend  # noqa: E402 -- the one matcher of what § 19 says spends
import _served  # noqa: E402 -- the one reader of `verify.identity`

NOTHING_TO_ESTABLISH = 3

# How many lines of a failed preflight's output the report carries. The tail
# rather than the head, because a command's verdict is what it printed last.
TAIL_LINES = 20

PREFLIGHT_TIMEOUT = 600


class _Resolved(Protocol):
    """The accessors this module reads off a resolved configuration."""

    def tier(self, name: str, against_target: str | None = None) -> config.Block: ...

    def verify(self) -> Optional[config.Block]: ...

    def end_to_end(self) -> config.Block: ...

    def get(self, path: str, default: config.Value = None) -> config.Value: ...

    @property
    def code_root(self) -> str: ...

    def root(self, key: str, /) -> _Resolved: ...

    def unavailable(self) -> list[str]: ...


class _Need(TypedDict, total=False):
    need: str
    way: Optional[str]
    established: bool
    reading: str
    served: Optional[str]
    head: Optional[str]
    command: str
    exit_status: int
    tail: str


class _Suite(TypedDict):
    verdict: config.Value
    started: config.Value
    refused: Optional[bool]
    established: bool
    needs: list[_Need]
    report: list[str]


class _Answer(TypedDict):
    """Every suite of one tier, and whether the tier is established."""

    tier: str
    head: str
    against_target: Optional[str]
    suites: list[_Suite]
    established: bool
    nothing_to_establish: Optional[str]


def _tail(text: str) -> str:
    lines = text.strip().splitlines()
    return "\n".join(lines[-TAIL_LINES:])


def _git(root: str, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", root, *args], capture_output=True, text=True, timeout=60
    )


def _spends(resolved: _Resolved, command: str) -> str | None:
    """Why § 19 holds `command`, or None where no denied call matches it.

    ⛔ **A command this module runs is run outside the harness's tool**, so the
    guard that reads a call before it runs never sees it. The same matcher is
    asked here instead, and a command it matches is not run: a reading that
    spent to find out whether spending would measure anything has already spent.
    """
    found = spend.matches(command, spend.entries(resolved), spend.launchers_of(resolved))
    if not found:
        return None
    named = ", ".join(sorted({config.as_text(match["entry"].get("command")) for match in found}))
    return (
        f"`{command}` runs {named}, which this project states spends (§ 19), and a "
        "command run here is one the spend guard never sees -- so it is not run, "
        "and the need is **unestablished**. Name a way that spends nothing."
    )


def live_target(resolved: _Resolved, target: str) -> bool:
    return not any(entry.get("name") == target and entry.get("not_live") is True
                   for entry in config.as_blocks(resolved.get("deploy")))


def _exactly(target: str, commit: str, full_head: str) -> tuple[bool, str]:
    if commit == full_head:
        return True, f"the `{target}` target serves exactly the change's commit {full_head}."
    return False, (
        f"the `{target}` target serves {commit}, and the change's commit is {full_head}: a "
        "scenario counts for a change only at exactly its commit (§ 31). The suite is not started."
    )


def establish_deploy(resolved: _Resolved, target: str, head: str, exact: bool = False) -> _Need:
    """The deploy need, read as whether the commit `target` serves contains `head`.

    ⛔ **Contains, not equals**: a target serving a commit past the head is
    serving the change, and one serving a commit before it is the older build
    against which a scenario passes without proving anything.
    """
    out: _Need = {"need": "deploy", "way": target, "established": False,
                  "served": None, "head": head}
    if exact and live_target(resolved, target):
        out["reading"] = (f"the `{target}` target is live, and no scenario of a change is run "
                          "against a live target (§ 31).")
        return out
    try:
        held = _spends(resolved, _served.plan(resolved, target)["identity_command"])
        if held:
            out["reading"] = held
            return out
        served = _served.served_commit(resolved, target)
    except _served.CannotAnswer as refusal:
        out["reading"] = f"what the `{target}` target serves could not be read: {refusal}"
        return out
    commit = served.get("commit")
    out["served"] = commit
    unestablished = served.get("unestablished")
    if unestablished or not commit:
        out["reading"] = (
            f"`{served['command']}` exited {served['exit_status']} for the "
            f"`{target}` target: {unestablished or 'it printed no commit'}"
        )
        return out
    root = served["root"]
    named = _git(root, "rev-parse", "--verify", "--quiet", f"{head}^{{commit}}")
    if named.returncode != 0:
        out["reading"] = (
            f"the change's head {head!r} is no commit {root!r} holds, so whether "
            f"the `{target}` target serves it is **unestablished** (§ 11)."
        )
        return out
    full_head = named.stdout.strip()
    out["head"] = full_head
    if exact:
        out["established"], out["reading"] = _exactly(target, commit, full_head)
        return out
    contained = _git(root, "merge-base", "--is-ancestor", full_head, commit)
    if contained.returncode == 0:
        out["established"] = True
        out["reading"] = (
            f"the `{target}` target serves {commit}, which contains the change's "
            f"head {full_head}."
        )
    elif contained.returncode == 1:
        out["reading"] = (
            f"the `{target}` target serves {commit}, which does not contain the "
            f"change's head {full_head}: an older build, against which a scenario "
            "can pass without proving anything. The suite is not started."
        )
    else:
        out["reading"] = (
            f"the `{target}` target serves {commit}, which {root!r} does not "
            f"hold, so whether it contains the change's head {full_head} is "
            "**unestablished** (§ 11) -- fetch it and read again: "
            f"{_tail(contained.stderr) or 'git printed nothing'}"
        )
    return out


def establish_by_preflight(
    need: str, command: str, root: str, ran: dict[str, subprocess.CompletedProcess[str] | str],
    held: str | None = None,
) -> _Need:
    """One need, read off a preflight's exit status.

    ⚠️ `ran` holds a command already run in this pass, so a project naming one
    preflight for several needs runs it once and reads its answer for each.
    """
    out: _Need = {"need": need, "way": command, "command": command, "established": False}
    if held:
        out["reading"] = held
        return out
    if command not in ran:
        try:
            ran[command] = subprocess.run(
                command, shell=True, cwd=root, capture_output=True, text=True,
                timeout=PREFLIGHT_TIMEOUT,
            )
        except (OSError, subprocess.SubprocessError) as broken:
            ran[command] = str(broken)
    result = ran[command]
    if isinstance(result, str):
        out["reading"] = f"the preflight could not be run in {root!r}: {result}"
        return out
    out["exit_status"] = result.returncode
    if result.returncode == 0:
        out["established"] = True
        out["reading"] = f"the preflight exited 0, so `{need}` is established."
        return out
    out["tail"] = _tail(result.stdout + ("\n" if result.stdout else "") + result.stderr)
    out["reading"] = (
        f"the preflight exited {result.returncode}, so `{need}` is "
        "**unestablished** and nothing paid starts."
    )
    return out


def establish(
    resolved: _Resolved, tier: str, head: str, against_target: str | None = None,
    *, release: bool = False,
) -> _Answer:
    """Every suite of `tier`, with each need read and the refusal read first."""
    reading = resolved.tier(tier, against_target)
    answer: _Answer = {
        "tier": tier,
        "head": head,
        "against_target": against_target,
        "suites": [],
        "established": False,
        "nothing_to_establish": None,
    }
    if not reading.get("carried", True):
        answer["nothing_to_establish"] = (
            f"no test tier is carried (`test_tiers.carrier: none`), so whether a "
            f"{tier!r} suite's needs are met is **unavailable**, not met."
        )
        return answer
    suites = config.as_blocks(reading.get("suites"))
    if not suites:
        answer["nothing_to_establish"] = (
            f"this project states no {tier!r} suite that needs anything (§ 31), "
            "so there is nothing here to establish -- not a suite whose needs are met."
        )
        return answer
    if tier == config.PERSON_JUDGED_TIER:
        answer["nothing_to_establish"] = (
            f"a {tier!r} suite is answered by a person through § 13 and launched "
            "by nothing, so no need of it is established here (§ 31)."
        )
        return answer

    driven = tier == config.END_TO_END_TIER
    remote = driven and resolved.end_to_end()["remote"] is True
    ran: dict[str, subprocess.CompletedProcess[str] | str] = {}
    out: list[_Suite] = []
    for suite in suites:
        ways = config.as_block(suite.get("establish"))
        report: list[str] = []
        needs: list[_Need] = []
        refused = suite.get("refused")
        if refused is True:
            report.append(
                f"refused against {against_target!r} (§ 31): stopped before any "
                "case and before any preflight ran."
            )
        else:
            for need in config.as_list(suite.get("needs")):
                need_name = config.as_text(need)
                way = ways.get(need_name)
                if driven and not remote and need_name == config.ESTABLISHED_BY_IDENTITY:
                    needs.append({
                        "need": need_name, "way": way if isinstance(way, str) else None,
                        "established": False,
                        "reading": (
                            f"`{config.REMOTE_END_TO_END}` is off, so a change's scenarios run "
                            "against a copy started from its own tree, through `scenarios.py`, "
                            "and no deploy target stands in for that copy (§ 31)."
                        ),
                    })
                elif not isinstance(way, str) or not way:
                    needs.append({
                        "need": need_name, "way": None, "established": False,
                        "reading": (
                            f"no way to establish `{need_name}` is stated "
                            "(`establish`), so it is **unestablished** and the "
                            "suite is not launched on the guess (§ 31)."
                        ),
                    })
                elif need_name == config.ESTABLISHED_BY_IDENTITY:
                    if against_target is not None and way != against_target:
                        needs.append({
                            "need": need_name, "way": way, "established": False,
                            "reading": (
                                f"the suite is asked about the `{against_target}` "
                                f"target and its deploy is read on `{way}`, so what "
                                f"`{against_target}` serves is **unestablished**: a "
                                "head served elsewhere is not one this run measures."
                            ),
                        })
                    else:
                        needs.append(establish_deploy(resolved, way, head,
                                                      exact=driven or release))
                else:
                    needs.append(establish_by_preflight(
                        need_name, way, resolved.code_root, ran, _spends(resolved, way)
                    ))
            report.extend(
                f"`{need['need']}`: {need['reading']}" for need in needs
            )
        established = refused is not True and all(need["established"] for need in needs)
        if established and suite.get("started") == "asked":
            report.append(
                "every need is established; the suite is opt-in, so § 19's guard "
                "asks before it starts."
            )
        out.append({
            "verdict": suite.get("verdict"),
            "started": suite.get("started"),
            "refused": refused if isinstance(refused, bool) else None,
            "established": established,
            "needs": needs,
            "report": report,
        })
    answer["suites"] = out
    answer["established"] = all(suite["established"] for suite in out)
    return answer


# --- self-test --------------------------------------------------------------


def _commit(root: str, message: str) -> str:
    made = subprocess.run(
        ["git", "-C", root, "-c", "user.name=suite", "-c", "user.email=suite@invalid",
         "commit", "-q", "--allow-empty", "-m", message],
        capture_output=True, text=True, timeout=60,
    )
    if made.returncode != 0:
        raise RuntimeError(f"the suite could not make a commit: {made.stderr}")
    return _git(root, "rev-parse", "HEAD").stdout.strip()


class _Stated:
    """A project's stated tier and targets, with no configuration file.

    ⛔ At the accessor seam: `tier()` answers in the reader's own shape, and the
    arm driving a real resolution below is what keeps that shape honest.
    """

    def __init__(self, root: str, suites: list[config.Block], identity: config.Block,
                 refused_on: tuple[str, ...] = (), denied: list[config.Block] | None = None,
                 remote: bool = False, live: tuple[str, ...] = ()) -> None:
        self._root = root
        self._suites = suites
        self._identity = identity
        self._refused_on = refused_on
        self._denied: list[config.Value] = list(denied or [])
        self._remote = remote
        self._live = live

    def tier(self, name: str, against_target: str | None = None) -> config.Block:
        return {
            "tier": name,
            "carried": True,
            "suites": [
                {**suite,
                 "refused": None if against_target is None
                 else against_target in config.as_list(suite.get("refused_on"))}
                for suite in self._suites if suite.get("tier") == name
            ],
        }

    def verify(self) -> config.Block | None:
        return {"identity": self._identity, "baseline": {}, "breakpoints": []}

    def get(self, path: str, default: config.Value = None) -> config.Value:
        if path == "deploy":
            return [{"name": name, "not_live": name not in self._live}
                    for name in ("a-target", "another-target")]
        if path == "reversals":
            return []
        if path == spend.DENY:
            return self._denied
        if path == spend.LAUNCHERS:
            return default
        raise AssertionError(f"the suite's stand-in was asked for {path!r}")

    def end_to_end(self) -> config.Block:
        return {"remote": self._remote, "carried": True, "suites": []}

    @property
    def code_root(self) -> str:
        return self._root

    def root(self, name: str) -> _Stated:
        return self

    def unavailable(self) -> list[str]:
        return []


def self_test() -> int:
    import _planted_configs as planted_configs  # noqa: PLC0415

    failures: list[str] = []

    def check(label: str, held: object, detail: str = "") -> None:
        print(f"  {'ok  ' if held else 'FAIL'}  {label}" + ("" if held else f": {detail}"))
        if not held:
            failures.append(label)

    try:
        root = tempfile.mkdtemp(prefix="needs-suite-")
        _git(root, "init", "-q")
        old = _commit(root, "the build the target was left on")
        head = _commit(root, "the change under review")
    except (RuntimeError, OSError, subprocess.SubprocessError) as broken:
        print(f"  --    this suite needs a repository it can make: {broken}")
        return 1
    marker = os.path.join(root, "preflight-ran")

    def a_suite(**overrides: config.Value) -> config.Block:
        suite: config.Block = {
            "tier": "end_to_end",
            "needs": ["deploy", "credential"],
            "started": "asked",
            "verdict": {"from": "checks_local", "command": "a-paid-suite"},
            "refused_on": [],
            "establish": {"deploy": "a-target", "credential": f"touch {marker}"},
        }
        suite.update(overrides)
        return suite

    def a_project(serving: str, *suites: config.Block) -> _Stated:
        return _Stated(root, list(suites) or [a_suite()],
                       {"a-target": f"echo {serving}"}, remote=True)

    try:
        print("The deploy need, read through identity against the head:")
        answer = establish(a_project(head), "end_to_end", head, release=True)
        suite = answer["suites"][0]
        deploy = suite["needs"][0]
        check("a target serving the head establishes the deploy",
              deploy["established"] is True, f"answered {deploy!r}")
        check("and with the credential's preflight green the suite is established",
              answer["established"] is True and suite["established"] is True,
              f"answered {answer!r}")
        check("and an opt-in suite is still left to § 19's ask, not started here",
              any("§ 19" in line for line in suite["report"]),
              f"reported {suite['report']!r}")
        later = _commit(root, "a commit past the head")
        answer = establish(a_project(later), "end_to_end", head, release=True)
        check("a target serving a commit past the head is not serving the release, and both are named",
              answer["established"] is False
              and later in config.as_text(answer["suites"][0]["needs"][0]["reading"])
              and head in config.as_text(answer["suites"][0]["needs"][0]["reading"]),
              f"answered {answer!r}")
        integration = _Stated(root, [a_suite(tier="integration", needs=["deploy"])],
                              {"a-target": f"echo {later}"})
        check("a suite of a change that is not end-to-end takes a target containing its head",
              establish(integration, "integration", head)["established"] is True)
        check("and the same suite of a release does not",
              establish(integration, "integration", head, release=True)["established"] is False)
        answer = establish(a_project(old), "end_to_end", head, release=True)
        deploy = answer["suites"][0]["needs"][0]
        check("a target serving an older commit leaves the deploy unestablished",
              deploy["established"] is False and answer["established"] is False,
              f"answered {deploy!r}")
        check("and the reading names both commits",
              old in config.as_text(deploy["reading"]) and head in config.as_text(deploy["reading"]),
              f"read {deploy['reading']!r}")
        answer = establish(_Stated(root, [a_suite(tier="integration")],
                                   {"a-target": f"echo {'0' * 40}"}), "integration", head)
        deploy = answer["suites"][0]["needs"][0]
        check("a served commit the repository does not hold is unestablished, not older",
              deploy["established"] is False and "unestablished" in config.as_text(deploy["reading"]),
              f"read {deploy['reading']!r}")
        silent = _Stated(root, [a_suite()], {"a-target": "true"}, remote=True)
        deploy = establish(silent, "end_to_end", head, release=True)["suites"][0]["needs"][0]
        check("an identity command printing nothing is unestablished",
              deploy["established"] is False and deploy["served"] is None,
              f"answered {deploy!r}")

        print("\nThe preflight, read off its exit status:")
        failing = a_suite(establish={
            "deploy": "a-target",
            "credential": "echo the payment key is not a test key; exit 4",
        })
        answer = establish(a_project(head, failing), "end_to_end", head, release=True)
        credential = answer["suites"][0]["needs"][1]
        check("a preflight exiting non-zero leaves its need unestablished",
              credential["established"] is False and credential["exit_status"] == 4,
              f"answered {credential!r}")
        check("and the report carries the tail of what it printed",
              "not a test key" in config.as_text(credential.get("tail")),
              f"answered {credential!r}")
        check("and the suite is not established, so nothing paid starts",
              answer["established"] is False, f"answered {answer!r}")
        counting = os.path.join(root, "count")
        shared = f"echo x >> {counting}"
        once = a_suite(needs=["deploy", "credential", "money"],
                       establish={"deploy": "a-target", "credential": shared, "money": shared})
        establish(a_project(head, once), "end_to_end", head, release=True)
        with open(counting, encoding="utf-8") as handle:
            runs = len(handle.read().splitlines())
        check("one preflight named for two needs runs once in a pass",
              runs == 1, f"ran {runs} time(s)")

        print("\nA need with no stated way, as today:")
        unstated = a_suite(establish={"deploy": "a-target"})
        answer = establish(a_project(head, unstated), "end_to_end", head, release=True)
        credential = answer["suites"][0]["needs"][1]
        check("a need with no way is unestablished rather than assumed met",
              credential["established"] is False and credential["way"] is None,
              f"answered {credential!r}")
        bare = a_suite()
        del bare["establish"]
        answer = establish(a_project(head, bare), "end_to_end", head, release=True)
        check("a suite stating no `establish` at all is unestablished on every need",
              answer["established"] is False
              and all(not need["established"]
                      for need in answer["suites"][0]["needs"]),
              f"answered {answer!r}")

        print("\nThe refusal, read before any preflight:")
        if os.path.exists(marker):
            os.remove(marker)
        refused = a_suite(refused_on=["another-target"])
        answer = establish(a_project(head, refused), "end_to_end", head, "another-target", release=True)
        suite = answer["suites"][0]
        check("a suite refused on the target asked about is reported refused",
              suite["refused"] is True and suite["established"] is False,
              f"answered {suite!r}")
        check("and its preflight never ran",
              not os.path.exists(marker), "the preflight's marker exists")
        check("and no need was read for it", suite["needs"] == [],
              f"answered {suite['needs']!r}")

        print("\nThe target the deploy is read on is the one asked about:")
        answer = establish(_Stated(root, [a_suite()], {"a-target": f"echo {head}",
                                                       "another-target": f"echo {old}"}, remote=True),
                           "end_to_end", head, "another-target", release=True)
        deploy = answer["suites"][0]["needs"][0]
        check("a deploy read on another target than the one asked about is unestablished",
              deploy["established"] is False and answer["established"] is False
              and "another-target" in config.as_text(deploy["reading"]),
              f"answered {deploy!r}")
        answer = establish(a_project(head), "end_to_end", head, "a-target", release=True)
        check("and read on the target asked about, a head it serves establishes it",
              answer["suites"][0]["needs"][0]["established"] is True, f"answered {answer!r}")

        print("\nA command § 19 says spends is not run here:")
        if os.path.exists(marker):
            os.remove(marker)
        denied: list[config.Block] = [{"command": "touch", "reason": "a planted spend"}]
        guarded = _Stated(root, [a_suite()], {"a-target": f"echo {head}"}, denied=denied,
                          remote=True)
        answer = establish(guarded, "end_to_end", head, release=True)
        credential = answer["suites"][0]["needs"][1]
        check("a preflight matching a denied call leaves its need unestablished",
              credential["established"] is False and answer["established"] is False
              and "§ 19" in config.as_text(credential["reading"]),
              f"answered {credential!r}")
        check("and the preflight never ran", not os.path.exists(marker),
              "the preflight's marker exists")
        echoing = _Stated(root, [a_suite()], {"a-target": f"echo {head}"},
                          denied=[{"command": "echo", "reason": "a planted spend"}], remote=True)
        deploy = establish(echoing, "end_to_end", head, release=True)["suites"][0]["needs"][0]
        check("an identity command matching a denied call is not run either",
              deploy["established"] is False and deploy["served"] is None
              and "§ 19" in config.as_text(deploy["reading"]),
              f"answered {deploy!r}")

        print("\nAn end-to-end suite asked about for a change:")
        bare_deploy = a_suite(needs=["deploy"], started="automatic",
                              establish={"deploy": "a-target"})

        def for_a_change(serving: str, *, remote: bool, live: tuple[str, ...] = (),
                         against: str | None = None, release: bool = False,
                         suite: config.Block = bare_deploy) -> _Answer:
            return establish(
                _Stated(root, [suite], {"a-target": f"echo {serving}; touch {marker}"},
                        remote=remote, live=live),
                "end_to_end", head, against, release=release)

        for label, serving, remote, wanted in (
            ("with remote runs off, a target serving the commit establishes nothing",
             head, False, False),
            ("with them on, a target serving exactly the commit establishes it", head, True, True),
            ("and one serving a later commit that contains it does not", later, True, False),
            ("nor one serving an older commit", old, True, False),
        ):
            answer = for_a_change(serving, remote=remote)
            check(label, answer["established"] is wanted, f"answered {answer!r}")
        check("a release takes no target serving a later commit, under either value",
              all(for_a_change(later, remote=remote, release=True)["established"] is False
                  for remote in (False, True)))
        check("and takes one serving exactly it only with remote runs on",
              [for_a_change(head, remote=remote, release=True)["established"]
               for remote in (False, True)] == [False, True])
        for remote in (False, True):
            if os.path.exists(marker):
                os.remove(marker)
            answer = for_a_change(head, remote=remote, live=("a-target",))
            check(f"a live target is not used with remote runs {'on' if remote else 'off'}, and "
                  "what it serves is not read",
                  answer["established"] is False and not os.path.exists(marker),
                  f"answered {answer!r}")
            answer = for_a_change(head, remote=remote, against="another-target",
                                  suite=a_suite(refused_on=["another-target"]))
            check(f"nor a target the suite is refused on, with remote runs "
                  f"{'on' if remote else 'off'}",
                  answer["suites"][0]["refused"] is True and not os.path.exists(marker),
                  f"answered {answer!r}")

        print("\nThe three answers that are nothing to establish:")
        none_here = establish(a_project(head), "integration", head)
        check("a tier with no suite stated is nothing to establish, not established",
              none_here["established"] is False and none_here["nothing_to_establish"],
              f"answered {none_here!r}")

        print("\nThe seam, driven through the reader's own resolution:")
        try:
            with config.open_surface(config.SURFACE) as handle:
                facts = config.surface_facts(handle.read())
            real = config._resolve(planted_configs._establishing(), config.EXAMPLES, facts, False)
            read = config.as_blocks(real.tier("end_to_end")["suites"])[0]
            check("the reader's suite carries every key this module reads",
                  {"establish", "refused", "needs", "started", "verdict"} <= set(read),
                  f"read {sorted(read)!r}")
        except config.ConfigError as broken:
            check("the reader resolves the establishing fixture", False, str(broken))
    except Exception as broken:
        check("every arm ran, rather than one raising and taking the rest", False,
              f"{type(broken).__name__}: {broken}")

    if failures:
        print(f"\n{len(failures)} assertion(s) did not hold.")
    return 1 if failures else 0


# --- entry point -----------------------------------------------------------


class _Arguments:
    what: str | None
    skills_root: str | None
    tier: str | None
    head: str | None
    against_target: str | None
    release: bool
    self_test: bool


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    whats: list[str] = ["establish"]
    parser.add_argument("what", nargs="?", choices=whats)
    parser.add_argument("--skills-root", default=None)
    parser.add_argument("--tier", help="one of § 31's tier names")
    parser.add_argument("--head", help="the change's head commit")
    parser.add_argument("--against-target", default=None,
                        help="the § 33 target the change is verified on")
    parser.add_argument("--release", action="store_true",
                        help="the head is a release's, whose target serves exactly it")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv, namespace=_Arguments())

    if args.self_test:
        print("Holding the needs carrier to planted repositories:")
        return self_test()
    if args.what != "establish" or not args.tier or not args.head:
        print("`establish --tier NAME --head REF` is the one reading this carries.",
              file=sys.stderr)
        return 2
    try:
        resolved = config.load(args.skills_root or ".")
        answer = establish(resolved, args.tier, args.head, args.against_target,
                           release=args.release)
    except config.ConfigError as broken:
        print(str(broken), file=sys.stderr)
        return 2
    print(json.dumps(answer, indent=2, ensure_ascii=False, default=str))
    if answer["nothing_to_establish"]:
        return NOTHING_TO_ESTABLISH
    return 0 if answer["established"] else 1


if __name__ == "__main__":  # pragma: no cover -- the entry point
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
