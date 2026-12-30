#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from unittest import mock

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _base_conflict as conflict  # noqa: E402
import _commit_tree as commit_tree  # noqa: E402
import _git_refs as git_refs  # noqa: E402
import _undisturbed as undisturbed  # noqa: E402
import holder  # noqa: E402
from _planted_bases import (  # noqa: E402
    FAST, WORK, Check, Planted, as_it_stood, committed, git, no_host, written,
)
from _values import Block  # noqa: E402

ANOTHER = "feature/2-another"
MINE, OTHERS = "a-session", "another-session"


def is_ours(place: commit_tree.Place | None) -> bool:
    return place is not None and place.ours


def self_test() -> int:
    failed: list[str] = []
    ran = 0

    def check(name: str, ok: bool, detail: object = "") -> None:
        nonlocal ran
        ran += 1
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f" — {detail}"))
        if not ok:
            failed.append(name)

    with tempfile.TemporaryDirectory(prefix="mjolnir-base-suite-") as scratch, \
            mock.patch.object(git_refs, "merged_with_commit", no_host()):
        readings(check, scratch)
        landings(check, scratch)
        unread(check, scratch)
        sharing(check, scratch)
        endings(check, scratch)
        trees(check, scratch)
    print(f"{ran - len(failed)} of {ran} base conflict cases passed.")
    return 1 if failed else 0


def readings(check: Check, scratch: str) -> None:
    here = Planted(scratch, "committed")
    committed(here.mine, "shared.txt", "one\nmine\nthree\n")
    check("a base that did not move is clean", here.read().state == conflict.CLEAN, here.read())
    here.moves("beside.txt", "beside, moved\n")
    check("a branch that is only behind is clean", here.read().state == conflict.CLEAN, here.read())
    moved = here.moves("shared.txt", "one\ntheirs\nthree\n")
    git(here.mine, "fetch", "-q", "origin")
    before = as_it_stood(here.mine)
    one = here.read()
    check("a conflict in committed work is read, with the file and the base's commit",
          one.state == conflict.CONFLICTING and one.files == ("shared.txt",)
          and one.base_commit == moved and one.base == "main" and one.branch == WORK, one)
    check("the message names the branch, the base, its commit, the file and the rule",
          all(part in conflict.said(one) for part in (
              WORK, "`main`", moved[:12], "shared.txt", "Nothing failed", conflict.CITATION)),
          conflict.said(one))
    check("the tree, the index, the objects and the refs are as they were",
          as_it_stood(here.mine) == before)
    check("the same conflict is read for the commit, where no tree is given",
          here.read("HEAD").files == ("shared.txt",), here.read("HEAD"))
    git(here.mine, "config", "user.name", "A Writer")
    git(here.mine, "config", "user.email", "a@localhost")
    merging = subprocess.run(["git", "-C", here.mine, "merge", "origin/main"],
                             capture_output=True, text=True, check=False)
    check("a merge in progress is not read", merging.returncode != 0
          and here.read().state == conflict.NOT_READ, here.read())
    committed(here.mine, "shared.txt", "one\nmine and theirs\nthree\n")
    check("the merge committed is clean", here.read().state == conflict.CLEAN, here.read())
    here.moves("shared.txt", "one\ntheirs again\nthree\n")
    check("a base that moved again after the merge conflicts again",
          here.read().files == ("shared.txt",), here.read())

    here = Planted(scratch, "uncommitted")
    written(here.mine, "shared.txt", "one\nedited\nthree\n")
    written(here.mine, "new.txt", "mine\n")
    here.moves("shared.txt", "one\ntheirs\nthree\n")
    here.moves("new.txt", "theirs\n")
    git(here.mine, "fetch", "-q", "origin")
    before = as_it_stood(here.mine)
    one = here.read()
    check("a conflict in an edit and in a new file, neither committed, is read",
          one.files == ("new.txt", "shared.txt"), one)
    check("and the tree, the index, the objects and the refs are as they were",
          as_it_stood(here.mine) == before)
    check("the commit alone does not conflict", here.read("HEAD").state == conflict.CLEAN)
    git(here.mine, "add", "new.txt")
    before = as_it_stood(here.mine)
    check("a staged file stays staged, and is read", here.read().files == ("new.txt", "shared.txt")
          and as_it_stood(here.mine) == before)

    git(here.other, "checkout", "-q", "main")
    check("the base itself is not read",
          conflict.read(here.other).state == conflict.NOT_READ, conflict.read(here.other))
    git(here.other, "checkout", "-q", "-b", "release/1")
    check("a branch work merges into is not read",
          conflict.read(here.other, protected=["release/*"]).state == conflict.NOT_READ)
    git(here.other, "checkout", "-q", "--detach")
    check("no branch is not read", conflict.read(here.other).state == conflict.NOT_READ)
    git(here.other, "checkout", "-q", "-b", "alone")
    git(here.other, "remote", "remove", "origin")
    check("a repository with no remote is not read",
          conflict.read(here.other).state == conflict.NOT_READ)


