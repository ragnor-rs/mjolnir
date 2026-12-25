#!/usr/bin/env python3
"""Read a code host's refusal for a rate limit, and the wait it names.

The surface states what a throttled answer reads as and where its wait lives --
see `schema.md § 29 -> The run operations, and what each absence does` and
`schema.md § 7 -> Which direction a guard fails in`. This module is the one
recognizer every GitHub transport and the merge guard read it through:

    reading     whether a failed call's printed text is a rate-limit refusal,
                and the wait the answer itself names
    Backoff     the wait for a repeat refusal of one operation that names none
    refusal     the one sentence a reason names the limit, the wait and the
                re-run in
    body_of     a body with the header blocks `gh api --include` printed taken
                out of it

⛔ **A leaf, importing nothing of this toolkit's.** The merge guard imports
neither the port nor the run package, and every GitHub transport does, so the
one place all of them can read a throttle from is a module that stands on
neither.

⛔ **The wait is the answer's own, in GitHub's order**: `retry-after` where the
answer carries it; else, where `x-ratelimit-remaining` is `0`, the seconds until
`x-ratelimit-reset`; else 60 s, GitHub's own floor for a secondary limit. A free
`/rate_limit` reading is not consulted: measured on this repository, it showed
thousands of requests remaining while the failing answer's own headers said `0`.

⚠️ **Nothing here waits.** Which caller may wait is the surface's to say -- the
run operation `settle` may, inside its own bound, and a hook never does (ruling
56 in `docs/divergences-and-rulings.md`) -- so this answers how long and leaves
the waiting to the one caller allowed it.

⚠️ **The headers exist only where the call printed them.** `gh api` prints them
with `--include`; `gh pr view`, `gh pr list`, `gh pr comment` and the other
subcommands print none, so their refusal is read off the text alone and its wait
is the floor.

Usage:
    throttle.py --self-test
"""

from __future__ import annotations

import math
import re
import sys
import time
from typing import NamedTuple

# GitHub's floor for a refusal whose answer names no wait: at least a minute.
DEFAULT_WAIT = 60

# The words a rate-limit refusal is printed in. ⚠️ The primary limit's message,
# the secondary limit's, the query interface's error type, and the older name
# the secondary limit was reported under -- each read case-insensitively, since
# the client and the host have each capitalised them differently.
NAMED = re.compile(r"rate limit|RATE_LIMITED|abuse detection", re.IGNORECASE)

# A refusal status: `(HTTP 403)` as the client prints it on standard error, or a
# status line as `--include` prints it on standard output. ⛔ 429 is a throttle
# on its own; 403 is one only beside a limit's words or headers, since a 403 is
# also a credential the host does not accept.
REFUSED = re.compile(r"HTTP (?P<a>403|429)\b|^HTTP/[0-9.]+ (?P<b>403|429)\b", re.MULTILINE)

# The three headers the wait is read from, one per line as `--include` prints
# them. Case-insensitive: the client prints them canonicalised.
HEADER = re.compile(
    r"^(?P<name>retry-after|x-ratelimit-remaining|x-ratelimit-reset):[ \t]*(?P<value>[^\r\n]*?)"
    r"[ \t]*\r?$",
    re.IGNORECASE | re.MULTILINE,
)

# One header block as `gh api --include` prints it: the status line, the header
# lines, and the empty line ending them. ⚠️ With `--paginate` the client prints
# one per page, so every block is taken out and not only the first -- and a page's
# body ends with no newline, so a block opens at a line's start or straight after
# the bracket closing the page before it. A body line never opens with `HTTP/`: a
# JSON document's lines open with a bracket, a quote or a space, and a diff's with
# a marker or a space.
HEAD_BLOCK = re.compile(
    r"(?:^|(?<=[\]}]))HTTP/[0-9.]+ [0-9]{3}[^\n]*\n(?:[^\r\n][^\n]*\n)*\r?\n", re.MULTILINE
)

# How much of the host's own line a reason quotes.
SAID = 200


class Throttle(NamedTuple):
    """A refusal for a rate limit: the wait, which header named it, and the host's line.

    `source` is `retry-after`, `x-ratelimit-reset`, or empty where the answer
    named no wait and the floor stands in.
    """

    wait: int
    source: str
    said: str


def _headers(text: str) -> dict[str, str]:
    """The last value of each of the three headers, by lower-cased name.

    ⚠️ The last, since a paginated read prints a block per page and the page
    that was refused is the one printed last.
    """
    found: dict[str, str] = {}
    for match in HEADER.finditer(text):
        name: str = match.group("name")
        value: str = match.group("value")
        found[name.lower()] = value.strip()
    return found


def _whole(value: str | None) -> int | None:
    """A header's value as whole seconds, or None where it is not one."""
    if value is None or not value.isdigit():
        return None
    return int(value)


def _own_lines(text: str) -> list[str]:
    """The lines that can be the client's or the host's own about the answer, stripped.

    ⛔ A JSON document's line -- opening with a bracket, a brace or a quote -- is a
    body's, whose words are other people's: a comment naming a rate limit is no
    refusal. Callers hand `reading` no body at all (`refused_text`); this holds
    where one is handed anyway.
    """
    lines = [line.strip() for line in text.splitlines()]
    return [line for line in lines if line and not line.startswith(("[", "{", '"'))]


