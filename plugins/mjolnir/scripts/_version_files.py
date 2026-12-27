from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config  # noqa: E402

# What a `replace` writes the version in as, and ⛔ **the only placeholder this
# module knows**. A project's replacement states it literally, which is what
# makes one form serve `version = "{version}"` and `Latest: **v{version}` alike.
#
# ⚠️ Substituted by a plain replacement rather than through a format call: the
# replacement is a project's own string and may legitimately carry a brace --
# every build file that declares a map does -- and a format call would read those
# as fields of its own and fail on a correct configuration.
PLACEHOLDER = "{version}"

# The heading level a changelog's own entries sit at, and ⛔ **the one shape this
# module imposes on a file rather than reading off the facet.** It is stated
# here because § 34 declares no key for it: an entry is a `## <version>`
# section, in document order and newest first, and a facet key for the level
# would be a facet resting on a single case.
#
# ⚠️ So the insert is positional and not structural: the entry goes above the
# first line that looks like an entry of the same level, or at the head of the
# file where there is none. ⛔ What that cannot do is merge into an entry that is
# already there, which is reported rather than attempted -- a changelog already
# carrying the version being cut is a release somebody started and this module
# has no standing to finish.
ENTRY_LEVEL = "## "


def _entry_heading(version: str) -> str:
    return f"{ENTRY_LEVEL}{version}"


def _applied(entry: config.Block, text: str, version: str) -> str:
    """One file's new text. Only ever called for an entry whose plan holds."""
    if entry["kind"] == "changelog":
        heading = _entry_heading(version)
        lines = text.splitlines(keepends=True)
        at = next(
            (i for i, line in enumerate(lines) if line.startswith(ENTRY_LEVEL)),
            len(lines),
        )
        before = lines[:at]
        # ⛔ **Whatever precedes the insert is made to end in a blank line**, and
        # both halves of that are measured rather than tidiness. A file with no
        # final newline had the heading run straight into the line above it --
        # `# Changelog## 1.0.0` -- and a preamble ending in a single newline left
        # the heading abutting it, which markdown does not render as a heading at
        # all. ⚠️ Where there is nothing before the insert -- an empty file, or a
        # file whose first line is already an entry -- neither arm fires and no
        # leading blank line is added.
        if before and not before[-1].endswith("\n"):
            before[-1] += "\n"
        if before and before[-1].strip():
            before.append("\n")
        # ⚠️ A trailing newline on the inserted block and a blank line after it:
        # inserted above an entry that is already there, the heading would
        # otherwise run into it.
        return "".join(before + [f"{heading}\n\n"] + lines[at:])
    pattern = re.compile(config.as_text(entry["pattern"]))
    replacement = config.as_text(entry["replace"]).replace(PLACEHOLDER, version)
    # ⛔ A plain string and never a template: `re.sub` reads a backslash in its
    # replacement as a group reference, and a project's own replacement may
    # legitimately carry one. Measured on the surface's own example, whose
    # replacement is `version = "{version}"` and whose pattern carries two.
    def literal(_match: re.Match[str]) -> str:
        return replacement

    return pattern.sub(literal, text)