def landings(check: Check, scratch: str) -> None:
    here = Planted(scratch, "landed")
    mine = committed(here.mine, "shared.txt", "one\nmine\nthree\n")
    here.moves("shared.txt", "one\nmine\nthree\n")
    here.moves("shared.txt", "one\nchanged after the landing\nthree\n")
    asked: list[str] = []

    def host(_root: str, _branch: str, _seconds: float, _remote: str = "origin",
             revision: str = "HEAD") -> tuple[bool | None, str]:
        asked.append(revision)
        return revision == mine, ""

    with mock.patch.object(git_refs, "merged_with_commit", host):
        one = here.read()
        check("a branch landed as a squash is not read as conflicting",
              one.state == conflict.NOT_READ and "landed" in one.why, one)
        conflict.read(here.mine)
        conflict.read(here.mine)
        check("the host is asked once for one pair of commits", len(asked) == 1, asked)
        committed(here.mine, "shared.txt", "one\nmine, after it landed\nthree\n")
        check("a commit made after the landing is read",
              here.read().state == conflict.CONFLICTING, here.read())
    with mock.patch.object(git_refs, "merged_with_commit", no_host(None, "the host is away")):
        one = here.read()
        check("a landing that could not be read is unread, never a conflict",
              one.state == conflict.UNREAD and "the host is away" in one.why, one)


