from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import config  # noqa: E402

TARGET_MARK = "target-ran"
OTHER_MARK = "other-ran"
TARGET_SMOKE = f"touch {TARGET_MARK}; echo 'executed 1'"


def tests_started(root: Path) -> list[str]:
    return [mark for mark in (TARGET_MARK, OTHER_MARK) if (root / mark).exists()]


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    with planted.world(smoke=TARGET_SMOKE) as made:
        made.open()
        made.do("items")
        before = tests_started(made.root)
        check("no smoke test has started before the first target's is asked for",
              not before, before)
        _, answer = made.do("smoke")
        started = tests_started(made.root)
        check(
            "a run on the first target starts only that target's smoke test",
            started == [TARGET_MARK],
            (started, answer),
        )
        result = config.as_text(config.as_block(answer.get("smoke")).get("result"))
        check("the first target's own smoke test is reported passed", result == "passed", answer)

    with planted.world(smoke=TARGET_SMOKE) as made:
        _, opened = made.do("open", "--target", planted.OTHER)
        made.run = config.as_text(opened.get("run"))
        made.do("items")
        before = tests_started(made.root)
        check("no smoke test has started before the other target's is asked for",
              not before, before)
        _, answer = made.do("smoke")
        started = tests_started(made.root)
        check(
            "a run on the other target starts only that target's smoke test",
            started == [OTHER_MARK],
            (started, answer),
        )

    with planted.world(smoke=None) as made:
        made.open()
        made.do("items")
        _, answer = made.do("smoke")
        started = tests_started(made.root)
        check("a target that states no smoke test gets none", not started, (started, answer))
        result = config.as_text(config.as_block(answer.get("smoke")).get("result"))
        check("a target that states none is reported as not run", result == "not run", answer)

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
