#!/usr/bin/env python3
"""Leave a save artifact at the compaction boundary where no fresh one exists, and never block it.

The rule is `schema.md § 23 -> When a save is owed, and the boundary it names`: the event before a
compaction is measured firing, for a manual and for an auto compaction, and this script is the arm
that event runs, registered on `PreCompact`:

    hook    a PreCompact payload on stdin: where the item the branch names has no fresh artifact in
            the store, write a snapshot of what a script can read, in the save artifact's own form
            (`save.py`); then print the fields a resume needs as instructions for the summary

⛔ **It never blocks a compaction.** Every arm exits 0, a torn payload and a failure included: an
auto compaction runs because the window is full, and a session stalled there has no room left to
save in. The person ruled it on 2026-12-21 (#809).

⛔ **A snapshot never replaces a richer artifact.** It is written only where `save.chosen` finds no
fresh artifact for the item, by either writer; it carries `writer: script`, so a resume reads a
role's artifact over it however much later it is; and it is created exclusively, so an existing
file is never written over -- a harness that fires the event again with no compaction following,
as measured, writes nothing the second time.

⛔ **No model call and no network read.** The claim ref is read as last fetched and the item's
title is not read; a field a script cannot answer says so rather than being left blank.

Usage:
    compaction.py hook          a PreCompact payload on stdin
    compaction.py --self-test
"""

from __future__ import annotations

import contextlib
import datetime
import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import IO, TYPE_CHECKING, NamedTuple, Protocol

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _item_names as item_names  # noqa: E402

if TYPE_CHECKING:
    from _values import Block, Value

    class Stores(Protocol):
        """What `store_of` reads off a configuration: the store's key and its roots."""

        @property
        def code_root(self) -> str: ...

        def get(self, path: str, default: Value = None) -> Value: ...

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all. A reading: it refuses nothing.
CARRIER_CLASS = "reading"

CITATION = "schema § 23 → When a save is owed, and the boundary it names"
EVENT = "PreCompact"
CARRIER = Path(__file__).resolve().parent.parent / "hooks" / "hooks.json"
UNESTABLISHED_ACCEPTANCE = (
    "not established: a script cannot read which parts of the item's condition are answered. "
    "Read the item and the tree, or the summary of the compacted window"
)
UNESTABLISHED_ASKED = (
    "not established: a script cannot read what this pass asked or what was answered. The "
    "summary of the compacted window carries it"
)


class Project(NamedTuple):
    """What the configuration answers for one event: where artifacts go, and the item's root."""

    store: str | None  # None ⇒ the project carries no store, or none could be resolved
    code_root: str
    key: str | None  # the tracker's key in front of an item's number, or None


