from __future__ import annotations

import contextlib
import fnmatch
import functools
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import TYPE_CHECKING, Callable, NamedTuple, Protocol, Sequence

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import spend as position  # noqa: E402
from _undisturbed import undisturbed  # noqa: E402
from _guard_answers import Reading, _deny  # noqa: E402
from _leases import (  # noqa: E402
    SHOWN, _ahead, _call_key, _cap, _held_key, _holds_a_place, _lease_key, _lined, _number,
    _of_session, _read_lease, _removed, _resource, _run_git, _sharing, _signed, _statements,
    _ticket_path, _tickets, _whole, _whose, _write_lease, live_leases, occupancy, shared_store,
    store_for, store_key, take,
)
from _values import Block, Value, as_block, as_blocks, as_list, as_text, as_value  # noqa: E402
from config import Config  # noqa: E402

if TYPE_CHECKING:
    from _leases import GitRun, Held, Started, Table


class ShellRun(Protocol):
    """A project's own command run whole from a root, as `_run_in_shell` runs it."""

    def __call__(self, command: str, root: str | Path, timeout: float,
                 told: dict[str, str] | None = None, /) -> tuple[int, str]: ...


LEASE_CITATION = ("schema § 7 → A lease on an exclusive resource, and the exit paths that "
                  "release it")

SHARED_CITATION = ("schema § 7 → A resource several projects share, and the one count they hold "
                   "it to")

# ⛔ A local merge into a held branch, which the client's merge subcommand never
# sees. Held is the integration branch -- what a remote records as its default,
# read and never named here -- and every branch `protected` names.
PROTECTED = "host.landing.protected"

# How long a command of somebody else's may run before its answer is no longer
# worth waiting for. ⚠️ Bounded well inside the carrier's own timeout: a probe
# that hangs must cost the call a known delay rather than the whole hook.
# ⚠️ A resource's own `probe_timeout` is read in its place where the project states
# one, and the reader bounds that value for the same reason.
PROBE_TIMEOUT = 5

# How long one reading may spend asking whether background work has ended, over
# every lease it asks about. Shared, because the guard's own budget is.
BACKGROUND_BUDGET = 5

# How long a project's `room` command may run where its `room_timeout` is unwritten,
# and the two first lines it may answer with (§ 10).
ROOM_TIMEOUT = 5
HAS_ROOM = "room"
NO_ROOM = "no room"

# The seconds from the start of a guard's answer by which every ask about a resource
# stating `room` has ended. ⛔ Inside the limit the carrier registers for the guard,
# which `_enforce_suite.py` asserts: a guard stopped there lets its call through unheld.
GUARD_ASKS_BY = 30


def _slug(config: Reading) -> str | None:

    """The repository this configuration states, or None where it states none."""
    stated = config.get("host.repo")
    return str(stated) if stated else None


def project_id(skills_root: str | Path) -> str:
    """What one project is told apart by in a shared store: a digest of `store_key`."""
    return hashlib.sha256(store_key(skills_root).encode("utf-8")).hexdigest()[:16]


def project_name(config: Reading) -> str:
    """How a project is named to the sessions of another one."""
    common, _, prefix = store_key(config.skills_root).partition("\0")
    try:
        shown = _slug(config)
    except Exception as error:  # noqa: BLE001 -- only the reader's refusal is answered here
        # A repository each of several roots states for itself has no one name to give.
        if type(error).__name__ != "ConfigError":
            raise
        shown = None
    if shown is None:
        shown = str(Path(common).parent) if Path(common).name == ".git" else common
    return f"{shown} ({prefix})" if prefix else shown


# --- a resource several projects share --------------------------------------
#
# The rule is § 7's *A resource several projects share, and the one count they hold it
# to*. A shared entry is one that states `shared_as`; `resources_here` puts what this
# project is and where the count lives on it as `_shared`, and every reading below asks
# the entry rather than the configuration.


def resources_here(config: Reading) -> list[Block]:
    """`resources`, with what a shared entry is counted by put on it as `_shared`."""
    stated = resources(config)
    if not any(entry.get("shared_as") for entry in stated):
        return stated
    identity, project = project_id(config.skills_root), project_name(config)
    root = (config.root_key or "") if isinstance(config, Config) else ""
    found: list[Block] = []
    for entry in stated:
        name = as_text(entry.get("shared_as"))
        if name:
            store, why = shared_store(name)
            entry = {**entry, "_shared": {
                "name": name, "id": identity, "project": project, "root": root,
                "store": "" if store is None else str(store), "why": why,
            }}
        found.append(entry)
    return found


def _place(entry: Block, where: Path) -> Path | None:
    """The store this entry's places live in: its shared one, or the repository's."""
    told = _sharing(entry)
    if not told:
        return where
    return Path(as_text(told.get("store"))) if told.get("store") else None


# What a project states about a shared resource that another may state differently.
COMPARED = ("cap", "wait_up_to", "wait_holds_for")


def _statement_path(entry: Block, store: Path) -> Path:
    told = _sharing(entry)
    digest = hashlib.sha256(f"{told.get('id')}\0{told.get('root')}".encode("utf-8")).hexdigest()
    return store / f"{digest[:24]}.project"


def _state(entry: Block, store: Path, now: float) -> None:
    """Leave what this project states beside the places, for every other one to read."""
    if _sharing(entry):
        _rewrite(_statement_path(entry, store),
                 {**_signed(entry, {}), **{key: entry.get(key) for key in COMPARED}, "at": now})


