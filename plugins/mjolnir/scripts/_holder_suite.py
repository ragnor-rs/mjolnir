from __future__ import annotations

import contextlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Iterator, Mapping
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Protocol

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _read_only_commands as read_only  # noqa: E402
import holder  # noqa: E402
from _test_fixtures import plant_repository  # noqa: E402
from holder import (  # noqa: E402
    CLAIMED, CLAIM_NAME, CRASHED, ENDED, FREE, GUARDED_TOOLS, HANDED_OVER, HELD, HERE, HOLDS, HolderError, InFlight,
    LANDED, LEASE_SECONDS, NO_IDENTITY, OTHER, RECORD_NAME, SESSION_ENV, TAKEN_OVER, TOOK_OVER,
    UNCLAIMED, UNREAD, claimed, names_no_item, read_claim, tree_claim, write_claim,
    _block, _held_for, _list, _locked, _now, _stamp, _write, adopt, forget, goes_back, guard,
    guard_answer, hand_over, hook, identity, in_flight, item_of, mark_ended, read_record, record,
    record_path, records_from, refresh, require, sessions_path, standing, tree_of, unread,
    verdict, verdict_for_tree,
)

PLUGIN_ROOT = HERE.parent
CARRIER = PLUGIN_ROOT / "hooks" / "hooks.json"
SURFACE = PLUGIN_ROOT / "config" / "schema.md"
ANCHOR = "the-session-holding-a-claim"


