from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import config  # noqa: E402

SHOWN = "the planted host refuses every connection"
SMOKE_UNTIL_OUTAGE = "echo 'executed 1'; test ! -e outage"
SMOKE_WITH_TOKEN = "test -n \"$A_TOKEN\" && echo 'executed 1'"
DOWN_BEFORE_ITEMS = "target down before the round"
DOWN_AFTER_READINGS = "target down during the round"
DOWN_BEHIND_SMOKE = "outage seen by the smoke test"
OUTAGES = (DOWN_BEFORE_ITEMS, DOWN_AFTER_READINGS, DOWN_BEHIND_SMOKE)


def take_down(made: planted.World) -> None:
    (made.root / "served").write_text("", encoding="utf-8")


def state_environment(made: planted.World) -> None:
    made.do("cause", "--is", "environment", "--shown", SHOWN)


def close(made: planted.World) -> config.Block:
    _, answer = made.do("close-round")
    if not answer.get("result"):
        state_environment(made)
        _, answer = made.do("close-round")
    return answer


def read_with_a_failure(made: planted.World) -> None:
    made.read("1", {planted.LOADS: planted.FAIL, planted.SAVES: planted.PASS})
    passing = ["2", "3"]
    if made.created:
        passing.append(planted.UMBRELLA)
    for item in passing:
        made.read(item, {planted.LOADS: planted.PASS, planted.SAVES: planted.PASS})


def round_in_outage(made: planted.World, outage: str) -> config.Block:
    if outage == DOWN_BEFORE_ITEMS:
        take_down(made)
        made.do("items")
        return close(made)
    if outage == DOWN_BEHIND_SMOKE:
        (made.root / "outage").write_text("", encoding="utf-8")
    made.do("items")
    made.do("smoke")
    if outage == DOWN_BEHIND_SMOKE:
        state_environment(made)
    read_with_a_failure(made)
    if outage == DOWN_AFTER_READINGS:
        take_down(made)
    return close(made)


def umbrella_content(made: planted.World) -> tuple[list[str], str, str]:
    created = [str(number) for number in made.created]
    if not created:
        return created, "", ""
    return created, made.bodies(planted.UMBRELLA), repr(made.items[planted.UMBRELLA])


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    def file_umbrella(made: planted.World, label: str) -> None:
        answer = made.round([("1", planted.LOADS)])
        check(f"{label}: a defect without the failure is counted",
              answer.get("result") == "defects" and answer.get("rounds_with_defects") == 1,
              answer)
        made.fix()
        check(f"{label}: the umbrella item is there before the failure",
              umbrella_content(made)[0] == [planted.UMBRELLA], made.created)

    def check_no_defect(
        made: planted.World,
        label: str,
        answer: config.Block,
        before: tuple[list[str], str, str],
        counted: int,
        named: tuple[str, ...],
    ) -> None:
        result = answer.get("result")
        check(f"{label}: the round closes as neither clean nor defects",
              result and result not in ("clean", "defects"), answer)
        check(f"{label}: no defect is reported", not answer.get("defects"), answer)
        check(f"{label}: no round is counted",
              answer.get("rounds_with_defects") == counted, answer)
        missing = "\n".join(config.as_texts(answer.get("not_read")))
        check(f"{label}: the reply says what is missing",
              any(name in missing for name in named), answer)
        after_close = umbrella_content(made)
        check(f"{label}: closing adds nothing to the umbrella item",
              after_close == before, after_close)
        made.do("tell")
        after_tell = umbrella_content(made)
        check(f"{label}: writing the round out adds nothing to the umbrella item",
              after_tell == before, after_tell)
        _, state = made.do("state")
        check(f"{label}: the run still counts no further round",
              state.get("rounds_with_defects") == counted, state)

    for outage in OUTAGES:
        for with_umbrella in (False, True):
            label = f"{outage}, {'with an' if with_umbrella else 'without an'} umbrella item"
            with planted.world(smoke=SMOKE_UNTIL_OUTAGE) as made:
                made.open()
                if with_umbrella:
                    file_umbrella(made, label)
                before = umbrella_content(made)
                answer = round_in_outage(made, outage)
                check_no_defect(made, label, answer, before, int(with_umbrella),
                                (SHOWN, planted.TARGET))

    with planted.world(smoke=SMOKE_WITH_TOKEN, credentials=["A_TOKEN"]) as made:
        with planted.environment(A_TOKEN="planted"):
            made.open()
            answer = made.round()
            check("credential present: the same round is clean",
                  answer.get("result") == "clean", answer)

    for with_umbrella in (False, True):
        label = f"credential missing, {'with an' if with_umbrella else 'without an'} umbrella item"
        with planted.world(smoke=SMOKE_WITH_TOKEN, credentials=["A_TOKEN"]) as made:
            if with_umbrella:
                with planted.environment(A_TOKEN="planted"):
                    made.open()
                    file_umbrella(made, label)
            with planted.environment(A_TOKEN=None):
                if not with_umbrella:
                    made.open()
                before = umbrella_content(made)
                answer = made.round()
                check_no_defect(made, label, answer, before, int(with_umbrella), ("A_TOKEN",))

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
