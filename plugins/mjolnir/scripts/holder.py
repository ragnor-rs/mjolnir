#!/usr/bin/env python3
"""Which session holds a claim, and the one verdict every check on a claimed item reads.

The rule is `plugins/mjolnir/config/schema.md § 10 -> The session holding a claim`, and none of it
is restated here: this module performs it. A claim is the published ref (§ 10 -> The claim on a
work item); what this carrier adds is *which session* took it, recorded in the claimed tree's own
git metadata directory at take time, so that a second session in the same checkout -- which reads
the same ref and the same per-item stores -- is told apart from the holder.

What reads the verdict: `claim.py take` and `status` (the wording a losing session reads, and the
lease arm of the liveness test), `entering.py guard` (entering an item's tree), this module's own
`guard` (a shell, edit or write call reaching into a tree), the per-item store writers
(`research.py`, `practices.py`, `ledger.py`, `qa.py`, `product_documents.py`), and the Stop hook's goal count.
`in_flight` answers `claim.py`'s other question: what this session already holds before it takes
another item, and what of that could not be read.

Usage:
    holder.py whoami                         the session identity this shell carries
    holder.py status --root R --item I       the verdict for this session, taking nothing over
    holder.py adopt --root R --item I        take over a claim whose holder recorded no end,
                                             run only on the person's answer
    holder.py hand-over --root R --item I    give up this session's claim, its ref, tree, branch
                                             and change left standing for the next session
    holder.py hook                           the PostToolUse (lease) and SessionEnd (ended) arms
    holder.py guard                          the PreToolUse arm on a shell, edit or write call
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
import re
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Iterable, Iterator, Mapping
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

# Where the claims a session took are kept, under the clone's common directory: one file a session.
# The holder record above dies with its tree, and what a session held or landed is asked after that.
SESSIONS_DIR = ("mjolnir", "sessions")
HELD, LANDED = "held", "landed"

# The leaf of a branch that is a claim on an item: the item's number, or a tracker's upper-case key
# and its number, at the head of the leaf, then the slug or nothing — the shape `claim.branch_for`
# cuts. ⚠️ Wider than `claim.item_in_branch`, which reads numbers only, so a keyed item's branch is
# held; and no wider, so a hand-cut `chore/bump-3-deps` or a bot's `…/checkout-4` holds nothing.
CLAIM_LEAF = re.compile(r"^(?P<item>(?:[A-Z][A-Z0-9_]*-)?[1-9]\d*)(?:-|$)")

# The tools whose calls the guard arm reads for a path into a tree, and the input keys naming one.
GUARDED_TOOLS = ("Bash", "Edit", "Write", "NotebookEdit")
PATH_KEYS = ("file_path", "notebook_path", "path")
# A bound on the words of a shell command read for paths, so a pasted blob costs nothing.
WORDS_READ = 300

# ⚠️ Long on purpose. A lease older than this, with no ended mark, reads as a holder that may have
# crashed, which is put to the person; too short puts a live holder waiting on a person to them as
# a crash, too long only delays that question. It never takes a claim over by itself.
LEASE_SECONDS = 1800

HOLDS, FREE, OTHER, NO_IDENTITY, ENDED, TAKEN_OVER, CRASHED = (
    "holds", "free", "another-session", "no-identity", "ended", "taken-over", "crashed")
# A claim its holder gave up: open to the next session to go back, and refused to the one that gave
# it up, which would otherwise take it back by its next call.
HANDED_OVER, GAVE_UP = "handed-over", "gave-up"
REFUSALS = (OTHER, NO_IDENTITY, CRASHED, GAVE_UP)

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


# --- where the records sit ----------------------------------------------------
#
# ⛔ Read off the file system and never off a store a process resolves from its environment: the
# shell that takes a claim and the hook process that refreshes its lease are handed different
# environments, and a record one writes where the other does not look is a live holder read as
# crashed. A linked tree's `.git` is a file naming its metadata directory, which names the common
# directory in its `commondir` file -- git's own layout, read without a git call.


def _gitdir_of(top: Path) -> Path | None:
    """The metadata directory a `.git` at `top` names, or None where `top` carries none."""
    marker = top / ".git"
    if marker.is_dir():
        return marker
    if not marker.is_file():
        return None
    try:
        first = marker.read_text(encoding="utf-8").splitlines()[0]
    except (OSError, IndexError):
        return None
    if not first.startswith("gitdir:"):
        return None
    return (top / first[len("gitdir:"):].strip()).resolve()


def _top_of(path: Path) -> Path | None:
    """The nearest directory at or above `path` carrying a `.git`."""
    for candidate in (path, *path.parents):
        if (candidate / ".git").exists():
            return candidate
    return None


def tree_of(path: str | Path) -> tuple[Path, Path] | None:
    """`(the linked tree, its record's path)` for a path inside a linked tree, else None.

    ⛔ A linked tree's metadata directory sits under the common directory's `worktrees`; the main
    checkout's is the common directory itself, and the main checkout is no item's tree.
    """
    try:
        start = Path(path).expanduser().resolve()
    except (OSError, RuntimeError):
        return None
    top = _top_of(start)
    if top is None:
        return None
    gitdir = _gitdir_of(top)
    if gitdir is None or gitdir.parent.name != "worktrees":
        return None
    return top, gitdir / RECORD_NAME


def record_path(tree: str | Path) -> Path | None:
    """The record's path in a linked tree's own metadata directory, or None for any other tree."""
    found = tree_of(tree)
    return found[1] if found else None


def _common_dir(start: str | Path) -> Path | None:
    """The common metadata directory of the repository `start` is in, or None."""
    try:
        top = _top_of(Path(start).expanduser().resolve())
    except (OSError, RuntimeError):
        return None
    gitdir = _gitdir_of(top) if top is not None else None
    return _common_of(gitdir) if gitdir is not None else None


def _common_of(gitdir: Path) -> Path | None:
    """The common metadata directory a metadata directory names: itself, for the main checkout's."""
    pointer = gitdir / "commondir"
    if pointer.is_file():
        try:
            return (gitdir / pointer.read_text(encoding="utf-8").strip()).resolve()
        except OSError:
            return None
    return gitdir


def records_from(start: str | Path) -> list[Path]:
    """Every holder record of the repository `start` is in, read off its metadata directories."""
    common = _common_dir(start)
    if common is None:
        return []
    return sorted((common / "worktrees").glob(f"*/{RECORD_NAME}"))


def tree_named(start: str | Path, name: str) -> Path | None:
    """The tree the harness's entry tool would enter by `name`, where it exists: under
    `.claude/worktrees` of the main checkout of the repository `start` is in."""
    common = _common_dir(start)
    if common is None or not name:
        return None
    candidate = common.parent / ".claude" / "worktrees" / name
    return candidate if candidate.is_dir() else None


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
    # A scratch file of this writer's own, so a replace never moves another writer's half-written one.
    scratch = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    written: dict[str, object] = dict(record)
    scratch.write_text(json.dumps(written, indent=2) + "\n", encoding="utf-8")
    os.replace(scratch, path)


@contextlib.contextmanager
def _locked(path: Path) -> Iterator[None]:
    """Hold the record's lock from the read to the replace: every write here is a compare-and-set."""
    with open(str(path) + ".lock", "a", encoding="utf-8") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _fresh(session: str, at: datetime, previous: str | None) -> dict[str, object]:
    stamp = _stamp(at)
    return {"session": session, "taken": stamp, "lease": stamp, "ended": None,
            "previous": previous}


def record(tree: str | Path, session: str, now: datetime | None = None) -> Path | None:
    """Record `session` as the holder of the claim cut into `tree`. None where nothing is written.

    Nothing is written for a session with no readable identity: a claim taken so records no holder,
    and every check reads it as it read every claim before this record existed.
    """
    path = record_path(tree)
    if path is None or not session:
        return None
    at = now or _now()
    with _locked(path):
        _write(path, _fresh(session, at, None))
    _note_taken(path, session, at)
    return path


# --- the claims a session took ------------------------------------------------
#
# ⛔ The state is derived where it is read and never written: a teardown, a sweep and a tree removed
# by hand write nothing here, so none of them can leave an item reading as held. What is written is
# that the session took the claim; `forget` drops it where the claim was given up unlanded.


def item_of(branch: str) -> str:
    """The item a branch is a claim on, by the shape of its leaf. Empty where it is none."""
    found = CLAIM_LEAF.match(branch.rsplit("/", 1)[-1])
    return found.group("item") if found else ""


def _branch_at(gitdir: Path) -> str:
    """The branch a metadata directory's HEAD names, or empty where it names none."""
    try:
        head = (gitdir / "HEAD").read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    opening = "ref: refs/heads/"
    return head[len(opening):] if head.startswith(opening) else ""


def _tree_at(gitdir: Path) -> str:
    """The linked tree a metadata directory is for, or empty where it cannot be read."""
    try:
        pointer = (gitdir / "gitdir").read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    return str((gitdir / pointer).resolve().parent) if pointer else ""


def sessions_path(start: str | Path, session: str) -> Path | None:
    """The file keeping what `session` took in the clone `start` is in, or None."""
    common = _common_dir(start)
    return _sessions_in(common, session) if common is not None else None


def _sessions_in(common: Path, session: str) -> Path | None:
    leaf = re.sub(r"[^A-Za-z0-9_-]", "_", session)
    return common.joinpath(*SESSIONS_DIR, f"{leaf}.json") if leaf else None


def _claims(path: Path) -> list[dict[str, object]]:
    return [_block(one) for one in _list((read_record(path) or {}).get("claims"))]


def _note_taken(record_at: Path, session: str, at: datetime, previous: str = "") -> None:
    """Add the claim whose holder record is `record_at` to what `session` took, and take it off
    `previous`, the session it was taken over from. ⚠️ Never raises: a claim that stands is not
    undone by a note that could not be written, and `standing` still reads it off the record."""
    gitdir = record_at.parent
    common, branch = _common_of(gitdir), _branch_at(gitdir)
    path = _sessions_in(common, session) if common is not None else None
    if common is None or path is None or not item_of(branch):
        return
    entry: dict[str, object] = {"item": item_of(branch), "branch": branch,
                                "tree": _tree_at(gitdir), "taken": _stamp(at)}
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with _locked(path):
            kept: list[object] = [one for one in _claims(path) if one.get("branch") != branch]
            _write(path, {"session": session, "claims": [*kept, entry]})
        if previous and previous != session:
            _drop(_sessions_in(common, previous), branch, _tree_at(gitdir))
    except OSError:
        return


def _drop(path: Path | None, branch: str, tree: str = "") -> bool:
    """Take the claim on `branch`, or in `tree`, off one session's file. Whether it was there."""
    if path is None or not path.is_file():
        return False
    with _locked(path):
        claims = _claims(path)
        kept: list[object] = [one for one in claims if one.get("branch") != branch
                              and not (tree and one.get("tree") == tree)]
        if len(kept) == len(claims):
            return False
        _write(path, {**(read_record(path) or {}), "claims": kept})
    return True


def forget(root: str | Path, branch: str) -> int:
    """Drop a claim given up before its work landed from every session's file. The count.

    ⛔ Called on that alone: a claim whose work landed, or whose landing nobody could read, stays,
    since work found after it belongs to the item it was."""
    common = _common_dir(root)
    if common is None:
        return 0
    count = 0
    for path in sorted(common.joinpath(*SESSIONS_DIR).glob("*.json")):
        try:
            count += 1 if _drop(path, branch) else 0
        except OSError:
            continue
    return count


@dataclass(frozen=True)
class Stood:
    """An item this session holds, or held until its tree was gone."""

    item: str
    state: str
    branch: str
    tree: str
    taken: str = ""

    @property
    def held(self) -> bool:
        return self.state == HELD