def _registered(carrier: Path, event: str, matcher: str | None, arm: str) -> bool:
    """Whether the carrier registers `holder.py <arm>` on `event`, under `matcher` where named."""
    try:
        loaded: object = json.loads(carrier.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    for entry in _list(_block(_block(loaded).get("hooks")).get(event)):
        block = _block(entry)
        if matcher is not None and block.get("matcher") != matcher:
            continue
        for hook_entry in _list(block.get("hooks")):
            words = _list(_block(hook_entry).get("args"))
            if arm in words and any(
                    isinstance(w, str) and w.endswith("/holder.py") for w in words):
                return True
    return False


class _Stream:
    def __init__(self, text: str) -> None:
        self._text = text

    def read(self) -> str:
        return self._text


class Checker(Protocol):
    """What `self_test`'s `check` is, named for the sections that take it."""

    def __call__(self, label: str, held: bool, detail: str = "") -> None: ...


def _snapshot(directory: Path) -> dict[str, bytes]:
    return {str(p.relative_to(directory)): p.read_bytes()
            for p in sorted(directory.rglob("*")) if p.is_file() and not p.name.endswith(".lock")}


def _hold_writers(check: Checker) -> None:
    """Run every per-item store writer as B over A's claim: each refused, A's documents unchanged.

    Each writer runs as its own process, as a role runs it, with this shell's identity replaced
    and the stores under a scratch directory."""
    skills_root = str(PLUGIN_ROOT.parent.parent)
    with tempfile.TemporaryDirectory() as raw:
        scratch = Path(raw)
        temporary = scratch / "tmp"
        temporary.mkdir()
        main, tree = plant_repository(scratch)
        record(tree, "session-a")

        def run(session: str, script: str, *args: str) -> subprocess.CompletedProcess[str]:
            env = {**os.environ, SESSION_ENV: session, "TMPDIR": str(temporary)}
            if not session:
                env.pop(SESSION_ENV, None)
            return subprocess.run(
                [sys.executable, str(HERE / script), "--skills-root", skills_root, *args],
                capture_output=True, text=True, env=env, cwd=str(main), check=False)

        note = scratch / "note.json"
        note.write_text("{}\n", encoding="utf-8")
        searched = scratch / "searched.json"
        searched.write_text(
            '{"item": "7", "searched": {"where": ["every file"], "for": "a behaviour"}, "read": [], '
            '"updated": [], "new_behaviour": [], "found_none": true}', encoding="utf-8")
        common = ("--item", "7", "--root", str(main))
        writers: list[tuple[str, tuple[str, ...]]] = [
            ("research.py", ("draft", *common, "--name", "probe.md", "--text", "A's draft")),
            ("research.py", ("write", *common, "--kind", "research", "--file", str(note))),
            ("research.py", ("answer", *common, "--option", "one")),
            ("practices.py", ("keep", "--file", str(note), "--item", "7", "--root", str(main))),
            ("ledger.py", ("init", *common, "--criterion", "the first criterion")),
            ("ledger.py", ("iterate", *common)),
            ("qa.py", ("settle", *common, "--answer", "yes", "--record", "question",
                       "--by", "person")),
            ("product_documents.py", ("keep", *common, "--base", "HEAD", "--file",
                                      str(searched))),
        ]
        # A writes first wherever the writer accepts what it is handed, so there is something of
        # A's for B to overwrite.
        for script, args in writers:
            run("session-a", script, *args)
        records = main / ".git" / "mjolnir" / "records"

        def kept() -> dict[str, bytes]:
            # The run records under the temporary directory, and the item's records the clone
            # keeps in its git directory (§ 11).
            held = _snapshot(temporary)
            if records.is_dir():
                held.update({f"records/{name}": data for name, data in _snapshot(records).items()})
            return held

        before = kept()
        for script, args in writers:
            said = run("session-b", script, *args)
            refused = said.returncode != 0 and "another session" in said.stdout + said.stderr
            check(f"`{script} {args[0]}` run as B is refused, naming another session", refused,
                  (said.stdout + said.stderr)[-400:])
        check("⛔ and A's documents are byte-identical after every one", kept()
              == before and bool(before), f"{len(before)} file(s) before")
        for script, args in writers[:1] + writers[4:5]:
            said = run("", script, *args)
            refused = said.returncode != 0 and "no readable session identity" in (
                said.stdout + said.stderr)
            check(f"`{script} {args[0]}` with no identity is refused", refused,
                  (said.stdout + said.stderr)[-400:])
        said = run("session-a", *("ledger.py", "iterate", *common))
        check("A's own write still passes", said.returncode == 0, said.stdout + said.stderr)
        said = run("session-b", "ledger.py", "init", "--item", "8", "--root", str(main),
                   "--criterion", "c")
        check("an item no session holds passes for anyone", said.returncode == 0,
              said.stdout + said.stderr)


def _hold_race(check: Checker) -> None:
    """Two sessions meeting one end mark at once, each in its own thread: one takes it over.

    Under the lock the read is slowed, so the two overlap. Planted with the lock away, neither goes
    past its read before the other has read too, so both take it over whatever the machine's speed,
    which is the check reddening on what it claims to hold."""
    # The suite widens the window and plants the lock away through the module, and puts both back.
    module = holder
    original = read_record

    def slow(path: Path) -> dict[str, object] | None:
        held = original(path)
        time.sleep(0.2)
        return held

    both_read = threading.Barrier(2, timeout=60)

    def met(path: Path) -> dict[str, object] | None:
        held = original(path)
        if path.name == RECORD_NAME:
            both_read.wait()
        return held

    def race(main: Path) -> list[str]:
        kinds: list[str] = []
        guard_list = threading.Lock()

        def one(session: str) -> None:
            reading = verdict(main, "7", session)
            with guard_list:
                kinds.append(reading.kind)

        threads = [threading.Thread(target=one, args=(s,)) for s in ("session-c", "session-d")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        return sorted(kinds)

    locking = _locked
    setattr(module, "read_record", slow)
    try:
        for planted in (False, True):
            with tempfile.TemporaryDirectory() as raw:
                main, tree = plant_repository(Path(raw))
                setattr(module, "read_record", original)
                record(tree, "session-a")
                mark_ended("session-a", str(main))
                setattr(module, "read_record", met if planted else slow)
                if planted:
                    setattr(module, "_locked", _no_lock)
                kinds = race(main)
                setattr(module, "_locked", locking)
            if planted:
                check("with the lock planted away both take the claim over (so the lock is what "
                      "holds it)", kinds == [TAKEN_OVER, TAKEN_OVER], str(kinds))
            else:
                check("⛔ of two sessions meeting one end mark at once, exactly one takes it over",
                      kinds == sorted([OTHER, TAKEN_OVER]), str(kinds))
    finally:
        setattr(module, "read_record", original)
        setattr(module, "_locked", locking)


@contextlib.contextmanager
def _no_lock(_path: Path) -> Iterator[None]:
    yield


def _hold_standing(check: Checker) -> None:
    """What a session holds or has landed, read once its tree and its holder record are gone."""

    def read(session: str, root: Path) -> list[tuple[str, str]]:
        return [(one.item, one.state) for one in standing(session, [root])]

    def git(root: Path, *args: str) -> None:
        subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True)

    with tempfile.TemporaryDirectory() as raw:
        main, tree = plant_repository(Path(raw))
        a, b = "session-a", "session-b"
        check("a session that took nothing stands on nothing", read(a, main) == [])
        record(tree, a)
        check("a claim taken reads held, from the main checkout", read(a, main) == [("7", HELD)],
              str(read(a, main)))
        git(tree, "checkout", "-q", "--detach")
        check("⛔ and while its tree's HEAD is detached, as in a rebase, it is still held",
              read(a, main) == [("7", HELD)], str(read(a, main)))
        git(tree, "checkout", "-q", "feature/7-x")
        kept = sessions_path(main, a)
        text = kept.read_text(encoding="utf-8") if kept else ""
        if kept:
            kept.unlink()
        check("a holder record with no entry beside it reads held too",
              read(a, main) == [("7", HELD)], str(read(a, main)))
        git(main, "worktree", "remove", "--force", str(tree))
        check("with the session's entry planted away, a tree gone reads as nothing (so the entry is "
              "what the landing is read off)", read(a, main) == [])
        if kept:
            kept.write_text(text, encoding="utf-8")
        check("⛔ with it, the item reads landed once its tree is gone",
              read(a, main) == [("7", LANDED)], str(read(a, main)))
        tree.mkdir(parents=True)
        check("and a directory left behind where the tree stood changes nothing",
              read(a, main) == [("7", LANDED)], str(read(a, main)))
        tree.rmdir()
        check("another session reads nothing of it", read(b, main) == [])
        git(main, "worktree", "add", "-q", str(tree), "feature/7-x")
        record(tree, a)
        check("the item taken again reads held again", read(a, main) == [("7", HELD)],
              str(read(a, main)))
        keyed_branch = "feature/KEY-9-y"
        keyed = item_of(keyed_branch)
        other = tree.parent / keyed_branch.rsplit("/", 1)[-1]
        git(main, "worktree", "add", "-q", str(other), "-b", keyed_branch)
        record(other, a)
        git(main, "worktree", "remove", "--force", str(other))
        check("a keyed item is read, and the held one comes before the landed one",
              read(a, main) == [("7", HELD), (keyed, LANDED)], str(read(a, main)))
        mark_ended(a, main)
        verdict(main, "7", b)
        check("⛔ once another session took the claim over it is that session's and not this one's",
              read(a, main) == [(keyed, LANDED)] and read(b, main) == [("7", HELD)],
              f"{read(a, main)} {read(b, main)}")
        git(main, "worktree", "remove", "--force", str(tree))
        check("and its landing is the second session's alone",
              read(a, main) == [(keyed, LANDED)] and read(b, main) == [("7", LANDED)],
              f"{read(a, main)} {read(b, main)}")
        again = sessions_path(main, "session-d")
        if again:
            taken: list[object] = [
                {"item": item, "branch": branch, "tree": str(tree.parent / "gone"), "taken": day}
                for item, branch, day in (("7", "feature/7-x", "2026-01-01"),
                                          ("8", "feature/8-x", "2026-01-02"),
                                          ("7", "feature/7-again", "2026-01-03"))]
            _write(again, {"session": "session-d", "claims": taken})
        check("an item landed twice stands as it was last taken, ahead of one landed between",
              read("session-d", main) == [("7", LANDED), ("8", LANDED)], str(read("session-d", main)))
        check("a readable record is not reported unread", unread("session-d", [main]) is None)
        if again:
            again.write_text("{", encoding="utf-8")
        check("⛔ and a damaged one is", unread("session-d", [main]) == again)
        check("a claim given up is forgotten", forget(main, "feature/7-x") == 1
              and read(b, main) == [])
        check("a session id is made safe as a file name",
              str(sessions_path(main, "../../x")).endswith("/mjolnir/sessions/______x.json"),
              str(sessions_path(main, "../../x")))
        check("a branch that is no claim names no item",
              [item_of(one) for one in ("chore/bump-3-deps", "feature/12-x", "main")]
              == ["", "12", ""] and keyed == "-".join(("KEY", "9")), keyed)


def _hold_claim_mark(check: Checker) -> None:
    def git(root: Path, *args: str) -> None:
        subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True)

    with tempfile.TemporaryDirectory() as raw:
        main, tree = plant_repository(Path(raw))
        at = record_path(tree)
        if at is None:
            check("the fixture's record is where it is read", False)
            return
        mark = at.with_name(CLAIM_NAME)
        check("⛔ a tree with neither record is unclaimed", claimed(at) == UNCLAIMED)
        check("and the claim is read for a path in it, with its main checkout",
              tree_claim(tree / "a", main) == (tree.resolve(), main.resolve(), UNCLAIMED),
              str(tree_claim(tree / "a", main)))
        check("the main checkout is no claimed tree", tree_claim(main, main) is None)
        with tempfile.TemporaryDirectory() as elsewhere:
            other, _ = plant_repository(Path(elsewhere))
            check("nor is a tree of another repository", tree_claim(tree, other) is None)
        write_claim(tree, "chore/notes", None)
        check("⛔ the claim's own record alone is a claim, no holder recorded",
              claimed(at) == CLAIMED and names_no_item(read_claim(tree)))
        mark.unlink()
        at.write_text("{", encoding="utf-8")
        check("⛔ a record that is there and does not parse is a claim", claimed(at) == CLAIMED)
        at.unlink()
        mark.symlink_to(mark.name)
        check("⛔ one that cannot be looked at is unread, never unclaimed", claimed(at) == UNREAD)
        mark.unlink()
        check("⛔ and so is a metadata directory that is not there",
              claimed(at.parent / "gone" / RECORD_NAME) == UNREAD)

        a, b = "session-a", "session-b"
        places = {"notes": "chore/notes", "2026-notes": "chore/2026-notes"}
        for leaf, branch in places.items():
            place = tree.parent / leaf
            git(main, "worktree", "add", "-q", str(place), "-b", branch)
            write_claim(place, branch, None)
            record(place, a)
            held = in_flight(a, main)
            told = (branch, str(place.resolve()))
            check(f"⛔ a claim on no item in `{leaf}` is named as one, and nothing is unread",
                  held.held == [] and held.unread == [] and told in held.without_item, str(held))
            check(f"⛔ and `{leaf}` stands on no item", standing(a, [main]) == [],
                  str(standing(a, [main])))
            git(place, "checkout", "-q", "--detach")
            held = in_flight(a, main)
            check(f"⛔ with its HEAD detached `{leaf}` is still named by its branch",
                  held.held == [] and told in held.without_item, str(held))
        check("and none of them is another session's", in_flight(b, main) == InFlight([], [], {}))
        taken_over = tree.parent / "2026-notes"
        mark_ended(a, taken_over)
        c = "session-c"
        took = verdict_for_tree(taken_over, c)
        held = in_flight(c, main)
        check("⛔ a session taking over a claim on no item is told it has none",
              took.kind == TAKEN_OVER and held.held == [] and held.unread == []
              and held.without_item == (("chore/2026-notes", str(taken_over.resolve())),),
              f"{took} {held}")
        check("⛔ and no item is recorded for it", standing(c, [main]) == [],
              str(standing(c, [main])))
        write_claim(tree, "feature/7-x", "7")
        record(tree, b)
        check("a claim that names its item is held on that item",
              [one.item for one in in_flight(b, main).held] == ["7"]
              and in_flight(b, main).without_item == ())
        git(tree, "checkout", "-q", "-b", "chore/by-hand")
        check("whatever branch its tree is moved to",
              [one.item for one in in_flight(b, main).held] == ["7"], str(in_flight(b, main)))