def _named_apart(entry: Block, record: Block) -> str:
    """The project a lease, a ticket or a statement names, told apart from this one."""
    told = _sharing(entry)
    name = str(record.get("project"))
    if record.get("project_id") != told.get("id") and name == told.get("project"):
        return f"{name} (another checkout of it)"
    return name


def _differences(entry: Block, store: Path, now: float) -> list[str]:
    """One line per figure two projects state differently, with both and what holds."""
    told = _sharing(entry)
    if not told:
        return []
    mine = _statement_path(entry, store)
    cap = _cap(entry, store, now)
    lines: list[str] = []
    for path, other in _statements(store, now):
        if path == mine:
            continue
        for key in COMPARED:
            here, there = entry.get(key), other.get(key)
            if here == there:
                continue
            lines.append(
                f"`{key}` differs on the shared `{told.get('name')}`: {told.get('project')} "
                f"states {'none' if here is None else here} and {_named_apart(entry, other)} "
                f"states {'none' if there is None else there}; "
                + (f"the smallest, {cap}, holds" if key == "cap"
                   else "each project's own wait keeps its own")
            )
    return lines


def _reported(entry: Block, counted: int, leases: Held) -> str:
    """What the probe's count is a count of, in the words a report carries."""
    if entry.get("probe") is None:
        return "the resource cannot be asked, so its leases are the whole of the count"
    told = _sharing(entry)
    if not told or entry.get("probe_reaches") == "machine":
        return f"the resource itself reports {counted} held"
    others = sum(1 for _path, lease in leases
                 if lease.get("resource") == _resource(entry)
                 and lease.get("project_id") != told.get("id"))
    return (f"the probe of {told.get('project')} reports {counted} held, a partial count: it "
            f"sees that project's holders only, and {others} lease(s) of other projects are "
            "added to it")


def _who_holds(entry: Block, store: Path, session: str, now: float) -> str:
    """The sessions holding a shared resource and the ones in line ahead, each with its project."""
    if not _sharing(entry):
        return ""

    def named(record: Block) -> str:
        return f"session {record.get('session')} of {_named_apart(entry, record)}"

    held = [named(lease) for _path, lease in live_leases(store, now)
            if lease.get("resource") == _resource(entry)]
    line = _tickets(entry, store, now)
    ahead = [named(ticket)
             for _path, ticket in line[:_ahead(line, session, _whose(entry))]]
    said = [f"{verb} " + ", ".join(f"{names.count(one)} from {one}"
                                   for one in sorted(set(names), key=names.index))
            for verb, names in (("its leases are", held), ("in line ahead are", ahead)) if names]
    return f" ({'; '.join(said)})" if said else ""


def process_table() -> dict[int, tuple[int, str, str]] | None:
    """Every process here as pid -> (parent, when it started, its arguments).

    ⛔ `None` where the table could not be read, and a table this process is not
    in is one: what is missing from it has not been shown to have ended.
    ⚠️ A process that has exited and is not yet reaped is left out.
    """
    try:
        proc = subprocess.run(
            ["ps", "-axww", "-o", "pid=,ppid=,stat=,lstart=,args="],
            capture_output=True, text=True, errors="replace", timeout=PROBE_TIMEOUT,
            # The start is a local time, so the zone is fixed for it to compare.
            env={**os.environ, "LC_ALL": "C", "TZ": "UTC"},
        )
    except (OSError, subprocess.SubprocessError):
        return None
    table: Table = {}
    for line in proc.stdout.splitlines():
        parts = line.split(None, 8)
        if len(parts) < 8 or not (parts[0].isdigit() and parts[1].isdigit()):
            continue
        if parts[2].startswith("Z"):
            continue
        table[int(parts[0])] = (
            int(parts[1]), " ".join(parts[3:8]), parts[8] if len(parts) > 8 else ""
        )
    return table if os.getpid() in table else None


def _started(pid: int, listed: str) -> str:
    """When a process started, in the most exact form this machine states.

    ⚠️ Where the kernel states it in ticks, the listed time is derived from them
    and moves when the clock is set, so the ticks are what is compared.
    """
    try:
        told = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8", errors="replace")
        return told.rpartition(")")[2].split()[19]
    except (OSError, IndexError):
        return listed


def _process_space() -> str:
    """What a process identifier is relative to, or `""` where it is the machine."""
    try:
        return os.readlink("/proc/self/ns/pid")
    except OSError:
        return ""


def _oldest_first(one: tuple[Path, Block]) -> tuple[float, str]:
    return _number(one[1].get("taken")), one[0].name


def _rewrite(path: Path, lease: Block) -> None:
    beside = path.with_suffix(f".{os.getpid()}")
    try:
        beside.write_text(json.dumps(lease), encoding="utf-8")
        os.replace(beside, path)
    except OSError:
        # The lease stands as it was, with no process on it, so it expires.
        beside.unlink(missing_ok=True)


def _process_ended(lease: Block, table: Table | None, started: Started) -> tuple[bool, str]:
    """(whether every process recorded on this lease has ended, or why not known)."""
    processes = [*as_list(lease.get("processes")), *as_list(lease.get("begun_since"))]
    if lease.get("unidentified") or not (processes or "begun_since" in lease):
        return False, "the process it started was not identified"
    if table is None:
        return False, "the processes here could not be read"
    if lease.get("space") != _process_space():
        return False, "its process was recorded from somewhere its identifier means another one"
    for one in processes:
        pid, began = as_list(one)
        # ⛔ The start is compared and not the identifier alone, which is handed
        # out again once its process is gone.
        if isinstance(pid, int) and pid in table and started(pid, table[pid][1]) == began:
            return False, ""
    return True, ""