def standing(session: str, roots: Iterable[str | Path]) -> list[Stood]:
    """What `session` holds or has landed in the clones `roots` are in: held first, newest first.

    *Held* where the tree's holder record names the session; nothing where it names another, whose
    claim it then is, or where this session handed it over; *landed* where the tree is gone.
    ⚠️ A landing nobody could read counts as one: a tree is removed over landed work, and a claim
    given up is dropped by `forget`. A holder record naming the session with no entry beside it — a
    claim taken before the entries were kept — is held.
    """
    if not session:
        return []
    found: dict[tuple[str, str], Stood] = {}
    seen: set[Path] = set()
    for root in roots:
        common = _common_dir(root)
        if common is None or common in seen:
            continue
        seen.add(common)
        for path in sorted((common / "worktrees").glob(f"*/{RECORD_NAME}")):
            holding, branch = read_record(path) or {}, _branch_at(path.parent)
            if _held_for(holding, session) and item_of(branch):
                found[(str(common), item_of(branch))] = Stood(
                    item_of(branch), HELD, branch, _tree_at(path.parent),
                    _text(holding.get("taken")))
        kept = _sessions_in(common, session)
        # The newest first: an item taken again under another branch stands as it was last taken.
        for entry in reversed(_claims(kept)) if kept is not None else []:
            item, tree = _text(entry.get("item")), _text(entry.get("tree"))
            if not item or (str(common), item) in found:
                continue
            recorded = _record_of(tree)
            other = _text(recorded.get("session"))
            if other and not _held_for(recorded, session):
                continue
            # A tree standing with this session's record in it is held, though its HEAD is detached
            # and so names no branch above: a rebase under way is not a landing.
            found[(str(common), item)] = Stood(item, HELD if other else LANDED,
                                               _text(entry.get("branch")), tree,
                                               _text(entry.get("taken")))
    newest = sorted(found.values(), key=_taken_at, reverse=True)
    return [one for one in newest if one.held] + [one for one in newest if not one.held]


def unread(session: str, roots: Iterable[str | Path]) -> Path | None:
    """The file keeping what `session` took, where it is there and cannot be read, or None. ⛔ Asked
    where `standing` found nothing: a damaged file reads there as a session that took nothing."""
    for root in roots:
        path = sessions_path(root, session) if session else None
        if path is not None and path.exists() and not isinstance(
                (read_record(path) or {}).get("claims"), list):
            return path
    return None


@dataclass(frozen=True)
class InFlight:
    """What a session holds in one clone, and what of the answer could not be read."""

    held: list[Stood]
    unread: list[str]
    # The session a held claim was taken over from, by the tree's path, where it was taken over.
    previous: dict[str, str]


def in_flight(session: str, root: str | Path) -> InFlight:
    """The items `session` holds in the clone `root` is in, and every record that went unread.

    ⛔ Wider than `standing`, whose two silences would read here as *nothing in flight*: no readable
    identity answers nothing there, and a damaged holder record beside this session's own entry
    reads there as a landing. Here each is said, and the second is held. ⛔ A damaged record tied to
    no entry of this session may be another session's, so it is unread and never held. Whether a
    held item's work landed is the caller's to read: this module asks no host.
    """
    common = _common_dir(root)
    if common is None:
        return InFlight([], [f"{root} is in no repository whose records can be read"], {})
    if not session:
        return InFlight([], [f"this session carries no readable identity ({SESSION_ENV} unset), "
                             "so which claims are its own is unknown"], {})
    held = [one for one in standing(session, [root]) if one.held]
    missing: list[str] = []
    previous: dict[str, str] = {}
    damaged = unread(session, [root])
    if damaged is not None:
        missing.append(f"the record of what this session took, {damaged}, could not be read")
    kept = _sessions_in(common, session)
    entries = {_text(one.get("tree")): one for one in (_claims(kept) if kept is not None else [])}
    for path in sorted((common / "worktrees").glob(f"*/{RECORD_NAME}")):
        tree, branch = _tree_at(path.parent), _branch_at(path.parent)
        holding = read_record(path) or {}
        recorded = _text(holding.get("session"))
        if recorded == session:
            if not _held_for(holding, session):
                continue
            if _text(holding.get("previous")):
                previous[tree] = _text(holding.get("previous"))
            if any(one.tree == tree for one in held):
                continue
            # A detached HEAD, or a branch named by hand, names no item and has no entry: the
            # tree's leaf does.
            item = item_of(Path(tree).name) if tree else ""
            if item:
                held.append(Stood(item, HELD, branch, tree, _text(holding.get("taken"))))
            else:
                missing.append(f"which item the tree {tree or path.parent} holds could not be read")
        elif not recorded:
            missing.append(f"the holder record of the tree {tree or path.parent} could not be read")
            entry = entries.get(tree) if tree else None
            if entry is not None and _text(entry.get("item")):
                held.append(Stood(_text(entry.get("item")), HELD, _text(entry.get("branch")), tree,
                                  _text(entry.get("taken"))))
    return InFlight(sorted(held, key=_taken_at, reverse=True), missing, previous)


def _taken_at(one: Stood) -> str:
    return one.taken


def _record_of(tree: str) -> dict[str, object]:
    """The holder record of `tree` itself. ⚠️ Empty for a directory left where a tree stood,
    which resolves to the checkout around it."""
    place = tree_of(tree) if tree else None
    if place is None or place[0] != Path(tree).resolve():
        return {}
    return read_record(place[1]) or {}


def _held_for(held: Mapping[str, object], session: str) -> bool:
    """Whether a record says `session` holds the claim. ⛔ Not once that session handed it over,
    though the record still names it until another takes the claim."""
    return (bool(session) and _text(held.get("session")) == session
            and _moment(held.get("handed_over")) is None)


# --- the verdict --------------------------------------------------------------


def trees_for(root: str | Path, item: str) -> list[str]:
    """Every tree of `root`'s repository whose branch is a claim on `item`. Empty where none is.

    ⚠️ A root git cannot read is no repository, so no claim can stand in it: it answers empty.
    """
    listed = subprocess.run(["git", "-C", str(root), "worktree", "list", "--porcelain"],
                            capture_output=True, text=True, check=False)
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
    # What a claim read as before it was taken over, for the sentence that says so.
    was: str = ""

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
                    f"It is not this session's claim ({CITATION}). The session holding it can give "
                    "it up, its branch and tree kept, with `holder.py hand-over`.")
        if self.kind == NO_IDENTITY:
            return (f"holder: session {short(self.holder)} holds {what}{where}, and this caller "
                    f"carries no readable session identity ({SESSION_ENV} unset), which is never "
                    f"read as the holder ({CITATION}).")
        if self.kind == ENDED:
            return (f"holder: session {short(self.holder)}, which held {what}{where}, ended; the "
                    f"next session to go back to the tree takes it over ({CITATION}).")
        if self.kind == HANDED_OVER:
            return (f"holder: session {short(self.holder)}, which held {what}{where}, handed it "
                    f"over; the next session to go back to the tree takes it over ({CITATION}).")
        if self.kind == GAVE_UP:
            return (f"holder: this session handed {what}{where} over, so it changes nothing there "
                    f"any more ({CITATION}). To take it back, enter the tree again with the entry "
                    "tool, or run `holder.py adopt`.")
        if self.kind == TAKEN_OVER and self.was == GAVE_UP:
            return (f"{TOOK_OVER} this session took back {what}{where}, which it had handed over; "
                    f"say so in the reply ({CITATION}).")
        if self.kind == TAKEN_OVER:
            why = {HANDED_OVER: "which handed it over",
                   CRASHED: "which recorded no end"}.get(self.was, "which ended")
            return (f"{TOOK_OVER} this session took over {what}{where} from session "
                    f"{short(self.holder)}, {why}; say so in the reply ({CITATION}).")
        return (f"holder: session {short(self.holder)} holds {what}{where}{age} and recorded no "
                f"end, so it may have crashed or may be waiting on a person. Ask the person: take "
                f"it over (`holder.py adopt`), or leave it. Never taken over unasked ({CITATION}).")


