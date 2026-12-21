#!/usr/bin/env python3
"""Which session holds a claim, and the one verdict every check on a claimed item reads.

The rule is `plugins/mjolnir/config/schema.md § 10 -> The session holding a claim`, and none of it
is restated here: this module performs it. A claim is the published ref (§ 10 -> The claim on a
work item); what this carrier adds is *which session* took it, recorded in the claimed tree's own
git metadata directory at take time, so that a second session in the same checkout -- which reads
the same ref and the same per-item stores -- is told apart from the holder.

What reads the verdict: `claim.py take` and `status` (the wording a losing session reads, and the
lease arm of the liveness test), `entering.py guard` (entering an item's tree), the per-item store
writers (`research.py`, `practices.py`, `ledger.py`, `qa.py`), and the Stop hook's goal count.

Usage:
    holder.py whoami                         the session identity this shell carries
    holder.py status --root R --item I       the verdict for this session, taking nothing over
    holder.py adopt --root R --item I        take over a claim whose holder ended with no mark,
                                             run only on the person's answer
    holder.py hook                           the PostToolUse (lease) and SessionEnd (ended) arms
    holder.py --self-test                    plant each verdict and assert it

Exit status: 0 the answer was produced (for `status`: this session may act on the item), 1 a
refusal, 2 a usage error.
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Protocol

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
PLUGIN_ROOT = HERE.parent
CARRIER = PLUGIN_ROOT / "hooks" / "hooks.json"
SURFACE = PLUGIN_ROOT / "config" / "schema.md"

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all. The class is the hook's: the record is read
# by guards, and the CLI is the same reading asked by hand.
CARRIER_CLASS = "guard"

CITATION = "schema.md § 10 → The session holding a claim"
ANCHOR = "the-session-holding-a-claim"

# Where a hook payload names the session, and where a shell carries it. Measured 2026-12-21: the
# variable holds the payload's value, and a dispatched agent's shell carries its parent's.
PAYLOAD_KEY = "session_id"
SESSION_ENV = "CLAUDE_CODE_SESSION_ID"

RECORD_NAME = "mjolnir-holder.json"
INDEX_STORE = "holders"

# ⚠️ Long on purpose. A lease older than this, with no ended mark, reads as a holder that may have
# crashed, which is put to the person; too short puts a live holder waiting on a person to them as
# a crash, too long only delays that question. It never takes a claim over by itself.
LEASE_SECONDS = 1800

HOLDS, FREE, OTHER, NO_IDENTITY, ENDED, TAKEN_OVER, CRASHED = (
    "holds", "free", "another-session", "no-identity", "ended", "taken-over", "crashed")
REFUSALS = (OTHER, NO_IDENTITY, CRASHED)

TOOK_OVER = "took over:"


class HolderError(Exception):
    """A refusal: the asking session does not hold the claim."""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _stamp(moment: datetime) -> str:
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds")


def _moment(value: object) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def identity(payload: Mapping[str, object] | None = None,
             env: Mapping[str, str] | None = None) -> str:
    """The asking session: the hook payload's where one is handed over, else the shell's.

    An empty string is *no readable identity*, which every refusal below treats as not the holder
    (§ 10), never as a match.
    """
    if payload is not None:
        named = _text(payload.get(PAYLOAD_KEY)).strip()
        if named:
            return named
    source = os.environ if env is None else env
    return source.get(SESSION_ENV, "").strip()


def short(session: str) -> str:
    return session[:8] if session else "(none)"


# --- where the record sits ----------------------------------------------------


def _git(root: str | Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                          check=False)


def record_path(tree: str | Path) -> Path | None:
    """The record's path in a linked tree's own metadata directory, or None for any other tree.

    ⛔ A linked tree is told from the main one by its metadata directory differing from the common
    directory. The main checkout is no item's tree, so no record is ever written there.
    """
    own = _git(tree, "rev-parse", "--absolute-git-dir")
    common = _git(tree, "rev-parse", "--git-common-dir")
    if own.returncode != 0 or common.returncode != 0:
        return None
    mine = os.path.realpath(own.stdout.strip())
    shared = os.path.realpath(os.path.join(str(tree), common.stdout.strip()))
    if mine == shared:
        return None
    return Path(mine) / RECORD_NAME


def read_record(path: Path) -> dict[str, object] | None:
    try:
        loaded: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(loaded, dict):
        return None
    record: dict[str, object] = loaded
    return record


def _write(path: Path, record: Mapping[str, object]) -> None:
    scratch = path.with_name(path.name + ".tmp")
    written: dict[str, object] = dict(record)
    scratch.write_text(json.dumps(written, indent=2) + "\n", encoding="utf-8")
    os.replace(scratch, path)


@contextlib.contextmanager
def _locked(path: Path) -> Iterator[None]:
    """Hold the record's lock from the read to the replace: a takeover is a compare-and-set."""
    with open(str(path) + ".lock", "a", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _index_dir(store: str | None = None) -> Path:
    if store is not None:
        return Path(store)
    import config  # noqa: PLC0415 -- the one place per-session state is kept, read lazily

    return Path(config.session_store(INDEX_STORE))


def _index_file(session: str, store: str | None = None) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in session)
    return _index_dir(store) / f"{safe}.json"


