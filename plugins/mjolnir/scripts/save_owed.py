#!/usr/bin/env python3
"""Read whether a stop leaves work no save covers, and block it once where it does.

The rule is `schema.md § 11 -> A stop that leaves work no save covers`: the key, its absent case,
the two readings and what is said. This script is its carrier, run on `Stop`:

    hook    a hook payload on stdin: read the tree the stop names and what this session took in its
            clone, and block the stop once where an item the session landed has no landing save, or
            where the tree carries work no item holds and no save written within the project's age
            covers it

⛔ **An item in work is asked for no save, at any age**: its save is the one written once it lands
(§ 23), and a turn may end only to wait for an agent still running. An item is in work where the
branch checked out is a claim's, where the tree carries a holder record, or where the session holds
an item in another tree of the clone.

⛔ **No age is written below.** The age is the project's `context.artifacts.max_age_minutes`,
read through the shared reader; the self-test reddens on any numeric literal outside the suite
other than zero, one, the bounds the hook's own calls are held to and a position in a sequence.

⛔ **What could not be read is said as unread, never as no save owed**: a tree whose state git
cannot give, a branch it cannot name, a damaged file of the session's claims, a store that cannot
be walked or whose address names a variable the environment does not set. Each is said once per
session. A configuration that does not resolve is said once per session too, in the reader's own
sentence (§ 19).

⚠️ A landing is read off the tree being gone, never off the host, so a landed item whose tree still
stands reads as in work: what asks for its save is the finishing role and what `land.py` prints.

⛔ **It never loops.** A stop already continued by a stop hook is answered with nothing, and so is
a subagent's stop: its payload carries the parent's session, and an agent that cannot save would
take the parent's once-per-condition marker.

Usage:
    save_owed.py hook             a hook payload on stdin
    save_owed.py read --cwd DIR   the reading alone, as JSON, for a person or a probe, with what the
                                  asking shell's session holds and has landed there
    save_owed.py --self-test
"""

from __future__ import annotations

import ast
import datetime
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import IO, TYPE_CHECKING, TypedDict

sys.path.insert(0, str(Path(__file__).resolve().parent))

if TYPE_CHECKING:
    from _values import Block
    from config import Config
    from holder import Stood

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all.
CARRIER_CLASS = "guard"

CITATION = "schema § 11 → A stop that leaves work no save covers"
KEY = "context.artifacts.max_age_minutes"
EVENT = "Stop"
# What each git call is held to. ⚠️ Three calls run in the hook's budget, so the hook file's
# timeout is asserted above three of these by the suite.
TREE_SECONDS = 2
GIT_CALLS = 3
# What the store walk is held to, beside the git calls: a walk that runs out is unread, never a
# store holding nothing.
WALK_SECONDS = 2
# The names whose assigned value is a bound and not an age, by `ages_written` below.
BOUNDS = ("TREE_SECONDS", "GIT_CALLS", "WALK_SECONDS")
CARRIER = Path(__file__).resolve().parent.parent / "hooks" / "hooks.json"
# The boundary an artifact written for a landing names, out of the save form's own set (§ 23).
LANDING = "landed"


class Settings(TypedDict):
    """What the project states for this reading, or why it states nothing usable."""

    age: int | None
    store: str | None
    store_why: str | None
    stop: str


class Tree(TypedDict):
    """The tree a stop names: its top, whether it carries work, whether its branch is a claim's."""

    top: str | None
    dirty: bool | None
    branch: str | None
    claim: bool
    why: str | None


class Reading(TypedDict):
    """The tree a stop names, and whether an artifact within the age covers it."""

    tree: Tree
    covered: bool | None
    store_why: str | None


def settings_of(cwd: str | None) -> Settings:
    """The project's age and store, through the shared reader, as every guard reads them.

    ⛔ Absent and unreadable are two answers (§ 7): an unconfigured project, one carrying no store
    or one stating no age answers no age and no stop; a configuration that does not resolve answers
    the reader's stop, which the hook says once. A store address the environment cannot expand is
    a store that could not be read, never no store.
    """
    nothing: Settings = {"age": None, "store": None, "store_why": None, "stop": ""}
    try:
        import config as reader  # noqa: PLC0415 -- the path is set at import time

        loaded, stop = reader.read_or_why(reader.hook_root(cwd))
    except Exception as error:  # noqa: BLE001 -- said once, never read as no age stated
        return {**nothing, "stop": f" The configuration reader failed ({type(error).__name__}), "
                                   "so whether this stop leaves work no save covers is unread."}
    if loaded is None:
        return {**nothing, "stop": f" {reader.REFUSAL_PREFACE} {stop}" if stop else ""}
    return settings_from(loaded)


def settings_from(loaded: Config) -> Settings:
    """The age and store a resolved configuration states, or nothing where it states no check."""
    import config as reader  # noqa: PLC0415

    nothing: Settings = {"age": None, "store": None, "store_why": None, "stop": ""}
    if loaded.get("context.artifacts.carrier") != "file":
        return nothing
    stated = loaded.get(KEY)
    if isinstance(stated, bool) or not isinstance(stated, int):
        return nothing
    try:
        store = reader.save_store(loaded)
    except reader.ConfigError as error:
        return {**nothing, "age": stated, "store_why": str(error)}
    if store is None:
        return nothing
    return {**nothing, "age": stated, "store": store}


def _git(cwd: str, *args: str) -> tuple[int, str, str] | None:
    """(exit, stdout, stderr) of one git call at `cwd`, or None where it could not be run."""
    try:
        done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                              timeout=TREE_SECONDS, check=False,
                              env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    return done.returncode, done.stdout, done.stderr