def classify(held: Mapping[str, object] | None, session: str,
             at: datetime) -> tuple[str, str, int | None]:
    """`(the reading, the recorded holder, the lease's age)` of a record for `session`. Writes
    nothing: every caller that acts on it holds the record's lock across this and the write."""
    holder = _text(held.get("session")) if held else ""
    if not held or not holder:
        return FREE, "", None
    lease = _moment(held.get("lease"))
    age = int((at - lease).total_seconds()) if lease else None
    if not session:
        return NO_IDENTITY, holder, age
    if _moment(held.get("handed_over")) is not None:
        return GAVE_UP if session == holder else HANDED_OVER, holder, age
    if session == holder:
        return HOLDS, holder, age
    if _moment(held.get("ended")) is not None:
        return ENDED, holder, age
    if age is None or age > LEASE_SECONDS:
        return CRASHED, holder, age
    return OTHER, holder, age


def verdict_at(path: Path, tree: str, session: str, *, take_over: bool = True,
               take_back: bool = False, now: datetime | None = None) -> Verdict:
    """The verdict on one record, acting on it under its lock.

    ⛔ The holder coming back clears its own end mark and renews its lease: a session that resumed
    under its id is live, and leaving the mark would let another session take its claim. ⛔ An
    ended holder is taken over here, compared and set under one lock, so of two sessions meeting
    one mark exactly one takes it. A claim handed over is taken over the same way; the session that
    handed it over gets it back only where the caller says `take_back`, which entering the tree
    does and no other call may.
    """
    if not path.exists():
        return Verdict(FREE, tree=tree, session=session)
    at = now or _now()
    with _locked(path):
        held = read_record(path)
        kind, holder, age = classify(held, session, at)
        if held is not None and kind == HOLDS and held.get("ended"):
            held["ended"] = None
            held["lease"] = _stamp(at)
            _write(path, held)
        if take_over and (kind in (ENDED, HANDED_OVER) or (kind == GAVE_UP and take_back)):
            return _taken(path, tree, session, at, (kind, holder, age))
        return Verdict(kind, tree, holder, session, age)


def _taken(path: Path, tree: str, session: str, at: datetime,
           reading: tuple[str, str, int | None]) -> Verdict:
    """Write `session` as the holder over what `classify` read. ⛔ Called under the record's lock."""
    was, holder, age = reading
    previous = "" if was == GAVE_UP else holder
    _write(path, _fresh(session, at, previous or None))
    _note_taken(path, session, at, previous)
    return Verdict(TAKEN_OVER, tree, holder, session, age, was)


def verdict_for_tree(tree: str | Path, session: str, *, take_over: bool = True,
                     take_back: bool = False, now: datetime | None = None) -> Verdict:
    path = record_path(tree)
    if path is None:
        return Verdict(FREE, tree=str(tree), session=session)
    return verdict_at(path, str(tree), session, take_over=take_over, take_back=take_back, now=now)


RANK = {OTHER: 0, NO_IDENTITY: 0, CRASHED: 0, GAVE_UP: 0, TAKEN_OVER: 1, ENDED: 1, HANDED_OVER: 1,
        HOLDS: 2, FREE: 3}


def _rank(reading: Verdict) -> int:
    """A refusal before a takeover before holding before free: the strongest reading answers."""
    return RANK[reading.kind]


def verdict(root: str | Path, item: str, session: str | None = None, *, take_over: bool = True,
            now: datetime | None = None) -> Verdict:
    """The verdict for `session` (this shell's, where none is given) on `item` in `root`'s repository.

    ⛔ The repository and the item key it, never the tree a call names: a § 50 leg writes from an
    attempt's tree, and two sessions in one checkout share every per-item store.
    """
    asker = identity() if session is None else session
    readings = [verdict_for_tree(tree, asker, take_over=take_over, now=now)
                for tree in trees_for(root, item)]
    if not readings:
        return Verdict(FREE, session=asker)
    return min(readings, key=_rank)


def require(root: str | Path, item: str, what: str, session: str | None = None) -> str | None:
    """Refuse `what` unless the asking session may act on `item`; the took-over line, where one is.

    Raises `HolderError` naming the holder; returns the line a takeover prints, else None.
    """
    reading = verdict(root, item, session)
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
          now: datetime | None = None) -> Verdict:
    """Take over a claim whose holder recorded no end, or take back one this session handed over.
    ⛔ Over another session's claim it is run only on the person's answer, and
    compared and set under the record's lock: a holder that refreshed or ended meanwhile is read as
    it stands at the write."""
    asker = identity() if session is None else session
    if not asker:
        raise HolderError(f"refused: adopting item {item}'s claim needs a readable session "
                          f"identity ({SESSION_ENV}) ({CITATION}).")
    at = now or _now()
    for tree in trees_for(root, item):
        path = record_path(tree)
        if path is None or not path.exists():
            continue
        with _locked(path):
            kind, holder, age = classify(read_record(path), asker, at)
            if kind in (CRASHED, ENDED, HANDED_OVER, GAVE_UP):
                return _taken(path, tree, asker, at, (kind, holder, age))
            if kind == OTHER:
                raise HolderError(f"refused: adopting item {item}'s claim. "
                                  f"{Verdict(kind, tree, holder, asker, age).line(item)} A live "
                                  "holder is never taken over.")
    raise HolderError(f"refused: item {item} has no claim recorded as held by a session that may "
                      f"have crashed, so there is nothing to adopt ({CITATION}).")


