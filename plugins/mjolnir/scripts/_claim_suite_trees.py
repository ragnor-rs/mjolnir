from __future__ import annotations

import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _claim_suite as claims  # noqa: E402
import claim  # noqa: E402
from _claim_suite import _message, _raises, Suite  # noqa: E402
from _git_refs import (  # noqa: E402
    ClaimError, REFS_PREFIX, _local_branch, a_work_tree, git, remote_ref_sha,
)
from _test_fixtures import _bare_world  # noqa: E402
from claim import (  # noqa: E402
    BeforeRemoval, StackLeft, _refuse_occupied, claim_free, foreign_occupants, keep_resource,
    kept_by_person, kept_path, main, process_in, release, resources_listed, standing_in,
    stated_before_removal, status, status_for_item, take, tree_for_branch, tree_holds,
)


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


def _hold_trees(suite: Suite) -> None:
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


def self_test() -> int:
    return claims.held(_hold_trees)


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, self_test))
