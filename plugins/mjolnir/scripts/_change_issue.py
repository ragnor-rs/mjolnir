from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, NamedTuple

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _host_reads as host_reads  # noqa: E402
import holder  # noqa: E402
from _item_names import CITATION, _shown  # noqa: E402
from _values import as_value  # noqa: E402
from adapters import _code_host_closing as closing_reading  # noqa: E402

if TYPE_CHECKING:
    from _leases import HostRun

GITHUB = "github.com"
_PAGE = re.compile(r"\bhttps?://(?P<host>[^\s/]+)/(?P<slug>[\w.-]+/[\w.-]+)/pulls?/(?P<number>\d+)(?!\d)")
_OPENS_ON_A_DATE = re.compile(r"(?:19|20)\d{2}-(?:0[1-9]|1[0-2])(?:-|$)")
_CLOSES_NOTHING = re.compile(
    r"^[ ]{0,3}(?P<fence>`{3,}|~{3,}).*?(?:^[ ]{0,3}(?P=fence)|\Z)|<!--.*?(?:-->|\Z)"
    r"|(?<!`)(?P<span>`+)(?!`)(?:(?!\n\s*\n).)*?(?<!`)(?P=span)(?!`)", re.DOTALL | re.MULTILINE)


class Naming(NamedTuple):
    item: str
    said: str
    otherwise: str


class Page(NamedTuple):
    host: str
    slug: str
    number: str


def _closed_by(repo: str, body: str, key: str | None) -> list[tuple[str, str]]:
    prose = _CLOSES_NOTHING.sub(" ", body)
    found = [(closing_reading.item_in(repo, one["url"] or one["repo"],
                                      one["at"] or one["far"] or one["near"]), one.group(0))
             for one in closing_reading.CLOSES.finditer(prose)]
    if key:
        keyed = re.compile(r"\b(?i:close[sd]?|fix(?:e[sd])?|resolve[sd]?)(?::\s*|\s+)"
                           rf"(?P<item>{re.escape(key)}-\d+)\b")
        found += [(one.group("item"), one.group(0)) for one in keyed.finditer(prose)]
    return found


def named_in(repo: str, body: str, branch: str, key: str | None) -> list[Naming]:
    found = [Naming(item, f"its body says `{said}`", "correct its body")
             for item, said in _closed_by(repo, body, key)]
    item = holder.item_of(branch)
    is_the_trackers = item.isdigit() or (key is not None and item.startswith(f"{key}-"))
    if is_the_trackers and not _OPENS_ON_A_DATE.match(branch.rsplit("/", 1)[-1]):
        found.append(Naming(item, f"its branch is `{branch}`",
                            "rename its branch on the host, since the name reads as cut for one"))
    return found


def pages_of(text: str, number: str) -> list[Page]:
    found: list[Page] = []
    for one in _PAGE.finditer(text):
        host, slug, at = str(one["host"]), str(one["slug"]), str(one["number"])
        page = Page(host.lower(), slug, at)
        if page.number == number and page not in found:
            found.append(page)
    return found


def read(page: Page, seconds: int, key: str | None,
         run: HostRun | None = None) -> tuple[list[Naming], str]:
    runner = run if run is not None else host_reads._run_host  # noqa: SLF001
    elsewhere = [] if page.host == GITHUB else ["--hostname", page.host]
    try:
        code, out = runner(["api", *elsewhere, f"repos/{page.slug}/pulls/{page.number}"], seconds)
    except subprocess.TimeoutExpired:
        return [], f"the host did not answer within {seconds} s"
    if code != 0:
        return [], "the host did not answer for it"
    try:
        loaded: object = json.loads(out)
        answered = as_value(loaded)
    except ValueError:
        return [], "the host's answer did not parse"
    held = answered if isinstance(answered, dict) else {}
    head = held.get("head")
    branch = head.get("ref") if isinstance(head, dict) else None
    body = held.get("body", "") or ""
    if not isinstance(branch, str) or not branch or not isinstance(body, str):
        return [], "the host's answer names no branch or carries no readable body"
    return named_in(page.slug, body, branch, key), ""


def contradiction(identifier: str, named: list[Naming], subject: str) -> str:
    shown = _shown(identifier)
    said = "; ".join(one.said for one in named)
    repairs: list[str] = []
    for one in named:
        if one.otherwise not in repairs:
            repairs.append(one.otherwise)
    return (f"{subject} says that no issue is behind {shown}, and the change names one: {said}. "
            f'Name that issue in the place of the words, titled -- `PR {shown} "Its title", for '
            f'{_shown(named[0].item)} "<its title>"`. Where none is behind it, '
            f"{', and '.join(repairs)} first ({CITATION}).")


def unread(identifier: str, why: str) -> str:
    return (f"Whether an issue is behind {_shown(identifier)} went unread: {why}. The question says "
            "that none is, and nothing compared that with the change. Read its body and its branch "
            f"before acting on the answer ({CITATION}).")