def _hold_in_flight(check: Checker) -> None:
    """What a session holds before it takes another item, each silence of `standing` said here."""

    def read(session: str, root: Path) -> list[str]:
        return [one.item for one in in_flight(session, root).held]

    def git(root: Path, *args: str) -> None:
        subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True)

    with tempfile.TemporaryDirectory() as raw:
        main, tree = plant_repository(Path(raw))
        a, b = "session-a", "session-b"
        nothing = in_flight(a, main)
        check("a session that took nothing holds nothing, and nothing went unread",
              nothing.held == [] and nothing.unread == [], str(nothing))
        record(tree, a)
        check("a claim taken is in flight for its session", read(a, main) == ["7"])
        check("⛔ and never for another session", in_flight(b, main) == InFlight([], [], {}),
              str(in_flight(b, main)))
        nameless = in_flight("", main)
        check("⛔ no readable identity is unread and never nothing, where `standing` says nothing",
              standing("", [main]) == [] and nameless.held == []
              and any(SESSION_ENV in line for line in nameless.unread), str(nameless))

        path, kept = record_path(tree), sessions_path(main, a)
        if path is None or kept is None:
            check("the fixture's records are where they are read", False)
            return
        whole, entry = path.read_text(encoding="utf-8"), kept.read_text(encoding="utf-8")
        path.write_text("{", encoding="utf-8")
        broken = in_flight(a, main)
        check("⛔ a damaged holder record beside this session's entry is held, where `standing` "
              "reads it landed", [one.state for one in standing(a, [main])] == [LANDED]
              and [one.item for one in broken.held] == ["7"]
              and any("7-x" in line for line in broken.unread), str(broken))
        stranger = in_flight(b, main)
        check("⛔ for a session with no entry for it, it is unread and never held",
              stranger.held == [] and any("7-x" in line for line in stranger.unread),
              str(stranger))
        path.write_text(whole, encoding="utf-8")

        kept.write_text("{", encoding="utf-8")
        torn = in_flight(a, main)
        check("a damaged record of what the session took is said, the holder record still read",
              [one.item for one in torn.held] == ["7"]
              and any(str(kept) in line for line in torn.unread), str(torn))
        kept.unlink()
        git(tree, "checkout", "-q", "--detach")
        check("⛔ a detached tree with no entry is held by its leaf, where `standing` misses it",
              standing(a, [main]) == [] and read(a, main) == ["7"], str(in_flight(a, main)))
        git(tree, "checkout", "-q", "-b", "feature/by-hand")
        check("⛔ and so is one on a branch whose name carries no item",
              [(one.item, one.branch) for one in in_flight(a, main).held]
              == [("7", "feature/by-hand")], str(in_flight(a, main)))
        other = tree.parent / "by-hand"
        git(main, "worktree", "add", "-q", str(other), "-b", "chore/by-hand")
        record(other, b)
        unnamed = in_flight(b, main)
        check("⛔ a record of this session's naming no item anywhere is unread, never nothing",
              unnamed.held == [] and any("by-hand" in line for line in unnamed.unread),
              str(unnamed))
        git(main, "worktree", "remove", "--force", str(other))
        git(tree, "checkout", "-q", "feature/7-x")
        kept.write_text(entry, encoding="utf-8")

        mark_ended(a, main)
        verdict(main, "7", b)
        over = in_flight(b, main)
        check("a claim taken over is the taker's, and names the session it came from",
              [one.item for one in over.held] == ["7"] and list(over.previous.values()) == [a]
              and read(a, main) == [], str(over))
        git(main, "worktree", "remove", "--force", str(tree))
        check("once the tree is gone nothing is in flight", read(b, main) == [])
        outside = in_flight(a, Path(raw))
        check("⛔ a root in no repository is unread", outside.held == [] and bool(outside.unread),
              str(outside))