def unread(check: Check, scratch: str) -> None:
    here = Planted(scratch, "unread")
    committed(here.mine, "shared.txt", "one\nmine\nthree\n")
    here.moves("shared.txt", "one\ntheirs\nthree\n")
    away = here.remote + ".away"
    os.rename(here.remote, away)
    one = here.read()
    check("a remote that is away is unread, and names it",
          one.state == conflict.UNREAD and "origin" in one.why, one)
    check("the message says that nothing was stopped",
          "Nothing was stopped" in conflict.said(one), conflict.said(one))
    os.rename(away, here.remote)
    git(here.mine, "config", f"branch.{WORK}.{git_refs.BASE_KEY}", "gone")
    one = here.read()
    check("a base branch the remote does not have is unread",
          one.state == conflict.UNREAD and "`gone`" in one.why, one)
    git(here.mine, "config", "--unset", f"branch.{WORK}.{git_refs.BASE_KEY}")
    real = conflict._git

    def older(root: str | Path, budget: conflict._Budget, *args: str,
              told: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        if args[0] == "merge-tree":
            return subprocess.CompletedProcess(args, 129, "", "usage: git merge-tree")
        return real(root, budget, *args, told=told)

    with mock.patch.object(conflict, "_git", older):
        one = here.read()
        check("a git that cannot try the merge is unread", one.state == conflict.UNREAD, one)
    check("a reading that has no time left is unread",
          here.read(seconds=0.0).state == conflict.UNREAD)


def sharing(check: Check, scratch: str) -> None:
    here = Planted(scratch, "sharing")
    committed(here.mine, "shared.txt", "one\nmine\nthree\n")
    here.moves("shared.txt", "one\ntheirs\nthree\n")
    here.fresh()
    listed: list[str] = []
    real = conflict._git

    def counting(root: str | Path, budget: conflict._Budget, *args: str,
                 told: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        if args[0] == "ls-remote":
            listed.append(str(root))
            time.sleep(0.3)
        return real(root, budget, *args, told=told)

    seen: list[conflict.Reading] = []
    with mock.patch.object(conflict, "_git", counting):
        both = [threading.Thread(target=lambda: seen.append(conflict.read(here.mine)))
                for _one in range(2)]
        for thread in both:
            thread.start()
        for thread in both:
            thread.join()
        check("two readers at once make one listing of the remote and read the same",
              len(listed) == 1 and [one.state for one in seen] == [conflict.CONFLICTING] * 2,
              f"{listed} {seen}")
        with mock.patch.object(conflict, "SHARED_FOR", 0.0):
            conflict.read(here.mine)
        check("a reading older than its time is taken again", len(listed) == 2, listed)


def endings(check: Check, scratch: str) -> None:
    here = Planted(scratch, "endings")
    committed(here.mine, "shared.txt", "one\nmine\nthree\n")
    before = signal.getsignal(conflict.SIGNAL)

    def reads() -> conflict.Reading:
        here.fresh()
        return conflict.read(here.mine)

    def held_until_the_conflict(moves: Callable[[], object]) -> tuple[conflict.Reading | None,
                                                                      float, int | None]:
        child = subprocess.Popen(["sleep", "20"], start_new_session=True)
        began = time.monotonic()
        try:
            with conflict.watching(reads, every=FAST):
                moves()
                child.wait(timeout=5)
        except conflict.Conflicts as ended:
            return ended.reading, time.monotonic() - began, child.poll()
        except subprocess.TimeoutExpired:
            return None, time.monotonic() - began, child.poll()
        finally:
            child.kill()
            child.wait()
        return None, time.monotonic() - began, child.poll()

    one, _took, _status = held_until_the_conflict(
        lambda: here.moves("beside.txt", "beside, moved\n"))
    check("a base that moves with no conflict ends nothing", one is None, one)
    one, took, _status = held_until_the_conflict(
        lambda: here.moves("shared.txt", "one\ntheirs\nthree\n"))
    check("a wait on a program is ended by the conflict", one is not None
          and one.files == ("shared.txt",) and took < 5, f"{one} {took}")
    check("the signal is answered as before once the work is over",
          signal.getsignal(conflict.SIGNAL) == before)

    begun: list[str] = []
    try:
        with conflict.watching(reads, every=FAST):
            begun.append("begun")
    except conflict.Conflicts:
        begun.append("refused")
    check("work on a branch already in conflict does not begin", begun == ["refused"], begun)

    clean = conflict.Reading(conflict.CLEAN)
    found = conflict.Reading(conflict.CONFLICTING, "", WORK, "main", "a" * 40, "b" * 40, ("one",))
    answers = [clean]
    with conflict.watching(lambda: answers.pop(0) if answers else found, every=FAST) as disarm:
        disarm()
        time.sleep(FAST * 3)
    check("once disarmed it ends nothing", True)

    def ending(work: Callable[[], object]) -> bool:
        first = [clean]
        try:
            with conflict.watching(lambda: first.pop(0) if first else found, every=FAST):
                work()
                time.sleep(FAST * 5)
        except conflict.Conflicts:
            return True
        return False

    def careless() -> None:
        try:
            time.sleep(FAST * 5)
        except Exception:  # noqa: BLE001
            pass

    check("work that swallows its own failures is ended all the same", ending(careless))
    held: list[str] = []

    def taken_hold_of() -> None:
        with undisturbed.undisturbed():
            time.sleep(FAST * 5)
            held.append("held")
        held.append("went on")

    check("a conflict waits until what was started is taken hold of, and ends the work then",
          ending(taken_hold_of) and held == ["held"], held)

    steps: list[str] = []

    def ended_already() -> None:
        with undisturbed.undisturbed() as hold:
            try:
                with hold.let_go():
                    raise TimeoutError
            finally:
                time.sleep(FAST * 5)
                steps.append("cleaned up")

    check("a conflict that arrives while an ended program is cleared away waits for that too",
          ending(ended_already) and steps == ["cleaned up"], steps)
    steps.clear()

    def held_outside() -> None:
        with undisturbed.undisturbed():
            with undisturbed.undisturbed() as hold, hold.let_go():
                time.sleep(FAST * 5)
                steps.append("inside")

    check("and a hold inside another lets nothing through the outer one",
          ending(held_outside) and steps == ["inside"], steps)

    sent, ready = signal.pthread_kill, threading.Event()

    def late(thread: int, number: int) -> None:
        ready.set()
        time.sleep(FAST)
        sent(thread, number)

    left: list[str] = []
    first = [clean]
    with mock.patch.object(signal, "pthread_kill", late):
        with conflict.watching(lambda: first.pop(0) if first else found, every=FAST) as disarm:
            ready.wait(10)
            disarm()
            left.append("cleaned up")
    check("a conflict that arrives as the work leaves does not cut its cleaning short",
          left == ["cleaned up"], left)

    def breaks() -> conflict.Reading:
        raise ValueError("the settings")

    said_of: list[str] = []
    with conflict.watching(breaks, every=FAST, told=said_of.append):
        pass
    check("a first reading that fails is unread, and the work begins",
          len(said_of) == 1 and "could not be read" in said_of[0], said_of)
    check("a merge is seen within a minute, a shared reading at its oldest and git's own time "
          "included", conflict.EVERY + conflict.SHARED_FOR <= 45 < 60,
          (conflict.EVERY, conflict.SHARED_FOR))

    said: list[str] = []
    away = conflict.Reading(conflict.UNREAD, "the remote is away")
    with conflict.watching(lambda: away, every=FAST, told=said.append):
        time.sleep(FAST * 4)
    check("an unread base ends nothing and is said once",
          len(said) == 1 and "the remote is away" in said[0], said)


def trees(check: Check, scratch: str) -> None:
    one = Planted(os.path.realpath(scratch), "trees")
    main = one.mine
    before = git(main, "rev-parse", "HEAD")
    git(main, "checkout", "-q", "-B", "main")
    tree, other = os.path.join(one.at, "tree"), os.path.join(one.at, "beside")
    git(main, "worktree", "add", "-q", tree, WORK)
    git(main, "worktree", "add", "-q", "-b", ANOTHER, other, "main")
    first = committed(tree, "a.txt", "one\n")
    second = committed(tree, "a.txt", "two\n")
    theirs = committed(other, "b.txt", "b\n")

    def found(commit: str, session: str = MINE, standing: str = main,
              protected: list[str] | None = None) -> commit_tree.Place | None:
        return commit_tree.of(main, commit, session=session, standing=standing,
                              protected=[*(protected or [])])

    def holds(at: str, session: str) -> None:
        record = holder.record_path(at)
        assert record is not None
        now = datetime.now(timezone.utc).isoformat()
        held: Block = {"session": session, "taken": now, "lease": now}
        record.write_text(json.dumps(held), encoding="utf-8")

    holds(tree, MINE)
    holds(other, OTHERS)
    ours = commit_tree.Place(tree, WORK, True)
    check("a commit is found on the branch of the tree this session holds",
          found(second) == ours, found(second))
    check("and so is one before it", found(first) == ours, found(first))
    check("one on another session's branch is not this session's",
          found(theirs) == commit_tree.Place(other, ANOTHER, False), found(theirs))
    check("nor is it from inside that tree", not is_ours(found(theirs, standing=other)))
    check("a session with no identity holds nothing another is recorded on",
          not is_ours(found(second, session="", standing=tree)))
    check("a commit both branches carry is read on the one this session holds",
          found(before) == ours, found(before))
    check("a commit on no branch here is on none", found("f" * 40) is None)
    check("nor is one on a protected branch alone",
          found(theirs, protected=[ANOTHER]) is None)
    record = holder.record_path(tree)
    assert record is not None
    record.unlink()
    check("with no holder recorded, the tree the call stands in is this session's",
          found(second, standing=os.path.join(tree)) == ours)
    check("and no other one is", not is_ours(found(second)))
    git(main, "checkout", "-q", "-b", "feature/3-alone")
    lone = committed(main, "c.txt", "c\n")
    check("the main checkout counts where the call stands in it",
          is_ours(found(lone, standing=main))
          and not is_ours(found(lone, standing=tree)))
    check("an ancestor is told from a commit that is none",
          commit_tree.carries(tree, first, second)
          and not commit_tree.carries(tree, second, first)
          and not commit_tree.carries(tree, "f" * 40, second))
    asked = git_refs.git

    def answer(root: str | Path, *args: str, check: bool = True, timeout: float | None = None
               ) -> subprocess.CompletedProcess[str]:
        if args[0] != broken[0]:
            return asked(root, *args, check=check, timeout=timeout)
        if broken[1] == "hangs":
            raise subprocess.TimeoutExpired([*args], timeout or 0)
        return subprocess.CompletedProcess([*args], 128, "", "fatal: a broken repository")

    for verb in ("worktree", "merge-base"):
        for how in ("hangs", "fails"):
            broken = (verb, how)
            with mock.patch.object(git_refs, "git", answer):
                try:
                    said = repr(found(second))
                except commit_tree.Unread as error:
                    said = f"unread: {error}"
            check(f"where `git {verb}` {how}, the commit's tree is unread and never none",
                  said.startswith("unread") and verb in said, said)


def main(argv: list[str]) -> int:
    if argv != ["--self-test"]:
        print("usage: _base_conflict_suite.py --self-test", file=sys.stderr)
        return 2
    return self_test()


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
