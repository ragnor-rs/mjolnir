from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import config  # noqa: E402

LISTED = ("1", "2", "3")
PASSING = {planted.LOADS: planted.PASS, planted.SAVES: planted.PASS}
FAILING_SMOKE = "echo executed 1; exit 1"
MOVING_SMOKE = "cat next > served && echo executed 3"


def round_by_hand(
    made: planted.World, numbers: tuple[str, ...], served_from: dict[str, str]
) -> tuple[int, config.Block, config.Block]:
    status, began = made.do("items")
    for number_or_step in ("smoke", *numbers):
        if number_or_step in served_from:
            made.serve(served_from[number_or_step])
        if number_or_step == "smoke":
            made.do("smoke")
        else:
            made.read(number_or_step, PASSING)
    if "close-round" in served_from:
        made.serve(served_from["close-round"])
    _, closed = made.do("close-round")
    return status, began, closed


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    def check_goes_on(label: str, made: planted.World, numbers: tuple[str, ...]) -> None:
        serving = made.served
        status, began, closed = round_by_hand(made, numbers, {})
        check(
            f"{label}: the run goes on with a round on the commit served now",
            status == 0 and began.get("commit") == serving,
            (status, serving, began),
        )
        check(
            f"{label}: a whole round on one commit then ends the run",
            closed.get("result") == "clean",
            closed,
        )

    with planted.world() as made:
        made.open()
        first = made.round([("1", planted.LOADS)])
        check("the first check finds the defect", first.get("result") == "defects", first)
        named = [config.as_text(found.get("item")) for found in config.as_blocks(
            first.get("defects")) if found.get("item") is not None]
        check("the defect is named on its item", named == ["1"], first)
        made.fix(tried="the first fix")
        second = made.round([("1", planted.LOADS)])
        check(
            "the second check finds the defect the first fix left",
            second.get("result") == "defects",
            second,
        )
        made.fix(tried="the second fix")
        third = made.round()
        check("the third check finds none", third.get("result") == "clean", third)
        check(
            "two of the three checks found defects",
            third.get("rounds_with_defects") == 2,
            third,
        )
        status, further = made.do("items")
        check("no fourth check follows the clean one", status == 1, (status, further))

    with planted.world() as made:
        made.open()
        made.round([("1", planted.LOADS)])
        made.fix()
        other = made.round([("2", planted.SAVES)])
        check(
            "another defect in the second check keeps the run going",
            other.get("result") == "defects",
            other,
        )
        made.fix(tried="the fix of the other defect")
        last = made.round()
        check("the run ends once that one is gone too", last.get("result") == "clean", last)

    with planted.world() as made:
        made.open()
        made.do("items")
        made.do("smoke")
        for number in LISTED:
            made.read(number, PASSING)
        made.do(
            "defect", "--what", "the menu is empty", "--seen", "no entry shown", "--by", "person"
        )
        _, closed = made.do("close-round")
        check(
            "a defect the person names keeps the run going",
            closed.get("result") == "defects",
            closed,
        )
        made.fix()
        after = made.round()
        check("the run ends once it is fixed", after.get("result") == "clean", after)

    with planted.world(smoke=FAILING_SMOKE) as made:
        made.open()
        failed = made.round(smoke_cause="deploy")
        check(
            "a smoke test failing by the deploy keeps the run going",
            failed.get("result") == "defects",
            failed,
        )

    with planted.world() as made:
        serving = made.served
        made.open()
        clean = made.round()
        check("a first round with no defect is clean", clean.get("result") == "clean", clean)
        check("it counts no round with defects", clean.get("rounds_with_defects") == 0, clean)
        check("it names no umbrella item", clean.get("umbrella") is None, clean)
        check("it creates no item", not made.created, made.created)
        check("it deploys nothing", made.deploys == 0, made.deploys)
        check("the target serves what it served", made.served == serving, made.served)
        for command in ("items", "tell", "redeploy"):
            status, refused = made.do(command)
            check(f"{command} is refused after it", status == 1, (status, refused))
        check(
            "the refused commands create and deploy nothing",
            not made.created and made.deploys == 0,
            (made.created, made.deploys),
        )

    def moved_cases(before: str, after: str) -> dict[str, dict[str, str]]:
        return {
            "moved before the smoke test": {"smoke": after},
            "moved between the smoke test and the readings": {"1": after},
            "moved after the first reading": {"2": after},
            "moved after the second reading": {"3": after},
            "moved after the last reading": {"close-round": after},
            "moved for the smoke test alone": {"smoke": after, "1": before},
            "moved for one reading alone": {"2": after, "3": before},
        }

    for label in moved_cases("", ""):
        with planted.world() as made:
            made.open()
            before = made.served
            served_from = moved_cases(before, made.commit())[label]
            _, _, closed = round_by_hand(made, LISTED, served_from)
            check(f"{label}: the round is not clean", closed.get("result") != "clean", closed)
            check_goes_on(label, made, LISTED)

    with planted.world() as made:
        made.open()
        elsewhere = made.commit()
        made.do("items")
        made.do("smoke")
        made.read("1", PASSING)
        made.read("2", PASSING, commit=elsewhere)
        made.read("3", PASSING)
        _, closed = made.do("close-round")
        label = "one reading taken on another commit"
        check(f"{label}: the round is not clean", closed.get("result") != "clean", closed)
        check_goes_on(label, made, LISTED)

    with planted.world() as made:
        made.open()
        made.round([("1", planted.LOADS)])
        made.fix()
        numbers = (*LISTED, planted.UMBRELLA)
        _, _, closed = round_by_hand(made, numbers, {"2": made.commit()})
        label = "moved in the round after a fix"
        check(f"{label}: the round is not clean", closed.get("result") != "clean", closed)
        check_goes_on(label, made, numbers)

    with planted.world(smoke=MOVING_SMOKE) as made:
        made.open()
        (made.root / "next").write_text(made.commit(), encoding="utf-8")
        _, _, closed = round_by_hand(made, LISTED, {})
        label = "moved by the smoke test"
        check(f"{label}: the round is not clean", closed.get("result") != "clean", closed)
        check_goes_on(label, made, LISTED)

    with planted.world(smoke=MOVING_SMOKE) as made:
        made.open()
        before = made.served
        (made.root / "next").write_text(made.commit(), encoding="utf-8")
        _, _, closed = round_by_hand(made, LISTED, {"1": before})
        check(
            "moved by the smoke test and back after it: the round is not clean",
            closed.get("result") != "clean",
            closed,
        )

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