def _probe_ended(entry: Block, lease: Block, root: str | Path, run: ShellRun | None,
                 limit: float, now: float) -> tuple[bool, str]:
    if now - _number(lease.get("taken")) <= _whole(entry.get("background_grace"), 0):
        return False, ""
    if limit <= 0:
        return False, "the time for asking had run out"
    runner: ShellRun = run if run is not None else _run_in_shell
    told = {
        "MJOLNIR_PLACE_KEY": str(lease.get("key")),
        "MJOLNIR_PLACE_COMMAND": str(lease.get("command")),
    }
    try:
        code, out = runner(str(entry.get("background_probe")), root, limit, told)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return False, f"{type(error).__name__} while asking whether its work has ended"
    said = out.strip()
    if code != 0 or said not in ("running", "ended"):
        return False, f"the background probe exited {code} printing {said[:40]!r}"
    return said == "ended", ""


def end_background(stated: list[Block], store: Path, now: float, root: str | Path, *,
                   run: ShellRun | None = None, most: float | None = None,
                   table: Table | None = None, started: Started = _started) -> dict[Path, str]:
    """Free every place whose background work has ended, on the way past.

    Returns why it is unestablished, for each lease where it is. ⛔ Those are left
    to their lifetime, and nothing here lengthens one.

    ⛔ A shared lease ends by what the project that took it states, which the lease
    carries, and its `background_probe` is run by that project alone: a hook running
    another project's command runs what nobody in this one agreed to.
    """
    asked = [entry for entry in stated
             if _sharing(entry) or entry.get("background_end") in ("process", "probe")]
    if not asked:
        return {}
    budget = BACKGROUND_BUDGET if most is None else min(BACKGROUND_BUDGET, most)
    deadline = time.monotonic() + budget
    unknown: dict[Path, str] = {}
    read = False
    held = [(entry, path, lease) for entry in asked for at in [_place(entry, store)]
            if at is not None for path, lease in live_leases(at, now)
            if lease.get("resource") == _resource(entry) and lease.get("background")]
    for entry, path, lease in held:
        shared = bool(_sharing(entry))
        mode = (as_block(lease.get("stated")) if shared else entry).get("background_end")
        if mode not in ("process", "probe"):
            continue
        if mode == "process":
            if table is None and not read and (lease.get("processes") or "begun_since" in lease):
                table, read = process_table(), True
            ended, why = _process_ended(lease, table, started)
        elif shared and lease.get("project_id") != _whose(entry):
            ended, why = False, (f"only {_named_apart(entry, lease)}, which took it, asks "
                                 "whether its work has ended")
        elif not entry.get("background_probe"):
            ended, why = False, "this project no longer states the command that says so"
        else:
            ended, why = _probe_ended(
                entry, lease, root, run, deadline - time.monotonic(), now
            )
        if ended:
            path.unlink(missing_ok=True)
        elif why:
            unknown[path] = why
    return unknown


def resources(config: Reading) -> list[Block]:
    """`branch_model.exclusive_resources`, as the configuration states it.

    ⛔ Read through the shared reader and never parsed here, which is also what
    makes the empty case free: a project that states `[]` reaches this with an
    empty list and every arm below answers nothing.
    """
    return as_blocks(config.get("branch_model.exclusive_resources"))


def claims(entry: Block, command: str, launchers: Sequence[Block] = ()) -> bool:
    """Does this call put that resource at stake?

    The two forms of `claimed_by` are `schema.md § 10 -> Exclusive resources`'s.
    ⛔ A list is read at each command position, and a form that never claims
    spares the position it matches and no other, so it hides no claim beside it.
    """
    stated = entry.get("claimed_by")
    if isinstance(stated, list):
        spared = as_blocks(entry.get("never_claims"))
        return any(
            any(position.names_the_call(called, arguments, one) for one in as_blocks(stated))
            and not any(position.names_the_call(called, arguments, one) for one in spared)
            for segment in position.segments(command, launchers)
            for called, arguments in position.command_chain(segment, launchers)
        )
    pattern = str(stated or "")
    if not pattern:
        return False
    try:
        return bool(re.search(pattern, command))
    except re.error:
        # ⛔ The reader refuses a pattern that does not compile, so reaching this
        # means the guard is running against a configuration nothing validated.
        # Not claiming is the open direction, which is the one the surface states
        # for a call.
        return False


def probe_count(entry: Block, root: str | Path, run: ShellRun | None = None,
                most: float | None = None) -> tuple[int, str | None]:
    """How many of this resource are held right now, or why that is unestablished.

    `probe: null` is a stated absence and not a count of zero: it returns `0`
    with no complaint, because the leases are then the whole of the count.
    `most` shortens the probe's own limit for a caller with less time than that.
    """
    counted, _holders, unestablished = probe_reading(entry, root, run=run, most=most)
    return counted, unestablished


