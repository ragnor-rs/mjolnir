from __future__ import annotations

import contextlib
import io
import os
import shlex
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Callable
from unittest import mock

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _claim_suite as claims  # noqa: E402
import claim  # noqa: E402
from _claim_suite import _message, Suite  # noqa: E402
from _git_refs import ClaimError, _local_branch, git, remote_ref_sha  # noqa: E402
from _test_fixtures import _bare_world  # noqa: E402
from claim import (  # noqa: E402
    BeforeRemoval, RESOURCE_UP_SECONDS, TEARDOWN_FLOOR_SECONDS, claim_free, foreign_occupants,
    main, place_giver, release, stated_before_removal, take,
)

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


def _hold_release(suite: Suite) -> None:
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


def self_test() -> int:
    return claims.held(_hold_release)


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, self_test))
