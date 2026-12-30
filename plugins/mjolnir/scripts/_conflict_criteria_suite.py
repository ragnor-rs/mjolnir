#!/usr/bin/env python3
from __future__ import annotations

import subprocess
import sys
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
CASES = HERE / "_conflict_criteria"
AT_ONCE = 6
BOUND = 240.0


def _judged(case: Path) -> tuple[bool, str]:
    try:
        done = subprocess.run([sys.executable, str(case), "--self-test"], capture_output=True,
                              text=True, timeout=BOUND, check=False)
    except subprocess.TimeoutExpired:
        return False, f"it did not end within {BOUND:.0f} seconds"
    return done.returncode == 0, done.stdout + done.stderr


def self_test() -> int:
    cases = sorted(CASES.glob("c*.py"))
    with ThreadPoolExecutor(AT_ONCE) as pool:
        judged = list(pool.map(_judged, cases))
    for case, (held, printed) in zip(cases, judged, strict=True):
        print(f"  {'ok  ' if held else 'FAIL'}  {case.stem}")
        if not held:
            print(printed)
    failed = sum(not held for held, _ in judged)
    print(f"{len(cases) - failed} of {len(cases)} criteria held.")
    return 1 if failed or not cases else 0


def main(argv: Sequence[str]) -> int:
    if [*argv] != ["--self-test"]:
        print("usage: --self-test", file=sys.stderr)
        return 2
    return self_test()


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