def hand_over(root: str | Path, item: str, session: str | None = None,
              now: datetime | None = None) -> list[str]:
    """Give up this session's claim on `item`. The trees whose claim it gave up.

    ⛔ The record alone is written, compared and set under its lock, and only where it names the
    asker as the holder: no other session gives a claim up for it. No ref, tree, branch or change
    is touched, and no host is asked. The end mark goes with the hand-over, so a reader that knows
    the mark alone still reads the claim as open to the next session.
    """
    asker = identity() if session is None else session
    if not asker:
        raise HolderError(f"refused: handing item {item}'s claim over needs a readable session "
                          f"identity ({SESSION_ENV}) ({CITATION}).")
    at = now or _now()
    given: list[str] = []
    found: Verdict | None = None
    for tree in trees_for(root, item):
        path = record_path(tree)
        if path is None or not path.exists():
            continue
        with _locked(path):
            held = read_record(path)
            kind, holder, age = classify(held, asker, at)
            if held is None or kind != HOLDS:
                found = Verdict(kind, tree, holder, asker, age)
                continue
            _write(path, {**held, "handed_over": _stamp(at), "ended": _stamp(at)})
        given.append(tree)
        common = _common_of(path.parent)
        # A note left behind reads as nothing held: the record above is asked before it.
        with contextlib.suppress(OSError):
            _drop(_sessions_in(common, asker) if common is not None else None,
                  _branch_at(path.parent), _tree_at(path.parent))
    if not given:
        why = found.line(item) if found is not None else (
            f"No tree of this repository carries a recorded claim on it ({CITATION}).")
        raise HolderError(f"refused: handing item {item}'s claim over. {why} Only the session "
                          "holding a claim gives it up.")
    return given


# --- the hook arms ------------------------------------------------------------


def refresh(session: str, cwd: str | Path, now: datetime | None = None) -> int:
    """Renew the lease on every claim this session holds in the repository `cwd` is in. The count.

    ⛔ Read off the repository's metadata directories, never off the working directory's tree: a
    session standing in its tree only through a shell `cd` may report any directory of it. ⛔ A
    claim this session handed over is not one it holds: renewed, it would be taken back unasked.
    """
    if not session:
        return 0
    stamp = _stamp(now or _now())
    count = 0
    for path in records_from(cwd):
        with _locked(path):
            held = read_record(path)
            if held and _held_for(held, session):
                held["lease"] = stamp
                held["ended"] = None
                _write(path, held)
                count += 1
    return count


def mark_ended(session: str, cwd: str | Path, now: datetime | None = None) -> int:
    """Mark every claim this session holds in the repository `cwd` is in as ended. The count."""
    if not session:
        return 0
    stamp = _stamp(now or _now())
    count = 0
    for path in records_from(cwd):
        with _locked(path):
            held = read_record(path)
            if held and _held_for(held, session) and not held.get("ended"):
                held["ended"] = stamp
                _write(path, held)
                count += 1
    return count


class Readable(Protocol):
    def read(self) -> str: ...


def _payload(source: Readable) -> dict[str, object]:
    try:
        loaded: object = json.loads(source.read() or "{}")
    except ValueError:
        return {}
    return _block(loaded)


def hook(source: Readable) -> int:
    """The PostToolUse and SessionEnd arms. ⛔ Never refuses and never raises: a lease that could
    not be refreshed reads, at worst, as a holder put to the person."""
    try:
        payload = _payload(source)
        session = identity(payload, env={})
        cwd = _text(payload.get("cwd"))
        if not cwd:
            return 0
        if _text(payload.get("hook_event_name")) == "SessionEnd":
            mark_ended(session, cwd)
        else:
            refresh(session, cwd)
    except Exception:  # noqa: BLE001 -- a hook that raises would surface on every tool call
        return 0
    return 0


# --- a shell call, read by the shell's own quoting -----------------------------
#
# ⛔ Whether a character is quoted decides whether it is an operator, a comment or text, so a token
# here says so. A lexer handing back bare words cannot: `grep '<<' f` and a here-document read
# alike, and an apostrophe in a comment opens a quote the shell never sees.


@dataclass(frozen=True)
class _Token:
    """One word of a shell call with its quoting taken off, or one unquoted operator."""

    text: str
    operator: bool = False
    # Whether the shell rewrites the word before the command sees it: a variable or a brace list.
    expands: bool = False
    # Whether it carries an unquoted pattern character, which the shell matches against file names.
    globs: bool = False

    @property
    def literal(self) -> bool:
        return not (self.operator or self.expands or self.globs)


SHELL_OPERATORS = ("&>>", "<<<", "<<-", "&&", "||", ";;", "&>", ">>", ">&", ">|", "<<", "<&", "<>",
                   ";", "&", "|", "(", ")", "<", ">", "\n")
WRITES_TO = frozenset((">", ">>", ">|", ">&", "&>", "&>>", "<>"))
READS_FROM = frozenset(("<", "<&", "<<<"))
HERE_DOCUMENTS = frozenset(("<<", "<<-"))
_NAMES_A_VARIABLE = re.compile(r"\$[A-Za-z_0-9{@*#?!$-]")


