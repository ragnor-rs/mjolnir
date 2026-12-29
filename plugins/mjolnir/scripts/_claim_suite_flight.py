from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _claim_suite as claims  # noqa: E402
import claim  # noqa: E402
from _claim_suite import (  # noqa: E402
    _fake_tracker, _free_item, _replace, _standing_outside, _status_project, Suite,
)
from _git_refs import (  # noqa: E402
    ClaimError, REFS_PREFIX, _local_branch, git, merged_with_commit, record_base,
    remote_ref_sha,
)
from _test_fixtures import _bare_world  # noqa: E402
from claim import (  # noqa: E402
    ASSIGNEE_LINE, AUTHENTICATED, FLIGHT_CITATION, FLIGHT_LINE, HELD_UNREAD, Holder,
    InFlightAnswer, Liveness, NOTHING_HELD, NO_ITEM_CITATION, STATUS_LINE, Status,
    _load_tracker_port, _own_standing_claim, claim_roots, in_flight_answer, main, read_liveness,
    recorded_run, status, status_for_item, step_back_released, take, tree_at,
)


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


def _hold_flight(suite: Suite) -> None:
    _hold_session_holder(suite)
    _hold_in_flight(suite)


def self_test() -> int:
    return claims.held(_hold_flight)


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, self_test))
