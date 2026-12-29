from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable, Iterator, NoReturn

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _git_refs as git_refs  # noqa: E402
import claim  # noqa: E402
import prune  # noqa: E402
from _test_fixtures import _bare_world  # noqa: E402
from _values import Block, Value  # noqa: E402
from prune import (  # noqa: E402
    ANCHOR, BUDGET_SECONDS, CARRIER_EVENT, CONFIRM_TIMEOUT_SECONDS, Forward, HostRun,
    LEFTOVER_ANCHOR, Leftover, MERGE_ARM, MERGE_EVENT, MERGE_MODE_PERSON, PERSON_ANCHOR,
    PROCEDURE_DELETES, RESERVE_SECONDS, Read, Report, RootView, SHARED_ANCHOR, STOP_ANCHOR,
    Seconds, Verdict, _leftovers, _registered_at, _under, answer, change_view, confirmed_merge,
    covered, forward_shared, hook, host_merge_carriers, host_merged, main, merged_answer,
    merged_change, merged_on_host, only_links, precious, registered, root_view, shared_reader,
    stop_held, sweep, unpushed,
)

SURFACE = Path(__file__).resolve().parent.parent / "config" / "schema.md"


def _surface_text() -> str:
    """The surface's whole text, read through the one reader of its parts (`config.read_surface`)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import config  # noqa: PLC0415 -- the path is set one line up

    return config.read_surface(str(SURFACE))


CARRIER = Path(__file__).resolve().parent.parent / "hooks" / "hooks.json"

# The subsection the resource pass below performs, held to the surface the same way as `ANCHOR`.
RESOURCE_ANCHOR = "a-resource-whose-tree-is-gone"


def _anchor(heading: str) -> str:
    text = heading.strip().lower().replace("`", "")
    text = re.sub(r"[^\w\s-]", "", text)
    return text.replace(" ", "-")


def check_the_surface_still_states_this(text: str) -> list[str]:
    """The subsection this script is the carrier for is still there, by anchor."""
    anchors = {
        _anchor(line.lstrip("#").strip()) for line in text.splitlines() if line.startswith("#")
    }
    return [
        f"this carrier cites `{cited}`, which is not a heading of the surface. Either the "
        "subsection was reworded or the rule it performs is gone."
        for cited in (ANCHOR, RESOURCE_ANCHOR, STOP_ANCHOR, PERSON_ANCHOR, SHARED_ANCHOR,
                      LEFTOVER_ANCHOR)
        if cited not in anchors
    ]


def check_the_carrier_still_calls_this(text: str) -> list[str]:
    """`hooks.json` still registers this file on both events it answers.

    The event that opens a session runs the `hook` arm, and the event after a call runs the
    `merged` arm. ⛔ **And the timeout each registers is still longer than the budget this module
    stops on.** The two are one mechanism: a budget at or above the timeout means the harness kills
    the run first, and a killed run emits nothing -- so the half-finished sweep reads as a finished
    one, which is the failure the budget exists to convert into a sentence. ⚠️ The merge arm's
    budget is the same total, its host confirmation being taken off the sweep's share.
    """
    from _values import as_block, as_blocks, as_list, as_value

    try:
        parsed: object = json.loads(text)
    except json.JSONDecodeError as error:
        return [f"{CARRIER.name} is not readable as JSON ({error}), so nothing calls this."]
    carrier = as_block(as_value(parsed))
    mine = Path(prune.__file__).name
    problems: list[str] = []
    for event, arm, missing in (
        (CARRIER_EVENT, "hook",
         "so every tree a merge outside this session left behind is reaped by nothing"),
        (MERGE_EVENT, MERGE_ARM,
         "so a project that turned `prune_on_merge` or `stop_on_merge` on has it performed by "
         "nothing"),
    ):
        timeouts: list[Value] = []
        for group in as_blocks(as_block(carrier.get("hooks")).get(event)):
            for item in as_blocks(group.get("hooks")):
                args = [str(a) for a in as_list(item.get("args"))]
                named = " ".join([str(item.get("command") or "")] + args)
                if mine not in named or arm not in args:
                    continue
                timeouts.append(item.get("timeout"))
                if "${CLAUDE_PLUGIN_ROOT}" not in named:
                    problems.append(
                        f"a `{event}` handler names {mine} by a path the plugin root does "
                        "not expand — it must be addressed through `${CLAUDE_PLUGIN_ROOT}`"
                    )
        if not timeouts:
            problems.append(
                f"{CARRIER.name} registers no {event} hook calling {mine} {arm}, {missing}."
            )
        for timeout in timeouts:
            # ⛔ **A margin and not an inequality.** `timeout > budget` is satisfied by one second,
            # which leaves the last tree's own work -- two host lookups, a fetch and a read of the
            # machine -- outside the limit, and a run killed there emits nothing. What has to fit
            # inside the timeout is the budget *plus* what one tree is allowed to cost.
            if not isinstance(timeout, int) or timeout < BUDGET_SECONDS + RESERVE_SECONDS:
                problems.append(
                    f"a `{event}` handler calling {mine} {arm} states a timeout of {timeout!r}, "
                    f"which does not cover this module's budget of {BUDGET_SECONDS}s plus the "
                    f"{RESERVE_SECONDS}s it holds back for one tree. The harness would kill the "
                    "run before it could say what it did not reach."
                )
    return problems


class Suite:
    def __init__(self) -> None:
        self.failures = 0

    def ok(self, label: str, condition: bool, detail: str = "") -> None:
        print(f"  {'ok  ' if condition else 'FAIL'}  {label}")
        if not condition:
            self.failures += 1
            if detail:
                print(f"          {detail}")


class _Place:
    """A directory with the one attribute `_bare_world` reads off its argument.

    ⚠️ Not a `TemporaryDirectory`, deliberately: one created inside a helper is finalised when the
    helper returns, which deletes the bare repository and every clone of it the moment the fixture
    is handed back. Measured here, as a claim whose integration branch could not be derived.
    """

    def __init__(self, name: str) -> None:
        self.name = name


def _world(tmp: str, named: str = "world") -> tuple[str, str]:
    """`(the bare origin, a clone of it)`, both living as long as `tmp` does."""
    where = Path(tmp) / named
    where.mkdir(parents=True, exist_ok=True)
    origin, one, _two = _bare_world(_Place(str(where)))  # noqa: SLF001 -- the sibling's own
    return origin, one


def _trees(tmp: str) -> str:
    """The directory this fixture's project states as `branch_model.tree_dir`."""
    where = Path(tmp) / "trees"
    where.mkdir(parents=True, exist_ok=True)
    return str(where)


def _landed_status(tree: str, landed: bool = True, live: bool = False) -> claim.Status:
    """A reading stubbed at the tree's **own** commit.

    ⛔ **The sha is the tree's HEAD and never a placeholder.** A stub carrying a sha the repository
    does not have cannot be compared against the tree, so the arm that keeps a tree carrying
    commits the landed reading never saw fires on every such fixture -- which is the guard working
    and the fixture lying. Measured on this change, where three fixtures stubbed `"0" * 40`.
    """
    head = claim.git(tree, "rev-parse", "HEAD", check=False).stdout.strip() or None
    return claim.Status(
        True,
        head,
        claim.Holder(),
        claim.Liveness(live, "fixture", landed=landed),
        False,
    )


def _landed_world(tmp: str) -> tuple[str, str, str]:
    """A clone holding one tree whose branch has **landed** by the content arm.

    The shape a squash leaves: the branch carries commits of its own and differs from the
    integration branch in nothing. ⚠️ Built without a host, deliberately -- that is the arm § 10
    makes the primary one, and the one a bare repository can supply.

    Returns `(root, branch, tree)`.
    """
    _origin, work = _world(tmp)
    branch, tree = "feature/1-landed", str(Path(_trees(tmp)) / "1-landed")
    claim.take(work, branch, tree)
    for key, value in (("user.email", "a-worker"), ("user.name", "A Worker")):
        claim.git(tree, "config", key, value)
        claim.git(work, "config", key, value)
    (Path(tree) / "landed.txt").write_text("the work\n")
    claim.git(tree, "add", "landed.txt")
    claim.git(tree, "commit", "--quiet", "-m", "the work")
    claim.git(tree, "push", "--quiet", "--force", "origin", f"HEAD:{claim.REFS_PREFIX}{branch}")
    # The same content arriving on the integration branch as a different commit, which is what a
    # squash does and what makes ancestry useless here.
    (Path(work) / "landed.txt").write_text("the work\n")
    claim.git(work, "add", "landed.txt")
    claim.git(work, "commit", "--quiet", "-m", "the work, squashed")
    claim.git(work, "push", "--quiet", "origin", "main")
    return work, branch, tree


def _activity_once(suite: Suite) -> None:
    """Issue 695: nine trees on the remote, and the host's activity listing asked once a sweep.

    ⛔ The host is a counting `gh` first on `PATH` and the remote reads as the code host, so the
    calls counted are the ones `claim.status` makes for real. The readings each tree gets inside
    the sweep's extent are held against the ones it gets outside it, read one tree at a time.
    """
    print("\nthe sweep reads the host's activity listing once, however many trees it holds:")
    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        branches = [f"feature/{number}-open" for number in range(1, 10)]
        for number, branch in enumerate(branches, 1):
            claim.take(work, branch, str(Path(_trees(tmp)) / f"{number}-open"))
        events = [
            {"ref": claim.REFS_PREFIX + branch, "activity_type": "branch_creation",
             "actor": {"login": "a-worker"}, "timestamp": "2026-12-15T10:00:00Z"}
            for branch in branches
        ]
        bin_dir, log = Path(tmp) / "bin", Path(tmp) / "gh.log"
        bin_dir.mkdir()
        listing = Path(tmp) / "activity.json"
        listing.write_text(json.dumps(events))
        fake = bin_dir / "gh"
        fake.write_text(
            "#!/bin/sh\n"
            f"printf '%s\\n' \"$*\" >> '{log}'\n"
            "case \"$*\" in\n"
            f"  *activity*) cat '{listing}' ;;\n"
            "  *) printf '[]' ;;\n"
            "esac\n"
        )
        fake.chmod(0o755)

        def asked() -> int:
            text = log.read_text() if log.exists() else ""
            log.write_text("")
            return sum("/activity" in line for line in text.splitlines())

        def on_the_host(root: str | Path, remote: str) -> str | None:  # noqa: ARG001 -- its shape
            # This repository's own address, which `claim.host_slug` reads as the code host; the
            # host itself is the counting stand-in above, so nothing reaches it. ⚠️ Named as the
            # function it replaces names its parameters, which the strict check holds it to.
            return "https://github.com/ragnor-rs/mjolnir"

        was_url, was_path = claim.remote_url, os.environ.get("PATH", "")
        claim.remote_url = git_refs.remote_url = on_the_host
        os.environ["PATH"] = f"{bin_dir}{os.pathsep}{was_path}"
        try:
            alone = [claim.status(work, b, "origin", tree_dir=_trees(tmp)).report()
                     for b in branches]
            asked_alone = asked()
            with claim.one_activity_read():
                held = [claim.status(work, b, "origin", tree_dir=_trees(tmp)).report()
                        for b in branches]
            asked_held = asked()
            report = sweep(work, [], "never", tree_dir=_trees(tmp),
                           occupants=lambda _p: [], listing=True, clock=lambda: 0.0)
            asked_sweep = asked()
            after = claim.status(work, branches[0], "origin", tree_dir=_trees(tmp)).report()
            asked_after = asked()
        finally:
            claim.remote_url = git_refs.remote_url = was_url
            os.environ["PATH"] = was_path
        suite.ok(
            "⛔ read one tree at a time, each tree asks the host's activity listing again",
            asked_alone == len(branches),
            f"asked {asked_alone} times",
        )
        suite.ok(
            "a sweep over nine trees on the remote asks the activity listing once",
            asked_sweep == 1 and len(report.verdicts) == len(branches),
            f"asked {asked_sweep} times over {len(report.verdicts)} verdicts",
        )
        suite.ok(
            "and every tree's reading inside the held extent is the one it gets alone",
            asked_held == 1 and held == alone and all("a-worker" in text for text in held),
            f"asked {asked_held} times",
        )
        suite.ok(
            "and the listing is held only inside the extent: a later reading asks again",
            asked_after == 1 and after == alone[0],
            f"asked {asked_after} times",
        )
        suite.ok(
            "and nothing is held once the sweep has returned, so a release after it reads afresh",
            claim._ACTIVITY_HELD is None,  # noqa: SLF001 -- the sibling's own extent
            f"held {claim._ACTIVITY_HELD!r}",  # noqa: SLF001
        )


class _NeverRemoves:
    """A remover that records rather than removes, for the arms about ordering."""

    def __init__(self) -> None:
        self.seen: list[str] = []

    def __call__(self, branch: str, tree: str) -> tuple[str, str | None]:
        self.seen.append(tree)
        return f"released `{branch}`", None


def _never_removes() -> _NeverRemoves:
    """A remover that records rather than removes, for the arms about ordering."""
    return _NeverRemoves()


class _Handed:
    """A sweep that records what it was handed, and answers with one report."""

    def __init__(self, report: Report | None = None) -> None:
        self.report = report if report is not None else Report()
        self.args: tuple[object, ...] = ()
        self.kwargs: dict[str, object] = {}
        self.calls: list[dict[str, object]] = []

    def clear(self) -> None:
        self.args, self.kwargs = (), {}

    def __call__(self, *args: object, **kwargs: object) -> Report:
        self.args, self.kwargs = args, kwargs
        self.calls.append(kwargs)
        return self.report


class _Host:
    """The code host's client, answering one record and keeping what it was asked."""

    def __init__(self, state: str, branch: str, code: int, base: str = "") -> None:
        self.state, self.branch, self.code, self.base = state, branch, code, base
        self.asked: list[list[str]] = []

    def __call__(self, args: list[str], _cwd: str) -> tuple[int, str]:
        self.asked.append(args)
        record: dict[str, str] = {"state": self.state, "headRefName": self.branch}
        if self.base:
            record["baseRefName"] = self.base
        return self.code, json.dumps(record)


def _no_sweep(*_args: object, **_kwargs: object) -> Report:
    return Report()


def _confirm_open(*_args: object) -> tuple[str | None, str]:
    return None, "the host reports o/r#9 as OPEN"


def _confirm_landed(*_args: object) -> tuple[str | None, str]:
    return "feature/9-x", ""


def _number(value: object) -> float:
    return value if isinstance(value, (int, float)) else 0.0


def _commit(where: str, name: str) -> None:
    """One commit of one new file, in `where`."""
    (Path(where) / name).write_text(f"{name}\n")
    claim.git(where, "add", name)
    claim.git(where, "commit", "--quiet", "-m", name)


def _head(where: str, ref: str = "HEAD") -> str:
    return claim.git(where, "rev-parse", ref, check=False).stdout.strip()


