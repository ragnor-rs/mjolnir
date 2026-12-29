from __future__ import annotations

import contextlib
import os
import re
import tempfile

CITATION = "§ 47"

# Where a planner's drafts are kept before a carrier reads them, under the item's directory.
DRAFTS = "drafts"
DRAFT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
REJECTED = "rejected"
CORRECTIONS = "corrections"
CHOICES = "choices"
FROZEN = "frozen"
SUBDIR = "research"


class ResearchError(Exception):
    """A request § 47 refuses, named so the role can fix it."""


class Unreadable(Exception):
    """A file, the configuration or the tree could not be read."""


def item_dir(store: str, root: str, item: str) -> str:
    """The directory the item's research documents are kept in, outside every tree."""
    import _record_store as record_store

    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", item):
        raise ResearchError(f"the item {item!r} is not an identifier a directory can be named "
                            f"for ({CITATION}).")
    try:
        repository = record_store.repository_key(root)
    except record_store.Unreadable as error:
        raise Unreadable(str(error)) from error
    return os.path.join(store, SUBDIR, repository, item)


FILES = {"plan": "plan.json", "research": "research.md", "implementation": "implementation.md",
         "binding": "binding.json", REJECTED: "rejected.json", "tests": "tests.json",
         "condition": "condition.json", "scenarios": "scenarios.json",
         CORRECTIONS: "corrections.json", FROZEN: "frozen.json", CHOICES: "choices.json"}


def _replace(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=os.path.dirname(path))
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        out.write(text)
    os.replace(temporary, path)


def drop_draft(directory: str, source: str | None, *, last: bool = False) -> None:
    drafts = os.path.realpath(os.path.join(directory, DRAFTS))
    spent: list[str] = []
    if last:
        with contextlib.suppress(OSError):
            spent = [os.path.join(drafts, name) for name in os.listdir(drafts)]
    elif source is not None:
        spent = [one for one in [os.path.realpath(source)] if os.path.dirname(one) == drafts]
    for path in spent:
        with contextlib.suppress(OSError):
            os.remove(path)
    with contextlib.suppress(OSError):
        os.rmdir(drafts)


def draft(directory: str, name: str, text: str) -> dict[str, object]:
    """Keep a planner's draft under the item's directory, outside every tree, and say where.

    ⛔ The planner holds no tool that writes a file, so a document it composes reaches the
    carriers that read `--file` through here, and only here: one path segment under `drafts/`.
    """
    if not DRAFT_NAME.fullmatch(name):
        raise ResearchError(f"the draft's name {name!r} is not one path segment of letters, "
                            f"digits, dots, dashes and underscores ({CITATION}).")
    if not text.strip():
        raise ResearchError(f"the draft {name} is empty ({CITATION}).")
    path = os.path.join(directory, DRAFTS, name)
    _replace(path, text)
    return {"draft": name, "path": path}
