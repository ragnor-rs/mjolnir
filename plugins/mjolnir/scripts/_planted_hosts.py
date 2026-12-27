from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Sequence

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from _values import Block, Value  # noqa: E402

if TYPE_CHECKING:
    from _leases import HostRun


def _dumped(value: Value) -> str:
    return json.dumps(value)


class _Loaded:
    """`_a_config`'s stand-in: the dotted-path accessor over `data`, and the skills root.

    ⚠️ The code root and the mirror records are the already-run arm's reads, which
    no plant built on this ever reaches: it states no `already_run` block, so that
    arm answers nothing before it asks either.
    """

    def __init__(self, data: Block, root: str) -> None:
        self.skills_root = root
        self.code_root = root
        self.data = data

    def get(self, path: str, default: Value = None) -> Value:
        node: Value = self.data
        for part in path.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def mirrors(self) -> list[Block]:
        return []

    def local_tests(self) -> Block:
        return {"carried": False, "full_suite_locally": False, "suites": []}


def _a_config(resources_stated: list[Value], repo: str | None = "an-owner/a-repository",
              root: str = ".") -> _Loaded:
    """A stand-in for the shared reader's answer, carrying only what an arm reads.

    ⛔ A fake and not a mock: it answers as the reader does for the two things an
    arm asks it, so a rename of either key reddens here rather than passing.
    ⚠️ Its shape is the production one -- the dotted-path accessor and the skills
    root -- because a fixture thinner than that tests the fixture.
    """
    return _Loaded({
        "host": {"repo": repo},
        "branch_model": {"exclusive_resources": resources_stated},
    }, root)


A_HEAD = "a" * 40

A_GATE_GREEN: Block = {"databaseId": 11, "status": "completed", "conclusion": "success",
                       "createdAt": "2026-01-01T00:01:00Z",
                       "startedAt": "2026-01-01T00:01:00Z", "event": "pull_request",
                       "url": "https://a-host/runs/11"}


def _a_host(comments: list[str] | None = None, number: int | None = 7, code: int = 0,
            head: str | None = A_HEAD, diffs: dict[str, str] | None = None,
            listed: Sequence[int] = (7,), gate: list[Value] | None = None,
            edited: str | None = "2026-01-01T00:00:00Z", gate_code: int = 0) -> HostRun:
    """A stand-in for the host, answering the reads the merge guard makes.

    `gate` is every run the body-reading gate has at the head, one current green by
    default, and `edited` the change's last body edit, None where it was never edited.
    """

    def run(args: list[str], _timeout: int) -> tuple[int, str]:
        if code:
            return code, ""
        if args[:2] == ["run", "list"]:
            listing: list[Value] = [A_GATE_GREEN] if gate is None else gate
            return (gate_code, "") if gate_code else (0, _dumped(listing))
        if args[:2] == ["api", "graphql"]:
            return 0, _dumped({"data": {"repository": {"pullRequest": {"lastEditedAt": edited}}}})
        if args[0] == "api" and re.fullmatch(r"repos/[^/]+/[^/]+/pulls/\d+", args[-1]):
            return (0, _dumped({"head": {"sha": head}, "base": {"ref": "a-base/ref"}})) \
                if head is not None else (1, "")
        if args[0] == "api" and "/compare/a-base%2Fref..." in args[-1]:
            found = (diffs or {}).get(args[-1].rpartition("...")[2])
            return (0, found) if found is not None else (1, "")
        if args[:2] == ["api", "--paginate"]:
            return 0, _dumped([{"body": body} for body in (comments or [])])
        if args[:2] == ["pr", "view"]:
            return 0, _dumped({"number": number} if number is not None else {})
        if args[:2] == ["pr", "list"]:
            return 0, _dumped([{"number": each} for each in listed])
        return 1, ""

    return run