class _Scan:
    """The tokens of one call. `whole` is false where part of it is a command or a document the
    scan does not read as one: a substitution, or a here-document."""

    def __init__(self, command: str) -> None:
        self._command = command
        self._at = 0
        self._word: list[str] = []
        self._open = self._quoted = self._expands = self._globs = self._braced = False
        self.tokens: list[_Token] = []
        self.whole = True
        while self._at < len(command):
            self._step()
        self._close()

    def _close(self) -> None:
        if self._open:
            text = "".join(self._word)
            listed = self._braced and ("," in text or ".." in text)
            self.tokens.append(_Token(text, expands=self._expands or listed, globs=self._globs))
        self._word = []
        self._open = self._quoted = self._expands = self._globs = self._braced = False

    def _add(self, text: str, length: int, *, quoted: bool = False) -> None:
        self._word.append(text)
        self._open = True
        self._quoted = self._quoted or quoted
        self._at += length

    def _step(self) -> None:
        command, at = self._command, self._at
        char, pair = command[at], command[at:at + 2]
        if pair == "\\\n":
            self._at += 2
        elif char == "\\":
            self._add(pair[1:], 2, quoted=True)
        elif char == "'":
            end = command.index("'", at + 1)
            self._add(command[at + 1:end], end + 1 - at, quoted=True)
        elif char == '"':
            self._double()
        elif char in " \t\r":
            self._close()
            self._at += 1
        elif char == "#" and not self._open:
            end = command.find("\n", at)
            self._at = len(command) if end < 0 else end
        elif char == "`" or pair in ("$(", "<(", ">(", "$'", '$"'):
            self.whole = False
            self._close()
            # What stands inside is still scanned for the paths it names, `$'…'` as a plain quote.
            self._at += 2 if char in "$<>" and pair[1:] == "(" else 1
        elif char == "$":
            self._expands = self._expands or bool(_NAMES_A_VARIABLE.match(command, at))
            self._add(char, 1)
        else:
            self._plain(char)

    def _plain(self, char: str) -> None:
        operator = next((one for one in SHELL_OPERATORS
                         if self._command.startswith(one, self._at)), "")
        if not operator:
            self._globs = self._globs or char in "*?["
            self._braced = self._braced or char == "{"
            self._add(char, 1)
            return
        if operator[0] in "<>" and not self._quoted and "".join(self._word).isdigit():
            # `2>`: the digits are the descriptor the operator is about, not a word.
            self._word, self._open = [], False
        self._close()
        self.tokens.append(_Token(operator, operator=True))
        self.whole = self.whole and operator not in HERE_DOCUMENTS
        self._at += len(operator)

    def _double(self) -> None:
        command, at = self._command, self._at + 1
        text: list[str] = []
        while command[at] != '"':
            pair = command[at:at + 2]
            if pair == "\\\n":
                at += 2
                continue
            if command[at] == "\\" and pair[1:] in ("$", "`", '"', "\\"):
                text.append(pair[1:])
                at += 2
                continue
            if command[at] == "`" or pair == "$(":
                self.whole = False
            elif _NAMES_A_VARIABLE.match(command, at):
                self._expands = True
            text.append(command[at])
            at += 1
        self._add("".join(text), at + 1 - self._at, quoted=True)


def _scan(command: str) -> _Scan | None:
    """The call's tokens, or None where a quote is never closed."""
    try:
        return _Scan(command)
    except (IndexError, ValueError):
        return None


def _paths_named(payload: Mapping[str, object]) -> list[Path]:
    """Every path a shell, edit or write call reaches: its working directory, the paths its input
    names, and each word of a shell command that names one. ⛔ A path not there yet counts where its
    directory is: a file written new into a tree is a write in it."""
    cwd = _text(payload.get("cwd"))
    named: list[str] = [cwd] if cwd else []
    tool_input = _block(payload.get("tool_input"))
    named += [_text(tool_input.get(key)) for key in PATH_KEYS if _text(tool_input.get(key))]
    command = _text(tool_input.get("command"))
    if command:
        scan = _scan(command)
        words = ([one.text for one in scan.tokens if not one.operator] if scan is not None
                 else command.split())
        for word in words[:WORDS_READ]:
            named.append(word.split("=", 1)[1] if word.startswith("-") and "=" in word else word)
    found: list[Path] = []
    for name in named:
        try:
            candidate = Path(name).expanduser()
            if not candidate.is_absolute():
                if not cwd:
                    continue
                candidate = Path(cwd) / candidate
            if candidate.exists() or candidate.parent.exists():
                found.append(candidate)
        except (OSError, RuntimeError, ValueError):
            continue
    return found


# --- whether a call goes back to a tree, or only reads it ---------------------
#
# ⛔ A list of what reads and never of what writes: a command nobody reviewed goes back. What a wrong
# answer costs is bounded either way, since it is asked only once a claim is open to the asker, and
# a live holder's refusal is decided before it.

PLAIN_READS = frozenset((
    ":", "[", "[[", "basename", "cat", "cksum", "cmp", "column", "cut", "diff", "dirname", "du",
    "echo", "egrep", "false", "fgrep", "grep", "head", "jq", "ls", "md5sum", "nl", "od", "printf",
    "pwd", "read", "readlink", "realpath", "sha256sum", "shasum", "sleep", "stat", "tail", "test",
    "tr", "true", "wc"))
# The words that stand before a command, and the ones that close what such a word opened.
BEFORE_A_COMMAND = frozenset(("!", "{", "command", "do", "elif", "else", "exec", "if", "then",
                              "until", "while"))
CLOSING_WORDS = frozenset(("done", "fi", "}"))
ASSIGNS = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\+?=")
# Per command, the long options that write a file or run a program, refused whole and abbreviated.
WRITING_LONG = {"sort": ("--output", "--compress-program"), "rg": ("--pre", "--hostname-bin")}
FIND_WRITES = ("-delete", "-fls", "-fprint")
FIND_RUNS = ("-exec", "-execdir", "-ok", "-okdir")
# `xargs` flags in the forms every implementation reads alike. A bare `-l`, `-i` or `-e` takes a
# value in one and none in another, so the word after it may be the command.
XARGS_ALONE = re.compile(r"-[0rtx]+|--null|--no-run-if-empty|-[nPLIsd].+")
XARGS_VALUED = re.compile(r"-[nPLIsd]")
_SED_ADDRESS = r"(?:\d+|\$|/(?:[^/\\]|\\.)*/)"
SED_PRINTS = re.compile(rf"\s*(?:(?:{_SED_ADDRESS}(?:,{_SED_ADDRESS})?)?\s*[pqd=])?\s*")
SED_OPTION = re.compile(r"-(?:[nEr]+e?|e)")
INDEX_REFRESHED = ("status", "diff")
# The toolkit's own scripts beside those a worker may run: what the restoring role runs, whose
# writes are the session's own reading record, and the two commands that decide the claim
# themselves, which the guard must not move first.
SCRIPT_READS: dict[str, tuple[str, ...] | None] = {
    "load.py": ("where", "session", "replay", "plan", "brief", "record", "claim-reading"),
    "save.py": ("form", "entry", "check", "recall", "memory"),
    "claim.py": ("status", "name", "in-flight", "route"),
    "practices.py": ("decide", "form", "read", "list", "show"),
    "product_documents.py": ("decide", "form", "check", "read"),
    "holder.py": ("whoami", "status", "adopt", "hand-over"),
    "surface.py": None,
}