def read_tree(cwd: str | None) -> Tree:
    """Whether the tree at `cwd` carries work, and whether the branch checked out is a claim's.

    ⛔ Read from the tree alone, never the host, inside the hook's budget: the claim is the branch
    checked out, its leaf an item's identifier (§ 10). A directory in no repository is no tree; a
    repository git cannot read, a status or a branch it cannot give, is unread -- never clean.
    """
    import check_reply_defers_nothing as replies  # noqa: PLC0415 -- the one claim-leaf pattern

    tree: Tree = {"top": None, "dirty": None, "branch": None, "claim": False, "why": None}
    if not cwd or not os.path.isdir(cwd):
        tree["why"] = f"the stop named no directory that exists ({cwd!r})"
        return tree
    top = _git(cwd, "rev-parse", "--show-toplevel")
    if top is not None and top[0] != 0 and not _inside_a_repository(cwd):
        return tree
    if top is None or top[0] != 0 or not top[1].strip():
        said = top[2].strip() if top is not None else "git could not be run in time"
        tree["why"] = f"git could not name the tree at {cwd} ({said})"
        return tree
    tree["top"] = top[1].strip()
    status = _git(cwd, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    if status is None or status[0] != 0:
        said = status[2].strip() if status is not None else "git could not be run in time"
        tree["why"] = f"git could not read the state of the tree at {tree['top']} ({said})"
    else:
        tree["dirty"] = bool(status[1].strip("\0").strip())
    head = _git(cwd, "symbolic-ref", "--short", "-q", "HEAD")
    if head is not None and head[0] == 0 and head[1].strip():
        branch = head[1].strip()
        tree["branch"] = branch
        tree["claim"] = bool(replies.CLAIM_LEAF.match(branch.rsplit("/", 1)[-1]))
    elif head is None or head[0] != 1:
        said = head[2].strip() if head is not None else "git could not be run in time"
        tree["why"] = (tree["why"] or "") + (
            f"{'; ' if tree['why'] else ''}git could not name the branch at {tree['top']} "
            f"({said})")
    return tree


def _inside_a_repository(cwd: str) -> bool:
    """Whether `cwd` or any directory above it holds a `.git`: read off the disk, not git's words.

    ⛔ Git's refusal is worded in the locale it runs under and differs at a filesystem boundary, so
    no tree and a repository git cannot read are told apart here instead.
    """
    here = Path(cwd).resolve()
    return any((folder / ".git").exists() for folder in (here, *here.parents))


def _names(text: str, what: str) -> bool:
    """Whether `text` carries `what` whole, not as part of a longer path or branch.

    ⚠️ A trailing slash, or a full stop ending the sentence, still names it; a path below it or a
    longer name beside it does not.
    """
    pattern = rf"(?<![\w/.-]){re.escape(what)}/?(?![\w/-])(?!\.[\w/-])"
    return re.search(pattern, text) is not None


def _spellings(top: str) -> set[str]:
    """The ways an artifact may write a tree's path: as git gives it, resolved, and under `~`."""
    spelled = {top, os.path.realpath(top)}
    home = os.path.expanduser("~")
    spelled |= {"~" + one[len(home):] for one in set(spelled)
                if home not in ("", "~") and (one + os.sep).startswith(home + os.sep)}
    return spelled


def _walk(store: str, since: float, bound: float,
          seen: Callable[[Block, float], bool]) -> tuple[bool | None, str | None]:
    """Whether an artifact in the store, written at or after `since`, makes `seen` answer yes.

    ⛔ The store has no naming rule (§ 11), so it is walked: `seen` is handed the fields of each
    artifact that holds the save form (§ 23) and when it was written. A missing store holds none;
    one that cannot be walked, a file in it recent enough to count that cannot be read, or a walk
    that runs past its bound, is unread -- never no artifact.
    """
    import save  # noqa: PLC0415 -- the one reading of the save form

    if not os.path.isdir(store):
        if os.path.exists(store):
            return None, f"the store at {store} is not a directory"
        return False, None
    deadline = time.monotonic() + bound
    errors: list[OSError] = []
    for folder, _dirs, files in os.walk(store, onerror=errors.append):
        if time.monotonic() > deadline:
            return None, f"the store at {store} was not walked within {bound} s"
        for name in files:
            # Between files too: the default store keeps most of its artifacts in one folder.
            if time.monotonic() > deadline:
                return None, f"the store at {store} was not walked within {bound} s"
            path = os.path.join(folder, name)
            try:
                written = os.stat(path).st_mtime
                if written < since:
                    continue
                with open(path, encoding="utf-8") as handle:
                    text = handle.read()
            except UnicodeDecodeError:
                continue
            except OSError as error:
                errors.append(error)
                continue
            fields, problems = save.read(text)
            if fields is None or problems:
                continue
            # ⛔ A snapshot the compaction arm wrote is no save: it carries none of what only
            # the role knows, so it never stands for the save this hook says is owed (§ 23).
            if save.writer_of(fields) == save.SCRIPT_WRITER:
                continue
            if seen(fields, written):
                return True, None
    if errors:
        return None, f"the store at {store} could not be walked ({errors[0]})"
    return False, None


def covered(store: str, age: int, tree: Tree, now: datetime.datetime | None = None,
            bound: float = WALK_SECONDS) -> tuple[bool | None, str | None]:
    """Whether the store holds an artifact covering this tree, written within `age` minutes.

    An artifact covers the tree whose top its `tree` field names. A branch covers nothing: this is
    asked of work no item holds, and `main` for one is checked out in other trees and projects.
    """
    moment = (now or datetime.datetime.now(datetime.timezone.utc)).timestamp()
    since = moment - datetime.timedelta(minutes=age).total_seconds()
    spellings = _spellings(tree["top"]) if tree["top"] else set()

    def names_the_tree(fields: Block, _written: float) -> bool:
        return any(_names(str(fields.get("tree") or ""), one) for one in spellings)

    return _walk(store, since, bound, names_the_tree)


def _taken(one: Stood) -> float:
    """When this session took the item, or zero, which bounds nothing, where it is not a time."""
    try:
        return datetime.datetime.fromisoformat(one.taken).timestamp()
    except ValueError:
        return 0


def landing_saves(store: str, landed: Sequence[Stood], bound: float = WALK_SECONDS,
                  ) -> tuple[list[Stood] | None, str | None]:
    """The landed items no landing save names, or None and why the store is unread.

    An artifact is an item's landing save where its boundary is the landing's, it was written once
    this claim on the item had been taken, and it names the claim's branch or is the item's own by
    the form's reading, so a title mentioning another item stands for neither. ⛔ No age applies: a
    landing save does not go stale. One walk answers for every item.
    """
    import save  # noqa: PLC0415 -- the one reading of which item an artifact is for

    left = {one.item: one for one in landed}
    since = {one.item: _taken(one) for one in landed}
    if not left:
        return [], None

    def names_the_last(fields: Block, written: float) -> bool:
        if fields.get("boundary") != LANDING:
            return False
        for item, one in list(left.items()):
            if written >= since[item] and (
                    (one.branch and _names(str(fields.get("branch") or ""), one.branch))
                    or save.named_item(fields) == item):
                del left[item]
        return not left

    found, why = _walk(store, min(since.values()), bound, names_the_last)
    return (None, why) if found is None else (list(left.values()), None)


def in_work(tree: Tree, stood: Sequence[Stood]) -> bool:
    """Whether an item is being worked on: in this tree, or by this session in another one.

    ⚠️ The holder record is read beside the branch, since a rebase under way detaches the tree's
    HEAD and leaves no branch to read a claim off.
    """
    import holder  # noqa: PLC0415 -- the one reading of who holds what

    if tree["claim"] or any(one.held for one in stood):
        return True
    path = holder.record_path(tree["top"]) if tree["top"] else None
    return path is not None and holder.read_record(path) is not None


def coverage(settings: Settings, tree: Tree,
             now: datetime.datetime | None = None) -> tuple[bool | None, str | None]:
    """Whether the stated store holds an artifact covering `tree` within the stated age."""
    if settings["age"] is None:
        return None, None
    if settings["store"] is None:
        return None, settings["store_why"]
    return covered(settings["store"], settings["age"], tree, now)


def read(cwd: str | None, settings: Settings,
         now: datetime.datetime | None = None) -> Reading:
    """The tree at `cwd`, and whether the stated store holds an artifact covering it."""
    tree = read_tree(cwd)
    found, why = coverage(settings, tree, now)
    return {"tree": tree, "covered": found, "store_why": why}


def _inert(session: str, stop: str) -> Block:
    """The reader's own once-per-session answer where the configuration did not resolve (§ 19)."""
    try:
        import config as reader  # noqa: PLC0415 -- the path is set at import time

        return reader.inert_report(session, stop)
    except Exception:  # noqa: BLE001 -- an unreachable reader answers nothing
        return {}


def _log(payload: Block, reasons: list[str], answer: str) -> None:
    """Record what this stop is about to be answered with. ⛔ Never changes the answer."""
    try:
        import _hand_back_store as hand_backs  # noqa: PLC0415 -- the path is set at import time

        hand_backs.record(payload, Path(__file__).name, {"save": reasons}, answer)
    except Exception:  # noqa: BLE001 -- the answer stands whether or not it could be written down
        return


def _unread(payload: Block, reason: str, said: str) -> Block:
    """An unread reading, said once per session, into the session and to the person."""
    import config as reader  # noqa: PLC0415

    session = str(payload.get("session_id") or "")
    if not reader.said_once(session, f"save-owed-{reason.replace('_', '-')}"):
        return {}
    _log(payload, [reason], "context")
    text = (f"Save reading: unread -- {said}. ⛔ Not \"no save owed\": whether this stop leaves "
            f"work no save covers is unknown ({CITATION}).")
    return {"hookSpecificOutput": {"hookEventName": EVENT, "additionalContext": text},
            "systemMessage": text}


def save_answer(payload: Block, *, settings: Callable[[str | None], Settings] | None = None,
                now: datetime.datetime | None = None) -> Block:
    """The answer for one `Stop` payload, empty where nothing is to be said."""
    import config as reader  # noqa: PLC0415
    import holder  # noqa: PLC0415 -- the one reading of what a session holds and has landed

    if str(payload.get("hook_event_name") or "") != EVENT:
        return {}
    if payload.get("stop_hook_active") is True:
        return {}
    if str(payload.get("agent_id") or "").strip():
        return {}
    session = str(payload.get("session_id") or "")
    named = payload.get("cwd")
    cwd = named if isinstance(named, str) else None
    stated = (settings or settings_of)(cwd)
    if stated["age"] is None:
        return _inert(session, stated["stop"]) if stated["stop"] else {}
    tree = read_tree(cwd)
    if tree["top"] is None and tree["why"] is None:
        return {}
    roots = [cwd] if cwd else []
    stood = holder.standing(session, roots)
    landed = [one for one in stood if not one.held]
    if landed:
        told = _landing_answer(payload, session, stated, landed)
        if told:
            return told
    unheld = f"save-owed {tree['top']}"
    # ⛔ An item in work owes no save before it lands, and one landed and saved owes no second one.
    if stood or in_work(tree, stood):
        reader.said_while(session, unheld, False)
        return {}
    if tree["why"] is not None:
        return _unread(payload, "tree_unread", tree["why"])
    # ⛔ Before a clean tree is taken as owing nothing: a landing is read off this file alone.
    damaged = holder.unread(session, roots)
    if damaged is not None:
        return _unread(payload, "claims_unread", "the file keeping the claims this session took "
                       f"could not be read ({damaged}), so whether it landed an item, or an item "
                       "holds what is here, is unknown")
    if not tree["dirty"]:
        reader.said_while(session, unheld, False)
        return {}
    found, why = coverage(stated, tree, now)
    if found is None:
        return _unread(payload, "store_unread", why or "the store could not be read")
    if found:
        reader.said_while(session, unheld, False)
        return {}
    if not reader.said_while(session, unheld, True):
        return {}
    age = stated["age"]
    minutes = f"{age} minute{'' if age == 1 else 's'}"
    work = f"uncommitted or untracked changes in the tree at {tree['top']}"
    _log(payload, ["uncommitted_changes"], "block")
    return {
        "decision": "block",
        "reason": (
            f"A save is owed (§ 23): this stop leaves {work}, which no item holds, and no save "
            f"artifact in the store covers it written within the last {minutes} (`{KEY}`). Take "
            "the save through the bookkeeping role (mjolnir:save), then stop. This is said once "
            f"while the condition holds ({CITATION})."),
        "systemMessage": (
            f"This stop leaves {work}, with no save in the last {minutes}; the "
            "session was told to save before it stops."),
    }


def _landing_answer(payload: Block, session: str, settings: Settings,
                    landed: Sequence[Stood]) -> Block:
    """The answer for the items this session landed: a block where one has no landing save."""
    import config as reader  # noqa: PLC0415

    def told(one: Stood) -> bool:
        return reader.said_while(session, f"save-owed landed {one.item} {one.taken}", True)

    if settings["store"] is None:
        return _unread(payload, "store_unread",
                       settings["store_why"] or "the store could not be read")
    owed, why = landing_saves(settings["store"], landed)
    if owed is None:
        return _unread(payload, "store_unread", why or "the store could not be read")
    # ⛔ A landing found saved is answered for good, so its marker is taken and not cleared: a save
    # taken later for the item replaces the artifact (§ 23), and is not a landing with no save.
    for one in landed:
        if one not in owed:
            told(one)
    fresh = [one for one in owed if told(one)]
    if not fresh:
        return {}
    named = ", ".join(f"{one.item} (`{one.branch}`)" for one in fresh)
    _log(payload, ["landed_unsaved"], "block")
    return {
        "decision": "block",
        "reason": (
            f"A landing save is owed (§ 23): this session took {named}, whose tree is gone, and no "
            f"save artifact in the store names it at the `{LANDING}` boundary. Write it as the "
            "finishing role's step 10 states (mjolnir:finish, references/landing-artifact.md), "
            "not through mjolnir:save, then stop. Where the item did not land, say so and stop. "
            f"This is said once for each landing ({CITATION})."),
        "systemMessage": (
            f"The work on {named} has no landing save; the session was told to write it before "
            "it stops."),
    }


def hook(stream: IO[str], answer: Callable[[Block], Block], out: IO[str] | None = None) -> int:
    """Answer one payload. ⛔ Fails open and says nothing on an error of its own."""
    out = out if out is not None else sys.stdout
    try:
        import config as reader  # noqa: PLC0415

        payload: object = json.load(stream)
        answered = answer(reader.as_block(reader.as_value(payload)))
    except Exception:  # noqa: BLE001 -- a session must not be interrupted by this
        return 0
    if answered:
        print(json.dumps(answered), file=out)
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return self_test()
    if argv == ["hook"]:
        return hook(sys.stdin, save_answer)
    match argv:
        case ["read", "--cwd", cwd]:
            stated = settings_of(cwd)
            import holder  # noqa: PLC0415

            reading = read(cwd, stated)
            stood = holder.standing(holder.identity(), [cwd])
            report: dict[str, object] = {
                "settings": stated, "reading": reading,
                "in_work": in_work(reading["tree"], stood),
                "session": [{"item": one.item, "branch": one.branch, "state": one.state}
                            for one in stood]}
            print(json.dumps(report))
            return 0
        case _:
            pass
    print(f"unrecognised argument(s): {' '.join(argv)}\n\n{__doc__}")
    return 1


# ---- The suite. Each case is held by a check that is first shown a planted violation. ----


def ages_written(source: str) -> list[str]:
    """Every numeric literal in `source` other than zero and one, by line: an age, however used.

    ⛔ Not only a compared one: an age bound to a name, written as a fallback for the key or
    handed to a duration, is the same hardcoded age. Two kinds are not ages and are skipped: the
    value assigned to one of `BOUNDS` -- the literal itself, not its line -- and a position read out
    of a sequence.
    """
    found: list[str] = []
    allowed: set[int] = set()
    tree = ast.parse(source)
    # ⚠️ A position read out of a sequence is no age, so a subscript's own literals are skipped.
    indices = {id(inner) for node in ast.walk(tree) if isinstance(node, ast.Subscript)
               for inner in ast.walk(node.slice)}
    for node in ast.walk(tree):
        if (isinstance(node, ast.Assign) and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id in BOUNDS
                and isinstance(node.value, ast.Constant)):
            allowed.add(id(node.value))
    for node in ast.walk(tree):
        if (isinstance(node, ast.Constant) and isinstance(node.value, (int, float))
                and not isinstance(node.value, bool) and node.value not in (0, 1)
                and id(node) not in allowed and id(node) not in indices):
            found.append(f"line {node.lineno}: {node.value}")
    return found


def outside_the_suite(source: str) -> str:
    """The script with its suite blanked out, line numbers kept: the code an age is refused in."""
    start = re.search(r"^# ---- The suite\.", source, re.MULTILINE)
    end = re.search(r"^# ---- End of the suite\..*$", source, re.MULTILINE)
    if start is None or end is None or end.start() < start.start():
        return source
    cut = source[start.start():end.end()]
    return source[:start.start()] + "\n" * cut.count("\n") + source[end.end():]


def check_the_carrier_still_calls_this(text: str) -> list[str]:
    """The hook file registers `save_owed.py hook` on `Stop`, with room for its git calls."""
    import config as reader  # noqa: PLC0415
    import _hand_back_store as hand_backs  # noqa: PLC0415

    loaded: object = json.loads(text)
    registered = reader.as_block(reader.as_block(reader.as_value(loaded)).get("hooks"))
    arms = [arm for entry in reader.as_blocks(registered.get(EVENT))
            for arm in reader.as_blocks(entry.get("hooks"))
            if any(part.endswith("/save_owed.py") for part in reader.as_texts(arm.get("args")))
            and "hook" in reader.as_texts(arm.get("args"))]
    if not arms:
        return [f"no `{EVENT}` handler calls `save_owed.py hook`"]
    timeout = arms[0].get("timeout")
    if not isinstance(timeout, int) or timeout <= (
            GIT_CALLS * TREE_SECONDS + WALK_SECONDS + hand_backs.RECORD_SECONDS):
        return [f"the `{EVENT}` handler's timeout {timeout!r} leaves no room for "
                f"{GIT_CALLS} git calls of {TREE_SECONDS} s each, a walk of {WALK_SECONDS} s and "
                f"the {hand_backs.RECORD_SECONDS} s its record may take"]
    return []


def _repository(where: Path, branch: str) -> Path:
    """A scratch repository with one commit, on `branch`."""
    where.mkdir(parents=True, exist_ok=True)
    for args in (["init", "-q", "-b", branch], ["config", "user.email", "t"],
                 ["config", "user.name", "t"], ["config", "commit.gpgsign", "false"]):
        subprocess.run(["git", *args], cwd=where, check=True, capture_output=True)
    (where / "a.txt").write_text("a\n", encoding="utf-8")
    subprocess.run(["git", "add", "a.txt"], cwd=where, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-q", "-m", "a"], cwd=where, check=True, capture_output=True)
    return where


def _artifact(store: Path, name: str, tree: str, branch: str, boundary: str = "handoff",
              writer: str | None = None, item: str | None = None) -> Path:
    import save  # noqa: PLC0415

    written = {field: f"what {field} carries" for field, _ in save.FIELDS}
    written.update({"boundary": boundary, "tree": tree, "branch": branch})
    if writer is not None:
        written["writer"] = writer
    if item is not None:
        written["item"] = item
    path = store / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"{field}: {value}\n" for field, value in written.items()),
                    encoding="utf-8")
    return path


