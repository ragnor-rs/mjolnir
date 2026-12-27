from __future__ import annotations

import hashlib
import json
import math
import os
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Callable, TYPE_CHECKING, Union

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from _values import Block, Value, as_block, as_text, as_value  # noqa: E402

if TYPE_CHECKING:
    Held = list[tuple[Path, Block]]
    Table = dict[int, tuple[int, str, str]]
    GitRun = Callable[[str, list[str]], tuple[int, str]]
    HostRun = Callable[[list[str], int], tuple[int, str]]
    HostRunIn = Callable[[list[str], str, int], tuple[int, str]]
    Started = Callable[[int, str], str]
    TreeRead = Callable[[str], tuple[str, bool, Union[str, None]]]
    # (the tree's branch, the base it is pushed against, every path, or why not)
    ChangeRead = Callable[[str], tuple[str, str, list[str], Union[str, None]]]

# ⛔ The merge guard makes up to this many host reads in one call, and a hook the
# harness kills is a merge held to nothing -- so the two figures multiplied stay
# inside the carrier's own timeout, which the self-test of `enforce.py` asserts off the
# carrier.
HOST_TIMEOUT = 5

# How much of a command a report quotes.
SHOWN = 160


def _number(value: Value) -> float:
    """`float(value or 0)`, for a figure read back from a lease or a configuration."""
    if not value:
        return 0.0
    if isinstance(value, (int, float, str)):
        return float(value)
    raise TypeError(f"float() argument must be a string or a number, not "
                    f"'{type(value).__name__}'")


def _whole(value: Value, absent: int) -> int:
    """`int(value or absent)`, for a figure read back from a lease or a configuration."""
    if not value:
        return absent
    if isinstance(value, (int, float, str)):
        return int(value)
    raise TypeError(f"int() argument must be a string or a number, not "
                    f"'{type(value).__name__}'")


# --- the store --------------------------------------------------------------
#
# ⛔ Derived, never configured. A lease is not an artifact a role hands the next
# one (§ 11's store), and nothing reads it to decide what to do next: it is this
# guard's own scratch, and a key for it would be one more thing an adopting
# project has to get right before anything is held.
#
# ⚠️ Under the system temp directory **on purpose**, which is the one place § 11
# warns a store does not survive a reboot. For a lease that is the wanted
# behaviour and not a cost: a reboot releases the resource too, so a lease that
# outlived one would hold a place on something that is no longer running.


def store_key(skills_root: str | Path, git: GitRun | None = None) -> str:
    """What one project's leases are counted under, the same from every tree of it.

    ⛔ **The repository and not the tree** (§ 7 → A lease on an exclusive resource):
    the repository's common git directory, which every work tree of it and every
    subdirectory resolves to alike, with the skills root's place inside its tree,
    so two projects living in one repository still count apart. Keyed by the
    skills root's own path, a session in a sibling tree wrote its leases where
    this one never read, and `subject: tree` queued nothing against it.

    Where git answers nothing — no repository, no git on the path, a read that
    timed out — the key is the skills root's resolved path, which is what every
    project was keyed by before, so a directory with no repository behind it
    keeps its one place.
    """
    root = str(Path(skills_root).resolve())
    code, out = (git or _run_git)(root, ["rev-parse", "--git-common-dir", "--show-prefix"])
    lines = out.split("\n") if code == 0 else []
    if not lines or not lines[0].strip():
        return root
    common = Path(lines[0].strip())
    if not common.is_absolute():
        common = Path(root) / common
    prefix = lines[1].strip().strip("/") if len(lines) > 1 else ""
    return f"{common.resolve()}\0{prefix}"


def store_for(skills_root: str | Path, git: GitRun | None = None) -> Path:
    """Where this project's leases live.

    Keyed by a digest of `store_key` rather than by a path, so two projects on
    one machine never share a place and nothing about either of them is written
    into a directory name.
    """
    return _store_at(store_key(skills_root, git))


def _store_at(key: str) -> Path:
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
    return Path(tempfile.gettempdir()) / "mjolnir-leases" / digest


# ⛔ Fixed, and never read from TMPDIR, HOME or an XDG variable: each of those follows
# the environment, and two sessions of one user standing in different environments
# would each count alone. A module name so that a suite can point it elsewhere.
SHARED_BASE = Path("/tmp")

# How long what a project states about a shared resource stands with no session of that
# project reading the resource. A project that left the machine stops ruling the cap.
STATED_FOR = 7 * 24 * 60 * 60