def _inside(path: Path, tree: Path) -> bool:
    return path.expanduser().resolve().is_relative_to(tree.resolve())


def _writes_outside(operator: str, target: _Token | None, cwd: str, tree: Path,
                    moves: bool) -> bool:
    """Whether an output redirection goes to a descriptor or to a path outside `tree`."""
    if target is None or not target.literal or not target.text or target.text.startswith("!"):
        return False
    if operator == ">&" and (target.text.isdigit() or target.text == "-"):
        return True
    place = Path(target.text)
    if not place.is_absolute() and not target.text.startswith("~"):
        if moves or not cwd:
            return False
        place = Path(cwd) / place
    return not _inside(place, tree)


def _values_only(words: list[_Token], flags: tuple[str, ...]) -> bool:
    """Whether every word the shell rewrites stands as the value of an option in front of it: one
    of `flags`, or any long one where none is named. Anywhere else it may be an option itself."""
    return all(at > 0 and not words[at - 1].expands
               and (words[at - 1].text in flags if flags else words[at - 1].text.startswith("--"))
               for at, word in enumerate(words) if word.expands)


def _sed_prints(words: list[_Token]) -> bool:
    """Whether a `sed` call only prints: no option but the reviewed ones, and every part of its
    script an address and one of the commands that print, delete from the output or stop."""
    if any(word.expands for word in words):
        return False
    scripts: list[str] = []
    plain: list[str] = []
    at = 0
    while at < len(words):
        word = words[at].text
        at += 1
        if not word.startswith("-") or word == "-":
            plain.append(word)
        elif SED_OPTION.fullmatch(word) is None:
            return False
        elif word.endswith("e"):
            scripts += [one.text for one in words[at:at + 1]]
            at += 1
    scripts = scripts or plain[:1]
    return bool(scripts) and all(SED_PRINTS.fullmatch(part) for script in scripts
                                 for part in re.split(r"[;\n]", script))


def _script_reads(words: list[_Token], here: str) -> bool:
    """Whether an interpreter call runs one of this plugin's own scripts in a form that reads."""
    import research  # noqa: PLC0415 -- the reviewed forms, read only where a claim is open

    if not words or not words[0].literal or not _values_only(words, ()):
        return False
    script = (Path(here) / words[0].text).expanduser().resolve()
    if script.parent != HERE:
        return False
    rest = [word.text for word in words[1:]]
    if script.name == "load.py" and (not rest or (rest[0] == research.GLOBAL_FLAG
                                                  and len(rest) == 2)):
        # The restoring role's first call: the bare command, which prints what the project carries.
        return True
    return research.script_reason(script.name, rest, {**research.SCRIPTS, **SCRIPT_READS}) is None


def _git_reads(words: list[_Token]) -> bool:
    import research  # noqa: PLC0415 -- the reviewed forms, read only where a claim is open

    if not _values_only(words, ("-C",)):
        return False
    given = [word.text for word in words]
    if given[-2:] in (["branch", "--show-current"], ["worktree", "list"]):
        # Each in this one form, with nothing before it but the directory it is asked of.
        return len(given) == 2 or (len(given) == 4 and given[0] == "-C")
    return research.git_reason(given, (*research.GIT_READS, *INDEX_REFRESHED)) is None


def _find_reads(words: list[_Token], here: str) -> bool:
    if any(word.expands or word.text.startswith(FIND_WRITES) for word in words):
        return False
    for at, word in enumerate(words):
        if word.text in FIND_RUNS:
            run = words[at + 1:]
            ends = [end for end, one in enumerate(run) if one.text in (";", "+")]
            if not run or not _command_reads(run[:ends[0]] if ends else run, here):
                return False
    return True


def _command_reads(command: list[_Token], here: str) -> bool:
    """Whether one command, named bare, is on the reviewed list in the form it is given."""
    import research  # noqa: PLC0415 -- the reviewed forms, read only where a claim is open

    if not command or command[0].expands:
        return False
    name, words = command[0].text, command[1:]
    if name in PLAIN_READS:
        return True
    if name in research.INTERPRETERS:
        return _script_reads(words, here)
    if name == "git":
        return _git_reads(words)
    if name == "sed":
        return _sed_prints(words)
    if name == "find":
        return _find_reads(words, here)
    if name not in ("sort", "rg", "uniq") or any(word.expands for word in words):
        return False
    given = [word.text for word in words]
    if name == "uniq":
        # A second operand is the file it writes.
        return sum(not word.startswith("-") for word in given) <= 1
    for word in given:
        long = word.split("=", 1)[0]
        if len(long) > 2 and long.startswith("--") and any(
                one.startswith(long) for one in WRITING_LONG[name]):
            return False
        if name == "sort" and "o" in word and word.startswith("-") and not word.startswith("--"):
            return False
    return True


def _run_by(command: list[_Token]) -> list[_Token] | None:
    """What a command runs once the reviewed wrappers in front of it are taken off, or None where a
    wrapper's own words are not in a reviewed form."""
    rest = command
    while rest and rest[0].literal and rest[0].text in ("nice", "timeout", "xargs"):
        name, rest = rest[0].text, rest[1:]
        if name == "nice" and rest and rest[0].text == "-n":
            rest = rest[2:]
        elif name == "timeout":
            if not rest or not rest[0].literal or not rest[0].text[:1].isdigit():
                return None
            rest = rest[1:]
        elif name == "xargs":
            while rest and rest[0].text.startswith("-"):
                if not rest[0].literal:
                    return None
                if XARGS_VALUED.fullmatch(rest[0].text):
                    rest = rest[2:]
                elif XARGS_ALONE.fullmatch(rest[0].text):
                    rest = rest[1:]
                else:
                    return None
            # The words it adds come from its input, so only a command no option makes write.
            return rest if not rest or rest[0].text in PLAIN_READS else None
    return rest


