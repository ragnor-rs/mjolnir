from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import config  # noqa: E402

NONE_STATED = "none stated"
CANNOT_START = "a command that does not exist"
RUNS_NOTHING = "a count of zero"

NOT_RUN: dict[str, str | None] = {
    NONE_STATED: None,
    CANNOT_START: "./no-such-smoke-test-c02",
    RUNS_NOTHING: "echo executed 0",
    "a count of zero and a non-zero exit": "echo executed 0; exit 5",
    "no count printed": "echo finished",
    "nothing printed": "true",
}

NOT_FREE_OF_DEFECTS = ("defects", "incomplete", "moved", "environment")


def smoke_answer(command: str | None) -> config.Block:
    with planted.world(smoke=command) as made:
        made.open()
        made.do("items")
        _, answer = made.do("smoke")
        return answer


def round_answer(command: str | None) -> config.Block:
    with planted.world(smoke=command) as made:
        made.open()
        return made.round()


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    answer = smoke_answer(planted.PASSES)
    passed = config.as_block(answer.get("smoke"))
    check("a smoke test that ran and passed is passed", passed.get("result") == "passed", answer)
    closed = round_answer(planted.PASSES)
    check("the same round with it is clean", closed.get("result") == "clean", closed)

    reasons: dict[str, str] = {}
    for name, command in NOT_RUN.items():
        answer = smoke_answer(command)
        smoke = config.as_block(answer.get("smoke"))
        check(f"{name}: the result is not run", smoke.get("result") == "not run", answer)
        reasons[name] = config.as_text(smoke.get("why")).strip()
        check(f"{name}: the reason is given", reasons[name], answer)
        closed = round_answer(command)
        check(
            f"{name}: the round does not end free of defects",
            closed.get("result") in NOT_FREE_OF_DEFECTS,
            closed,
        )

    told_apart = {reasons[name] for name in (NONE_STATED, CANNOT_START, RUNS_NOTHING)}
    check("the reason tells the three cases apart", len(told_apart) == 3, reasons)

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
