from __future__ import annotations

import contextlib
from typing import Callable, Iterator

_depth = 0
_due: list[Callable[[], None]] = []


def arrives(ends: Callable[[], None]) -> None:
    if _depth:
        _due.append(ends)
    else:
        ends()


@contextlib.contextmanager
def undisturbed() -> Iterator[None]:
    global _depth  # noqa: PLW0603
    _depth += 1
    try:
        yield
    finally:
        _depth -= 1
        while not _depth and _due:
            _due.pop(0)()
