from __future__ import annotations

import platform
import sys
from pathlib import Path
from typing import Protocol

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config as reader  # noqa: E402
import executed  # noqa: E402

CITATION = "§ 48"
PASSING, FAILING = "passing", "failing"
LIVE_GUARD_TOOLS = "live_guard.session_tools"
LIVE_GUARD_LOCAL = "live_guard.local_names"


class Reads(Protocol):
    """What the reading of a command needs of a configuration: one dotted key at a time."""

    def get(self, path: str, default: reader.Value = None) -> reader.Value: ...


class QAError(Exception):
    """A request § 48 refuses, named so the role can fix it."""


def passes(status: int, count: int | None, skipped: list[reader.Value]) -> bool:
    """Whether a reading passed: exited zero, executed a case, and every skip says what it wanted."""
    said = all(reader.as_text(reader.as_block(skip).get("wanted")).strip() for skip in skipped)
    return status == 0 and count is not None and count > 0 and said


def handed(resolved: Reads, environ: dict[str, str]) -> dict[str, str]:
    """The variables a reading's command is handed: § 14's list, less every credential-shaped name.

    ⛔ A variable the project has not said a role holds is not handed, and `[]`
    hands nothing. Nor is one whose name § 14's report reads as credential-shaped:
    a reading runs in the item's own tree and needs no credential, and one it
    held could reach a live environment.
    """
    import boundary  # noqa: E402 -- § 14's reading of a name, never a second grammar

    stated = reader.as_texts(resolved.get("environment.inherits"))
    return {name: environ[name] for name in stated
            if name in environ and not boundary.CREDENTIAL_NAME.search(name)}


def refuse_live(resolved: Reads, command: str) -> None:
    """Refuse a command that would drive a live environment.

    Two shapes are read from the configuration: a deploy target's own command,
    matched on its text up to its first placeholder with whitespace folded, and
    a command § 21 says opens a session on a machine the project has not named
    local. ⚠️ A target command that opens with a placeholder has no literal to
    match, and what a command reaches by an address written some other way is
    not read here; the credentials withheld by `handed` are what keep a live
    environment out of its reach.
    """
    spoken = " ".join(command.split())
    for target in reader.as_blocks(resolved.get("deploy")):
        invocation = target.get("command")
        literal = " ".join(invocation.split("{", 1)[0].split()) if isinstance(invocation, str) else ""
        if literal and literal in spoken:
            raise QAError(
                f"the command runs deploy target {target.get('name')!r}'s own invocation; a "
                f"reading is taken in the item's tree and never against an environment a deploy "
                f"reaches ({CITATION})."
            )
    if not reader.as_blocks(resolved.get(LIVE_GUARD_TOOLS)):
        return
    import live  # noqa: E402 -- § 21's reading of a command, imported only where it is stated

    local = {str(name).strip() for name in reader.as_texts(resolved.get(LIVE_GUARD_LOCAL))}
    for hold in live.holds(resolved, command):
        machine = hold.get("machine")
        if not (isinstance(machine, str) and machine in local):
            raise QAError(
                f"the command opens a session on {machine or 'a machine it does not name'} "
                f"(§ 21); a reading never drives a live environment ({CITATION})."
            )


def counts(output: str) -> tuple[int | None, list[reader.Value]]:
    """The executed count and the skips a run printed in § 16's form, read off its own lines.

    Only lines § 16's grammar matches are read, so a runner's own output beside
    them is not refused. A count stated twice settles nothing and reads as none.
    """
    lines = [line.strip() for line in output.splitlines()
             if executed.EXECUTED_LINE.match(line.strip())
             or executed.SKIPPED_LINE.match(line.strip())]
    if not any(executed.EXECUTED_LINE.match(line) for line in lines):
        return None, []
    try:
        count, skips = executed.report("\n".join(lines))
    except executed.Unreadable:
        return None, []
    return count, [{"count": number, "wanted": wanted} for number, wanted in skips]


RUN_KEYS = {"environment", "executed", "skipped", "report"}
ENVIRONMENT_KEYS = {"kind", "tree", "platform", "inherited"}
LOCAL = "local"


def ran(tree: str, shell: dict[str, str], output: str) -> reader.Block:
    report = [line.strip() for line in output.splitlines()
              if executed.EXECUTED_LINE.match(line.strip())
              or executed.SKIPPED_LINE.match(line.strip())]
    count, skipped = counts("\n".join(report))
    return {"environment": {"kind": LOCAL, "tree": tree, "platform": platform.platform(),
                            "inherited": [*sorted(shell)]},
            "executed": count, "skipped": skipped, "report": [*report]}


def _cell(text: str) -> str:
    """One table cell: one line, its backslashes and then its pipes escaped."""
    return " ".join(text.split()).replace("\\", "\\\\").replace("|", "\\|")


def _code(text: str) -> str:
    """A code span over one cell's text, wide enough for any backtick inside it."""
    flat = _cell(text)
    return f"`` {flat} ``" if "`" in flat else f"`{flat}`"