def _git(where: str, *args: str, strip: bool = True) -> str | None:
    """One read-only git answer, or None. ⛔ Never `fetch`, `ls-remote` or anything that leaves.

    ⚠️ `strip=False` for a status listing: stripped, its first line loses the space that is half
    of its status code, and every path read off it at a fixed column loses its first character.
    """
    try:
        done = subprocess.run(["git", "-C", where, *args], capture_output=True, text=True,
                              check=False, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    return done.stdout.strip() if strip else done.stdout


def resolve(cwd: str) -> Project | None:
    """The project's store, code root and key, through the one reader; None where none resolves."""
    import config as reader  # noqa: PLC0415 -- the path is set at import time

    loaded, _stop = reader.read_or_why(reader.hook_root(cwd, os.environ.get("CLAUDE_PROJECT_DIR")))
    if loaded is None:
        return None
    return Project(store_of(loaded), loaded.code_root, item_names.tracker_key(loaded.skills_root))


def store_of(loaded: Stores) -> str | None:
    """Where the role writes its save artifacts, which is where a snapshot goes and is read from.

    ⛔ `save_store`, the store the bookkeeping role writes into and `save_owed.py` reads, and
    never `run_record_store`, which moves a run's process records out of an in-tree store: a
    snapshot is a save artifact, and read from anywhere else it would miss the role's fresh one.
    None where the project carries no store; where it states no directory, the default under the
    clone's common git directory (§ 11).
    """
    import config as reader  # noqa: PLC0415

    return reader.save_store(loaded)


def _item(branch: str, key: str | None) -> str | None:
    import load  # noqa: PLC0415

    return load.item_of(branch, key)


def _committed(tree: str) -> str:
    last = _git(tree, "log", "-1", "--format=%h %s")
    changed = _git(tree, "status", "--porcelain", "--untracked-files=all", strip=False)
    head = f"last commit {last}" if last else "the last commit could not be read"
    if changed is None:
        return f"{head}; what is uncommitted could not be read"
    paths = [line[3:] for line in changed.splitlines() if len(line) > 3]
    if not paths:
        return f"{head}; nothing uncommitted"
    shown = ", ".join(paths[:12]) + (f", and {len(paths) - 12} more" if len(paths) > 12 else "")
    return f"{head}; uncommitted, {len(paths)} path(s): {shown}"


def snapshot(item: str, branch: str, tree: str, project: Project) -> str:
    """The artifact text, in `save.py`'s form, from what a script can read."""
    import save  # noqa: PLC0415

    fetched = _git(tree, "rev-parse", "--short", f"refs/remotes/origin/{branch}")
    claim = (f"the claim ref origin/{branch} reads {fetched} as last fetched (not fetched now)"
             if fetched else f"the claim ref origin/{branch} is not among the refs last fetched")
    fields = {
        "writer": save.SCRIPT_WRITER,
        "boundary": "compaction",
        "item": f"{item} — its title is not read: the compaction script makes no tracker call",
        "code_root": project.code_root,
        "branch": f"{branch}; {claim}",
        "tree": tree,
        "acceptance": UNESTABLISHED_ACCEPTANCE,
        "committed": _committed(tree),
        "asked": UNESTABLISHED_ASKED,
    }
    # ⛔ Every value JSON-quoted, which YAML reads as a double-quoted scalar: a `#` or a `: ` in
    # a commit subject would otherwise cut or refuse the value.
    return "".join(f"{name}: {json.dumps(value, ensure_ascii=False)}\n"
                   for name, value in fields.items())


def _instructions(item: str, branch: str, tree: str, written: str | None, kept: str | None) -> str:
    where = (f"A snapshot of what a script could read was written to {written}." if written
             else f"The artifact a resume reads is {kept}." if kept
             else "No artifact was written.")
    return (
        f"Compaction boundary for item {item} ({CITATION}). {where} Keep in the summary, "
        f"verbatim: the item {item}; the branch {branch}; the tree {tree}; which parts of the "
        "item's acceptance condition are answered and which are not; what is uncommitted; every "
        "question asked and its answer or that it is open; and the next step. A resume reads "
        "these from the summary where the artifact cannot carry them."
    )


def answer(payload: Block, *, resolving: Callable[[str], Project | None] = resolve,
           now: Callable[[], datetime.datetime] | None = None) -> tuple[str | None, str]:
    """(the snapshot path written or None, the instructions for the summary or "")."""
    import save  # noqa: PLC0415

    if payload.get("hook_event_name") != EVENT:
        return None, ""
    cwd = payload.get("cwd")
    if not isinstance(cwd, str) or not cwd:
        return None, ""
    tree = _git(cwd, "rev-parse", "--show-toplevel")
    branch = _git(cwd, "rev-parse", "--abbrev-ref", "HEAD")
    if not tree or not branch or branch == "HEAD":
        return None, ""
    project = resolving(cwd)
    if project is None:
        return None, ""
    item = _item(branch, project.key)
    if item is None:
        return None, ""
    if project.store is None:
        return None, _instructions(item, branch, tree, None, None)
    kept = save.chosen(item, project.store, tree)
    if kept is not None:
        return None, _instructions(item, branch, tree, None, kept[0])
    session = str(payload.get("session_id") or "unknown")[:8]
    stamp = now() if now is not None else datetime.datetime.now(datetime.UTC)
    name = f"save-{stamp:%Y-%m-%d}-{item}-snapshot-{session}.yaml"
    path = os.path.join(project.store, save.SAVES_DIR, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    try:
        # ⛔ Exclusive: an existing file of this name is never written over.
        with open(path, "x", encoding="utf-8") as handle:
            handle.write(snapshot(item, branch, tree, project))
    except FileExistsError:
        return None, _instructions(item, branch, tree, None, path)
    return path, _instructions(item, branch, tree, path, None)


def hook(stream: IO[str], out: IO[str] | None = None,
         resolving: Callable[[str], Project | None] = resolve) -> int:
    """Answer one payload. ⛔ Exits 0 on every arm: a compaction is never blocked here."""
    out = out if out is not None else sys.stdout
    try:
        import config as reader  # noqa: PLC0415

        payload: object = json.load(stream)
        _written, said = answer(reader.as_block(reader.as_value(payload)), resolving=resolving)
        if said:
            # ⚠️ Plain text, not a JSON answer: on PreCompact the harness makes stdout
            # instructions for the summary, measured reaching it on 2026-12-20
            # (docs/configuration-surface/28-the-bookkeeping-role-and-the-two-keys-that.md).
            # ⛔ Inside the guard too: a pipe that fails while
            # this is written is not a reason to fail the compaction.
            print(said, file=out)
    except Exception:  # noqa: BLE001 -- a compaction must not be stopped by this
        return 0
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return self_test()
    if argv == ["hook"]:
        return hook(sys.stdin)
    print(f"unrecognised argument(s): {' '.join(argv)}\n\n{__doc__}")
    return 2


# ---- The suite. Each case is held by a check that is first shown a planted violation. ----


def check_the_carrier_still_calls_this(text: str) -> list[str]:
    """The hook file registers `compaction.py hook` on PreCompact."""
    import config as reader  # noqa: PLC0415

    loaded: object = json.loads(text)
    registered = reader.as_block(reader.as_block(reader.as_value(loaded)).get("hooks"))
    calls = [reader.as_texts(arm.get("args"))
             for entry in reader.as_blocks(registered.get(EVENT))
             for arm in reader.as_blocks(entry.get("hooks"))]
    if any(any(part.endswith("/compaction.py") for part in args) and "hook" in args
           for args in calls):
        return []
    return [f"no `{EVENT}` handler calls `compaction.py hook`"]


def _payload(cwd: str, event: str = EVENT, session: str = "abcdef0123456789") -> Block:
    return {"hook_event_name": event, "cwd": cwd, "session_id": session, "trigger": "auto"}


def _files(store: Path) -> dict[str, bytes]:
    return {str(path.relative_to(store)): path.read_bytes()
            for path in sorted(store.rglob("*")) if path.is_file()}


def _no_store(_cwd: str) -> Project | None:
    return Project(None, "c", None)


def _unresolved(_cwd: str) -> Project | None:
    return None


def self_test() -> int:  # noqa: PLR0915 -- one assertion per rule, read top to bottom
    import io  # noqa: PLC0415
    import tempfile  # noqa: PLC0415

    import save  # noqa: PLC0415

    failures = 0

    def check(label: str, held: bool, why: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'}  {label}" + ("" if held else f": {why}"))
        failures += 0 if held else 1

    def fixed() -> datetime.datetime:
        return datetime.datetime(2026, 12, 21, tzinfo=datetime.UTC)

    root_of_suite = Path(tempfile.gettempdir()) / "compaction-suite-root"
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        tree = save.a_repository(str(root / "tree"), "feature/809-event-compaction",
                                 "work: a # in a subject")
        store = root / "store"
        store.mkdir()
        project = Project(str(store), "code (/the/root)", None)

        def given(_cwd: str) -> Project | None:
            return project


        print("the snapshot, where no fresh artifact exists")
        written, said = answer(_payload(tree), resolving=given, now=fixed)
        check("a snapshot is written where the item has no artifact", written is not None,
              f"wrote nothing; said {said!r}")
        text = Path(written).read_text(encoding="utf-8") if written else ""
        recovered, problems = save.read(text)
        check("and `save.py check`'s reading holds it", recovered is not None and not problems,
              f"reported {problems!r}")
        check("it names its writer as the script and its boundary as the compaction",
              recovered is not None and save.writer_of(recovered) == save.SCRIPT_WRITER
              and recovered.get("boundary") == "compaction", f"read {recovered!r}")
        check("it is an artifact of the item the branch names",
              [path for path, _ in save.artifacts_for("809", str(store))] == [written],
              f"store holds {_files(store)!r}")
        check("a commit subject carrying `#` survives in the value",
              "a # in a subject" in str((recovered or {}).get("committed")), f"read {recovered!r}")
        check("nothing uncommitted is said so", "nothing uncommitted" in str(
              (recovered or {}).get("committed")), f"read {recovered!r}")
        check("a field a script cannot answer says so rather than being blank",
              str((recovered or {}).get("acceptance", "")).startswith("not established")
              and str((recovered or {}).get("asked", "")).startswith("not established"),
              f"read {recovered!r}")
        check("the summary is told the fields a resume needs, and where the snapshot is",
              "acceptance condition" in said and str(written) in said, f"said {said!r}")

        (Path(tree) / ".hidden").write_text("x\n", encoding="utf-8")
        (Path(tree) / "work.txt").write_text("changed\n", encoding="utf-8")
        listed = _committed(tree)
        # ⛔ Found live on 2026-12-20: a stripped status listing cut the first path's first
        # character, so `.claude/mjolnir.yaml` was written as `claude/mjolnir.yaml`. The first
        # line here is a modified tracked file, whose status code opens with a space.
        check("every uncommitted path is named whole, the first one included",
              " work.txt" in listed and ".hidden" in listed and "ork.txt" not in
              listed.replace("work.txt", ""), f"listed {listed!r}")
        subprocess.run(["git", "-C", tree, "checkout", "-q", "--", "work.txt"], check=True)
        (Path(tree) / ".hidden").unlink()
        os.utime(Path(tree) / "work.txt", (0.0, 0.0))

        print()
        print("nothing written where an artifact is fresh, and nothing written over")
        before = _files(store)
        again, said = answer(_payload(tree, session="fedcba9876543210"), resolving=given, now=fixed)
        check("a fresh snapshot present writes nothing", again is None and _files(store) == before,
              f"wrote {again!r}")
        for path in store.rglob("*.yaml"):
            path.unlink()
        role = store / "saves" / "809.yaml"
        role.write_text("boundary: asked\nitem: \"issue 809 — the item\"\ncode_root: c\n"
                        "branch: b\ntree: t\nacceptance: \"two of four answered\"\ncommitted: c\n"
                        "asked: \"nothing open\"\n", encoding="utf-8")
        before = _files(store)
        kept, said = answer(_payload(tree), resolving=given, now=fixed)
        check("a fresh role-written artifact leaves the store byte for byte as it was",
              kept is None and _files(store) == before, f"wrote {kept!r}")
        check("and the summary is pointed at the role's artifact", str(role) in said,
              f"said {said!r}")
        role.unlink()
        taken = store / "saves" / "save-2026-12-21-809-snapshot-abcdef01.yaml"
        taken.write_text("not mine\n", encoding="utf-8")
        over, _said = answer(_payload(tree), resolving=given, now=fixed)
        check("an existing file of the snapshot's name is never written over",
              over is None and taken.read_text(encoding="utf-8") == "not mine\n",
              f"wrote {over!r}")
        taken.unlink()

        print()
        print("where nothing is written at all")
        none_store, said = answer(_payload(tree), resolving=_no_store,
                                  now=fixed)
        check("a project carrying no store writes nothing", none_store is None
              and not list(store.rglob("*.yaml")), f"wrote {none_store!r}")
        other = save.a_repository(str(root / "other"))
        none_item, said = answer(_payload(other), resolving=given, now=fixed)
        check("a branch naming no item writes nothing and says nothing",
              none_item is None and not said and not list(store.rglob("*.yaml")),
              f"wrote {none_item!r}, said {said!r}")
        stop, said = answer(_payload(tree, event="PostToolUse"), resolving=given, now=fixed)
        check("another event is answered with nothing", stop is None and not said,
              f"wrote {stop!r}")
        unresolved, said = answer(_payload(tree), resolving=_unresolved, now=fixed)
        check("a configuration that does not resolve writes nothing", unresolved is None
              and not said, f"wrote {unresolved!r}")

        print()
        print("it never blocks, and never leaves the machine")
        out = io.StringIO()
        check("a torn payload exits 0 and says nothing",
              hook(io.StringIO("{not json"), out) == 0 and not out.getvalue(),
              f"said {out.getvalue()!r}")

        def boom(_cwd: str) -> Project:
            raise RuntimeError("planted")

        class Broken(io.StringIO):
            def write(self, _text: str) -> int:
                raise BrokenPipeError("planted")

        check("a pipe that breaks while the summary is told exits 0",
              hook(io.StringIO(json.dumps(_payload(tree))), Broken(), resolving=given) == 0,
              "a broken stdout raised out of the hook")
        out = io.StringIO()
        check("a failure inside the arm exits 0",
              hook(io.StringIO(json.dumps(_payload(tree))), out, resolving=boom) == 0,
              "the arm raised out of the hook")
        shims = root / "shims"
        shims.mkdir()
        marker = root / "left-the-machine"
        real_git = subprocess.run(["sh", "-c", "command -v git"], capture_output=True,
                                  text=True, check=False).stdout.strip()
        (shims / "gh").write_text(f"#!/bin/sh\ntouch '{marker}'\nexit 1\n", encoding="utf-8")
        (shims / "git").write_text(
            "#!/bin/sh\nfor a in \"$@\"; do case \"$a\" in fetch|ls-remote|push|pull|clone) "
            f"touch '{marker}';; esac; done\nexec '{real_git}' \"$@\"\n", encoding="utf-8")
        for shim in shims.iterdir():
            shim.chmod(0o755)
        # ⚠️ The arms above leave a fresh snapshot, which would make this run write nothing and
        # read as a command that left the machine. The store starts empty here.
        for path in store.rglob("*.yaml"):
            path.unlink()
        path_was = os.environ["PATH"]
        os.environ["PATH"] = f"{shims}{os.pathsep}{path_was}"
        try:
            ran, _said = answer(_payload(tree), resolving=given, now=fixed)
        finally:
            os.environ["PATH"] = path_was
        check("a snapshot is written with no fetch and no host call",
              ran is not None and not marker.exists(), "a command left the machine")
        (shims / "git").write_text(f"#!/bin/sh\ntouch '{marker}'\nexec '{real_git}' \"$@\"\n",
                                   encoding="utf-8")
        os.environ["PATH"] = f"{shims}{os.pathsep}{path_was}"
        try:
            for path in store.rglob("*.yaml"):
                path.unlink()
            answer(_payload(tree), resolving=given, now=fixed)
        finally:
            os.environ["PATH"] = path_was
        check("the shim is not vacuous: a git call through it is seen", marker.exists(),
              "the shim saw nothing, so its silence above proves nothing")

    print()
    print("where a snapshot is read and written")

    class Stating:
        code_root = str(root_of_suite)
        skills_root = str(root_of_suite)

        def __init__(self, **values: Value) -> None:
            self.values = values

        def get(self, path: str, default: Value = None) -> Value:
            return self.values.get(path, default)

    inside = str(root_of_suite / ".claude" / "artifacts")
    check("an in-tree store is where the snapshot goes, as the role's own artifacts do",
          store_of(Stating(**{"context.artifacts.carrier": "file",
                              "context.artifacts.dir": inside})) == inside,
          "the snapshot was sent to another store than the role writes into")
    check("a project carrying no store has none",
          store_of(Stating(**{"context.artifacts.carrier": "none"})) is None,
          "a store was read where the project carries none")

    # ⛔ Issue 850: with no stated directory the snapshot goes to the default store under the
    # clone's common git directory, which outlives an emptied temporary folder.
    import shutil  # noqa: PLC0415

    import config as reader  # noqa: PLC0415

    with tempfile.TemporaryDirectory() as scratch:
        clone = save.a_repository(str(Path(scratch) / "clone"), "feature/850-a-durable-store",
                                  "work: the durable store")
        # The session's temporary folder, apart from the clone, so emptying it is the reboot.
        standing_temp = Path(scratch) / "standing-temp"
        standing_temp.mkdir()
        temp_was = os.environ.get("TMPDIR")
        os.environ["TMPDIR"] = str(standing_temp)
        try:
            defaulted = Stating(**{"context.artifacts.carrier": "file"})
            defaulted.skills_root = defaulted.code_root = clone
            in_temp = Stating(**{"context.artifacts.carrier": "file",
                                 "context.artifacts.dir": "$TMPDIR/a-project/artifacts"})
            in_temp.skills_root = in_temp.code_root = clone
            common = reader.common_directory(clone)
            absent = store_of(defaulted)
            temp_store = store_of(in_temp)
        finally:
            if temp_was is None:
                os.environ.pop("TMPDIR", None)
            else:
                os.environ["TMPDIR"] = temp_was
        check("with no directory stated the snapshot store is the default under the common "
              "git directory",
              common is not None and absent == str(Path(common) / reader.SAVE_STORE_DEFAULT),
              f"answered {absent!r}")
        check("a stated `$TMPDIR` store resolves inside the session's temporary folder",
              temp_store == str(standing_temp / "a-project" / "artifacts"),
              f"answered {temp_store!r}")
        found: dict[str, list[str]] = {}
        for label, where in (("default", absent), ("temp", temp_store)):
            if where is None:
                continue

            def at_store(_cwd: str, store_path: str = where) -> Project | None:
                return Project(store_path, "code (the clone)", None)

            written, said = answer(_payload(clone), now=fixed, resolving=at_store)
            check(f"the snapshot is written into the {label} store", written is not None
                  and Path(os.path.realpath(written)).is_relative_to(os.path.realpath(where)),
                  f"wrote {written!r}; said {said!r}")
        shutil.rmtree(standing_temp)
        standing_temp.mkdir()
        for label, where in (("default", absent), ("temp", temp_store)):
            found[label] = ([path for path, _ in save.artifacts_for("850", where)]
                            if where is not None else [])
        check("once the temporary folder is emptied the default store still holds the snapshot",
              len(found["default"]) == 1, f"found {found!r}")
        check("and the `$TMPDIR` store has lost it, so the reading above is not vacuous",
              found["temp"] == [], f"found {found!r}")

    print()
    print("the hook file still calls this")
    check("hooks.json registers `compaction.py hook` on PreCompact",
          not check_the_carrier_still_calls_this(CARRIER.read_text(encoding="utf-8")),
          "; ".join(check_the_carrier_still_calls_this(CARRIER.read_text(encoding="utf-8"))))
    check("and an unregistered one is caught",
          bool(check_the_carrier_still_calls_this('{"hooks": {}}')),
          "an empty hook file passed")

    with contextlib.suppress(Exception):
        sys.stdout.flush()
    print()
    print(f"{failures} failed" if failures else "all held")
    return 1 if failures else 0


# ---- End of the suite. ----


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