def probe_reading(entry: Block, root: str | Path, run: ShellRun | None = None,
                  most: float | None = None) -> tuple[int, list[str] | None, str | None]:
    """The probe's count, the holders it names, and why the count is unestablished.

    The holders are `None` where the probe prints a count (`probe_prints: count`,
    the unwritten default), which names nobody, and one entry per non-blank line
    where it prints `holders`, the count being how many there are.
    """
    command = entry.get("probe")
    if command is None:
        return 0, None, None
    if most is not None and most <= 0:
        return 0, None, "the time for asking had run out, so how many are held is unestablished"
    runner: ShellRun = run if run is not None else _run_in_shell
    try:
        limit = _whole(entry.get("probe_timeout"), PROBE_TIMEOUT)
        code, out = runner(str(command), root, limit if most is None else min(limit, most))
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return 0, None, f"{type(error).__name__} while asking how many are held"
    if code != 0:
        return 0, None, "the probe exited non-zero, so how many are held is unestablished"
    if entry.get("probe_prints") == "holders":
        named = [line.strip() for line in out.splitlines() if line.strip()]
        return len(named), named, None
    first = out.strip().splitlines()[0].strip() if out.strip() else ""
    if not re.fullmatch(r"\d+", first):
        return 0, None, (f"the probe printed {first[:40]!r} rather than a count, so how many "
                         "are held is unestablished")
    return int(first), None, None


class RoomAnswer(NamedTuple):
    """What a project's `room` command said."""

    room: bool | None  # None where whether there is room is not established
    words: str         # what it printed under its first line, on one line
    why: str           # why it is not established
    cut: bool          # it was stopped by the asker's own time and not by its limit


def room_reading(entry: Block, root: str | Path, key: str, command: str,
                 run: ShellRun | None = None, most: float | None = None) -> RoomAnswer:
    """Whether the project's own command says there is room for one more holder.

    ⛔ Three answers and never two: only an exact first line on a zero exit is an
    answer, and everything else is not established, with why. `most` shortens the
    command's own limit for a caller with less time than that, and at zero or below
    nothing is started.
    """
    limit = _whole(entry.get("room_timeout"), ROOM_TIMEOUT)
    allowed = limit if most is None else min(limit, most)
    short = allowed < limit
    if allowed <= 0:
        return RoomAnswer(None, "", "the time for asking had run out", True)
    runner: ShellRun = run if run is not None else _run_in_a_group
    told = {"MJOLNIR_PLACE_KEY": key, "MJOLNIR_PLACE_COMMAND": command[:SHOWN]}
    try:
        code, out = runner(str(entry.get("room")), root, allowed, told)
    except subprocess.TimeoutExpired:
        return RoomAnswer(None, "", f"its command was still running after {allowed:.3g}s", short)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return RoomAnswer(None, "", f"{type(error).__name__} while running its command", False)
    lines = [line.strip() for line in out.splitlines() if line.strip()]
    first = lines[0] if lines else ""
    if code != 0 or first not in (HAS_ROOM, NO_ROOM):
        return RoomAnswer(None, "", f"its command exited {code} printing {first[:40]!r}", False)
    return RoomAnswer(first == HAS_ROOM, " ".join(lines[1:])[:SHOWN], "", False)


def _run_in_a_group(command: str, root: str | Path, timeout: float,
                    told: dict[str, str] | None = None) -> tuple[int, str]:
    """`_run_in_shell` for a command that may hang: at its limit all it started is ended.

    ⛔ Its output goes to a file and not a pipe. Ending a shell leaves what it started
    running, and a pipe one of those still holds is read until it closes, so the limit
    would hold the shell and not the call.
    """
    with tempfile.TemporaryFile() as printed:
        proc: subprocess.Popen[bytes] | None = None
        try:
            with undisturbed():
                proc = subprocess.Popen(
                    command, shell=True, cwd=str(root), stdin=subprocess.DEVNULL, stdout=printed,
                    stderr=subprocess.DEVNULL, start_new_session=True,
                    env={**os.environ, **told} if told else None,
                )
            code = proc.wait(timeout=timeout)
        except BaseException:
            if proc is None:
                raise
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                # A group whose members are all gone answers with either, by platform.
                pass
            proc.wait()
            raise
        printed.seek(0)
        return code, printed.read().decode("utf-8", errors="replace")


def _run_in_shell(command: str, root: str | Path, timeout: float,
                  told: dict[str, str] | None = None) -> tuple[int, str]:

    """Run a command the project stated, whole, from the skills root.

    ⚠️ Through a shell because the command is stated whole and the procedure
    supplies no part of it: a project's probe may be a pipeline, and splitting it
    here would be this file deciding what shape somebody else's command has.
    """
    proc = subprocess.run(
        command, shell=True, cwd=str(root), capture_output=True, text=True, timeout=timeout,
        env={**os.environ, **told} if told else None,
    )
    return proc.returncode, proc.stdout


def _place_key(entry: Block, session: str, cwd: str, call: str) -> str:
    if entry.get("subject") == "tree":
        return _tree_key(cwd)
    return _call_key(session, call or os.urandom(16).hex())


def _tree_key(cwd: str) -> str:
    """What holds a place under `subject: tree`.

    The working directory the call was made from, resolved. ⚠️ Not the git
    worktree root, which would cost a subprocess on a path this arm reaches for
    every claiming call -- and two sessions in one tree share a directory as
    surely as they share a tree.
    """
    try:
        return str(Path(cwd or ".").resolve())
    except OSError:
        return str(cwd or ".")


def _undo_take(entry: Block, store: Path, path: Path, session: str, moment: float) -> None:
    arrived = (_read_lease(path) or {}).get("arrived")
    _give_back(entry, store, path, session,
               _number(arrived) if arrived is not None and entry.get("wait_holds_for") is not None
               else None, moment)


