from __future__ import annotations

import contextlib
import functools
import io
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unicodedata
from collections.abc import Iterator, Mapping
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable
from unittest import mock

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _git_refs as git_refs  # noqa: E402
import _ports as port  # noqa: E402
import claim  # noqa: E402
import config  # noqa: E402
from _branch_names import ref_is_for_item  # noqa: E402
from _git_refs import (  # noqa: E402
    ClaimError, LEASE, REFS_PREFIX, _local_branch, a_work_tree, base_branch, change_in, git,
    grouping_ref, host_slug, integration_branch, merged_with_commit, record_base, recorded_base,
    refs_for_item, remote_ref_sha, remote_url, standalone_base, tree_base,
)
from _test_fixtures import _bare_world  # noqa: E402
from claim import (  # noqa: E402
    ASK_PERSON, ASSIGNEE_LINE, AUTHENTICATED, BeforeRemoval, CUT, EARLIER, FLIGHT_CITATION,
    FLIGHT_LINE, HELD, HELD_ON_TRACKER, HELD_UNREAD, Holder, InFlightAnswer,
    ItemStatus, Liveness, MINOR_WORDS, NAMED, NOTHING_HELD, NOT_RELEASED_WHOLE,
    NO_ITEM_CITATION, OVER_CEILING,
    RESOURCE_UP_SECONDS, RETAKE_ATTEMPTS, SETTLE_SECONDS, SLUG_LINE, SLUG_MAX, STATUS_LINE,
    StackLeft, Status, TAKEN, TEARDOWN_FLOOR_SECONDS, UNDER_WAY, UNESTABLISHED, WordsReader,
    _identity_to_assign, _load_tracker_port, _open_values, _own_standing_claim, _refuse_occupied,
    advance_claimed, assign_claimed, attempt_tree, attempt_trees, attempts_dir,
    branch_for, brief, brief_misses, claim_free, claim_roots, claim_winner, claiming_identity,
    cut_attempts, foreign_occupants, host_record, host_unread, in_flight_answer, keep_resource,
    kept_by_person, kept_path, landed_before_release, main, merge_lands_this_ref, moment,
    place_giver, process_in, read_liveness, recorded_run, release, released_status_line,
    resources_listed, route_of, same_person, slug_for, slug_title, standing_in,
    stated_before_removal, status, status_for_item, step_back_released, take, tracker_hold,
    tree_at, tree_for, tree_for_branch, tree_holds,
)


def _replace(name: str, value: object) -> None:
    for module in (claim, git_refs):
        setattr(module, name, value)


class Suite:
    def __init__(self) -> None:
        self.failures = 0

    def ok(self, label: str, condition: bool, detail: str = "") -> None:
        print(f"  {'ok  ' if condition else 'FAIL'}  {label}")
        if not condition:
            self.failures += 1
            if detail:
                print(f"          {detail}")


def _hold_copied_worlds(suite: Suite) -> None:
    print("\nthe repositories each case starts from:")
    with tempfile.TemporaryDirectory() as tmp:
        worlds = [_bare_world(tempfile.TemporaryDirectory(dir=tmp, delete=False))
                  for _ in range(2)]
        (first, one, _two), (second, other, _other) = worlds
        for key, value in (("user.email", "one"), ("user.name", "One")):
            git(one, "config", key, value)
        git(one, "commit", "--quiet", "--allow-empty", "-m", "in one copy")
        git(one, "push", "--quiet", "origin", "HEAD:refs/heads/main")
        third, _one, _two = _bare_world(tempfile.TemporaryDirectory(dir=tmp, delete=False))
        tips = {name: git(name, "rev-parse", "refs/heads/main").stdout.strip()
                for name in (first, one, second, other, third)}
        suite.ok("a commit made and pushed in one copy reaches its own origin",
                 tips[first] == tips[one] != tips[second], repr(tips))
        suite.ok("⛔ and is in neither another copy nor the repository they are copied from",
                 tips[second] == tips[other] == tips[third], repr(tips))


def _hold_throttled_reads(suite: Suite) -> None:
    """A host read refused for a rate limit stays unestablished and names the limit and its wait."""
    print("\nhost reads refused for a rate limit:")
    module = claim
    held = (remote_url, host_slug)
    held_which: object = shutil.which
    held_run: object = subprocess.run

    def a_remote(_root: str | Path, _remote: str) -> str:
        return "a-remote"

    def a_slug(_url: str) -> str:
        return "an-owner/a-name"

    def a_client(_name: str) -> str:
        return "a-client"
    for label, limit in (
        ("the primary limit's line", "gh: API rate limit exceeded for user ID 1. (HTTP 403)"),
        ("the secondary limit's line under a 429",
         "gh: You have exceeded a secondary rate limit. (HTTP 429)"),
    ):
        def refused(command: list[str], **_keywords: object) -> "subprocess.CompletedProcess[str]":
            return subprocess.CompletedProcess(command, 1, "", limit)

        _replace("remote_url", a_remote)
        _replace("host_slug", a_slug)
        setattr(shutil, "which", a_client)
        setattr(subprocess, "run", refused)
        try:
            holder = host_record(".", "origin", "feature/x")
        finally:
            _replace("remote_url", held[0])
            _replace("host_slug", held[1])
            setattr(shutil, "which", held_which)
            setattr(subprocess, "run", held_run)
        said = "; ".join(holder.unestablished)
        suite.ok(f"{label}: the ref's record stays unestablished, naming the limit and its wait",
                 holder.actor is None and "rate limit" in said and "60 s" in said, said)
        liveness = host_unread(subprocess.CompletedProcess(["gh"], 1, "", limit),
                               "what the host records about this branch's pull requests")
        suite.ok(f"{label}: the pull request read names the limit too",
                 "rate limit" in liveness and "60 s" in liveness, liveness)
    plain = host_unread(subprocess.CompletedProcess(["gh"], 1, "", "gh: Not Found (HTTP 404)"),
                        "the host's record of the ref could not be read")
    suite.ok("and a failure that is no rate limit reads as it did",
             plain == "the host's record of the ref could not be read", plain)


def _hold_stack_left(suite: Suite) -> None:  # noqa: PLR0915 -- one world, one case per rule
    """§ 10 -> What a stopped stack leaves: each case, and what keeps the tree whole."""
    print("\nwhat a stopped stack leaves is removed, or named with why it stays:")
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        # The store stands for the machine: one directory per tree, one file per thing left in it.
        store = Path(tmp) / "store"
        store.mkdir()
        tree, other = str(Path(tmp) / "own"), str(Path(tmp) / "other")
        listing = f"ls '{store}'/$(basename \"$MJOLNIR_TREE\") 2>/dev/null || true"
        remove = f"rm '{store}'/$(basename \"$MJOLNIR_TREE\")/\"$MJOLNIR_RESOURCE\""

        def leave(where: str, *names: str) -> None:
            held = store / os.path.basename(where)
            shutil.rmtree(held, ignore_errors=True)
            held.mkdir()
            for name in names:
                (held / name).write_text("data")

        def there(where: str) -> list[str]:
            return sorted(path.name for path in (store / os.path.basename(where)).iterdir())

        def released(stated: StackLeft | None, *, force: bool = False,
                     seconds_left: Callable[[], float] | None = None) -> str:
            """What the release of a fresh claim said, or its refusal."""
            if not Path(tree).exists():
                take(one, "feature/l", tree)
            try:
                return release(one, "feature/l", tree, left_behind=stated, force=force,
                               seconds_left=seconds_left)
            except ClaimError as refusal:
                return str(refusal)

        def whole() -> bool:
            return (Path(tree).exists() and _local_branch(one, "feature/l")
                    and remote_ref_sha(one, "origin", "feature/l") is not None)

        take(one, "feature/o", other)
        leave(tree, "data volume", "image")
        leave(other, "data-other")
        said = released(None)
        suite.ok("a project stating no listing has its release say what it always said",
                 "stack" not in said and there(tree) == ["data volume", "image"]
                 and not Path(tree).exists(), said)
        said = released(StackLeft(listing, remove))
        suite.ok("⛔ what this tree's stack alone left is removed, each named, a blank inside a "
                 "name kept as printed",
                 there(tree) == [] and "removed `data volume`" in said
                 and "removed `image`" in said and not Path(tree).exists(), said)
        suite.ok("⛔ and another tree's data is not touched", there(other) == ["data-other"])
        said = released(StackLeft(listing, remove))
        suite.ok("a stack that left nothing is said to have", "nothing left by its stack" in said,
                 said)

        leave(tree, "image")
        said = released(StackLeft(listing))
        suite.ok("⛔ with no removal stated it is named with that reason, and left",
                 there(tree) == ["image"] and "left `image`" in said
                 and "resource_remove" in said and not Path(tree).exists(), said)

        leave(tree, "cache-shared", "image")
        said = released(StackLeft(listing, remove, (("^cache-", "every tree reads it"),)))
        suite.ok("⛔ what the project keeps stays and its reason is said, the rest is removed",
                 there(tree) == ["cache-shared"] and "every tree reads it" in said
                 and "removed `image`" in said, said)

        leave(tree, "image", "shared")
        leave(other, "shared")
        said = released(StackLeft(listing, remove))
        suite.ok("⛔ a line another tree lists too is kept, and that tree is named",
                 there(tree) == ["shared"] and there(other) == ["shared"]
                 and "kept `shared`" in said and os.path.basename(other) in said, said)
        leave(one, "image")
        leave(tree, "image")
        said = released(StackLeft(listing, remove))
        suite.ok("⛔ and so is one the main checkout lists", there(tree) == ["image"]
                 and there(one) == ["image"] and "kept `image`" in said, said)
        shutil.rmtree(store / os.path.basename(one))
        # A listing for the whole machine: it answers alike for every tree it is asked about.
        said = released(StackLeft("echo image", f"touch '{tmp}/ran'"))
        suite.ok("⛔ a listing that ignores the tree removes nothing",
                 not (Path(tmp) / "ran").exists() and "kept `image`" in said, said)
        only_own = f"case \"$MJOLNIR_TREE\" in */own) {listing};; *) echo away >&2; exit 3;; esac"
        said = released(StackLeft(only_own, remove))
        suite.ok("⛔ a tree whose listing goes unanswered keeps the line, and the reason is said",
                 there(tree) == ["image"] and "could not be read" in said and "exited 3" in said,
                 said)

        for what, stated, expected in (
            ("⛔ an unanswered listing", StackLeft("echo away >&2; exit 1", remove), "unanswered"),
            ("⛔ a removal that left it there", StackLeft(listing, "true"), "still there"),
            ("⛔ a removal that failed", StackLeft(listing, "echo in use; exit 1"), "in use"),
        ):
            said = released(stated)
            suite.ok(f"{what} keeps the tree and the claim whole, and says why",
                     whole() and expected in said and there(tree) == ["image"], said)
            said = released(stated, force=True)
            suite.ok("⛔ which --force does not skip", whole() and expected in said, said)
        said = released(StackLeft(listing, remove), seconds_left=lambda: 0.2)
        suite.ok("⛔ and so does a run with no time left to ask", whole() and "was not asked" in said,
                 said)
        ticks = iter([30.0])
        said = released(StackLeft(listing, remove), seconds_left=lambda: next(ticks, 0.2))
        suite.ok("⛔ and one whose time runs out before the other trees are asked",
                 whole() and "every other tree" in said and there(tree) == ["image"], said)
        said = released(StackLeft(listing, f"{remove}; echo gone already; exit 1"))
        suite.ok("⛔ a removal that exits nonzero over something gone has removed it",
                 there(tree) == [] and "removed `image`" in said and not Path(tree).exists(), said)

        print("\nwhat a person chose to keep:")
        both = StackLeft(listing, remove)
        take(one, "feature/l", tree)
        leave(tree, "data", "image")

        def refused(resource: str, why: str, stated: StackLeft | None, where: str = tree) -> str:
            return _message(lambda: keep_resource(one, where, resource, why, stated)) or ""

        for what, answer, expected in (
            ("a blank reason", refused("data", " ", both), "--why"),
            ("a project stating no listing", refused("data", "w", None), "resource_left"),
            ("a blank line", refused(" ", "w", both), "--resource"),
            ("the main checkout", refused("data", "w", both, one), "not a linked tree"),
        ):
            suite.ok(f"⛔ {what} is refused", expected in answer, answer)
        keep_resource(one, tree, "data", "I still read the figures in it", both)
        said = released(both)
        suite.ok("⛔ is left by the release and named with the person's words",
                 there(tree) == ["data"] and "I still read the figures in it" in said
                 and "removed `image`" in said, said)
        take(one, "feature/l", tree)
        where = kept_path(tree)
        assert where is not None
        suite.ok("and the record goes with the tree, so a later claim keeps nothing by it",
                 not where.exists())
        for shape in ("{ not json", "[]", "{}", '{"kept": {"data": "w"}}', '{"kept": ["data"]}'):
            where.write_text(shape)
            said = released(both)
            suite.ok(f"⛔ a record that cannot be read keeps the tree: `{shape}`",
                     whole() and "could not be read" in said and there(tree) == ["data"], said)
        where.unlink()
        leave(tree, "image")
        told = keep_resource(one, tree, "data", "it is still running", both)
        suite.ok("⛔ a choice made while the listing prints nothing of it is recorded, and said",
                 "does not print it now" in told and "data" in kept_by_person(tree), told)
        leave(tree, "data", "image")
        said = released(both)
        suite.ok("⛔ and is held once the stack is down and the listing prints it",
                 there(tree) == ["data"] and "it is still running" in said, said)
        take(one, "feature/l", tree)
        leave(tree, "image")
        keep_resource(one, tree, "imgae", "misspelt", both)
        said = released(both)
        suite.ok("⛔ one the listing never prints leaves everything, since it may be any of them",
                 there(tree) == ["image"] and "could not be told" in said, said)

        print("\na release that stops after a removal says what it removed:")
        take(one, "feature/l", tree)
        leave(tree, "a-volume", "b-image")
        ticks = iter([30.0, 30.0, 30.0, 30.0])
        said = released(both, seconds_left=lambda: next(ticks, 0.2))
        suite.ok("⛔ one out of time between two removals names the one that ran",
                 whole() and there(tree) == ["b-image"]
                 and "the removal of `a-volume` ran" in said and "ran out" in said, said)
        leave(tree, "image")
        real, this_module = _refuse_occupied, claim

        def entered(where_: str) -> None:
            """Somebody enters the tree while the removal runs."""
            if not there(tree):
                raise ClaimError("refused: occupied")
            real(where_)

        setattr(this_module, "_refuse_occupied", entered)
        try:
            said = released(both)
        finally:
            setattr(this_module, "_refuse_occupied", real)
        suite.ok("⛔ and so does one refused because somebody entered meanwhile",
                 whole() and "occupied" in said and "removed `image`" in said, said)


def _hold_attempts(suite: Suite) -> None:
    """§ 50's attempt trees: cut detached from the claim tree's head, and gone with its release."""
    print("\nattempt trees:")
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree = str(Path(tmp) / "trees" / "7-x")
        take(one, "feature/7-x", tree)
        (Path(tree) / "test_x.py").write_text("assert True\n")
        made = cut_attempts(one, tree, 2, ["test_x.py"])
        suite.ok("attempts are cut beside the claim tree, numbered from one",
                 [str(p) for p in made] == [str(attempt_tree(tree, n)) for n in (1, 2)]
                 and all(p.is_dir() for p in made), repr(made))
        suite.ok("each starts at the claim tree's head",
                 all(git(p, "rev-parse", "HEAD").stdout == git(tree, "rev-parse", "HEAD").stdout
                     for p in made))
        suite.ok("⛔ and carries no branch, so nothing reads it as a claim",
                 all(git(p, "symbolic-ref", "-q", "HEAD", check=False).returncode != 0
                     for p in made))
        suite.ok("the laid files are copied over each",
                 all((p / "test_x.py").read_text() == "assert True\n" for p in made))
        suite.ok("the claim knows every attempt tree",
                 len(attempt_trees(one, tree)) == 2, repr(attempt_trees(one, tree)))
        suite.ok("⛔ a second cut over standing attempts is refused",
                 _raises(lambda: cut_attempts(one, tree, 2, ["test_x.py"])))
        suite.ok("⛔ one attempt is not cut: it is the claim tree itself",
                 _raises(lambda: cut_attempts(one, tree, 1)))
        out = release(one, "feature/7-x", tree)
        suite.ok("⛔ the release removes every attempt tree with the claim tree",
                 not attempts_dir(tree).exists() and attempt_trees(one, tree) == []
                 and "2 attempt tree(s) removed" in out, out)

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree = str(Path(tmp) / "trees" / "8-y")
        take(one, "feature/8-y", tree)
        (Path(tree) / "work.txt").write_text("half done\n")
        suite.ok("⛔ a claim tree holding work beyond its head and the laid files is refused",
                 _raises(lambda: cut_attempts(one, tree, 2, [])))
        suite.ok("and the refusal leaves no attempt tree behind",
                 not attempts_dir(tree).exists() and attempt_trees(one, tree) == [])

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree = str(Path(tmp) / "trees" / "9-z")
        take(one, "feature/9-z", tree)
        made = cut_attempts(one, tree, 2, [])
        suite.ok("⛔ a release asked from inside an attempt tree is refused, and removes nothing",
                 _raises(lambda: release(one, "feature/9-z", tree, here=str(made[0])))
                 and all(p.exists() for p in made) and Path(tree).exists())
        git(one, "worktree", "lock", str(made[0]))
        suite.ok("⛔ an attempt tree that will not go fails the release before the claim tree goes",
                 _raises(lambda: release(one, "feature/9-z", tree)) and Path(tree).exists()
                 and made[0].exists())
        git(one, "worktree", "unlock", str(made[0]))
        again = release(one, "feature/9-z")
        suite.ok("so a re-run naming no tree still finds every attempt tree and removes it",
                 attempt_trees(one, tree) == [] and not attempts_dir(tree).exists()
                 and not Path(tree).exists(), again)


def _instant(stamp: str) -> datetime:
    """A fixture's own timestamp as an instant, which the suite writes and so can always read."""
    read = moment(stamp)
    if read is None:
        raise ClaimError(f"the fixture's timestamp {stamp!r} did not parse")
    return read


def _free_item(number: str) -> dict[str, object]:
    """An item § 10's tracker reading finds nothing against: open, and assigned to nobody."""
    return {"number": number, "state": "open", "assignees": []}


def _fake_tracker(operations: dict[str, object]) -> Callable[[config.Config], port.Port]:
    """A tracker port over the configuration handed in, answered by `operations` and no host."""
    import _ports as port  # noqa: PLC0415 -- see `_load_tracker_port`

    def load(configuration: config.Config) -> port.Port:
        return port.Port(configuration, port.port_spec(), adapter=port.Adapter(operations))

    return load


# The people block every shipped example states, swapped for a map in the assignee fixtures.
_ABSENT_PEOPLE = re.compile(r"^people:\n(?:(?:  .*|)\n)*?(?=\S)", re.MULTILINE)


def _assignee_project(root: Path, people: str | None) -> str:
    """A project at `root` stating the shipped GitHub Issues example, its people block swapped."""
    example = (
        Path(__file__).resolve().parent.parent / "config" / "examples" / "github-issues.yaml"
    ).read_text()
    if people is not None:
        found = _ABSENT_PEOPLE.search(example)
        if found is None:
            raise ClaimError("the fixture's example no longer states a people block to swap")
        example = example[: found.start()] + people + example[found.end():]
    stated = root / ".claude" / "mjolnir.yaml"
    stated.parent.mkdir(parents=True, exist_ok=True)
    stated.write_text(example)
    return str(root)


def _hold_assignee(suite: Suite) -> None:
    """The assignee write `take` performs beside the claim: its four arms, and the claim standing."""
    import _ports as port  # noqa: PLC0415 -- see `_load_tracker_port`

    this_module = claim
    written: list[tuple[str, str]] = []

    def assigns(number: str, who: str = AUTHENTICATED) -> dict[str, object]:
        written.append((str(number), who))
        return {"number": number, "assignees": [who]}

    def refuses(number: str, who: str = AUTHENTICATED) -> dict[str, object]:
        raise port.HostUnavailable(f"the host turned away assigning {who} to {number}")

    def assigned(root: str, tracker: dict[str, object], role: str | None = None) -> str:
        kept = _load_tracker_port
        setattr(this_module, "_load_tracker_port", _fake_tracker(tracker))
        try:
            return assign_claimed("12", skills_root=root, role=role)
        finally:
            setattr(this_module, "_load_tracker_port", kept)

    with tempfile.TemporaryDirectory() as tmp:
        mapped = Path(tmp) / "mapped"
        (mapped).mkdir()
        (mapped / "people.yaml").write_text("developer: the-developer\n")
        map_root = _assignee_project(
            mapped, "people:\n  carrier: file\n  source: people.yaml\n  key: handle\n\n"
        )
        plain_root = _assignee_project(Path(tmp) / "plain", None)

        written.clear()
        said = assigned(map_root, {"assign": assigns}, role="developer")
        suite.ok("⛔ the assignee written is the map's answer for the role",
                 written == [("12", "the-developer")], repr(written))
        suite.ok("and the output says it came from the map, naming the role and the pointer",
                 said.startswith(ASSIGNEE_LINE) and "written" in said and "'developer'" in said
                 and "people.yaml" in said, said)

        # ⛔ No role stated: the one the gate compares against is the one written. The gate is
        # the example's own with the check appended, so a reader refusing the pair would say so.
        gated = Path(map_root) / ".claude" / "mjolnir.yaml"
        ungated = gated.read_text()
        closed = '  - { check: no_open_blockers, stop: "An issue this one depends on has not landed yet." }\n'
        if closed not in ungated:
            raise ClaimError("the fixture's example no longer ends its gate on no_open_blockers")
        gated.write_text(ungated.replace(
            closed,
            closed + '  - { check: assignee_matches_role, role: developer, stop: "Not yours." }\n',
            1,
        ))
        written.clear()
        said = assigned(map_root, {"assign": assigns})
        suite.ok("⛔ with no role stated, the gate's `assignee_matches_role` role is the one written",
                 written == [("12", "the-developer")], repr(written) + " " + said)

        # The planted violation the gate exists against: a stated role the gate does not compare.
        (mapped / "people.yaml").write_text("developer: the-developer\nreviewer: the-reviewer\n")
        written.clear()
        said = assigned(map_root, {"assign": assigns}, role="reviewer")
        suite.ok("⛔ a stated role the gate does not compare against loses to the gate's",
                 written == [("12", "the-developer")], repr(written) + " " + said)
        suite.ok("and the output names the stated role it did not use",
                 "'reviewer' was not used" in said, said)

        gated.write_text(ungated.replace(
            closed,
            closed
            + '  - { check: assignee_matches_role, role: developer, stop: "Not yours." }\n'
            + '  - { check: assignee_matches_role, role: reviewer, stop: "Not theirs." }\n',
            1,
        ))
        written.clear()
        said = assigned(map_root, {"assign": assigns}, role="developer")
        suite.ok("⛔ a gate naming several roles chooses none, writing the authenticated identity",
                 written == [("12", AUTHENTICATED)] and "several roles" in said, said)
        (mapped / "people.yaml").write_text("developer: the-developer\n")
        gated.write_text(ungated)
        written.clear()
        said = assigned(map_root, {"assign": assigns})
        suite.ok("and with neither, the authenticated identity is written and the output says why",
                 written == [("12", AUTHENTICATED)] and "no role was named" in said, said)

        written.clear()
        said = assigned(map_root, {"assign": assigns}, role="reviewer")
        suite.ok("⛔ a map naming no such role falls back to the authenticated identity",
                 written == [("12", AUTHENTICATED)], repr(written))
        suite.ok("and the output names the stop it fell back from",
                 "authenticates as" in said and "'reviewer'" in said, said)

        written.clear()
        said = assigned(plain_root, {"assign": assigns})
        suite.ok("⛔ a project carrying no map writes the identity the tracker authenticates as",
                 written == [("12", AUTHENTICATED)], repr(written))
        suite.ok("and the output says no map is carried",
                 "written" in said and "people.carrier: none" in said, said)

        (mapped / "people.yaml").unlink()
        written.clear()
        said = assigned(map_root, {"assign": assigns}, role="developer")
        suite.ok("⛔ a map pointer that does not resolve falls back too, and says so",
                 written == [("12", AUTHENTICATED)] and "stopped" in said, said)

        written.clear()
        said = assigned(plain_root, {})
        suite.ok("⛔ `assign` unavailable is reported as not written, never as written",
                 not written and "not written" in said and "unavailable" in said
                 and "claim stands" in said, said)

        said = assigned(plain_root, {"assign": refuses})
        suite.ok("⛔ a write the host turns away is reported failed, with the host's words",
                 "not written" in said and "failed" in said and "turned away" in said
                 and "claim stands" in said, said)

        # The planted violation: a write that raises past the port's own outcomes. The line has to
        # come back anyway, or a crash after the claim reads as a refusal of it.
        def explodes(number: str, who: str = AUTHENTICATED) -> dict[str, object]:
            raise RuntimeError("an adapter fault")

        said = assigned(plain_root, {"assign": explodes})
        suite.ok("and a write that raises is reported, never raised past the claim",
                 "not written" in said and "an adapter fault" in said, said)

        # ⛔ The claim through the command: a failed write leaves it standing and the exit the
        # claim's.
        with tempfile.TemporaryDirectory() as world:
            class _Stack:
                name = world

            origin, one, _ = _bare_world(_Stack())
            _assignee_project(Path(one), None)
            trees = str(Path(world) / "trees")
            out, err = io.StringIO(), io.StringIO()
            kept = _load_tracker_port
            setattr(this_module, "_load_tracker_port", _fake_tracker({"assign": refuses, "read_item": _free_item}))
            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = main([
                        "take", "--repo-root", one, "--branch-prefix", "feature", "--item", "12",
                        "--title", "x", "--tree-dir", trees, "--skills-root", one,
                    ])
            finally:
                setattr(this_module, "_load_tracker_port", kept)
            published = git(origin, "rev-parse", "--verify", "--quiet",
                            f"{REFS_PREFIX}feature/12-x", check=False).stdout.strip()
            suite.ok("⛔ a failed assignee write leaves the claim taken and the exit zero",
                     code == 0 and bool(published) and (Path(trees) / "12-x").is_dir()
                     and "claimed `feature/12-x`" in out.getvalue(), out.getvalue() + err.getvalue())
            suite.ok("and the command's output carries the failure in words",
                     "not written" in out.getvalue() and "claim stands" in out.getvalue(),
                     out.getvalue())


