#!/usr/bin/env python3
from __future__ import annotations

import re

TEXTS = (".md", ".mdx", ".markdown", ".rst", ".adoc", ".asciidoc", ".txt")


def glob(pattern: str) -> re.Pattern[str]:
    """A path glob as a pattern over a whole path: `*` and `?` within a directory, `**` across."""
    out: list[str] = []
    index = 0
    while index < len(pattern):
        if pattern.startswith("**/", index):
            out.append("(?:.*/)?")
            index += 3
        elif pattern.startswith("**", index):
            out.append(".*")
            index += 2
        elif pattern[index] == "*":
            out.append("[^/]*")
            index += 1
        elif pattern[index] == "?":
            out.append("[^/]")
            index += 1
        else:
            out.append(re.escape(pattern[index]))
            index += 1
    return re.compile("".join(out))