def _give_back_unrun(entry: Block, store: Path, session: str, transcript: str,
                     now: float) -> None:
    held = {as_text(lease.get("call")): (path, lease)
            for path, lease in live_leases(store, now)
            if lease.get("resource") == _resource(entry) and lease.get("call")
            and _of_session(entry, lease, session)}
    if not held or not transcript:
        return
    try:
        with open(transcript, encoding="utf-8", errors="replace") as lines:
            told = [line for line in lines
                    if '"tool_result"' in line and any(one in line for one in held)]
    except OSError:
        return
    for line in told:
        try:
            loaded: object = json.loads(line)
            read = as_block(as_value(loaded))
        except ValueError:
            continue
        for part in as_blocks(as_block(read.get("message")).get("content")):
            answered = held.get(as_text(part.get("tool_use_id")))
            if answered is None or part.get("type") != "tool_result":
                continue
            if part.get("is_error") is True or not answered[1].get("background"):
                answered[0].unlink(missing_ok=True)


# --- room for one more ------------------------------------------------------
#
# A holder just admitted uses nothing yet, so the next answer of the project's
# `room` command still counts what that holder is about to use as free. What keeps
# a second call off it is a reservation: a file of its own beside the leases,
# because a lease ends with its call and what the call started may still be growing.


def _reserve_room(entry: Block, store: Path, key: str, session: str, command: str,
                  moment: float) -> Path | None:
    """Keep the room a call was admitted on for `room_grace` seconds, or None."""
    kept = _signed(entry, {
        "resource": _resource(entry), "key": key, "session": session,
        "command": command[:SHOWN], "admitted": moment,
        "until": moment + _whole(entry.get("room_grace"), 1),
    })
    try:
        store.mkdir(parents=True, exist_ok=True)
        # Written beside and moved in, so no reader finds half of one.
        handle, beside = tempfile.mkstemp(suffix=".part", dir=store)
        with os.fdopen(handle, "w", encoding="utf-8") as writing:
            json.dump(kept, writing)
        path = Path(beside).with_suffix(".room")
        os.replace(beside, path)
    except OSError:
        return None
    return path


def _reservations(store: Path, resource: Value, asked: float) -> Held:
    """Every reservation on one resource that a reading begun at `asked` cannot see past."""
    try:
        files = sorted(path for path in store.iterdir() if path.suffix == ".room")
    except OSError:
        return []
    found: Held = []
    for path in files:
        kept = _read_lease(path)
        until = _number(kept.get("until")) if kept is not None else 0.0
        if until < asked:
            # ⛔ Left for a slower reader that began before it ended, and removed once no
            # guard can still be answering on a reading that old.
            if until < asked - GUARD_ASKS_BY:
                path.unlink(missing_ok=True)
            continue
        if kept is not None and kept.get("resource") == resource:
            found.append((path, kept))
    return found


def _promised(entry: Block, store: Path, asked: float) -> Held:
    """The reservations, and beside them the holders nobody asked about room for.

    ⛔ A configuration that states no `room` reserves nothing, be it another project's on a
    shared resource or another tree's of this one. Its lease stands in for the reservation,
    for this entry's own `room_grace`: the use it is about to make is as unseen.
    """
    kept = _reservations(store, _resource(entry), asked)
    grace = _whole(entry.get("room_grace"), 1)
    for path, lease in live_leases(store, asked):
        taken = _number(lease.get("taken"))
        if (lease.get("resource") == _resource(entry) and not lease.get("handed")
                and not lease.get("room") and taken + grace >= asked):
            kept.append((path, {**lease, "admitted": taken, "until": taken + grace}))
    return kept


def _room_owed(entry: Block, store: Path, key: str, session: str | None,
               asked: float, mine: Path | None = None) -> list[Block]:
    """What the room a reading begun at `asked` reports is already promised to.

    ⛔ Compared with when the reading **began**: one that began before an earlier
    holder's use could show is stale however late it ended. A place a wait handed
    another session is a promise too, nothing running under it yet.

    A tree is one holder however many calls it makes, so its own promise is left out. A
    call is a holder of its own: the same command run again is a second one, and only
    `mine`, the promise this call just wrote, is left out.
    """
    own = _held_key(_whose(entry), key)
    of_a_tree = entry.get("subject") == "tree"
    kept = [one for path, one in _promised(entry, store, asked)
            if path != mine and not (of_a_tree and _lease_key(one) == own)]
    handed = [
        lease for _path, lease in live_leases(store, asked)
        if lease.get("handed") and lease.get("resource") == _resource(entry)
        and not _of_session(entry, lease, session) and _lease_key(lease) != own
    ]
    return kept + handed


def _owed_words(entry: Block, owed: list[Block], at: float) -> str:
    """The promise that keeps a call off the room, as a refusal names it."""
    def until(one: Block) -> float:
        return _number(one.get("until"))

    last = max(owed, key=until)
    of = f" of {_named_apart(entry, last)}" if _sharing(entry) else ""
    if last.get("handed"):
        return (f"its room is kept for session {last.get('session')}{of}, which a wait handed "
                "a place")
    return (f"its room is kept for a holder{of} admitted "
            f"{max(0, round(at - _number(last.get('admitted'))))}s ago, for another "
            f"{max(0, round(_number(last.get('until')) - at))}s, until the answer can show what "
            "that one uses")


class RoomRead(NamedTuple):
    """Whether one more holder may be admitted on the room there is."""

    lacks: str    # why not, or empty
    unsaid: str   # why whether there is room is not established, or empty
    cut: bool     # `RoomAnswer.cut`
    began: float  # when the reading began, which a reservation is compared with