def shared_root(make: bool = True) -> tuple[Path | None, str]:
    """(where this user's shared stores live, "") or (None, why it cannot be used).

    ⛔ Every user can write in the directory this one is made in, so what stands at the
    name is trusted only where it is a real directory of this user, closed to others.
    """
    kept = SHARED_BASE / f"mjolnir-{os.getuid()}"
    if make:
        try:
            kept.mkdir(mode=0o700)
        except FileExistsError:
            pass
        except OSError as error:
            return None, f"{kept} could not be made ({type(error).__name__})"
    try:
        found = os.lstat(kept)
    except OSError as error:
        return None, f"{kept} could not be read ({type(error).__name__})"
    if stat.S_ISLNK(found.st_mode):
        return None, f"{kept} is a symbolic link"
    if not stat.S_ISDIR(found.st_mode):
        return None, f"{kept} is not a directory"
    if found.st_uid != os.getuid():
        return None, f"{kept} belongs to another user"
    if found.st_mode & 0o077:
        return None, f"{kept} is open to other users"
    return kept / "shared", ""


def shared_store(name: str) -> tuple[Path | None, str]:
    """(where the places on one shared resource live, "") or (None, why not)."""
    root, why = shared_root()
    if root is None:
        return None, why
    store = root / hashlib.sha256(name.encode("utf-8")).hexdigest()[:16]
    try:
        store.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        return None, f"{store} could not be made ({type(error).__name__})"
    if not os.access(store, os.W_OK | os.X_OK):
        return None, f"{store} cannot be written"
    return store, ""


def shared_stores() -> list[Path]:
    """Every shared store of this user that exists, none being made by the asking."""
    root, _why = shared_root(make=False)
    if root is None:
        return []
    try:
        return sorted(one for one in root.iterdir() if one.is_dir())
    except OSError:
        return []


def _sharing(entry: Block) -> Block:
    return as_block(entry.get("_shared"))


def _resource(entry: Block) -> str:
    """What a lease and a ticket on this entry are matched by."""
    return str(_sharing(entry).get("name") or entry.get("name"))


def _whose(entry: Block) -> str:
    """The project a reading of this entry is made for, or `""` where nothing is shared."""
    return as_text(_sharing(entry).get("id"))


def _held_key(project: Value, key: Value) -> str:
    """A holding key as it is compared: with its project, where it carries one.

    ⛔ One session running one command in two projects has one call key, so without the
    project a call in the second would be answered from the lease of the first.
    """
    return f"{project}\0{key}" if project else str(key)


def _lease_key(lease: Block) -> str:
    return _held_key(lease.get("project_id"), lease.get("key"))


def _lined(entry: Block) -> bool:
    """Whether the places in line count against a call: a line stated, or a shared entry.

    ⛔ Every shared entry, whatever this project states about waiting: another project's
    session may be in line, and a call that did not look would overtake it.
    """
    return entry.get("wait_holds_for") is not None or bool(_sharing(entry))


def _signed(entry: Block, record: Block) -> Block:
    """A lease or a ticket, naming its project where the resource is shared."""
    told = _sharing(entry)
    if not told:
        return record
    return {**record, "project": told.get("project"), "project_id": told.get("id")}


def _with_terms(entry: Block, lease: Block) -> Block:
    """A lease signed, with what its own project states about when it ends (§ 7).

    ⛔ Written by the project that took it, so that no other project's settings end it
    or leave it out of the count.
    """
    if entry.get("room") is not None:
        # What tells a holder that was asked about from one that was not (`_promised`).
        lease = {**lease, "room": True}
    if not _sharing(entry):
        return lease
    return {**_signed(entry, lease), "stated": {
        key: entry.get(key) for key in ("grace", "probe_reaches", "background_end")
    }}


def _statements(store: Path, now: float) -> Held:
    """What each project states about one shared resource, the lapsed ones removed."""
    found: Held = []
    try:
        files = sorted(one for one in store.iterdir() if one.suffix == ".project")
    except OSError:
        return []
    for path in files:
        told = _read_lease(path)
        if told is None or now - _number(told.get("at")) >= STATED_FOR:
            path.unlink(missing_ok=True)
            continue
        found.append((path, told))
    return found


def _cap(entry: Block, store: Path, now: float) -> int:
    """How many may hold it: the smallest cap any project sharing it states."""
    own = _whole(entry.get("cap"), 1)
    if not _sharing(entry):
        return own
    return min([own, *(_whole(told.get("cap"), own) for _path, told in _statements(store, now))])