def _stated(age: int | None, store: Path | None, store_why: str | None = None,
            stop: str = "") -> Callable[[str | None], Settings]:
    return lambda _cwd: {"age": age, "store": str(store) if store else None,
                         "store_why": store_why, "stop": stop}


def _stop(cwd: Path | str, session: str, **extra: object) -> Block:
    payload: Block = {"hook_event_name": EVENT, "session_id": session, "cwd": str(cwd)}
    payload.update({key: value for key, value in extra.items()
                    if isinstance(value, (str, bool))})
    return payload


def _said(answer: Block) -> str:
    import config as reader  # noqa: PLC0415

    inner = reader.as_block(answer.get("hookSpecificOutput"))
    return " ".join(str(part) for part in (inner.get("additionalContext"),
                                           answer.get("reason"), answer.get("systemMessage"))
                    if part)


def _an_example(carrier: str, at: str | None = None, **artifacts: object) -> Config | None:
    """The first example whose store is carried by `carrier`, resolved with `artifacts` set.

    `at` is the skills root it is resolved at, the examples directory where None.
    ⚠️ A value of None removes the key. Found by the value rather than named, so no file this code
    points at is one project's configuration.
    """
    import config as reader  # noqa: PLC0415

    for name in sorted(os.listdir(reader.EXAMPLES)):
        if not name.endswith((".yaml", ".yml")):
            continue
        with open(os.path.join(reader.EXAMPLES, name), encoding="utf-8") as handle:
            data = reader.as_block(reader._load_yaml(handle.read(), reader.CONFIG_PATH))
        block = reader.as_block(reader.as_block(data.get("context")).get("artifacts"))
        if block.get("carrier") != carrier:
            continue
        for key, value in artifacts.items():
            if value is None:
                block.pop(key, None)
            else:
                block[key] = reader.as_value(value)
        with reader.open_surface(reader.SURFACE) as handle:
            facts = reader.surface_facts(handle.read())
        return reader._resolve(data, at or reader.EXAMPLES, facts, False)
    return None