def _index_read(session: str, store: str | None = None) -> list[str]:
    try:
        loaded: object = json.loads(_index_file(session, store).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(loaded, list):
        return []
    items: list[object] = loaded
    return [item for item in items if isinstance(item, str)]


def _index_add(session: str, path: Path, store: str | None = None) -> None:
    """Note a record this session holds, so its own calls refresh the lease with no git call."""
    if not session:
        return
    listed = _index_read(session, store)
    if str(path) in listed:
        return
    target = _index_file(session, store)
    target.parent.mkdir(parents=True, exist_ok=True)
    scratch = target.with_name(target.name + ".tmp")
    paths: list[str] = [*listed, str(path)]
    scratch.write_text(json.dumps(paths) + "\n", encoding="utf-8")
    os.replace(scratch, target)


def record(tree: str | Path, session: str, now: datetime | None = None,
           store: str | None = None) -> Path | None:
    """Record `session` as the holder of the claim cut into `tree`. None where nothing is written.

    Nothing is written for a session with no readable identity: a claim taken so records no holder,
    and every check reads it as it read every claim before this record existed.
    """
    path = record_path(tree)
    if path is None or not session:
        return None
    at = _stamp(now or _now())
    with _locked(path):
        _write(path, {"session": session, "taken": at, "lease": at, "ended": None,
                      "previous": None})
    _index_add(session, path, store)
    return path


# --- the verdict --------------------------------------------------------------


def trees_for(root: str | Path, item: str) -> list[str]:
    """Every tree of `root`'s repository whose branch is a claim on `item`. Empty where none is.

    ⚠️ A root git cannot read is no repository, so no claim can stand in it: it answers empty.
    """
    listed = _git(root, "worktree", "list", "--porcelain")
    if listed.returncode != 0:
        return []
    import claim  # noqa: PLC0415 -- one reading of what names an item, read lazily

    trees: list[str] = []
    current = ""
    for line in listed.stdout.splitlines():
        if line.startswith("worktree "):
            current = line[len("worktree "):]
        elif line.startswith("branch refs/heads/") and current:
            if claim.ref_is_for_item(line[len("branch refs/heads/"):], str(item)):
                trees.append(current)
    return trees


@dataclass
class Verdict:
    kind: str
    tree: str = ""
    holder: str = ""
    session: str = ""
    lease_age: int | None = None

    @property
    def refused(self) -> bool:
        return self.kind in REFUSALS

    def line(self, item: str = "") -> str:
        """The one sentence a role carries: who holds the claim, said from the asker's side."""
        what = f"item {item}'s claim" if item else "the claim"
        where = f" (tree {self.tree})" if self.tree else ""
        age = f", its lease refreshed {self.lease_age}s ago" if self.lease_age is not None else ""
        if self.kind == HOLDS:
            return f"holder: this session holds {what}{where}."
        if self.kind == FREE:
            return f"holder: no session is recorded as holding {what}{where}."
        if self.kind == OTHER:
            return (f"holder: another session ({short(self.holder)}) holds {what}{where}{age}. "
                    f"It is not this session's claim ({CITATION}).")
        if self.kind == NO_IDENTITY:
            return (f"holder: session {short(self.holder)} holds {what}{where}, and this caller "
                    f"carries no readable session identity ({SESSION_ENV} unset), which is never "
                    f"read as the holder ({CITATION}).")
        if self.kind == ENDED:
            return (f"holder: session {short(self.holder)}, which held {what}{where}, ended; the "
                    f"next session to go back to the tree takes it over ({CITATION}).")
        if self.kind == TAKEN_OVER:
            return (f"{TOOK_OVER} this session took over {what}{where} from session "
                    f"{short(self.holder)}, which ended; say so in the reply ({CITATION}).")
        return (f"holder: session {short(self.holder)} holds {what}{where}{age} and recorded no "
                f"end, so it may have crashed or may be waiting on a person. Ask the person: take "
                f"it over (`holder.py adopt`), or leave it. Never taken over unasked ({CITATION}).")


def verdict_for_tree(tree: str, session: str, *, take_over: bool = True,
                     now: datetime | None = None, store: str | None = None) -> Verdict:
    path = record_path(tree)
    if path is None:
        return Verdict(FREE, tree=tree, session=session)
    with _locked(path):
        held = read_record(path)
        holder = _text(held.get("session")) if held else ""
        if not held or not holder:
            return Verdict(FREE, tree=tree, session=session)
        at = now or _now()
        lease = _moment(held.get("lease"))
        age = int((at - lease).total_seconds()) if lease else None
        if not session:
            return Verdict(NO_IDENTITY, tree, holder, session, age)
        if session == holder:
            return Verdict(HOLDS, tree, holder, session, age)
        if _moment(held.get("ended")) is not None:
            if not take_over:
                return Verdict(ENDED, tree, holder, session, age)
            stamp = _stamp(at)
            _write(path, {"session": session, "taken": stamp, "lease": stamp, "ended": None,
                          "previous": holder})
            _index_add(session, path, store)
            return Verdict(TAKEN_OVER, tree, holder, session, age)
        if age is None or age > LEASE_SECONDS:
            return Verdict(CRASHED, tree, holder, session, age)
        return Verdict(OTHER, tree, holder, session, age)


RANK = {OTHER: 0, NO_IDENTITY: 0, CRASHED: 0, TAKEN_OVER: 1, ENDED: 1, HOLDS: 2, FREE: 3}


def verdict(root: str | Path, item: str, session: str | None = None, *, take_over: bool = True,
            now: datetime | None = None, store: str | None = None) -> Verdict:
    """The verdict for `session` (this shell's, where none is given) on `item` in `root`'s repository.

    ⛔ The repository and the item key it, never the tree a call names: a § 50 leg writes from an
    attempt's tree, and two sessions in one checkout share every per-item store.
    """
    asker = identity() if session is None else session
    readings = [verdict_for_tree(tree, asker, take_over=take_over, now=now, store=store)
                for tree in trees_for(root, item)]
    if not readings:
        return Verdict(FREE, session=asker)
    return min(readings, key=_rank)


def _rank(reading: Verdict) -> int:
    """A refusal before a takeover before holding before free: the strongest reading answers."""
    return RANK[reading.kind]


def require(root: str | Path, item: str, what: str, session: str | None = None,
            store: str | None = None) -> str | None:
    """Refuse `what` unless the asking session may act on `item`; the took-over line, where one is.

    Raises `HolderError` naming the holder; returns the line a takeover prints, else None.
    """
    reading = verdict(root, item, session, store=store)
    if reading.refused:
        raise HolderError(f"refused: {what} on item {item}. {reading.line(item)}")
    return reading.line(item) if reading.kind == TAKEN_OVER else None


def guard_write(root: str | Path, item: str, what: str) -> None:
    """What every per-item store writer runs before it writes: `require` for this shell's session,
    the took-over line on stderr (its stdout is the writer's JSON). Raises `HolderError`."""
    took = require(root, item, what)
    if took:
        print(took, file=sys.stderr)


def adopt(root: str | Path, item: str, session: str | None = None,
          now: datetime | None = None, store: str | None = None) -> Verdict:
    """Take over a claim whose holder recorded no end. ⛔ Run only on the person's answer."""
    asker = identity() if session is None else session
    if not asker:
        raise HolderError(f"refused: adopting item {item}'s claim needs a readable session "
                          f"identity ({SESSION_ENV}) ({CITATION}).")
    for tree in trees_for(root, item):
        reading = verdict_for_tree(tree, asker, take_over=False, now=now, store=store)
        if reading.kind in (CRASHED, ENDED):
            path = record_path(tree)
            if path is None:
                continue
            stamp = _stamp(now or _now())
            with _locked(path):
                _write(path, {"session": asker, "taken": stamp, "lease": stamp, "ended": None,
                              "previous": reading.holder})
            _index_add(asker, path, store)
            return Verdict(TAKEN_OVER, tree, reading.holder, asker, reading.lease_age)
        if reading.kind == OTHER:
            raise HolderError(f"refused: adopting item {item}'s claim. {reading.line(item)} A "
                              "live holder is never taken over.")
    raise HolderError(f"refused: item {item} has no claim recorded as held by a session that may "
                      f"have crashed, so there is nothing to adopt ({CITATION}).")


# --- the hook arms ------------------------------------------------------------


def refresh(session: str, now: datetime | None = None, store: str | None = None) -> int:
    """Refresh the lease of every claim this session holds. The count refreshed.

    ⛔ Read off this session's index, never off the working directory: a session standing in its
    tree only through a shell `cd` keeps its process at the main checkout (§ 10).
    """
    if not session:
        return 0
    listed = _index_read(session, store)
    if not listed:
        return 0
    stamp = _stamp(now or _now())
    count = 0
    for name in listed:
        path = Path(name)
        if not path.parent.is_dir():
            continue
        with _locked(path):
            held = read_record(path)
            if held and _text(held.get("session")) == session and not held.get("ended"):
                held["lease"] = stamp
                _write(path, held)
                count += 1
    return count


def mark_ended(session: str, cwd: str = "", now: datetime | None = None,
               store: str | None = None) -> int:
    """Mark every claim this session holds as ended. The count marked.

    The index first; then every tree of the repository at `cwd`, since the index sits under a
    store a machine may clear while a tree lives on.
    """
    if not session:
        return 0
    paths = [Path(name) for name in _index_read(session, store)]
    if cwd:
        listed = _git(cwd, "worktree", "list", "--porcelain")
        if listed.returncode == 0:
            for line in listed.stdout.splitlines():
                if line.startswith("worktree "):
                    found = record_path(line[len("worktree "):])
                    if found is not None and found not in paths:
                        paths.append(found)
    stamp = _stamp(now or _now())
    count = 0
    for path in paths:
        if not path.parent.is_dir():
            continue
        with _locked(path):
            held = read_record(path)
            if held and _text(held.get("session")) == session and not held.get("ended"):
                held["ended"] = stamp
                _write(path, held)
                count += 1
    return count


class Readable(Protocol):
    def read(self) -> str: ...


def hook(source: Readable, store: str | None = None) -> int:
    """The PostToolUse and SessionEnd arms. ⛔ Never refuses and never raises: a lease that could
    not be refreshed reads, at worst, as a holder put to the person."""
    try:
        loaded: object = json.loads(source.read() or "{}")
        payload = _block(loaded)
        session = identity(payload, env={})
        event = _text(payload.get("hook_event_name"))
        if event == "SessionEnd":
            mark_ended(session, _text(payload.get("cwd")), store=store)
        else:
            refresh(session, store=store)
    except Exception:  # noqa: BLE001 -- a hook that raises would surface on every tool call
        return 0
    return 0


# --- self-test ----------------------------------------------------------------


def _block(value: object) -> dict[str, object]:
    if isinstance(value, dict):
        pairs: dict[str, object] = value
        return pairs
    return {}


def _list(value: object) -> list[object]:
    if isinstance(value, list):
        items: list[object] = value
        return items
    return []


def _registered(carrier: Path, event: str, matcher: str | None) -> bool:
    """Whether the carrier registers `holder.py hook` on `event`, under `matcher` where named."""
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
            if "hook" in words and any(
                    isinstance(w, str) and w.endswith("/holder.py") for w in words):
                return True
    return False


def plant_repository(scratch: Path) -> tuple[Path, Path]:
    """A repository with one commit and a linked tree on `feature/7-x`: (main checkout, tree)."""
    main = scratch / "repo"
    main.mkdir()
    for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t"),
                 ("config", "user.name", "t"), ("commit", "-q", "--allow-empty", "-m", "c")):
        _git(main, *args)
    tree = scratch / "trees" / "7-x"
    _git(main, "worktree", "add", "-q", str(tree), "-b", "feature/7-x")
    return main, tree