def _publish(path: Path, record: Block) -> None:
    """Write a record under a name nobody holds, seen whole or not at all.

    ⛔ Written beside the name and linked to it: a reader deletes a lease it cannot
    parse, so one opened and then filled could be deleted half written, and its holder
    would run uncounted. A filesystem that refuses links takes the plain exclusive
    write, with that gap. Raises `FileExistsError` where the name is taken.
    """
    handle, beside = tempfile.mkstemp(dir=str(path.parent), suffix=".new")
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as out:
            json.dump(record, out)
        try:
            os.link(beside, path)
        except FileExistsError:
            raise
        except OSError:
            with open(path, "x", encoding="utf-8") as plain:
                json.dump(record, plain)
    finally:
        Path(beside).unlink(missing_ok=True)


def _lease_files(store: Path) -> list[Path]:
    try:
        return sorted(p for p in store.iterdir() if p.suffix == ".json")
    except OSError:
        return []


# What a record beside a resource is counted or ordered by.
FIGURES = ("taken", "ttl", "until", "arrived", "at", "cap", "admitted")


def _read_lease(path: Path) -> Block | None:
    """A lease, a ticket or a statement, or `None` where it is no record of this arm's.

    ⛔ One whose figures are no figures is none either: every reader counts by them, and
    in a store several projects share one such file would stop the exits of them all.
    """
    try:
        loaded: object = json.loads(path.read_text(encoding="utf-8"))
        read = as_value(loaded)
    except (OSError, ValueError):
        return None
    if not isinstance(read, dict):
        return None
    figures = [read.get(key) for key in FIGURES] + [as_block(read.get("stated")).get("grace")]
    if any(one is not None and (isinstance(one, bool) or not isinstance(one, (int, float))
                                or not math.isfinite(one)) for one in figures):
        return None
    return read


def _ticket_files(store: Path) -> list[Path]:
    try:
        return sorted(p for p in store.iterdir() if p.suffix == ".ticket")
    except OSError:
        return []


def live_tickets(store: Path, resource: Value, now: float) -> Held:
    """Every place in line for one resource, first arrival first, the stale ones removed.

    ⛔ A ticket is kept by its waiter reading the resource again, and never by the
    call that wrote it: a wait has a hard time limit, and a ticket that died with
    its call would put its waiter at the back each time it waited again.
    """
    found: Held = []
    for path in _ticket_files(store):
        ticket = _read_lease(path)
        if ticket is None or now > _number(ticket.get("until")):
            path.unlink(missing_ok=True)
            continue
        if ticket.get("resource") == resource:
            found.append((path, ticket))
    # The file name breaks a tie, so every reader sees one order.
    def arrival(one: tuple[Path, Block]) -> tuple[float, str]:
        return _number(one[1].get("arrived")), one[0].name

    return sorted(found, key=arrival)


def _tickets(entry: Block, store: Path, now: float) -> Held:
    """`live_tickets` for one entry."""
    return live_tickets(store, _resource(entry), now)


def _ticket_path(entry: Block, store: Path, session: str | None) -> Path:
    who = _held_key(_whose(entry), session)
    digest = hashlib.sha256(f"{_resource(entry)}\0{who}".encode("utf-8")).hexdigest()[:24]
    return store / f"{digest}.ticket"


def _ahead(tickets: Held, session: str | None, project: str = "") -> int:
    """How many in line are ahead of this session: everyone, where it holds no ticket."""
    for count, (_path, ticket) in enumerate(tickets):
        if ticket.get("session") == session and (ticket.get("project_id") or "") == project:
            return count
    return len(tickets)


def live_leases(store: Path, now: float) -> Held:
    """Every lease still counting, with the expired ones removed on the way past.

    ⛔ Expiry is applied on every read rather than by anything sweeping on a
    schedule. There is no process here that runs when no session is running, so a
    lease that only a sweep could remove would be a place held until somebody
    happened to take the next one.
    """
    found: Held = []
    for path in _lease_files(store):
        lease = _read_lease(path)
        if lease is None:
            # ⚠️ A file this cannot parse is removed rather than counted: it was
            # written by this arm or by nothing, and counting it would hold a
            # place against a record no release could ever match.
            path.unlink(missing_ok=True)
            continue
        if now - _number(lease.get("taken")) >= _number(lease.get("ttl")):
            path.unlink(missing_ok=True)
            continue
        found.append((path, lease))
    return found


def _call_key(session: str, command: str) -> str:
    """One command of one session: what names a merge prompt's note.

    ⚠️ Two identical commands in flight in one session share it.
    """
    return hashlib.sha256(f"{session}\0{command}".encode("utf-8")).hexdigest()[:16]