def _unavailable_names_the_key(age: int | None) -> bool | None:
    """Whether the reader names the key as unavailable, over an example carrying a store."""
    resolved = _an_example("file", max_age_minutes=age)
    return None if resolved is None else any(KEY in line for line in resolved.unavailable())


def mid_item_blocks(answer: Callable[[Block, Callable[[str | None], Settings]], Block],
                    where: Path, age: int) -> list[str]:
    """Every stop taken while an item is in work that `answer` blocks, by name (issue 898).

    Each is planted in a clone of its own under a session of its own, so no answer rests on what
    another one left behind.
    """
    import _test_fixtures as fixtures  # noqa: PLC0415
    import holder  # noqa: PLC0415

    blocked: list[str] = []
    for name, dirty, stale, detached, elsewhere, holding in (
            ("a clean claim", False, False, False, False, ""),
            ("a claim with uncommitted changes", True, False, False, False, ""),
            ("a claim whose save is past the age", True, True, False, False, ""),
            ("an item's tree with its HEAD detached", True, False, True, False, ""),
            # Only the tree's holder record says this one is an item's: no branch, and not this
            # session's claim.
            ("another session's tree with its HEAD detached", True, False, True, False, "another"),
            ("a dirty main checkout, the item in its own tree", False, False, False, True, "")):
        scratch = where / name.replace(" ", "-")
        store = scratch / "store"
        store.mkdir(parents=True)
        main_checkout, tree = fixtures.plant_repository(scratch)
        holder.record(tree, holding or name)
        if detached:
            subprocess.run(["git", "checkout", "-q", "--detach"], cwd=tree, check=True,
                           capture_output=True)
        if dirty:
            (tree / "b.txt").write_text("work\n", encoding="utf-8")
        if elsewhere:
            (main_checkout / "b.txt").write_text("work\n", encoding="utf-8")
        if stale:
            old = _artifact(store, "old.yaml", str(tree), "feature/7-x")
            past = time.time() - datetime.timedelta(minutes=age + 1).total_seconds()
            os.utime(old, (past, past))
        told = answer(_stop(main_checkout if elsewhere else tree, name), _stated(age, store))
        if told.get("decision") == "block":
            blocked.append(name)
    return blocked