def _hold_guard(check: Checker) -> None:
    """The routes around the entry tool: a shell `cd`, a command naming the tree, an edit by path."""
    with tempfile.TemporaryDirectory() as raw:
        main, tree = plant_repository(Path(raw))
        record(tree, "session-a")
        inside = tree / "file.txt"
        inside.write_text("x\n", encoding="utf-8")

        def ask(session: str, tool: str, cwd: Path, **tool_input: str) -> dict[str, object]:
            return guard_answer({"tool_name": tool, "session_id": session, "cwd": str(cwd),
                                 "tool_input": dict(tool_input)})

        def denied(answer: dict[str, object]) -> bool:
            return _block(answer.get("hookSpecificOutput")).get("permissionDecision") == "deny"

        check("an edit by path into A's tree, by B, is refused naming another session",
              denied(ask("session-b", "Edit", main, file_path=str(inside)))
              and "another session" in json.dumps(ask("session-b", "Edit", main,
                                                      file_path=str(inside))))
        check("a shell `cd` into it in the command, by B, is refused",
              denied(ask("session-b", "Bash", main, command=f"cd {tree} && git commit -m x")))
        check("a shell call standing in it, by B, is refused",
              denied(ask("session-b", "Bash", tree, command="ls")))
        check("a relative path into it from the main checkout, by B, is refused",
              denied(ask("session-b", "Write", main,
                         file_path=os.path.relpath(inside, main))))
        check("A's own calls pass", ask("session-a", "Edit", tree, file_path=str(inside)) == {}
              and ask("session-a", "Bash", tree, command="git status") == {})
        check("B's calls in the main checkout pass", ask("session-b", "Bash", main,
                                                         command="git status") == {})
        check("a tool the guard does not hold is never answered",
              ask("session-b", "Read", main, file_path=str(inside)) == {})
        check("a call naming no session is refused in a held tree",
              denied(ask("", "Bash", tree, command="ls")))
        mark_ended("session-a", str(main))
        taken = ask("session-b", "Bash", tree, command="touch x")
        check("once A ended, B's call that writes there takes the claim over, saying so in context",
              not denied(taken) and TOOK_OVER in json.dumps(taken), json.dumps(taken))
        check("a payload that does not parse is swallowed", guard(_Stream("{nope")) == "")