def _hold_tracker_reading(suite: Suite) -> None:
    """§ 10's tracker reading before a take: each arm planted, and a take-over carried out."""
    import _ports as port  # noqa: PLC0415 -- see `_load_tracker_port`

    this_module = claim
    item: dict[str, object] = {}
    assigned: list[tuple[str, str, bool]] = []

    def reads(number: str) -> dict[str, object]:
        return {"number": number, **item}

    def identity() -> dict[str, object]:
        return {"login": "me"}

    def assigns(number: str, who: str = AUTHENTICATED, replace: bool = False) -> dict[str, object]:
        assigned.append((str(number), who, replace))
        held = [] if replace else list(_listed(item.get("assignees")))
        return {"number": number, "assignees": [*held, {"login": "me"}]}

    def raises(number: str) -> dict[str, object]:
        raise port.HostUnavailable("the host did not answer")

    ours: list[str] = []

    def held(root: str, tracker: dict[str, object], **stands: object) -> str | None:
        item.clear()
        item.update(stands)
        ours.clear()
        kept = _load_tracker_port
        setattr(this_module, "_load_tracker_port", _fake_tracker(tracker))
        try:
            return tracker_hold("12", skills_root=root, already_ours=ours)
        finally:
            setattr(this_module, "_load_tracker_port", kept)

    whole: dict[str, object] = {"read_item": reads, "read_identity": identity}
    with tempfile.TemporaryDirectory() as tmp:
        board = _status_project(Path(tmp) / "board", "github-projects.yaml")

        said = held(board, whole, status="Todo", assignees=[])
        suite.ok("an item in its first status with nobody assigned is not held", said is None,
                 repr(said))

        said = held(board, whole, status="In Progress", assignees=[])
        suite.ok("⛔ an item in `in_flight` with no ref claiming it is held, the status named",
                 said is not None and HELD_ON_TRACKER in said and "`in_flight`" in said
                 and "`In Progress`" in said, repr(said))
        said = held(board, whole, status="Merged", assignees=[])
        suite.ok("⛔ so is one further on than `in_flight`", said is not None
                 and "`code_landed`" in said, repr(said))

        said = held(board, whole, status="Todo", assignees=[{"login": "somebody"}])
        suite.ok("⛔ an item assigned to somebody else is held, and the assignee is named",
                 said is not None and "`somebody`" in said and "not to this claim's identity" in said,
                 repr(said))

        said = held(board, whole, status="Todo", assignees=[{"login": "me"}])
        suite.ok("⛔ an item in `initial` assigned to this claim's own identity alone is not held, "
                 "and reads as already ours",
                 said is None and ours == ["me"], repr((said, ours)))

        said = held(board, whole, status="In Progress", assignees=[{"login": "me"}])
        suite.ok("⛔ an item past `initial` assigned to this claim's own identity with no ref is "
                 "held as a possible orphan, never read as free",
                 said is not None and "possible orphan" in said and "`me`" in said and not ours,
                 repr((said, ours)))
        said = held(board, whole, status="Merged", assignees=[{"login": "me"}])
        suite.ok("⛔ so is one further on, the status and the possible orphan both named",
                 said is not None and "`code_landed`" in said and "possible orphan" in said
                 and not ours, repr((said, ours)))

        said = held(board, whole, status="Todo", assignees=[{"login": "me"}, {"login": "somebody"}])
        suite.ok("⛔ an item in `initial` with a co-assignee besides this claim's identity is held",
                 said is not None and "`somebody`" in said and not ours, repr((said, ours)))

        said = held(board, whole, status="a column nothing maps", assignees=[{"login": "me"}])
        suite.ok("⛔ an item assigned to this claim's identity whose status is unread is held",
                 said is not None and "status is unread" in said and "possible orphan" in said
                 and not ours, repr((said, ours)))

        said = held(board, {"read_item": reads}, status="Todo", assignees=[{"login": "me"}])
        suite.ok("⛔ where whose identity it is cannot be read, the assignee still holds the take",
                 said is not None and "unestablished" in said and "read_identity" in said, repr(said))

        said = held(board, {}, status="Todo", assignees=[])
        suite.ok("⛔ `read_item` unavailable holds the take, the reading named unread",
                 said is not None and "unread" in said and "read_item" in said, repr(said))
        said = held(board, {"read_item": raises, "read_identity": identity})
        suite.ok("⛔ a read the host did not answer holds the take, never reads as free",
                 said is not None and "unread" in said and "did not answer" in said, repr(said))
        said = held(board, whole, status="Todo")
        suite.ok("⛔ an answer carrying no assignee field reads the assignees unread",
                 said is not None and "assignees are unread" in said, repr(said))
        said = held(board, whole, status="a column nothing maps", assignees=[])
        suite.ok("⛔ a status word nothing maps reads the status unread",
                 said is not None and "status is unread" in said, repr(said))

        # ⛔ A landed change places an item past `in_flight` legitimately -- a second change under
        # it -- so only `in_flight` itself holds then.
        item.clear()
        item.update(status="Merged", assignees=[])
        kept_loader = _load_tracker_port
        setattr(this_module, "_load_tracker_port", _fake_tracker(whole))
        try:
            second = tracker_hold("12", skills_root=board, landed_change=True)
            item.update(status="In Progress")
            flying = tracker_hold("12", skills_root=board, landed_change=True)
        finally:
            setattr(this_module, "_load_tracker_port", kept_loader)
        suite.ok("⛔ an item past `in_flight` with a landed change under it is not held",
                 second is None, repr(second))
        suite.ok("but one in `in_flight` is held even with a landed change under it",
                 flying is not None and "`in_flight`" in flying, repr(flying))

        # ⛔ A project mapping no status to a role is told so, rather than held or left silent.
        def no_ladder() -> list[str]:
            return []

        def unmapped_loader(configuration: config.Config) -> port.Port:
            # A port over a project mapping no status to a role: its ladder is empty.
            tracker = _fake_tracker(whole)(configuration)
            setattr(tracker, "roles", no_ladder)
            return tracker

        notes: list[str] = []
        item.clear()
        item.update(status="Todo", assignees=[])
        setattr(this_module, "_load_tracker_port", unmapped_loader)
        try:
            quiet = tracker_hold("12", skills_root=board, notes=notes)
        finally:
            setattr(this_module, "_load_tracker_port", kept_loader)
        suite.ok("⛔ a project mapping no status to a role is told the status was not read",
                 any("no status here maps a role" in note for note in notes), repr((quiet, notes)))

        # ⛔ With no status to read, nothing says the item is unstarted, so an item assigned to
        # this claim's own identity is still held as a possible orphan.
        item.update(assignees=[{"login": "me"}])
        ours.clear()
        setattr(this_module, "_load_tracker_port", unmapped_loader)
        try:
            unladdered = tracker_hold("12", skills_root=board, already_ours=ours)
        finally:
            setattr(this_module, "_load_tracker_port", kept_loader)
        suite.ok("⛔ and an item assigned to this claim's identity there is held, its status unread",
                 unladdered is not None and "possible orphan" in unladdered and not ours,
                 repr((unladdered, ours)))

        # ⛔ `ready` is short of `in_flight` but past `initial`, so an item standing in it and
        # assigned to this claim's identity is gated and may be under way: still held.
        def in_ready(number: object) -> tuple[str | None, str | None, str | None]:
            return "ready", "Ready", None

        def ready_loader(configuration: config.Config) -> port.Port:
            # A port over a project whose item stands in a status mapped to `ready`.
            tracker = _fake_tracker(whole)(configuration)
            setattr(tracker, "role_held", in_ready)
            return tracker

        item.update(status="Ready", assignees=[{"login": "me"}])
        ours.clear()
        setattr(this_module, "_load_tracker_port", ready_loader)
        try:
            gated = tracker_hold("12", skills_root=board, already_ours=ours)
        finally:
            setattr(this_module, "_load_tracker_port", kept_loader)
        suite.ok("⛔ an item in `ready` assigned to this claim's identity alone is held, never read "
                 "as unstarted", gated is not None and "possible orphan" in gated and not ours,
                 repr((gated, ours)))

        # ⛔ A map's handle matches an assignee by an account id as well as a login, the shape a
        # tracker addressing people by id gives one.
        import config  # noqa: PLC0415 -- see `_load_tracker_port`

        board_config, _stop = config.read_or_why(board)
        kept_identity = _identity_to_assign

        def by_handle(configuration: config.Config, stated: str | None) -> tuple[str, str]:
            return "acc-1", "the map's answer"

        by_map: dict[str, object] | None = None
        if board_config is not None:
            setattr(this_module, "_identity_to_assign", by_handle)
            try:
                by_map, _unknown = claiming_identity(
                    board_config, _fake_tracker(whole)(board_config), None
                )
            finally:
                setattr(this_module, "_identity_to_assign", kept_identity)
        suite.ok("⛔ a map's handle is this claim's own identity on a tracker that matches by id",
                 by_map is not None and same_person({"id": "acc-1", "name": "Me"}, by_map),
                 repr(by_map))

    # ⛔ A live ref of the very name this start derives is the push's to refuse, with the true
    # answer; the tracker reading is not taken over it.
    with tempfile.TemporaryDirectory() as world:
        class _Sibling:
            name = world

        origin, one, _ = _bare_world(_Sibling())
        git(one, "push", "-q", "origin", f"HEAD:{REFS_PREFIX}feature/12-x")
        asked: list[bool] = []
        try:
            take(one, prefix="feature", item="12", title="x", tree=str(Path(world) / "t"),
                 before_publish=asked.append)
            refused = ""
        except ClaimError as error:
            refused = str(error)
        suite.ok("⛔ a live ref of this start's own name is refused by the push, not read as held "
                 "on the tracker", not asked and "is taken" in refused and HELD_ON_TRACKER not in refused,
                 repr((asked, refused)))

        # ⛔ Through the command: a hold is a refusal that leaves nothing behind, and a take-over is
        # the person's answer carried into the assignee write.
        with tempfile.TemporaryDirectory() as world:
            class _Stack:
                name = world

            origin, one, _ = _bare_world(_Stack())
            _status_project(Path(one), "github-projects.yaml")
            trees = str(Path(world) / "trees")
            tracker = {**whole, "assign": assigns}

            def took(number: str, *extra: str) -> tuple[int, str]:
                out, err = io.StringIO(), io.StringIO()
                kept = _load_tracker_port
                setattr(this_module, "_load_tracker_port", _fake_tracker(tracker))
                try:
                    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                        code = main([
                            "take", "--repo-root", one, "--branch-prefix", "feature",
                            "--item", number, "--title", "x", "--tree-dir", trees,
                            "--skills-root", one, *extra,
                        ])
                finally:
                    setattr(this_module, "_load_tracker_port", kept)
                return int(str(code)), out.getvalue() + err.getvalue()

            def published(number: str) -> str:
                return git(origin, "rev-parse", "--verify", "--quiet",
                           f"{REFS_PREFIX}feature/{number}-x", check=False).stdout.strip()

            item.clear()
            item.update(status="Todo", assignees=[{"login": "somebody"}])
            code, said = took("12")
            suite.ok("⛔ a take the tracker holds is refused before any ref or tree exists",
                     code != 0 and HELD_ON_TRACKER in said and not published("12")
                     and not (Path(trees) / "12-x").exists() and not assigned, said)

            code, said = took("12", "--take-over", "replace")
            suite.ok("⛔ the person's take-over claims it, and replace is what the write asks for",
                     code == 0 and bool(published("12")) and assigned == [("12", AUTHENTICATED, True)]
                     and "asked to replace" in said and "now reads `me`" in said, said)

            assigned.clear()
            item.update(status="Todo", assignees=[{"login": "somebody"}])
            code, said = took("13", "--take-over", "keep")
            suite.ok("and keep writes beside the existing assignee, the line naming both",
                     code == 0 and assigned == [("13", AUTHENTICATED, False)]
                     and "asked to keep" in said and "`somebody`, `me`" in said, said)

            assigned.clear()
            item.update(status="Todo", assignees=[{"login": "me"}])
            code, said = took("14")
            suite.ok("⛔ an unstarted item already ours is claimed with no take-over, the tree cut",
                     code == 0 and bool(published("14")) and (Path(trees) / "14-x").is_dir()
                     and HELD_ON_TRACKER not in said, said)
            suite.ok("and the assignee line says it already read as ours, nothing rewritten",
                     not assigned and "already read as ours" in said and "`me`" in said
                     and "Nothing was written" in said, said)

            item.update(status="In Progress", assignees=[{"login": "me"}])
            code, said = took("15")
            suite.ok("⛔ but one already in flight and ours is refused, nothing left behind",
                     code != 0 and "possible orphan" in said and not published("15")
                     and not assigned, said)


def _listed(value: object) -> list[object]:
    """A list, or the empty one: the fixtures' own reading of an assignee field."""
    return list(value) if isinstance(value, list) else []


STANDS_FOR = 120


def _leaves(noted: Path) -> str:
    return f"sleep {STANDS_FOR} & echo $! > '{noted}'; wait"


def _noted(noted: Path) -> str:
    return noted.read_text().strip() if noted.exists() else ""


@contextlib.contextmanager
def _bounds_of(command: str, noted: Path | None = None) -> Iterator[list[float | None]]:
    asked: list[float | None] = []

    def wait(self: subprocess.Popen[bytes], timeout: float | None = None) -> int:
        if self.args == command:
            asked.append(timeout)
            until = time.monotonic() + STANDS_FOR / 2
            while noted and not _noted(noted) and time.monotonic() < until:
                time.sleep(0.05)
        began = time.monotonic()
        while (code := self.poll()) is None:
            if timeout is not None and time.monotonic() - began >= timeout:
                raise subprocess.TimeoutExpired(command, timeout)
            time.sleep(0.01)
        return code

    with mock.patch("subprocess.Popen.wait", wait):
        yield asked


def _gone(noted: Path) -> bool:
    written = _noted(noted)
    if not written:
        return False
    until = time.monotonic() + STANDS_FOR / 2
    while time.monotonic() < until:
        try:
            os.kill(int(written), 0)
        except ProcessLookupError:
            return True
        time.sleep(0.05)
    return False