def _land(where: Path, session: str) -> Path:
    """A clone whose item 7 `session` took and whose tree is gone. The main checkout."""
    import _test_fixtures as fixtures  # noqa: PLC0415
    import holder  # noqa: PLC0415

    where.mkdir(parents=True)
    main_checkout, tree = fixtures.plant_repository(where)
    holder.record(tree, session)
    subprocess.run(["git", "worktree", "remove", "--force", str(tree)], cwd=main_checkout,
                   check=True, capture_output=True)
    return main_checkout


def _landing_suite(tell: Callable[[str, bool, str], None], where: Path, age: int) -> None:
    """Hold that a landed item is asked for its landing save, once, and for no other."""
    import holder  # noqa: PLC0415
    import save  # noqa: PLC0415

    store = where / "store"
    store.mkdir(parents=True)
    stated = _stated(age, store)
    branch = "feature/7-x"

    def check(label: str, held: bool, why: str = "") -> None:
        tell(label, held, why)

    def asks(root: Path, session: str) -> bool:
        return save_answer(_stop(root, session), settings=stated).get("decision") == "block"

    print("\nan item this session landed:")
    check("the landing's boundary is one the save form carries", LANDING in save.BOUNDARIES)
    root = _land(where / "one", "one")
    told = save_answer(_stop(root, "one"), settings=stated)
    reason = str(told.get("reason"))
    check("⛔ with no landing save blocks the stop, naming the item, its branch and the finishing "
          "role's step", told.get("decision") == "block" and "7 (`feature/7-x`)" in reason
          and "landing-artifact.md" in reason, repr(told))
    check("and is said once", not asks(root, "one"))
    check("another session, which landed nothing, is asked nothing", not asks(root, "two"))
    artifact = _artifact(store, "7.yaml", "none, released", branch, boundary=LANDING)
    check("⛔ the landing save written, nothing is owed",
          save_answer(_stop(root, "one"), settings=stated) == {})
    (root / "b.txt").write_text("work\n", encoding="utf-8")
    check("⛔ nor a second save for a checkout left dirty after it",
          save_answer(_stop(root, "one"), settings=stated) == {})
    artifact.unlink()
    replaced = _land(where / "replaced", "replaced")
    first = _artifact(store, "7.yaml", "none, released", branch, boundary=LANDING)
    silent = not asks(replaced, "replaced")
    _artifact(store, "7.yaml", "none, released", branch, boundary="asked")
    check("⛔ a save asked for after the landing's, replacing it, does not bring the demand back",
          silent and not asks(replaced, "replaced"))
    first.unlink()
    early = _land(where / "early", "early")
    before = _artifact(store, "7.yaml", "none, released", branch, boundary=LANDING)
    past = time.time() - datetime.timedelta(days=1).total_seconds()
    os.utime(before, (past, past))
    check("one written before this claim was taken is another landing's, and does not count",
          asks(early, "early"))
    before.unlink()
    for at, (what, planted, holds) in enumerate((
            ("at another boundary", {"boundary": "handoff"}, True),
            ("by the compaction script", {"writer": "script"}, True),
            ("for another item", {"branch": "feature/70-x"}, True),
            ("for another item whose title names this one",
             {"branch": "feature/12-y", "item": "12, what issue 7 added"}, True),
            ("naming the item and no branch", {"branch": "released", "item": "7, a title"}, False),
    )):
        session = f"case-{at}"
        clone = _land(where / session, session)
        written = _artifact(store, "case.yaml", "released",
                            str(planted.get("branch", branch)),
                            boundary=str(planted.get("boundary", LANDING)),
                            writer=planted.get("writer"), item=planted.get("item"))
        check(f"a save {what} {'is no landing save' if holds else 'is its landing save'}",
              asks(clone, session) == holds)
        written.unlink()
    dropped = _land(where / "dropped", "dropped")
    holder.forget(dropped, branch)
    check("a claim given up before it landed is asked for nothing", not asks(dropped, "dropped"))
    # What is said once per session is keyed on its name, so no other section's session is this one.
    unread = _land(where / "unread", "landing-unread")
    blocked_store = where / "a-file"
    blocked_store.write_text("no store\n", encoding="utf-8")
    said = save_answer(_stop(unread, "landing-unread"), settings=_stated(age, blocked_store))
    check("⛔ a store that could not be read is said unread, never as a landing with no save",
          "unread" in _said(said) and "decision" not in said, repr(said))
    for session, dirty in (("damaged-clean", False), ("damaged-dirty", True)):
        damaged = _land(where / session, session)
        if dirty:
            (damaged / "b.txt").write_text("work\n", encoding="utf-8")
        claims = holder.sessions_path(damaged, session)
        if claims is not None:
            claims.write_text("{", encoding="utf-8")
        said = save_answer(_stop(damaged, session), settings=stated)
        check(f"⛔ and so is a damaged file of the session's claims, over a "
              f"{'dirty' if dirty else 'clean'} tree",
              "claims" in _said(said) and "unread" in _said(said) and "decision" not in said,
              repr(said))


