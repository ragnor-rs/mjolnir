from __future__ import annotations

import sys
from pathlib import Path
from typing import Protocol

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import spend as position  # noqa: E402
from _values import Block  # noqa: E402


class Reading(position.Reads, Protocol):
    """What an arm reads of a configuration: the dotted-path accessor and the skills root."""

    @property
    def skills_root(self) -> str: ...


GUARD_EVENT = "PreToolUse"


def _deny(reason: str) -> Block:
    return {
        "hookSpecificOutput": {
            "hookEventName": GUARD_EVENT,
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }
