"""Where a session's calls are recorded, and the readers its records are read back with."""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from pathlib import Path

KIND = "runs"
UNNAMED = "unnamed"
STOPS = ("Stop", "SubagentStop")
MONTH = re.compile(r"^\d{4}-\d{2}$")
Record = dict[str, object]


def _block(value: object) -> Record:
    if isinstance(value, dict):
        pairs: Record = value
        return pairs
    return {}


def _list(value: object) -> list[object]:
    if isinstance(value, list):
        items: list[object] = value
        return items
    return []


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _number(value: object) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _moment(value: object) -> datetime | None:
    try:
        at = datetime.fromisoformat(_text(value))
    except ValueError:
        return None
    return at if at.tzinfo is not None else None


def git_directories(top: Path) -> tuple[Path, Path] | None:
    gitdir = top / ".git"
    if gitdir.is_file():
        stated = gitdir.read_text(encoding="utf-8").splitlines()[0]
        if not stated.startswith("gitdir:"):
            return None
        gitdir = (top / stated[len("gitdir:"):].strip()).resolve()
    if not gitdir.is_dir():
        return None
    common = gitdir / "commondir"
    return gitdir, ((gitdir / common.read_text(encoding="utf-8").strip()).resolve()
                    if common.is_file() else gitdir)


def _places(cwd: str, session: str) -> tuple[Path, Path] | None:
    here = Path(os.path.realpath(cwd))
    top = next((one for one in (here, *here.parents) if (one / ".git").exists()), None)
    if top is None:
        return None
    places = git_directories(top)
    if places is None:
        return None
    leaf = re.sub(r"[^A-Za-z0-9_-]", "_", session)
    kept = places[1] / "mjolnir"
    return kept / "records" / KIND, kept / "sessions" / f"{leaf}.json"