def occupancy(entry: Block, leases: Held, counted: int | None,
              now: float) -> tuple[int, set[str], set[str]]:
    """What is compared against `cap`: the resource's own count plus the young leases.

    Returns (the sum, every key holding a lease, the keys the sum added). ⛔ The
    second is not the third: a holder the probe already counts still holds its
    place, so a second call under its key is answered from its lease.

    `counted` is `None` where the count could not be established, and then no
    lease is left out: nothing reported the holder a lease would be left out for.

    ⛔ A sum and never a maximum of the two: a build
    started outside the loop holds the resource with no lease, while one just
    launched holds a lease the resource does not report yet, and reading the two
    as a maximum lets a third through a cap of two.

    ⛔ Distinct keys rather than lease files, which is what `subject` decides: two
    sessions in one tree share one place, and two calls each hold their own.

    ⛔ A shared lease is left out by the `grace` it carries and never by this entry's,
    and one of another project only where both probes count the whole machine: a probe
    that sees one project has not seen the other's holder, whatever its age.
    """
    asked = entry.get("probe") is not None and counted is not None
    keys: set[str] = set()
    added: set[str] = set()
    for _path, lease in leases:
        if lease.get("resource") != _resource(entry):
            continue
        key = _lease_key(lease)
        keys.add(key)
        grace = entry.get("grace")
        if _sharing(entry):
            told = as_block(lease.get("stated"))
            seen = lease.get("project_id") == _whose(entry) or (
                told.get("probe_reaches") == entry.get("probe_reaches") == "machine")
            grace = told.get("grace") if seen else None
        age = now - _number(lease.get("taken"))
        # ⛔ A place a wait handed over always counts: nothing is running under it
        # yet, so no count the resource reports can have seen it.
        if lease.get("handed") or not asked or grace is None or age <= _whole(grace, 0):
            added.add(key)
    return (counted or 0) + len(added), keys, added


def take(entry: Block, store: Path, key: str, session: str, command: str,
         background: bool, counted: int, now: float, call: str = "",
         agent: str = "") -> tuple[Path | None, bool, int, int]:
    """Take a place, or report that there is none.

    Returns (the lease this call wrote or None, taken, occupancy as it stood, cap)
    — the path because a caller taking places on several resources has to be able
    to give back the ones it took when a later one refuses.

    ⛔ The place is written **before** the count is read back, which is the same
    test-and-set the claim on a work item takes and for the same reason: counting
    and then writing lets two sessions each read the last place as free. A lease
    that puts the resource over its cap is removed again, so the bias is towards
    refusing rather than towards two holders.

    ⛔ Where the resource keeps a line (`wait_holds_for`), a place a wait handed
    this session is the one this call takes, and everyone in line ahead of this
    session counts against the cap: a call that never waited does not take the
    place somebody is waiting for.

    `call` is the harness's id for the call, which the lease keeps so that the end of
    another call is not read as the end of this one.
    """
    cap = _cap(entry, store, now)
    held = live_leases(store, now)
    queued = _lined(entry)
    handed = _handed_to(entry, held, session) if queued else None
    standing, keys, _added = occupancy(entry, held, counted, now)
    if handed is None and _held_key(_whose(entry), key) in keys:
        # The place is already this key's -- the `tree` case, where a second call
        # from the same tree takes no second place. ⛔ No path comes back, because
        # this call did not write the lease and must not give back a place a
        # sibling session is holding.
        if queued and entry.get("room") is not None:
            # ⛔ Out of line too: under `room` anyone in line keeps every later call off,
            # and this session has its place.
            _ticket_path(entry, store, session).unlink(missing_ok=True)
        return None, True, standing, cap

    store.mkdir(parents=True, exist_ok=True)
    ticket = next((one for path, one in _tickets(entry, store, now)
                   if path == _ticket_path(entry, store, session)), None) if queued else None
    arrived = (handed[1] if handed is not None else ticket or {}).get("arrived")
    try:
        path = _write_lease(entry, store, key, session, command, background, now, call, agent,
                            None if handed is None else handed[1], arrived)
    except OSError:
        # ⛔ A store that cannot be written is a guard holding nothing, which is
        # the open direction for a call: the answer says so rather than refusing.
        return None, True, standing, cap
    if handed is not None:
        if _removed(handed[0]):
            _ticket_path(entry, store, session).unlink(missing_ok=True)
            standing, _keys, _added = occupancy(entry, live_leases(store, now), counted, now)
            return path, True, standing, cap
        if _holds_a_place(entry, store, key, now, but=path):
            path.unlink(missing_ok=True)
            return None, True, standing, cap

    # ⛔ The cap is read again after the lease is written: a project that stated a
    # smaller one meanwhile did so before writing its own lease.
    cap = _cap(entry, store, now)
    standing, _keys, _added = occupancy(entry, live_leases(store, now), counted, now)
    ahead = _ahead(_tickets(entry, store, now), session, _whose(entry)) if queued else 0
    if standing + ahead > cap:
        path.unlink(missing_ok=True)
        return None, False, standing - 1, cap
    if queued:
        _ticket_path(entry, store, session).unlink(missing_ok=True)
    return path, True, standing, cap


