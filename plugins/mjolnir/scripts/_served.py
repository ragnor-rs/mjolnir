from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Optional, Protocol, TypedDict

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config  # noqa: E402

# § 32's trigger a failing criterion steps the item back on. ⛔ **Named here and
# performed nowhere in this module**: the ask goes through the port, which reads
# the project's own `reversals` and refuses where it rules no edge. What this
# constant is for is that the role never spells the trigger itself -- a role that
# composed the word would be inventing the edge § 32 says is configured.
REJECTED = "acceptance_rejected"


class CannotAnswer(Exception):
    """The answer cannot be given, and the message says what is missing."""


class _Resolved(Protocol):
    """The accessors this module reads off a resolved configuration."""

    def verify(self) -> Optional[config.Block]: ...

    def get(self, path: str, /) -> config.Value: ...

    @property
    def code_root(self) -> str: ...

    def root(self, key: str, /) -> _Resolved: ...

    def unavailable(self) -> list[str]: ...


class _Plan(TypedDict):
    """What a pass against one target reads."""

    target: str
    not_live: config.Value
    code_root: config.Value
    root: str
    identity_command: str
    baseline: config.Block
    breakpoints: list[config.Value]
    browser: Optional[config.Block]
    rejection_trigger: str
    rules_rejection: bool


class _ServedRead(TypedDict):
    target: str
    root: str
    command: str
    exit_status: int
    commit: Optional[str]
    stderr: Optional[str]


class _Served(_ServedRead, total=False):
    """The commit a target serves, and why it is unestablished where it is."""

    unestablished: str


def stated(resolved: _Resolved) -> config.Block | None:
    """§ 41's facet as this project states it, or `None` where it states none."""
    return resolved.verify()


def _target(resolved: _Resolved, name: str) -> tuple[config.Block, str]:
    """One § 33 target by name, with § 41's command for it.

    ⛔ **The target list is § 33's and this module carries no vocabulary of its
    own.** A name no entry carries is a stop listing the names the project
    states -- the same resolution § 31's `refused_on` makes against the same
    list, so a reader meets one answer about target names and not two.

    ⚠️ **A target the project deploys to and states no command for is its own
    answer**: no pass may be taken against it, which § 41 makes a reading of the
    configuration rather than a fault. Reported with the targets that do carry
    one, so the reply can say which.
    """
    entries = [
        entry
        for entry in config.as_blocks(resolved.get("deploy"))
        if entry.get("name") == name
    ]
    if not entries:
        named = [entry.get("name") for entry in config.as_blocks(resolved.get("deploy"))]
        raise CannotAnswer(
            f"`{name}` is no target this project deploys to (§ 33). The targets "
            f"it states are: {', '.join(repr(one) for one in named) or 'none'}."
        )
    facet = stated(resolved) or {}
    command = config.as_block(facet.get("identity")).get(name)
    if not isinstance(command, str) or not command:
        judged = sorted(config.as_block(facet.get("identity")))
        raise CannotAnswer(
            f"this project states no `verify.identity` command for the `{name}` "
            "target, so no acceptance pass may be taken against it (§ 41). The "
            f"targets it judges on are: {', '.join(repr(one) for one in judged) or 'none'}."
        )
    return dict(entries[0]), command


def _root_of(resolved: _Resolved, entry: config.Block) -> str:
    """The repository one § 33 target's act is in, read off that target's entry.

    ⛔ **Through the named root's own view and never off the project.** § 1 states
    `roots.code` per code root where a project carries several, so the
    project-level read **refuses** there -- which is the reader working rather
    than a value to reach around. ⚠️ **An entry stating no root is a project with
    one**, and the project-level read is then the one answer there is.

    ⚠️ **Measured rather than read off the accessor's name.** The first form of
    this called `code_root(<the entry's name>)`, which is a property: the
    argument was discarded and the refusal above arrived on the two-root example
    instead. The suite's own stand-in declared that accessor as a **method**, so
    every arm over it passed -- the fake's seam being wider than the reader's.
    """
    named = config.as_text(entry.get("code_root"))
    return (resolved.root(named) if named else resolved).code_root


def _instrument(facet: config.Block, name: str) -> Optional[config.Block]:
    """The instrument § 41's `browser` states for one target, or `None`."""
    entry = config.as_block(facet.get("browser")).get(name)
    return dict(config.as_block(entry)) if isinstance(entry, dict) else None


def plan(resolved: _Resolved, name: str) -> _Plan:
    """What a pass against one target reads, with nothing run.

    ⛔ **Nothing is invoked here**, which is what makes this answerable before a
    person is asked for anything: the command that would read the commit, the
    repository it runs in, the baseline both sides of the comparison are built
    from and the widths a handover may name.
    """
    facet = stated(resolved)
    if facet is None:
        raise CannotAnswer(
            "this project judges nothing on a deploy target "
            "(`verify.carrier: none`), so there is no plan to take (§ 41)."
        )
    entry, command = _target(resolved, name)
    root = _root_of(resolved, entry)
    return {
        "target": name,
        "not_live": entry.get("not_live"),
        "code_root": entry.get("code_root"),
        "root": root,
        "identity_command": command,
        "baseline": dict(config.as_block(facet["baseline"])),
        "breakpoints": list(config.as_list(facet["breakpoints"])),
        # ⚠️ `None` where the target states no instrument, which every reader of
        # this plan reports as no browser reading (§ 41).
        "browser": _instrument(facet, name),
        # ⛔ Named rather than composed by whoever reads this: the step back a
        # failing criterion owes is § 32's trigger, asked for through the port.
        "rejection_trigger": REJECTED,
        "rules_rejection": any(
            isinstance(rule, dict) and rule.get("trigger") == REJECTED
            for rule in config.as_list(resolved.get("reversals"))
        ),
    }


def _ran(command: str, root: str) -> subprocess.CompletedProcess[str]:
    """Run a project's own command in a root, whole and unprefixed.

    ⚠️ Through the shell because the command is stated whole: § 33's rule for an
    invocation is this one's too -- nothing is prefixed to it and nothing is read
    out of it but what it printed.
    """
    return subprocess.run(
        command, shell=True, cwd=root, capture_output=True, text=True, timeout=120
    )


def served_commit(resolved: _Resolved, name: str) -> _Served:
    """The commit a target serves, read by running the project's own command.

    ⛔ **This is the only source**, which is how § 41's two wrong readings are
    refused without a key: there is nowhere here for an artefact digest or a
    branch head to come from.

    ⚠️ **A command that printed nothing is unestablished and never *the same
    commit***. What it exited with is carried through, because a command that
    failed and a target serving nothing are different answers and only one of
    them is about the item.
    """
    answer = plan(resolved, name)
    try:
        ran = _ran(answer["identity_command"], answer["root"])
    except (OSError, subprocess.SubprocessError) as broken:
        raise CannotAnswer(
            f"the command reading the commit the `{name}` target serves could not "
            f"be run in {answer['root']!r}: {broken}."
        ) from None
    printed = ran.stdout.strip()
    out: _Served = {
        "target": name,
        "root": answer["root"],
        "command": answer["identity_command"],
        "exit_status": ran.returncode,
        "commit": printed or None,
        "stderr": ran.stderr.strip() or None,
    }
    if ran.returncode != 0 or not printed:
        out["unestablished"] = (
            "the command did not print a commit, so what this target serves is "
            "**unestablished** rather than unchanged (§ 11). A reading taken "
            "against it would be a reading about nothing."
        )
    return out
