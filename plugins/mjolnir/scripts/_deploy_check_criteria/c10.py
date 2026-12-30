from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import _deploy_checks  # noqa: E402
import config  # noqa: E402
import holder  # noqa: E402

ASKS_THE_PERSON = 3
LASTING = ("1", planted.LOADS)
REMOVED_BY_THE_FIRST_FIX = ("2", planted.SAVES)
NEW_SESSION: dict[str, str | None] = {
    "MJOLNIR_PLANTED": None,
    holder.SESSION_ENV: "7b0c2f0e-3a51-4c7e-9d0e-5f1d6a2b8c44",
}


def attempt(number: int) -> str:
    return f"attempt {number} rebuilt the loader"


def words(value: object) -> str:
    if isinstance(value, dict):
        return " ".join(words(each) for each in value.values())
    if isinstance(value, list):
        return " ".join(words(each) for each in value)
    return str(value)


def round_and_fix(made: planted.World, number: int) -> tuple[object, int]:
    failing: tuple[tuple[str, str], ...] = (LASTING,)
    if number == 1:
        failing = (LASTING, REMOVED_BY_THE_FIRST_FIX)
    closed = made.round(failing=failing)
    status, _ = made.do("limit")
    made.fix(tried=attempt(number))
    return closed.get("rounds_with_defects"), status


def last_round(made: planted.World) -> tuple[object, int, config.Block]:
    closed = made.round(failing=(LASTING,))
    made.do("tell")
    status, answer = made.do("limit")
    return closed.get("rounds_with_defects"), status, answer


def asks_a_question(answer: config.Block) -> bool:
    asked = config.as_blocks(config.as_block(answer.get("question")).get("questions"))
    return bool(asked) and all(
        config.as_text(each.get("question")).strip()
        and len(config.as_blocks(each.get("options"))) > 1
        for each in asked
    )


def drop_local_records(made: planted.World) -> None:
    root = str(made.root)
    for kept in list(_deploy_checks.runs(root)):
        Path(_deploy_checks.path_of(root, config.as_text(kept.get("run")))).unlink()


def open_again(made: planted.World) -> config.Block:
    _, answer = made.do("open", "--target", planted.TARGET, "--umbrella", planted.UMBRELLA)
    made.run = config.as_text(answer.get("run"))
    return answer


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    def check_question(label: str, answer: config.Block, fixes: int) -> None:
        left = words(answer.get("left"))
        tried = words(answer.get("tried"))
        check(f"{label}: the person is given a question with options",
              asks_a_question(answer), answer.get("question"))
        check(f"{label}: the defect no fix removed is named as left",
              planted.LOADS in left, left)
        check(f"{label}: the defect a fix removed is not named as left",
              planted.SAVES not in left, left)
        for number in range(1, fixes + 1):
            check(f"{label}: what round {number} tried is named",
                  attempt(number) in tried, tried)

    for stated in (2, 3):
        label = f"a limit of {stated}"
        with planted.world(verify={"rounds": stated}) as made:
            made.open()
            for number in range(1, stated):
                count, status = round_and_fix(made, number)
                check(f"{label}: round {number} is counted", count == number, count)
                check(f"{label}: the run does not stop after round {number}",
                      status != ASKS_THE_PERSON, status)
            count, status, answer = last_round(made)
            check(f"{label}: round {stated} is counted", count == stated, count)
            check(f"{label}: the run stops after round {stated}",
                  status == ASKS_THE_PERSON, (status, answer))
            check_question(label, answer, stated - 1)

            with planted.environment(**NEW_SESSION):
                drop_local_records(made)
                opened = open_again(made)
                check(f"{label}: a new session after the stop reads the same count",
                      opened.get("rounds_with_defects") == stated, opened)
                status, answer = made.do("limit")
                check(f"{label}: a new session after the stop is stopped as well",
                      status == ASKS_THE_PERSON, (status, answer))

    with planted.world() as made:
        allowed = made.open().get("rounds_allowed")
        bounded = isinstance(allowed, int) and allowed > 0
        check("no limit stated: a default limit holds", bounded, allowed)
        if isinstance(allowed, int) and allowed > 0:
            for number in range(1, allowed):
                _, status = round_and_fix(made, number)
                check(f"no limit stated: the run does not stop after round {number}",
                      status != ASKS_THE_PERSON, status)
            _, status, answer = last_round(made)
            check("no limit stated: the run stops at the default",
                  status == ASKS_THE_PERSON, (status, answer))

    for another_clone in (False, True):
        label = "a new session in " + ("another clone" if another_clone else "the same clone")
        with planted.world(verify={"rounds": 3}) as made:
            made.open()
            round_and_fix(made, 1)
            round_and_fix(made, 2)
            with planted.environment(**NEW_SESSION):
                if another_clone:
                    drop_local_records(made)
                opened = open_again(made)
                check(f"{label}: it reads the same count",
                      opened.get("rounds_with_defects") == 2, opened)
                count, status, answer = last_round(made)
                check(f"{label}: its round is counted on from there", count == 3, count)
                check(f"{label}: the run stops after the third round in all",
                      status == ASKS_THE_PERSON, (status, answer))
                check_question(label, answer, 2)

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