class _World:
    """One planted repository whose item 7 session A took, and the calls sessions make at it."""

    def __init__(self, scratch: Path) -> None:
        self.main, self.tree = plant_repository(scratch)
        self.file = self.tree / "file.txt"
        self.file.write_text("x\n", encoding="utf-8")
        self.at = record_path(self.tree) or scratch / "absent"
        self.outside = scratch / "outside"
        self.outside.mkdir()

    def ask(self, session: str, command: str, cwd: Path | None = None) -> dict[str, object]:
        return guard_answer({"tool_name": "Bash", "session_id": session,
                             "cwd": str(cwd or self.main), "tool_input": {"command": command}})

    def edit(self, session: str, path: Path, tool: str = "Edit") -> dict[str, object]:
        return guard_answer({"tool_name": tool, "session_id": session, "cwd": str(self.main),
                             "tool_input": {"file_path": str(path)}})

    def end(self) -> bytes:
        """A's claim, ended. The record as it then stands."""
        record(self.tree, "session-a")
        mark_ended("session-a", str(self.main))
        return self.at.read_bytes()


def _denied(answer: dict[str, object]) -> bool:
    return _block(answer.get("hookSpecificOutput")).get("permissionDecision") == "deny"


def _hold_reading(check: Checker) -> None:
    """A call that only reads an ended holder's tree moves nothing; one that goes back takes it."""
    with tempfile.TemporaryDirectory() as raw:
        world = _World(Path(raw).resolve())
        main, tree, file, out = world.main, world.tree, world.file, world.outside
        # The plugin's own scripts stand in a directory of the fixture's: the suite may itself be
        # run from a claimed tree, whose holder would answer for each command naming one of them.
        module, scripts = holder, out / "scripts"
        kept_here, kept = HERE, goes_back
        setattr(module, "HERE", scripts)
        setattr(read_only, "HERE", scripts)
        own = f"python3 {scripts}"
        restoring = [
            f"{own}/config.py --facets branch_model", f"{own}/load.py --skills-root {tree}",
            f"{own}/load.py where --repo-root {tree}", f"{own}/load.py session --root {tree}",
            f"{own}/load.py --skills-root {tree} brief --here {tree}",
            f"{own}/load.py record --root {tree}", f"{own}/load.py plan --root {tree}",
            f"{own}/claim.py status --repo-root {tree} --item 7",
            f"{own}/port.py --invoke read_comments --argument 7",
            f"{own}/boundary.py read --file {file}", f"{own}/save.py check --file {file}",
            f"{own}/save.py memory --skills-root {tree}",
            f"{own}/holder.py status --root {tree} --item 7",
        ]
        reading = [
            f"cat {file}", f"wc -c {file}", f"grep -c x {file}", f"ls -la {tree} | head -3",
            f"git -C {tree} status --short", f"git -C {tree} log --oneline -3",
            f"git -C {tree} branch --show-current", f"sed -n 1,5p {file}", f"sed -n -e '$p' {file}",
            f"find {tree} -name '*.txt' -exec cat {{}} \\;", f"cat {file} > {out}/copy",
            f"cat {file} 2>/dev/null", f"cat {file} 2>&1", f"cd {out} && cat {file}",
            f"for f in {file}; do cat $f; done", f"if test -f {file}; then echo yes; fi",
            f"timeout 5 cat {file}", f"sort {file}", f"grep -c '>' {file}", f"grep '<<' {file}",
            f"cut -d '|' -f 2 {file}", f"sort -t ';' {file}", f"cat {file} | sort | uniq -c",
            f"find {tree} \\( -name a -o -name b \\)", f"# look, it's a file\ncat {file}",
            f"git -C {tree} worktree list", f"while read -r l; do echo $l; done < {file}",
            f"for t in {tree}; do git -C \"$t\" status; {own}/load.py where --repo-root $t; done",
            f"ls {tree} | xargs -n 1 echo", f"{own}/load.py record --form; ls {tree}",
            f"{own}/product_documents.py read --item 7 --root {tree}",
            f"{own}/practices.py list --root {tree}", f"{own}/practices.py show --rule x --root {tree}",
        ]
        goes = [
            f"cd {tree}", f"cd {tree} && ls", f"cd {main} && cd ../trees/7-x", f"echo x > {file}",
            f"echo x >{tree}/new", f"echo x >| {file}", f"echo x &> {tree}/log",
            f"sed -i '' s/x/y/ {file}", f"sed -n 'w {file}' {file}", f"rm {file}",
            f"git -C {tree} commit -m x", f"git -C {tree} branch new", f"find {tree} -delete",
            f"find {tree} -exec rm {{}} +", f"find {tree} -exec cat {{}} \\; -delete",
            f"cat {file} | xargs rm", f"cat $(rm {file})", f"cat `rm {file}`", f"cat {file} 'x",
            f"unheard-of {file}", f"sort -o {file} {file}", f"sort --outp={file} {file}",
            f"cat {file} && rm {out}/copy", f"python3 {tree}/tool.py", f"python3 -c pass {tree}",
            f"{own}/product_documents.py keep --item 7 --file {file}",
            f"{own}/practices.py keep --item 7 --file {file}", f"{own}/load.py --self-test {tree}",
            f"{own}/practices.py record --rule x --root {tree}",
            f"T=1 cat {file}", f"tee {file}", f"/tmp/cat {file}", f"cd {tree}; ls",
            f"(cd {tree}; ls)", f"echo x>{tree}/new", f"grep '<<' {file}\nrm {file}",
            f"cat {file} # it's here\nrm {file} # it's gone", f"cat {file} | xargs -l rm",
            f"cat {file} | xargs -I {{}} rm {{}}", f"git -C {tree} log {{--output={tree}/x,-1}}",
            f"for o in --output={tree}/x; do git -C {tree} log $o; done",
            f"for p in 'w {tree}/x'; do sed -n \"$p\" {file}; done", f"uniq {file} {tree}/new",
            f"cat <<EOF > {file}\nx\nEOF", f"cat {file} >! {tree}/new",
        ]
        before = world.end()
        for command in restoring + reading:
            answer = world.ask("session-b", command)
            check(f"a read leaves an ended claim alone: {command.replace(raw, '')[:90]}",
                  answer == {} and world.at.read_bytes() == before, json.dumps(answer))
        for command, stands in (("ls", tree), ("cat file.txt", tree), (f"cd {main}", tree)):
            answer = world.ask("session-b", command, stands)
            check(f"and so does one made standing in the tree: {command.replace(raw, '')}",
                  answer == {} and world.at.read_bytes() == before, json.dumps(answer))
        for command in goes:
            world.end()
            answer = world.ask("session-b", command)
            check(f"⛔ going back takes it over and says so: {command.replace(raw, '')[:90]}",
                  not _denied(answer) and TOOK_OVER in json.dumps(answer)
                  and _held_for(read_record(world.at) or {}, "session-b"), json.dumps(answer))
        for command in ("echo x > new.txt", "cat file.txt > copy", "unheard-of"):
            world.end()
            check(f"⛔ and so does one made standing in the tree: {command}",
                  TOOK_OVER in json.dumps(world.ask("session-b", command, tree)))
        for tool, path in (("Edit", file), ("Write", file), ("Write", tree / "new.txt")):
            world.end()
            check(f"⛔ and so does {tool} of {path.name}",
                  TOOK_OVER in json.dumps(world.edit("session-b", path, tool)))

        def refused(session: str) -> bool:
            stood = world.at.read_bytes()
            answers = [world.ask(session, f"cat {file}"), world.ask(session, "ls", tree),
                       world.edit(session, tree / "new.txt", "Write")]
            return all(_denied(one) for one in answers) and world.at.read_bytes() == stood

        record(tree, "session-a")
        check("⛔ a live holder's tree still refuses another session's reads, and a new file in it",
              refused("session-b"))
        record(tree, "session-a", _now() - timedelta(seconds=LEASE_SECONDS + 60))
        check("⛔ and so does one whose holder may have crashed", refused("session-b"))
        world.end()
        check("⛔ and an ended one refuses a caller with no identity", refused(""))

        setattr(module, "goes_back", _always_goes_back)
        try:
            world.end()
            planted = world.ask("session-b", f"cat {file}")
        finally:
            setattr(module, "goes_back", kept)
            setattr(module, "HERE", kept_here)
            setattr(read_only, "HERE", kept_here)
        check("with the reading of the call planted away a plain read takes the claim over (so it "
              "is what holds it)", TOOK_OVER in json.dumps(planted), json.dumps(planted))