def _only_reads(command: str, cwd: str, tree: Path) -> bool:
    """Whether every command of a shell call only reads, and none moves into `tree`.

    ⚠️ A substitution runs a command whose output the outer one is handed, so neither can be read
    off the text: a call carrying one goes back, and so does one with a here-document."""
    scan = _scan(command)
    if scan is None or not scan.whole or not scan.tokens:
        return False
    moves = any(one.text == "cd" for one in scan.tokens)
    commands: list[list[_Token]] = [[]]
    following = iter(scan.tokens)
    for token in following:
        if not token.operator:
            commands[-1].append(token)
        elif token.text in READS_FROM or token.text in WRITES_TO:
            target = next(following, None)
            if target is None or target.operator:
                return False
            if token.text in WRITES_TO and not _writes_outside(
                    token.text, target, cwd, tree, moves):
                return False
        else:
            commands.append([])
    here, moved = cwd, False
    for words in commands:
        while words and words[0].literal and words[0].text in BEFORE_A_COMMAND:
            words = words[1:]
        if not words or (len(words) == 1 and words[0].text in CLOSING_WORDS):
            continue
        if ASSIGNS.match(words[0].text):
            return False
        if words[0].text == "for" and [one.text for one in words[2:3]] in ([], ["in"]):
            continue
        if words[0].text != "cd":
            run = _run_by(words)
            if run is None or (run and not _command_reads(run, here)):
                return False
            continue
        if len(words) != 2 or not words[1].literal or words[1].text in ("", "-"):
            return False
        place = Path(words[1].text).expanduser()
        # Where an earlier `cd` stands in the call, whether it ran is unknown, so what a relative
        # one after it is relative to is too.
        if not place.is_absolute() and (moved or not here):
            return False
        here, moved = str(Path(here) / place), True
        if _inside(Path(here), tree):
            return False
    return True


def goes_back(payload: Mapping[str, object], tree: Path) -> bool:
    """Whether a guarded call goes back to `tree`, rather than only reading it. Every edit does,
    and so does a shell call that is not wholly made of reviewed reads, or could not be read."""
    if _text(payload.get("tool_name")) != "Bash":
        return True
    command = _text(_block(payload.get("tool_input")).get("command"))
    try:
        return not _only_reads(command, _text(payload.get("cwd")), tree)
    except Exception:  # noqa: BLE001 -- a call nobody could read is never read as only reading
        return True


def guard_answer(payload: Mapping[str, object]) -> dict[str, object]:
    """The `PreToolUse` answer on a shell, edit or write call: a refusal where it reaches into a
    tree whose claim another session holds, a note where it takes over a claim its holder ended or
    handed over.

    ⛔ The refusal is read first and covers a read too. Only once the claim is open is it asked what
    the call does: one that only reads leaves the record as it was, and says nothing.

    ⛔ The entry tool is `entering.py`'s; this arm holds the routes around it -- a shell `cd`, a
    command or an edit naming the tree's files by path -- which § 10 names as ways a session comes
    to stand in a tree.
    """
    if _text(payload.get("tool_name")) not in GUARDED_TOOLS:
        return {}
    session = identity(payload, env={})
    seen: set[Path] = set()
    took: list[str] = []
    for path in _paths_named(payload):
        found = tree_of(path)
        if found is None or found[1] in seen:
            continue
        seen.add(found[1])
        reading = verdict_at(found[1], str(found[0]), session, take_over=False)
        if reading.kind in (ENDED, HANDED_OVER, GAVE_UP):
            if not goes_back(payload, found[0]):
                continue
            reading = verdict_at(found[1], str(found[0]), session)
        if reading.refused:
            return {"hookSpecificOutput": {
                "hookEventName": "PreToolUse", "permissionDecision": "deny",
                "permissionDecisionReason": (
                    f"This call reaches into {found[0]}, and it is refused. {reading.line()} Only "
                    f"the session holding a claim works in its tree ({CITATION}); an auto-picked "
                    "start that lost the claim moves to its next candidate.")}}
        if reading.kind == TAKEN_OVER:
            took.append(reading.line())
    if not took:
        return {}
    said = " ".join(took)
    return {"systemMessage": said,
            "hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": said}}


def guard(source: Readable) -> str:
    try:
        answer = guard_answer(_payload(source))
    except Exception:  # noqa: BLE001 -- a guard that raises would block every shell call
        return ""
    return json.dumps(answer) if answer else ""


# --- self-test ----------------------------------------------------------------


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


def plant_repository(scratch: Path) -> tuple[Path, Path]:
    """A repository with one commit and a linked tree on `feature/7-x`: (main checkout, tree)."""
    main = scratch / "repo"
    main.mkdir()
    for args in (("init", "-q", "-b", "main"), ("config", "user.email", "t@t"),
                 ("config", "user.name", "t"), ("commit", "-q", "--allow-empty", "-m", "c")):
        command: list[str] = ["git", "-C", str(main), *args]
        subprocess.run(command, capture_output=True, check=False)
    tree = scratch / "trees" / "7-x"
    subprocess.run(["git", "-C", str(main), "worktree", "add", "-q", str(tree), "-b",
                    "feature/7-x"], capture_output=True, check=False)
    return main, tree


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
        searched.write_text(json.dumps({
            "item": "7", "searched": {"where": ["every file"], "for": "a behaviour"}, "read": [],
            "updated": [], "new_behaviour": [], "found_none": True}), encoding="utf-8")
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

    The read is slowed so the two overlap; planted with the lock away both take it over, which is
    the check reddening on what it claims to hold."""
    # The suite widens the window and plants the lock away through the module, and puts both back.
    module = sys.modules[__name__]
    original = read_record

    def slow(path: Path) -> dict[str, object] | None:
        held = original(path)
        time.sleep(0.2)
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
                setattr(module, "read_record", slow)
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
        module, scripts = sys.modules[__name__], out / "scripts"
        kept_here, kept = HERE, goes_back
        setattr(module, "HERE", scripts)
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
    sub.add_parser("guard", help="the PreToolUse arm on a shell, edit or write call")
    for name in ("status", "adopt", "hand-over"):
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
    if command == "guard":
        said = guard(sys.stdin)
        if said:
            print(said)
        return 0
    if command == "status":
        reading = verdict(arguments.root, arguments.item, take_over=False)
        print(reading.line(arguments.item))
        return 1 if reading.refused else 0
    if command == "hand-over":
        try:
            given = hand_over(arguments.root, arguments.item)
        except HolderError as error:
            print(str(error))
            return 1
        print(f"handed over: item {arguments.item}'s claim (tree {', '.join(given)}). Its "
              "published ref, branch, tree and open change are untouched, and the next session to "
              "enter the tree takes the claim over. Stop any agent this session has working there "
              "and leave the tree now: once another session holds the claim, every shell call "
              f"standing in it is refused ({CITATION}).")
        return 0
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
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