def _write_lease(entry: Block, store: Path, key: str, session: str, command: str,
                 background: bool, now: float, call: str, agent: str,
                 handed: Block | None = None, arrived: Value = None) -> Path:
    lease = _with_terms(entry, {
        "resource": _resource(entry),
        "subject": entry.get("subject"),
        "key": key,
        "session": session,
        "command": command[:SHOWN],
        "said": _call_key(session, command),
        "background": bool(background),
        "taken": now,
        "ttl": _whole(entry.get("ttl"), 1),
        **({"call": call} if call else {}),
        **({"agent": agent} if agent else {}),
        **({"handed_at": handed.get("taken")} if handed is not None else {}),
        **({"arrived": arrived} if arrived is not None else {}),
    })
    path = store / f"{hashlib.sha256(json.dumps(lease, sort_keys=True).encode()).hexdigest()[:24]}.json"
    _publish(path, lease)
    return path


def _handed_to(entry: Block, held: Held, session: str | None) -> tuple[Path, Block] | None:
    return next(((path, lease) for path, lease in held
                 if lease.get("handed") and lease.get("resource") == _resource(entry)
                 and _of_session(entry, lease, session)), None)


def _removed(path: Path) -> bool:
    try:
        path.unlink()
    except OSError:
        return False
    return True


def _of_session(entry: Block, record: Block, session: str | None) -> bool:
    """Whether a lease is this session's, taken for the project this entry is read for."""
    return (record.get("session") == session
            and (record.get("project_id") or "") == _whose(entry))


def _holds_a_place(entry: Block, store: Path, key: str, now: float,
                   but: Path | None = None) -> bool:
    """Whether a call under this key, other than `but`'s, is in its place, not merely owed one."""
    return any(
        lease.get("resource") == _resource(entry)
        and _lease_key(lease) == _held_key(_whose(entry), key)
        and not lease.get("handed") and path != but
        for path, lease in live_leases(store, now)
    )


def release_tree_places(store: Path | None, tree: str | Path, now: float) -> list[Block]:
    """`release_tree` over this repository's store, where one is named, and every shared one."""
    return [lease for one in ([] if store is None else [store]) + shared_stores()
            for lease in release_tree(one, tree, now)]


def tree_giver(skills_root: str | Path) -> Callable[[str], str]:
    """What a removal calls with the tree it removed: its places given back, in words."""
    def give(tree: str) -> str:
        given = release_tree_places(store_for(skills_root), tree, time.time())
        return (f"{len(given)} place(s) given back on "
                + ", ".join(sorted({str(lease.get("resource")) for lease in given}))
                if given else "")

    return give


def release_tree(store: Path, tree: str | Path, now: float) -> list[Block]:
    """Give back every `subject: tree` place held by `tree` or a directory below it.

    The rule is schema § 10 → *The resource a merged change's tree holds*. ⛔ Whichever session
    took the place and whether or not its call was backgrounded: the caller has already read the
    tree's resource back as stopped, which is what a backgrounded place waits on. A `subject: call`
    place carries a digest and no tree, so it is never matched here.
    """
    try:
        held = os.path.realpath(str(tree))
    except OSError:
        return []
    given: list[Block] = []
    for path, lease in live_leases(store, now):
        if lease.get("subject") != "tree":
            continue
        stated = str(lease.get("key") or "")
        # ⚠️ Absolute or nothing: a relative key would resolve against wherever this process
        # stands, which may be the very tree being released.
        if not os.path.isabs(stated):
            continue
        key = os.path.realpath(stated)
        if key != held and not key.startswith(held.rstrip(os.sep) + os.sep):
            continue
        path.unlink(missing_ok=True)
        given.append(lease)
    return given


def _run_git(directory: str, args: list[str]) -> tuple[int, str]:
    try:
        proc = subprocess.run(["git", "-C", directory, *args], capture_output=True,
                              text=True, timeout=HOST_TIMEOUT)
    except (OSError, subprocess.SubprocessError):
        return 1, ""
    return proc.returncode, proc.stdout.strip()