def _always_goes_back(_payload: Mapping[str, object], _tree: Path) -> bool:
    return True


def _hold_hand_over(check: Checker) -> None:
    """A holder gives a claim up and goes on working elsewhere; the next session takes it."""

    def git(root: Path, *args: str) -> str:
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                              check=True).stdout

    def refused(root: Path, session: str) -> str:
        try:
            hand_over(root, "7", session)
        except HolderError as error:
            return str(error)
        return ""

    with tempfile.TemporaryDirectory() as raw:
        world = _World(Path(raw).resolve())
        main, tree, a, b = world.main, world.tree, "session-a", "session-b"
        second = tree.parent / "8-y"
        git(main, "worktree", "add", "-q", str(second), "-b", "feature/8-y")
        check("a claim nobody recorded is not handed over", "refused" in refused(main, a))
        record(tree, a)
        record(second, a)
        held = world.at.read_bytes()
        said = refused(main, b)
        check("⛔ a session that does not hold the claim is refused, naming the holder's",
              "another session" in said and world.at.read_bytes() == held, said)
        said = refused(main, "")
        check("⛔ and so is a caller with no identity",
              "identity" in said and world.at.read_bytes() == held, said)
        ended = world.end()
        said = refused(main, b)
        check("⛔ and so is one over an ended holder, which takes nothing over either",
              "ended" in said and world.at.read_bytes() == ended, said)
        record(tree, a)

        refs, trees = git(main, "for-each-ref"), git(main, "worktree", "list", "--porcelain")
        check("the holder hands its claim over", hand_over(main, "7", a) == [str(tree)])
        check("⛔ with every ref, branch and tree as it was",
              git(main, "for-each-ref") == refs
              and git(main, "worktree", "list", "--porcelain") == trees and world.file.exists())
        given = world.at.read_bytes()
        for event in ("PostToolUse", "SessionEnd"):
            fired: dict[str, str] = {"hook_event_name": event, "session_id": a, "cwd": str(main)}
            hook(_Stream(json.dumps(fired)))
            check(f"⛔ the old holder's {event} does not take it back",
                  world.at.read_bytes() == given)
        check("⛔ giving one claim up leaves the session's other one held",
              [(one.item, one.state) for one in standing(a, [main])] == [("8", HELD)]
              and [one.item for one in in_flight(a, main).held] == ["8"]
              and in_flight(a, main).unread == [], str(in_flight(a, main)))
        git(tree, "checkout", "-q", "--detach")
        check("and a detached HEAD changes none of it",
              [one.item for one in standing(a, [main])] == ["8"]
              and [one.item for one in in_flight(a, main).held] == ["8"])
        git(tree, "checkout", "-q", "feature/7-x")

        check("the old holder's read and its way out of the tree pass",
              world.ask(a, f"cat {world.file}") == {} and world.ask(a, f"cd {main}", tree) == {})
        for command in ("git commit -m x", f"cd {tree}"):
            answer = world.ask(a, command, tree)
            check(f"⛔ its `{command.split()[0]}` there is refused, saying how to take it back",
                  _denied(answer) and "holder.py adopt" in json.dumps(answer), json.dumps(answer))
        check("⛔ and so is its edit", _denied(world.edit(a, world.file)))
        try:
            require(main, "7", "writing research", a)
            check("⛔ and its write to the item's stores", False)
        except HolderError as error:
            check("⛔ and its write to the item's stores", "handed" in str(error), str(error))
        check("⛔ none of which moved the record", world.at.read_bytes() == given)
        check("another session's status reads it as handed over, taking nothing",
              verdict(main, "7", b, take_over=False).kind == HANDED_OVER
              and world.ask(b, f"cat {world.file}") == {} and world.at.read_bytes() == given)

        refresh(a, str(main))
        taken = require(main, "7", "writing research", b) or ""
        check("⛔ the next session takes it over by a store write while the first goes on running",
              taken.startswith(TOOK_OVER) and "handed it over" in taken, taken)
        refresh(a, str(main))
        check("⛔ and keeps it through the first one's next call",
              verdict(main, "7", b).kind == HOLDS and verdict(main, "7", a).kind == OTHER)
        hand_over(main, "7", b)
        check("and a shell `cd` into the tree takes one handed over too",
              TOOK_OVER in json.dumps(world.ask("session-c", f"cd {tree}")))

        hand_over(main, "7", "session-c")
        back = adopt(main, "7", "session-c")
        check("a session takes back what it handed over by asking for it",
              "took back" in back.line("7") and verdict(main, "7", "session-c").kind == HOLDS
              and [one.item for one in standing("session-c", [main])] == ["7"], back.line("7"))