def _snapshot(directory: Path) -> dict[str, bytes]:
    return {str(p.relative_to(directory)): p.read_bytes()
            for p in sorted(directory.rglob("*")) if p.is_file() and not p.name.endswith(".lock")}


def _hold_writers(check: "Checker") -> None:
    """Run every per-item store writer as B over A's claim: each refused, A's documents unchanged.

    Each writer runs as its own process, as a role runs it, with this shell's identity replaced
    and the stores under a scratch directory."""
    skills_root = str(PLUGIN_ROOT.parent.parent)
    with tempfile.TemporaryDirectory() as raw:
        scratch = Path(raw)
        store = scratch / "store"
        temporary = scratch / "tmp"
        temporary.mkdir()
        main, tree = plant_repository(scratch)
        record(tree, "session-a", store=str(store))

        def run(session: str, script: str, *args: str) -> subprocess.CompletedProcess[str]:
            env = {**os.environ, SESSION_ENV: session, "TMPDIR": str(temporary),
                   "CLAUDE_PLUGIN_DATA": str(store)}
            if not session:
                env.pop(SESSION_ENV, None)
            return subprocess.run(
                [sys.executable, str(HERE / script), "--skills-root", skills_root, *args],
                capture_output=True, text=True, env=env, cwd=str(main), check=False)

        note = scratch / "note.json"
        note.write_text("{}\n", encoding="utf-8")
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
        ]
        # A writes first wherever the writer accepts what it is handed, so there is something of
        # A's for B to overwrite.
        for script, args in writers:
            run("session-a", script, *args)
        before = _snapshot(temporary)
        for script, args in writers:
            said = run("session-b", script, *args)
            refused = said.returncode != 0 and "another session" in said.stdout + said.stderr
            check(f"`{script} {args[0]}` run as B is refused, naming another session", refused,
                  (said.stdout + said.stderr)[-400:])
        check("⛔ and A's documents are byte-identical after every one", _snapshot(temporary)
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


class Checker(Protocol):
    """What `self_test`'s `check` is, named for `_hold_writers`."""

    def __call__(self, label: str, held: bool, detail: str = "") -> None: ...


def self_test() -> int:
    failures = 0

    def check(label: str, held: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'}  {label}" + ("" if held else f": {detail}"))
        failures += 0 if held else 1

    with tempfile.TemporaryDirectory() as raw:
        scratch = Path(raw)
        store = str(scratch / "store")
        main, tree = plant_repository(scratch)
        a, b = "session-a-0001", "session-b-0002"
        t0 = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)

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
        check("a session with no identity records nothing", record(tree, "", t0, store) is None)
        check("a claim with no record is free to everyone",
              verdict(main, "7", b, store=store).kind == FREE)

        print("\nThe verdict, once session A holds item 7:")
        record(tree, a, t0, store)
        soon = t0 + timedelta(seconds=60)
        check("A holds it", verdict(main, "7", a, now=soon, store=store).kind == HOLDS)
        other = verdict(main, "7", b, now=soon, store=store)
        check("B reads another session, refused", other.kind == OTHER and other.refused,
              other.kind)
        check("and B's line names another session, never its own", "another session" in
              other.line("7") and "not this session's claim" in other.line("7"), other.line("7"))
        check("a caller with no identity is refused", verdict(main, "7", "", now=soon,
                                                              store=store).kind == NO_IDENTITY)
        check("an item with no tree is free", verdict(main, "8", b, store=store).kind == FREE)
        try:
            require(main, "7", "writing research", b, store)
            check("require refuses B", False)
        except HolderError as error:
            check("require refuses B, naming the holder", "another session" in str(error),
                  str(error))
        check("require lets A through", require(main, "7", "writing", a, store) is None)

        print("\nThe lease:")
        late = t0 + timedelta(seconds=LEASE_SECONDS + 60)
        check("a stale lease with no end reads as possibly crashed, refused",
              verdict(main, "7", b, now=late, store=store).kind == CRASHED)
        check("A's own calls refresh it, read off the index alone",
              refresh(a, now=late, store=store) == 1)
        check("after which B reads a live holder again",
              verdict(main, "7", b, now=late + timedelta(seconds=5), store=store).kind == OTHER)
        check("another session's refresh moves nothing", refresh(b, store=store) == 0)
        check("a session with no index returns before any read",
              refresh("nobody", store=store) == 0)

        print("\nThe end and the takeover:")
        check("SessionEnd marks A's claim ended", mark_ended(a, "", store=store) == 1)
        check("a status reading takes nothing over",
              verdict(main, "7", b, take_over=False, store=store).kind == ENDED)
        taken = verdict(main, "7", b, store=store)
        check("the next session to go back takes it over, saying so",
              taken.kind == TAKEN_OVER and taken.line("7").startswith(TOOK_OVER), taken.kind)
        check("after which B holds it and A does not",
              verdict(main, "7", b, store=store).kind == HOLDS
              and verdict(main, "7", a, store=store).kind == OTHER)
        check("the end mark also walks the repository's trees with no index",
              mark_ended(b, str(main), store=str(scratch / "empty")) == 1)
        c = "session-c-0003"
        winners = [verdict(main, "7", s, store=store).kind for s in (c, a)]
        check("of two sessions meeting one end mark, one takes over and the other is refused",
              winners == [TAKEN_OVER, OTHER], str(winners))

        print("\nAdopting a holder that recorded no end, on the person's answer:")
        record(tree, a, t0, store)
        try:
            adopt(main, "7", b, now=t0 + timedelta(seconds=10), store=store)
            check("a live holder is never adopted", False)
        except HolderError:
            check("a live holder is never adopted", True)
        adopted = adopt(main, "7", b, now=late, store=store)
        check("a stale one is adopted", adopted.kind == TAKEN_OVER and verdict(
            main, "7", b, store=store).kind == HOLDS, adopted.kind)

        print("\nThe hook arms:")
        record(tree, a, t0, store)
        refreshing: dict[str, str] = {"hook_event_name": "PostToolUse", "session_id": a}
        hook(_Stream(json.dumps(refreshing)), store)
        held = read_record(record_path(tree) or Path("/nonexistent")) or {}
        check("PostToolUse refreshes the payload session's lease", held.get("lease") != _stamp(t0),
              str(held))
        ending: dict[str, str] = {"hook_event_name": "SessionEnd", "session_id": a,
                                  "cwd": str(main)}
        hook(_Stream(json.dumps(ending)), store)
        held = read_record(record_path(tree) or Path("/nonexistent")) or {}
        check("SessionEnd marks it ended", bool(held.get("ended")), str(held))
        check("a payload that does not parse is swallowed", hook(_Stream("{nope"), store) == 0)

    print("\nThe per-item store writers, session A holding item 7 and session B asking:")
    _hold_writers(check)

    print("\nThe carrier and the surface:")
    check("hooks.json registers `holder.py hook` on PostToolUse for every tool",
          _registered(CARRIER, "PostToolUse", "*"))
    check("and on SessionEnd", _registered(CARRIER, "SessionEnd", None))
    try:
        sys.path.insert(0, str(HERE))
        import config  # noqa: PLC0415

        surface = config.read_surface(str(SURFACE))
    except Exception:  # noqa: BLE001
        surface = ""
    check(f"the surface carries the subsection this carrier cites (#{ANCHOR})",
          "### The session holding a claim" in surface)

    print(f"\n{'FAILED' if failures else 'passed'}: {failures} failure(s).")
    return 1 if failures else 0


class _Stream:
    def __init__(self, text: str) -> None:
        self._text = text

    def read(self) -> str:
        return self._text


class _Arguments:
    self_test: bool = False
    command: str | None = None
    root: str = "."
    item: str = ""


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("whoami", help="the session identity this shell carries")
    sub.add_parser("hook", help="the PostToolUse and SessionEnd arms, payload on stdin")
    for name in ("status", "adopt"):
        one = sub.add_parser(name)
        one.add_argument("--root", default=".")
        one.add_argument("--item", required=True)
    arguments = parser.parse_args(argv, namespace=_Arguments())
    if arguments.self_test:
        return self_test()
    command = arguments.command or ""
    if command == "whoami":
        found = identity()
        print(found or f"no readable session identity: {SESSION_ENV} is unset")
        return 0 if found else 1
    if command == "hook":
        return hook(sys.stdin)
    if command == "status":
        reading = verdict(arguments.root, arguments.item, take_over=False)
        print(reading.line(arguments.item))
        return 1 if reading.refused else 0
    if command == "adopt":
        try:
            print(adopt(arguments.root, arguments.item).line(arguments.item))
        except HolderError as error:
            print(str(error))
            return 1
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