def _log_suite(check: Callable[[str, bool, str], None], where: Path, age: int) -> None:
    """Hold what each answer leaves in the hand-back log, and that the log changes no answer."""
    import _hand_back_store as hand_backs  # noqa: PLC0415

    marker = "MARKER-7f3a"
    empty = where / "store"
    empty.mkdir(parents=True)
    stated = _stated(age, empty)

    def kept(root: Path) -> list[dict[str, list[str]]]:
        log = hand_backs.store(str(root))
        return [one.arms for one in hand_backs.fold(hand_backs.events(log)[0])] if log else []

    def planted(name: str, branch: str, dirty: bool) -> Path:
        root = _repository(where / name, branch)
        if dirty:
            (root / "b.txt").write_text("work\n", encoding="utf-8")
        return root

    print("\nthe log of what is handed back:")
    for name, root, reasons in (
            ("dirty", planted("dirty", "main", True), ["uncommitted_changes"]),
            ("landed", _land(where / "landed", "landed"), ["landed_unsaved"])):
        save_answer(_stop(root, name, last_assistant_message=marker), settings=stated)
        check(f"⛔ a block over {' and '.join(reasons)} leaves one record naming it",
              kept(root) == [{"save": reasons}], repr(kept(root)))
        save_answer(_stop(root, name), settings=stated)
        check("and the stop after it, told nothing, leaves none", len(kept(root)) == 1,
              repr(kept(root)))
    held = planted("claim", "feature/7-a", True)
    save_answer(_stop(held, "claim"), settings=stated)
    check("⛔ a stop with an item in work leaves none", kept(held) == [], repr(kept(held)))
    log = hand_backs.store(str(where / "dirty"))
    check("⛔ no word of the reply is in the log", log is not None and not any(
        marker in path.read_text(encoding="utf-8") for path in log.glob("*.jsonl")), "")
    quiet = planted("quiet", "main", False)
    save_answer(_stop(quiet, "quiet"), settings=stated)
    check("a stop that owes nothing leaves none", kept(quiet) == [], repr(kept(quiet)))
    unread = planted("unread", "main", True)
    save_answer(_stop(unread, "unread"), settings=_stated(age, None, "planted"))
    check("a store that could not be read is recorded as that, not as a save owed",
          kept(unread) == [{"save": ["store_unread"]}], repr(kept(unread)))
    if log is not None:
        for path in sorted(log.iterdir()):
            path.unlink()
        log.rmdir()
    before = save_answer(_stop(where / "dirty", "writable"), settings=stated)
    if log is not None:
        for path in sorted(log.iterdir()):
            path.unlink()
        log.rmdir()
        log.write_text("a file where the store would be\n", encoding="utf-8")
    after = save_answer(_stop(where / "dirty", "unwritable"), settings=stated)
    check("⛔ a log that cannot be written leaves the answer as it was",
          before.get("decision") == "block" and after == before, repr((before, after)))


