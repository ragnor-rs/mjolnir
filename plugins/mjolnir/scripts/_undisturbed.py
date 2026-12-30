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


def _back_to(depth: int) -> None:
    global _depth  # noqa: PLW0603
    _depth = depth
    while not _depth and _due:
        _due.pop(0)()


class Hold:
    def __init__(self, outside: int) -> None:
        self.outside = outside

    @contextlib.contextmanager
    def let_go(self) -> Iterator[None]:
        global _depth  # noqa: PLW0603
        try:
            _back_to(self.outside)
            yield
        finally:
            _depth = self.outside + 1


@contextlib.contextmanager
def undisturbed() -> Iterator[Hold]:
    global _depth  # noqa: PLW0603
    outside = _depth
    _depth = outside + 1
    try:
        yield Hold(outside)
    finally:
        _back_to(outside)