def _said(text: str) -> str:
    """The host's own line about the refusal: the one naming the limit, else the status."""
    lines = _own_lines(text)
    chosen = next((line for line in lines if NAMED.search(line)), None)
    if chosen is None:
        chosen = next((line for line in lines if REFUSED.search(line)), "")
    return chosen[:SAID]


def reading(text: str, now: float | None = None) -> Throttle | None:
    """The throttle a failed call's printed text states, or None where it states none.

    `text` is everything the call printed -- standard output, which holds the
    headers where `--include` was passed, and standard error, which holds the
    client's own line. ⛔ Read only for a call that failed: a call that answered
    is no refusal whatever its headers say about the budget left.
    """
    statuses = [match.group("a") or match.group("b") for match in REFUSED.finditer(text)]
    headers = _headers(text)
    refused = bool(statuses)
    named = any(NAMED.search(line) for line in _own_lines(text))
    spent = headers.get("x-ratelimit-remaining") == "0"
    if not (named or "429" in statuses or (refused and (spent or "retry-after" in headers))):
        return None
    retry = _whole(headers.get("retry-after"))
    if retry is not None:
        return Throttle(max(retry, 1), "retry-after", _said(text))
    reset = _whole(headers.get("x-ratelimit-reset"))
    if spent and reset is not None:
        at = time.time() if now is None else now
        return Throttle(max(math.ceil(reset - at), 1), "x-ratelimit-reset", _said(text))
    return Throttle(DEFAULT_WAIT, "", _said(text))


class Backoff:
    """The wait for each refusal of one operation, doubled where a repeat names none.

    ⛔ GitHub's own rule for a refusal whose answer states no wait: at least a
    minute, and longer on every repeat. A wait the answer states is taken as
    stated. ⚠️ Held per operation and per caller, so one operation's repeats do
    not lengthen another's wait; `clear` starts an operation over once it has
    answered.
    """

    def __init__(self) -> None:
        self._last: dict[str, int] = {}

    def wait(self, operation: str, throttle: Throttle) -> int:
        last = self._last.get(operation)
        wait = throttle.wait if throttle.source or last is None else max(last * 2, DEFAULT_WAIT)
        self._last[operation] = wait
        return wait

    def clear(self, operation: str) -> None:
        self._last.pop(operation, None)


def stated(throttle: Throttle, wait: int | None = None) -> str:
    """The wait, with where it was read: the answer's header, or the floor."""
    seconds = throttle.wait if wait is None else wait
    if throttle.source:
        return f"{seconds} s, by the answer's own `{throttle.source}`"
    return f"{seconds} s, the answer naming no wait"


def refusal(what: str, throttle: Throttle, again: str) -> str:
    """One sentence naming the rate limit, the host's line, the wait and what comes next."""
    said = f" (“{throttle.said}”)" if throttle.said else ""
    return (
        f"the host refused the read of {what} for a rate limit{said}, which is a throttle and "
        f"not the host failing to answer; the wait is {stated(throttle)}. {again} once that "
        "wait has passed"
    )


def refused_text(stdout: str, stderr: str) -> str:
    """What a failed call printed that is the host's own: the header blocks and standard error.

    ⛔ **Never a body.** A body carries other people's words -- a comment, a run's
    log, a diff -- and one naming a rate limit is no refusal; read whole, a
    paginated read failing on its second page for a bad gateway would read as a
    throttle with an invented wait, and a run's printed log naming the limit as
    a refused read. So `reading` is handed only what the client printed about
    the answer: the header blocks `--include` put on standard output, and
    standard error, where the client prints the host's own line.
    """
    blocks: list[str] = []
    for match in HEAD_BLOCK.finditer(stdout):
        block: str = match.group(0)
        blocks.append(block)
    heads = "".join(blocks)
    return f"{heads}\n{stderr}"


def noted(unread: str, throttle: Throttle) -> str:
    """An unread reading's reason with the refusal for a rate limit and its wait named after it."""
    said = f" (“{throttle.said}”)" if throttle.said else ""
    return (f"{unread}: the host refused the read for a rate limit{said}, and the wait is "
            f"{stated(throttle)}")


def body_of(printed: str) -> str:
    """What `gh api --include` printed, with every header block taken out."""
    return HEAD_BLOCK.sub("", printed)


# --- the self-test ----------------------------------------------------------