def self_test() -> int:  # noqa: PLR0915 -- one assertion per rule, read top to bottom
    failures = 0

    def check(label: str, held: bool, why: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'} {label}" + ("" if held else f" -- {why}"))
        if not held:
            failures += 1

    os.environ["CLAUDE_PLUGIN_DATA"] = tempfile.mkdtemp()
    scratch = Path(tempfile.mkdtemp())
    store = scratch / "store"
    store.mkdir()
    dirty = _repository(scratch / "dirty", "main")
    (dirty / "b.txt").write_text("work\n", encoding="utf-8")
    top_dirty = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=dirty,
                               capture_output=True, text=True, check=True).stdout.strip()
    clean = _repository(scratch / "clean", "main")
    claim = _repository(scratch / "claim", "feature/808-a-claim")
    plain = scratch / "plain"
    plain.mkdir()
    broken = scratch / "broken"
    broken.mkdir()
    (broken / ".git").write_text(f"gitdir: {scratch / 'nowhere'}\n", encoding="utf-8")
    age = 30
    stated = _stated(age, store)

    print("planted violations:")
    check("⛔ an age bound to a name inside the script is caught",
          ages_written("AGE = 30\ndef f(x):\n    return x > AGE\n") == ["line 1: 30"],
          repr(ages_written("AGE = 30\n")))
    check("a position read out of a sequence is no age, and is not caught",
          ages_written("def f(t):\n    return t[2], t[:2]\n") == [],
          repr(ages_written("def f(t):\n    return t[2]\n")))
    check("⛔ and so is one compared, written as a fallback for the key, or handed to a duration",
          ages_written("def f(x):\n    return x > 30\n") == ["line 2: 30"]
          and ages_written("def g(c):\n    return c.get(KEY) or 45\n") == ["line 2: 45"]
          and ages_written("import datetime\nd = datetime.timedelta(minutes=60)\n")
          == ["line 2: 60"],
          repr(ages_written("def g(c):\n    return c.get(KEY) or 45\n")))
    late = "x = 1\n# ---- The suite.\ny = 30\n# ---- End of the suite.\nz = 30\n"
    check("a literal after the suite, where `hook` and `main` could sit, is scanned",
          ages_written(outside_the_suite(late)) == ["line 5: 30"],
          repr(ages_written(outside_the_suite(late))))
    arm: dict[str, object] = {"args": ["x/save_owed.py", "hook"], "timeout": TREE_SECONDS}
    entry: dict[str, object] = {"hooks": [arm]}
    tight: dict[str, object] = {"hooks": {EVENT: [entry]}}
    check("a hook file whose timeout leaves no room for the git calls is caught",
          check_the_carrier_still_calls_this(json.dumps(tight)) != [])
    no_handler: dict[str, dict[str, object]] = {"hooks": {}}
    check("a hook file with no `Stop` handler for this script is caught",
          check_the_carrier_still_calls_this(json.dumps(no_handler)) != [])
    check("⛔ no repository is read off the disk, not off git's words, so no locale changes it",
          not _inside_a_repository(str(plain)) and _inside_a_repository(str(broken)))
    planted_clean: Tree = {"top": top_dirty, "dirty": False, "branch": "main", "claim": False,
                           "why": None}
    check("⛔ a reader that takes an unreadable tree as clean is caught",
          read_tree(str(broken)) != planted_clean and read_tree(str(broken))["why"] is not None,
          repr(read_tree(str(broken))))

    print("\nthe rule, held:")
    told = save_answer(_stop(dirty, "a"), settings=stated)
    check("⛔ a dirty tree with no artifact blocks the stop, with a reason naming the save "
          "and the save role",
          told.get("decision") == "block" and "A save is owed (§ 23)" in str(told.get("reason"))
          and "mjolnir:save" in str(told.get("reason")) and f"{age} minutes" in _said(told),
          repr(told))
    check("⛔ a second stop on the same condition in the same session is answered with nothing",
          save_answer(_stop(dirty, "a"), settings=stated) == {})
    check("⛔ a stop already continued by a stop hook is answered with nothing",
          save_answer(_stop(dirty, "b", stop_hook_active=True), settings=stated) == {})
    check("a subagent's stop is answered with nothing, and leaves the condition to the parent",
          save_answer(_stop(dirty, "c", agent_id="sub1"), settings=stated) == {}
          and save_answer(_stop(dirty, "c"), settings=stated).get("decision") == "block")
    fresh = _artifact(store, "saves/808.yaml", top_dirty, "main")
    check("⛔ the same tree with an artifact for it written within the age leaves the hook silent",
          save_answer(_stop(dirty, "d"), settings=stated) == {}
          and save_answer(_stop(dirty, "a"), settings=stated) == {})
    fresh.unlink()
    again = save_answer(_stop(dirty, "a"), settings=stated)
    check("a stop that found a save covering it cleared the condition, so it is told again",
          again.get("decision") == "block", repr(again))
    old = _artifact(store, "saves/old.yaml", top_dirty, "main")
    later = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=age + 1)
    check("an artifact older than the age does not count",
          covered(str(store), age, read_tree(str(dirty)), later) == (False, None))
    old.unlink()
    other = _artifact(store, "elsewhere/other.yaml", str(scratch / "another-tree"),
                      "feature/9-another")
    check("an artifact naming another tree and another branch does not count",
          covered(str(store), age, read_tree(str(dirty))) == (False, None))
    other.unlink()
    elsewhere_on_main = _artifact(store, "elsewhere/main.yaml", str(scratch / "another-tree"),
                                  "main")
    check("⛔ nor one naming another tree on a branch no claim names, `main` here",
          covered(str(store), age, read_tree(str(dirty))) == (False, None))
    elsewhere_on_main.unlink()
    for written in (f"{top_dirty}/", f"the tree at {top_dirty}."):
        spelled = _artifact(store, "saves/spelled.yaml", written, "a branch written as prose")
        check(f"an artifact writing the tree as {written!r} still names it",
              covered(str(store), age, read_tree(str(dirty))) == (True, None))
        spelled.unlink()
    nested = _artifact(store, "elsewhere/nested.yaml", f"{top_dirty}/deeper", "x")
    check("nor one naming a path under this tree rather than the tree",
          covered(str(store), age, read_tree(str(dirty))) == (False, None))
    nested.unlink()
    snapshot = _artifact(store, "saves/snapshot.yaml", top_dirty, "main", boundary="compaction",
                         writer="script")
    check("⛔ nor a snapshot the compaction arm wrote for this tree: it is no save (#809)",
          covered(str(store), age, read_tree(str(dirty))) == (False, None))
    snapshot.unlink()
    by_role = _artifact(store, "saves/role.yaml", top_dirty, "main", writer="role")
    check("and the same artifact marked as the role's does count, so the arm above is not vacuous",
          covered(str(store), age, read_tree(str(dirty))) == (True, None))
    by_role.unlink()
    malformed = _artifact(store, "saves/bad.yaml", top_dirty, "main", boundary="whenever")
    check("nor one that fails the save form",
          covered(str(store), age, read_tree(str(dirty))) == (False, None))
    malformed.unlink()
    check("⛔ a claim checked out with no holder record beside it is in work all the same",
          save_answer(_stop(claim, "e"), settings=stated) == {})
    (claim / "b.txt").write_text("work\n", encoding="utf-8")
    check("⛔ and so it is with uncommitted changes and no save",
          save_answer(_stop(claim, "f"), settings=stated) == {})
    missed = mid_item_blocks(lambda payload, given: save_answer(payload, settings=given),
                             scratch / "mid-item", age)
    check("⛔ no stop taken while an item is in work is blocked for a save (issue 898)",
          missed == [], repr(missed))

    def the_old_rule(payload: Block, _given: Callable[[str | None], Settings]) -> Block:
        tree = read_tree(str(payload.get("cwd")))
        return {"decision": "block"} if tree["dirty"] or tree["claim"] else {}

    caught = mid_item_blocks(the_old_rule, scratch / "mid-item-planted", age)
    check("⛔ and an answer that blocks on work or a claim, as it once did, is caught on every one",
          len(caught) == 6, repr(caught))
    check("a clean tree on no claim owes nothing", save_answer(_stop(clean, "g"),
                                                               settings=stated) == {})
    check("a directory in no repository owes nothing", save_answer(_stop(plain, "h"),
                                                                   settings=stated) == {})
    unread_tree = save_answer(_stop(broken, "i"), settings=stated)
    check("⛔ a tree git cannot read is said as unread, never as no save owed",
          "unread" in _said(unread_tree) and "Not \"no save owed\"" in _said(unread_tree)
          and "decision" not in unread_tree, repr(unread_tree))
    check("and said once per session",
          save_answer(_stop(broken, "i"), settings=stated) == {})
    walled = scratch / "walled"
    walled.mkdir()
    (walled / "inner").mkdir()
    os.chmod(walled / "inner", 0)
    try:
        unwalkable = save_answer(_stop(dirty, "j"), settings=_stated(age, walled))
    finally:
        os.chmod(walled / "inner", 0o700)
    check("⛔ a store that cannot be walked is said as unread, never as no save owed",
          "unread" in _said(unwalkable) and "could not be walked" in _said(unwalkable)
          and "decision" not in unwalkable, repr(unwalkable))
    os.environ.pop("UNSET_808", None)
    unset_example = _an_example("file", max_age_minutes=age, dir="$UNSET_808/artifacts")
    unset_settings = settings_from(unset_example) if unset_example else None
    unset = (save_answer(_stop(dirty, "k"), settings=lambda _cwd: unset_settings)
             if unset_settings else {})
    check("⛔ and so is a store whose address names a variable nobody set, read through the reader",
          "unread" in _said(unset) and "UNSET_808" in _said(unset), repr(unset))
    slow = covered(str(store), age, read_tree(str(dirty)), bound=-1)
    check("⛔ a walk that runs past its bound is unread, never a store holding nothing",
          slow[0] is None and "not walked within" in str(slow[1]), repr(slow))
    flat = scratch / "flat"
    for name in ("one.yaml", "two.yaml"):
        _artifact(flat, name, "elsewhere", "main")

    def slower_than_the_bound(_fields: Block, _written: float) -> bool:
        time.sleep(0.2)
        return False

    within = _walk(str(flat), 0, 0.1, slower_than_the_bound)
    check("⛔ and so is one that runs past it among the files of a single folder",
          within[0] is None and "not walked within" in str(within[1]), repr(within))
    os.environ["PLANTED_808"] = str(scratch)
    stated_example = _an_example("file", max_age_minutes=age, dir="$PLANTED_808/a-planted-store")
    from_reader = settings_from(stated_example) if stated_example else None
    check("the reader's age and its store, its variable expanded, come through for a configuration",
          from_reader is not None and from_reader["age"] == age
          and from_reader["store"] == str(scratch / "a-planted-store"), repr(from_reader))
    # ⛔ Issue 850: a store stating no directory is the default under the clone's common git
    # directory, and is named rather than read as nowhere to walk.
    import config as reader  # noqa: PLC0415

    # A scratch clone of its own, so the store walked is nowhere this checkout keeps saves.
    clone_850 = _repository(scratch / "clone-850", "main")
    (clone_850 / "b.txt").write_text("work\n", encoding="utf-8")
    top_850 = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=clone_850,
                             capture_output=True, text=True, check=True).stdout.strip()
    no_dir = _an_example("file", str(clone_850), max_age_minutes=age, dir=None, committed=False)
    no_dir_settings = settings_from(no_dir) if no_dir else None
    clone_common = reader.common_directory(str(clone_850))
    default_store = (os.path.join(clone_common, reader.SAVE_STORE_DEFAULT)
                     if clone_common else None)
    check("⛔ a configuration stating no directory names the default store, never nowhere to walk",
          no_dir_settings is not None and default_store is not None
          and no_dir_settings["store"] == default_store
          and no_dir_settings["store_why"] is None, repr(no_dir_settings))
    # ⛔ And the walk the stop makes covers the tree from there once the system temporary
    # directory is emptied, which a `$TMPDIR` store cannot survive (§ 11).
    if default_store is not None:
        _artifact(Path(default_store), "850.yaml", top_850, "main", writer="role")
    held_tmpdir = os.environ.get("TMPDIR")
    os.environ["TMPDIR"] = tempfile.mkdtemp()
    tempfile.tempdir = None
    try:
        after_reboot = settings_from(no_dir) if no_dir else None
        walked = (covered(str(after_reboot["store"]), age, read_tree(str(clone_850)))
                  if after_reboot and after_reboot["store"] else (None, "no store named"))
    finally:
        if held_tmpdir is None:
            os.environ.pop("TMPDIR", None)
        else:
            os.environ["TMPDIR"] = held_tmpdir
        tempfile.tempdir = None
    check("⛔ an artifact in the default store still covers the tree with TMPDIR emptied",
          walked == (True, None), repr(walked))
    no_age = _an_example("file", max_age_minutes=None)
    check("a configuration carrying a store and stating no age states no check",
          no_age is not None and settings_from(no_age)["age"] is None)
    no_store = _an_example("none")
    check("⛔ under `context.artifacts.carrier: none` nothing is read and nothing is said",
          no_store is not None and settings_from(no_store)["age"] is None
          and save_answer(_stop(dirty, "p"), settings=lambda _cwd: settings_from(no_store))
          == {} if no_store is not None else False)

    real_root = reader.hook_root

    def broken_root(cwd: str | None, project_dir: str | None = None) -> str:
        raise RuntimeError("planted")

    reader.hook_root = broken_root
    try:
        crashed = settings_of(str(dirty))
    finally:
        reader.hook_root = real_root
    check("⛔ a reader that fails is said, never read as a configuration stating no age",
          crashed["age"] is None and "reader failed" in crashed["stop"], repr(crashed))
    check("a configuration stating no age gets no check",
          save_answer(_stop(dirty, "l"), settings=_stated(None, None)) == {})
    check("⛔ and the reader names the key as unavailable, and not once an age is stated",
          _unavailable_names_the_key(None) is True and _unavailable_names_the_key(age) is False,
          repr((_unavailable_names_the_key(None), _unavailable_names_the_key(age))))
    unresolved = save_answer(_stop(dirty, "m"),
                             settings=_stated(None, None, None, " The reader refused: planted."))
    check("⛔ a configuration that does not resolve is said once, in the reader's sentence",
          "planted" in str(unresolved.get("systemMessage")), repr(unresolved))
    check("an event that is not a stop is answered with nothing",
          save_answer({**_stop(dirty, "n"), "hook_event_name": "PostToolUse"},
                      settings=stated) == {})
    _landing_suite(check, scratch / "landing", age)
    _log_suite(check, scratch / "log", age)
    own = outside_the_suite(Path(__file__).read_text(encoding="utf-8"))
    check("⛔ the script writes no age of its own, outside the suite", ages_written(own) == [],
          repr(ages_written(own)))
    problems = check_the_carrier_still_calls_this(CARRIER.read_text(encoding="utf-8"))
    check("the hook file registers `save_owed.py hook` on Stop, with room for its git calls",
          not problems, "; ".join(problems))
    out = io.StringIO()
    hook(io.StringIO(json.dumps(_stop(dirty, "o"))), lambda payload:
         save_answer(payload, settings=stated), out)
    check("the hook prints one JSON answer", '"decision": "block"' in out.getvalue(),
          out.getvalue())
    print()
    if failures:
        print(f"{failures} check(s) failed.")
        return 1
    print("All checks held.")
    return 0


# ---- End of the suite. ----


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