def _race(
    one: str, two: str, tmp: str, names: tuple[str, str], *, winner_rule: bool = True,
    retakes: int = RETAKE_ATTEMPTS,
) -> list[str]:
    """Two takes on one item under two names, held together after their last look and after the
    push, so each post-check reads both refs -- the order the measured race took. What each take
    said, in order."""
    import threading  # noqa: PLC0415 -- the suite's alone

    checked, pushed = threading.Barrier(2, timeout=60), threading.Barrier(2, timeout=60)
    said = ["", ""]

    def checked_both(_landed: bool) -> None:
        checked.wait()

    def pushed_both() -> None:
        pushed.wait()

    def run(index: int, root: str, branch: str) -> None:
        try:
            said[index] = take(
                root, branch, str(Path(tmp) / f"race{index}"),
                before_publish=checked_both, _after_publish=pushed_both, _last_look=False,
                _winner_rule=winner_rule, _retakes=retakes,
            )
        except (ClaimError, threading.BrokenBarrierError) as exc:
            said[index] = str(exc) if str(exc).startswith("refused") else f"refused: {exc}"

    threads = [
        threading.Thread(target=run, args=(0, one, names[0])),
        threading.Thread(target=run, args=(1, two, names[1])),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return said


def _hold_session_holder(suite: Suite) -> None:
    """Issue 816: two sessions in one checkout, the loser told the claim is another session's."""
    print("\ntwo sessions in one checkout, and the session holding a claim:")
    a, b = "session-a-816", "session-b-816"
    branch = "feature/81-shared"
    with tempfile.TemporaryDirectory() as tmp:
        _hold_session_holder_in(suite, tmp, a, b, branch)


def _hold_session_holder_in(suite: Suite, tmp: str, a: str, b: str, branch: str) -> None:
    import holder  # noqa: PLC0415 -- the suite's
    import entering  # noqa: PLC0415 -- the suite's

    stack = tempfile.TemporaryDirectory(dir=tmp)
    _, one, _ = _bare_world(stack)
    tree = str(Path(tmp) / "81-shared")
    said_a = take(one, branch, tree, session=a)
    suite.ok("the winner's take records it as the holder and says so",
             "holder: this session" in said_a and holder.verdict(one, "81", a).kind
             == holder.HOLDS, said_a)
    # One second apart, from the same checkout: the shape the item measured.
    said_b = ""
    try:
        take(one, branch, str(Path(tmp) / "81-shared-b"), session=b)
    except ClaimError as exc:
        said_b = str(exc)
    suite.ok("⛔ the loser's refusal names the claim as another session's",
             "taken by another session" in said_b and "not this session's claim" in said_b,
             said_b)
    previous = os.environ.get(holder.SESSION_ENV)
    os.environ[holder.SESSION_ENV] = b
    try:
        after = status(one, branch).report()
    finally:
        if previous is None:
            os.environ.pop(holder.SESSION_ENV, None)
        else:
            os.environ[holder.SESSION_ENV] = previous
    suite.ok("⛔ and the loser's status that follows names another session as the holder",
             f"another session ({holder.short(a)})" in after, after)
    provisional = Status(True, "0" * 40, Holder(), Liveness(
        False, "young", provisional=True), False).report()
    suite.ok("⛔ a provisional reading says another session mid-start, never this one's",
             "another session mid-start, never this session's claim" in provisional
             and "second provisional or taken reading means the item is taken" in provisional,
             provisional)

    # Bullet 6: the holder works in its tree through `cd` alone, so no process stands in it
    # -- this suite's own process included, its cwd being elsewhere.
    sha = remote_ref_sha(one, "origin", branch) or ""
    holder.refresh(a, one)
    unleased = read_liveness(one, "origin", branch, "main", sha, lease_arm=False)
    suite.ok("with the lease arm planted away a holder outside its tree reads not live "
             "(so the lease is what sees it)", not unleased.live, unleased.reason)
    leased = read_liveness(one, "origin", branch, "main", sha)
    suite.ok("⛔ with it, the holder whose lease is fresh reads live",
             leased.live and "refreshed its lease" in leased.reason, leased.reason)
    refused_again = ""
    try:
        take(one, branch, str(Path(tmp) / "81-shared-c"), session=b)
    except ClaimError as exc:
        refused_again = str(exc)
    suite.ok("⛔ and a second take on it is refused, reading the holder live off its lease rather "
             "than as an orphan to ask about",
             refused_again.startswith("refused") and "refreshed its lease" in refused_again
             and "orphaned-candidate" not in refused_again, refused_again)

    # Bullet 2: two bare starts one second apart, each walking the same ordered candidates.
    # ⛔ The loser moves on only where the refusal itself says the claim is another session's;
    # a refusal leaving that open is read the way the measured session read it -- as possibly its
    # own, the item kept -- so the check reddens with the wording gone.
    def start(session: str, candidates: list[str]) -> tuple[str, str]:
        for item in candidates:
            leaf = f"{item}-cand"
            try:
                take(one, f"feature/{leaf}", str(Path(tmp) / f"{leaf}-{session}"),
                     session=session)
                return item, str(Path(tmp) / f"{leaf}-{session}")
            except ClaimError as exc:
                if "taken by another session" in str(exc):
                    continue
                return item, ""
        return "", ""

    won = start(a, ["91", "92"])
    lost = start(b, ["91", "92"])
    suite.ok("⛔ the losing start ends on its next candidate, not the winner's item",
             won[0] == "91" and lost[0] == "92", f"{won} / {lost}")
    payload: dict[str, object] = {"tool_name": "EnterWorktree", "session_id": b,
                                  "tool_input": {"path": won[1]}, "cwd": one,
                                  "transcript_path": ""}
    entry = entering.holder_answer(payload)
    suite.ok("⛔ and its entry into the winner's tree is refused",
             '"deny"' in json.dumps(entry) and "another session" in json.dumps(entry),
             json.dumps(entry))
    refused_text = (Path(__file__).resolve().parent.parent / "skills" / "start" / "references"
                    / "claim-refused.md").read_text(encoding="utf-8")
    suite.ok("⛔ the start's procedure has no step overruling a refusal by comparing times",
             "No step compares a ref's or a tree's times with this session's calls"
             in " ".join(refused_text.split()), "claim-refused.md")


def _hold_in_flight(suite: Suite) -> None:
    """Issue 895: a start in a session holding an unfinished item is declined, through `main`."""
    print("\nan item in flight in the session, and the start it stops:")
    this_module = claim

    def assigns(number: str, who: str = AUTHENTICATED) -> dict[str, object]:
        return {"number": number, "assignees": [who]}

    kept_port = _load_tracker_port
    setattr(this_module, "_load_tracker_port",
            _fake_tracker({"assign": assigns, "read_item": _free_item}))
    try:
        for hold in (_hold_second_item, _hold_no_item, _hold_relative_tree, _hold_unrecorded_holder,
                     _hold_failed_cut, _hold_handed_over, _hold_ended_items, _hold_grouping_run,
                     _hold_unread_flight):
            with tempfile.TemporaryDirectory() as tmp:
                hold(suite, tmp)
    finally:
        setattr(this_module, "_load_tracker_port", kept_port)
    _hold_in_flight_text(suite)


class _Starts:
    """One clone of a bare host, and the claim command run in it as a named session."""

    def __init__(self, tmp: str, *, runs_sets: bool = False) -> None:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        self._stack = stack
        self.origin, self.one, self.two = _bare_world(stack)
        _status_project(Path(self.one), "github-issues.yaml")
        if runs_sets:
            stated = Path(self.one) / ".claude" / "mjolnir.yaml"
            whole = stated.read_text()
            if whole.count("\n  milestone: none\n") != 1:
                raise ClaimError("the fixture's example no longer states `milestone: none`")
            stated.write_text(whole.replace("\n  milestone: none\n", "\n  milestone: workflow\n"))
        self.trees = Path(tmp) / "trees"
        for clone in (self.one, self.two):
            git(clone, "config", "user.email", "t@t")
            git(clone, "config", "user.name", "T")

    def run(self, session: str, *argv: str) -> tuple[int, str]:
        import holder  # noqa: PLC0415 -- the suite's

        before = os.environ.pop(holder.SESSION_ENV, None)
        if session:
            os.environ[holder.SESSION_ENV] = session
        out = io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                code = main([*argv, "--skills-root", self.one])
        finally:
            os.environ.pop(holder.SESSION_ENV, None)
            if before is not None:
                os.environ[holder.SESSION_ENV] = before
        return int(str(code)), out.getvalue()

    def take(self, session: str, item: str, *extra: str) -> tuple[int, str]:
        return self.run(session, "take", "--repo-root", self.one, "--branch-prefix", "feature",
                        "--item", item, "--title", "x", "--tree-dir", str(self.trees), *extra)

    def left(self, item: str) -> list[str]:
        """What of a claim on `item` exists: the ref on the host, the branch here, the tree."""
        ref = f"{REFS_PREFIX}feature/{item}-x"
        return [what for what, there in (
            ("ref", git(self.origin, "rev-parse", "--verify", "--quiet", ref, check=False)
             .returncode == 0),
            ("branch", _local_branch(self.one, f"feature/{item}-x")),
            ("tree", self.tree(item).exists())) if there]

    def tree(self, item: str) -> Path:
        return self.trees / f"{item}-x"

    def work(self, item: str) -> None:
        """A commit of the item's own, published on its claim."""
        (self.tree(item) / f"{item}.txt").write_text("work\n")
        git(self.tree(item), "add", f"{item}.txt")
        git(self.tree(item), "commit", "--quiet", "-m", f"item {item}")
        git(self.tree(item), "push", "--quiet", "origin", f"feature/{item}-x")

    def work_again(self, item: str) -> None:
        """A second commit on the claim, over whatever its ref was moved to."""
        (self.tree(item) / f"{item}.txt").write_text("again\n")
        git(self.tree(item), "commit", "--quiet", "-am", f"item {item} again")
        git(self.tree(item), "push", "--quiet", "--force", "origin", f"feature/{item}-x")

    def squash(self, item: str, *, moved_on: bool) -> None:
        """The item squash-merged on the host, from another clone; then its file changed again."""
        git(self.two, "fetch", "--quiet", "origin")
        git(self.two, "merge", "--quiet", "--squash", f"origin/feature/{item}-x")
        git(self.two, "commit", "--quiet", "-m", f"item {item} landed")
        if moved_on:
            (Path(self.two) / f"{item}.txt").write_text("later\n")
            git(self.two, "commit", "--quiet", "-am", "later")
        git(self.two, "push", "--quiet", "origin", "HEAD:main")


def _hold_second_item(suite: Suite, tmp: str) -> None:
    this_module = claim
    world = _Starts(tmp)
    a, b = "session-a-895", "session-b-895"

    # ⛔ The plant: with the reading taken away, the second claim is taken beside the first.
    reading = in_flight_answer

    def nothing_held(*_args: object, **_named: object) -> InFlightAnswer:
        return InFlightAnswer(NOTHING_HELD, "")

    setattr(this_module, "in_flight_answer", nothing_held)
    try:
        first, second = world.take("session-p-895", "1"), world.take("session-p-895", "2")
    finally:
        setattr(this_module, "in_flight_answer", reading)
    suite.ok("with the reading planted away one session claims two items (so the reading is what "
             "stops it)", first[0] == second[0] == 0 and len(world.left("2")) == 3, second[1])

    code, said = world.run(a, "in-flight")
    suite.ok("a session holding nothing is told so, and exits 0",
             code == 0 and said.startswith(f"{FLIGHT_LINE} none"), said)
    code, said = world.take(a, "7")
    suite.ok("and its first item is taken, with nothing said of an item in flight",
             code == 0 and "claimed `feature/7-x`" in said and FLIGHT_LINE not in said, said)

    code, said = world.take(a, "8")
    suite.ok("⛔ a second item is declined with no ref, branch or tree left",
             code == 1 and said.startswith("refused") and world.left("8") == [],
             f"{world.left('8')} {said}")
    tree = str(world.tree("7").resolve())
    suite.ok("⛔ the refusal names the held item, its branch and its tree, and how to resume it",
             "holds item 7" in said and "`feature/7-x`" in said and tree in said
             and f"To resume item 7, enter its tree {tree}" in said, said)
    bare_code, bare = world.run(a, "in-flight")
    suite.ok("⛔ a start naming nothing is declined with the same answer before any item is chosen",
             bare_code == 1 and bare == said, bare)
    others = [world.take(a, item) for item in ("9", "10")]
    suite.ok("⛔ and no later candidate is taken either",
             [one[0] for one in others] == [1, 1] and world.left("9") == world.left("10") == [],
             repr(others))
    code, named = world.run(a, "take", "--repo-root", world.one, "--branch", "feature/8-x",
                            "--tree", str(world.tree("8")))
    suite.ok("⛔ nor by a branch named by hand", code == 1 and world.left("8") == [], named)
    keyed = world.trees / "by-key"
    code, named = world.run(a, "take", "--repo-root", world.one, "--branch", "feature/KEY-9-y",
                            "--tree", str(keyed))
    suite.ok("⛔ nor by one named by hand for a keyed item",
             code == 1 and not keyed.exists() and not _local_branch(world.one, "feature/KEY-9-y"),
             named)
    own = in_flight_answer([world.one], item="-".join(("KEY", "7")), session=a)
    suite.ok("⛔ a keyed item whose claim carries its number alone is still read as the one held",
             "already this session's own claim" in own.text, own.text)

    code, said = world.take(a, "7")
    suite.ok("⛔ naming the held item points at resuming it, and never calls it another session's",
             code == 1 and "already this session's own claim" in said
             and f"To resume item 7, enter its tree {tree}" in said
             and "another session" not in said, said)

    code, said = world.take(b, "8")
    suite.ok("⛔ another session in the same clone takes the other item",
             code == 0 and len(world.left("8")) == 3, said)
    code, said = world.take(b, "7")
    suite.ok("while the held item is still refused to it, as the session's holding it",
             code == 1 and "this session already holds item 8" in said, said)


def _stated_command(verb: str) -> list[str]:
    surface = (HERE.parent / "config" / "schema" / "13-s10-branch-model.md").read_text(
        encoding="utf-8")
    section = surface.partition(f"### {NO_ITEM_CITATION.split('→ ')[1]}\n")[2].partition("\n### ")[0]
    for block in section.split("```bash\n")[1:]:
        words = shlex.split(block.partition("```")[0].replace("\\\n", " "))
        if verb in words:
            return words[words.index(verb):]
    return []


def _hold_no_item(suite: Suite, tmp: str) -> None:
    import holder  # noqa: PLC0415 -- the suite's

    this_module = claim
    world = _Starts(tmp)

    def run(session: str, verb: str, name: str, *extra: str) -> tuple[int, str]:
        filled = {"<code-root>": world.one, "<skills-root>": world.one,
                  "<branch>": f"chore/{name}", "<path>": str(world.trees / name),
                  "<tree-dir>": str(world.trees)}
        words = _stated_command(verb)
        for blank, value in filled.items():
            words = [word.replace(blank, value) for word in words]
        return world.run(session, *words, *extra)

    a = "session-a-1009"
    for name in ("notes", "2026-notes"):
        place, branch = world.trees / name, f"chore/{name}"
        code, said = run(a, "take", name)
        at = holder.record_path(place)
        suite.ok(f"⛔ the rule's command, as written, claims `{branch}` and records the session",
                 code == 0 and said.splitlines()[-1].startswith(STATUS_LINE)
                 and f"claimed `{branch}`" in said and place.is_dir() and at is not None
                 and (holder.read_record(at) or {}).get("session") == a, said)
        code, said = world.run(a, "in-flight")
        suite.ok(f"⛔ the next start names `{branch}` and says no issue is behind it",
                 code == 0 and f"`{branch}`" in said and "has no issue behind it" in said
                 and "unread" not in said and "item 2026" not in said, said)
    code, said = world.take(a, "7")
    suite.ok("⛔ and an issue is taken beside them, the same line said first",
             code == 0 and "has no issue behind it" in said and "claimed `feature/7-x`" in said,
             said)
    code, said = world.run(a, "in-flight")
    suite.ok("⛔ while that issue is still read as held",
             code == 1 and "holds item 7" in said and "`chore/notes`" in said, said)

    code, said = world.run(a, "release", "--repo-root", world.one, "--skills-root", world.one,
                           "--branch", "feature/7-x", "--tree-dir", str(world.trees), "--force")
    suite.ok("the issue beside them is released", code == 0, said)
    held = status_for_item(world.one, "2026")
    suite.ok("⛔ the number in the branch is no claim on an issue of that number",
             held.readings == [], held.report())
    code, said = world.take(a, "2026")
    suite.ok("⛔ so a start on that issue takes it", code == 0
             and "claimed `feature/2026-x`" in said, said)
    code, said = world.run(a, "release", "--repo-root", world.one, "--skills-root", world.one,
                           "--branch", "feature/2026-x", "--tree-dir", str(world.trees), "--force")
    suite.ok("and gives it back", code == 0, said)

    asked: list[str] = []
    stepper = step_back_released

    def noted(item: str, **_named: object) -> str:
        asked.append(item)
        return STATUS_LINE

    setattr(this_module, "step_back_released", noted)
    try:
        for name in ("notes", "2026-notes"):
            code, said = run(a, "release", name)
            ref = git(world.origin, "rev-parse", "--verify", "--quiet",
                      f"{REFS_PREFIX}chore/{name}", check=False).returncode
            suite.ok(f"⛔ the rule's release removes the tree and the branch of `{name}`, here and "
                     "on the remote",
                     code == 0 and ref != 0 and not (world.trees / name).exists()
                     and not _local_branch(world.one, f"chore/{name}"), said)
            suite.ok(f"⛔ and says `chore/{name}` names no item", "names no item" in said, said)
        code, said = run(a, "take", "2026-gone")
        git(world.one, "worktree", "remove", "--force", str(world.trees / "2026-gone"))
        code, said = run(a, "release", "2026-gone", "--force")
        suite.ok("⛔ nor does the release once the worktree is gone",
                 code == 0 and "names no item" in said, said)
    finally:
        setattr(this_module, "step_back_released", stepper)
    suite.ok("⛔ with no issue asked to be moved back", asked == [], repr(asked))

    code, said = run("", "take", "unnamed")
    marked = holder.read_claim(world.trees / "unnamed")
    suite.ok("⛔ a session with no readable identity leaves the claim's record and no holder",
             code == 0 and "none recorded" in said and holder.names_no_item(marked), said)
    code, said = run(a, "take", "both", "--item", "9")
    suite.ok("⛔ the flag beside an issue is refused with nothing cut",
             code == 1 and "--no-item" in said and not (world.trees / "both").exists(), said)
    code, said = world.run(a, "take", "--no-item", "--repo-root", world.one,
                           "--branch", "chore/no-tree")
    suite.ok("⛔ and so is the flag with no path stated",
             code == 1 and "`--tree`" in said and not _local_branch(world.one, "chore/no-tree"),
             said)

    writer = holder.write_claim

    def unwritable(*_args: object, **_named: object) -> Path | None:
        raise PermissionError("the record's directory is read-only")

    setattr(holder, "write_claim", unwritable)
    try:
        code, said = world.take("session-w-1009", "8")
    finally:
        setattr(holder, "write_claim", writer)
    suite.ok("⛔ a claim whose own record could not be written is given back, naming the cause",
             code == 1 and "read-only" in said and world.left("8") == [], said)
    code, said = world.run("session-k-1009", "take", "--repo-root", world.one, "--branch",
                           "feature/prj-12-keyed", "--tree", str(world.trees / "keyed"))
    suite.ok("a branch whose issue cannot be read is claimed", code == 0, said)
    code, said = world.run("session-k-1009", "in-flight")
    suite.ok("⛔ and read as unread, never as having no issue",
             code == 3 and "has no issue behind it" not in said, said)
    code, said = world.run("session-h-1009", "take", "--repo-root", world.one, "--branch",
                           "feature/11-by-hand", "--tree", str(world.trees / "11"))
    suite.ok("⛔ without the flag a number in the branch is still read as the issue",
             code == 0 and (holder.read_claim(world.trees / "11") or {}).get("item") == "11", said)


@contextlib.contextmanager
def _standing_outside(tmp: str) -> Iterator[None]:
    outside = Path(tmp) / "outside"
    outside.mkdir(exist_ok=True)
    before = os.getcwd()
    os.chdir(outside)
    try:
        yield
    finally:
        os.chdir(before)


def _hold_relative_tree(suite: Suite, tmp: str) -> None:
    import holder  # noqa: PLC0415

    this_module = claim
    world = _Starts(tmp)
    world.trees = (Path(world.one) / "trees").resolve()
    a, b, c, d = (f"session-{name}-937" for name in "abcd")

    def derived(session: str, item: str) -> tuple[int, str]:
        return world.run(session, "take", "--repo-root", world.one, "--branch-prefix", "feature",
                         "--item", item, "--title", "x", "--tree-dir", "trees")

    def held_by(item: str) -> object:
        at = holder.record_path(world.tree(item))
        return (holder.read_record(at) or {}).get("session") if at else None

    resolver = tree_at

    def as_handed(_root: str | Path, tree: str | Path) -> str:
        return str(tree)

    setattr(this_module, "tree_at", as_handed)
    try:
        with _standing_outside(tmp):
            code, said = derived(a, "7")
    finally:
        setattr(this_module, "tree_at", resolver)
    suite.ok("with the resolver planted away the holder is not found (so the resolver is what "
             "records it)", code == 1 and "nothing is at trees/7-x" in said, said)
    suite.ok("⛔ and that reads as no claim, with the reason found and nothing left behind",
             "claimed `" not in said and "not a linked tree" not in said
             and world.left("7") == [], f"{world.left('7')} {said}")

    with _standing_outside(tmp):
        code, said = derived(a, "7")
        suite.ok("⛔ from outside the code root a relative --tree-dir is cut under the root, and "
                 "the line names it whole",
                 code == 0 and len(world.left("7")) == 3 and f"tree at {world.tree('7')}." in said,
                 said)
        suite.ok("⛔ and its holder is the session that took it", held_by("7") == a, said)
        answer = holder.guard_answer({
            "session_id": b, "cwd": str(Path.cwd()), "tool_name": "Edit",
            "tool_input": {"file_path": str(world.tree("7") / "README.md")},
        })
        suite.ok("⛔ another session's edit in that tree is refused", _denies(answer), repr(answer))
        try:
            holder.require(world.one, "7", "the ledger", b)
            refused = ""
        except holder.HolderError as stopped:
            refused = str(stopped)
        suite.ok("⛔ and so is its write to the item's stores", holder.short(a) in refused, refused)
        code, said = world.run(a, "in-flight")
        suite.ok("⛔ the taking session reads as holding the item",
                 code == 1 and "holds item 7" in said, said)
        code, said = derived(a, "8")
        suite.ok("⛔ and its second start is declined with nothing left",
                 code == 1 and world.left("8") == [], said)
        code, said = world.run(c, "take", "--repo-root", world.one, "--branch", "feature/9-x",
                               "--tree", str(Path("trees") / "9-x"))
        suite.ok("⛔ a relative --tree is recorded the same way",
                 code == 0 and held_by("9") == c and f"tree at {world.tree('9')}." in said, said)
        code, said = derived("", "11")
        suite.ok("⛔ a session with no readable identity still takes the claim, and is told no "
                 "holder is recorded",
                 code == 0 and "none recorded" in said and holder.SESSION_ENV in said
                 and f"tree at {world.tree('11')}." in said, said)

    before = os.getcwd()
    os.chdir(world.one)
    try:
        code, said = derived(d, "10")
    finally:
        os.chdir(before)
    suite.ok("a claim taken from the code root is recorded, its line in the same form",
             code == 0 and held_by("10") == d and f"tree at {world.tree('10')}." in said, said)


def _denies(answer: Mapping[str, object]) -> bool:
    return '"permissionDecision": "deny"' in json.dumps(answer)


def _hold_unrecorded_holder(suite: Suite, tmp: str) -> None:
    import holder  # noqa: PLC0415

    world = _Starts(tmp)
    a = "session-u-937"
    recorder = holder.record

    def unwritable(_tree: str | Path, _asker: str) -> Path | None:
        raise PermissionError("the record's directory is read-only")

    def unreadable(_tree: str | Path, _asker: str) -> Path | None:
        return None

    def with_record(
        answer: Callable[[str | Path, str], Path | None], item: str
    ) -> tuple[int, str]:
        setattr(holder, "record", answer)
        try:
            return world.take(a, item)
        finally:
            setattr(holder, "record", recorder)

    code, said = with_record(unwritable, "7")
    suite.ok("⛔ a holder that could not be written refuses the claim, naming the cause",
             code == 1 and said.startswith("refused") and "could not be written" in said
             and "read-only" in said and "claimed `" not in said, said)
    suite.ok("⛔ with the ref, the tree and the branch given back, and nothing written on the item",
             world.left("7") == [] and "is given back" in said
             and ASSIGNEE_LINE not in said and STATUS_LINE not in said,
             f"{world.left('7')} {said}")
    code, said = with_record(unreadable, "7")
    suite.ok("⛔ a tree that is there is not called missing, nor said to be no linked tree",
             code == 1 and "metadata directory for it could not be read" in said
             and "nothing is at" not in said and "not a linked tree" not in said, said)
    code, said = world.take(a, "7")
    suite.ok("⛔ and once the cause is gone the same session takes the same item",
             code == 0 and len(world.left("7")) == 3, said)

    a = "session-v-937"
    git(world.origin, "config", "receive.denyDeletes", "true")
    code, said = with_record(unwritable, "8")
    suite.ok("⛔ a ref the host keeps is named as still there, never said to be given back",
             code == 1 and "still there: the ref `feature/8-x` on origin" in said
             and "is given back" not in said and world.left("8") == ["ref"],
             f"{world.left('8')} {said}")
    git(world.origin, "config", "receive.denyDeletes", "false")
    told = re.search(r"clear it with `git -C (\S+) (push origin --delete \S+)`", said)
    if told:
        clone: str = told.group(1)
        clear: str = told.group(2)
        git(clone, *clear.split(), check=False)
    suite.ok("⛔ and the command the refusal names clears it", world.left("8") == [], said)

    def gone_first(_tree: str | Path, _asker: str) -> Path | None:
        git(world.origin, "update-ref", "-d", f"{REFS_PREFIX}feature/9-x")
        raise PermissionError("the record's directory is read-only")

    code, said = with_record(gone_first, "9")
    suite.ok("⛔ a ref already gone when the delete ran is read back, and not said to be there",
             code == 1 and "still there" not in said and "is given back" in said, said)

    lock = Path(world.one) / ".git" / "config.lock"

    def locked() -> None:
        lock.write_text("")

    try:
        take(world.one, "feature/10-x", str(world.tree("10")), item="10", session=a,
             grouping_run="v1", _after_publish=locked)
        said = ""
    except ClaimError as stopped:
        said = str(stopped)
    finally:
        lock.unlink(missing_ok=True)
    suite.ok("⛔ a record beside the branch that could not be written gives the claim back too",
             "the claim could not be recorded" in said and world.left("10") == [],
             f"{world.left('10')} {said}")


def _hold_failed_cut(suite: Suite, tmp: str) -> None:
    world = _Starts(tmp)
    hook = Path(world.one) / ".git" / "hooks" / "post-checkout"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text("#!/bin/sh\nexit 3\n")
    hook.chmod(0o755)
    code, said = world.take("session-w-937", "7")
    suite.ok("⛔ a cut failed by a checkout hook gives back the tree it had made, with the ref and "
             "the branch", code == 1 and "no tree could be cut" in said and world.left("7") == [],
             f"{world.left('7')} {said}")
    hook.unlink()

    git(world.one, "remote", "remove", "origin")
    tree = world.tree("8")
    real_git = git
    won: list[bool] = []

    def beaten(
        root: str | Path, *args: str, check: bool = True, timeout: float | None = None
    ) -> subprocess.CompletedProcess[str]:
        if not won and args[:2] == ("branch", "feature/8-x"):
            won.append(True)
            take(world.one, "feature/8-x", str(tree), session="session-x-937")
            (tree / "work.txt").write_text("not committed\n")
        return real_git(root, *args, check=check, timeout=timeout)

    this_module = claim
    _replace("git", beaten)
    try:
        take(world.one, "feature/8-x", str(tree), session="session-y-937")
        said = ""
    except ClaimError as stopped:
        said = str(stopped)
    finally:
        _replace("git", real_git)
    suite.ok("⛔ a start beaten to the branch leaves the winner's tree, its work and its branch",
             won == [True] and "no tree could be cut" in said
             and (tree / "work.txt").exists() and _local_branch(world.one, "feature/8-x"), said)


def _hold_handed_over(suite: Suite, tmp: str) -> None:
    """A claim given up keeps its ref, branch and tree, and no longer stops its session's start."""
    import holder  # noqa: PLC0415 -- the suite's

    world = _Starts(tmp)
    a, b = "session-a-907", "session-b-907"
    world.take(a, "7")
    world.work("7")

    def tips() -> list[str]:
        ref = f"{REFS_PREFIX}feature/7-x"
        return [git(where, "rev-parse", ref).stdout.strip() for where in (world.origin, world.one)]

    before = tips()
    holder.hand_over(world.one, "7", a)
    suite.ok("⛔ a claim handed over leaves the ref, the branch and the tree, at the same commits",
             world.left("7") == ["ref", "branch", "tree"] and tips() == before,
             repr(world.left("7")))
    code, said = world.run(a, "in-flight")
    suite.ok("and is in flight no longer for the session that gave it up", code == 0, said)
    code, said = world.take(a, "8")
    suite.ok("⛔ which takes another item", code == 0 and len(world.left("8")) == 3, said)
    taken = holder.verdict_for_tree(world.tree("7"), b)
    kinds = [holder.verdict_for_tree(world.tree("8"), one, take_over=False).kind for one in (a, b)]
    suite.ok("⛔ while the next session takes the first over, the second staying where it is",
             taken.kind == holder.TAKEN_OVER and kinds == [holder.HOLDS, holder.OTHER],
             repr((taken, kinds)))


def _hold_ended_items(suite: Suite, tmp: str) -> None:
    this_module = claim
    world = _Starts(tmp)
    a = "session-a-895"

    def released(item: str) -> tuple[int, str]:
        return world.run(a, "release", "--repo-root", world.one, "--branch", f"feature/{item}-x",
                         "--tree", str(world.tree(item)), "--tree-dir", str(world.trees))

    world.take(a, "20")
    gone = released("20")
    code, said = world.take(a, "7")
    suite.ok("⛔ once an item is released the session starts the next",
             gone[0] == 0 and code == 0, gone[1] + said)

    world.work("7")
    code, said = world.take(a, "8")
    suite.ok("an item with work of its own, not landed, still stops the next",
             code == 1 and world.left("8") == [], said)
    suite.ok("⛔ and where no host says whether it merged, the refusal says that went unread",
             "unread: no code host answered" in said, said)
    world.squash("7", moved_on=False)
    code, said = world.take(a, "8")
    suite.ok("⛔ an item squash-merged with its tree still standing does not",
             code == 0 and world.tree("7").is_dir(), said)
    code, said = world.take(a, "7")
    suite.ok("⛔ naming a landed item whose tree stands, beside one in flight, is declined for the "
             "one in flight", code == 1 and "holds item 8" in said, said)
    # With no host, a landing is read by content alone and is lost once the base moves on, so the
    # landed item is released before it does.
    released("7")

    world.work("8")
    world.squash("8", moved_on=True)
    code, said = world.take(a, "9")
    suite.ok("with the base moved on and no host to ask, the landing is unread and the item held "
             "(so the merged commit is what answers next)", code == 1 and "unread:" in said, said)
    asked: list[tuple[str, str]] = []
    reading = merged_with_commit

    def merged(root: str | Path, branch: str, _seconds: float, _remote: str = "origin",
               revision: str = "HEAD") -> tuple[bool | None, str]:
        asked.append((branch, git(root, "rev-parse", revision).stdout.strip()))
        return True, ""

    _replace("merged_with_commit", merged)
    try:
        code, said = world.take(a, "9")
    finally:
        _replace("merged_with_commit", reading)
    tip = git(world.tree("8"), "rev-parse", "HEAD").stdout.strip()
    suite.ok("⛔ a merged pull request carrying the tree's commit ends it",
             code == 0 and asked == [("feature/8-x", tip)], f"{asked} {said}")

    world.work("9")
    world.squash("9", moved_on=True)
    git(world.two, "push", "--quiet", "origin", "--delete", "feature/9-x")
    # Item 8's ref stands and its landing is unread here, so it is released before the next.
    world.run(a, "release", "--repo-root", world.one, "--branch", "feature/8-x", "--tree",
              str(world.tree("8")), "--tree-dir", str(world.trees), "--force")
    code, said = world.take(a, "10")
    suite.ok("⛔ an item whose ref the host deleted on the merge does not stop the next",
             code == 0 and world.tree("9").is_dir(), said)
    released("10")
    # The clone's base brought to the host's, so the next tree differs from it in its work alone.
    git(world.one, "fetch", "--quiet", "origin")
    git(world.one, "merge", "--quiet", "--ff-only", "origin/main")
    world.take(a, "11")
    world.work("11")
    world.squash("11", moved_on=False)
    code, said = world.take(a, "11")
    suite.ok("⛔ the session's own landed claim, its ref standing, is said to be its own and to "
             "need a release", code == 1 and "this session's own" in said and "Release it" in said
             and "taken by another session" not in said, said)
    git(world.two, "push", "--quiet", "origin", "HEAD:refs/heads/feature/11-y")
    code, said = world.run(a, "take", "--repo-root", world.one, "--branch-prefix", "feature",
                           "--item", "11", "--title", "y", "--tree-dir", str(world.trees))
    suite.ok("⛔ but another clone's claim on that item, under another name, is never called its own",
             code == 1 and "this session's own" not in said, said)
    git(world.two, "push", "--quiet", "--force", "origin", "HEAD:refs/heads/feature/11-x")
    suite.ok("⛔ nor is the same name published again from the base",
             not _own_standing_claim(world.one, "origin", "feature/11-x", a))
    git(world.two, "push", "--quiet", "origin", "--delete", "feature/11-y")
    world.work_again("11")

    record_base(world.one, "feature/11-x", "release/gone")

    def unmerged(*_args: object, **_named: object) -> tuple[bool | None, str]:
        return False, ""

    _replace("merged_with_commit", unmerged)
    try:
        code, said = world.run(a, "in-flight")
    finally:
        _replace("merged_with_commit", reading)
    suite.ok("⛔ a base that could not be read is said, though the host answers that nothing merged",
             code == 1 and "unread: the base it was cut from, `release/gone`" in said, said)

    git(world.one, "remote", "set-url", "origin", str(Path(tmp) / "nowhere.git"))
    code, said = world.run(a, "in-flight")
    suite.ok("⛔ with the remote unreadable a held item stays held, and the refusal says so",
             code == 1 and "whether its work landed could not be read" in said, said)


def _hold_grouping_run(suite: Suite, tmp: str) -> None:
    alone = Path(tmp) / "alone"
    alone.mkdir()
    single = _Starts(str(alone))
    code, said = single.take("session-a-895", "7", "--grouping-run", "4")
    suite.ok("⛔ a grouping's run is refused where the project runs no set, nothing left behind",
             code == 1 and "no set is run here" in said and single.left("7") == [], said)

    world = _Starts(tmp, runs_sets=True)
    a, c = "session-a-895", "session-c-895"
    taken = [world.take(a, item, "--grouping-run", "4") for item in ("7", "8", "9")]
    suite.ok("⛔ a grouping's run claims every item of its batch in one session",
             [one[0] for one in taken] == [0, 0, 0]
             and all(len(world.left(item)) == 3 for item in ("7", "8", "9")), repr(taken))
    suite.ok("and each claim carries the run's mark",
             [recorded_run(world.one, f"feature/{item}-x") for item in ("7", "8", "9")]
             == ["4"] * 3)
    suite.ok("the run's own start asks before it chooses, and is let through",
             world.run(a, "in-flight", "--grouping-run", "4")[0] == 0)
    code, said = world.take(a, "10")
    suite.ok("⛔ an item outside the run is declined", code == 1 and world.left("10") == [], said)
    code, said = world.take(a, "10", "--grouping-run", "5")
    suite.ok("⛔ and so is another run's", code == 1 and world.left("10") == [], said)

    world.take(c, "30")
    code, said = world.take(c, "31", "--grouping-run", "4")
    suite.ok("⛔ a run beside an unrelated unfinished item is declined, naming that item",
             code == 1 and "holds item 30" in said and world.left("31") == [], said)
    world.run(c, "release", "--repo-root", world.one, "--branch", "feature/30-x", "--tree",
              str(world.tree("30")), "--tree-dir", str(world.trees))
    world.run(a, "release", "--repo-root", world.one, "--branch", "feature/9-x", "--tree",
              str(world.tree("9")), "--tree-dir", str(world.trees))
    suite.ok("the mark is gone with its branch", recorded_run(world.one, "feature/9-x") is None)


def _hold_unread_flight(suite: Suite, tmp: str) -> None:
    import holder  # noqa: PLC0415 -- the suite's

    world = _Starts(tmp)
    a, b = "session-a-895", "session-b-895"
    code, said = world.take("", "7")
    suite.ok("⛔ with no readable identity the start goes on and says what it holds is unread",
             code == 0 and f"{FLIGHT_LINE} unread" in said and f"{FLIGHT_LINE} none" not in said
             and holder.SESSION_ENV in said, said)
    code, said = world.run("", "in-flight")
    suite.ok("⛔ and the reading asked alone exits 3, never as nothing in flight",
             code == 3 and f"{FLIGHT_LINE} none" not in said, said)

    world.take(a, "8")
    record = holder.record_path(world.tree("8"))
    if record is None:
        suite.ok("the fixture's holder record is where it is read", False)
        return
    record.write_text("{", encoding="utf-8")
    code, said = world.take(a, "9")
    suite.ok("⛔ a damaged record of this session's own item declines, saying it was not read",
             code == 1 and "holds item 8" in said and "could not be read" in said
             and world.left("9") == [], said)
    code, said = world.run(b, "in-flight")
    suite.ok("⛔ for a session it may not belong to, it is unread and names the tree",
             code == 3 and "8-x" in said and f"{FLIGHT_LINE} none" not in said, said)
    code, said = world.take(b, "9")
    suite.ok("⛔ and that session's start goes on, saying so",
             code == 0 and f"{FLIGHT_LINE} unread" in said and "8-x" in said, said)

    plain = Path(tmp) / "plain"
    plain.mkdir()
    suite.ok("a root no repository is at is left out, with nothing said",
             claim_roots(plain, world.one)[1] == "")
    head = Path(world.two) / ".git" / "HEAD"
    head.write_text("garbage\n")
    roots, unread = claim_roots(world.two, world.one)
    suite.ok("⛔ a root git refuses to read is unread, so none is never said beside it",
             world.two in unread
             and in_flight_answer(roots, session="session-z-895", unread=unread).kind
             == HELD_UNREAD, f"{roots} {unread}")


def _hold_in_flight_text(suite: Suite) -> None:
    """The starting role asks before it chooses, and the surface states the rule it cites."""
    plugin = Path(__file__).resolve().parent.parent
    start = plugin / "skills" / "start"

    def asks_first(text: str) -> bool:
        opening, found, _ = text.partition("\n## 2.")
        return bool(found) and "claim.py\" in-flight" in opening

    def stops(text: str) -> bool:
        return "try no other candidate" in " ".join(text.split())

    body = (start / "SKILL.md").read_text(encoding="utf-8")
    suite.ok("a role text asking only after it chose an item is caught",
             not asks_first("# x\n## 2. Which item\npython3 \"claim.py\" in-flight\n"))
    suite.ok("⛔ the starting role asks what is in flight before it chooses an item",
             asks_first(body))
    refused = (start / "references" / "claim-refused.md").read_text(encoding="utf-8")
    flight = (start / "references" / "in-flight.md").read_text(encoding="utf-8")
    suite.ok("a reference naming no such stop is caught", not stops("take the next candidate"))
    suite.ok("⛔ and neither of its references lets the next candidate be tried",
             stops(flight) and stops(refused))
    surface = (plugin / "config" / "schema" / "13-s10-branch-model.md").read_text(encoding="utf-8")
    suite.ok("the surface carries the section every refusal cites",
             f"### {FLIGHT_CITATION.split('→ ')[1]}, and the start it stops" in surface)
    suite.ok("⛔ the starting role says what its reply carries for a claim with no issue",
             "no issue behind it" in " ".join(body.split()))
    release_role = plugin / "skills" / "cut-release"
    cited = "#a-change-with-no-issue-and-the-claim-it-takes"

    def lacking(texts: Mapping[str, str]) -> list[str]:
        return [name for name, text in texts.items() if cited not in text]

    steps = (release_role / "SKILL.md").read_text(encoding="utf-8")

    def step(number: int) -> str:
        return steps.partition(f"\n## {number}. ")[2].partition("\n## ")[0]

    kept_apart = (release_role / "references" / "release-branch.md").read_text(encoding="utf-8")

    def branched(title: str) -> str:
        return kept_apart.partition(f"\n## {title}\n")[2].partition("\n## ")[0]

    places = {
        "the version": step(5), "the next development version": step(9),
        "the announcement": (release_role / "references" / "announce.md").read_text(
            encoding="utf-8"),
        "the default moved past a branched version": branched("Branching a version"),
        "a cut from the version's branch": branched("Cutting from the branch"),
        "fixes brought back": branched("Bringing fixes back")}
    suite.ok("⛔ the release role cites the claim at each place it has a change made",
             lacking(places) == [], repr(lacking(places)))
    suite.ok("and a place that drops the citation is caught",
             all(lacking({**places, name: text.replace(cited, "")}) == [name]
                 for name, text in places.items()))


def _hold_concurrent_takes(suite: Suite) -> None:
    """Issue 772: two takes racing on one item under two names leave exactly one claim standing."""
    print("\ntwo takes racing on one item under two names:")
    pages, balance = "feature/70-a-version-pages", "feature/70-a-version-balance"

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        raced = _race(one, two, tmp, (pages, balance))
        standing = [b for b, _ in refs_for_item(one, "origin", "70")]
        suite.ok("both post-checks reading both refs leave exactly one ref standing",
                 len(standing) == 1, f"{standing} / {raced}")
        suite.ok("and it is the winner both sides compute, the first name",
                 standing == [balance], f"{standing}")
        suite.ok("its session cut its tree, and the loser cut none",
                 (Path(tmp) / "race1").is_dir() and not (Path(tmp) / "race0").exists())
        suite.ok("the loser's refusal names the winner's ref",
                 raced[0].startswith("refused") and balance in raced[0], raced[0])

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        # Plant: the winner rule away and no re-take, which is the post-check the item measured.
        raced = _race(one, two, tmp, (pages, balance), winner_rule=False, retakes=0)
        suite.ok(
            "without the winner rule both give their refs back and the item is left unclaimed "
            "(so the rule is what holds it)",
            refs_for_item(one, "origin", "70") == [] and all(s.startswith("refused") for s in raced),
            f"{raced}",
        )

    # The interleaved order: the earlier session takes the item whole while the later one is
    # reading the tracker, after its first read. The later one's last look sees it.
    early, late = "feature/70-z-earlier", "feature/70-b-later"
    for last_look in (True, False):
        with tempfile.TemporaryDirectory() as tmp:
            stack = tempfile.TemporaryDirectory(dir=tmp)
            _, one, two = _bare_world(stack)

            def first(_landed: bool, one: str = one, tmp: str = tmp) -> None:
                take(one, early, str(Path(tmp) / "early"))

            said = ""
            try:
                said = take(two, late, str(Path(tmp) / "late"), before_publish=first,
                            _last_look=last_look)
            except ClaimError as exc:
                said = str(exc)
            standing = [b for b, _ in refs_for_item(one, "origin", "70")]
            if last_look:
                suite.ok("a sibling that took the item while this start read the tracker is seen "
                         "by the last look, and only its ref stands",
                         standing == [early] and early in said, f"{standing} / {said}")
            else:
                suite.ok("without the last look both refs stand (so the look is what holds it)",
                         len(standing) == 2, f"{standing}")

    # The settle: this session's post-check saw only its own ref, and a sibling whose last look
    # came before this push pushes while it waits. Read again, both see both and one yields.
    sibling_name = "feature/70-a-sibling"
    for settle in (1.0, 0.0):
        with tempfile.TemporaryDirectory() as tmp:
            stack = tempfile.TemporaryDirectory(dir=tmp)
            _, one, two = _bare_world(stack)
            sibling: list[str] = []

            def sibling_pushes(
                two: str = two, tmp: str = tmp, sibling: list[str] = sibling
            ) -> None:
                try:
                    sibling.append(take(two, sibling_name, str(Path(tmp) / "sibling"),
                                        _item_precheck=False))
                except ClaimError as exc:
                    sibling.append(str(exc))

            def waits(_seconds: float, push: Callable[[], None] = sibling_pushes) -> None:
                push()

            said = ""
            try:
                said = take(one, early, str(Path(tmp) / "early"), _settle=settle, _wait=waits)
            except ClaimError as exc:
                said = str(exc)
            if not settle:
                sibling_pushes()
            standing = [b for b, _ in refs_for_item(one, "origin", "70")]
            if settle:
                suite.ok("a sibling pushing while this start settles leaves exactly one ref",
                         len(standing) == 1, f"{standing} / {said} / {sibling}")
            else:
                suite.ok("without the settle the same sibling leaves two (so the settle is what "
                         "holds it)", len(standing) == 2, f"{standing}")

    # A winner that is gone by the time the loser reads again: the loser takes the item again
    # rather than reporting it taken. Plant: the winner's ref deleted once the loser has given its
    # own back, and the re-take removed.
    first_name, second_name = "feature/70-a-first", "feature/70-b-second"
    for retakes in (RETAKE_ATTEMPTS, 0):
        with tempfile.TemporaryDirectory() as tmp:
            stack = tempfile.TemporaryDirectory(dir=tmp)
            _, one, two = _bare_world(stack)
            take(one, first_name, str(Path(tmp) / "first"), _item_postcheck=False)

            def vanishes(one: str = one) -> None:
                git(one, "push", "--quiet", "origin", "--delete", first_name, check=False)

            said = ""
            try:
                said = take(two, second_name, str(Path(tmp) / "second"), _item_precheck=False,
                            _after_give_back=vanishes, _retakes=retakes)
            except ClaimError as exc:
                said = str(exc)
            standing = [b for b, _ in refs_for_item(two, "origin", "70")]
            if retakes:
                suite.ok("a loser whose winner vanished takes the item again and holds it",
                         said.startswith("claimed") and standing == [second_name],
                         f"{standing} / {said}")
            else:
                suite.ok(
                    "without the re-take it refuses, the item is left unclaimed (so the re-take "
                    "is what holds it), and the refusal says no ref claims it rather than naming "
                    "the gone one as the holder",
                    said.startswith("refused") and standing == [] and "claimed by no ref" in said
                    and f"claimed under `{first_name}`" not in said,
                    f"{standing} / {said}",
                )

    # Three racers: a session that beats the one sibling it saw still waits the settle, so a third
    # whose push follows is seen too. Each take's wait pushes the next racer; the innermost reads
    # all three. Plant: the middle racer takes no settle, and two refs stand.
    third, middle, outer = "feature/70-a-third", "feature/70-c-middle", "feature/70-d-outer"
    for middle_settles in (True, False):
        with tempfile.TemporaryDirectory() as tmp:
            stack = tempfile.TemporaryDirectory(dir=tmp)
            _, one, two = _bare_world(stack)
            told: list[str] = []

            def third_pushes(_s: float, two: str = two, tmp: str = tmp,
                             told: list[str] = told) -> None:
                try:
                    told.append(take(two, third, str(Path(tmp) / "third"),
                                     _item_precheck=False, _settle=1.0, _wait=lambda _x: None))
                except ClaimError as exc:
                    told.append(str(exc))

            def middle_pushes(_s: float, two: str = two, tmp: str = tmp, told: list[str] = told,
                              settles: bool = middle_settles,
                              push: Callable[[float], None] = third_pushes) -> None:
                try:
                    told.append(take(two, middle, str(Path(tmp) / "middle"),
                                     _item_precheck=False, _settle=1.0 if settles else 0.0,
                                     _wait=push))
                except ClaimError as exc:
                    told.append(str(exc))
                if not settles:
                    push(0.0)

            try:
                told.append(take(one, outer, str(Path(tmp) / "outer"), _settle=1.0,
                                 _wait=middle_pushes))
            except ClaimError as exc:
                told.append(str(exc))
            standing = [b for b, _ in refs_for_item(one, "origin", "70")]
            if middle_settles:
                suite.ok("three racers that each wait the settle leave exactly one ref, the first "
                         "by name", standing == [third], f"{standing} / {told}")
            else:
                suite.ok("with the middle racer cutting at once two refs stand (so the wait before "
                         "every read is what holds it)", len(standing) == 2, f"{standing}")

    # A give-back the host refuses: the loser says both refs stand rather than that it gave its
    # own back.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        origin, one, two = _bare_world(stack)
        take(one, first_name, str(Path(tmp) / "first"), _item_postcheck=False)
        hook = Path(origin) / "hooks" / "pre-receive"
        hook.parent.mkdir(parents=True, exist_ok=True)
        hook.write_text(
            "#!/bin/sh\nwhile read old new ref; do\n"
            "  [ \"$new\" = 0000000000000000000000000000000000000000 ] && exit 1\n"
            "done\nexit 0\n"
        )
        hook.chmod(0o755)
        said = ""
        try:
            said = take(two, second_name, str(Path(tmp) / "second"), _item_precheck=False)
        except ClaimError as exc:
            said = str(exc)
        standing = [b for b, _ in refs_for_item(two, "origin", "70")]
        suite.ok(
            "a give-back the host refuses is reported as both refs standing, never as given back",
            len(standing) == 2 and "could not give" in said and "given back." not in said,
            f"{standing} / {said}",
        )

    # No remote: the claim is the local branch, which exists only once its tree is cut, so a
    # contending branch is a finished claim and the name order keeps no second one beside it.
    with tempfile.TemporaryDirectory() as tmp:
        solo = Path(tmp) / "solo"
        subprocess.run(["git", "init", "--quiet", "--initial-branch=main", str(solo)], check=True)
        subprocess.run(["git", "-C", str(solo), "-c", "user.name=solo", "-c", "user.email=solo",
                        "commit", "--quiet", "--allow-empty", "-m", "start"], check=True)
        cut_first = "feature/70-b-cut-first"

        def sibling_cuts(solo: Path = solo, tmp: str = tmp) -> None:
            take(str(solo), cut_first, str(Path(tmp) / "b"))

        said = ""
        try:
            said = take(str(solo), "feature/70-a-later", str(Path(tmp) / "a"),
                        _after_publish=sibling_cuts)
        except ClaimError as exc:
            said = str(exc)
        branches = git(solo, "for-each-ref", "--format=%(refname:short)",
                       "refs/heads/feature/").stdout.split()
        suite.ok("with no remote a sibling's finished claim refuses the take whatever the names "
                 "say, and one branch stands",
                 branches == [cut_first] and said.startswith("refused"), f"{branches} / {said}")

    suite.ok("the winner is the first ref by name, whatever order it is handed in",
             claim_winner(["feature/70-b", "feature/70-a"]) == "feature/70-a")

    print("\nthe slug where the item is not written in the repository's language:")
    this_module = claim
    with tempfile.TemporaryDirectory() as tmp:
        alike = Path(tmp) / "alike"
        _status_project(alike, "github-issues.yaml")
        apart = Path(tmp) / "apart"
        _status_project(apart, "github-issues.yaml")
        stated = apart / ".claude" / "mjolnir.yaml"
        text = stated.read_text()
        if "  work_item: en\n  repo: en\n" not in text:
            raise ClaimError("the fixture's example no longer states both languages as `en`")
        stated.write_text(text.replace("  work_item: en\n", "  work_item: ru\n", 1))
        title = "Баланс на странице версии"
        suite.ok("items in the repository's language keep the title for the slug",
                 slug_title(title, alike) == (title, None))

        def cli(argv: list[str]) -> tuple[int, str, str]:
            kept = _load_tracker_port
            setattr(this_module, "_load_tracker_port", _fake_tracker({"read_item": _free_item}))
            out, err = io.StringIO(), io.StringIO()
            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = main(argv)
            finally:
                setattr(this_module, "_load_tracker_port", kept)
            return code, out.getvalue(), err.getvalue()

        named = cli(["name", "--branch-prefix", "feature", "--item", "70", "--title", title,
                     "--skills-root", str(apart)])
        suite.ok(
            "`name` on items in another language gives the number alone, so two sessions "
            "translating the title two ways derive one ref, and says the title was dropped",
            named[0] == 0 and named[1] == "feature/70\n" and SLUG_LINE in named[2],
            repr(named),
        )
        kept_name = cli(["name", "--branch-prefix", "feature", "--item", "70", "--title", title,
                         "--skills-root", str(alike)])
        suite.ok("while in the repository's language the title is slugged as before",
                 kept_name[0] == 0 and kept_name[1] != "feature/70\n" and not kept_name[2],
                 repr(kept_name))
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        waited: list[float] = []
        slept = this_module._sleep
        setattr(this_module, "_sleep", waited.append)
        try:
            took = cli(["take", "--repo-root", one, "--branch-prefix", "feature", "--item", "70",
                        "--title", title, "--tree-dir", str(Path(tmp) / "trees"),
                        "--skills-root", str(apart)])
        finally:
            setattr(this_module, "_sleep", slept)
        suite.ok("the command's take waits the shipped settle once before its post-check reads",
                 waited == [SETTLE_SECONDS] and SETTLE_SECONDS > 0, repr(waited))
        suite.ok(
            "`take` claims under the number alone, cuts the tree at the number, and prints the "
            "`slug:` line naming both languages",
            took[0] == 0 and "claimed `feature/70`" in took[1]
            and (Path(tmp) / "trees" / "70").is_dir()
            and f"{SLUG_LINE} none" in took[1] and "'ru'" in took[1],
            repr(took),
        )


def _status_project(root: Path, example: str, reversal: str | None = None) -> str:
    """A project at `root` stating a shipped example, one reverse edge appended where one is given."""
    text = (
        Path(__file__).resolve().parent.parent / "config" / "examples" / example
    ).read_text()
    if reversal is not None:
        ruled = "reversals:\n"
        if text.count(ruled) != 1:
            raise ClaimError(f"the fixture's example {example} no longer rules a reverse edge")
        text = text.replace(ruled, ruled + f"  - {reversal}\n", 1)
    # The example's tree commands are placeholders no shell can run; a release through the
    # command runs them, so each is answered by one that succeeds and prints nothing.
    text = re.sub(
        r'^(  (?:resource_up|resource_left|resource_remove|teardown): )"<[^"\n]*>"$',
        r'\1"true"', text, flags=re.MULTILINE,
    )
    stated = root / ".claude" / "mjolnir.yaml"
    stated.parent.mkdir(parents=True, exist_ok=True)
    stated.write_text(text)
    return str(root)


def _hold_person_route(suite: Suite) -> None:
    """§ 7's route to the person, read off the item, and the brief the starting role ends on."""
    print("\nan item routed to the person:")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "project"
        _status_project(root, "github-issues.yaml")
        stated = root / ".claude" / "mjolnir.yaml"
        stated.write_text(stated.read_text().replace(
            "carrier_routes: []",
            'carrier_routes:\n  - label: "by-hand"\n    kind: person', 1,
        ))

        def words(*held: str) -> WordsReader:
            return lambda _item: list(held)

        def unread(_item: str) -> list[str]:
            raise ClaimError("the tracker could not be reached")

        mine = route_of("5", skills_root=root, read=words("by-hand", "other"))
        suite.ok("an item carrying the person's label is the person's",
                 mine.person is True and "the person's" in mine.line(), mine.line())
        theirs = route_of("5", skills_root=root, read=words("other"))
        suite.ok("an item carrying no routed label is not",
                 theirs.person is False, theirs.line())
        # ⛔ Unread is neither answer: a reader that read it as *not the person's* would put the
        # claim to a person as an orphan, and one that read it as *the person's* would hand
        # nothing back on a goal that is a session's.
        lost = route_of("5", skills_root=root, read=unread)
        suite.ok("⛔ a route that went unread is neither, and says why",
                 lost.person is None and "could not be reached" in lost.line(), lost.line())

        def slow(_item: str) -> list[str]:
            time.sleep(5)
            return ["by-hand"]

        late = route_of("5", skills_root=root, read=slow, timeout=0.2)
        suite.ok("⛔ a tracker slower than the bound is unread, never waited out",
                 late.person is None and "did not answer" in late.line(), late.line())
        nameless = route_of(None, skills_root=root, read=words("by-hand"))
        suite.ok("⛔ a branch naming no item readably is unread where a person route is stated",
                 nameless.person is None, nameless.line())

        # ⛔ A project stating no route to the person reads nothing off the tracker at all.
        plain = Path(tmp) / "plain"
        _status_project(plain, "github-issues.yaml")
        asked: list[str] = []

        def counted(item: str) -> list[str]:
            asked.append(item)
            return ["by-hand"]

        ordinary = route_of("5", skills_root=plain, read=counted)
        suite.ok("⛔ a project stating no route to the person is answered with no tracker read",
                 ordinary.person is False and not asked, f"{ordinary.line()} asked={asked}")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree = str(Path(tmp) / "trees" / "5-x")
        take(one, "feature/5-x", tree)
        project = Path(tmp) / "project"
        _status_project(project, "github-issues.yaml")
        said = brief(one, "5", "feature/5-x", tree, skills_root=project)
        suite.ok("the brief carries every line § 7 names, the tree and the branch",
                 not brief_misses(said, tree, "feature/5-x"), said)
        # ⛔ The planted violation: a brief with the tree's path taken out reddens the check.
        planted = said.replace(f"`{tree}`", "`the tree`")
        suite.ok("⛔ a brief missing the tree's path is refused by name",
                 "the tree's path" in brief_misses(planted, tree, "feature/5-x"),
                 str(brief_misses(planted, tree, "feature/5-x")))
        suite.ok("the brief names the first push with its remote branch",
                 "push --set-upstream origin feature/5-x" in said, said)
        # ⛔ The reply the starting role composes is held by the same command: one quoting the
        # brief holds, and one that dropped the tree's path is refused by name.
        reply = Path(tmp) / "reply.md"
        reply.write_text(f"Item 5 was claimed.\n\n{said}\n")
        with contextlib.redirect_stdout(io.StringIO()):
            whole = main(["brief", "--repo-root", one, "--item", "5", "--branch", "feature/5-x",
                          "--tree", tree, "--reply", str(reply)])
        reply.write_text(f"Item 5 was claimed.\n\n{planted}\n")
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            cut = main(["brief", "--repo-root", one, "--item", "5", "--branch", "feature/5-x",
                        "--tree", tree, "--reply", str(reply)])
        suite.ok("⛔ a reply missing the tree's path is refused, and one quoting the brief holds",
                 whole == 0 and cut == 1 and "the tree's path" in printed.getvalue(),
                 printed.getvalue())

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        relative = str(Path("trees") / "5-x")
        take(one, "feature/5-x", relative)
        whole_path = str((Path(one) / relative).resolve())
        project = Path(tmp) / "project"
        _status_project(project, "github-issues.yaml")

        def outside(tree: str, *extra: str) -> tuple[int, str]:
            with _standing_outside(tmp), contextlib.redirect_stdout(io.StringIO()) as out:
                code = main(["brief", "--repo-root", one, "--item", "5", "--branch",
                             "feature/5-x", "--tree", tree, "--skills-root", str(project), *extra])
            return int(str(code)), out.getvalue()

        wanted = "none, which is wanted"
        code, said = outside(relative)
        suite.ok("a brief from outside the code root says none where no upstream is set, and names "
                 "the tree whole",
                 code == 0 and wanted in said and f"tree: `{whole_path}`" in said, said)
        reply = Path(tmp) / "reply.md"
        reply.write_text(said)
        code, held = outside(relative, "--reply", str(reply))
        suite.ok("and a reply quoting it holds by the same relative path", code == 0, held)
        git(whole_path, "branch", "--set-upstream-to=origin/main")
        code, said = outside(relative)
        suite.ok("⛔ an upstream that is the base is warned of from outside the code root",
                 code == 0 and wanted not in said
                 and f"clear it with `git -C {whole_path} branch --unset-upstream`" in said, said)
        git(whole_path, "config", "branch.feature/5-x.merge", "refs/heads/never-fetched")
        _, said = outside(relative)
        suite.ok("⛔ an upstream git cannot resolve is unread, naming it, and never none",
                 "upstream: unread: `refs/heads/never-fetched`" in said and wanted not in said,
                 said)
        _, said = outside(str(Path("trees") / "6-x"))
        suite.ok("⛔ a tree that is not there leaves the upstream unread, and never none",
                 "upstream: unread:" in said and wanted not in said, said)


def _hold_identifier(suite: Suite) -> None:
    """One item, one name: every command derives from what the tracker's `item_number` answers."""
    import config  # noqa: PLC0415 -- see `_load_tracker_port`

    this_module = claim
    # A tracker whose identifier is a key, as § 3 states one may be: the number alone is
    # qualified, the key is kept, and anything else is refused. ⛔ Composed, never a literal key.
    project = "PRJ"

    def numbers(item: object) -> str:
        text = str(item).strip()
        if text.isdecimal() and not text.startswith("0"):
            return f"{project}-{text}"
        if re.fullmatch(rf"{project}-[1-9]\d*", text):
            return text
        raise config.ConfigError("tracker.operations.item_number", f"was handed {item!r}")

    def reads(number: str) -> dict[str, object]:
        # The example's first status, so the tracker reading holds nothing and the ref decides.
        return {"number": number, "status": "Todo", "assignees": []}

    keyed: dict[str, object] = {"item_number": numbers, "read_item": reads}
    unnumbered: dict[str, object] = {"read_item": reads}

    def ran(tracker: dict[str, object], argv: list[str]) -> tuple[int, str, str]:
        kept = _load_tracker_port
        setattr(this_module, "_load_tracker_port", _fake_tracker(tracker))
        out, err = io.StringIO(), io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = main(argv)
        finally:
            setattr(this_module, "_load_tracker_port", kept)
        return code, out.getvalue(), err.getvalue()

    with tempfile.TemporaryDirectory() as world:
        class _Stack:
            name = world

        _origin, one, two = _bare_world(_Stack())
        _status_project(Path(one), "github-projects.yaml")
        _status_project(Path(two), "github-projects.yaml")

        def named(tracker: dict[str, object], item: str) -> tuple[int, str, str]:
            return ran(tracker, ["name", "--branch-prefix", "feature", "--item", item,
                                 "--title", "x", "--skills-root", one])

        bare, keyed_name = named(keyed, "7"), named(keyed, f"{project}-7")
        suite.ok("⛔ a number and its key name one branch, the tracker's own identifier",
                 bare[0] == 0 and bare[1] == keyed_name[1] == f"feature/{project}-7-x\n",
                 repr((bare, keyed_name)))
        refused = named(keyed, "07")
        suite.ok("⛔ an item the tracker does not read is refused, naming what it said",
                 refused[0] == 1 and "does not read '07' as an item" in refused[2]
                 and not refused[1], repr(refused))
        plain = named(unnumbered, "7")
        suite.ok("and a tracker with no `item_number` leaves the item as given",
                 plain[0] == 0 and plain[1] == "feature/7-x\n", repr(plain))

        take = ["take", "--branch-prefix", "feature", "--title", "x"]
        first = ran(keyed, [*take, "--item", "7", "--repo-root", one,
                            "--tree-dir", str(Path(world) / "trees-one"), "--skills-root", one])
        second = ran(keyed, [*take, "--item", f"{project}-7", "--repo-root", two,
                             "--tree-dir", str(Path(world) / "trees-two"), "--skills-root", two])
        suite.ok("⛔ a claim taken by number refuses a second taken by key, the race this closes",
                 first[0] == 0 and f"claimed `feature/{project}-7-x`" in first[1]
                 and second[0] == 1, repr((first, second)))
        asked = ran(keyed, ["status", "--repo-root", two, "--item", "7",
                            "--tree-dir", str(Path(world) / "trees-two"), "--skills-root", two])
        suite.ok("and `status` asked by number reads that claim as taken",
                 asked[0] == 0 and f"feature/{project}-7-x" in asked[1]
                 and "free" not in asked[1].split("\n", 1)[0], repr(asked))

        # ⛔ A claim published by number before the tracker's identifier named branches: a
        # tracker with no `item_number` takes it under the bare name, and a start that resolves
        # the item to its key still finds it.
        earlier = ran(unnumbered, [*take, "--item", "9", "--repo-root", one,
                                   "--tree-dir", str(Path(world) / "trees-one"),
                                   "--skills-root", one])
        later = ran(keyed, [*take, "--item", "9", "--repo-root", two,
                            "--tree-dir", str(Path(world) / "trees-two"), "--skills-root", two])
        suite.ok("⛔ a claim named by the bare number refuses a later start resolved to the key",
                 earlier[0] == 0 and "claimed `feature/9-x`" in earlier[1] and later[0] == 1
                 and "feature/9-x" in later[2], repr((earlier, later)))
        suite.ok("and a key matches only a leaf led by its own number",
                 ref_is_for_item("feature/9-x", f"{project}-9")
                 and not ref_is_for_item("feature/19-x", f"{project}-9")
                 and not ref_is_for_item("feature/9-x", f"{project}-19")
                 and not ref_is_for_item(f"feature/{project}-9-x", "9"), "")


def _planted_slug(_url: str) -> str | None:
    return "owner/repo"


def _planted_record(_root: str | Path, _remote: str, _branch: str) -> Holder:
    return Holder(since="2026-12-01T00:00:00Z")


def _hold_status(suite: Suite) -> None:
    """The item's status beside the claim: advanced where it is taken, stepped back only as ruled."""
    import _ports as port  # noqa: PLC0415 -- see `_load_tracker_port`

    this_module = claim
    held: dict[str, object] = {}
    moved: list[tuple[str, object]] = []

    def reads(number: str) -> dict[str, object]:
        return {"number": number, "status": held.get(str(number)), "assignees": []}

    def moves(number: str, status: object = None) -> dict[str, object]:
        moved.append((str(number), status))
        held[str(number)] = status
        return {"number": number, "status": status}

    def refuses(number: str, status: object = None) -> dict[str, object]:
        raise port.HostUnavailable(f"the host turned away moving {number}")

    def explodes(number: str, status: object = None) -> dict[str, object]:
        raise RuntimeError("an adapter fault")

    def assigns(number: str, who: str = AUTHENTICATED) -> dict[str, object]:
        return {"number": number, "assignees": [who]}

    def under(tracker: dict[str, object], call: Callable[[], object]) -> object:
        kept = _load_tracker_port
        setattr(this_module, "_load_tracker_port", _fake_tracker(tracker))
        try:
            return call()
        finally:
            setattr(this_module, "_load_tracker_port", kept)

    def advanced(root: str, tracker: dict[str, object], stands_in: object) -> str:
        moved.clear()
        held["12"] = stands_in
        return str(under(tracker, functools.partial(advance_claimed, "12", skills_root=root)))

    def stepped(root: str, tracker: dict[str, object], stands_in: object) -> str:
        moved.clear()
        held["12"] = stands_in
        return str(under(tracker, functools.partial(step_back_released, "12", skills_root=root)))

    def ran(tracker: dict[str, object], argv: list[str]) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = under(tracker, functools.partial(main, argv))
        return int(str(code)), out.getvalue(), err.getvalue()

    whole: dict[str, object] = {"read_item": reads, "set_state": moves}
    edge = "{ trigger: claim_released, to_role: initial, writer: procedure }"
    with tempfile.TemporaryDirectory() as tmp:
        board = _status_project(Path(tmp) / "board", "github-projects.yaml")
        ruled = _status_project(Path(tmp) / "ruled", "github-projects.yaml", edge)
        handed = _status_project(
            Path(tmp) / "handed", "github-projects.yaml",
            "{ trigger: claim_released, to_role: initial, writer: orderer }",
        )
        two_state = _status_project(Path(tmp) / "plain", "github-issues.yaml")
        never = _status_project(Path(tmp) / "never", "jira.yaml")

        said = advanced(board, whole, "Todo")
        suite.ok("⛔ a taken claim advances the item to the status mapped to `in_flight`",
                 moved == [("12", "In Progress")], repr(moved) + " " + said)
        suite.ok("and the line says which status the item is in",
                 said.startswith(STATUS_LINE) and "advanced to" in said and "`in_flight`" in said
                 and "`In Progress`" in said, said)

        # ⛔ The planted violation § 32 names: an item already past `in_flight` -- a second change
        # under an item whose first one landed. Writing `in_flight` over it is a step backwards.
        said = advanced(board, whole, "Merged")
        suite.ok("⛔ an item past `in_flight` is not written back to it by a claim",
                 not moved and "not moved" in said and "`code_landed`" in said
                 and "step backwards" in said and "claim stands" in said, repr(moved) + " " + said)
        said = advanced(board, whole, "In Progress")
        suite.ok("an item already in `in_flight` is left there, and the line names the status",
                 not moved and "already stands" in said and "`In Progress`" in said, said)
        said = advanced(board, {"set_state": moves}, "Todo")
        suite.ok("⛔ an item whose status cannot be read is not advanced",
                 not moved and "could not be read" in said and "read_item" in said, said)
        said = advanced(board, whole, "a column nothing maps")
        suite.ok("⛔ nor is one answering a status word no status here maps",
                 not moved and "could not be read" in said and "no status here maps" in said, said)

        # § 4.2's workflow per item type, on the shipped example stating one for a Task: its
        # in-flight status is the person's, so the claim puts the move to them.
        kinds: dict[str, str] = {"12": "Task"}

        def typed_reads(number: str) -> dict[str, object]:
            return {**reads(number), **({"type": kinds[number]} if number in kinds else {})}

        typed: dict[str, object] = {"read_item": typed_reads, "set_state": moves}
        said = advanced(never, typed, "<not started>")
        suite.ok("⛔ a type whose in-flight status the person writes is put to them, not moved",
                 not moved and f"not moved: {ASK_PERSON}" in said and "`orderer`" in said
                 and "--approval" in said, repr(moved) + " " + said)
        kinds.clear()
        said = advanced(never, typed, "<not started>")
        suite.ok("⛔ and under a workflow per type an item whose type is unread is not moved",
                 not moved and "could not be read" in said, said)

        said = advanced(two_state, whole, "open")
        suite.ok("⛔ a project mapping no `in_flight` role moves nothing and says so",
                 not moved and "not moved" in said and "No status here maps the `in_flight`" in said
                 and "claim stands" in said and "in the `initial` status (`open`)" in said, said)

        # A Bug, which this example's workflow per type leaves on `statuses`.
        kinds["12"] = "Bug"
        said = advanced(never, typed, "<not started>")
        suite.ok("⛔ a status the procedure may not write is reported for its writer, never written",
                 not moved and "not moved" in said and "writer: never" in said
                 and "claim stands" in said and ASK_PERSON not in said,
                 said)

        said = advanced(board, {"read_item": reads}, "Todo")
        suite.ok("⛔ `set_state` unavailable is reported as not moved, naming the operation's fallback",
                 "not moved" in said and "the move is reported for whoever does make it" in said
                 and "claim stands" in said, said)

        said = advanced(board, {"read_item": reads, "set_state": refuses}, "Todo")
        suite.ok("⛔ a move the host turns away is reported with the host's words",
                 "not moved" in said and "turned away" in said and "claim stands" in said, said)

        said = advanced(board, {"read_item": reads, "set_state": explodes}, "Todo")
        suite.ok("and a move that raises is reported, never raised past the claim",
                 "not moved" in said and "an adapter fault" in said, said)

        said = stepped(ruled, whole, "In Progress")
        suite.ok("⛔ a ruled `claim_released` edge steps the item back to the role it names",
                 moved == [("12", "Todo")] and "stepped back to" in said and "`Todo`" in said,
                 repr(moved) + " " + said)

        # ⛔ The planted violations: an item somebody moved while it was claimed. The edge is ruled,
        # and the item is not where a claim puts one, so the release overwrites nothing.
        for stands_in, role in (("Done", "terminal"), ("Merged", "code_landed"), ("Todo", "initial")):
            said = stepped(ruled, whole, stands_in)
            suite.ok(f"⛔ an item standing in `{role}` at release is not stepped anywhere",
                     not moved and "not moved" in said and f"`{role}`" in said
                     and "no step back is asked for" in said, repr(moved) + " " + said)
        said = stepped(ruled, {"set_state": moves}, "In Progress")
        suite.ok("⛔ an item whose status cannot be read at release is not stepped back",
                 not moved and "could not be read" in said, said)

        said = stepped(board, whole, "In Progress")
        suite.ok("⛔ a project ruling no such edge has the ask refused and moves nothing",
                 not moved and "not moved" in said and "claim_released" in said
                 and "reversals" in said, said)

        said = stepped(handed, whole, "In Progress")
        suite.ok("⛔ an edge another writer holds is reported for that writer, never written",
                 not moved and "not moved" in said and "orderer" in said, said)

        held["12"] = "In Progress"
        for landed, keep, wants, label in (
            (True, False, "landed", "a landed claim asks for no step back"),
            (None, False, "went unread", "an unread landing asks for no step back"),
            (False, True, "still stands", "a kept ref asks for no step back"),
        ):
            moved.clear()
            said = str(under(
                whole,
                functools.partial(
                    released_status_line, "feature/12-x", landed, keep_ref=keep,
                    skills_root=ruled,
                ),
            ))
            suite.ok(f"⛔ {label}", not moved and "not moved" in said and wants in said, said)
        said = str(under(
            whole,
            functools.partial(
                released_status_line, "no-item-here", False, keep_ref=False, skills_root=ruled
            ),
        ))
        suite.ok("and a branch naming no item has nothing to step back",
                 not moved and "names no item" in said, said)

    # ⛔ Through the command, against a host: the claim, the refusal and the release.
    with tempfile.TemporaryDirectory() as world:
        class _Stack:
            name = world

        origin, one, two = _bare_world(_Stack())
        _status_project(Path(one), "github-projects.yaml", edge)
        _status_project(Path(two), "github-projects.yaml", edge)
        trees = str(Path(world) / "trees")
        tracker: dict[str, object] = {**whole, "assign": assigns}
        take = ["take", "--branch-prefix", "feature", "--item", "12", "--title", "x"]
        release = ["release", "--repo-root", one, "--branch", "feature/12-x",
                   "--tree-dir", trees, "--skills-root", one]

        moved.clear()
        held["12"] = "Todo"
        code, out, err = ran(tracker, [*take, "--repo-root", one, "--tree-dir", trees,
                                       "--skills-root", one])
        suite.ok("⛔ the command that takes the claim advances the item in the same run",
                 code == 0 and moved == [("12", "In Progress")] and "claimed `feature/12-x`" in out
                 and f"{STATUS_LINE} item 12 advanced to" in out, out + err)
        lines = [line.split(":", 1)[0] for line in out.strip().splitlines()]
        suite.ok("and the status line follows the assignee line",
                 lines[-2:] == ["assignee", "status"], repr(lines))

        moved.clear()
        code, out, err = ran(tracker, [*take, "--repo-root", two,
                                       "--tree-dir", str(Path(world) / "other"),
                                       "--skills-root", two])
        suite.ok("⛔ a refused claim moves nothing",
                 code == 1 and not moved and STATUS_LINE not in out, out + err)

        # The planted violation: a claim given back after the ref was created -- the tree's place
        # is taken, so the cut fails and `take` releases what it published.
        blocked = Path(world) / "blocked" / "13-y"
        blocked.mkdir(parents=True)
        (blocked / "in-the-way").write_text("x\n")
        moved.clear()
        held["13"] = "Todo"
        code, out, err = ran(tracker, ["take", "--branch-prefix", "feature", "--item", "13",
                                       "--title", "y", "--repo-root", one,
                                       "--tree-dir", str(Path(world) / "blocked"),
                                       "--skills-root", one])
        gone = git(origin, "rev-parse", "--verify", "--quiet",
                   f"{REFS_PREFIX}feature/13-y", check=False).stdout.strip()
        suite.ok("⛔ a claim given back moves nothing",
                 code == 1 and not moved and not gone and held["13"] == "Todo"
                 and STATUS_LINE not in out, out + err)

        import holder  # noqa: PLC0415 -- the suite's

        holder.record(Path(trees) / "12-x", "session-a")
        stood = [one.state for one in holder.standing("session-a", [one])]
        moved.clear()
        code, out, err = ran(tracker, release)
        suite.ok("⛔ an unlanded release leaves its session standing on nothing",
                 stood == [holder.HELD] and holder.standing("session-a", [one]) == [], repr(stood))
        suite.ok("⛔ releasing an unlanded claim steps the item back where the project rules it",
                 code == 0 and moved == [("12", "Todo")] and "released `feature/12-x`" in out
                 and f"{STATUS_LINE} item 12 stepped back to" in out, out + err)

        # What the release leaves the session standing on, by what became of the work.
        ran(tracker, [*take, "--repo-root", one, "--tree-dir", trees, "--skills-root", one])
        holder.record(Path(trees) / "12-x", "session-a")
        code, out, err = ran(tracker, [*release, "--keep-ref"])
        suite.ok("⛔ an unlanded release that keeps its ref leaves its session on nothing too",
                 code == 0 and holder.standing("session-a", [one]) == [], out + err)
        git(one, "push", "-q", "origin", "--delete", "feature/12-x")
        git(one, "fetch", "-q", "--prune", "origin")
        moved.clear()
        held["12"] = "Todo"
        code, out, err = ran(tracker, [*take, "--repo-root", one, "--tree-dir", trees,
                                       "--skills-root", one])
        suite.ok("and once that ref is gone the item is taken again", code == 0, out + err)
        worked = Path(trees) / "12-x"
        holder.record(worked, "session-a")
        (worked / "work.txt").write_text("done\n")
        for key, value in (("user.email", "one"), ("user.name", "One")):
            git(str(worked), "config", key, value)
        git(str(worked), "add", "work.txt")
        git(str(worked), "commit", "-q", "-m", "the work")
        git(str(worked), "push", "-q", "origin", "HEAD:refs/heads/feature/12-x")
        # Squashed by the other clone: a branch at the base's own tip reads as a fresh claim.
        git(two, "fetch", "-q", "origin", "feature/12-x")
        git(two, "merge", "--squash", "FETCH_HEAD", check=False)
        for key, value in (("user.email", "two"), ("user.name", "Two")):
            git(two, "config", key, value)
        git(two, "commit", "-q", "-m", "squashed")
        git(two, "push", "-q", "origin", "HEAD:refs/heads/main")
        # The host's record of the merge, read through a planted client, while the base in this
        # clone does not carry the work and the releasing session's own lease is fresh.
        client = Path(world) / "client"
        client.mkdir()
        request: dict[str, object] = {"number": 9, "state": "MERGED",
                                      "mergedAt": "2026-12-02T00:00:00Z"}
        requests: list[object] = [request]
        merged_request = json.dumps(requests)
        (client / "gh").write_text(f"#!/bin/sh\ncat <<'E'\n{merged_request}\nE\n")
        (client / "gh").chmod(0o755)
        this_module = claim
        slug_of: object = getattr(this_module, "host_slug")
        record_of: object = getattr(this_module, "host_record")
        path_before = os.environ.get("PATH", "")
        _replace("host_slug", _planted_slug)
        setattr(this_module, "host_record", _planted_record)
        os.environ["PATH"] = f"{client}{os.pathsep}{path_before}"
        try:
            occupied = status(one, "feature/12-x", tree_dir=trees).liveness
            read_landed = landed_before_release(one, "feature/12-x", tree_dir=trees)
        finally:
            os.environ["PATH"] = path_before
            _replace("host_slug", slug_of)
            setattr(this_module, "host_record", record_of)
        suite.ok("⛔ a session releasing its own landed claim reads the landing past its own lease",
                 read_landed is True and occupied is not None and occupied.live
                 and not occupied.landed, f"{read_landed!r} {occupied!r}")
        git(one, "fetch", "-q", "origin")
        git(one, "merge", "-q", "--ff-only", "origin/main")
        code, out, err = ran(tracker, release)
        kept_at = [(one_stood.item, one_stood.state)
                   for one_stood in holder.standing("session-a", [one])]
        suite.ok("⛔ a landed release leaves its session standing on the landed item",
                 code == 0 and kept_at == [("12", holder.LANDED)], repr(kept_at) + out + err)
        held["12"] = "Todo"

        # ⛔ A release that stops after the ref went has given the claim up, and its re-run reads
        # no claim to call unlanded: the step back is asked for on the stopped run, once. The tree
        # is locked, which is what git refuses a removal over.
        ran(tracker, [*take, "--repo-root", one, "--tree-dir", trees, "--skills-root", one])
        git(one, "worktree", "lock", str(Path(trees) / "12-x"))
        moved.clear()
        code, out, err = ran(tracker, release)
        ref_left = git(origin, "rev-parse", "--verify", "--quiet",
                       f"{REFS_PREFIX}feature/12-x", check=False).stdout.strip()
        suite.ok("⛔ a release that stops after the ref went still asks for the step back",
                 code == 1 and not ref_left and moved == [("12", "Todo")]
                 and NOT_RELEASED_WHOLE in err and f"{STATUS_LINE} item 12 stepped back to" in err,
                 out + err)
        git(one, "worktree", "unlock", str(Path(trees) / "12-x"))
        moved.clear()
        code, out, err = ran(tracker, release)
        suite.ok("and its re-run finishes the release and asks for nothing a second time",
                 code == 0 and not moved and "went unread" in out, out + err)

        # ⛔ A refusal left the claim whole, so it asks for nothing: the release is made from a
        # clone that does not hold the claim, which § 10 refuses without the override.
        ran(tracker, [*take, "--repo-root", one, "--tree-dir", trees, "--skills-root", one])
        moved.clear()
        code, out, err = ran(tracker, ["release", "--repo-root", two, "--branch", "feature/12-x",
                                       "--tree-dir", str(Path(world) / "other"),
                                       "--skills-root", two])
        suite.ok("⛔ a refused release moves nothing",
                 code == 1 and not moved and STATUS_LINE not in out + err
                 and held["12"] == "In Progress", out + err)

        # The same release in a project ruling no edge: the item stays, and the line says so.
        _status_project(Path(one), "github-projects.yaml")
        moved.clear()
        code, out, err = ran(tracker, release)
        suite.ok("⛔ and an unlanded release moves nothing where the project rules no edge",
                 code == 0 and not moved and "not moved" in out and "claim_released" in out
                 and held["12"] == "In Progress", out + err)


def self_test() -> int:
    # ⛔ The suite's takes carry no session unless a check names one: a run from inside a session
    # would otherwise record that session as every scratch tree's holder, and the lease arm would
    # read checks about other arms as live (§ 10 → The session holding a claim).
    import holder  # noqa: PLC0415 -- the suite's

    inherited = os.environ.pop(holder.SESSION_ENV, None)

    def at_once(_seconds: float) -> None:
        return None

    slept = claim._sleep
    setattr(claim, "_sleep", at_once)
    try:
        return _self_test()
    finally:
        setattr(claim, "_sleep", slept)
        if inherited is not None:
            os.environ[holder.SESSION_ENV] = inherited


def _refusal_texts() -> list[str]:
    import ast  # noqa: PLC0415 -- the suite's

    tree = ast.parse(Path(claim.__file__).read_text(encoding="utf-8"))
    bodies = [one for one in ast.walk(tree)
              if isinstance(one, ast.FunctionDef) and one.name in ("take", "gate")]
    known = {"TAKEN": TAKEN, "HELD": HELD, "CUT": CUT, "NAMED": NAMED, "EARLIER": EARLIER,
             "OVER_CEILING": OVER_CEILING, "UNDER_WAY": UNDER_WAY}
    found: list[str] = []
    for one in (each for body in bodies for each in ast.walk(body)):
        if not (isinstance(one, ast.Raise) and isinstance(one.exc, ast.Call)):
            continue
        said = ""
        for part in ast.walk(one.exc):
            if isinstance(part, ast.Constant) and isinstance(part.value, str):
                said += part.value
            elif isinstance(part, ast.Name) and part.id in known:
                said += f" {known[part.id]} "
        found.append(said)
    return found


def _self_test() -> int:
    suite = Suite()
    import run_log  # noqa: PLC0415 -- the reader every refusal's reason goes through

    raised_here = _refusal_texts()
    unnamed = [one[:80] for one in raised_here if run_log._reason(one) == run_log.UNNAMED
               or run_log._reason(one).startswith("§")]
    suite.ok("every refusal of a take names the rule it is made by, for the run log",
             len(raised_here) > 10 and any(UNDER_WAY in one for one in raised_here)
             and unnamed == [], repr(unnamed))
    suite.ok("and one that cites nothing is what this would redden on",
             run_log._reason("refused: the claim is taken") == run_log.UNNAMED)
    print("Each check is shown a violation it must redden on, then the rule is held.\n")

    # ---- Phase one: the plants. Nothing is believed until it has been shown it can fail. ----
    print("planted violations:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        take(one, "feature/x", str(Path(tmp) / "t1"))
        # Plant, arm 1: the created-ref check removed, lease left in place. Both sessions push
        # the same integration tip, so the second push is `Everything up-to-date` -- exit 0, no
        # update attempted, the lease never consulted. Two sessions, one item, and a green push.
        raced = True
        try:
            take(two, "feature/x", str(Path(tmp) / "t2"), _require_created=False)
        except ClaimError:
            raced = False
        suite.ok(
            "with the lease alone the second session is NOT refused (so arm 1 is what holds it)",
            raced,
            "the second push was refused by something else, so arm 1's attribution is wrong",
        )

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _ = _bare_world(stack)
        for key, value in (("user.email", "one"), ("user.name", "One")):
            git(one, "config", key, value)
        for name in ("edited", "deleted", "moved"):
            (Path(one) / name).write_text(f"{name}, long enough to be read as a rename\n" * 5)
        git(one, "add", "edited", "deleted", "moved")
        git(one, "commit", "--quiet", "-m", "base")
        git(one, "push", "--quiet", "origin", "HEAD:refs/heads/main")
        git(one, "fetch", "--quiet", "origin")
        git(one, "checkout", "--quiet", "--no-track", "-b", "feature/9-x")
        suite.ok("a tree that changed nothing lists no path, and says so as an answer",
                 change_in(one, "origin") == ("feature/9-x", "main", [], None),
                 repr(change_in(one, "origin")))
        (Path(one) / "committed").write_text("committed\n")
        git(one, "add", "committed")
        git(one, "commit", "--quiet", "-m", "one path")
        (Path(one) / "staged").write_text("staged\n")
        git(one, "add", "staged")
        git(one, "mv", "moved", "moved-to")
        (Path(one) / "edited").write_text("edited\n")
        (Path(one) / "deleted").unlink()
        (Path(one) / "untracked").write_text("untracked\n")
        read_whole = change_in(one, "origin")
        suite.ok("a committed, a staged, an edited, an untracked, a deleted and a renamed path are "
                 "all in the change, the renamed one under both names",
                 read_whole == ("feature/9-x", "main", ["committed", "deleted", "edited", "moved",
                                                   "moved-to", "staged", "untracked"], None),
                 repr(read_whole))
        git(one, "checkout", "--quiet", "--detach")
        named_onto = change_in(one, "origin", onto="feature/9-x")
        suite.ok("a tree on no branch reads the same change under the branch it is told",
                 change_in(one, "origin")[3] is not None and named_onto == read_whole,
                 repr(named_onto))
        git(one, "checkout", "--quiet", "feature/9-x")
        git(one, "update-ref", "-d", "refs/remotes/origin/main")
        never_fetched = change_in(one, "origin")
        suite.ok("a base that was never fetched answers why not, and never an empty change",
                 never_fetched[2] == [] and never_fetched[3] is not None, repr(never_fetched))

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        origin, one, two = _bare_world(stack)
        take(one, "feature/w", str(Path(tmp) / "t1"))
        # Plant, arm 2: the window where the ref appears after the advertisement and before the
        # write. True simultaneity is not reproducible here, so the arm is exercised directly --
        # an update to a ref the lease was told must not exist. This is the shape a live probe
        # against the host measured, and on its own it says nothing about arm 1.
        # A sha the ref does not already point at, so the push is a real update and git does not
        # short-circuit into arm 1 -- which is the mistake that made the first live probe of this
        # mechanism read as conclusive.
        for key, value in (("user.email", "two"), ("user.name", "Two")):
            git(two, "config", key, value)
        (Path(two) / "other.txt").write_text("other\n")
        git(two, "add", "other.txt")
        git(two, "commit", "--quiet", "-m", "other")
        moved = git(two, "rev-parse", "HEAD").stdout.strip()
        with_lease = git(
            two,
            "push",
            "--porcelain",
            "origin",
            f"{moved}:{REFS_PREFIX}feature/w",
            LEASE.format(ref=REFS_PREFIX + "feature/w"),
            check=False,
        )
        suite.ok(
            "an update to a ref the lease says must not exist is refused (arm 2)",
            with_lease.returncode != 0,
            with_lease.stdout + with_lease.stderr,
        )
        # And the same push without the lease succeeds, so the refusal above is the lease's.
        without_lease = git(
            two, "push", "--porcelain", "origin", f"{moved}:{REFS_PREFIX}feature/w", check=False
        )
        suite.ok(
            "and succeeds without it (so arm 2's refusal is the lease's own)",
            without_lease.returncode == 0,
            without_lease.stdout + without_lease.stderr,
        )

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _ = _bare_world(stack)
        # Plant: the rollback removed, with a tree path that cannot be created. The ref is then
        # claimed by a start that failed -- the residue § 10 forbids.
        blocked = Path(tmp) / "occupied"
        blocked.write_text("not a directory\n")
        try:
            take(one, "feature/y", str(blocked), _release_on_tree_failure=False)
        except ClaimError:
            pass
        suite.ok(
            "without the rollback a failed cut leaves the ref behind (so the release is what holds it)",
            remote_ref_sha(one, "origin", "feature/y") is not None,
        )
        # The second half of the same rollback, planted away by the same flag and asserted
        # separately because it is a second residue with a second consequence. `worktree add -b`
        # creates the branch and *then* fails on the path, so the loser keeps a local branch
        # pointing at the base -- and a pre-filter matching the item's number against the ref
        # tail reads that as the item being held.
        suite.ok(
            "without the rollback it leaves the local branch behind too",
            _local_branch(one, "feature/y"),
        )

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        take(one, "feature/win", str(Path(tmp) / "t1"))
        # Plant: the window arm's bound set to zero, which is the carrier as it stood when the
        # defect was measured. Read from the *other* clone, so no tree answers and the ref carries
        # no commits -- a live sibling 36 seconds into its own start, seen from outside.
        #
        # ⛔ This reaches the arm rather than asserting about it: with the bound at zero the same
        # reading that is `provisional` below comes back `orphaned-candidate`, whose remedy is to
        # ask a person about a session that is working.
        sha = remote_ref_sha(two, "origin", "feature/win") or ""
        born = "2026-11-05T20:37:54Z"
        asked = _instant(born) + timedelta(seconds=36)
        unwindowed = read_liveness(two, "origin", "feature/win", "main", sha, born, asked, window=0)
        suite.ok(
            "with the window's bound at zero a 36-second-old sibling claim reads orphaned",
            not unwindowed.provisional and not unwindowed.live and not unwindowed.landed,
            unwindowed.reason,
        )
        windowed = read_liveness(two, "origin", "feature/win", "main", sha, born, asked)
        suite.ok(
            "and the bound is what changes it, the same reading being provisional with it in place",
            windowed.provisional,
            windowed.reason,
        )

    # ---- Phase two: the rule. ----
    print("\nthe claim:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        t1 = str(Path(tmp) / "t1")

        first = take(one, "feature/x", t1)
        suite.ok("the first session claims the item", "claimed" in first, first)
        suite.ok("the claim is published, not merely local", remote_ref_sha(one, "origin", "feature/x") is not None)
        suite.ok("and the tree is cut", Path(t1).is_dir())

        refusal = ""
        refused = False
        try:
            take(two, "feature/x", str(Path(tmp) / "t2"))
        except ClaimError as exc:
            refused, refusal = True, str(exc)
        suite.ok("a second session starting the same item is refused", refused)
        suite.ok("the refusal says the claim is taken", "taken" in refusal, refusal)
        suite.ok(
            "and names what it could not establish rather than guessing it",
            UNESTABLISHED in refusal,
            refusal,
        )
        suite.ok(
            "a refused start leaves no tree behind",
            not Path(Path(tmp) / "t2").exists(),
        )
        suite.ok(
            "a refused start leaves no local branch behind",
            git(two, "rev-parse", "--verify", "--quiet", "refs/heads/feature/x", check=False).returncode != 0,
        )
        suite.ok(
            "and does not disturb the claim it lost to",
            remote_ref_sha(two, "origin", "feature/x") is not None,
        )

    # The other shape of a refused cut, and the one the ref race never reaches: the branch name
    # is free and the *tree directory* is taken, so the push succeeds and the local half is what
    # fails. Both residues are the loser's own clone, which is why this is a fresh world.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _ = _bare_world(stack)
        occupied = Path(tmp) / "occupied"
        occupied.mkdir()
        (occupied / "something").write_text("a directory somebody else is using\n")

        refused = False
        try:
            take(one, "feature/d", str(occupied))
        except ClaimError:
            refused = True
        suite.ok("a cut refused on the tree directory is a refusal", refused)
        suite.ok(
            "and leaves no local branch, so the number pre-filter reads the item as free",
            not _local_branch(one, "feature/d"),
        )
        suite.ok(
            "and leaves no published ref",
            remote_ref_sha(one, "origin", "feature/d") is None,
        )
        suite.ok(
            "and the directory it could not take is untouched",
            (occupied / "something").exists(),
        )

        # The opposite direction, because the rollback must not delete what it did not create:
        # a branch that was already here before the attempt is somebody's, not this call's.
        git(one, "branch", "feature/pre-existing")
        try:
            take(one, "feature/pre-existing", str(occupied))
        except ClaimError:
            pass
        suite.ok(
            "a failed cut leaves a branch that existed before it alone",
            _local_branch(one, "feature/pre-existing"),
        )

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        t1 = str(Path(tmp) / "t1")
        take(one, "feature/x", t1)
        try:
            take(two, "feature/x", str(Path(tmp) / "t2"))
        except ClaimError:
            pass

        # § 5's predicate, over the same store and no second one.
        free_before, _ = claim_free(two, "feature/x")
        free_other, _ = claim_free(two, "feature/never-taken")
        suite.ok("`claim_free` reads the taken ref as taken", not free_before)
        suite.ok("`claim_free` reads an unclaimed name as free", free_other)

    print("\nthe branch name, derived rather than composed:")

    # The three titles two sessions actually divided on, 2026-10-19. Each pair is one title that
    # produced two refs, and the divergence in all three was how much of the title was carried.
    MEASURED = [
        (
            41,
            "What counts as done is configuration, and who answers each check",
            ["feature/41-done-is-configuration", "feature/41-what-counts-as-done-is-configuration"],
        ),
        (
            76,
            "How a pull request lands is read by four roles and stated nowhere",
            [
                "feature/76-how-a-pull-request-lands",
                "feature/76-how-a-pull-request-lands-is-read-by-four-roles-and-stated-nowhere",
            ],
        ),
        (
            70,
            "Two sessions share one backlog: the claim on a work item is read by two roles and "
            "written by nothing",
            [
                "feature/70-two-sessions-share-one-backlog",
                "feature/70-two-sessions-share-one-backlog-the-claim-on-a-work-item-is-read-by-"
                "two-roles-and-written-by-nothing",
            ],
        ),
    ]
    # Plant: **the bound removed**, which leaves the word mapping alone -- the rule the start
    # role's "the item's title, slugged" amounted to. ⛔ The first form of this plant asserted
    # that two hardcoded names differ, which reads only `MEASURED` and never the derivation: it
    # stayed green with `slug_for` replaced by a function returning a constant, so it was not a
    # plant at all. Found reviewing the branch that wrote it.
    #
    # ⚠️ The plant is read on **length** and no longer on a name a sibling published, because
    # the derivation now drops a title's function words and so answers neither of the two
    # spellings the divergence was measured in. What the pair of published names is still
    # evidence for is the thing they had in common: every one of them is longer than the bound,
    # in both of each item's two spellings, so a rule with no bound admits all six and the
    # bound admits none -- and the assertion below is reached rather than vacuous because the
    # unbounded form of each title overruns it.
    unbounded = {item: slug_for(title, limit=None) for item, title, _ in MEASURED}
    # ⚠️ The **last** segment and the item's own prefix off it, not a split on the first slash:
    # a project may nest its prefixes, which is the reading `ref_is_for_item` is written to.
    published = [
        name.rsplit("/", 1)[-1][len(str(item)) + 1 :]
        for item, _, names in MEASURED
        for name in names
    ]
    suite.ok(
        "every slug two sessions actually published is longer than the bound, so a rule with no "
        "bound is what admitted them",
        all(len(slug) > SLUG_MAX for slug in published),
        ", ".join(f"{len(s)}:{s}" for s in published),
    )
    suite.ok(
        "and with the bound removed this derivation overruns it too (so the bound is what holds "
        "the length rather than the title being short)",
        all(len(slug) > SLUG_MAX for slug in unbounded.values()),
        ", ".join(f"{len(s)}:{s}" for s in unbounded.values()),
    )
    suite.ok(
        "while the derivation's own answer is within it, for every measured title",
        all(len(slug_for(title)) <= SLUG_MAX for _, title, _ in MEASURED),
        ", ".join(slug_for(title) for _, title, _ in MEASURED),
    )
    suite.ok(
        "while the bound answers one name, which is neither of the two",
        all(
            branch_for("feature", item, title) not in names and len(slug_for(title)) <= SLUG_MAX
            for item, title, names in MEASURED
        ),
    )
    suite.ok(
        "derived, each title answers one name however many times it is asked",
        all(len({branch_for("feature", i, t) for _ in range(3)}) == 1 for i, t, _ in MEASURED),
        ", ".join(branch_for("feature", i, t) for i, t, _ in MEASURED),
    )

    # ⛔ Two *processes*, because "a pure function" in one interpreter is not the claim being
    # made. The claim is that two sessions agree, and anything environment-carried -- a locale,
    # a hash seed, a Unicode normalisation default -- would show up only across processes.
    here = [branch_for("feature", i, t) for i, t, _ in MEASURED]
    probe = (
        "import json, sys; sys.path.insert(0, sys.argv[1]); import claim; "
        "print(json.dumps([claim.branch_for('feature', i, t) for i, t in json.load(sys.stdin)]))"
    )
    asked_of: list[list[int | str]] = [[i, t] for i, t, _ in MEASURED]
    elsewhere = subprocess.run(
        [sys.executable, "-c", probe, str(Path(__file__).resolve().parent)],
        input=json.dumps(asked_of),
        capture_output=True,
        text=True,
    )
    derived: object = None
    if elsewhere.returncode == 0:
        printed_names: object = json.loads(elsewhere.stdout or "[]")
        derived = printed_names
    suite.ok(
        "and a second interpreter derives the same names",
        elsewhere.returncode == 0 and derived == here,
        elsewhere.stdout + elsewhere.stderr,
    )

    # The length rule, which is the arm all three divergences turned on. Properties rather than
    # one frozen string, so a reworded title is not a failing test.
    long_title = MEASURED[2][1]
    long_slug, full = slug_for(long_title), slug_for(long_title, limit=None)
    suite.ok("a long title is bounded", len(long_slug) <= SLUG_MAX, long_slug)
    suite.ok("the unbounded form would not have been", len(full) > SLUG_MAX, full)
    suite.ok("and leaves no trailing separator", not long_slug.endswith("-"), long_slug)
    suite.ok("a word that will not fit ends the slug, and the bound can be reached exactly",
             slug_for("one two three", limit=7) == "one-two",
             slug_for("one two three", limit=7))

    # The word rule, which is what the bound is spent on. ⚠️ `minor=frozenset()` reads a title's
    # own vocabulary out of the derivation itself, so these are assertions about the title rather
    # than about a word list written out a second time here.
    vocabulary = {
        item: slug_for(title, limit=None, minor=frozenset()).split("-")
        for item, title, _ in MEASURED
    }
    # Plant: **a character cut at the same bound** -- the rule before words were selected, and
    # what every reading of "the title, slugged" licenses. ⚠️ Asserted over the three titles
    # rather than one, because a cut lands mid-word only where the bound does not happen to fall
    # on a separator, and for two of these three it does.
    halved = [
        item
        for item, title, _ in MEASURED
        if slug_for(title, limit=None)[:SLUG_MAX].rsplit("-", 1)[-1] not in vocabulary[item]
    ]
    suite.ok(
        "a character cut at the same bound ends on half a word (so selecting whole words is "
        "what holds it)",
        bool(halved),
        ", ".join(slug_for(t, limit=None)[:SLUG_MAX] for i, t, _ in MEASURED if i in halved),
    )
    suite.ok(
        "while every segment the derivation answers is a whole word of its title",
        all(
            segment in vocabulary[item]
            for item, title, _ in MEASURED
            for segment in slug_for(title).split("-")
        ),
        ", ".join(slug_for(title) for _, title, _ in MEASURED),
    )
    suite.ok(
        "and a single word longer than the bound stands whole rather than halved",
        slug_for("Incomprehensibility") == "incomprehensibility",
        slug_for("Incomprehensibility"),
    )

    # ⛔ The list's own hygiene, because a mistyped entry is **silent**: the list is one string
    # split on whitespace, so `the,` or `The` matches no word the mapping ever produces and the
    # bound goes on being spent on that word with nothing to show it. Nothing else here would
    # redden, which is what makes this an assertion rather than a convention.
    suite.ok(
        "every word in the list is lowercase and letters only, so no entry is silently dead",
        bool(MINOR_WORDS) and all(w.isalpha() and w == w.lower() for w in MINOR_WORDS),
        ", ".join(sorted(w for w in MINOR_WORDS if not (w.isalpha() and w == w.lower()))),
    )

    # Plant: **the function words kept**, which is the same bound spent on a title's articles and
    # prepositions instead of its nouns and verbs.
    unselected = [slug_for(title, minor=frozenset()) for _, title, _ in MEASURED]
    suite.ok(
        "with the function words kept, the bound is spent on them (so dropping them is what "
        "fits the title's own words in)",
        any(set(slug.split("-")) & MINOR_WORDS for slug in unselected),
        ", ".join(unselected),
    )
    suite.ok(
        "while the derivation's answer carries none of them",
        not any(set(slug_for(title).split("-")) & MINOR_WORDS for _, title, _ in MEASURED),
        ", ".join(slug_for(title) for _, title, _ in MEASURED),
    )

    for label, title, limit, expected in (
        ("punctuation collapses to one separator",
         "Two:  sessions -- share!!  backlog", None, "two-sessions-share-backlog"),
        ("case is dropped", "TwO SeSSiOnS", SLUG_MAX, "two-sessions"),
        ("digits survive, and the function word between them does not",
         "§ 10 and #70", SLUG_MAX, "10-70"),
        ("a word the title repeats is not carried twice",
         "A run, and a run cancelled", None, "run-cancelled"),
        ("a title whose every candidate is one character keeps the words it has",
         "A: b -- c!!  d", SLUG_MAX, "a-b-c-d"),
        ("and so does a title that is all function words", "Of the and", SLUG_MAX, "of-the-and"),
        ("while a repeat is dropped on that path too, as on the common one",
         "A a, and an a", SLUG_MAX, "a-and-an"),
        ("a second script carries no function word this list knows, so the bound shortens it",
         "Две сессии делят один бэклог", SLUG_MAX, "две-сессии-делят"),
        ("a script of its own survives rather than becoming hyphens",
         "Две сессии", SLUG_MAX, "две-сессии"),
        ("a decomposed title slugs as its composed form does",
         unicodedata.normalize("NFD", "resum\u00e9"), SLUG_MAX,
         unicodedata.normalize("NFC", "resum\u00e9")),
    ):
        answered = slug_for(title, limit=limit)
        suite.ok(f"the derivation: {label}", answered == expected, answered)

    suite.ok(
        "a title that slugs to nothing leaves the number alone, not a trailing hyphen",
        branch_for("feature", 70, "!!! ---") == "feature/70",
        branch_for("feature", 70, "!!! ---"),
    )
    suite.ok(
        "an empty prefix is refused rather than producing `/70-x`",
        _raises(lambda: branch_for("", 70, "x")),
    )

    print("\nthe tree's leaf, derived rather than composed:")

    # The leaf is `<item>-<slug>`. What the earlier rule -- a leaf of the identifier alone --
    # protected is that the *directory* keeps answering "is this item being worked" across a
    # reworded title, so these are the properties: the identifier leads, the leaf is the branch's
    # own tail rather than a second slug rule, and the shipped candidate test answers for both of
    # two leaves one item could be started under.
    TREES = "../p-trees"
    # ⚠️ A reword of the title's **opening**, because the bound is spent on a title's first few
    # words: a reword that leaves those alone -- a subtitle added, a tail rewritten -- now answers
    # one leaf rather than two, which is the direction that helps the directory keep answering
    # whose it is and is why the question is asked on the prefix either way.
    REWORDED = ("Two sessions share one backlog", "One backlog, shared by two sessions")
    leaves = [tree_for(TREES, 70, title).name for title in REWORDED]

    # Plant: the two halves composed the other way round, `<slug>-<item>` -- the form that reads
    # better in an `ls`, which is why the ordering is asserted rather than assumed. Built from the
    # same `slug_for` and handed to the same shipped test, so what reddens is the ordering.
    suite.ok(
        "with the slug leading, no shipped test can tell whose directory it is (so the ordering "
        "is what holds it)",
        not any(ref_is_for_item(f"{slug_for(title)}-70", "70") for title in REWORDED),
        ", ".join(f"{slug_for(title)}-70" for title in REWORDED),
    )
    suite.ok(
        "a reword gives two leaves, which is why the question is asked on the prefix",
        leaves[0] != leaves[1],
        ", ".join(leaves),
    )
    suite.ok(
        "and `ref_is_for_item` answers for both of them, as it does for the ref names",
        all(ref_is_for_item(leaf, "70") for leaf in leaves),
        ", ".join(leaves),
    )
    suite.ok(
        "the leaf is the branch's own tail -- one derivation and not two",
        all(
            tree_for(TREES, item, title).name == branch_for("feature", item, title).rsplit("/", 1)[-1]
            for item, title, _ in MEASURED
        ),
        ", ".join(tree_for(TREES, i, t).name for i, t, _ in MEASURED),
    )
    suite.ok(
        "the configured directory is joined and never slugged into the leaf",
        tree_for("../p-trees", 70, "A title") == Path("../p-trees/70-title"),
        str(tree_for("../p-trees", 70, "A title")),
    )
    suite.ok(
        "a title that slugs to nothing leaves the identifier alone, not `70-`",
        tree_for(TREES, 70, "!!! ---").name == "70",
        tree_for(TREES, 70, "!!! ---").name,
    )
    suite.ok(
        "no item is refused, rather than collecting every such branch in one directory",
        _raises(lambda: tree_for(TREES, "", "A title")),
    )
    suite.ok(
        "and an empty `tree_dir` is refused rather than defaulted to somewhere",
        _raises(lambda: tree_for("", 70, "A title")),
    )

    print("\n`take` cuts the tree at the derived path:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _ = _bare_world(stack)
        trees, title = Path(tmp) / "trees", "Two sessions share one backlog"
        said = take(
            one, None, None, item="70", prefix="feature", title=title, tree_dir=str(trees)
        )
        # ⚠️ The derivation rather than a frozen string: what this arm holds is that `take` cut
        # the tree where `tree_for` says, and the spelling itself is held by the assertions above.
        cut = tree_for(trees, "70", title)
        suite.ok("the tree is cut where the derivation says", cut.is_dir(), said)
        suite.ok("and the report names that path, which is the path to enter", str(cut) in said, said)
        suite.ok(
            "end to end, the leaf and the branch's tail are the one string",
            cut.name == branch_for("feature", "70", title).rsplit("/", 1)[-1],
            cut.name,
        )
        both = _message(
            lambda: take(
                one, None, str(trees / "stated"), item="71", prefix="feature", title=title,
                tree_dir=str(trees),
            )
        )
        suite.ok(
            "stating the directory and the path together is refused",
            both is not None and "state one" in both,
            both or "it was accepted",
        )
        neither = _message(
            lambda: take(one, None, None, item="71", prefix="feature", title=title)
        )
        suite.ok(
            "stating neither is refused, and the refusal names both forms",
            neither is not None and "--tree-dir" in neither and "--tree" in neither,
            neither or "it was accepted",
        )
        no_item = _message(lambda: take(one, "feature/a-branch-with-no-item", tree_dir=str(trees)))
        suite.ok(
            "a branch carrying no item derives no leaf, and is told to state the path",
            no_item is not None and "--tree" in no_item,
            no_item or "it was accepted",
        )

    print("\nthe claim resolves on the item, not on the name:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        mine, theirs = "feature/70-two-sessions", "feature/70-two-sessions-share-one-backlog"

        # Plant: both guards removed, which is the state the measured failures happened in --
        # the ref name is the whole of the test-and-set, and two names are two claims.
        take(one, mine, str(Path(tmp) / "t1"), _item_precheck=False, _item_postcheck=False)
        raced = True
        try:
            take(two, theirs, str(Path(tmp) / "t2"),
                 _item_precheck=False, _item_postcheck=False)
        except ClaimError:
            raced = False
        suite.ok(
            "with the ref-name arms alone two sessions claim one item under two names "
            "(so the item guard is what holds it)",
            raced and len(refs_for_item(one, "origin", "70")) == 2,
        )

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        mine, theirs = "feature/70-two-sessions", "feature/70-two-sessions-share-one-backlog"
        take(one, mine, str(Path(tmp) / "t1"))

        refusal = ""
        try:
            take(two, theirs, str(Path(tmp) / "t2"))
        except ClaimError as exc:
            refusal = str(exc)
        suite.ok("a second session under a different name is refused", "refused" in refusal, refusal)
        suite.ok("and the refusal names the ref that holds the item", mine in refusal, refusal)
        suite.ok("it leaves no second ref", len(refs_for_item(two, "origin", "70")) == 1)
        suite.ok("no local branch", not _local_branch(two, theirs))
        suite.ok("and no tree", not Path(Path(tmp) / "t2").exists())

        # Each arm attributed separately, as the two ref-name arms above are: the pre-check
        # holds the order where the sibling's ref was already there, the post-check holds the
        # order where it appears while this session is publishing.
        suite.ok(
            "the pre-check alone refuses it (the sibling was already there)",
            _refuses_item(two, theirs, str(Path(tmp) / "t3"), _item_postcheck=False),
        )
        suite.ok(
            "the post-check alone refuses it too (the window the pre-check leaves)",
            _refuses_item(two, theirs, str(Path(tmp) / "t4"), _item_precheck=False),
        )
        suite.ok(
            "and the post-check gives this session's own ref back rather than leaving two",
            len(refs_for_item(two, "origin", "70")) == 1
            and refs_for_item(two, "origin", "70")[0][0] == mine,
        )

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        item, title, _ = MEASURED[0]
        take(one, prefix="feature", item=str(item), title=title, tree=str(Path(tmp) / "t1"))
        refusal = ""
        try:
            # Both guard arms off, so what is left is the ref-name test-and-set alone. This is
            # the point of deriving the name: the guard above becomes the residue case rather
            # than the mechanism, and the common arm engages again.
            take(two, prefix="feature", item=str(item), title=title, tree=str(Path(tmp) / "t2"),
                 _item_precheck=False, _item_postcheck=False)
        except ClaimError as exc:
            refusal = str(exc)
        suite.ok(
            "two sessions deriving from one title collide on the ref itself, with the item "
            "guard planted away",
            "taken" in refusal,
            refusal,
        )

    _hold_concurrent_takes(suite)
    _hold_session_holder(suite)
    _hold_in_flight(suite)

    print("\nwhat the branch namespace says about a work item:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        held = status_for_item(two, "70")
        suite.ok("an item no ref claims reads free", "free:" in held.report(), held.report())

        take(one, "feature/70-a", str(Path(tmp) / "t1"))
        held = status_for_item(two, "70")
        suite.ok("an item one ref claims reads taken", held.report().startswith("taken:"),
                 held.report())
        suite.ok("and names the ref, so the answer is checkable",
                 "feature/70-a" in held.report(), held.report())
        suite.ok("while a different item is still free",
                 "free:" in status_for_item(two, "81").report())

        # ⛔ The trap the bullet names: the ref tail still matches after the work lands, so a
        # filter that stopped at the match would hold the item for as long as the ref survives
        # the merge. Planted by reading the candidate list, then held by reading the status.
        t2 = Path(tmp) / "t2"
        take(one, "feature/81-done", str(t2))
        for key, value in (("user.email", "one"), ("user.name", "One")):
            git(t2, "config", key, value)
        (t2 / "work.txt").write_text("work\n")
        git(t2, "add", "work.txt")
        git(t2, "commit", "--quiet", "-m", "work")
        git(t2, "push", "--quiet", "origin", "feature/81-done")
        git(two, "fetch", "--quiet", "origin", "feature/81-done")
        git(two, "checkout", "--quiet", "main")
        git(two, "merge", "--squash", "FETCH_HEAD", check=False)
        for key, value in (("user.email", "two"), ("user.name", "Two")):
            git(two, "config", key, value)
        git(two, "commit", "--quiet", "-m", "squashed")
        git(two, "push", "--quiet", "origin", "main")

        suite.ok(
            "a ref-tail match alone still matches after the merge (so the reading is what holds it)",
            [b for b, _ in refs_for_item(two, "origin", "81")] == ["feature/81-done"],
        )
        landed = status_for_item(two, "81")
        suite.ok("but the item reads free, because the only ref claiming it has landed",
                 "free:" in landed.report(), landed.report())
        suite.ok("and a start on it is not refused",
                 "claimed" in take(two, "feature/81-again", str(Path(tmp) / "t3")))

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        take(one, "feature/70-a", str(Path(tmp) / "t1"),
             _item_precheck=False, _item_postcheck=False)
        take(two, "feature/70-b", str(Path(tmp) / "t2"),
             _item_precheck=False, _item_postcheck=False)
        contested = status_for_item(two, "70")
        suite.ok("two live refs for one item read as contested, not as taken",
                 contested.report().startswith("contested:"), contested.report())
        suite.ok("and the report says it is a person's call",
                 "person's call" in contested.report(), contested.report())

    # A ref listed and then gone before it could be read -- the window this module's own
    # rollback opens. Plant: the `taken` arm removed, which is what counted it as a claim.
    gone = Status(taken=False, ref_sha=None, holder=Holder(), liveness=None, local_only=False)
    planted = ItemStatus(item="70", readings=[("feature/70-gone", gone)], local_only=False)
    suite.ok(
        "without the `taken` arm a vanished ref counts as a claim (so that arm is what holds it)",
        [b for b, held in planted.readings if not (held.liveness and held.liveness.landed)]
        == ["feature/70-gone"],
    )
    suite.ok(
        "a ref gone since the refs were listed holds the item against nobody",
        planted.contending() == [],
    )
    suite.ok(
        "and the report says it is gone rather than printing `free` under a `taken` verdict",
        "gone since the refs were listed" in planted.report()
        and "free: no ref named this exists" not in planted.report(),
        planted.report(),
    )

    print("\na merged pull request found by branch name, against the ref standing there now:")

    # The measured misreading, 2026-10-19: a ref published at 14:47:34 read back as landed on a
    # pull request that merged at 22:17:55 the day before. No host is needed to hold the rule --
    # what went wrong was the comparison that was never made.
    born = "2026-10-19T14:47:34Z"
    merged_before = "2026-10-18T22:17:55Z"
    merged_after = "2026-10-19T18:02:11Z"
    suite.ok(
        "a merge that predates the ref does not land it (the measured misreading)",
        merge_lands_this_ref(born, merged_before) is False,
    )
    suite.ok(
        "a merge that postdates the ref does land it",
        merge_lands_this_ref(born, merged_after) is True,
    )
    suite.ok(
        "and with either instant unreadable the arm declines rather than guessing",
        merge_lands_this_ref(None, merged_after) is None
        and merge_lands_this_ref(born, None) is None,
    )
    suite.ok(
        "and declines rather than raising where one instant carries a zone and the other does not",
        merge_lands_this_ref(born, merged_after.rstrip("Z")) is None
        and merge_lands_this_ref(born.rstrip("Z"), merged_after) is None,
    )

    print("\nliveness, and what is reported rather than broken:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        t1 = str(Path(tmp) / "t1")
        take(one, "feature/z", t1)

        # Read from the *other* clone: a claim from elsewhere has no tree here, which is the
        # orphan-looking state a second machine always sees.
        seen = status(two, "feature/z")
        suite.ok("a claim with no commits and no tree here reads as an orphaned candidate",
                 seen.liveness is not None and not seen.liveness.live)
        suite.ok("and is reported with both readings rather than broken",
                 "ask" in seen.report() and "orphaned-candidate" in seen.report(), seen.report())
        suite.ok("and it still refuses a start",
                 not claim_free(two, "feature/z")[0])

        # Arm 1: work against the ref makes it live, from anywhere.
        for key, value in (("user.email", "one"), ("user.name", "One")):
            git(t1, "config", key, value)
        (Path(t1) / "work.txt").write_text("work\n")
        git(t1, "add", "work.txt")
        git(t1, "commit", "--quiet", "-m", "work")
        git(t1, "push", "--quiet", "origin", "feature/z")
        live = status(two, "feature/z")
        suite.ok("a ref carrying its own commits reads as live",
                 live.liveness is not None and live.liveness.live, live.report())

        # Arm 2: a tree on this machine with a session in it. Read from the clone that holds it.
        here_status = status(one, "feature/z")
        suite.ok("the clone holding the tree also reads it live",
                 here_status.liveness is not None and here_status.liveness.live, here_status.report())

    print("\nthe window in front of the orphaned reading:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        take(one, "feature/win", str(Path(tmp) / "t1"))
        # Read from the other clone throughout: no tree here, no commits, no host record of a
        # pull request. Every live arm declines for timing rather than for state, which is
        # the state a start is in between publishing its ref and cutting its tree.
        sha = remote_ref_sha(two, "origin", "feature/win") or ""
        born = "2026-11-05T20:37:54Z"
        # ⚠️ Both instants are stated rather than taken from the clock, so the two sides of the
        # bound are reached without sleeping through it and the suite does not change answer at
        # whatever second it happens to run.
        #
        # ⛔ **And they are stated as absolute offsets rather than as the bound plus or minus
        # something**, which the first draft did and which made this whole block follow the
        # constant wherever it was moved: with the bound planted to a negative, offsets of
        # `CUT_WINDOW_SECONDS ± 1` went negative too and the arm fired on a ref *older* than its
        # own creation. What that cost is in the mutation table the facet's own record carries, and
        # is not restated here. The inside offset is the 36 seconds the defect was measured at; the
        # outside one is an hour, which no plausible bound reaches.
        inside = read_liveness(
            two, "origin", "feature/win", "main", sha, born,
            _instant(born) + timedelta(seconds=36),
        )
        outside = read_liveness(
            two, "origin", "feature/win", "main", sha, born,
            _instant(born) + timedelta(seconds=3600),
        )
        # ⚠️ The reports are compared on the **reading's name** and not on the word `ask`, which
        # was the first draft and went red on the suite's own first run: the provisional wording
        # ends "rather than asking", so a check forbidding the word matched its own remedy. The
        # spelling a report is held to is the one that names which question a person is being put.
        said_inside = Status(True, sha, Holder(), inside, False).report()
        said_outside = Status(True, sha, Holder(), outside, False).report()
        suite.ok("a ref younger than the bound reads provisional, not orphaned",
                 inside.provisional, inside.reason)
        suite.ok("⛔ and the reading names the ref's own age, not only the bound",
                 "36s old" in inside.reason, inside.reason)
        suite.ok("⛔ and its report names re-reading, carrying no orphaned reading at all",
                 "read it again" in said_inside and "orphaned-candidate" not in said_inside,
                 said_inside)
        suite.ok("the same ref a second past the bound reads as an orphaned candidate",
                 not outside.provisional and not outside.live and not outside.landed,
                 outside.reason)
        suite.ok("⛔ and that one asks, the reading a person settles being unchanged",
                 "orphaned-candidate" in said_outside and "ask." in said_outside,
                 said_outside)
        # ⛔ The declining arm, which is the whole of what this project's own remote supports: a
        # bare repository records no `branch_creation`, so `status` hands the age arm nothing.
        unread = read_liveness(two, "origin", "feature/win", "main", sha)
        suite.ok("a ref whose creation cannot be read stays an orphaned candidate",
                 not unread.provisional, unread.reason)
        suite.ok("⛔ and names the half it could not establish rather than dropping it",
                 any("young enough" in item for item in unread.unestablished),
                 "; ".join(unread.unestablished))
        # ⛔ The arm's second decline, which had no check at all until this diff was read as a
        # whole: an instant carrying a zone against one that does not makes the subtraction raise
        # rather than answer, and this arm is reached from a refusal's own wording -- so a crash
        # would land on the path that reports the refusal.
        naive = read_liveness(
            two, "origin", "feature/win", "main", sha, born,
            _instant(born).replace(tzinfo=None) + timedelta(seconds=36),
        )
        suite.ok("a creation and an instant that are not comparable decline rather than raising",
                 not naive.provisional, naive.reason)
        suite.ok("⛔ and that decline is named too",
                 any("not being comparable" in item for item in naive.unestablished),
                 "; ".join(naive.unestablished))
        # ⛔ Must stay green: the readings every other consumer keys on are untouched, which is
        # what keeps the release's *landed or held here* test and the sweep's *not landed* branch
        # behaving exactly as they did. Checked on the reading itself, because a `provisional`
        # that had set either flag would change both of those silently.
        suite.ok("⛔ provisional sets neither `live` nor `landed`, so nothing downstream moves",
                 not inside.live and not inside.landed)
        suite.ok("⛔ and a provisional claim still refuses a start",
                 not claim_free(two, "feature/win")[0])

    print("\nrelease:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        t1 = str(Path(tmp) / "t1")
        take(one, "feature/r", t1)
        out = release(one, "feature/r", t1)
        suite.ok("release deletes the published ref", remote_ref_sha(one, "origin", "feature/r") is None, out)
        suite.ok("release removes the tree", not Path(t1).exists(), out)
        suite.ok("release deletes the local branch",
                 git(one, "rev-parse", "--verify", "--quiet", "refs/heads/feature/r", check=False).returncode != 0)
        suite.ok("a released claim is free again", claim_free(two, "feature/r")[0])
        again = release(one, "feature/r", t1)
        suite.ok("release is re-runnable, reporting what was already gone",
                 "already gone" in again, again)
        suite.ok("so the item can be claimed again after a release",
                 "claimed" in take(two, "feature/r", str(Path(tmp) / "t2")))

    print("\na relative tree is the code root's, wherever the release runs from:")

    # Plant: the finishing role's own call shape — a relative `--tree` under the configured
    # directory — run from a sibling directory, which is where a session releasing one item's tree
    # stands while it works the next. Read against the process's directory, the path named nothing
    # there, nothing was removed, and the release still said *released*.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        relative = str(Path("trees") / "a")
        sibling = Path(tmp) / "sibling"
        sibling.mkdir()
        take(one, "feature/a", relative)
        cut = Path(one) / relative
        before = os.getcwd()
        try:
            os.chdir(sibling)
            out = release(one, "feature/a", relative, tree_dir="trees")
        except ClaimError as refused:
            out = str(refused)
        finally:
            os.chdir(before)
        suite.ok("⛔ from a sibling directory a relative --tree removes the tree it names",
                 not cut.exists() and f"tree {cut} removed" in out, out)
        suite.ok("⛔ and its local branch", not _local_branch(one, "feature/a"), out)

    print("\na named tree that is not there is not a release:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        real = str(Path(tmp) / "real")
        take(one, "feature/m", real)
        missing = str(Path(tmp) / "missing")
        said = _message(lambda: release(one, "feature/m", missing)) or ""
        suite.ok("⛔ a --tree matching no worktree is refused, naming the path looked for",
                 "no such tree" in said and missing in said, said)
        suite.ok("with the tree the branch is checked out in", real in said, said)
        suite.ok("⛔ and the claim is left whole — ref, tree and local branch",
                 remote_ref_sha(one, "origin", "feature/m") is not None
                 and Path(real).exists() and _local_branch(one, "feature/m"), said)
        suite.ok("never reported as a branch kept by choice", "local branch kept" not in said, said)
        printed, complained = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(complained):
            code = main(["release", "--repo-root", one, "--branch", "feature/m", "--tree", missing])
        suite.ok("⛔ the command exits nonzero with nothing on the success stream",
                 code != 0 and not printed.getvalue() and "no such tree" in complained.getvalue(),
                 f"{code} {printed.getvalue()!r} {complained.getvalue()!r}")

    # The control: a release that removed its tree and stopped before the local branch went — the
    # half-released claim the command exists to be re-run on. The branch is in no tree, so the
    # named tree being gone is that release's own work, and the re-run finishes it.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        half = str(Path(tmp) / "half")
        take(one, "feature/h", half)
        # The release's own order: the ref first, then the tree, and the branch not reached.
        git(one, "push", "origin", "--delete", "feature/h")
        git(one, "worktree", "remove", half, "--force")
        try:
            out = release(one, "feature/h", half)
        except ClaimError as refused:
            out = str(refused)
        suite.ok("⛔ a half-released claim named by its gone tree is released on the re-run",
                 not _local_branch(one, "feature/h") and "released" in out, out)

    print("\na removal that fails is reported as one:")

    # Plant: a locked tree, which git refuses to remove unless `--force` is given twice. Without
    # the read-back the release answered *removed* for a tree still on disk.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree = str(Path(tmp) / "locked")
        take(one, "feature/l", tree)
        git(one, "worktree", "lock", tree, "--reason", "planted")
        said = _message(lambda: release(one, "feature/l", tree)) or ""
        suite.ok("⛔ a locked tree is reported as not removed, and it is still there",
                 "**not** removed" in said and tree in said and Path(tree).exists(), said)
        suite.ok("with git's own reason", "planted" in said, said)
        suite.ok("⛔ and the ref's deletion is stated beside the tree left behind",
                 "ref deleted" in said
                 and remote_ref_sha(one, "origin", "feature/l") is None, said)
        suite.ok("the local branch staying with the tree",
                 "local branch kept" in said and _local_branch(one, "feature/l"), said)
        printed, complained = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(complained):
            code = main(["release", "--repo-root", one, "--branch", "feature/l", "--tree", tree])
        suite.ok("⛔ and the command exits nonzero with nothing on the success stream",
                 code == 1 and not printed.getvalue() and "**not** removed" in complained.getvalue(),
                 f"{code} {printed.getvalue()!r} {complained.getvalue()!r}")
        # The control: the same release once the lock is gone, so the arm above is the lock's.
        git(one, "worktree", "unlock", tree)
        again = release(one, "feature/l", tree)
        suite.ok("while unlocked, the same release removes it and says so",
                 f"tree {tree} removed" in again and not Path(tree).exists()
                 and not _local_branch(one, "feature/l"), again)

        # Under a kept ref the tree left behind is reported the same way.
        kept_tree = str(Path(tmp) / "locked-kept")
        take(one, "feature/lk", kept_tree)
        git(one, "worktree", "lock", kept_tree)
        said = _message(lambda: release(one, "feature/lk", kept_tree, keep_ref=True)) or ""
        suite.ok("and a kept ref is named as kept beside the tree left behind",
                 "**not** removed" in said and "ref kept" in said
                 and remote_ref_sha(one, "origin", "feature/lk") is not None, said)

    print("\nthe project's teardown runs before the removal:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree, ran = str(Path(tmp) / "torn"), Path(tmp) / "ran"
        take(one, "feature/t", tree)
        # What the command can see is written down by the command: the tree it was told, whether
        # that tree still stood, whether the ref did, and where it ran.
        record = (
            f'{{ echo "$MJOLNIR_TREE"; test -d "$MJOLNIR_TREE" && echo standing; '
            f"git ls-remote --heads origin feature/t | grep -c feature/t; pwd; }} > '{ran}'"
        )
        broken = _message(
            lambda: release(one, "feature/t", tree, teardown="echo the reason; exit 3")
        ) or ""
        suite.ok("⛔ a teardown that fails keeps the tree, the ref and the local branch",
                 Path(tree).exists() and _local_branch(one, "feature/t")
                 and remote_ref_sha(one, "origin", "feature/t") is not None, broken)
        suite.ok("⛔ and the refusal names the tree, the exit and what the command said",
                 all(one_of in broken for one_of in (tree, "exited 3", "the reason")), broken)
        suite.ok("⛔ which --force does not skip",
                 "exited 3" in (_message(lambda: release(
                     one, "feature/t", tree, force=True, teardown="exit 3")) or "")
                 and Path(tree).exists())
        short = _message(lambda: release(
            one, "feature/t", tree, teardown=record, seconds_left=lambda: 1.0)) or ""
        suite.ok("⛔ a teardown with too little time left is not started, and is reported",
                 "did not run" in short and not ran.exists() and Path(tree).exists(), short)
        # The child outlives its shell unless the whole group is stopped, so whether it is still
        # there is what says whether it was.
        late, began = Path(tmp) / "late", time.monotonic()
        with _bounds_of(_leaves(late), late) as bounds:
            stopped = _message(lambda: release(
                one, "feature/t", tree, teardown=_leaves(late),
                seconds_left=lambda: float(TEARDOWN_FLOOR_SECONDS))) or ""
        took = time.monotonic() - began
        suite.ok("⛔ a teardown past its bound is stopped, reported, and the tree kept",
                 "did not finish in 5s" in stopped and bounds[:1] == [TEARDOWN_FLOOR_SECONDS]
                 and took < STANDS_FOR and Path(tree).exists(), f"{took:.1f}s {bounds} {stopped}")
        suite.ok("⛔ along with what it started", _gone(late))
        released_said = release(one, "feature/t", tree, teardown=record)
        saw = ran.read_text().split("\n")
        suite.ok("a teardown that succeeds is followed by the removal, and the report says it ran",
                 "teardown ran" in released_said and not Path(tree).exists(), released_said)
        suite.ok("⛔ it was told which tree, and ran with the tree and the ref both standing",
                 saw[0] == os.path.realpath(Path(tmp)) + "/torn" and saw[1:3] == ["standing", "1"],
                 str(saw))
        suite.ok("from the main checkout", os.path.realpath(saw[3]) == os.path.realpath(one),
                 str(saw))
        ran.unlink()
        release(one, "feature/t", tree, teardown=record)
        suite.ok("a tree already gone has nothing to tear down", not ran.exists())

        take(one, "feature/u", tree)
        plain = release(one, "feature/u", tree)
        suite.ok("with none stated the release says what it always said",
                 "teardown" not in plain and not Path(tree).exists(), plain)

        # A teardown run from one of the repository's other trees still runs at the main checkout.
        other = str(Path(tmp) / "other")
        take(one, "feature/v", other)
        take(one, "feature/w", tree)
        release(other, "feature/w", tree, teardown=f"pwd > '{ran}'")
        suite.ok("whichever of the repository's trees asked",
                 os.path.realpath(ran.read_text().strip()) == os.path.realpath(one),
                 ran.read_text())

        # A session that enters while the teardown runs: planted by a process the teardown itself
        # leaves working in the tree, in a session of its own.
        take(one, "feature/z", tree)
        lingering = (
            f"cd '{tree}' && {shlex.quote(sys.executable)} -c "
            "'import os,time; os.fork() and os._exit(0); os.setsid(); time.sleep(30)'"
        )
        if foreign_occupants(tree) is not None:
            entered = _message(lambda: release(one, "feature/z", tree, teardown=lingering)) or ""
            suite.ok("⛔ occupancy is read again once the teardown is done",
                     "another session is working" in entered and Path(tree).exists()
                     and remote_ref_sha(one, "origin", "feature/z") is not None, entered)
            for pid, _command in foreign_occupants(tree) or []:
                os.kill(pid, signal.SIGKILL)

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree, ran = str(Path(tmp) / "configured"), Path(tmp) / "ran"
        take(one, "feature/c", tree)
        stated = Path(one) / ".claude" / "mjolnir.yaml"
        stated.parent.mkdir()
        shipped = Path(__file__).resolve().parent.parent / "config" / "examples"
        example = (shipped / "github-issues.yaml").read_text()
        call = ["release", "--repo-root", one, "--branch", "feature/c", "--tree", tree,
                "--skills-root", one]
        printed, complained = io.StringIO(), io.StringIO()
        stated.write_text("roots: [")
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(complained):
            code = main(call)
        suite.ok("⛔ a configuration that does not resolve refuses the release",
                 code == 1 and "teardown is unknown" in complained.getvalue()
                 and Path(tree).exists(), complained.getvalue())
        stated.write_text(example.replace(
            "branch_model:\n", f"branch_model:\n  teardown: \"touch '{ran}'\"\n", 1))
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(complained):
            code = main(call)
        suite.ok("⛔ the command reads the configured teardown itself, no caller passing it",
                 code == 0 and ran.exists() and "teardown ran" in printed.getvalue(),
                 printed.getvalue() + complained.getvalue())
        stated.unlink()
        suite.ok("and a root stating no configuration is named, rather than read as no teardown",
                 stated_before_removal(one, one)[0] == BeforeRemoval()
                 and "no configuration" in stated_before_removal(one, one)[1])

    print("\na tree whose resource is up is kept:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree, ran = str(Path(tmp) / "served"), Path(tmp) / "ran"
        take(one, "feature/r", tree)

        def whole() -> bool:
            return (Path(tree).exists() and _local_branch(one, "feature/r")
                    and remote_ref_sha(one, "origin", "feature/r") is not None)

        def refused_with(
            command: str, force: bool = False, seconds_left: Callable[[], float] | None = None
        ) -> str:
            return _message(lambda: release(
                one, "feature/r", tree, resource_up=command, force=force,
                seconds_left=seconds_left)) or ""

        said = refused_with("echo stack-a; echo stack-b")
        suite.ok("⛔ what is up keeps the tree and the claim whole, and every resource is named",
                 whole() and "still up" in said and "stack-a, stack-b" in said and tree in said,
                 said)
        said = refused_with("echo stack-a", force=True)
        suite.ok("⛔ which --force does not skip", whole() and "stack-a" in said, said)
        said = refused_with("echo the daemon is away >&2; exit 1")
        suite.ok("⛔ a check that fails is unanswered, which keeps the tree and says why",
                 whole() and "unanswered" in said and "exited 1" in said
                 and "the daemon is away" in said, said)
        said = refused_with("echo stack-a; exit 1")
        suite.ok("⛔ and so is one that printed before it failed",
                 whole() and "unanswered" in said and "stack-a" not in said, said)
        said = refused_with("a-command-nothing-provides")
        suite.ok("⛔ and one that does not exist", whole() and "unanswered" in said, said)
        said = refused_with(f"touch '{ran}'", seconds_left=lambda: 0.2)
        suite.ok("⛔ a check with no time left is not asked, and the tree is kept",
                 whole() and "was not asked" in said and not ran.exists(), said)
        # The child outlives its shell unless the whole group is stopped, so whether it is still
        # there is what says whether it was.
        noted, began = Path(tmp) / "noted", time.monotonic()
        with _bounds_of(_leaves(noted), noted) as bounds:
            said = refused_with(_leaves(noted), seconds_left=lambda: 1.0)
        suite.ok("⛔ one that does not answer in time is stopped, and the tree is kept",
                 whole() and "did not finish in 1s" in said and bounds[:1] == [1]
                 and time.monotonic() - began < STANDS_FOR, f"{bounds} {said}")
        suite.ok("⛔ along with what it started", _gone(noted))
        held_limit, began = RESOURCE_UP_SECONDS, time.monotonic()
        setattr(claim, "RESOURCE_UP_SECONDS", 1)
        with _bounds_of(f"sleep {STANDS_FOR}") as bounds:
            said = refused_with(f"sleep {STANDS_FOR}")
        setattr(claim, "RESOURCE_UP_SECONDS", held_limit)
        suite.ok("⛔ the limit is the check's own where the caller states no bound",
                 whole() and "did not finish in 1s" in said and bounds[:1] == [1]
                 and time.monotonic() - began < STANDS_FOR, f"{bounds} {said}")
        # What the command can see is written down by the command.
        record = (
            f"(echo \"$MJOLNIR_TREE\"; test -d \"$MJOLNIR_TREE\" && echo standing; "
            f"git ls-remote --heads origin feature/r | grep -c feature/r; pwd) > '{ran}'; "
            "echo a warning >&2; echo"
        )
        said = release(one, "feature/r", tree, resource_up=record)
        saw = ran.read_text().split("\n")
        suite.ok("a check that names nothing lets the removal through, a warning beside it or not",
                 "no resource up" in said and not Path(tree).exists(), said)
        suite.ok("⛔ it was told which tree, and asked with the tree and the ref both standing",
                 saw[0] == os.path.realpath(tmp) + "/served" and saw[1:3] == ["standing", "1"],
                 str(saw))
        suite.ok("from the main checkout", os.path.realpath(saw[3]) == os.path.realpath(one),
                 str(saw))
        ran.unlink()
        release(one, "feature/r", tree, resource_up=record)
        suite.ok("a tree already gone is not asked about", not ran.exists())

        import _leases as leases  # noqa: PLC0415 -- the lease store's one implementation

        leases.SHARED_BASE = Path(tmp) / "shared-base"
        leases.SHARED_BASE.mkdir()
        shared_at, shared_why = leases.shared_store("a-daemon")
        assert shared_at is not None, shared_why
        held_there = shared_at
        foreign_tree = str(Path(tmp) / "another-repository")

        def released_holding(resource_up: str | None) -> tuple[str, list[str]]:
            """What a release of a tree holding a shared place said, and who holds one after."""
            for path in held_there.iterdir():
                path.unlink()
            take(one, "feature/g", tree)
            for key in (os.path.realpath(tree), foreign_tree):
                leases.take({"name": "a-daemon", "cap": 5, "subject": "tree", "ttl": 600},
                             held_there, key, "s1", "run", True, 0, time.time())
            try:
                told = release(one, "feature/g", tree, resource_up=resource_up,
                               give_back=place_giver(one))
            except ClaimError as refusal:
                told = str(refusal)
            return told, sorted(str(lease.get("key"))
                                for _p, lease in leases.live_leases(held_there, time.time()))

        said, holding = released_holding("true")
        suite.ok("⛔ a removed tree whose check printed nothing gives its shared place back, and "
                 "no other repository's",
                 holding == [foreign_tree] and "1 place(s) given back on a-daemon" in said,
                 f"{said} / {holding}")
        said, holding = released_holding(None)
        suite.ok("with no check stated nothing says the resource is down, so the place stays",
                 len(holding) == 2 and "given back" not in said, f"{said} / {holding}")
        said, holding = released_holding("echo stack-a")
        suite.ok("⛔ and a tree kept for what is up keeps its place", len(holding) == 2
                 and Path(tree).exists(), f"{said} / {holding}")
        release(one, "feature/g", tree)
        flag = Path(tmp) / "flag"
        flag.write_text("")
        take(one, "feature/x", tree)
        said = release(one, "feature/x", tree, teardown=f"rm '{flag}'",
                       resource_up=f"test ! -e '{flag}' || echo stack-a")
        suite.ok("⛔ it is asked after a teardown, so it reads what the teardown left",
                 "teardown ran, no resource up" in said and not Path(tree).exists(), said)
        take(one, "feature/y", tree)
        said = _message(lambda: release(
            one, "feature/y", tree, teardown="true", resource_up="echo stack-a")) or ""
        suite.ok("⛔ a teardown that succeeded and stopped nothing still keeps the tree",
                 "stack-a" in said and Path(tree).exists(), said)
        release(one, "feature/y", tree)
        take(one, "feature/s", tree)
        said = release(one, "feature/s", tree)
        suite.ok("with none stated the release says what it always said",
                 "resource" not in said and not Path(tree).exists(), said)
        other = str(Path(tmp) / "other")
        take(one, "feature/v", other)
        take(one, "feature/w", tree)
        release(other, "feature/w", tree, resource_up=f"pwd > '{ran}'")
        suite.ok("the main checkout it is, whichever of the repository's trees asked",
                 os.path.realpath(ran.read_text().strip()) == os.path.realpath(one),
                 ran.read_text())

    _hold_stack_left(suite)

    # `resources_listed`, the one reader of § 10's `resources_running`, in each of its shapes.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        lp, lu, lw = resources_listed(
            one, "printf 'served\\tstack-a\\n/abs/tree\\tstack-b\\n\\n'", 5)
        suite.ok("a listing names each tree with its resource, a relative path read against the "
                 "main checkout",
                 lw is None and not lu and lp == [
                     (os.path.realpath(os.path.join(one, "served")), "stack-a"),
                     (os.path.realpath("/abs/tree"), "stack-b")], str(lp))
        lp, lu, lw = resources_listed(one, "printf 'no tab here\\nt\\tstack-a\\n'", 5)
        suite.ok("a line naming no tree is returned unread, beside the lines that read",
                 lw is None and lu == ["no tab here"] and len(lp) == 1, f"{lp} {lu}")
        lp, lu, lw = resources_listed(
            one, "printf 't\\tstack-a\\n'; echo gone >&2; exit 2", 5)
        suite.ok("⛔ a listing that fails is unanswered, never nothing running",
                 not lp and lw is not None and "exited 2" in lw and "gone" in lw, str(lw))
        lp, lu, lw = resources_listed(one, "a-command-nothing-provides", 5)
        suite.ok("⛔ and so is one that cannot run", not lp and lw is not None, str(lw))
        lp, lu, lw = resources_listed(one, "sleep 5", 1)
        suite.ok("⛔ and one that does not answer in its bound",
                 not lp and lw is not None and "did not finish in 1s" in lw, str(lw))

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree, ran = str(Path(tmp) / "configured"), Path(tmp) / "ran"
        take(one, "feature/c", tree)
        stated = Path(one) / ".claude" / "mjolnir.yaml"
        stated.parent.mkdir()
        shipped = Path(__file__).resolve().parent.parent / "config" / "examples"
        example = (shipped / "github-issues.yaml").read_text()
        call = ["release", "--repo-root", one, "--branch", "feature/c", "--tree", tree,
                "--skills-root", one]
        printed, complained = io.StringIO(), io.StringIO()
        stated.write_text("roots: [")
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(complained):
            code = main(call)
        suite.ok("⛔ a configuration that does not resolve refuses the release",
                 code == 1 and "a resource check or a teardown is unknown" in complained.getvalue()
                 and Path(tree).exists(), complained.getvalue())
        stated.write_text(example.replace(
            "branch_model:\n", "branch_model:\n  resource_up: \"echo stack-c\"\n", 1))
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(complained):
            code = main(call)
        suite.ok("⛔ the command reads the configured check itself, no caller passing it",
                 code == 1 and "stack-c" in complained.getvalue() and Path(tree).exists(),
                 printed.getvalue() + complained.getvalue())
        stated.write_text(example.replace(
            "branch_model:\n", "branch_model:\n  resource_left: \"echo a-volume\"\n"
            "  resource_kept: [{ matches: \"^a-v\", why: \"the seed data\" }]\n", 1))
        suite.ok("⛔ what a stack leaves is read off the same configuration, its reasons included",
                 stated_before_removal(one, one)[0].left == StackLeft(
                     "echo a-volume", None, (("^a-v", "the seed data"),)),
                 str(stated_before_removal(one, one)))
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(complained):
            code = main(["keep", "--repo-root", one, "--tree", tree, "--skills-root", one,
                         "--resource", "a-volume", "--why", "as asked"])
        suite.ok("and the choice to keep one is recorded from the command line",
                 code == 0 and kept_by_person(tree) == {"a-volume": "as asked"},
                 complained.getvalue())
        stated.write_text(example)
        suite.ok("a project stating none has none asked, and nothing is named as unread",
                 stated_before_removal(one, one) == (BeforeRemoval(), ""),
                 str(stated_before_removal(one, one)))
        stranger = str(Path(tmp) / "stranger")
        subprocess.run(["git", "init", "--quiet", stranger], check=True)
        suite.ok("⛔ a configuration about another repository is named as such",
                 "no code root in this repository" in stated_before_removal(one, stranger)[1])
        stated.unlink()
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(complained):
            code = main(call)
        suite.ok("and a root stating no configuration is named in what the release reports",
                 code == 0 and "no configuration at" in printed.getvalue(), printed.getvalue())

    print("\nleaving the tree before removing it:")

    # ⛔ Both sides of the scope, because a guard that refuses everything and a guard that is dead
    # both report green from one side only. The red side is a release called from inside the tree;
    # the green side is the *same* release, same arguments, one directory up.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree = str(Path(tmp) / "standing")
        take(one, "feature/e", tree)
        (Path(tree) / "sub").mkdir()
        cwd_before = os.getcwd()
        try:
            os.chdir(tree)
            suite.ok("a process in the tree reads as standing in it", standing_in(tree))
            # ⛔ On the message, not on the fact of a refusal. The caller is also a live process
            # at or below the tree, so the sibling guard below would refuse here too -- and with
            # `standing_in` dead these three assertions passed on *its* refusal, proving nothing
            # about the arm they are named for. Measured while adding that guard.
            suite.ok("a release from inside the tree is refused, as the caller and not a sibling",
                     "standing in" in (_message(
                         lambda: release(one, "feature/e", tree)) or ""))
            # ⚠️ The refusal has to leave the claim whole: it runs before the ref deletion, so a
            # pass that meets it has lost nothing and can leave and re-run.
            suite.ok("and the refusal leaves the published ref alone",
                     remote_ref_sha(one, "origin", "feature/e") is not None)
            suite.ok("and leaves the tree standing", Path(tree).exists())
            suite.ok("--force does not cover standing in the tree",
                     _raises(lambda: release(one, "feature/e", tree, "origin", force=True)))
            os.chdir(Path(tree) / "sub")
            suite.ok("at or below, not equal: a subdirectory of the tree is inside it",
                     _raises(lambda: release(one, "feature/e", tree)))
        finally:
            # ⚠️ Restored before the green side rather than after the suite: the removal below
            # deletes this directory, and a cwd that no longer exists breaks every later section.
            os.chdir(cwd_before)
        suite.ok("a tree nobody is standing in reads as not stood in", not standing_in(tree))
        left = release(one, "feature/e", tree)
        suite.ok("and the same release from outside the tree proceeds",
                 not Path(tree).exists(), left)
        suite.ok("so leaving is what clears the refusal, and nothing else does",
                 remote_ref_sha(one, "origin", "feature/e") is None, left)

    print("\na tree a sibling session is working in:")

    # ⛔ A real second process, not a stubbed reading: the defect was that `release` consulted the
    # caller's cwd and nothing else, and only another live process proves the second reading is
    # wired. Both sides again -- occupied refuses, unoccupied proceeds.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree = str(Path(tmp) / "sibling")
        take(one, "feature/sib", tree)
        # ⛔ `start_new_session` is the whole point: without it the child shares this process's
        # session and is this run's own helper, which is the case below. A sibling is a separate
        # session, and only setsid makes the fixture one.
        sibling_proc = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)"],
            cwd=tree,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        try:
            occupancy = foreign_occupants(tree)
            seen_one = None if occupancy is None else (len(occupancy) > 0)
            if seen_one is None:
                # ⚠️ No open-file table here. That is the third answer, and it must refuse too --
                # which is the arm this branch asserts instead.
                suite.ok("unreadable is not idle: the release refuses rather than removing",
                         _raises(lambda: release(one, "feature/sib", tree)))
                suite.ok("and --force removes it regardless",
                         "ref deleted" in release(one, "feature/sib", tree, "origin", force=True))
            else:
                suite.ok("a sibling process in the tree is seen", seen_one is True)
                suite.ok("a release over a tree a sibling occupies is refused",
                         _raises(lambda: release(one, "feature/sib", tree)))
                suite.ok("and the refusal leaves the tree and the ref alone",
                         Path(tree).exists()
                         and remote_ref_sha(one, "origin", "feature/sib") is not None)
                suite.ok("⛔ the refusal says what forcing would cost, not just that it is refused",
                         "git does not track" in (_message(
                             lambda: release(one, "feature/sib", tree)) or ""))
                # ⛔ And *who*. The measured incident cost an `lsof` by hand to find out that the
                # occupant was a keep-awake helper and not a session; a refusal that cannot name
                # the occupant hands that cost to every reader.
                suite.ok("and names the occupant, so the reader need not run lsof themselves",
                         str(sibling_proc.pid) in (_message(
                             lambda: release(one, "feature/sib", tree)) or ""))
                suite.ok("--force does cover a sibling, unlike the caller's own tree",
                         "ref deleted" in release(one, "feature/sib", tree, "origin", force=True))
        finally:
            sibling_proc.kill()
            sibling_proc.wait()

    print("\nthis run's own helper holding the tree's directory:")

    # ⛔ The measured incident, planted: a `caffeinate` the harness started while the session was
    # in its tree still held that directory after the session left, and the release of a tree
    # nobody was in was refused. The fixture is the same shape -- a child of this process, with
    # NO `start_new_session`, so it shares this session exactly as that helper did.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree = str(Path(tmp) / "helper")
        take(one, "feature/helper", tree)
        helper = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)"],
            cwd=tree,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            suite.ok("the open-file table does see it, which is why cwd alone was not enough",
                     process_in(tree) is not False)
            helper_occupants = foreign_occupants(tree)
            if helper_occupants is None:
                suite.ok("no open-file table here, so the distinction cannot be made either way",
                         True, "lsof absent")
            else:
                suite.ok("⛔ but a helper sharing this session is not another session",
                         helper_occupants == [], str(helper_occupants))
                # ⚠️ Through `_message` rather than called directly: with the session test
                # planted out this refuses, and an uncaught refusal kills the suite before the
                # sections below it run -- a plant has to redden its own check, not the file.
                helper_refusal = _message(lambda: release(one, "feature/helper", tree))
                suite.ok("so the release proceeds with no force, which is the bug this fixes",
                         helper_refusal is None and not Path(tree).exists(), helper_refusal or "")
        finally:
            helper.kill()
            helper.wait()

    print("\nthe real topology: the caller in its own session, the helper in the run's:")

    # ⛔ The fixture above is a child of this process and shares its session, which is NOT the
    # shape the incident had -- and believing it was is how a fix shipped green and left the case
    # broken. Measured: the harness gives each command a session of its own, so the *caller* is
    # the odd one out and the helper sits with the harness that spawned it.
    #
    # So the roles are inverted into a child here. This process plays the harness; a helper is
    # started in this session with the tree as its directory; and the reading is taken from a
    # grandchild in a session of its own, which is what a command run by the harness is. The
    # helper is then in an *ancestor's* session from the reader's point of view, exactly as the
    # keep-awake process was.
    with tempfile.TemporaryDirectory() as tmp:
        run_tree = Path(tmp) / "run"
        run_tree.mkdir()
        helper = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)"],
            cwd=str(run_tree),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            probe = (
                "import sys; sys.path.insert(0, %r); import claim, os; "
                "print(os.getsid(0)); print(claim.foreign_occupants(%r))"
                % (str(Path(__file__).resolve().parent), str(run_tree))
            )
            ran_proc = subprocess.run(
                [sys.executable, "-c", probe],
                capture_output=True, text=True, start_new_session=True,
            )
            lines = ran_proc.stdout.splitlines()
            if len(lines) != 2:
                suite.ok("the probe in its own session could not be run, and says so",
                         False, ran_proc.stderr.strip() or ran_proc.stdout.strip())
            else:
                suite.ok("the reader really is in a session of its own, as a harness's call is",
                         lines[0].strip() != str(os.getsid(0)), f"{lines[0]} vs {os.getsid(0)}")
                suite.ok("⛔ and a helper in an ancestor's session is not another session",
                         lines[1].strip() in ("[]", "None"), lines[1])
        finally:
            helper.kill()
            helper.wait()

    # The green side: the same release, same arguments, with nobody in the tree.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree = str(Path(tmp) / "empty")
        take(one, "feature/nosib", tree)
        suite.ok("nobody in the tree reads as unoccupied", process_in(tree) is not True)
        quiet = release(one, "feature/nosib", tree)
        suite.ok("and an unoccupied tree is released with no force",
                 not Path(tree).exists(), quiet)

    print("\na helper's tree is not a work tree:")

    # ⛔ Both sides, and the red one with a real nested worktree rather than a stubbed scan:
    # `git worktree list` is what reported the helper's tree as the item's, so a fixture that
    # did not register one would be asserting against this file's own idea of the output.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)

        branch_here = git(one, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
        suite.ok("the main checkout is a work tree, which is the `in_place` reading",
                 tree_for_branch(one, branch_here) is not None, branch_here)

        outside_tree = str(Path(tmp) / "wt" / "7")
        take(one, "feature/item-7", outside_tree)
        # ⚠️ Compared as real paths: the temporary directory is reached through a symlink on one
        # of the two platforms this runs on, and git reports the resolved path either way.
        found = tree_for_branch(one, "feature/item-7")
        suite.ok("a tree cut outside the checkout resolves under the fallback reading",
                 found is not None and os.path.realpath(found) == os.path.realpath(outside_tree),
                 str(found))
        release(one, "feature/item-7", outside_tree)

        # The measured shape: a harness cuts a tree per helper inside the checkout, and the
        # helper checks out the branch it was sent to read. ⛔ The directory is named nothing in
        # particular on purpose -- the reading is about nesting, and a fixture spelling out one
        # harness's path would put that harness's value in this file, which is what § 10 refuses
        # for the process case and the same value under a different spelling.
        nested = Path(one) / "helpers" / "one"
        nested.parent.mkdir(parents=True, exist_ok=True)
        git(one, "worktree", "add", str(nested), "-b", "feature/item-7", "HEAD")
        suite.ok("⛔ and under that same reading a tree nested below the checkout does not, "
                 "whoever cut it",
                 tree_for_branch(one, "feature/item-7") is None,
                 str(tree_for_branch(one, "feature/item-7")))
        # ⛔ The answer above has to come from the reading rather than from the tree being
        # invisible: a fixture whose worktree never registered would assert the same thing for
        # the wrong reason, and pass with the reading deleted. So the scan is read directly.
        listed = git(one, "worktree", "list", "--porcelain").stdout
        suite.ok("and the scan did carry it, so the reading is what withheld it",
                 os.path.realpath(str(nested)) in listed
                 and f"branch {REFS_PREFIX}feature/item-7" in listed, listed)
        # ⚠️ Through `_message` so a refusal reddens this check rather than killing the suite.
        said_or_none = _message(lambda: release(one, "feature/item-7"))
        suite.ok("so the release that removed it as the item's tree removes nothing",
                 nested.exists(), said_or_none or "")

    print("\nthe work tree is the configured directory, one level under it:")

    # ⛔ The placement § 10 states: `tree_dir` inside the checkout, one level under the harness's
    # own managed root, with that root also holding the trees a harness cuts for its helpers. The
    # fixture spells no harness's directory -- the leaf names below are this project's own -- and
    # every arm is a real registered worktree, because `git worktree list` is what misread them.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        managed = Path(one) / ".claude" / "worktrees"
        configured = managed / "items"
        item_tree = configured / "7-a-thing"
        item_tree.parent.mkdir(parents=True, exist_ok=True)
        take(one, "feature/item-7", str(item_tree))

        found = tree_for_branch(one, "feature/item-7", str(configured))
        suite.ok("⛔ a tree one level under the configured directory resolves, nested or not",
                 found is not None and os.path.realpath(found) == os.path.realpath(item_tree),
                 str(found))
        suite.ok("⚠️ and handed no directory the fallback answers nothing, which § 10 states",
                 tree_for_branch(one, "feature/item-7") is None,
                 str(tree_for_branch(one, "feature/item-7")))

        # A helper's tree at the managed root itself -- the directory `tree_dir` sits one level
        # below, which is the placement that made a location test possible at all.
        beside = managed / "helper-one"
        git(one, "worktree", "add", str(beside), "-b", "chore/helper-one", "HEAD")
        suite.ok("⛔ a tree at the managed root beside it is no work tree of this project's",
                 not a_work_tree(str(beside), one, str(configured)),
                 str(beside))

        # And a worktree registered *inside* a work tree, which is the other direction the same
        # comparison has to answer -- placed here rather than measured, the helper placement a
        # harness was observed taking being the one above.
        within = item_tree / ".claude" / "worktrees" / "helper-two"
        within.parent.mkdir(parents=True, exist_ok=True)
        git(one, "worktree", "add", str(within), "-b", "chore/helper-two", "HEAD")
        suite.ok("⛔ and one nested inside a work tree is not either, being a level deeper",
                 not a_work_tree(str(within), one, str(configured)),
                 str(within))

        # ⛔ Each answer has to come from the reading rather than from an unregistered fixture:
        # the scan is read directly, as the nesting case above reads it.
        listed = git(one, "worktree", "list", "--porcelain").stdout
        suite.ok("and the scan carried all three, so the reading is what told them apart",
                 all(os.path.realpath(str(p)) in listed for p in (item_tree, beside, within)),
                 listed)

        # ⛔ The guard this feeds, both ways round: a claim that is neither landed nor held in a
        # tree *here* is a person's call, and with the directory withheld every nested tree reads
        # that way -- which turns the ordinary release of one's own unlanded claim into the
        # override § 10 reserves for breaking somebody else's.
        # ⚠️ The named tree is a directory that does **not** hold the branch, so the arm below it
        # cannot answer and this stays the withheld-directory case.
        elsewhere_path = Path(one) / "not-the-tree"
        elsewhere_path.mkdir()
        elsewhere_refusal = _message(lambda: release(one, "feature/item-7", str(elsewhere_path)))
        suite.ok("⛔ so the release of an unlanded claim is refused where the directory is withheld",
                 elsewhere_refusal is not None and item_tree.exists(), elsewhere_refusal or "")
        # ⛔ A named tree read against the branch answers the same question, which is what a
        # project whose trees were cut under an older directory has — and a tree that does not
        # hold the branch, above, is still refused.
        by_name = _message(lambda: release(one, "feature/item-7", str(item_tree)))
        suite.ok("while a named tree that does hold the branch is evidence the claim is held here",
                 by_name is None and not item_tree.exists(), by_name or "")

        # And the configured directory on its own, with no tree named at all.
        second = configured / "8-another"
        take(one, "feature/item-8", str(second))
        quiet_refusal = _message(lambda: release(one, "feature/item-8", tree_dir=str(configured)))
        suite.ok("and the directory alone resolves the tree, with no override spent",
                 quiet_refusal is None and not second.exists(), quiet_refusal or "")

        # ⛔ The branch namespace is per repository and a name is a string. ⚠️ Reproduced while
        # reviewing this reading rather than predicted: an unrelated repository with a branch of
        # the same name checked out answered *held here*, which releases a claim with no override
        # at all.
        third = configured / "9-third"
        take(one, "feature/item-9", str(third))
        stranger_repo = Path(tmp) / "stranger"
        stranger_repo.mkdir()
        git(stranger_repo, "init", "--quiet", "-b", "main")
        for key, value in (("user.email", "s"), ("user.name", "S")):
            git(stranger_repo, "config", key, value)
        (stranger_repo / "f.txt").write_text("x\n")
        git(stranger_repo, "add", "f.txt")
        git(stranger_repo, "commit", "--quiet", "-m", "one")
        git(stranger_repo, "checkout", "--quiet", "-b", "feature/item-9")
        suite.ok("⛔ another repository's tree holding the same branch name is not this claim's",
                 not tree_holds(one, str(stranger_repo), "feature/item-9"), str(stranger_repo))
        foreign = _message(lambda: release(one, "feature/item-9", str(stranger_repo)))
        suite.ok("so a release naming it is refused rather than taking the claim unopposed",
                 foreign is not None and third.exists(), foreign or "")
        suite.ok("while this repository's own tree, named, still answers",
                 tree_holds(one, str(third), "feature/item-9"), str(third))

    print("\nreleasing somebody else's live claim:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        t1 = str(Path(tmp) / "t1")
        take(one, "feature/s", t1)
        # Make it live in the way another machine can see: commits of its own.
        for key, value in (("user.email", "one"), ("user.name", "One")):
            git(t1, "config", key, value)
        (Path(t1) / "work.txt").write_text("work\n")
        git(t1, "add", "work.txt")
        git(t1, "commit", "--quiet", "-m", "work")
        git(t1, "push", "--quiet", "origin", "feature/s")

        # Plant: `force` on, which is what the command does without the guard -- the live claim
        # goes, from a clone that never held it.
        release(two, "feature/s", None, "origin", force=True)
        suite.ok(
            "with force a live claim held elsewhere is deleted (so the guard is what holds it)",
            remote_ref_sha(two, "origin", "feature/s") is None,
        )

        # And the rule: the same call without force is refused.
        take(one, "feature/s2", str(Path(tmp) / "t3"))
        for key, value in (("user.email", "one"), ("user.name", "One")):
            git(str(Path(tmp) / "t3"), "config", key, value)
        (Path(tmp) / "t3" / "work.txt").write_text("work\n")
        git(str(Path(tmp) / "t3"), "add", "work.txt")
        git(str(Path(tmp) / "t3"), "commit", "--quiet", "-m", "work")
        git(str(Path(tmp) / "t3"), "push", "--quiet", "origin", "feature/s2")
        refusal = ""
        try:
            release(two, "feature/s2", None, "origin")
        except ClaimError as exc:
            refusal = str(exc)
        suite.ok("a live claim held elsewhere is refused instead", "refused" in refusal, refusal)
        suite.ok("and says it is a person's call", "person's call" in refusal, refusal)
        suite.ok("and the claim survives the refusal",
                 remote_ref_sha(two, "origin", "feature/s2") is not None)

        # ⛔ The orphan case, which a guard keyed on `live` left open: a claim taken a minute ago
        # has no commits and no tree anywhere but its own clone, so from here it reads as an
        # orphaned candidate -- and releasing it would be one session ending another's claim.
        take(one, "feature/s3", str(Path(tmp) / "t4"))
        orphan_refusal = ""
        try:
            release(two, "feature/s3", None, "origin")
        except ClaimError as exc:
            orphan_refusal = str(exc)
        suite.ok(
            "a fresh claim held elsewhere is refused too, not only a live one",
            "refused" in orphan_refusal,
            orphan_refusal,
        )
        suite.ok("and that claim survives as well",
                 remote_ref_sha(two, "origin", "feature/s3") is not None)
        suite.ok("while the clone that holds the tree releases it with no force",
                 "ref deleted" in release(one, "feature/s2", str(Path(tmp) / "t3")))

    print("\na claim whose work has landed:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        t1_path = Path(tmp) / "t1"
        take(one, "feature/91-merged", str(t1_path))
        for key, value in (("user.email", "one"), ("user.name", "One")):
            git(t1_path, "config", key, value)
        (t1_path / "work.txt").write_text("work\n")
        git(t1_path, "add", "work.txt")
        git(t1_path, "commit", "--quiet", "-m", "work")
        git(t1_path, "push", "--quiet", "origin", "feature/91-merged")

        before_status = status(two, "feature/91-merged")
        suite.ok(
            "before the merge it reads live",
            before_status.liveness is not None and before_status.liveness.live,
            before_status.report(),
        )
        # ⛔ The regression the first attempt at this introduced: a ref just claimed points at
        # the integration tip, so it is an ancestor of it, and reading ancestry as *landed* made
        # every fresh claim read as spent -- releasable with no override, by anyone.
        take(one, "feature/fresh", str(Path(tmp) / "tf"))
        fresh = status(two, "feature/fresh")
        suite.ok(
            "a claim with no work of its own does NOT read as landed",
            fresh.liveness is not None and not fresh.liveness.landed,
            fresh.report(),
        )

        # The squash merge, which is what rewrites the hashes: a new commit on the integration
        # branch carrying the ref's content, and the ref's own commit reachable from nothing.
        git(two, "fetch", "--quiet", "origin", "feature/91-merged")
        git(two, "checkout", "--quiet", "main")
        git(two, "merge", "--squash", "FETCH_HEAD", check=False)
        for key, value in (("user.email", "two"), ("user.name", "Two")):
            git(two, "config", key, value)
        git(two, "commit", "--quiet", "-m", "squashed")
        git(two, "push", "--quiet", "origin", "main")

        after = status(two, "feature/91-merged")
        suite.ok(
            "after a squash merge it reads landed, not live",
            after.liveness is not None and after.liveness.landed,
            after.report(),
        )
        suite.ok(
            "and it is not an ancestor of the integration branch, which is why the hash test alone was wrong",
            git(two, "merge-base", "--is-ancestor",
                remote_ref_sha(two, "origin", "feature/91-merged") or "", "main",
                check=False).returncode == 1,
        )
        suite.ok("the report says the claim is spent", "landed:" in after.report(), after.report())

        # ⛔ What makes `--keep-ref` affordable, asserted rather than argued. Under § 2's
        # `delete_branch: never` the branch stays on the host, so this is the state the option
        # leaves behind: a ref standing on an item the loop still has to be able to claim again.
        # ⛔ A landed claim is the only state this is testable in, which is why the arms are here
        # and not beside the other release arms.
        kept = release(two, "feature/91-merged", None, "origin", keep_ref=True)
        suite.ok("--keep-ref reports the ref kept rather than deleted", "ref kept" in kept, kept)
        suite.ok(
            "and the ref really is still standing, so the arm is not reading its own report",
            remote_ref_sha(two, "origin", "feature/91-merged") is not None,
        )
        # ⛔ The item question and not the name question, and the difference is the whole of what
        # this option costs. `status_for_item` reads a landed ref as claiming nothing, so the work
        # item is takeable again with the ref still standing. ⚠️ `claim_free` is keyed on one
        # *name* and answers *taken* for as long as a ref of that name exists — which is the true
        # answer to the question it was asked, and the arm below holds it rather than hiding it.
        kept_item = status_for_item(two, "91")
        suite.ok(
            "⛔ and the work item is free regardless, the landed ref claiming nothing",
            not kept_item.contending(),
            kept_item.report(),
        )
        suite.ok(
            "while the name question still answers taken, the ref being there",
            not claim_free(two, "feature/91-merged")[0],
            claim_free(two, "feature/91-merged")[1],
        )
        # ⛔ The control, without which the item arm above is consistent with `--keep-ref` freeing
        # an item by itself: a ref on a claim that has NOT landed still holds its item, so the
        # reading above belongs to the landing and not to this option.
        suite.ok(
            "while a ref on a claim that has not landed still holds its item",
            not claim_free(two, "feature/fresh")[0],
            claim_free(two, "feature/fresh")[1],
        )
        suite.ok(
            "and releasing it needs no override",
            "ref deleted" in release(two, "feature/91-merged", None, "origin"),
        )

        # ⛔ **The ref is now gone from the host and the branch is still landed**, which is § 2's
        # `delete_branch: host` state reached deliberately: the release above deleted the ref, and
        # `two` still has the local branch. ⚠️ Asserted here rather than in the consumer that
        # needed it, because the reading is this module's -- a consumer holding it would be the
        # second statement this whole file exists not to be.
        # ⚠️ Read from `one`, which is the clone that holds the local branch and its tree: the
        # release above ran in `two`, which never had either, so this is the state a project whose
        # host deletes the ref on merge is left standing in. The integration branch is stated
        # because `one`'s own `main` has not moved since the squash was pushed from `two`.
        git(one, "fetch", "--quiet", "origin")
        suite.ok(
            "a ref the host no longer carries is free, the claim being the ref",
            not status(one, "feature/91-merged", "origin", "origin/main").taken,
        )
        gone = status(one, "feature/91-merged", "origin", "origin/main")
        suite.ok(
            "⛔ and it still reads landed, from the branch on this machine",
            gone.liveness is not None and gone.liveness.landed,
            gone.report(),
        )
        suite.ok(
            "and reports the commit the reading was taken on, so a tree can be compared to it",
            gone.ref_sha is not None
            and gone.ref_sha
            == git(one, "rev-parse", "refs/heads/feature/91-merged").stdout.strip(),
            str(gone.ref_sha),
        )
        suite.ok(
            "and says both facts, a free claim and a landed branch being different questions",
            "free:" in gone.report() and "landed:" in gone.report(),
            gone.report(),
        )
        # ⛔ The control: a name this machine has never had reads free with no landed reading at
        # all, so the arm above belongs to the local branch rather than to the ref's absence.
        never = status(one, "feature/never-existed", "origin", "origin/main")
        suite.ok(
            "while a branch this machine does not have has no landed reading either",
            not never.taken and never.liveness is None,
            never.report(),
        )

    print("\nthe directory a removal is refused against is the caller's to state:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _two = _bare_world(stack)
        tree = str(Path(tmp) / "stated")
        take(one, "feature/92-stated", tree)
        # ⛔ A carrier acting for a session rather than for itself is handed that session's
        # directory: a hook runs in a process of its own, and the directory that must not be
        # removed is the session's. ⚠️ Both answers, so the parameter is not merely accepted.
        suite.ok(
            "the directory handed in is what the reading answers about",
            standing_in(tree, here=tree) is True
            and standing_in(tree, here=str(Path(tmp))) is False,
        )
        suite.ok(
            "and with none handed in it is this process's own, which is the caller-is-itself case",
            standing_in(tree) is False and standing_in(os.getcwd()) is True,
        )
        suite.ok(
            "⛔ and a release refused on the stated directory names the tree and the remedy",
            "Leave the tree" in (_message(
                lambda: release(one, "feature/92-stated", tree, "origin", here=tree)) or ""),
            _message(lambda: release(one, "feature/92-stated", tree, "origin", here=tree)) or "",
        )

    print("\nthe integration branch, derived rather than named:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _ = _bare_world(stack)
        suite.ok("it is derived from the remote's own default",
                 integration_branch(one, "origin") == "main")
        suite.ok("an explicit value overrides the derivation",
                 integration_branch(one, "origin", "release") == "release")
        # A root with a remote that advertises nothing and no local branch of its own: the one
        # state where a guess would be a claim cut from the wrong base.
        orphanage = Path(tmp) / "no-default"
        subprocess.run(["git", "init", "--quiet", "--bare", str(orphanage)], check=True)
        blank = Path(tmp) / "blank"
        # Empty on purpose -- a remote advertising nothing is the state under test -- so git's
        # warning about it is noise here too, and captured for the same reason as the seed's.
        blanked = subprocess.run(
            ["git", "clone", "--quiet", str(orphanage), str(blank)], capture_output=True, text=True
        )
        if blanked.returncode != 0:
            raise ClaimError(f"the fixture's blank clone failed: {blanked.stderr.strip()}")
        git(blank, "checkout", "--quiet", "--detach", check=False)
        derived = None
        try:
            derived = integration_branch(blank, "origin")
        except ClaimError as exc:
            derived = str(exc)
        suite.ok("and where it cannot be derived the caller is told, not given a guess",
                 "could not be derived" in (derived or ""), str(derived))

    print("\nthe base of the tree a check runs in, here and in a copy that imports nothing of ours:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, two = _bare_world(stack)
        copied = ("from __future__ import annotations\nimport subprocess\nimport sys\n"
                  "from typing import Callable, Optional\n" + standalone_base()
                  + "\nprint(DERIVE_BASE(sys.argv[1]))\n")

        def read_both(root: str) -> list[str]:
            there = subprocess.run([sys.executable, "-I", "-c", copied, root],
                                   capture_output=True, text=True, check=False)
            return [tree_base(root, "origin"), (there.stdout + there.stderr).strip()]

        suite.ok("with nothing recorded it is the remote's default",
                 read_both(one) == ["main", "main"], str(read_both(one)))
        git(one, "checkout", "--quiet", "-b", "feature/8-y")
        record_base(one, "feature/8-y", "release/y")
        suite.ok("a base the claim recorded is read before the default",
                 read_both(one) == ["release/y", "release/y"], str(read_both(one)))
        git(one, "checkout", "--quiet", "--detach")
        suite.ok("a detached head has no record and takes the default",
                 read_both(one) == ["main", "main"], str(read_both(one)))
        git(two, "symbolic-ref", "--delete", "refs/remotes/origin/HEAD")
        suite.ok("a clone recording no default asks the remote",
                 read_both(two) == ["main", "main"], str(read_both(two)))

    print("\nliveness reads a session below the tree's own root:")

    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, one, _ = _bare_world(stack)
        t1_dir = Path(tmp) / "t1"
        take(one, "feature/deep", str(t1_dir))
        deep = t1_dir / "a" / "b"
        deep.mkdir(parents=True)
        # A real process, working two directories below the tree root. Filtering the open-file
        # table by the tree's own path would not match this cwd, which is the false negative the
        # prefix comparison exists for: an actively worked claim reading as an orphan.
        occupant_proc = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)"],
            cwd=str(deep),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            occupied_now = process_in(str(t1_dir))
            if occupied_now is None:
                suite.ok("the open-file table is unreadable here, and that is reported as such",
                         True, "lsof absent: the arm reports unestablished rather than idle")
            else:
                suite.ok("a process below the tree root reads as occupying it", occupied_now is True)
        finally:
            occupant_proc.kill()
            occupant_proc.wait()

    print("\nthe derived absent case:")

    with tempfile.TemporaryDirectory() as tmp:
        solo = Path(tmp) / "solo"
        subprocess.run(["git", "init", "--quiet", str(solo)], check=True)
        for key, value in (("user.email", "solo"), ("user.name", "Solo")):
            git(solo, "config", key, value)
        (solo / "README.md").write_text("solo\n")
        git(solo, "add", "README.md")
        git(solo, "commit", "--quiet", "-m", "seed")
        git(solo, "branch", "-M", "main")

        out = take(solo, "feature/local", str(Path(tmp) / "lt"))
        suite.ok("a root with no remote claims locally and says so", "local-only" in out, out)
        suite.ok("and the local claim still refuses a second start",
                 not claim_free(solo, "feature/local")[0])
        suite.ok("and a second start is refused by git itself",
                 _refuses(solo, "feature/local", str(Path(tmp) / "lt2")))

    print("\nthe branch a claim is cut from, as a role reaches it:")

    # ⛔ The `integration-branch` subcommand's own wiring, asserted through `main` rather than
    # through the function beside it: what § 10 and § 30 hand a role is the command line, and the
    # derivation was already covered while the only route to it was covered by nothing — the
    # parser and the dispatch were each deletable with this suite green. Found by review on the
    # change that needed the value, whose `destination: null` means this branch.
    with tempfile.TemporaryDirectory() as tmp:
        # ⚠️ The stack is held in a name rather than passed inline: `_bare_world` takes the
        # directory *object*, so an inline one is collected -- and its tree removed -- before the
        # call below runs. Measured here as an exit 1 with nothing printed.
        stack = tempfile.TemporaryDirectory(dir=tmp)
        _, with_remote, _ = _bare_world(stack)
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            code = main(["integration-branch", "--repo-root", str(with_remote)])
        suite.ok(
            "the invocation prints the branch a claim is cut from",
            code == 0
            and printed.getvalue().strip() == integration_branch(with_remote, "origin"),
            f"exited {code} having printed {printed.getvalue()!r}",
        )

    print("\nthe branch a grouping value names is the base, where its grouping states a prefix:")

    # ⛔ Through `main`, with a configuration on disk, because that is the route a role reaches:
    # the composition is the reader's, and a suite handing the ref in would cover a function no
    # role calls. The local `release/x` is planted stale on purpose -- the defect this guards was
    # a claim cut weeks behind the branch the work lands on, and a fixture whose local branch
    # happened to be current could not tell the remote tip from it.
    with tempfile.TemporaryDirectory() as tmp:
        stack = tempfile.TemporaryDirectory(dir=tmp)
        origin, one, two = _bare_world(stack)
        git(two, "config", "user.email", "two")
        git(two, "config", "user.name", "Two")
        git(two, "checkout", "--quiet", "-b", "release/x")
        (Path(two) / "release.txt").write_text("x\n")
        git(two, "add", "release.txt")
        git(two, "commit", "--quiet", "-m", "release x")
        git(two, "push", "--quiet", "origin", "release/x")
        tip = git(two, "rev-parse", "HEAD").stdout.strip()
        main_tip = git(one, "rev-parse", "origin/main").stdout.strip()
        git(one, "branch", "release/x", "main")

        stated = Path(one) / ".claude" / "mjolnir.yaml"
        stated.parent.mkdir()
        shipped = Path(__file__).resolve().parent.parent / "config" / "examples"
        example = (shipped / "github-issues.yaml").read_text()
        prefixed = '    ref_prefix: "release/"\n'
        if prefixed not in example:
            raise ClaimError("the fixture's example no longer states the grouping's ref_prefix")
        stated.write_text(example)
        trees_dir = str(Path(tmp) / "trees")

        this_module = claim

        def started(item: str, *extra: str) -> tuple[int, str, str]:
            out, err = io.StringIO(), io.StringIO()
            # ⛔ The fixture is a shipped example naming a real tracker, so the assignee write
            # `take` now performs is pointed at a tracker that assigns nothing and reaches no host.
            kept_loader = _load_tracker_port
            setattr(this_module, "_load_tracker_port", _fake_tracker({"read_item": _free_item}))
            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = main([
                        "take", "--repo-root", one, "--branch-prefix", "feature", "--item", item,
                        "--title", "x", "--tree-dir", trees_dir, "--skills-root", one, *extra,
                    ])
            finally:
                setattr(this_module, "_load_tracker_port", kept_loader)
            return code, out.getvalue(), err.getvalue()

        def head_of(item: str) -> str:
            return git(Path(trees_dir) / f"{item}-x", "rev-parse", "HEAD", check=False).stdout.strip()

        def published_at(item: str) -> str:
            return git(origin, "rev-parse", "--verify", "--quiet", f"refs/heads/feature/{item}-x",
                       check=False).stdout.strip()

        code, out, err = started("7", "--grouping-value", "x")
        suite.ok("⛔ the tree is cut at the remote tip of the branch the grouping value names",
                 code == 0 and head_of("7") == tip, out + err)
        suite.ok("⛔ and the claim ref is published at that same tip", published_at("7") == tip,
                 published_at("7"))
        suite.ok("and the start says which branch it was cut from", "from `release/x`" in out, out)
        versioned = Path(trees_dir) / "version-change"
        with contextlib.redirect_stdout(io.StringIO()) as heard:
            code = main(["take", "--no-item", "--repo-root", one, "--skills-root", one, "--branch",
                         "chore/version", "--tree", str(versioned), "--grouping-value", "x"])
        suite.ok("⛔ a change with no issue is cut from the version's branch its value names",
                 code == 0 and git(versioned, "rev-parse", "HEAD").stdout.strip() == tip
                 and recorded_base(one, "chore/version") == "release/x", heard.getvalue())

        # ⛔ The landed reading of that claim, taken against the branch it was cut from. The work
        # is squash-landed on `release/x` and never reaches `main`, so a reading taken against the
        # remote's default sees commits beyond it and keeps the tree for ever.
        seven = Path(trees_dir) / "7-x"
        for key, value in (("user.email", "one"), ("user.name", "One")):
            git(one, "config", key, value)
        (seven / "seven.txt").write_text("the work\n")
        git(seven, "add", "seven.txt")
        git(seven, "commit", "--quiet", "-m", "the work")
        git(seven, "push", "--quiet", "--force", "origin", f"HEAD:{REFS_PREFIX}feature/7-x")
        git(two, "fetch", "--quiet", "origin")
        git(two, "merge", "--quiet", "--squash", "origin/feature/7-x")
        git(two, "commit", "--quiet", "-m", "the work, squashed onto release/x")
        git(two, "push", "--quiet", "origin", "release/x")

        suite.ok("⛔ the claim records the branch it was cut from beside its local branch",
                 recorded_base(one, "feature/7-x") == "release/x",
                 str(recorded_base(one, "feature/7-x")))
        held_status = status(one, "feature/7-x", "origin", tree_dir=trees_dir)
        suite.ok("⛔ a claim squash-landed on the branch it was cut from reads landed",
                 held_status.liveness is not None and held_status.liveness.landed, held_status.report())

        # The planted violation: the reading as it stood before, against the remote's default.
        def no_recorded_base(
            root: str | Path, branch: str, timeout: float | None = None
        ) -> str | None:
            return None

        kept_base = recorded_base
        _replace("recorded_base", no_recorded_base)
        try:
            unrecorded = status(one, "feature/7-x", "origin", tree_dir=trees_dir)
        finally:
            _replace("recorded_base", kept_base)
        suite.ok("and a reading taken against the remote's default is read as not landed",
                 unrecorded.liveness is not None and not unrecorded.liveness.landed,
                 unrecorded.report())

        # ⛔ A base that cannot be read keeps the claim, rather than falling back to the default or
        # to a stale tracking ref. The tracking ref is planted holding the landed work, so a
        # reading that compared against it would answer landed.
        record_base(one, "feature/7-x", "release/gone")
        git(one, "update-ref", "refs/remotes/origin/release/gone", "refs/remotes/origin/release/x")
        try:
            unread_status = status(one, "feature/7-x", "origin", tree_dir=trees_dir)
        finally:
            record_base(one, "feature/7-x", "release/x")
            git(one, "update-ref", "-d", "refs/remotes/origin/release/gone")
        suite.ok("⛔ a recorded base the remote cannot answer for reads not landed, and says why",
                 unread_status.liveness is not None and not unread_status.liveness.landed
                 and any("could not be read" in u and "release/gone" in u
                         for u in unread_status.liveness.unestablished),
                 unread_status.report())

        import prune  # noqa: PLC0415 -- the sweep imports this module, so it is read here

        def no_occupants(_path: str) -> list[tuple[int, str]]:
            return []

        swept = prune.sweep(one, [], "never", tree_dir=trees_dir, occupants=no_occupants,
                            only="feature/7-x")
        suite.ok("⛔ and the sweep reaps its tree",
                 [os.path.realpath(v.path) for v in swept.removed] == [os.path.realpath(seven)]
                 and not seven.exists(),
                 swept.report())
        suite.ok("and the record goes with the local branch, outliving no claim",
                 recorded_base(one, "feature/7-x") is None,
                 str(recorded_base(one, "feature/7-x")))

        # The planted violation: the derivation as it stood before, which never consulted the
        # grouping. The check above has to read it as wrong, or it holds nothing.
        def no_grouping_ref(
            skills_root: str | Path, value: str, grouping: str | None = None
        ) -> str | None:
            return None

        kept_ref = grouping_ref
        _replace("grouping_ref", no_grouping_ref)
        try:
            started("70", "--grouping-value", "x")
        finally:
            _replace("grouping_ref", kept_ref)
        suite.ok("and a derivation ignoring the grouping is read as the wrong base",
                 head_of("70") == main_tip != tip, head_of("70"))

        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            code = main(["integration-branch", "--repo-root", one, "--skills-root", one,
                         "--grouping-value", "x"])
        suite.ok("⛔ the pull-request base a finishing role asks for is the same branch",
                 code == 0 and printed.getvalue().strip() == "release/x", printed.getvalue())

        code, out, err = started("9", "--grouping-value", "y")
        suite.ok("⛔ a grouping branch absent from the remote refuses, never falling back",
                 code == 1 and "`release/y`" in err and not published_at("9")
                 and not (Path(trees_dir) / "9-x").exists(), out + err)

        print("\n§ 4.8's `ref_absent: default`: a value with no branch on the remote takes the default:")
        stated.write_text(example.replace(prefixed, prefixed + "    ref_absent: default\n", 1))

        def based(*extra: str) -> tuple[int, str, str]:
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = main(["integration-branch", "--repo-root", one, "--skills-root", one,
                             *extra])
            return code, out.getvalue().strip(), err.getvalue()

        code, out, err = started("11", "--grouping-value", "y")
        suite.ok("⛔ a value whose branch the remote does not hold is cut from the default",
                 code == 0 and head_of("11") == main_tip, out + err)
        suite.ok("⛔ and the start names the absent ref and the default it took",
                 "`release/y` is absent on `origin`" in out and "default `main`" in out, out)
        # The squash landing above moved `release/x`, so its tip is read from the remote again.
        x_tip = git(origin, "rev-parse", "refs/heads/release/x").stdout.strip()
        code, out, err = started("12", "--grouping-value", "x")
        suite.ok("⛔ a value whose branch the remote holds is still cut from that branch",
                 code == 0 and head_of("12") == x_tip, out + err)
        x_code, x_base, _ = based("--grouping-value", "x")
        y_code, y_base, _ = based("--grouping-value", "y")
        suite.ok("⛔ the pull-request base follows each: the branch, or the default",
                 (x_code, x_base, y_code, y_base) == (0, "release/x", 0, "main"),
                 f"{x_code} {x_base} {y_code} {y_base}")

        # ⛔ Read on the remote, not in the clone: `one` never fetched `release/z`.
        git(two, "checkout", "--quiet", "-b", "release/z", "main")
        git(two, "push", "--quiet", "origin", "release/z")
        z_tip = git(two, "rev-parse", "HEAD").stdout.strip()
        code, out, err = started("13", "--grouping-value", "z")
        suite.ok("⛔ a branch on the remote this clone never fetched is still the base",
                 code == 0 and head_of("13") == z_tip
                 and recorded_base(one, "feature/13-x") == "release/z", out + err)

        # ⛔ A remote that cannot be read refuses, never taking the default.
        url = git(one, "remote", "get-url", "origin").stdout.strip()
        git(one, "remote", "set-url", "origin", str(Path(tmp) / "no-such-remote"))
        try:
            code, out, err = started("14", "--grouping-value", "y")
        finally:
            git(one, "remote", "set-url", "origin", url)
        suite.ok("⛔ a remote that could not be read refuses, cutting nothing",
                 code == 1 and "could not be read" in err and "`release/y`" in err
                 and not published_at("14") and not _local_branch(one, "feature/14-x")
                 and not (Path(trees_dir) / "14-x").exists(), out + err)

        print("\n§ 10: a later value started while an earlier open value has no branch either:")
        record_at = example.index("\n  record:\n")
        record_end = example.index("\n  revisit_when:", record_at)
        ordered = (
            example[:record_at]
            + '\n  record:\n    carrier: grouping\n    grouping: grouping\n    order: stated\n'
            + '    sequence: ["v1", "v2"]\n    dir: "<a directory outside every tree>"'
            + example[record_end:]
        )
        stated.write_text(ordered.replace(prefixed, prefixed + "    ref_absent: default\n", 1))
        code, out, err = started("15", "--grouping-value", "v2")
        suite.ok("⛔ starting v2 with v1 earlier and unbranched stops before any claim ref",
                 code == 1 and "'v1'" in err and "earlier than 'v2'" in err
                 and "--earlier-on-default" in err and not published_at("15")
                 and not (Path(trees_dir) / "15-x").exists(), out + err)
        suite.ok("and says the open values went unread where the tracker lists none",
                 "went unread" in err, err)
        code, out, err = started("16", "--grouping-value", "v2", "--earlier-on-default")
        suite.ok("⛔ the person's answer to go on takes the claim on the default",
                 code == 0 and head_of("16") == main_tip, out + err)
        code, out, err = started("17", "--grouping-value", "v1")
        suite.ok("the earliest value in the order is started with nothing to stop it",
                 code == 0 and head_of("17") == main_tip, out + err)
        private_at = ordered.index("\nprivate:\n")
        private_end = ordered.index("\nloop_exempt:", private_at)
        kept_private = (
            ordered[:private_at]
            + '\nprivate:\n  carrier: file\n  source: ".claude/mjolnir.private.yaml"\n'
            + "  keys:\n    - ordering.record.dir\n"
            + ordered[private_end:]
        ).replace('\n    dir: "<a directory outside every tree>"', "", 1)
        if '    dir: "<a directory outside every tree>"' in kept_private:
            raise ClaimError("the fixture's record no longer states the dir the case moves out")
        stated.write_text(kept_private.replace(prefixed, prefixed + "    ref_absent: default\n", 1))
        code, out, err = started("20", "--grouping-value", "v2")
        suite.ok("⛔ a record whose `dir` the private layer resolves reads its order, never a "
                 "refused block, and stops v2 on v1 the same way",
                 code == 1 and "'v1'" in err and "earlier than 'v2'" in err
                 and "--earlier-on-default" in err and "ConfigError" not in err
                 and not published_at("20") and not (Path(trees_dir) / "20-x").exists(),
                 out + err)
        stated.write_text(ordered.replace(prefixed, prefixed + "    ref_absent: default\n", 1))

        def only_v2_open(_configuration: config.Config, _grouping: str | None) -> list[str]:
            return ["v2"]

        kept_open = _open_values
        setattr(this_module, "_open_values", only_v2_open)
        try:
            code, out, err = started("18", "--grouping-value", "v2")
        finally:
            setattr(this_module, "_open_values", kept_open)
        suite.ok("⛔ an earlier value the tracker lists closed stops nothing",
                 code == 0 and head_of("18") == main_tip, out + err)
        print("\n§ 38: a start while a rules file at the base is over its ceiling:")
        import config as reader  # noqa: PLC0415 -- the fixture's own reading of the example
        import rules_files  # noqa: PLC0415 -- the reading `take` asks

        before_rules = stated.read_text()
        parsed = reader.as_block(reader._load_yaml(before_rules, "the fixture"))
        over_text = rules_files.OLD

        def ceiling(value: int | None) -> None:
            facet = reader.as_block(parsed["documents"])
            facet.pop("rules_files", None)
            if value is not None:
                facet["rules_files"] = {"ceiling": value}
            stated.write_text(reader._dump_yaml(parsed))

        def land_files(files: dict[str, str | None]) -> None:
            """Another clone lands `files` on the base, so this one's own copy of it is stale."""
            git(two, "fetch", "--quiet", "origin")
            git(two, "checkout", "--quiet", "-B", "main", "origin/main")
            for path, text in files.items():
                at = Path(two) / path
                at.parent.mkdir(parents=True, exist_ok=True)
                if text is not None:
                    at.write_text(text)
            git(two, "add", "-A")
            git(two, "commit", "--quiet", "-m", "a landing")
            git(two, "push", "--quiet", "origin", "main")

        def untouched(number: str) -> bool:
            return (not published_at(number) and not _local_branch(one, f"feature/{number}-x")
                    and not (Path(trees_dir) / f"{number}-x").exists())

        ceiling(900)
        code, out, err = started("30", "--rules-split")
        suite.ok("⛔ the split flag is refused while no rules file is over",
                 code == 1 and "Take the item without the flag" in err and untouched("30"),
                 out + err)
        code, out, err = started("31")
        held_before = code == 0
        land_files({"CLAUDE.md": over_text})
        code, out, err = started("32")
        suite.ok("⛔ over a stated ceiling the start is refused before any ref, tree or tracker "
                 "write, naming the file, its size, the ceiling, the sections and the route",
                 code == 1 and untouched("32") and all(part in err for part in (
                     "`CLAUDE.md`", str(len(over_text)), "900", "stated", "CLAUDE.md#build",
                     rules_files.SPLIT_FLAG, "next candidate")) and "assignee:" not in out,
                 out + err)
        suite.ok("⛔ an item claimed before the file grew reads as held, with its base, unstopped",
                 held_before and status(one, "feature/31-x").taken
                 and base_branch(one, "origin", "feature/31-x")[0] == "main", err)
        code, out, err = started("33", "--rules-split")
        suite.ok("⛔ the split itself is started over the ceiling, and its branch is marked",
                 code == 0 and bool(published_at("33")) and "this claim splits a file" in out
                 and git(one, "config", "--get",
                         f"branch.feature/33-x.{rules_files.MARK_KEY}").stdout.strip() == "true",
                 out + err)
        land_files({path: text for path, text in rules_files._split_of(over_text).items()})
        code, out, err = started("34")
        suite.ok("⛔ once the split has landed the next ordinary start is admitted, this "
                 "checkout's own base still holding the old file",
                 code == 0 and bool(published_at("34")), out + err)
        ceiling(None)
        default = rules_files._default_ceiling()
        land_files({"CLAUDE.md": "x" * (default + 1)})
        code, out, err = started("35")
        suite.ok("⛔ a project stating no ceiling is refused on the default, and told it is one",
                 code == 1 and untouched("35") and str(default) in err and "defaulted" in err,
                 out + err)
        ceiling(900)
        reader.as_block(parsed["documents"])["budget"] = {
            "chars_per_token": 1, "always_loaded": {
                "frontmatter": ["skills/*.md"], "rules": ["CLAUDE.md"], "commands": [],
                "tokens": 5}}
        stated.write_text(reader._dump_yaml(parsed))
        land_files({"CLAUDE.md": "short\n",
                "skills/a.md": "---\ndescription: " + "d" * 4000 + "\n---\n" + "b" * 9000})
        code, out, err = started("36")
        suite.ok("⛔ a total over `always_loaded.tokens` through frontmatter, and a long skill "
                 "body, refuse nothing", code == 0 and bool(published_at("36")), out + err)
        (Path(two) / "CLAUDE.md").write_bytes(b"\xff\xfe\xff")
        land_files({})
        code, out, err = started("37")
        suite.ok("⛔ a rules file that does not decode is said unread, and refuses no start",
                 code == 0 and bool(published_at("37")) and "went unread" in out, out + err)
        land_files({"CLAUDE.md": "short\n"})
        stated.write_text(before_rules)

        git(two, "checkout", "--quiet", "-b", "release/v1", "main")
        git(two, "push", "--quiet", "origin", "release/v1")
        code, out, err = started("19", "--grouping-value", "v2")
        suite.ok("⛔ and once v1 is branched, v2 is started on the default with no stop",
                 code == 0 and head_of("19") == main_tip, out + err)
        stated.write_text(example.replace(prefixed, prefixed + "    ref_absent: default\n", 1))

        printed = io.StringIO()
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(io.StringIO()):
            code = main(["release", "--repo-root", one, "--skills-root", one,
                         "--branch", "release/x"])
        suite.ok("⛔ a release pointed at a version's branch is refused, and the branch is kept",
                 code == 1 and bool(git(origin, "rev-parse", "--verify", "--quiet",
                                        "refs/heads/release/x", check=False).stdout.strip()),
                 printed.getvalue())

        # ⛔ The branch created mid-flight: claim 11 was cut from the default for `y`.
        git(two, "checkout", "--quiet", "-b", "release/y", "main")
        git(two, "push", "--quiet", "origin", "release/y")
        code, out, err = based("--grouping-value", "y", "--branch", "feature/11-x")
        suite.ok("⛔ a release branch created after the claim stops the base, naming both",
                 code == 1 and "`main`" in err and "`release/y`" in err
                 and "another checkout" in err, out + err)
        t_code, t_base, t_err = based("--grouping-value", "x", "--branch", "feature/12-x")
        suite.ok("and a claim cut from the branch it still derives passes",
                 (t_code, t_base) == (0, "release/x"), f"{t_code} {t_base} {t_err}")
        stated.write_text(example)

        code, out, err = started("10")
        suite.ok("an item handing no grouping value is cut from the remote's default",
                 code == 0 and head_of("10") == main_tip, out + err)
        suite.ok("⛔ and records no base, so its landed reading is taken as it always was",
                 recorded_base(one, "feature/10-x") is None, str(recorded_base(one, "feature/10-x")))

        # ⚠️ The example's corpus is read at the grouping's ref and so requires the prefix; the
        # project under test here states neither, which is the configuration the default arm is for.
        # A fit step reading that corpus is refused once no corpus is kept (§ 52), so it is skipped.
        corpus = example.index("\nspec_corpus:\n")
        unprefixed = (
            example[:corpus]
            + "\nspec_corpus:\n  carrier: none\n  absent_reason: a fixture keeping no corpus\n"
            + example[example.index("\nbuilt_check:", corpus):]
        ).replace("\n  corpus: read\n", "\n  corpus: skip\n", 1)
        stated.write_text(unprefixed.replace(prefixed, "", 1))
        code, out, err = started("8", "--grouping-value", "x")
        suite.ok("⛔ a grouping stating no ref_prefix keeps the remote's default",
                 code == 0 and head_of("8") == main_tip, out + err)
        suite.ok("⛔ and records no base either",
                 recorded_base(one, "feature/8-x") is None, str(recorded_base(one, "feature/8-x")))

    _hold_assignee(suite)
    _hold_status(suite)
    _hold_identifier(suite)
    _hold_person_route(suite)
    _hold_tracker_reading(suite)
    _hold_attempts(suite)
    _hold_copied_worlds(suite)
    _hold_throttled_reads(suite)

    print()
    if suite.failures:
        print(f"{suite.failures} check(s) failed.")
        return 1
    print("every check passed, each having been shown it can fail.")
    return 0


def _refuses(root: str | Path, branch: str, tree: str) -> bool:
    try:
        take(root, branch, tree)
    except ClaimError:
        return True
    return False


def _refuses_item(
    root: str, branch: str, tree: str, *, _item_precheck: bool = True, _item_postcheck: bool = True
) -> bool:
    """A refusal with one of the item guard's two arms planted away."""
    try:
        take(root, branch, tree, _item_precheck=_item_precheck, _item_postcheck=_item_postcheck)
    except ClaimError:
        return True
    return False


def _raises(call: Callable[[], object]) -> bool:
    try:
        call()
    except ClaimError:
        return True
    return False


def _message(call: Callable[[], object]) -> str | None:
    """The refusal's text, for an assertion about what a refusal *says* rather than that it fired.

    ⚠️ A guard that refuses without naming the cost is half a guard here: the sibling arm's whole
    remedy is a person deciding, and they cannot decide from the word "refused".
    """
    try:
        call()
    except ClaimError as exc:
        return str(exc)
    return None


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, self_test))