def self_test() -> int:
    out: list[str] = []
    failures: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        out.append(f"  {'ok  ' if ok else 'FAIL'}  {name}"
                   + (f" — {detail}" if detail and not ok else ""))
        if not ok:
            failures.append(name)

    primary = "gh: API rate limit exceeded for user ID 1. (HTTP 403)"
    secondary = "gh: You have exceeded a secondary rate limit. (HTTP 429)"
    out.append("A refusal for a rate limit is told apart from every other failure:")
    for label, text in (("the primary limit's line", primary),
                        ("the secondary limit's line", secondary)):
        found = reading(text)
        check(f"{label}: a throttle", found is not None, repr(found))
        check(f"{label}: and the host's own line is kept",
              found is not None and found.said == text, repr(found))
    check("a 429 naming no limit is a throttle", reading("gh: Too Many Requests (HTTP 429)")
          is not None)
    check("the query interface's error type, handed over as its line, is a throttle",
          reading("RATE_LIMITED API rate limit exceeded") is not None)
    page = 'HTTP/2.0 200 OK\r\n\r\n[{"body":"we hit the rate limit"}]'
    failed = "gh: HTTP 502 (Bad Gateway)"
    check("a body's words naming a limit, beside a failure that is not one, are no throttle",
          reading(f"{page}\n{failed}") is None, repr(reading(f"{page}\n{failed}")))
    check("and the body is never handed over: only the header blocks and standard error",
          refused_text(page, failed) == f"HTTP/2.0 200 OK\r\n\r\n\n{failed}",
          repr(refused_text(page, failed)))
    for label, text in (
        ("a credential refused", "gh: Resource not accessible by integration (HTTP 403)"),
        ("a change not found", "gh: Not Found (HTTP 404)"),
        ("a failed run's watch", "X a-workflow failed"),
        ("nothing printed", ""),
    ):
        check(f"{label}: no throttle", reading(text) is None, repr(reading(text)))
    spent_only = "HTTP/2.0 403 Forbidden\r\nX-Ratelimit-Remaining: 0\r\n\r\n{}\n"
    check("a 403 whose headers say nothing remains is a throttle",
          reading(spent_only) is not None)
    check("and headers saying budget remains on a 403 are not",
          reading("HTTP/2.0 403 Forbidden\r\nX-Ratelimit-Remaining: 12\r\n\r\n{}\n") is None)

    out.append("")
    out.append("The wait named is the answer's own, in GitHub's order:")
    now = 1_000_000.0
    after = reading(f"HTTP/2.0 403 Forbidden\r\nRetry-After: 37\r\n"
                    f"X-Ratelimit-Remaining: 0\r\nX-Ratelimit-Reset: {int(now) + 500}\r\n"
                    f"\r\n{{}}\n{secondary}", now=now)
    check("`retry-after: 37` names 37 s, ahead of a reset beside it",
          after is not None and after.wait == 37 and after.source == "retry-after", repr(after))
    reset = reading(f"HTTP/2.0 403 Forbidden\r\nX-Ratelimit-Remaining: 0\r\n"
                    f"X-Ratelimit-Reset: {int(now) + 120}\r\n\r\n{{}}\n{primary}", now=now)
    check("`x-ratelimit-remaining: 0` with a reset 120 s ahead names 120 s",
          reset is not None and reset.wait == 120 and reset.source == "x-ratelimit-reset",
          repr(reset))
    kept = reading(f"HTTP/2.0 403 Forbidden\r\nX-Ratelimit-Remaining: 3\r\n"
                   f"X-Ratelimit-Reset: {int(now) + 120}\r\n\r\n{{}}\n{secondary}", now=now)
    check("a reset where budget remains is not the wait", kept is not None and kept.wait == 60,
          repr(kept))
    neither = reading(primary, now=now)
    check("neither header names 60 s", neither is not None and neither.wait == 60
          and not neither.source, repr(neither))
    if neither is not None:
        backoff = Backoff()
        waits = [backoff.wait("a-read", neither) for _ in range(3)]
        check("a repeat to the same operation with neither header doubles the last wait",
              waits == [60, 120, 240], repr(waits))
        check("and another operation's first refusal starts at the floor",
              backoff.wait("another-read", neither) == 60)
        backoff.clear("a-read")
        check("and an operation that answered starts over", backoff.wait("a-read", neither) == 60)
        if after is not None:
            check("a stated wait is taken as stated on a repeat",
                  backoff.wait("another-read", after) == 37)
        sentence = refusal("the change's comments", neither, "Re-run the merge")
        check("the reason names the rate limit, the wait and the re-run",
              "rate limit" in sentence and "60 s" in sentence and "Re-run" in sentence
              and "did not answer" not in sentence, sentence)

    out.append("")
    out.append("The headers `--include` prints are taken out of the body, on every page:")
    page = '[{"body":"a"}]'
    printed = (f"HTTP/2.0 200 OK\r\nX-Ratelimit-Remaining: 9\r\n\r\n{page}"
               f"HTTP/2.0 200 OK\r\nX-Ratelimit-Remaining: 8\r\n\r\n{page}\n")
    check("two pages' blocks both come out", body_of(printed) == f"{page}{page}\n",
          repr(body_of(printed)))
    check("a body with no block is left as printed, line endings and all",
          body_of("a\r\nb\n") == "a\r\nb\n")

    print("\n".join(out))
    if failures:
        print(f"\n{len(failures)} assertion(s) did not hold.")
        return 1
    print(f"\nAll {sum(1 for line in out if line.startswith('  ok'))} assertions held.")
    return 0


def main(argv: list[str]) -> int:
    if argv == ["--self-test"]:
        return self_test()
    print(__doc__.strip().splitlines()[-1], file=sys.stderr)
    return 2


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
