from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config as reader  # noqa: E402

CITATION = "§ 45"


class Unreadable(Exception):
    """A file or the tree could not be read."""


def frontmatter(text: str) -> reader.Block:
    """The agent file's frontmatter, parsed as YAML by the one reader.

    ⛔ A YAML parse and never a line reader: a harness reads the frontmatter as
    YAML, so a reading of fewer forms than YAML has is a reading a writer can
    hide in -- a plain scalar continued onto an indented line is one more tool
    to the harness and no tool to a line reader.
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise Unreadable(f"the agent definition opens with no frontmatter ({CITATION}).")
    for end, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            try:
                loaded = reader._load_yaml("\n".join(lines[1:end]), "the agent definition")
            except reader.ConfigError as error:
                raise Unreadable(f"{error} ({CITATION}).") from error
            if loaded is None:
                return {}
            if not isinstance(loaded, dict):
                raise Unreadable(f"the agent definition's frontmatter is not a mapping ({CITATION}).")
            return reader.as_block(loaded)
    raise Unreadable(f"the agent definition's frontmatter is never closed ({CITATION}).")


def tools_of(held: reader.Block) -> list[str] | None:
    """The tools the frontmatter names, or None where it names no tool list at all.

    A list entry that is not text is kept as its own spelling, so it is refused
    rather than dropped.
    """
    if "tools" not in held:
        return None
    value = held["tools"]
    if value is None:
        return []
    if isinstance(value, list):
        return [entry.strip() if isinstance(entry, str) else repr(entry) for entry in value
                if entry != ""]
    if isinstance(value, str):
        return [part.strip() for part in value.split(",") if part.strip()]
    return [repr(value)]