def self_test() -> int:
    failures = 0

    def check(label: str, held: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'}  {label}" + ("" if held else f": {detail}"))
        failures += 0 if held else 1

    with tempfile.TemporaryDirectory() as raw:
        scratch = Path(raw)
        main, tree = plant_repository(scratch)
        a, b = "session-a-0001", "session-b-0002"
        # Read off the clock, never a fixed date: `require` reads the clock itself, so a lease
        # planted at a fixed moment reads stale once that moment is a lease old, and the suite
        # reddens on the date. Five minutes back, well inside the lease, so a refresh the hook
        # writes is a later stamp than the one planted, whichever second the suite runs in.
        t0 = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(minutes=5)

        print("Identity:")
        check("the payload's session_id comes first",
              identity({"session_id": "p"}, {SESSION_ENV: "e"}) == "p")
        check("the shell's variable where the payload names none",
              identity({}, {SESSION_ENV: "e"}) == "e")
        check("neither is no identity, never a match", identity({}, {}) == "")

        print("\nWhere the record sits:")
        check("the main checkout takes no record", record_path(main) is None)
        check("a linked tree's record is in its own metadata directory",
              str(record_path(tree) or "").endswith(f"/worktrees/7-x/{RECORD_NAME}"))
        check("a path deep inside the tree resolves to the tree",
              (tree_of(tree / "a" / "b") or (Path(), Path()))[0] == tree.resolve())
        check("a session with no identity records nothing", record(tree, "", t0) is None)
        check("a claim with no record is free to everyone",
              verdict(main, "7", b).kind == FREE)

        print("\nThe verdict, once session A holds item 7:")
        record(tree, a, t0)
        check("the repository's records are read from the main checkout and from the tree",
              records_from(main) == records_from(tree) == [record_path(tree)])
        soon = t0 + timedelta(seconds=60)
        check("A holds it", verdict(main, "7", a, now=soon).kind == HOLDS)
        other = verdict(main, "7", b, now=soon)
        check("B reads another session, refused", other.kind == OTHER and other.refused,
              other.kind)
        check("and B's line names another session, never its own", "another session" in
              other.line("7") and "not this session's claim" in other.line("7"), other.line("7"))
        check("a caller with no identity is refused",
              verdict(main, "7", "", now=soon).kind == NO_IDENTITY)
        check("an item with no tree is free", verdict(main, "8", b).kind == FREE)
        try:
            require(main, "7", "writing research", b)
            check("require refuses B", False)
        except HolderError as error:
            check("require refuses B, naming the holder", "another session" in str(error),
                  str(error))
        check("require lets A through", require(main, "7", "writing", a) is None)

        print("\nThe lease:")
        late = t0 + timedelta(seconds=LEASE_SECONDS + 60)
        check("a stale lease with no end reads as possibly crashed, refused",
              verdict(main, "7", b, now=late).kind == CRASHED)
        check("A's own calls refresh it, read off the repository from the main checkout",
              refresh(a, str(main), now=late) == 1)
        check("after which B reads a live holder again",
              verdict(main, "7", b, now=late + timedelta(seconds=5)).kind == OTHER)
        check("another session's refresh moves nothing", refresh(b, str(main)) == 0)
        check("a directory in no repository refreshes nothing",
              refresh(a, str(scratch)) == 0)

        print("\nThe end and the takeover:")
        check("SessionEnd marks A's claim ended", mark_ended(a, str(tree)) == 1)
        check("a status reading takes nothing over",
              verdict(main, "7", b, take_over=False).kind == ENDED)
        check("⛔ A coming back under its own id holds it, and the end mark is cleared",
              verdict(main, "7", a).kind == HOLDS
              and not (read_record(record_path(tree) or Path("/x")) or {}).get("ended"))
        check("⛔ so B is refused rather than taking a live holder's claim",
              verdict(main, "7", b).kind == OTHER)
        mark_ended(a, str(main))
        taken = verdict(main, "7", b)
        check("the next session to go back takes an ended claim over, saying so",
              taken.kind == TAKEN_OVER and taken.line("7").startswith(TOOK_OVER), taken.kind)
        check("after which B holds it and A does not",
              verdict(main, "7", b).kind == HOLDS and verdict(main, "7", a).kind == OTHER)
        _hold_race(check)

        print("\nAdopting a holder that recorded no end, on the person's answer:")
        record(tree, a, t0)
        try:
            adopt(main, "7", b, now=t0 + timedelta(seconds=10))
            check("a live holder is never adopted", False)
        except HolderError:
            check("a live holder is never adopted", True)
        adopted = adopt(main, "7", b, now=late)
        check("a stale one is adopted", adopted.kind == TAKEN_OVER
              and verdict(main, "7", b).kind == HOLDS, adopted.kind)

        print("\nThe hook arms:")
        record(tree, a, t0)
        refreshing: dict[str, str] = {"hook_event_name": "PostToolUse", "session_id": a,
                                      "cwd": str(main)}
        hook(_Stream(json.dumps(refreshing)))
        held = read_record(record_path(tree) or Path("/nonexistent")) or {}
        check("PostToolUse refreshes the payload session's lease, standing in the main checkout",
              held.get("lease") != _stamp(t0), str(held))
        ending: dict[str, str] = {"hook_event_name": "SessionEnd", "session_id": a,
                                  "cwd": str(main)}
        hook(_Stream(json.dumps(ending)))
        held = read_record(record_path(tree) or Path("/nonexistent")) or {}
        check("SessionEnd marks it ended", bool(held.get("ended")), str(held))
        check("a payload that does not parse is swallowed", hook(_Stream("{nope")) == 0)

    print("\nWhat a claim records of itself, holder or none:")
    _hold_claim_mark(check)

    print("\nWhat a session holds or has landed:")
    _hold_standing(check)
    _hold_in_flight(check)

    print("\nA shell, edit or write call reaching into a tree:")
    _hold_guard(check)

    print("\nA call that only reads an ended holder's tree, and one that goes back to it:")
    _hold_reading(check)

    print("\nA claim its holder hands over:")
    _hold_hand_over(check)

    print("\nThe per-item store writers, session A holding item 7 and session B asking:")
    _hold_writers(check)

    print("\nThe carrier and the surface:")
    check("hooks.json registers `holder.py hook` on PostToolUse for every tool",
          _registered(CARRIER, "PostToolUse", "*", "hook"))
    check("and on SessionEnd", _registered(CARRIER, "SessionEnd", None, "hook"))
    check("and `holder.py guard` on PreToolUse for shell, edit and write calls",
          _registered(CARRIER, "PreToolUse", "|".join(GUARDED_TOOLS), "guard"))
    try:
        import config  # noqa: PLC0415

        surface = config.read_surface(str(SURFACE))
    except Exception:  # noqa: BLE001
        surface = ""
    check(f"the surface carries the subsection this carrier cites (#{ANCHOR})",
          "### The session holding a claim" in surface)

    print(f"\n{'FAILED' if failures else 'passed'}: {failures} failure(s).")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, self_test))