def room_for_one(entry: Block, store: Path, root: str | Path, key: str, session: str | None,
                 command: str, ahead: int, *, run: ShellRun | None, most: float | None,
                 clock: Callable[[], float]) -> RoomRead:
    """The line, then the reservations, then the project's command, the first refusal ending it.

    The command is not run where neither of its answers could admit the call.
    """
    began = clock()
    if ahead:
        return RoomRead(f"{ahead} in line ahead of it are asked about first", "", False, began)
    owed = _room_owed(entry, store, key, session, began)
    if owed:
        return RoomRead(_owed_words(entry, owed, began), "", False, began)
    answer = room_reading(entry, root, key, command, run=run, most=most)
    if answer.room is False:
        said = f": {answer.words}" if answer.words else ""
        return RoomRead(f"the project's own command says `{NO_ROOM}`{said}", "", False, began)
    return RoomRead("", answer.why, answer.cut, began)


def _give_back(entry: Block, store: Path, path: Path | None, session: str,
               arrived: float | None, moment: float) -> None:
    """Give back a place this call will not use, its session back in line where it stood."""
    if arrived is not None:
        # ⛔ The ticket first, so there is no moment at which the session holds neither.
        _rewrite(_ticket_path(entry, store, session), _signed(entry, {
            "resource": _resource(entry), "session": session, "arrived": arrived,
            "until": moment + _whole(entry.get("wait_holds_for"), 1),
        }))
    if path is not None:
        path.unlink(missing_ok=True)


class RoomTake(NamedTuple):
    """What a call asking for a place on a resource stating `room` came away with."""

    undo: list[Callable[[], object]]  # what a later resource's refusal of the call runs
    taken: bool
    standing: int
    lacks: str        # why there is no room; empty where the cap refused
    notes: list[str]
    placed: bool      # whether the call holds a place, which an unread count leaves in doubt


def take_with_room(entry: Block, store: Path, root: str | Path, key: str, session: str,
                   command: str, background: bool, counted: int | None, *,
                   run: ShellRun | None, left: Callable[[], float],
                   clock: Callable[[], float], call: str = "",
                   agent: str = "") -> RoomTake:
    """`take`, for a resource that says whether there is room for one more holder.

    The cap decides first, the room second. ⛔ Asked before the place is written, since
    a call arriving meanwhile would read a cap filled by a call that may be refused; the
    reservation is then written **before** the others are read, as `take` writes a lease,
    so of two calls asking at one moment at least one sees the other.

    `counted` is `None` where how many are held is not established. The room is still
    asked about, and no place is taken but one a wait already held.
    """
    name = entry.get("name")
    at = clock()
    leases = live_leases(store, at)
    waited: Path | None = None  # the place a wait handed this session
    handed: tuple[Path, Block] | None = None  # the same, or one handed to this key's tree
    arrived: float | None = None
    ahead = 0
    if _lined(entry):
        line = _tickets(entry, store, at)
        ahead = _ahead(line, session, _whose(entry))
        if ahead < len(line):
            arrived = _number(line[ahead][1].get("arrived"))
        for path, lease in leases:
            if not lease.get("handed") or lease.get("resource") != _resource(entry):
                continue
            if _of_session(entry, lease, session):
                waited, handed = path, (path, dict(lease))
                arrived = _number(lease.get("arrived")) or at
                break
            if _lease_key(lease) == _held_key(_whose(entry), key):
                handed = (path, dict(lease))
    standing, _keys, _added = occupancy(entry, leases, counted, at)
    if counted is not None and handed is None and standing >= _cap(entry, store, at):
        return RoomTake([], False, standing, "", [], False)

    def spent() -> bool:
        """Whether another call of this session took the place a wait held for it.

        One that is gone ran out, and costs its session no turn.
        """
        return waited is not None and handed is not None and any(
            lease.get("resource") == _resource(entry) and _of_session(entry, lease, session)
            and lease.get("handed_at") == handed[1].get("taken")
            for _path, lease in live_leases(store, clock()))

    def refused(lacks: str, place: Path | None, written: Path | None = None) -> RoomTake:
        # ⛔ Only a place this call wrote is left out. The one a wait held is this call's to
        # give back while it is still handed, and another call of the tree may have taken it.
        if _holds_a_place(entry, store, key, clock(), but=written):
            # Another call of this tree took its place while this one was asked about, and
            # what the answer now counts is that call's use.
            return RoomTake([], True, standing, "", [], True)
        # ⛔ A place another call took is that call's, and the session's turn went with it.
        back = place is not None and (written is not None or not spent())
        if back:
            _give_back(entry, store, place, session, arrived, clock())
        now_held, _all, _sum = occupancy(entry, live_leases(store, clock()), counted, clock())
        if back and waited is not None:
            lacks += "; the place a wait held for this session is given back, and the session " \
                     "is in line again where it stood"
        return RoomTake([], False, now_held, lacks, [], False)

    read = room_for_one(entry, store, root, key, session, command,
                        0 if handed is not None else ahead, run=run, most=left(), clock=clock)
    if read.lacks:
        return refused(read.lacks, waited)
    place = waited
    if counted is not None:
        place, taken, standing, _capped = take(entry, store, key, session, command, background,
                                            counted, clock(), call, agent)
        if not taken:
            if waited is not None and not spent():
                # The place a wait held ran out while the room was asked about.
                _give_back(entry, store, waited, session, arrived, clock())
            return RoomTake([], False, standing, "", [], False)
    kept = _reserve_room(entry, store, key, session, command, clock())
    owed = _room_owed(entry, store, key, session, read.began, mine=kept)
    if owed:
        if kept is not None:
            kept.unlink(missing_ok=True)
        return refused(_owed_words(entry, owed, clock()), place, None if counted is None else place)
    undo: list[Callable[[], object]] = []
    if handed is not None and (place is None or counted is None):
        # A place handed to this tree's other session, or one whose count is unread, is one
        # `take` leaves as it was handed. ⛔ It is this call's from here: left as handed, the
        # tree's next call would be asked about, and refused for its own use.
        path, before = handed
        with contextlib.suppress(OSError):
            own = _write_lease(entry, store, key, session, command, background, clock(), call,
                               agent, before, before.get("arrived"))
            if _removed(path):
                undo.extend([lambda: _rewrite(path, before),
                             lambda: own.unlink(missing_ok=True)])
            else:
                own.unlink(missing_ok=True)
    elif place is not None:
        written = place
        undo.append(lambda: _give_back(entry, store, written, session, arrived, clock()))
    if counted is None:
        # `take` leaves the line where it admits, and it was not called.
        _ticket_path(entry, store, session).unlink(missing_ok=True)
    if waited is None and (counted is None or handed is not None):
        undo.append(lambda: _give_back(entry, store, None, session, arrived, clock()))
    notes: list[str] = []
    if read.unsaid:
        notes.append(f"{name}: whether there is room was not established ({read.unsaid})"
                     + (", so the place was taken on the cap alone" if counted is not None else ""))
    if kept is None:
        notes.append(f"{name}: the room this call was admitted on could not be reserved, so "
                     "another call may be admitted on it too")
    else:
        reserved = kept
        undo.append(lambda: reserved.unlink(missing_ok=True))
    return RoomTake(undo, True, standing, "", notes,
                    counted is not None or _holds_a_place(entry, store, key, clock()))