def _person_on_host(suite: Suite, shipped: Path) -> None:  # noqa: PLR0915 -- read top to bottom
    """§ The loop → A merge a person makes on the host, each arm shown what it reddens on."""
    print("\nwhere a person merges on the host, what the merge landed is released and the shared "
          "checkout is fast-forwarded:")

    with tempfile.TemporaryDirectory() as tmp:
        place = Path(tmp) / "forward"
        place.mkdir()
        _origin, one, two = _bare_world(_Place(str(place)))  # noqa: SLF001 -- the sibling's
        for where in (one, two):
            for key, value in (("user.email", "a-worker"), ("user.name", "A Worker")):
                claim.git(where, "config", key, value)

        def advance(name: str) -> str:
            """A merge landing on the remote's base, from the other clone."""
            claim.git(two, "pull", "--quiet", "--ff-only", "origin", "main")
            _commit(two, name)
            claim.git(two, "push", "--quiet", "origin", "main")
            return _head(two)

        tip = advance("merged-a")
        moved = forward_shared(one, "main")
        suite.ok(
            "a clean shared checkout on the base is fast-forwarded to the merged state",
            moved.moved and _head(one) == tip,
            moved.said,
        )
        suite.ok(
            "and one already there is level, which the opening event does not narrate",
            forward_shared(one, "main").level,
        )

        claim.git(one, "checkout", "--quiet", "-b", "elsewhere")
        standing, base_before = _head(one), _head(one, "main")
        advance("merged-b")
        left = forward_shared(one, "main")
        suite.ok(
            "⛔ a shared checkout standing on another branch is left untouched, and says so",
            not left.moved and "`elsewhere`" in left.said and _head(one) == standing
            and _head(one, "main") == base_before,
            left.said,
        )
        claim.git(one, "checkout", "--quiet", "main")

        (Path(one) / "local.txt").write_text("somebody's work\n")
        before = _head(one)
        dirty = forward_shared(one, "main")
        suite.ok(
            "⛔ a shared checkout with local changes is left untouched, and says so",
            not dirty.moved and "local changes" in dirty.said and _head(one) == before
            and (Path(one) / "local.txt").exists(),
            dirty.said,
        )
        (Path(one) / "local.txt").unlink()

        _commit(one, "own-commit")
        advance("merged-c")
        before = _head(one)
        diverged = forward_shared(one, "main")
        suite.ok(
            "⛔ a base carrying commits the remote does not is not moved",
            not diverged.moved and "cannot be fast-forwarded" in diverged.said
            and _head(one) == before and not diverged.failed,
            diverged.said,
        )
        claim.git(one, "reset", "--quiet", "--hard", "origin/main")
        claim.git(one, "remote", "set-url", "origin", str(place / "gone.git"))
        unfetched = forward_shared(one, "main")
        suite.ok(
            "⛔ a fetch that fails moves nothing and is marked as the failure it is",
            not unfetched.moved and unfetched.failed and "could not be fetched" in unfetched.said,
            unfetched.said,
        )

        hosted = place / "hosted"
        claim.git(str(place), "init", "--quiet", str(hosted))
        # ⚠️ This repository's own slug, the one a test may name; the host is the stand-in below.
        claim.git(str(hosted), "remote", "add", "origin",
                  "https://github.com/ragnor-rs/mjolnir")

        def listing(code: int, out: str) -> HostRun:
            def run(_args: list[str], _cwd: str) -> tuple[int, str]:
                return code, out
            return run

        suite.ok(
            "the host's record of a merged change for the branch is read as merged",
            merged_on_host(str(hosted), "feature/9-x", run=listing(0, '[{"number": 9}]'))[0]
            is True,
        )
        suite.ok(
            "⛔ no merged change for it is not merged",
            merged_on_host(str(hosted), "feature/9-x", run=listing(0, "[]"))[0] is False,
        )
        suite.ok(
            "⛔ and a record that could not be read is neither",
            merged_on_host(str(hosted), "feature/9-x", run=listing(1, ""))[0] is None,
        )
        for label, limit in (
            ("the primary limit's line", "gh: API rate limit exceeded for user ID 1. (HTTP 403)"),
            ("the secondary limit's line under a 429",
             "gh: You have exceeded a secondary rate limit. (HTTP 429)"),
        ):
            limited_merged, limited_why = merged_on_host(
                str(hosted), "feature/9-x", run=listing(1, limit))
            suite.ok(
                f"⛔ {label}: a record refused for a rate limit is neither, naming the limit "
                "and its wait",
                limited_merged is None and "rate limit" in limited_why and "60 s" in limited_why,
                limited_why,
            )
            branch_read, _limited_base, limited_why = merged_change(
                "o/r", "9", ".", run=listing(1, limit))
            suite.ok(
                f"⛔ {label}: a change's record refused for a rate limit releases nothing, "
                "naming the limit and its wait",
                branch_read is None and "rate limit" in limited_why and "60 s" in limited_why,
                limited_why,
            )

    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        open_tree = str(Path(_trees(tmp)) / "2-open")
        claim.take(work, "feature/2-open", open_tree)
        # The shared checkout last moved before the merge landed on the remote. ⚠️ The reading is
        # stubbed per tree, the content arm reading the local base this fixture has just moved.
        claim.git(work, "reset", "--quiet", "--hard", "HEAD~1")
        behind, merged_tip = _head(work), _head(work, "origin/main")
        asked: list[str] = []

        def read(of: str) -> claim.Status:
            return _landed_status(tree) if of == branch else _landed_status(open_tree, False)

        def on_landed(landed_branch: str, _path: str) -> list[str]:
            # ⛔ Asked ahead of the removal, so the tree is still there when it is asked.
            asked.append(f"{landed_branch} {Path(tree).exists()}")
            return [f"stopped a-resource for `{landed_branch}`"]

        def forward(base: str) -> Forward:
            return forward_shared(work, base)

        listed = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                       read=read, listing=True, on_landed=on_landed, forward=forward)
        suite.ok(
            "⛔ a list-only sweep stops nothing and moves no shared checkout",
            not asked and _head(work) == behind and not listed.after,
            listed.report(),
        )
        unasked = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                        read=read, remove=_never_removes())
        suite.ok(
            "⛔ a sweep handed neither carrier moves nothing",
            _head(work) == behind and not unasked.after,
            unasked.report(),
        )
        answers: tuple[tuple[str, tuple[bool | None, str]], ...] = (
            ("records no merged change", (False, "none merged")),
            ("could not be read", (None, "the host did not answer")),
        )
        for label, answered in answers:
            def confirmed(_branch: str, answered: tuple[bool | None, str] = answered
                          ) -> tuple[bool | None, str]:
                return answered

            refused = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                            read=read, remove=_never_removes(), on_landed=on_landed,
                            forward=forward, confirm=confirmed)
            suite.ok(
                f"⛔ a tree landed by content whose host {label} stops nothing and moves nothing",
                not asked and _head(work) == behind and not refused.after
                and (answered[0] is False or any("was merged on the host" in line
                                                  for line in refused.unestablished)),
                refused.report(),
            )
        unread = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                       read=read, remove=_never_removes(), forward=forward,
                       confirm=lambda _b: (None, "the host did not answer"))
        suite.ok(
            "⛔ an unread host record says the shared checkout was left, and never that the tree's "
            "release was withheld",
            any("shared checkout was left where it is" in line for line in unread.unestablished)
            and "nothing was released" not in unread.report()
            and "was stopped" not in unread.report(),
            unread.report(),
        )
        unreachable = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                            read=read, remove=_never_removes(),
                            forward=lambda _b: Forward("the fetch failed", failed=True),
                            confirm=lambda _b: (True, ""))
        suite.ok(
            "⛔ a fast-forward whose reading failed is unestablished, no outcome of the checkout",
            "the fetch failed" in unreachable.unestablished and not unreachable.after,
            unreachable.report(),
        )
        now = [0.0]

        def slowly(_branch: str) -> tuple[bool | None, str]:
            now[0] = float(BUDGET_SECONDS - 1)
            return True, ""

        late = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                     read=read, remove=_never_removes(), forward=forward, confirm=slowly,
                     clock=lambda: now[0])
        suite.ok(
            "⛔ a host slow to confirm leaves the base unread and said, inside the run's bound",
            _head(work) == behind
            and any("landed on" in line and "ran out" in line for line in late.unestablished),
            late.report(),
        )
        report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                       read=read, on_landed=on_landed, forward=forward,
                       confirm=lambda _b: (True, ""))
        suite.ok(
            "a landed tree is stopped ahead of its removal and then removed",
            asked == [f"{branch} True"] and not Path(tree).exists(),
            f"{asked} / {report.report()}",
        )
        suite.ok(
            "⛔ and a tree whose branch has not landed is not stopped",
            Path(open_tree).exists() and all("2-open" not in entry for entry in asked),
        )
        suite.ok(
            "the shared checkout's base is fast-forwarded to the merged state once, after the trees",
            _head(work) == merged_tip and merged_tip != behind
            and sum("fast-forwarded" in line for line in report.after) == 1,
            report.report(),
        )
        suite.ok(
            "and the opening event says both acts",
            "stopped a-resource" in report.message() and "fast-forwarded" in report.message(),
            report.message(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        place = Path(tmp) / "configured"
        place.mkdir()
        _origin, one, two = _bare_world(_Place(str(place)))  # noqa: SLF001 -- the sibling's
        for where in (one, two):
            for key, value in (("user.email", "a-worker"), ("user.name", "A Worker")):
                claim.git(where, "config", key, value)
        stated = (shipped / "github-issues.yaml").read_text(encoding="utf-8")
        configured = Path(one) / ".claude" / "mjolnir.yaml"
        configured.parent.mkdir(parents=True)

        def state(text: str) -> None:
            configured.write_text(text, encoding="utf-8")
            claim.git(one, "add", ".claude/mjolnir.yaml")
            claim.git(one, "commit", "--quiet", "-m", "configured")
            claim.git(one, "push", "--quiet", "origin", "main")

        state(stated)
        merged_host = _Host("MERGED", "feature/9-x", 0, base="main")

        # ⛔ An ask may be answered that the person merges on the host, so the stop runs under
        # every mode.
        moded = "  mode: auto_when_proven\n"
        stopping = (
            '  kind: worktree\n  resource_up: "a-check"\n  resources_running: "a-listing"\n'
            '  resource_stop: "a-stop"\n  stop_on_merge: true\n'
        )
        for label, asking in (
            ("`ask`", stated.replace(moded, "  mode: ask\n", 1)),
            ("no stated mode", re.sub(r"(?m)^merge:\n(?: .*\n)+", "", stated)),
        ):
            suite.ok(f"the plant states {label}", moded not in asking and asking != stated)
            configured.write_text(asking, encoding="utf-8")
            code, said = host_merged("stop", "o/r#9", one, run=merged_host)
            suite.ok(
                f"under {label} a merged change with `stop_on_merge` off stops nothing, and says so",
                code == 0 and "stop_on_merge" in said,
                f"{code} {said}",
            )
            for host_state in ("OPEN", "CLOSED"):
                code, said = host_merged("stop", "o/r#9", one,
                                         run=_Host(host_state, "feature/9-x", 0, base="main"))
                suite.ok(
                    f"⛔ under {label} a change the host reports {host_state} releases nothing",
                    code == 4 and "nothing was released" in said,
                    f"{code} {said}",
                )
            configured.write_text(asking.replace("  kind: worktree\n", stopping, 1),
                                  encoding="utf-8")
            code, said = host_merged("stop", "o/r#9", one, run=merged_host)
            suite.ok(
                f"and under {label} with `stop_on_merge` on the stop looks for the branch's tree",
                code == 0 and "no tree here holds" in said,
                f"{code} {said}",
            )
        configured.write_text(stated, encoding="utf-8")

        state(stated.replace("  mode: auto_when_proven\n", f"  mode: {MERGE_MODE_PERSON}\n", 1))
        handed = _Handed()
        answer({"cwd": one}, run=handed)
        suite.ok(
            f"under `{MERGE_MODE_PERSON}` the opening sweep is handed the fast-forward gated on "
            "the host's record, and no stop while `stop_on_merge` is off",
            handed.kwargs.get("on_landed") is None and callable(handed.kwargs.get("forward"))
            and callable(handed.kwargs.get("confirm")),
            str(handed.kwargs),
        )
        person = stated.replace("  mode: auto_when_proven\n", f"  mode: {MERGE_MODE_PERSON}\n", 1)
        configured.write_text(person.replace(
            "  kind: worktree\n",
            '  kind: worktree\n  resource_up: "a-check"\n  resources_running: "a-listing"\n'
            '  resource_stop: "a-stop"\n  stop_on_merge: true\n', 1), encoding="utf-8")
        handed = _Handed()
        answer({"cwd": one}, run=handed)
        suite.ok(
            "and handed the stop ahead of a removal once `stop_on_merge` is on",
            callable(handed.kwargs.get("on_landed")) and callable(handed.kwargs.get("forward")),
            str(handed.kwargs),
        )
        configured.write_text(person, encoding="utf-8")
        for label, host_state in (("open", "OPEN"), ("closed unmerged", "CLOSED")):
            code, said = host_merged("forward", "o/r#9", one,
                                     run=_Host(host_state, "feature/9-x", 0, base="main"))
            suite.ok(
                f"⛔ a change the host reports {label} releases nothing",
                code == 4 and "nothing was released" in said,
                f"{code} {said}",
            )
        code, said = host_merged("stop", "o/r#9", one, run=merged_host)
        suite.ok(
            "a merged change with `stop_on_merge` off stops nothing, and says so",
            code == 0 and "stop_on_merge" in said,
            f"{code} {said}",
        )
        code, said = host_merged("forward", "o/r#9", one,
                                 run=_Host("MERGED", "feature/9-x", 0))
        suite.ok(
            "⛔ a merged change whose record names no base moves nothing",
            code == 1 and "untouched" in said,
            f"{code} {said}",
        )
        claim.git(two, "pull", "--quiet", "--ff-only", "origin", "main")
        _commit(two, "merged-on-host")
        claim.git(two, "push", "--quiet", "origin", "main")
        code, said = host_merged("forward", "o/r#9", one, run=merged_host)
        suite.ok(
            "a merged change fast-forwards the shared checkout's base, read back",
            code == 0 and "fast-forwarded" in said and _head(one) == _head(two),
            f"{code} {said}",
        )
        code, said = host_merged("forward", "not-a-change", one, run=merged_host)
        suite.ok("⛔ a change not written as `<owner>/<repo>#<number>` is refused", code == 2,
                 said)
        claim.git(one, "remote", "set-url", "origin", str(place / "gone.git"))
        code, said = host_merged("forward", "o/r#9", one, run=merged_host)
        suite.ok(
            "⛔ a fetch that fails exits as a failure, not as a checkout left untouched by choice",
            code == 1 and "could not be fetched" in said,
            f"{code} {said}",
        )


class _TwoRoots:
    def __init__(self, **roots: str) -> None:
        self.views: dict[str, RootView] = {
            name: _RootAt(where, f"o/{name}") for name, where in roots.items()
        }
        self.code_root = ""

    def get(self, path: str, default: Value = None) -> Value:
        raise RuntimeError(f"{path} is stated per code root here")


class _RootAt:
    def __init__(self, where: str, repo: str) -> None:
        self.code_root, self.repo = where, repo

    def get(self, path: str, default: Value = None) -> Value:
        return self.repo if path == "host.repo" else default


@contextlib.contextmanager
def _git_failing(word: str) -> Iterator[None]:
    real = claim.git

    def run(
        root: str | Path, *args: str, check: bool = True, timeout: float | None = None
    ) -> "subprocess.CompletedProcess[str]":
        if args and args[0] == word:
            return subprocess.CompletedProcess(list(args), 128, "", "fatal: a planted fault")
        return real(root, *args, check=check, timeout=timeout)

    setattr(claim, "git", run)
    setattr(git_refs, "git", run)
    try:
        yield
    finally:
        setattr(claim, "git", real)
        setattr(git_refs, "git", real)


def _shared_after_every_merge(  # noqa: PLR0915 -- read top to bottom
    suite: Suite, shipped: Path
) -> None:
    print("\nafter a merge the host confirms, the shared checkout is fast-forwarded whatever "
          "`merge.mode` holds:")

    stated = (shipped / "github-issues.yaml").read_text(encoding="utf-8")
    moded = "  mode: auto_when_proven\n"
    modes = (
        ("`auto_when_proven`", stated),
        ("`ask`", stated.replace(moded, "  mode: ask\n", 1)),
        ("no stated mode", re.sub(r"(?m)^merge:\n(?: .*\n)+", "", stated)),
    )
    suite.ok(
        "the three configurations differ in the mode they state",
        sum(moded in text for _label, text in modes) == 1 and moded in stated
        and "  mode: ask\n" in modes[1][1] and "\nmerge:\n" not in modes[2][1],
    )
    for label, text in modes:
        with tempfile.TemporaryDirectory() as tmp:
            place = Path(tmp) / "configured"
            place.mkdir()
            _origin, one, two = _bare_world(_Place(str(place)))  # noqa: SLF001 -- as above
            for where in (one, two):
                for key, value in (("user.email", "a-worker"), ("user.name", "A Worker")):
                    claim.git(where, "config", key, value)
            configured = Path(one) / ".claude" / "mjolnir.yaml"
            configured.parent.mkdir(parents=True)
            configured.write_text(text, encoding="utf-8")
            claim.git(one, "add", ".claude/mjolnir.yaml")
            claim.git(one, "commit", "--quiet", "-m", "configured")
            claim.git(one, "push", "--quiet", "origin", "main")
            behind = _head(one)
            claim.git(two, "pull", "--quiet", "--ff-only", "origin", "main")
            _commit(two, "merged-by-the-session")
            claim.git(two, "push", "--quiet", "origin", "main")
            tip = _head(two)
            merged = _Host("MERGED", "feature/9-x", 0, base="main")

            def shipped_act(one: str = one, merged: _Host = merged) -> tuple[int, str]:
                return host_merged("forward", "o/r#9", one, run=merged)

            for named, host in (
                ("reports open", _Host("OPEN", "feature/9-x", 0, base="main")),
                ("reports closed unmerged", _Host("CLOSED", "feature/9-x", 0, base="main")),
                ("does not answer for", _Host("MERGED", "feature/9-x", 1, base="main")),
            ):
                code, said = host_merged("forward", "o/r#9", one, run=host)
                suite.ok(
                    f"⛔ under {label} a change the host {named} does not move the checkout",
                    code == 4 and _head(one) == behind and "untouched" in said,
                    f"{code} {said}",
                )

            claim.git(one, "checkout", "--quiet", "-b", "elsewhere")
            code, said = shipped_act()
            suite.ok(
                f"⛔ under {label} a checkout on another branch is not moved, and says so",
                code == 0 and "`elsewhere`" in said and _head(one) == behind
                and _head(one, "main") == behind,
                f"{code} {said}",
            )
            claim.git(one, "checkout", "--quiet", "main")

            configured.write_text(text + "# somebody's edit\n", encoding="utf-8")
            code, said = shipped_act()
            suite.ok(
                f"⛔ under {label} a checkout with a changed tracked file is not moved",
                code == 0 and "local changes" in said and _head(one) == behind
                and "somebody's edit" in configured.read_text(encoding="utf-8"),
                f"{code} {said}",
            )
            configured.write_text(text, encoding="utf-8")

            _commit(one, "own-commit")
            own = _head(one)
            code, said = shipped_act()
            suite.ok(
                f"⛔ under {label} a checkout with a commit of its own is not moved",
                code == 0 and "carries commits" in said and _head(one) == own,
                f"{code} {said}",
            )
            claim.git(one, "reset", "--quiet", "--hard", behind)

            url = claim.remote_url(one, "origin") or ""
            claim.git(one, "remote", "set-url", "origin", str(place / "gone.git"))
            code, said = shipped_act()
            suite.ok(
                f"⛔ under {label} a fetch that fails is a failure, never work held there",
                code == 1 and _head(one) == behind and "local changes" not in said
                and "carries commits" not in said,
                f"{code} {said}",
            )
            claim.git(one, "remote", "set-url", "origin", url)

            for word, reading in (("symbolic-ref", "the branch checked out"),
                                  ("merge-base", "whether it can be fast-forwarded")):
                with _git_failing(word):
                    code, said = shipped_act()
                suite.ok(
                    f"⛔ under {label} a failed read of {reading} is a failure, never an answer",
                    code == 1 and "could not be read" in said and _head(one) == behind
                    and "carries commits" not in said and "no branch" not in said,
                    f"{code} {said}",
                )

            def brings_up(act: Callable[[], object], one: str = one, behind: str = behind,
                          tip: str = tip) -> bool:
                claim.git(one, "reset", "--quiet", "--hard", behind)
                act()
                return _head(one) == tip

            def spares_work(act: Callable[[], tuple[int, str]], one: str = one,
                            behind: str = behind) -> bool:
                claim.git(one, "reset", "--quiet", "--hard", behind)
                work = Path(one) / "local.txt"
                work.write_text("somebody's work\n")
                code, said = act()
                spared = (_head(one) == behind and work.exists() and code == 0
                          and "local changes" in said)
                work.unlink()
                return spared

            def blind(one: str = one) -> tuple[int, str]:
                claim.git(one, "fetch", "--quiet", "origin", "main")
                claim.git(one, "merge", "--quiet", "--ff-only", "FETCH_HEAD")
                return 0, "the shared checkout has local changes, so it was left untouched"

            suite.ok(
                f"under {label} a clean checkout is brought up to the merge",
                brings_up(shipped_act) and shipped_act()[0] == 0,
            )
            suite.ok(
                f"⛔ and a fast-forward skipped under {label} is caught",
                not brings_up(lambda: (0, "the shared checkout is not fast-forwarded")),
            )
            suite.ok(
                f"⛔ under {label} a checkout holding an untracked file is not moved, and says so",
                spares_work(shipped_act),
            )
            suite.ok(
                f"⛔ and one left alone with no word of why is caught under {label}",
                not spares_work(lambda: (0, "")),
            )
            suite.ok(
                f"⛔ and one moved without its status read is caught under {label}",
                brings_up(blind) and not spares_work(blind),
            )

            handed = _Handed()
            answer({"cwd": one}, run=handed)
            suite.ok(
                f"under {label} the opening sweep is handed the fast-forward and the host's "
                "confirmation, and no stop",
                handed.kwargs.get("on_landed") is None
                and callable(handed.kwargs.get("forward"))
                and callable(handed.kwargs.get("confirm")),
                str(handed.kwargs),
            )

            reader = shared_reader()
            loaded = reader.read_or_why(one)[0] if reader is not None else None
            ahead = host_merge_carriers(loaded, one, one)[1] if loaded is not None else None

            def opened(forward: Callable[[str], Forward] | None) -> Callable[[], object]:
                return lambda: forward("main") if forward is not None else None

            suite.ok(
                f"and under {label} what it is handed brings the checkout up to the merge",
                brings_up(opened(ahead)),
            )
            suite.ok(
                f"⛔ and an opening sweep handed no fast-forward under {label} is caught",
                not brings_up(opened(None)),
            )

    here = str(Path(__file__).resolve().parent)
    project = _TwoRoots(web=here, api="/c/api")
    suite.ok(
        "⛔ with several code roots the change's own repository picks the root, not the call's",
        change_view(project, "O/API", here) == (project.views["api"], ""),
    )
    suite.ok(
        "⛔ and a change in no root the project states is said, never answered from the call's root",
        change_view(project, "o/elsewhere", here)[0] is None
        and "`o/elsewhere`" in change_view(project, "o/elsewhere", here)[1]
        and root_view(project, here)[0] is project.views["web"],
    )


def self_test() -> int:  # noqa: PLR0915 -- one assertion per rule, read top to bottom
    os.environ.pop("CLAUDE_CODE_SESSION_ID", None)
    suite = Suite()
    print("Each rule is shown a violation it must redden on, then the rule is held.\n")

    print("the landed reading is the claim's, and a landed tree is removed:")

    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        held = claim.status(work, branch, "origin")
        suite.ok(
            "the fixture's branch reads as landed by content, with no host asked",
            held.liveness is not None and held.liveness.landed,
            held.report(),
        )
        # ⛔ The must-remove side first: a sweep that removes nothing passes every keep-side check
        # there is, so this is the plant that makes the rest of the suite mean anything.
        report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [])
        suite.ok(
            "a landed tree is removed, and the sweep says which",
            [os.path.realpath(v.path) for v in report.removed] == [os.path.realpath(tree)]
            and not Path(tree).exists(),
            report.report(),
        )
        suite.ok(
            "and the local branch goes with it, so the claim is not left held",
            not claim._local_branch(work, branch),  # noqa: SLF001 -- the sibling's own reading
        )

    print("\na list-only sweep says what a sweep would remove, and removes nothing:")

    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        # Beside the landed tree, one whose branch has not landed and one whose directory is gone,
        # so the list is held against a kept verdict and a registration as well as a removal.
        open_tree = str(Path(_trees(tmp)) / "2-open")
        claim.take(work, "feature/2-open", open_tree)
        gone_tree = str(Path(_trees(tmp)) / "3-gone")
        claim.take(work, "feature/3-gone", gone_tree)
        shutil.rmtree(gone_tree)

        def published() -> str:
            return claim.git(work, "ls-remote", "origin", f"refs/heads/{branch}").stdout.strip()

        def verdicts(report: Report) -> dict[str, str]:
            return {
                os.path.realpath(v.path): ("goes" if v.removed or v.listed else v.reason)
                for v in report.verdicts
            }

        before = published()
        listed = sweep(work, [], PROCEDURE_DELETES, tree_dir=_trees(tmp),
                       occupants=lambda _p: [], listing=True)
        suite.ok(
            "⛔ a list-only run names the landed tree as one a sweep would remove",
            [os.path.realpath(v.path) for v in listed.listed] == [os.path.realpath(tree)]
            and not listed.removed and "would remove" in listed.report(),
            listed.report(),
        )
        suite.ok(
            "⛔ and removes no tree, no local branch and no published ref",
            Path(tree).exists()
            and claim._local_branch(work, branch)  # noqa: SLF001 -- the sibling's own reading
            and bool(before) and published() == before,
            listed.report(),
        )
        suite.ok(
            "⛔ and leaves even a registration whose directory is gone",
            gone_tree in claim.git(work, "worktree", "list", "--porcelain").stdout,
        )
        suite.ok(
            "a tree it would remove reaches the person as a session opens",
            "would remove" in listed.message() and os.path.basename(tree) in listed.message(),
            listed.message(),
        )
        removing = sweep(work, [], PROCEDURE_DELETES, tree_dir=_trees(tmp),
                         occupants=lambda _p: [])
        suite.ok(
            "⛔ and every tree gets the verdict the removing run then acts on",
            verdicts(listed) == verdicts(removing) and not Path(tree).exists(),
            f"{verdicts(listed)} vs {verdicts(removing)}",
        )

    print("\na tree whose resource is up is kept:")

    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        ran = Path(tmp) / "ran"

        def asked(
            command: str, *, listing: bool = False, clock: Seconds = time.monotonic
        ) -> Report:
            return sweep(work, [], "procedure", tree_dir=_trees(tmp), resource_up=command,
                         occupants=lambda _p: [], listing=listing, clock=clock)

        report = asked("echo stack-a")
        suite.ok(
            "⛔ what is up keeps the landed tree, and the person is told its name",
            Path(tree).exists() and not report.removed and "stack-a" in report.message(),
            report.report(),
        )
        listed = asked("echo stack-a", listing=True)
        suite.ok(
            "⛔ and a list-only run keeps it on the same reading, rather than listing it",
            Path(tree).exists() and not listed.listed and len(listed.kept) == 1
            and "stack-a" in listed.message(),
            listed.report(),
        )
        listed = sweep(work, [], "procedure", tree_dir=_trees(tmp), teardown=f"touch '{ran}'",
                       resource_up="echo stack-a", occupants=lambda _p: [], listing=True)
        suite.ok(
            "⛔ where a teardown runs first, a list-only run runs neither it nor the check, and "
            "lists the tree with that stated",
            Path(tree).exists() and not ran.exists() and len(listed.listed) == 1
            and "teardown" in listed.report(),
            listed.report(),
        )
        report = asked("echo away >&2; exit 1")
        suite.ok(
            "⛔ a check that fails keeps it, and the person is told it was unanswered",
            Path(tree).exists() and not report.removed
            and "unanswered" in report.message() and "away" in report.message(),
            report.report(),
        )
        # A clock that stands at the budget's end once the tree's own readings are done.
        ticks = iter([0.0, 0.0])
        report = asked(f"touch '{ran}'", clock=lambda: next(ticks, float(BUDGET_SECONDS)))
        suite.ok(
            "⛔ a check the sweep's bound leaves no time for is not asked, and that is reported",
            Path(tree).exists() and not ran.exists() and "was not asked" in report.message(),
            report.report(),
        )
        report = asked(f'echo "$MJOLNIR_TREE" > \'{ran}\'')
        suite.ok(
            "a check that names nothing is told the tree, and the removal follows it",
            not Path(tree).exists() and len(report.removed) == 1
            and ran.read_text().strip() == os.path.realpath(_trees(tmp)) + "/1-landed",
            report.report(),
        )

    print("\nwhat a landed tree's stopped stack left:")

    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        state = Path(tmp) / "left"
        state.write_text("a-volume\n")
        # Answers for the landed tree alone, as a listing that reads its tree does.
        own = f"case \"$MJOLNIR_TREE\" in */{os.path.basename(tree)}) cat '{state}';; esac"
        empties = f": > '{state}'"

        def leaving(
            stated: claim.StackLeft, *, listing: bool = False, teardown: str | None = None,
            clock: Seconds = time.monotonic,
        ) -> Report:
            return sweep(work, [], "procedure", tree_dir=_trees(tmp), left_behind=stated,
                         teardown=teardown, occupants=lambda _p: [], listing=listing, clock=clock)

        listed = leaving(claim.StackLeft(own, empties), listing=True)
        suite.ok(
            "⛔ a list-only run names it and removes nothing",
            state.read_text() == "a-volume\n" and Path(tree).exists() and len(listed.listed) == 1
            and "a-volume" in listed.message(),
            listed.report(),
        )
        listed = leaving(claim.StackLeft(own, empties), listing=True, teardown="true")
        suite.ok(
            "⛔ and where a teardown runs first, says that what is left is not established",
            "nor is what its stack left" in listed.message()
            and "a-volume" not in listed.message(),
            listed.report(),
        )
        listed = leaving(claim.StackLeft("exit 1", empties), listing=True)
        suite.ok(
            "⛔ a list-only run keeps a tree whose listing fails, as the removing run does",
            not listed.listed and "unanswered" in listed.message(),
            listed.report(),
        )
        ticks = iter([0.0, 0.0])
        report = leaving(claim.StackLeft(own, empties),
                         clock=lambda: next(ticks, float(BUDGET_SECONDS)))
        suite.ok(
            "⛔ a sweep out of time removes neither what was left nor the tree, and says so",
            Path(tree).exists() and state.read_text() == "a-volume\n"
            and "was not asked" in report.message(),
            report.report(),
        )
        report = leaving(claim.StackLeft(own, empties))
        suite.ok(
            "⛔ the sweep removes what the stack left with the tree, and tells the person",
            not Path(tree).exists() and state.read_text() == ""
            and all("removed `a-volume`" in said
                    for said in (report.message(), report.told(), report.report())),
            report.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        report = sweep(work, [], "procedure", tree_dir=_trees(tmp), occupants=lambda _p: [],
                       left_behind=claim.StackLeft("echo a-volume", "exit 1"))
        suite.ok(
            "⛔ and what it keeps is told with the reason, the tree going all the same",
            not Path(tree).exists() and "kept `a-volume`" in report.message()
            and "as its own too" in report.message(),
            report.report(),
        )

    print("\na resource whose tree is gone is named, and stopped only by a stated command:")

    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        live = str(Path(_trees(tmp)) / "2-live")
        claim.take(work, "feature/2-live", live)
        gone = os.path.realpath(_trees(tmp)) + "/9-gone"
        state, log = Path(tmp) / "running", Path(tmp) / "stopped"
        listing = f"cat '{state}'"

        def running(*lines: str) -> None:
            state.write_text("".join(f"{line}\n" for line in lines))

        def swept(
            *,
            resources_running: str | None = None,
            resource_stop: str | None = None,
            listing: bool = False,
            clock: Seconds = time.monotonic,
        ) -> Report:
            return sweep(work, [], "procedure", tree_dir=_trees(tmp),
                         occupants=lambda _p: [], resources_running=resources_running,
                         resource_stop=resource_stop, listing=listing, clock=clock)

        running(f"{gone}\tstack-gone", f"{os.path.realpath(live)}\tstack-live",
                f"{os.path.realpath(work)}\tstack-main")
        report = swept()
        suite.ok(
            "a project stating no listing has nothing listed, and its sweep is what it was",
            not report.orphans and "stack-gone" not in report.report(),
            report.report(),
        )
        report = swept(resources_running=listing)
        suite.ok(
            "⛔ a resource whose tree is gone is named on the event, with the tree it was for",
            [(o.tree, o.resource) for o in report.orphans] == [(gone, "stack-gone")]
            and "stack-gone" in report.message() and gone in report.message(),
            report.report(),
        )
        suite.ok(
            "⛔ and a resource whose tree is still here is not, the main checkout included",
            "stack-live" not in report.report() and "stack-main" not in report.report(),
            report.report(),
        )
        suite.ok(
            "⛔ nothing is stopped where no stop command is stated, and the report says so",
            Path(state).read_text().count("stack-gone") == 1
            and not report.orphans[0].stopped and "no stop command" in report.message(),
            report.report(),
        )
        running("trees/9-gone\tstack-relative")
        report = swept(resources_running=listing)
        suite.ok(
            "a relative tree path is read against the main checkout",
            [o.tree for o in report.orphans]
            == [os.path.join(os.path.realpath(work), "trees", "9-gone")],
            report.report(),
        )
        running("a line with no tree in it")
        report = swept(resources_running=listing)
        suite.ok(
            "⛔ a line naming no tree is named as unread, never guessed at",
            not report.orphans and "names no tree" in report.message()
            and "a line with no tree in it" in report.message(),
            report.report(),
        )
        report = swept(resources_running="echo away >&2; exit 1")
        suite.ok(
            "⛔ a listing that fails is unanswered on the event, never read as nothing running",
            not report.orphans and "went unanswered" in report.message()
            and "away" in report.message(),
            report.report(),
        )
        ticks = iter([0.0])
        report = swept(resources_running=f"touch '{log}'",
                       clock=lambda: next(ticks, float(BUDGET_SECONDS)))
        suite.ok(
            "⛔ a listing the sweep's bound leaves no time for is not asked, and that is reported",
            not log.exists() and "not asked" in report.message(),
            report.report(),
        )

        running(f"{gone}\tstack-gone")
        stop = (f'printf "%s|%s\\n" "$MJOLNIR_TREE" "$MJOLNIR_RESOURCE" >> \'{log}\'; '
                f": > '{state}'")
        report = swept(resources_running=listing, resource_stop=stop, listing=True)
        suite.ok(
            "⛔ a list-only run names the resource and runs no stop, saying a removing sweep would",
            not log.exists() and [(o.resource, o.stopped) for o in report.orphans]
            == [("stack-gone", False)] and "a list runs none" in report.message(),
            report.report(),
        )
        report = swept(resources_running=listing, resource_stop=stop)
        suite.ok(
            "⛔ a stated stop runs once per resource, told the tree and the resource",
            log.read_text() == f"{gone}|stack-gone\n",
            log.read_text() if log.exists() else "it did not run",
        )
        suite.ok(
            "⛔ and a stop the listing no longer names is reported stopped, on the event",
            [o.stopped for o in report.orphans] == [True] and "stopped by" in report.message(),
            report.report(),
        )
        running(f"{gone}\tstack-gone")
        report = swept(resources_running=listing, resource_stop="true")
        suite.ok(
            "⛔ a stop that exits zero is read back, and one still listed is still up",
            [o.stopped for o in report.orphans] == [False]
            and "still names it" in report.message(),
            report.report(),
        )
        other = Path(tmp) / "another-clone"
        other.mkdir()
        outside_path = os.path.realpath(tmp) + "/elsewhere/9-gone"
        running(f"{os.path.realpath(other)}\tsomebody-elses-stack",
                f"{outside_path}\tstack-outside")
        log.unlink()
        report = swept(resources_running=listing, resource_stop=stop)
        suite.ok(
            "⛔ a path still there is not gone, whatever repository it belongs to",
            "somebody-elses-stack" not in report.report(),
            report.report(),
        )
        suite.ok(
            "⛔ and a gone path outside the tree directory is named and never stopped",
            [(o.resource, o.stopped) for o in report.orphans] == [("stack-outside", False)]
            and not log.exists() and "not under this project's tree directory" in report.message(),
            report.report(),
        )
        running(f"{gone}\tstack-gone")
        report = swept(resources_running=listing, resource_stop="echo refused; exit 4")
        suite.ok(
            "⛔ a stop that fails is reported with its exit and what it said",
            [o.stopped for o in report.orphans] == [False]
            and "exited 4" in report.message() and "refused" in report.message(),
            report.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        real_checkout = claim.main_checkout

        def unreadable_checkout(root: str | Path) -> str:
            raise claim.ClaimError("the main checkout could not be read")

        claim.main_checkout = git_refs.main_checkout = unreadable_checkout
        try:
            report = sweep(work, [], "procedure", tree_dir=_trees(tmp),
                           occupants=lambda _p: [], remove=_never_removes(),
                           read=lambda _b: _landed_status(tree),
                           resources_running="true")
        finally:
            claim.main_checkout = git_refs.main_checkout = real_checkout
        suite.ok(
            "⛔ a pass that cannot run is unestablished, and the tree verdicts are kept",
            len(report.verdicts) == 1 and "the main checkout could not be read" in report.message(),
            report.report(),
        )
        listing = f"printf '%s\\tstack-a\\n' '{os.path.realpath(tree)}'"
        report = sweep(work, [], "procedure", tree_dir=_trees(tmp), occupants=lambda _p: [],
                       resources_running=listing)
        suite.ok(
            "⛔ asked after the removals, so a tree this sweep removed counts as gone",
            len(report.removed) == 1
            and [o.resource for o in report.orphans] == ["stack-a"],
            report.report(),
        )

    print("\nthe project's teardown runs before the removal:")

    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        ran = Path(tmp) / "ran"

        def torn(command: str, *, clock: Seconds = time.monotonic) -> Report:
            return sweep(work, [], "procedure", tree_dir=_trees(tmp), teardown=command,
                         occupants=lambda _p: [], clock=clock)

        report = torn("echo the reason; exit 3")
        suite.ok(
            "⛔ a teardown that fails keeps the landed tree, and the person is told why",
            Path(tree).exists() and not report.removed
            and "exited 3" in report.message() and "the reason" in report.message(),
            report.report(),
        )
        # A clock that reads one second before the budget once the tree's own readings are done.
        ticks = iter([0.0, 0.0])
        report = torn(f"touch '{ran}'", clock=lambda: next(ticks, BUDGET_SECONDS - 1.0))
        suite.ok(
            "⛔ a teardown the sweep's bound leaves no time for does not run, and is reported",
            Path(tree).exists() and not ran.exists() and "did not run" in report.message(),
            report.report(),
        )
        # Five seconds of the same budget left, and a command longer than that.
        ticks = iter([0.0, 0.0])
        report = torn("sleep 20", clock=lambda: next(ticks, BUDGET_SECONDS - 5.0))
        suite.ok(
            "⛔ and one that outlasts what is left is stopped, and is reported",
            Path(tree).exists() and "did not finish in 5s" in report.message(),
            report.report(),
        )
        report = torn(f'echo "$MJOLNIR_TREE" > \'{ran}\'')
        suite.ok(
            "a teardown that succeeds is told the tree, and the removal follows it",
            not Path(tree).exists() and len(report.removed) == 1
            and ran.read_text().strip() == os.path.realpath(_trees(tmp)) + "/1-landed"
            and "teardown ran" in report.message(),
            report.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        tree, ran = str(Path(_trees(tmp)) / "2-in-flight"), Path(tmp) / "ran"
        claim.take(work, "feature/2-in-flight", tree)
        sweep(work, [], "never", tree_dir=_trees(tmp), teardown=f"touch '{ran}'",
              occupants=lambda _p: [])
        suite.ok(
            "⛔ a tree the sweep keeps is never torn down",
            Path(tree).exists() and not ran.exists(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        tree = str(Path(_trees(tmp)) / "2-in-flight")
        claim.take(work, "feature/2-in-flight", tree)
        report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [])
        suite.ok(
            "a branch that has not landed is never removed by the sweep",
            Path(tree).exists() and not report.removed,
            report.report(),
        )
        suite.ok(
            "and the report says which reading kept it, rather than that it was skipped",
            any("has not landed" in v.reason for v in report.kept),
            report.report(),
        )
        # ⛔ § 7's route to the person: the same claim, with nothing behind it, is the person's
        # and is put to nobody, where the same tree read as nobody's is said unprompted.
        asked_first = [v for v in report.kept if v.attention]
        person_report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                       person=lambda _branch: True)
        suite.ok(
            "⛔ a claim with nothing behind it on an item the person writes by hand is kept as "
            "theirs, and said to nobody unprompted",
            bool(asked_first) and Path(tree).exists()
            and any("by hand" in v.reason and not v.attention for v in person_report.kept)
            and "2-in-flight" not in person_report.message(),
            person_report.report(),
        )
        unread_report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                       person=lambda _branch: None)
        suite.ok(
            "⛔ a route that went unread keeps the claim's own reading and names what it lost",
            any(v.attention and any("by hand" in u for u in v.unestablished)
                for v in unread_report.kept),
            unread_report.report(),
        )
        # ⛔ The arm § 10 cares about most: a branch whose landing could not be *established* reads
        # exactly like one that has not landed, and only one of the two is a sentence a reader can
        # act on. What the host could not answer is carried through rather than collapsed.
        half = claim.Status(
            True,
            "0" * 40,
            claim.Holder(),
            claim.Liveness(
                True,
                "the ref carries commits beyond the integration branch",
                unestablished=["what the host records about this branch's pull requests"],
            ),
            False,
        )
        unreadable = sweep(work, [], "never", tree_dir=_trees(tmp), read=lambda _b: half, occupants=lambda _p: [])
        suite.ok(
            "⛔ a branch whose landing the host could not answer for is kept, not removed",
            Path(tree).exists() and not unreadable.removed,
            unreadable.report(),
        )
        suite.ok(
            "and the report says which answer was missing rather than only that it was kept",
            "what the host records" in unreadable.report(),
            unreadable.report(),
        )

    print("\nclean is not disposability:")

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        (Path(tree) / ".gitignore").write_text("secret.env\nbuild/\nlink\n")
        claim.git(tree, "add", ".gitignore")
        claim.git(tree, "commit", "--quiet", "-m", "ignore some things")
        (Path(tree) / "secret.env").write_text("a credential minted by hand\n")
        # ⛔ The committed `.gitignore` moves the branch off the integration tip, so the landed
        # reading is taken again rather than assumed: this fixture is about the oracle and must
        # not pass because the branch stopped reading as landed.
        read: Read = lambda _b: _landed_status(tree)  # noqa: E731
        report = sweep(work, [], "never", tree_dir=_trees(tmp), read=read, occupants=lambda _p: [])
        suite.ok(
            "a tree holding an ignored file no rebuild writes again is kept",
            Path(tree).exists() and not report.removed,
            report.report(),
        )
        suite.ok(
            "and the file is named, so the reader can rescue it",
            any("secret.env" in p for v in report.kept for p in v.paths),
            report.report(),
        )
        # The planted exemption: with the same path declared regenerable the tree goes. This is
        # what makes the assertion above an assertion about the oracle rather than about `kept`
        # being the default.
        gone_report = sweep(work, ["secret.env"], "never", tree_dir=_trees(tmp), read=read,
                            occupants=lambda _p: [])
        suite.ok(
            "⛔ and with that path declared regenerable the same tree is removed",
            not Path(tree).exists() and len(gone_report.removed) == 1,
            gone_report.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        (Path(tree) / ".gitignore").write_text("link\nlinks/\n")
        claim.git(tree, "add", ".gitignore")
        claim.git(tree, "commit", "--quiet", "-m", "ignore the links")
        outside = Path(tmp) / "outside"
        outside.mkdir()
        (outside / "material.txt").write_text("not in any tree\n")
        os.symlink(str(outside / "material.txt"), str(Path(tree) / "link"))
        (Path(tree) / "links").mkdir()
        os.symlink(str(outside), str(Path(tree) / "links" / "whole"))
        read = lambda _b: _landed_status(tree)  # noqa: E731
        keeping, _unknown = precious(tree, [])
        suite.ok(
            "an ignored symlink is not precious, however it is ignored",
            keeping == [],
            str(keeping),
        )
        report = sweep(work, [], "never", tree_dir=_trees(tmp), read=read, occupants=lambda _p: [])
        suite.ok(
            "so a tree holding only ignored symlinks is removed",
            not Path(tree).exists() and len(report.removed) == 1,
            report.report(),
        )
        suite.ok(
            "and what the symlink pointed at is untouched, which is why the exemption is safe",
            (outside / "material.txt").exists(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        (Path(tree) / ".gitignore").write_text("cache/\n")
        claim.git(tree, "add", ".gitignore")
        claim.git(tree, "commit", "--quiet", "-m", "ignore the cache")
        deep = Path(tree) / "a" / "b" / "cache"
        deep.mkdir(parents=True)
        (deep / "object").write_text("rebuilt on demand\n")
        suite.ok(
            "a bare name covers the path wherever it appears, per § 10's matching rule",
            covered("a/b/cache/object", ["cache"]) == "cache",
        )
        suite.ok(
            "and an entry naming a directory covers everything beneath it",
            covered("build/out/thing.o", ["build"]) == "build",
        )
        suite.ok(
            "while a name that matches nothing in the path covers nothing",
            covered("a/b/cache/object", ["dist"]) is None,
        )
        keeping, _unknown = precious(tree, ["cache"])
        suite.ok("so the tree reads as holding nothing precious", keeping == [], str(keeping))

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        (Path(tree) / "uncommitted.txt").write_text("work nobody has committed\n")
        read = lambda _b: _landed_status(tree)  # noqa: E731
        report = sweep(work, ["*"], "never", tree_dir=_trees(tmp), read=read, occupants=lambda _p: [])
        suite.ok(
            "⛔ an untracked change keeps the tree even with everything declared regenerable",
            Path(tree).exists() and not report.removed,
            report.report(),
        )
        suite.ok(
            "and it is named, the regenerable list reaching ignored paths only",
            any("uncommitted.txt" in p for v in report.kept for p in v.paths),
            report.report(),
        )

    print("\nthe trees that are never touched:")

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        remover = _never_removes()
        report = sweep(
            work, [], "never", read=lambda _b: None, remove=remover, occupants=lambda _p: []
        )
        suite.ok(
            "the main checkout is not a tree the sweep looks at at all",
            all(os.path.realpath(v.path) != os.path.realpath(work) for v in report.verdicts),
            report.report(),
        )
        suite.ok(
            "a claim that could not be read removes nothing, and says what was missing",
            not remover.seen and any(v.unestablished for v in report.kept),
            report.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        remover = _never_removes()
        report = sweep(
            work,
            [],
            "never",
            remove=remover,
            occupants=lambda _p: [(4242, "another-session")],
        )
        suite.ok(
            "a tree another live session occupies is kept, and nothing is asked to remove it",
            not remover.seen and Path(tree).exists(),
            report.report(),
        )
        suite.ok(
            "and the occupant is named, so the reader need not look it up",
            any("4242" in v.reason for v in report.kept),
            report.report(),
        )
        unreadable = sweep(work, [], "never", tree_dir=_trees(tmp), remove=remover, occupants=lambda _p: None)
        suite.ok(
            "⛔ an unreadable open-file table is unestablished and not idle, so the tree stays",
            not remover.seen and any(v.unestablished for v in unreadable.kept),
            unreadable.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        remover = _never_removes()
        # ⛔ The shipped reading and not a stub for it, and this process's own working directory
        # rather than an argument: a session pinned to its tree is a session whose cwd *is* the
        # tree, which is the whole of what `claim.standing_in` asks. A lambda here would assert
        # the sweep honours a verdict and say nothing about how that verdict is reached.
        here = os.getcwd()
        try:
            os.chdir(tree)
            report = sweep(work, [], "never", tree_dir=_trees(tmp), remove=remover, occupants=lambda _p: [])
        finally:
            os.chdir(here)
        suite.ok(
            "⛔ the caller's own tree is stopped on rather than removed, even though it landed",
            not remover.seen and Path(tree).exists(),
            report.report(),
        )
        suite.ok(
            "and the stop says what clears it — leaving, and a later sweep where there is no exit",
            any("standing in it" in v.reason and "later sweep" in v.reason for v in report.kept),
            report.report(),
        )
        # ⛔ The other end of the same proof, which is what makes it end to end rather than an
        # assertion about one call: the later session is this process once it has left, running
        # the identical sweep with nothing injected into the reading, and the tree goes.
        gone_report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [])
        suite.ok(
            "⛔ and a later session, standing outside it, removes the tree the pinned one left",
            not Path(tree).exists() and len(gone_report.removed) == 1,
            gone_report.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, _tree = _landed_world(tmp)
        helper = Path(work) / ".helpers" / "one"
        claim.git(work, "worktree", "add", "--quiet", "--detach", str(helper))
        outside = Path(tmp) / "by-hand"
        claim.git(work, "worktree", "add", "--quiet", "--detach", str(outside))
        report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [])
        named = {os.path.realpath(v.path): v for v in report.kept}
        suite.ok(
            "⛔ a tree outside the stated tree directory is named and not removed, whether the "
            "harness cut it inside the checkout or a person cut it beside the checkout",
            helper.exists()
            and outside.exists()
            and all(
                os.path.realpath(p) in named
                and "not under this project's tree directory" in named[os.path.realpath(p)].reason
                for p in (helper, outside)
            ),
            report.report(),
        )
        suite.ok(
            "and neither prompts anybody, a tree nobody cut for an item being nobody's to act on",
            all(not named[os.path.realpath(p)].attention for p in (helper, outside)),
            report.message(),
        )

    # ⛔ **The anchor, which every fixture above misses by stating an absolute directory.** Found
    # by running the shipped sweep on this repository rather than by reading: a relative `tree_dir`
    # joined to the caller's own tree resolves one level too deep, every real tree reads as
    # outside, and the carrier becomes the no-op it exists to end.
    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        here = os.getcwd()
        try:
            # Standing in the tree, which is where this carrier's own session usually is.
            os.chdir(tree)
            resolved = claim.tree_root(
                "../../trees", claim.git(work, "rev-parse", "--show-toplevel").stdout.strip()
            )
            suite.ok(
                "⛔ a relative tree directory resolves against the main checkout, not the caller",
                os.path.realpath(str(resolved)) == os.path.realpath(_trees(tmp)),
                f"{resolved} vs {_trees(tmp)}",
            )
            found = registered(work, "../../trees")
            suite.ok(
                "so the project's own trees read as inside it, from a session standing in one",
                any(
                    os.path.realpath(t.path) == os.path.realpath(tree) and not t.outside
                    for t in found
                ),
                str([(t.path, t.outside) for t in found]),
            )
        finally:
            os.chdir(here)
        suite.ok(
            "and an absolute directory is taken as stated, which is what the fixtures above pass",
            claim.tree_root(_trees(tmp), work) == _trees(tmp),
        )

    # ⛔ The other direction of the same scope, and the one a review found as a silent no-op: § 10
    # names a project that nests its trees **inside** its checkout, and the helper-tree reading
    # answers *not a work tree* for every one of them — so the sweep pruned nothing there and
    # reported each landed tree as a helper's, which is the one reason the surface keeps quiet.
    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        inside = Path(work) / ".worktrees"
        inside.mkdir()
        branch, tree = "feature/6-nested", str(inside / "6-nested")
        claim.take(work, branch, tree)
        for key, value in (("user.email", "n"), ("user.name", "N")):
            claim.git(tree, "config", key, value)
            claim.git(work, "config", key, value)
        (Path(tree) / "nested.txt").write_text("the work\n")
        claim.git(tree, "add", "nested.txt")
        claim.git(tree, "commit", "--quiet", "-m", "the work")
        claim.git(tree, "push", "--quiet", "--force", "origin", f"HEAD:{claim.REFS_PREFIX}{branch}")
        (Path(work) / "nested.txt").write_text("the work\n")
        claim.git(work, "add", "nested.txt")
        claim.git(work, "commit", "--quiet", "-m", "squashed")
        claim.git(work, "push", "--quiet", "origin", "main")
        under = sweep(work, [], "never", tree_dir=str(inside), occupants=lambda _p: [])
        suite.ok(
            "⛔ a tree under a tree directory that is itself inside the checkout is pruned, not "
            "read as a helper's",
            not Path(tree).exists() and len(under.removed) == 1,
            under.report(),
        )

    # ⛔ The depth half of the same scope, in a world of its own because the arm above asserts a
    # removal and this one plants something inside the tree that would be removed. ⚠️ The tree is
    # placed rather than measured: what a harness was observed doing is cutting helpers' trees at
    # its managed root, and this is the other direction the same comparison has to answer -- a
    # worktree registered under the configured directory at a depth no leaf has.
    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        inside = Path(work) / ".worktrees"
        inside.mkdir()
        branch, tree = "feature/9-deep", str(inside / "9-deep")
        claim.take(work, branch, tree)
        helper = Path(tree) / ".claude" / "worktrees" / "helper"
        helper.parent.mkdir(parents=True, exist_ok=True)
        claim.git(work, "worktree", "add", str(helper), "-b", "chore/helper", "HEAD")
        seen = registered(work, str(inside))
        mine = [t for t in seen if os.path.realpath(t.path) == os.path.realpath(tree)]
        theirs = [t for t in seen if os.path.realpath(t.path) == os.path.realpath(str(helper))]
        suite.ok(
            "⛔ a worktree registered inside a work tree reads as outside the scope, being a "
            "level deeper than the leaf",
            len(theirs) == 1 and theirs[0].outside,
            str([(t.path, t.outside) for t in seen]),
        )
        suite.ok(
            "while the work tree holding it is still this project's",
            len(mine) == 1 and not mine[0].outside,
            str([(t.path, t.outside) for t in seen]),
        )
        # ⚠️ And the consequence this project's own `regenerable` comment states: a tree still
        # holding one is kept and the path reported, rather than removed with it inside. Measured
        # here rather than asserted of the oracle -- the helper's directory is untracked content
        # no rebuild writes again, which is the oracle's own reading and not a second rule.
        held_report = sweep(work, [], "never", tree_dir=str(inside), occupants=lambda _p: [])
        suite.ok(
            "⛔ so the work tree is kept rather than removed with a helper's tree inside it",
            Path(tree).exists() and not held_report.removed and helper.exists(),
            held_report.report(),
        )
        suite.ok(
            "and the report names the path a reader would want to rescue",
            ".claude/worktrees/helper" in held_report.report(),
            held_report.report(),
        )
        # And the fallback, which is what the sweep had before the directory was passed in: with
        # no directory stated the same tree reads as a helper's and is kept. Stated as the weaker
        # reading rather than left to look like a bug.
        _origin2, work2 = _world(tmp, "second")
        inside2 = Path(work2) / ".worktrees"
        inside2.mkdir()
        claim.take(work2, "feature/7-nested", str(inside2 / "7-nested"))
        blind = sweep(work2, [], "never", occupants=lambda _p: [])
        suite.ok(
            "while with no tree directory stated the helper-tree reading answers instead",
            any("not under this project's tree directory" in v.reason for v in blind.kept),
            blind.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        report = sweep(
            work,
            [],
            "never",
            remove=lambda _b, _t: ("", "refused: the tree holds something git does not track"),
            occupants=lambda _p: [],
        )
        suite.ok(
            "a landed tree whose release was refused is kept, and the refusal is carried through",
            Path(tree).exists() and any("refused" in v.reason for v in report.kept),
            report.report(),
        )
        suite.ok(
            "⛔ and it reaches the person, rather than being swallowed as an ordinary kept tree",
            "refused" in report.message(),
            report.message(),
        )

    # Plant: a locked tree through the remover that ships, which git refuses to remove.
    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        claim.git(work, "worktree", "lock", tree)
        report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [])
        suite.ok(
            "⛔ a locked tree is kept and the person is told it was not removed",
            Path(tree).exists()
            and not report.removed
            and "**not** removed" in report.message(),
            report.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        claim.take(work, "feature/5-quiet", str(Path(_trees(tmp)) / "5-quiet"))
        live_status = claim.Status(
            True,
            "0" * 40,
            claim.Holder(),
            claim.Liveness(True, "an open pull request references the ref"),
            False,
        )
        ordinary = sweep(
            work, [], "never", tree_dir=_trees(tmp), read=lambda _b: live_status,
            occupants=lambda _p: []
        )
        suite.ok(
            "⚠️ while a tree whose branch is live says nothing at all, that being every tree "
            "somebody is working in",
            bool(ordinary.kept) and ordinary.message() == "",
            ordinary.message() or ordinary.report(),
        )
        # ⛔ The other half of the same table, and the one the quiet arm must not swallow: § 10
        # makes an orphaned candidate a person's call, so the sweep that finds one says so.
        orphaned = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [])
        suite.ok(
            "⛔ but an orphaned candidate is said, that being the reading § 10 asks about",
            "has not landed" in orphaned.message(),
            orphaned.message() or orphaned.report(),
        )

    print("\nthe published ref is `delete_branch`'s and nobody else's:")

    for stated, expected in (("procedure", False), ("host", True), ("never", True)):
        with tempfile.TemporaryDirectory() as tmp:
            work, branch, tree = _landed_world(tmp)
            report = sweep(work, [], stated, tree_dir=_trees(tmp), occupants=lambda _p: [])
            standing_ref = claim.remote_ref_sha(work, "origin", branch)
            suite.ok(
                f"under `{stated}` the published ref "
                + ("stands" if expected else "is deleted by this carrier"),
                (standing_ref is not None) == expected and len(report.removed) == 1,
                f"ref {'present' if standing_ref else 'gone'}; {report.report()}",
            )
            suite.ok(
                f"and under `{stated}` the tree and the local branch go either way",
                not Path(tree).exists()
                and not claim._local_branch(work, branch),  # noqa: SLF001
                report.report(),
            )

    print("\nbounded, and it says what it did not reach:")

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, _tree = _landed_world(tmp)
        for index in (2, 3):
            claim.take(work, f"feature/{index}-more", str(Path(_trees(tmp)) / f"{index}-more"))
        ticks = iter([0.0] + [100.0] * 20)
        remover = _never_removes()
        report = sweep(
            work,
            [],
            "never",
            budget=10,
            clock=lambda: next(ticks),
            remove=remover,
            occupants=lambda _p: [],
        )
        suite.ok(
            "a budget that runs out stops the sweep rather than overrunning the hook's timeout",
            not report.verdicts and not remover.seen,
            report.report(),
        )
        suite.ok(
            "and names every tree it did not look at, rather than reporting them in order",
            len(report.unreached) == 3,
            report.report(),
        )
        suite.ok(
            "and the count is in the report a reader sees",
            "not looked at" in report.report(),
            report.report(),
        )

    print("\na kept tree is re-examined, never remembered:")

    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        tree = str(Path(_trees(tmp)) / "4-kept")
        claim.take(work, "feature/4-kept", tree)
        reads_asked: list[str] = []

        def read_counted(branch: str) -> claim.Status:
            reads_asked.append(branch)
            return claim.Status(
                True, "0" * 40, claim.Holder(), claim.Liveness(True, "a helper holds it"), False
            )

        first = sweep(work, [], "never", tree_dir=_trees(tmp), read=read_counted,
                      occupants=lambda _p: [])
        second = sweep(work, [], "never", tree_dir=_trees(tmp), read=read_counted,
                       occupants=lambda _p: [])
        suite.ok(
            "⛔ the second sweep reads the same tree again rather than recalling a verdict",
            len(reads_asked) == 2,
            f"the reading was taken {len(reads_asked)} time(s)",
        )
        suite.ok(
            "and reaches the same answer, there being no store for either run to disagree with",
            [v.reason for v in first.kept] == [v.reason for v in second.kept],
        )
        suite.ok(
            "and no sweep wrote anything into the tree it kept",
            sorted(p.name for p in Path(tree).iterdir()) == [".git", "README.md"],
            str(sorted(p.name for p in Path(tree).iterdir())),
        )

    print("\nthe event that opens a session:")

    with tempfile.TemporaryDirectory() as tmp:
        bare = Path(tmp) / "states-nothing"
        bare.mkdir()
        swept_runs: list[str] = []

        def record_ran(*_a: object, **_k: object) -> Report:
            swept_runs.append("ran")
            return Report()

        said = answer({"cwd": str(bare)}, run=record_ran)
        suite.ok(
            "⛔ a project that states no configuration is answered with silence and not a report",
            said == {} and not swept_runs,
            str(said),
        )

    with tempfile.TemporaryDirectory() as tmp:
        where = Path(tmp) / "in-place"
        (where / ".claude").mkdir(parents=True)
        shutil.copy(
            Path(__file__).resolve().parent.parent / "config" / "examples" / "none.yaml",
            where / ".claude" / "mjolnir.yaml",
        )
        swept_runs = []
        said = answer({"cwd": str(where)}, run=record_ran)
        suite.ok(
            "⛔ and a project that cuts no tree is answered with silence, its key being null",
            said == {} and not swept_runs,
            str(said),
        )

    # ⛔ What a configuration that is stated and does not resolve is answered with, held against
    # **the reader's own answer for that root** and never against a substring of this arm's fixed
    # prefix. The assertion these replace matched `did not resolve`, which is the arm's own text:
    # it was green with the reason absent, which is the state #257 was filed on, and green with
    # the exception absent too.
    shipped = Path(__file__).resolve().parent.parent / "config" / "examples"
    reader = shared_reader()
    assert reader is not None, "the configuration reader beside this script is not reachable"

    with tempfile.TemporaryDirectory() as tmp:
        where = Path(tmp) / "one-key-short"
        (where / ".claude").mkdir(parents=True)
        # A configuration one **required** key short, which is the state § 1 says a change making
        # a key required creates on purpose: the stop names the key and the repair is one line.
        whole = (shipped / "github-issues.yaml").read_text(encoding="utf-8")
        kept: list[str] = []
        dropping = False
        for line in whole.splitlines(keepends=True):
            if line.startswith("deploy:"):
                dropping = True
                continue
            if dropping and (not line.strip() or line.startswith((" ", "#"))):
                continue
            dropping = False
            kept.append(line)
        (where / ".claude" / "mjolnir.yaml").write_text("".join(kept), encoding="utf-8")

        stop = reader.why_refused(str(where))
        said = answer({"cwd": str(where)})
        message = str(said.get("systemMessage", ""))
        suite.ok(
            "⚠️ while a configuration that is stated and does not resolve is reported",
            bool(message),
            str(said),
        )
        suite.ok(
            "⛔ and the message carries the reader's own first stop, not the exception's class",
            bool(stop) and stop in message,
            f"the reader said {stop!r}; the arm said {message!r}",
        )
        suite.ok(
            "⛔ and a configuration stopped on by a required key is answered with that key",
            "deploy" in message and "ConfigError" not in message,
            message,
        )
        suite.ok(
            "and the arm interrupts nothing: one message to the person and no decision",
            set(said) == {"systemMessage"} and "hookSpecificOutput" not in json.dumps(said),
            str(said),
        )
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["sweep", "--skills-root", str(where)])
        suite.ok(
            "⛔ and the CLI arm answers with the same reason for the same configuration",
            code == 1 and stop in out.getvalue(),
            out.getvalue(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        where = Path(tmp) / "long-stop"
        (where / ".claude").mkdir(parents=True)
        # ⚠️ A refusal that interpolates the project's own stated value, which is the case
        # `refusal_text`'s cut exists for: sixty thousand characters of it here.
        (where / ".claude" / "mjolnir.yaml").write_text(
            (shipped / "github-issues.yaml")
            .read_text(encoding="utf-8")
            .replace("kind: worktree", 'kind: "' + "x" * 60000 + '"', 1),
            encoding="utf-8",
        )
        stop = reader.why_refused(str(where))
        message = str(answer({"cwd": str(where)}).get("systemMessage", ""))
        suite.ok(
            "⛔ and a long stop is cut by the one implementation rather than by a copy here",
            len(stop) <= reader.STOP_LIMIT + len(" […]") and stop.endswith("[…]"),
            f"{len(stop)} characters, ending {stop[-8:]!r}",
        )
        suite.ok(
            "and the arm appends that stop whole, cutting nothing of its own",
            message.endswith(stop),
            message[-80:],
        )

    with tempfile.TemporaryDirectory() as tmp:
        where = Path(tmp) / "configured"
        (where / ".claude").mkdir(parents=True)
        shutil.copy(shipped / "github-issues.yaml", where / ".claude" / "mjolnir.yaml")
        quiet = answer({"cwd": str(where)}, run=_no_sweep)
        suite.ok(
            "⚠️ a sweep with nothing to say says nothing, this event firing on every session",
            quiet == {},
            str(quiet),
        )
        def loud_sweep(*_a: object, **_k: object) -> Report:
            return Report(
                verdicts=[Verdict("/a/tree", "feature/9-x", True, "its branch landed")]
            )

        loud = answer({"cwd": str(where)}, run=loud_sweep)
        suite.ok(
            "⛔ and a sweep that removed a tree says so, to the person rather than into context",
            "systemMessage" in loud and "additionalContext" not in json.dumps(loud),
            str(loud),
        )
        failed = answer({"cwd": str(where)}, run=_raises)
        suite.ok(
            "a sweep that could not run reports that it examined nothing, and interrupts nothing",
            "did not run" in str(failed.get("systemMessage", "")),
            str(failed),
        )

    out = io.StringIO()
    code = hook(io.StringIO("not json at all"), out=out)
    suite.ok(
        "a payload that is not readable at all interrupts nothing and says nothing",
        code == 0 and out.getvalue() == "",
        out.getvalue(),
    )

    print("\nwork git already has, which a status cannot see:")

    # ⛔ The worst defect of this carrier's first draft, planted both ways. A branch pushed,
    # squash-merged and then committed to once more without pushing reads **landed** — the landed
    # test is taken against the published ref — while `git status` is empty, because the work is
    # committed. The tree was removed and the local branch force-deleted.
    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        (Path(tree) / "followup.txt").write_text("a fix nobody pushed\n")
        claim.git(tree, "add", "followup.txt")
        claim.git(tree, "commit", "--quiet", "-m", "the follow-up fix")
        held = claim.status(work, branch, "origin")
        suite.ok(
            "the fixture is the dangerous shape: landed, clean, and carrying an unpushed commit",
            bool(held.liveness and held.liveness.landed)
            and claim.git(tree, "status", "--porcelain").stdout.strip() == ""
            and prune_precious_is_empty(tree),
            held.report(),
        )
        report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [])
        suite.ok(
            "⛔ a landed tree carrying a commit the reading never saw is kept, not removed",
            Path(tree).exists() and not report.removed,
            report.report(),
        )
        suite.ok(
            "and the commit is named, so a reader can see what would have been lost",
            any("the follow-up fix" in p for v in report.kept for p in v.paths),
            report.report(),
        )
        suite.ok(
            "and it reaches the person rather than sitting in the full report alone",
            "never saw" in report.message(),
            report.message(),
        )

    # The must-remove counterpart: the identical fixture with nothing unpushed goes.
    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        carried, unread = unpushed(tree, claim.remote_ref_sha(work, "origin", branch))
        suite.ok(
            "⛔ and with nothing unpushed the same reading finds no commit to keep it for",
            carried == [] and unread == [],
            f"{carried} {unread}",
        )
        gone_report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [])
        suite.ok(
            "so the tree is removed, which is what makes the arm above an assertion",
            not Path(tree).exists() and len(gone_report.removed) == 1,
            gone_report.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        behind = claim.git(tree, "rev-parse", "HEAD").stdout.strip()
        carried, unread = unpushed(tree, "0" * 40)
        suite.ok(
            "a comparison that cannot be made keeps the tree and says so",
            carried == [] and bool(unread),
            f"{carried} {unread}",
        )
        suite.ok(
            "and a reading taken on no commit at all is unestablished rather than clean",
            unpushed(tree, None) == ([], ["which commit the landed reading was taken on"]),
            str(unpushed(tree, None)),
        )
        suite.ok("the fixture's head was readable, so the arm above is the one asserted",
                 bool(behind))

    print("\nthe ref the host deleted on merge:")

    # ⛔ The second firing defect: under § 2's `delete_branch: host` the ref is gone by the time
    # any sweep runs, and a reading that answered *nothing could be established* made this carrier
    # a no-op on exactly the projects whose refs are tidied up for them.
    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        claim.git(work, "push", "--quiet", "origin", "--delete", branch)
        held = claim.status(work, branch, "origin")
        suite.ok(
            "a ref the host deleted still answers *landed*, read from the branch on this machine",
            held.taken is False and bool(held.liveness and held.liveness.landed),
            held.report(),
        )
        suite.ok(
            "and the claim is still free, which is what every other caller keys on",
            not claim.claim_free(work, branch)[0] is False,
        )
        report = sweep(work, [], "host", tree_dir=_trees(tmp), occupants=lambda _p: [])
        suite.ok(
            "⛔ so the sweep prunes under `host` rather than doing nothing forever",
            not Path(tree).exists() and len(report.removed) == 1,
            report.report(),
        )

    print("\nthe oracle's own failure directions:")

    with tempfile.TemporaryDirectory() as tmp:
        keeping, unknown = precious(tmp, [])
        suite.ok(
            "⛔ a tree whose contents could not be read is unestablished, never empty",
            keeping == [] and len(unknown) == 1,
            f"{keeping} {unknown}",
        )
        work, _branch, tree = _landed_world(tmp)
        report = sweep(
            work,
            [],
            "never",
            tree_dir=_trees(tmp),
            read=lambda _b: _landed_status(tree),
            occupants=lambda _p: [],
            remove=lambda _b, _t: ("", None),
        )
        suite.ok(
            "and a removal that reported success while the tree is still there is not a removal",
            any("still there" in v.reason for v in report.kept) and not report.removed,
            report.report(),
        )
        suite.ok(
            "which reaches the person, a destructive act misreported being worse than a refusal",
            "still there" in report.message(),
            report.message(),
        )

    suite.ok(
        "an entry naming nothing exempts nothing, so the tree is kept",
        prune_covered_declines(),
    )
    suite.ok(
        "⛔ an entry anchored at the root matches there and nowhere else",
        covered("build/out", ["/build"]) == "/build"
        and covered("a/build/out", ["/build"]) is None
        and covered("a/build/out", ["build"]) == "build",
    )

    with tempfile.TemporaryDirectory() as tmp:
        shut = Path(tmp) / "shut"
        shut.mkdir()
        (shut / "f").write_text("x")
        os.chmod(shut, 0o000)
        try:
            readable = os.access(shut, os.R_OK)
            if readable:
                suite.ok(
                    "a directory this run cannot be stopped from reading, so the arm is unheld",
                    True,
                    "running with rights that ignore the mode",
                )
            else:
                suite.ok(
                    "⛔ an unreadable directory is not an empty one, so it is not all symlinks",
                    only_links(shut) is False,
                )
        finally:
            os.chmod(shut, 0o755)

    print("\nthe parse, where a path is not a plain word:")

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        (Path(tree) / ".gitignore").write_text("*.keep\n")
        claim.git(tree, "add", ".gitignore")
        claim.git(tree, "commit", "--quiet", "-m", "ignore the keeps")
        # A path carrying the sequence the rename parse used to split on, and one outside ASCII
        # that git would quote without `-z`.
        (Path(tree) / "secret -> cache.keep").write_text("a credential\n")
        (Path(tree) / "café.keep").write_text("a credential\n")
        keeping, unknown = precious(tree, ["cache"])
        suite.ok(
            "⛔ an ignored path whose own name contains the rename separator is read whole",
            any("secret -> cache.keep" in p for p in keeping),
            f"{keeping} {unknown}",
        )
        suite.ok(
            "⛔ and a path outside ASCII arrives unquoted, so an entry naming it can match it",
            any("café" in p for p in keeping),
            f"{keeping} {unknown}",
        )
        suite.ok(
            "while the entry that names neither exempts neither",
            len(keeping) == 2,
            str(keeping),
        )
        exempt = precious(tree, ["*.keep"])
        suite.ok(
            "and an entry that does name them exempts both",
            exempt == ([], []),
            str(exempt),
        )

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        spaced = str(Path(_trees(tmp)) / "8 a tree with spaces")
        claim.take(work, "feature/8-spaces", spaced)
        found_paths = {os.path.realpath(t.path) for t in registered(work, _trees(tmp))}
        suite.ok(
            "a tree whose path carries spaces is one entry, not several",
            os.path.realpath(spaced) in found_paths,
            str(sorted(found_paths)),
        )
        shutil.rmtree(spaced)
        stale = [t for t in registered(work, _trees(tmp)) if t.prunable]
        suite.ok(
            "a registration whose directory is gone is read as prunable",
            len(stale) == 1,
            str([(t.path, t.prunable) for t in registered(work, _trees(tmp))]),
        )
        report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [])
        suite.ok(
            "⛔ and the sweep clears the registration rather than saying the same sentence at "
            "every session open",
            not any(t.prunable for t in registered(work, _trees(tmp)))
            and not any(v.attention for v in report.kept),
            report.report(),
        )

    print("\none tree's failure is not the sweep's:")

    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        second_tree = str(Path(_trees(tmp)) / "9-second")
        claim.take(work, "feature/9-second", second_tree)
        reads_asked = []

        def flaky(named: str) -> claim.Status:
            reads_asked.append(named)
            if named == "feature/9-second":
                raise claim.ClaimError("could not read `origin`: the network is gone")
            return _landed_status(tree)

        report = sweep(work, [], "never", tree_dir=_trees(tmp), read=flaky, occupants=lambda _p: [])
        suite.ok(
            "⛔ a reading that raises for one tree leaves the other tree's verdict standing",
            len(report.verdicts) == 2 and len(reads_asked) == 2,
            report.report(),
        )
        suite.ok(
            "and the removal that did happen is still reported, not discarded with the exception",
            not Path(tree).exists() and len(report.removed) == 1,
            report.report(),
        )
        suite.ok(
            "while the tree that raised is kept, named, and carries what could not be read",
            any("ClaimError" in v.reason and v.unestablished for v in report.kept),
            report.report(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        broken = sweep(str(Path(tmp) / "not-a-repository"), [], "never", tree_dir=_trees(tmp))
        suite.ok(
            "and a repository whose trees could not be listed at all says that and nothing else",
            not broken.verdicts and len(broken.unestablished) == 1,
            broken.report(),
        )

    print("\nthe session's own directory, and not this process's:")

    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        suite.ok(
            "⛔ the stop reads the directory it is handed, which is the session's",
            claim.standing_in(tree, here=tree) is True
            and claim.standing_in(tree, here=str(Path(tmp))) is False,
        )
        remover = _never_removes()
        held_back = sweep(
            work,
            [],
            "never",
            tree_dir=_trees(tmp),
            here=tree,
            remove=remover,
            occupants=lambda _p: [],
        )
        suite.ok(
            "so a session standing in its own tree holds it, whatever this process's cwd is",
            not remover.seen and Path(tree).exists(),
            held_back.report(),
        )
        elsewhere = sweep(
            work, [], "never", tree_dir=_trees(tmp), here=str(Path(tmp)), occupants=lambda _p: []
        )
        suite.ok(
            "⛔ and a session standing elsewhere removes the same tree",
            not Path(tree).exists() and len(elsewhere.removed) == 1,
            elsewhere.report(),
        )

    print("\nwhat the event hands the sweep, and what it emits:")

    with tempfile.TemporaryDirectory() as tmp:
        where = Path(tmp) / "configured"
        (where / ".claude").mkdir(parents=True)
        shutil.copy(shipped / "github-issues.yaml", where / ".claude" / "mjolnir.yaml")
        # A repository, because the arm below runs the real sweep and a directory that is not one
        # answers *which trees this repository has* rather than answering about trees.
        claim.git(".", "init", "--quiet", str(where), check=False)
        handed = _Handed()
        record = handed

        answer({"cwd": str(where)}, run=record)
        suite.ok(
            "⛔ the configured regenerable list reaches the sweep, rather than a default",
            handed.args[1] == [],
            str(handed.args),
        )
        suite.ok(
            "⛔ and so does `delete_branch`, which decides whether a published ref is deleted",
            handed.args[2] == "host",
            str(handed.args),
        )
        # ⛔ **Against what the reader answers and never against a literal.** The fixture copies a
        # shipped example, so a literal here is a second copy of that example's value -- which
        # went stale the first time the shipped placement moved, reddening this check on a change
        # that had not touched the plumbing it holds. ⚠️ Not tautological: what is captured is
        # what the carrier *handed over*, and a default or a path joined here would differ from
        # the stated value however that value is spelled.
        reader = shared_reader()
        assert reader is not None, "the configuration reader beside this script is not reachable"
        stated_dir = reader.load(str(where), check_paths=False).get("branch_model.tree_dir")
        suite.ok(
            "⛔ and the tree directory as the project states it, for the sweep to anchor on the "
            "main checkout rather than on whichever tree this session is standing in",
            handed.kwargs["tree_dir"] == stated_dir and bool(stated_dir),
            f"{handed.kwargs} vs {stated_dir}",
        )
        suite.ok(
            "a project that states neither command hands the sweep none",
            handed.kwargs["teardown"] is None
            and handed.kwargs["resource_up"] is None
            and handed.kwargs["resources_running"] is None
            and handed.kwargs["resource_stop"] is None,
            str(handed.kwargs),
        )
        configured = where / ".claude" / "mjolnir.yaml"
        as_shipped = configured.read_text()
        configured.write_text(
            as_shipped.replace("branch_model:\n", "branch_model:\n  teardown: a-command\n"
                               "  resource_up: a-check\n  resources_running: a-listing\n"
                               "  resource_stop: a-stop\n", 1)
        )
        answer({"cwd": str(where)}, run=record)
        suite.ok(
            "⛔ and a stated one reaches it",
            handed.kwargs["teardown"] == "a-command"
            and handed.kwargs["resource_up"] == "a-check",
            str(handed.kwargs),
        )
        suite.ok(
            "⛔ and so do a stated resource listing and its stop",
            handed.kwargs["resources_running"] == "a-listing"
            and handed.kwargs["resource_stop"] == "a-stop",
            str(handed.kwargs),
        )
        configured.write_text(as_shipped)
        answer({"cwd": str(where)}, run=record)
        suite.ok(
            "⛔ and the session's own directory, which is the one stop that protects a live tree",
            handed.kwargs["here"] == str(where),
            str(handed.kwargs),
        )
        suite.ok(
            "⛔ a project that states nothing new has the opening event remove, as it does today",
            handed.kwargs["listing"] is False,
            str(handed.kwargs),
        )
        for value, lists in (("list", True), ("remove", False)):
            configured.write_text(
                as_shipped.replace("branch_model:\n", f"branch_model:\n  prune_on_open: {value}\n", 1)
            )
            handed.clear()
            answer({"cwd": str(where)}, run=record)
            suite.ok(
                f"⛔ `prune_on_open: {value}` has the opening event "
                f"{'list rather than remove' if lists else 'remove'}",
                handed.kwargs.get("listing") is lists,
                str(handed.kwargs),
            )
        configured.write_text(
            as_shipped.replace("branch_model:\n", "branch_model:\n  prune_on_open: lists\n", 1)
        )
        refused = reader.why_refused(str(where))
        suite.ok(
            "⛔ and any other value is refused with the key named, never read as either",
            bool(refused) and "prune_on_open" in refused,
            str(refused),
        )
        in_place = (
            as_shipped.replace("  kind: worktree\n  work_in_shared_checkout: never\n",
                               "  kind: in_place\n  work_in_shared_checkout: null\n", 1)
            .replace('  tree_dir: ".claude/worktrees/items"\n', "  tree_dir: null\n", 1)
            .replace("  regenerable: []\n", "", 1)
        )
        readings: list[str] = []
        for value in ("remove", "list"):
            configured.write_text(
                in_place.replace("branch_model:\n", f"branch_model:\n  prune_on_open: {value}\n", 1)
            )
            readings.append(reader.why_refused(str(where)))
        suite.ok(
            "⛔ and `list` is refused where no tree is ever cut, while `remove` is read clean",
            not readings[0] and "prune_on_open" in str(readings[1]),
            str(readings),
        )
        configured.write_text(as_shipped)
        out = io.StringIO()
        event: dict[str, str] = {"hook_event_name": CARRIER_EVENT, "cwd": str(where)}
        code = hook(io.StringIO(json.dumps(event)), out=out)
        suite.ok(
            "a payload in a project that states no tree to prune emits nothing and interrupts "
            "nothing",
            code == 0 and out.getvalue() == "",
            out.getvalue(),
        )

    said_report = Report(
        verdicts=[
            Verdict(
                "/a/tree",
                "feature/9-x",
                False,
                "its branch has landed and it holds files no rebuild writes again",
                paths=["a.env"],
                unestablished=["what the host records"],
                attention=True,
            )
        ]
    )
    suite.ok(
        "⛔ the paths a reader may want to rescue are in the message, not the full report alone",
        "a.env" in said_report.message(),
        said_report.message(),
    )
    suite.ok(
        "⛔ and so is what could not be established, § 11 having no quiet form",
        "what the host records" in said_report.message(),
        said_report.message(),
    )
    quiet_arms = Report(
        verdicts=[
            Verdict("/t1", "b1", False, "another session is working at or below it: x (1)"),
            Verdict("/t2", None, False, "it is not under this project's tree directory"),
        ]
    )
    suite.ok(
        "while the arms the surface's own table keeps out of the event stay out of it",
        quiet_arms.message() == "" and len(quiet_arms.lines()) == 2,
        quiet_arms.message() or str(quiet_arms.lines()),
    )

    print("\nthe event after a merge the session made itself:")

    with tempfile.TemporaryDirectory() as tmp:
        work, branch, tree = _landed_world(tmp)
        other_branch, other_tree = "feature/2-other", str(Path(_trees(tmp)) / "2-other")
        claim.take(work, other_branch, other_tree)
        for key, value in (("user.email", "a-worker"), ("user.name", "A Worker")):
            claim.git(other_tree, "config", key, value)
        (Path(other_tree) / "other.txt").write_text("more work\n")
        claim.git(other_tree, "add", "other.txt")
        claim.git(other_tree, "commit", "--quiet", "-m", "more work")
        claim.git(other_tree, "push", "--quiet", "--force", "origin",
                  f"HEAD:{claim.REFS_PREFIX}{other_branch}")
        (Path(work) / "other.txt").write_text("more work\n")
        claim.git(work, "add", "other.txt")
        claim.git(work, "commit", "--quiet", "-m", "more work, squashed")
        claim.git(work, "push", "--quiet", "origin", "main")
        report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                       only=other_branch)
        suite.ok(
            "⛔ a sweep narrowed to one branch removes that branch's landed tree",
            not Path(other_tree).exists() and len(report.removed) == 1,
            report.report(),
        )
        suite.ok(
            "⛔ and passes over another landed tree without a verdict, leaving it standing",
            Path(tree).exists() and len(report.verdicts) == 1,
            report.report(),
        )
        report = sweep(work, [], "never", tree_dir=_trees(tmp), occupants=lambda _p: [],
                       only=branch, here=tree)
        suite.ok(
            "⛔ the tree the session stands in is kept, and what is told names it and why",
            Path(tree).exists() and not report.removed
            and tree in report.told() and "standing in it" in report.told(),
            report.told(),
        )

    quiet_kept = Report(verdicts=[
        Verdict("/t1", "b1", False, "another session is working at or below it: x (1)"),
    ])
    suite.ok(
        "⛔ what the merge event tells carries a kept tree the opening event keeps quiet",
        quiet_kept.message() == "" and "/t1" in quiet_kept.told(),
        quiet_kept.told(),
    )

    def _host(state: str, branch: str = "feature/9-x", code: int = 0) -> _Host:
        return _Host(state, branch, code)

    merged = _host("MERGED")
    suite.ok(
        "a change the host reports merged is confirmed, with its branch",
        confirmed_merge("o/r", "9", ".", run=merged) == ("feature/9-x", "")
        and merged.asked[0][:3] == ["pr", "view", "9"],
        str(merged.asked),
    )
    suite.ok(
        "⛔ a change the host reports open is not, whatever the call exited with",
        confirmed_merge("o/r", "9", ".", run=_host("OPEN"))[0] is None
        and "OPEN" in confirmed_merge("o/r", "9", ".", run=_host("OPEN"))[1],
    )
    suite.ok(
        "⛔ an unreadable record is not a merge either",
        confirmed_merge("o/r", "9", ".", run=_host("MERGED", code=1))[0] is None,
    )
    suite.ok(
        "⛔ nor is a merge that names no branch",
        confirmed_merge("o/r", "9", ".", run=_host("MERGED", branch=""))[0] is None,
    )
    bare_merge = _host("MERGED")
    confirmed_merge(None, None, ".", run=bare_merge)
    suite.ok(
        "a merge naming no change asks about the change on the session's own branch",
        bare_merge.asked[0] == ["pr", "view", "--json", "state,headRefName,baseRefName"],
        str(bare_merge.asked),
    )
    based = _host("MERGED")
    based.base = "main"
    suite.ok(
        "a merged change is read with the base it landed on",
        merged_change("o/r", "9", ".", run=based) == ("feature/9-x", "main", ""),
        str(merged_change("o/r", "9", ".", run=based)),
    )
    for host_state in ("OPEN", "CLOSED"):
        suite.ok(
            f"⛔ a change the host reports {host_state} releases nothing",
            merged_change("o/r", "9", ".", run=_host(host_state))[0] is None,
        )

    _person_on_host(suite, shipped)
    _shared_after_every_merge(suite, shipped)

    class _View:
        def __init__(self, root: str, on: bool) -> None:
            self.code_root, self.on = root, on

        def get(self, path: str, default: Value = None) -> Value:
            return {"branch_model.prune_on_merge": self.on}.get(path, default)

    class _Project:
        def __init__(self, *views: RootView) -> None:
            self.views = {f"r{i}": v for i, v in enumerate(views)}
            # Never read: a project carrying several roots is answered from the one it is in.
            self.code_root = ""

        def get(self, path: str, default: Value = None) -> Value:
            raise RuntimeError(f"{path} is stated per code root here")

    web, api = _View("/c/web", True), _View("/c/api", False)
    checkouts = {"/c/web": "/c/web", "/c/web-tree": "/c/web", "/c/api": "/c/api"}

    def _main(where: str) -> str:
        return checkouts[where]

    suite.ok(
        "⛔ where the project carries several roots, the call's own root answers, read per root",
        root_view(_Project(web, api), "/c/web-tree", main=_main) == (web, "")
        and root_view(_Project(web, api), "/c/api", main=_main) == (api, ""),
    )
    suite.ok(
        "⛔ and a call in no root this project states is said, not answered from the first root",
        root_view(_Project(web, api), "/elsewhere", main=_main)[0] is None,
    )
    suite.ok(
        "a project whose code is one root is its own answer, with nothing read about checkouts",
        root_view(web, "/anywhere", main=_raises) == (web, ""),
    )

    with tempfile.TemporaryDirectory() as tmp:
        where = Path(tmp) / "configured"
        (where / ".claude").mkdir(parents=True)
        stated = (shipped / "github-issues.yaml").read_text(encoding="utf-8")
        (where / ".claude" / "mjolnir.yaml").write_text(stated, encoding="utf-8")
        record_run = _Handed(
            Report(verdicts=[Verdict("/a/tree", "feature/9-x", True, "its branch landed")])
        )
        merge_runs = record_run.calls
        confirmed: list[tuple[str | None, str | None, str]] = []

        def confirm_merged(
            slug: str | None, number: str | None, cwd: str
        ) -> tuple[str | None, str]:
            confirmed.append((slug, number, cwd))
            return "feature/9-x", ""

        def merge_call(command: str) -> Block:
            return {"tool_name": "Bash", "cwd": str(where), "tool_input": {"command": command}}

        said = merged_answer(merge_call("gh pr merge 9 --squash"), run=record_run,
                             confirm=confirm_merged)
        suite.ok(
            "⛔ a project that states nothing new is answered with silence, as it is today",
            said == {} and not merge_runs and not confirmed,
            str(said),
        )
        (where / ".claude" / "mjolnir.yaml").write_text(
            stated.replace("  kind: worktree\n", "  kind: worktree\n  prune_on_merge: true\n", 1),
            encoding="utf-8",
        )
        said = merged_answer(merge_call("gh pr view 9"), run=record_run, confirm=confirm_merged)
        suite.ok(
            "⛔ a call that is not a merge asks the host nothing and says nothing",
            said == {} and not merge_runs and not confirmed,
            str(said),
        )
        said = merged_answer(merge_call("gh pr merge 9 --squash"), run=record_run,
                             confirm=_confirm_open)
        suite.ok(
            "⛔ a merge the host has not confirmed examines no tree, and says so",
            not merge_runs and "no tree was examined" in str(said.get("systemMessage", ""))
            and "OPEN" in str(said.get("systemMessage", "")),
            str(said),
        )
        said = merged_answer(merge_call("gh pr merge 9 --squash"), run=record_run,
                             confirm=confirm_merged)
        suite.ok(
            "⛔ a confirmed merge sweeps the one branch it landed, from the session's directory",
            len(merge_runs) == 1 and merge_runs[0].get("only") == "feature/9-x"
            and merge_runs[0].get("here") == str(where)
            and bool(confirmed) and confirmed[0][1] == "9",
            str(merge_runs),
        )
        suite.ok(
            "and what it removed reaches the person, not the session's context",
            "/a/tree" in str(said.get("systemMessage", ""))
            and "additionalContext" not in json.dumps(said),
            str(said),
        )
        suite.ok(
            "⛔ and the sweep's budget leaves room for the confirmation under one timeout",
            merge_runs[0].get("budget") == BUDGET_SECONDS - CONFIRM_TIMEOUT_SECONDS,
            str(merge_runs[0].get("budget")),
        )
        failed = merged_answer(merge_call("gh pr merge 9"), run=_raises, confirm=confirm_merged)
        suite.ok(
            "a sweep that could not run says it removed nothing, and interrupts nothing",
            "did not run" in str(failed.get("systemMessage", ""))
            and "hookSpecificOutput" not in json.dumps(failed),
            str(failed),
        )
        refused = reader.why_refused(str(where)) if reader else "no reader"
        suite.ok("the key is read clean when it is a boolean", not refused, str(refused))
        (where / ".claude" / "mjolnir.yaml").write_text(
            stated.replace("  kind: worktree\n", '  kind: worktree\n  prune_on_merge: "no"\n', 1),
            encoding="utf-8",
        )
        refused = reader.why_refused(str(where)) if reader else ""
        suite.ok(
            "⛔ and refused with the key named when it is a string that would read as true",
            bool(refused) and "prune_on_merge" in refused,
            str(refused),
        )

    print("\nthe resource a merged change's tree holds:")

    import _leases as leases  # noqa: PLC0415 -- the lease store this carrier releases into

    def _plenty() -> float:
        return 60.0

    with tempfile.TemporaryDirectory() as tmp:
        root, branch, tree = _landed_world(tmp)
        trees = _trees(tmp)
        other_held = str(Path(trees) / "2-other")
        claim.take(root, "feature/2-other", other_held)
        state = Path(tmp) / "running"
        state.mkdir()
        # One resource per tree, kept outside every tree so a stop that reached the wrong tree
        # would show: the check prints the tree's own file, and the stop removes it.
        up = f'cat "{state}/$(basename "$MJOLNIR_TREE")" 2>/dev/null; true'
        stop_cmd = f'rm "{state}/$(basename "$MJOLNIR_TREE")"'
        stuck = "true"
        failing = "echo it would not go; exit 4"

        def _start() -> None:
            for name in ("1-landed", "2-other"):
                (state / name).write_text(f"dev app {name}\n", encoding="utf-8")

        store = Path(tmp) / "leases"
        leases.SHARED_BASE = Path(tmp) / "shared-base"
        leases.SHARED_BASE.mkdir()
        shared_at, shared_why = leases.shared_store("a-daemon")
        assert shared_at is not None, shared_why
        entry: Block = {"name": "dev app", "cap": 5, "subject": "tree", "ttl": 600}
        call_entry: Block = {"name": "build slot", "cap": 5, "subject": "call", "ttl": 600}

        def _lease() -> None:
            now = time.time()
            leases.take(entry, store, os.path.realpath(tree), "s1", "run app", True, 0, now)
            leases.take(entry, store, os.path.realpath(str(Path(tree) / "sub")), "s2", "app",
                         False, 0, now)
            leases.take(entry, store, os.path.realpath(other_held), "s3", "run app", True, 0, now)
            # A call place whose key happens to read as the tree's path still names no tree.
            leases.take(call_entry, store, os.path.realpath(tree), "s1", "build", False, 0, now)

        def _held() -> list[tuple[str, str]]:
            return sorted(
                (str(lease.get("resource")), str(lease.get("key")))
                for _p, lease in leases.live_leases(store, time.time())
            )

        _start()
        _lease()
        stop_said = stop_held(root, branch, trees, up, stop_cmd, store, _plenty)
        suite.ok(
            "⛔ the merged change's tree has its resource stopped, read back, and the tree kept",
            not (state / "1-landed").exists() and Path(tree).exists()
            and any(line.startswith("stopped dev app 1-landed in ") for line in stop_said),
            "; ".join(stop_said),
        )
        suite.ok(
            "⛔ another tree's instance is never touched",
            (state / "2-other").exists(),
        )
        suite.ok(
            "⛔ every tree place at or below that tree is released, backgrounded or not, and "
            "only those",
            _held() == sorted([
                ("build slot", os.path.realpath(tree)), ("dev app", os.path.realpath(other_held)),
            ]) and any("released 2 place(s)" in line for line in stop_said),
            f"{_held()} / {stop_said}",
        )

        def _share() -> None:
            for held_tree in (tree, other_held):
                leases.take({**entry, "name": "a-daemon"}, shared_at, os.path.realpath(held_tree),
                             "s1", "run app", True, 0, time.time())

        def _shared_held() -> list[str]:
            return [str(lease.get("key"))
                    for _p, lease in leases.live_leases(shared_at, time.time())]

        _start()
        _share()
        stop_said = stop_held(root, branch, trees, up, stop_cmd, store, _plenty)
        suite.ok(
            "⛔ a place on a resource several projects share is released with it, and no other "
            "tree's",
            _shared_held() == [os.path.realpath(other_held)]
            and any("released 1 place(s)" in line and "a-daemon" in line for line in stop_said),
            f"{_shared_held()} / {stop_said}",
        )
        for sweeping in (False, True):
            _share()
            stop_said = stop_held(root, branch, trees, "true", stop_cmd, store, _plenty,
                                  sweeping=sweeping)
            suite.ok(
                "⛔ and where nothing was up to stop" + (", ahead of a removal" if sweeping else ""),
                _shared_held() == [os.path.realpath(other_held)] and len(stop_said) == 1
                and "released 1 place(s)" in stop_said[0], f"{_shared_held()} / {stop_said}",
            )
        suite.ok("which a removal of a tree holding none says nothing of",
                 stop_held(root, branch, trees, "true", stop_cmd, store, _plenty,
                           sweeping=True) == [])

        _start()
        _lease()
        stop_said = stop_held(root, branch, trees, up, stuck, store, _plenty)
        suite.ok(
            "⛔ a stop that exits zero and leaves the resource up is reported, and releases "
            "nothing",
            (state / "1-landed").exists()
            and any("still prints it" in line for line in stop_said)
            and any("no place was released" in line for line in stop_said)
            and ("dev app", os.path.realpath(tree)) in _held(),
            "; ".join(stop_said),
        )
        stop_said = stop_held(root, branch, trees, up, failing, store, _plenty)
        suite.ok(
            "⛔ a stop that fails is reported with its exit and what it printed",
            any("exited 4" in line and "it would not go" in line for line in stop_said)
            and ("dev app", os.path.realpath(tree)) in _held(),
            "; ".join(stop_said),
        )
        stop_said = stop_held(root, branch, trees, "exit 3", stop_cmd, store, _plenty)
        suite.ok(
            "⛔ a check that goes unanswered stops nothing, and says so",
            (state / "1-landed").exists() and len(stop_said) == 1 and "unanswered" in stop_said[0],
            "; ".join(stop_said),
        )
        stop_said = stop_held(root, branch, trees, up, stop_cmd, store, lambda: 0.0)
        suite.ok(
            "a stop there is no time left for is not started, and is named",
            (state / "1-landed").exists() and any("not asked" in line for line in stop_said),
            "; ".join(stop_said),
        )
        _start()
        stop_said = stop_held(root, branch, trees, up, stop_cmd, None, _plenty)
        suite.ok(
            "⛔ a store that could not be named is said as unknown, never as no place held",
            any("whether it held a place is unknown" in line for line in stop_said)
            and not any("held no place" in line for line in stop_said),
            "; ".join(stop_said),
        )
        _start()
        suite.ok(
            "a merge whose branch no tree holds stops nothing and says nothing",
            stop_held(root, "feature/9-elsewhere", trees, up, stop_cmd, store, _plenty) == []
            and (state / "1-landed").exists(),
        )

    with tempfile.TemporaryDirectory() as tmp:
        where = Path(tmp) / "configured"
        (where / ".claude").mkdir(parents=True)
        stated = (shipped / "github-issues.yaml").read_text(encoding="utf-8")
        commands = (
            '  resource_up: "a-check"\n  resources_running: "a-listing"\n'
            '  resource_stop: "a-stop"\n'
        )

        def _state(extra: str) -> None:
            (where / ".claude" / "mjolnir.yaml").write_text(
                stated.replace("  kind: worktree\n", "  kind: worktree\n" + extra, 1),
                encoding="utf-8",
            )

        stops: list[tuple[object, ...]] = []
        record_sweep = _Handed()
        sweeps = record_sweep.calls

        def record_stop(*args: object) -> list[str]:
            stops.append(args)
            return [f"stopped dev app in {args[0]}/tree"]

        _state(commands)
        said = merged_answer(merge_call("gh pr merge 9 --squash"), run=record_sweep,
                             confirm=_confirm_landed, stopper=record_stop)
        suite.ok(
            "⛔ a project stating the commands and not the key stops nothing, as it does today",
            said == {} and not stops and not sweeps,
            str(said),
        )
        _state(commands + "  stop_on_merge: true\n")
        said = merged_answer(merge_call("gh pr merge 9 --squash --auto"), run=record_sweep,
                             confirm=_confirm_open,
                             stopper=record_stop)
        suite.ok(
            "⛔ a merge still open on the host — `--auto` queued it — stops nothing",
            not stops and "OPEN" in str(said.get("systemMessage", "")),
            str(said),
        )
        said = merged_answer(merge_call("gh pr merge 9 --squash"), run=record_sweep,
                             confirm=_confirm_landed, stopper=record_stop)
        suite.ok(
            "⛔ a confirmed merge stops the merged branch's tree's resource, and runs no sweep "
            "where pruning is not stated",
            len(stops) == 1 and stops[0][1] == "feature/9-x"
            and stops[0][3:5] == ("a-check", "a-stop") and not sweeps
            and "stopped dev app" in str(said.get("systemMessage", ""))
            and STOP_ANCHOR in str(said.get("systemMessage", "")),
            str(said),
        )
        stops.clear()
        _state(commands + "  stop_on_merge: true\n  prune_on_merge: true\n")
        said = merged_answer(merge_call("gh pr merge 9 --squash"), run=record_sweep,
                             confirm=_confirm_landed, stopper=record_stop)
        suite.ok(
            "where both are stated the stop runs first and the sweep is given what is left",
            len(stops) == 1 and len(sweeps) == 1
            and 0 < _number(sweeps[0].get("budget", 0))
            <= BUDGET_SECONDS - CONFIRM_TIMEOUT_SECONDS,
            f"{stops} / {sweeps}",
        )
        refused = reader.why_refused(str(where)) if reader else "no reader"
        suite.ok("the key is read clean beside both commands", not refused, str(refused))
        for label, extra, wanted in (
            ("a string that would read as true", commands + '  stop_on_merge: "no"\n',
             "true` or `false"),
            ("no stop command", '  resource_up: "a-check"\n  stop_on_merge: true\n',
             "resource_stop"),
            ("no resource check",
             '  resources_running: "a-listing"\n  resource_stop: "a-stop"\n'
             "  stop_on_merge: true\n",
             "resource_up"),
        ):
            _state(extra)
            refused = reader.why_refused(str(where)) if reader else ""
            suite.ok(
                f"⛔ and refused with the key named beside {label}",
                bool(refused) and "stop_on_merge" in refused and wanted in refused,
                str(refused),
            )

    print("\nwhat the tree directory holds that is not a tree:")

    # The shape: a build daemon recreating empty cache directories at a lo_removed tree's
    # path, beside an entry holding a file, an entry of symlinks only, a symlink to a live tree,
    # and the live tree itself. ⛔ Each must-remove plant has a must-keep one beside it.
    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        lo_trees = Path(_trees(tmp))
        lo_shell = lo_trees / "2-released"
        (lo_shell / ".gradle").mkdir(parents=True)
        (lo_shell / "build-logic" / ".gradle").mkdir(parents=True)
        lo_holder = lo_trees / "3-holds"
        (lo_holder / "deep").mkdir(parents=True)
        (lo_holder / "deep" / "notes.txt").write_text("the only copy\n")
        lo_links = lo_trees / "4-links"
        lo_links.mkdir()
        (lo_links / "to-elsewhere").symlink_to(tmp)
        (lo_trees / "5-alias").symlink_to(tree)
        lo_stray = lo_trees / "stray.txt"
        lo_stray.write_text("a file beside the lo_trees\n")
        lo_unlanded: Read = lambda _b: _landed_status(tree, landed=False)  # noqa: E731

        lo_listed = sweep(work, [], "never", tree_dir=str(lo_trees), read=lo_unlanded,
                       occupants=lambda _p: [], listing=True)
        suite.ok(
            "a list-only sweep shows each empty entry as one it would remove, and removes none",
            {Path(lo.path).name for lo in lo_listed.leftovers if lo.listed}
            == {"2-released", "4-links"}
            and lo_shell.exists() and lo_links.exists(),
            lo_listed.report(),
        )
        suite.ok(
            "and the list reaches the person on the opening event",
            "would remove" in lo_listed.message() and "2-released" in lo_listed.message(),
            lo_listed.message(),
        )

        lo_report = sweep(work, [], "never", tree_dir=str(lo_trees), read=lo_unlanded,
                       occupants=lambda _p: [])
        lo_removed = {Path(lo.path).name for lo in lo_report.leftovers if lo.removed}
        suite.ok(
            "⛔ an entry that is no tree and holds no file however deep is lo_removed, and named",
            not lo_shell.exists() and "2-released" in lo_removed
            and any("2-released" in line for line in lo_report.lines()),
            lo_report.report(),
        )
        suite.ok(
            "and so is one holding only symlinks, the link lo_removed and not what it points at",
            not lo_links.exists() and "4-links" in lo_removed and Path(tmp).exists(),
            lo_report.report(),
        )
        suite.ok(
            "⛔ an entry holding a file is kept, and named with what it holds",
            (lo_holder / "deep" / "notes.txt").exists()
            and any(Path(lo.path).name == "3-holds" and not lo.removed
                    and lo.holds == ["deep/notes.txt"] for lo in lo_report.leftovers),
            lo_report.report(),
        )
        suite.ok(
            "and a file standing directly in the directory is kept the same way",
            lo_stray.exists() and any(Path(lo.path).name == "stray.txt" and lo.holds == ["stray.txt"]
                                   for lo in lo_report.leftovers),
            lo_report.report(),
        )
        suite.ok(
            "and a kept one reaches the person, as a path they may want to rescue",
            "3-holds" in lo_report.message() and "notes.txt" in lo_report.message(),
            lo_report.message(),
        )
        suite.ok(
            "⛔ a registered tree is untouched by this pass, and a symlink resolving to it too",
            Path(tree).exists() and (lo_trees / "5-alias").is_symlink()
            and not any(Path(lo.path).name in ("1-landed", "5-alias")
                        for lo in lo_report.leftovers),
            lo_report.report(),
        )

        # The daemon again, after the landed tree is lo_released by the ordinary arm.
        lo_released = sweep(work, [], "never", tree_dir=str(lo_trees), occupants=lambda _p: [])
        (Path(tree) / ".gradle").mkdir(parents=True)
        lo_swept = sweep(work, [], "never", tree_dir=str(lo_trees), occupants=lambda _p: [])
        suite.ok(
            "a tree's lo_shell recreated after the tree was lo_removed is lo_removed by the next sweep",
            bool(lo_released.removed) and not Path(tree).exists()
            and any(Path(lo.path).name == "1-landed" and lo.removed for lo in lo_swept.leftovers),
            lo_swept.report(),
        )
        lo_merged = sweep(work, [], "never", tree_dir=str(lo_trees), occupants=lambda _p: [],
                       only="feature/none")
        suite.ok(
            "and the carrier after a merge, which answers for one tree, does not run this pass",
            not lo_merged.leftovers and lo_stray.exists(),
            lo_merged.report(),
        )

    # A directory that becomes a tree between the first reading and the removal is kept.
    with tempfile.TemporaryDirectory() as tmp:
        work, _branch, tree = _landed_world(tmp)
        lo_trees = Path(_trees(tmp))
        lo_racing = lo_trees / "6-racing"
        lo_racing.mkdir()
        lo_readings: list[int] = []

        def lo_late(root: str | Path, tree_dir: str | Path) -> tuple[set[str], str | None]:
            lo_readings.append(1)
            found, why = _registered_at(root, tree_dir)
            if len(lo_readings) > 1:
                found = found | {os.path.realpath(lo_racing)}
            return found, why

        lo_raced = Report()
        _leftovers(lo_raced, work, str(lo_trees), registrations=lo_late)
        suite.ok(
            "⛔ an entry registered as a tree since the first reading is kept, not removed",
            lo_racing.exists() and any("became a registered tree" in lo.line()
                                    for lo in lo_raced.leftovers),
            "; ".join(lo.line() for lo in lo_raced.leftovers),
        )

    # Unread is not empty, and lo_absent is not lo_unread.
    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        lo_trees = Path(tmp) / "locked"
        (lo_trees / "inside").mkdir(parents=True)
        lo_trees.chmod(0)
        try:
            lo_unread = Report()
            _leftovers(lo_unread, work, str(lo_trees))
        finally:
            lo_trees.chmod(0o755)
        suite.ok(
            "⛔ a tree directory that cannot be read is reported lo_unread, never as empty",
            not lo_unread.leftovers and any("could not be read" in item
                                         for item in lo_unread.unestablished)
            and (lo_trees / "inside").exists(),
            "; ".join(lo_unread.unestablished),
        )
        lo_absent = Report()
        _leftovers(lo_absent, work, str(Path(tmp) / "never-made"))
        suite.ok(
            "and one that does not exist holds nothing, and says nothing",
            not lo_absent.leftovers and not lo_absent.unestablished,
            "; ".join(lo_absent.unestablished),
        )

    # A file written in after the entry was read stops the removal instead of going with it.
    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        lo_trees = Path(_trees(tmp))
        (lo_trees / "7-written" / "deep").mkdir(parents=True)
        lo_writes: list[int] = []

        def lo_writer(root: str | Path, tree_dir: str | Path) -> tuple[set[str], str | None]:
            lo_writes.append(1)
            if len(lo_writes) == 2:
                (lo_trees / "7-written" / "deep" / ".git").write_text("gitdir: elsewhere\n")
            return _registered_at(root, tree_dir)

        lo_written = Report()
        _leftovers(lo_written, work, str(lo_trees), registrations=lo_writer)
        suite.ok(
            "⛔ a file written into an entry after it was read is not removed with it",
            (lo_trees / "7-written" / "deep" / ".git").exists()
            and any("removal stopped" in lo.line() for lo in lo_written.leftovers),
            "; ".join(lo.line() for lo in lo_written.leftovers),
        )

    # A registration whose directory went outside git, then came back as a shell.
    with tempfile.TemporaryDirectory() as tmp:
        _origin, work = _world(tmp)
        lo_trees = Path(_trees(tmp))
        lo_gone = lo_trees / "8-gone"
        claim.git(work, "worktree", "add", "--quiet", "-b", "feature/8-gone", str(lo_gone))
        shutil.rmtree(lo_gone)
        (lo_gone / "cache").mkdir(parents=True)
        lo_listed = sweep(work, [], "never", tree_dir=str(lo_trees), occupants=lambda _p: [],
                          listing=True)
        lo_report = sweep(work, [], "never", tree_dir=str(lo_trees), occupants=lambda _p: [])
        suite.ok(
            "⛔ a shell at a registration git reports gone is listed by the list, then removed",
            any(Path(lo.path).name == "8-gone" and lo.listed for lo in lo_listed.leftovers)
            and any(Path(lo.path).name == "8-gone" and lo.removed for lo in lo_report.leftovers),
            lo_listed.report() + " | " + lo_report.report(),
        )

    # Identity and not spelling, where the filesystem ignores case.
    with tempfile.TemporaryDirectory() as tmp:
        lo_trees = Path(_trees(tmp))
        (lo_trees / "a").mkdir()
        lo_spelt = str(Path(tmp) / "TREES" / "a")
        lo_ignores = os.path.exists(lo_spelt)
        suite.ok(
            "a tree recorded in another case is still the tree, where the filesystem ignores case",
            not lo_ignores or _under(os.path.realpath(lo_trees / "a"), {lo_spelt}),
            f"case ignored: {lo_ignores}",
        )

    lo_said = Report(leftovers=[Leftover("/x/2-released", removed=True)]).message()
    suite.ok(
        "the opening event cites the rule a leftover acts under, apart from the landed trees",
        LEFTOVER_ANCHOR in lo_said and "Landed trees" not in lo_said,
        lo_said,
    )

    print("\nthe carrier and the surface:")

    surface = _surface_text()
    suite.ok(
        "the surface still states the subsection this carrier performs",
        not check_the_surface_still_states_this(surface),
        "; ".join(check_the_surface_still_states_this(surface)),
    )
    suite.ok(
        "⛔ and it reddens when the heading it cites is gone",
        bool(check_the_surface_still_states_this(
            surface.replace("### Pruning a tree whose branch has landed", "### Something else")
        )),
    )
    suite.ok(
        "⛔ and when the heading of the pass over what the tree directory holds is gone",
        bool(check_the_surface_still_states_this(
            surface.replace("### A directory under `tree_dir` that is no longer a tree",
                            "### Something else")
        )),
    )
    suite.ok(
        "⛔ and when the heading of the resource pass is gone",
        bool(check_the_surface_still_states_this(
            surface.replace("### A resource whose tree is gone", "### Something else")
        )),
    )
    suite.ok(
        "⛔ and when the heading of a merge a person makes on the host is gone",
        bool(check_the_surface_still_states_this(
            surface.replace("#### A merge a person makes on the host", "#### Something else")
        )),
    )
    suite.ok(
        "⛔ and when the heading of the shared checkout after a merge is gone",
        bool(check_the_surface_still_states_this(
            surface.replace("#### The shared checkout after a merge", "#### Something else")
        )),
    )
    carrier = CARRIER.read_text(encoding="utf-8")
    suite.ok(
        "the carrier still registers this script on the event that opens a session",
        not check_the_carrier_still_calls_this(carrier),
        "; ".join(check_the_carrier_still_calls_this(carrier)),
    )
    suite.ok(
        "⛔ and it reddens when the registration is gone",
        bool(check_the_carrier_still_calls_this(
            carrier.replace(Path(prune.__file__).name, "something-else.py")
        )),
    )
    suite.ok(
        "⛔ and it reddens when the merge event's registration is gone",
        bool(check_the_carrier_still_calls_this(carrier.replace('"merged"', '"something"'))),
    )
    suite.ok(
        "⛔ and it reddens when the timeout stops covering this module's own budget",
        bool(check_the_carrier_still_calls_this(carrier.replace('"timeout": 60', '"timeout": 10'))),
    )

    _activity_once(suite)

    print()
    if suite.failures:
        print(f"{suite.failures} check(s) failed.")
        return 1
    print("every check passed, each having been shown it can fail.")
    return 0


def _raises(*_args: object, **_kwargs: object) -> NoReturn:
    raise RuntimeError("a sweep that could not run")


def prune_precious_is_empty(tree: str) -> bool:
    """Whether the file oracle finds nothing — the half that cannot see a commit."""
    return precious(tree, []) == ([], [])


def prune_covered_declines() -> bool:
    """An entry this language cannot compare declines, which keeps the tree.

    ⚠️ Asserted through `covered` rather than against `PurePosixPath` directly: what matters is
    that the decline reaches the caller as *not covered*, and a test of the exception alone would
    pass with the `except` arm returning the pattern.
    """
    return covered("a/b", [""]) is None and covered("a/b", ["b"]) == "b"


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, self_test))