def _of_call(held: Held, session: str, command: str, call: str,
             project: Callable[[], str]) -> Held:
    mine = [(path, lease) for path, lease in held
            if lease.get("session") == session and not lease.get("handed")]
    exact = [one for one in mine if call and one[1].get("call") == call]
    if exact:
        return exact
    oldest: dict[Value, tuple[Path, Block]] = {}
    for path, lease in sorted(mine, key=_oldest_first):
        if ((call and lease.get("call")) or lease.get("said") != _call_key(session, command)
                or (lease.get("project_id") and lease.get("project_id") != project())):
            continue
        oldest.setdefault(as_text(lease.get("resource")), (path, lease))
    return list(oldest.values())


def release(store: Path, session: str, scope: str, command: str, now: float, call: str = "",
            project: Callable[[], str] = str, agent: str = "") -> list[Block]:
    """Give back what this session holds, and report what was given back.

    ⛔ A backgrounded call's place is skipped deliberately, by the surface's own
    table: the call itself finishes at launch, so a sweep that released it would
    hand the place back while the work ran. `end_background` is what frees one.
    """
    held = [(path, lease) for path, lease in live_leases(store, now)
            if lease.get("session") == session and not lease.get("background")]
    if scope == "call":
        held = _of_call(held, session, command, call, project)
    elif scope in ("turn", "agent"):
        whose = agent if scope == "agent" else ""
        held = [(path, lease) for path, lease in held
                if as_text(lease.get("agent")) == whose and (whose or scope == "turn")]
    for path, _lease in held:
        path.unlink(missing_ok=True)
    return [lease for _path, lease in held]


def _held_name(directory: str, name: str, protected: Value, git: GitRun) -> bool:
    """Whether a branch of this name is held: a remote's default, or one `protected` names."""
    code, listed = git(directory, ["remote"])
    for remote in listed.split() if code == 0 else []:
        code, default = git(directory, ["symbolic-ref", "--short", "-q",
                                        f"refs/remotes/{remote}/HEAD"])
        if code == 0 and default == f"{remote}/{name}":
            return True
    globs = ([str(each) for each in protected] if isinstance(protected, list)
             else [protected] if isinstance(protected, str) and protected else [])
    return any(fnmatch.fnmatchcase(name, glob) for glob in globs)


def held_name(directory: str, name: str, protected: Value) -> bool:
    return _held_name(directory, name, protected, _run_git)


def _at_its_cap(entry: Block, store: Path, session: str, standing: int, cap: int,
                counted: int, differing: list[str], unknown: dict[Path, str],
                now: float) -> str:
    """One resource whose cap refused a call, as the refusal names it."""
    leases = live_leases(store, now)
    whys = sorted({
        unknown[held] for held, lease in leases
        if held in unknown and lease.get("resource") == _resource(entry)
    })
    ahead = _ahead(_tickets(entry, store, now), session, _whose(entry)) if _lined(entry) else 0
    return (
        f"{entry.get('name')} is at its cap of {cap}, with {standing} held"
        + (f" and {ahead} waiting ahead of this call" if ahead else "")
        + _who_holds(entry, store, session, now)
        + (f" ({_reported(entry, counted, leases)})"
           if entry.get("probe_reaches") == "project" and _sharing(entry) else "")
        + "".join(f"; {line}" for line in differing)
        + (f" ({'; '.join(whys)}, so a backgrounded holder's place counts until it "
           "expires)" if whys else "")
    )


def capacity_guard(config: Reading, command: str, session: str, cwd: str, background: bool,
                   *, now: float, store: Path | None = None,
                   probe: ShellRun | None = None, asks_by: float | None = None,
                   call: str = "", transcript: str = "", agent: str = "",
                   carried: Sequence[str] = ()) -> Block:
    """Hold a place on whatever this call puts at stake, or refuse the call.

    `asks_by` is the moment on the monotonic clock after which nothing more is asked,
    read only where a resource the call reaches states `room`.

    ⛔ Every refusal the arm above can make has already been made, which is the
    ordering the surface's own table implies and the measured leak it closes: a
    place taken by a call that is then denied is a place nothing releases, because
    a call refused before it runs reaches no event at all.
    """
    stated = resources_here(config)
    if not stated:
        return {}
    where = store if store is not None else store_for(config.skills_root)
    launchers = position.launchers_of(config)
    refusals: list[str] = []
    roomless: list[str] = []
    notes: list[str] = []
    undo: list[Callable[[], object]] = []
    waits: list[str] = []
    claimed = [(number, entry) for number, entry in enumerate(stated, 1)
               if any(claims(entry, one, launchers) for one in (command, *carried))]
    begun = time.monotonic()
    ends = begun + GUARD_ASKS_BY if asks_by is None else asks_by
    bounded = any(entry.get("room") is not None for _number_of, entry in claimed)
    # Beside `room` a count stopped at its limit is ended whole, as the room command is:
    # ending the shell alone leaves running what the command started.
    counting = _run_in_a_group if bounded and probe is None else probe

    def left() -> float:
        return ends - time.monotonic()

    def clock() -> float:
        return now + (time.monotonic() - begun)

    unknown = end_background(
        [entry for _number_of, entry in claimed], where, now, config.skills_root, run=counting,
        most=left() if bounded else None,
    )
    for number, entry in claimed:
        at = _place(entry, where)
        if at is None:
            notes.append(f"{entry.get('name')}: the count shared as `{_resource(entry)}` cannot "
                         f"be kept, since {_sharing(entry).get('why')}, so no place was held "
                         f"({SHARED_CITATION})")
            continue
        _state(entry, at, clock())
        # ⛔ Before the count is asked for: a call let go because its count could not be
        # established still says where two projects differ.
        differing = _differences(entry, at, clock())
        notes.extend(differing)
        counted, unestablished = probe_count(entry, config.skills_root, run=counting,
                                             most=left() if bounded else None)
        key = _place_key(entry, session, cwd, call)
        if entry.get("subject") != "tree":
            _give_back_unrun(entry, at, session, transcript, clock())
        lacks = ""
        # ⛔ The open direction, per the surface: a call can be run again, so
        # the answer says the place was not held rather than refusing.
        unheld = f"{entry.get('name')}: {unestablished}, so no place was held"
        if entry.get("room") is not None and not _holds_a_place(entry, at, key, clock()):
            got = take_with_room(
                entry, at, config.skills_root, key, session, command, background,
                None if unestablished else counted, run=probe, left=left, clock=clock, call=call,
                agent=agent,
            )
            taken, standing, lacks = got.taken, got.standing, got.lacks
            if unestablished:
                notes.append(f"{entry.get('name')}: {unestablished}, and this call is in the "
                             "place a wait held" if got.placed else unheld)
            notes.extend(got.notes)
            undo.extend(got.undo)
        elif unestablished:
            notes.append(unheld)
            continue
        else:
            path, taken, standing, _capped = take(
                entry, at, key, session, command, background, counted, now, call, agent
            )
            if path is not None:
                undo.append(functools.partial(_undo_take, entry, at, path, session, clock()))
        if not taken:
            queued = entry.get("wait_holds_for") is not None
            cap = _cap(entry, at, clock())
            if lacks:
                roomless.append(
                    f"{entry.get('name')}, with {standing} of its {cap} places held"
                    + _who_holds(entry, at, session, clock())
                    + (f" ({unestablished})" if unestablished else "") + f": {lacks}"
                    + "".join(f"; {line}" for line in differing)
                )
            else:
                refusals.append(_at_its_cap(entry, at, session, standing, cap, counted,
                                            differing, unknown, now))
            if entry.get("wait_up_to"):
                waits.append(
                    f"`python3 \"{HERE / 'enforce.py'}\" wait --resource {number} "
                    f"--skills-root \"{Path(config.skills_root).resolve()}\""
                    + (f" --session \"{session}\"" if queued else "")
                    + ("`" if agent else "`, started in the background,")
                    + f" waits up to {entry['wait_up_to']}s for one on {entry.get('name')}"
                    + (", in line, and ends holding it for this session's next call"
                       if queued else "")
                )
    if refusals or roomless:
        # ⛔ Every place this call took on its way to being refused is given back
        # here. One call may claim several resources, and a place taken for a call
        # that is then denied is a place nothing releases — a denied call reaching
        # no exit event at all, which is the measured leak this whole arm is
        # ordered around.
        for step in undo:
            step()
        frees = "a place coming back — a holder finishing, or its lease expiring"
        roomy = "room coming back, which can happen with no place being given up"
        return _deny(
            "This command puts a resource at stake that "
            + " And one that ".join(
                [f"is fully held: {'; '.join(refusals)}."] * bool(refusals)
                + [f"has no room for one more holder: {'; '.join(roomless)}."] * bool(roomless))
            + f" ⛔ The call is refused rather than queued ({LEASE_CITATION}). What unblocks "
            f"it is {', and '.join([frees] * bool(refusals) + [roomy] * bool(roomless))}."
            + (" " + "; ".join(waits) + ", and the call is then made again." if waits else "")
        )
    if notes:
        return {"systemMessage": "Capacity: " + "; ".join(notes) + f". ({LEASE_CITATION})"}
    return {}
