from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import config  # noqa: E402

FAILS = "echo executed 3; echo the sign-in page answers 500; exit 1"
SHOWN = "the service's own log shows the deployed change raising while it starts"
UNTOLD = "the log is empty and the host answers nothing"


def begin_with_failed_smoke(made: planted.World) -> tuple[list[str], config.Block]:
    made.open()
    _, listed = made.do("items")
    _, smoked = made.do("smoke")
    numbers = [config.as_text(item.get("item")) for item in config.as_blocks(listed.get("items"))]
    return numbers, smoked


def read_all_as_passing(made: planted.World, numbers: list[str]) -> None:
    for number in numbers:
        made.read(number, {planted.LOADS: planted.PASS, planted.SAVES: planted.PASS})


def take_down(made: planted.World, how: str) -> None:
    served = made.root / "served"
    if how == "removed":
        served.unlink()
    else:
        served.write_text("", encoding="utf-8")


def umbrella_entries(made: planted.World) -> list[config.Block]:
    _, answer = made.do("entries")
    return config.as_blocks(answer.get("entries"))


def asks_a_question(status: int, answer: config.Block) -> bool:
    questions = config.as_blocks(config.as_block(answer.get("question")).get("questions"))
    return status == 3 and bool(questions) and all(
        config.as_text(one.get("question")).strip()
        and len(config.as_blocks(one.get("options"))) >= 2
        for one in questions
    )


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    with planted.world() as made:
        made.open()
        closed = made.round(failing=())
        check("a passing smoke test and passing criteria close a clean round",
              closed.get("result") == "clean", closed)

    with planted.world(smoke=FAILS) as made:
        made.open()
        closed = made.round(failing=(), smoke_cause="deploy")
        check("a failed smoke test makes a round with defects though every criterion passes",
              closed.get("result") == "defects", closed)
        check("the failed smoke test is among the round's defects",
              config.as_blocks(closed.get("defects")), closed)
        check("the round counts as one with defects",
              closed.get("rounds_with_defects") == 1, closed)
        entries = umbrella_entries(made)
        check("the failed smoke test is an entry of the umbrella item",
              entries and all(config.as_text(one.get("what_failed")).strip() for one in entries),
              entries)
        made.fix(deploy=False)
        _, state = made.do("state")
        check("the run has an umbrella item for the failed smoke test",
              planted.UMBRELLA in made.created and state.get("umbrella") == planted.UMBRELLA,
              (made.created, state))
        check("the round is written onto the umbrella item",
              made.bodies(planted.UMBRELLA).strip(), "no comment on the umbrella item")

    failing = ((planted_item := "1", planted.LOADS),)
    with planted.world() as made:
        made.open()
        alone = config.as_blocks(made.round(failing=failing).get("defects"))
        entries_alone = umbrella_entries(made)
    with planted.world(smoke=FAILS) as made:
        made.open()
        both = config.as_blocks(made.round(failing=failing, smoke_cause="deploy").get("defects"))
        entries_both = umbrella_entries(made)
    check(f"a failed smoke test is a defect beside the one of item {planted_item}",
          len(both) > len(alone) > 0, (alone, both))
    check("the umbrella item has an entry for it beside the item's own",
          len(entries_both) > len(entries_alone) > 0, (entries_alone, entries_both))

    with planted.world(smoke=FAILS) as made:
        numbers, smoked = begin_with_failed_smoke(made)
        check("the failed smoke test is reported as failed",
              config.as_block(smoked.get("smoke")).get("result") == "failed", smoked)
        read_all_as_passing(made, numbers)
        _, closed = made.do("close-round")
        check("a round whose failed smoke test has no cause stated is not clean",
              numbers and closed.get("result") != "clean", (numbers, closed))

    with planted.world(smoke=FAILS) as made:
        numbers, _ = begin_with_failed_smoke(made)
        status, answer = made.do("cause", "--is", "unknown", "--shown", UNTOLD)
        check("a failed smoke test whose cause cannot be told is asked of the person",
              asks_a_question(status, answer), (status, answer))
        read_all_as_passing(made, numbers)
        _, closed = made.do("close-round")
        check("a round whose failed smoke test has an unknown cause is not clean",
              numbers and closed.get("result") != "clean", (numbers, closed))

    for how in ("removed", "emptied"):
        with planted.world() as made:
            made.open()
            take_down(made, how)
            _, listed = made.do("items")
            check(f"a target that does not come up is reported as down ({how})",
                  listed.get("down"), listed)
            made.do("cause", "--is", "deploy", "--shown", SHOWN)
            _, closed = made.do("close-round")
            check(f"a change that crashes on start is a defect, not the environment ({how})",
                  closed.get("result") == "defects"
                  and config.as_blocks(closed.get("defects")), closed)
            entries = umbrella_entries(made)
            check(f"the crash on start is an entry of the umbrella item ({how})",
                  entries and all(config.as_text(one.get("what_failed")).strip()
                                  for one in entries), entries)

        with planted.world() as made:
            made.open()
            take_down(made, how)
            made.do("items")
            status, answer = made.do("cause", "--is", "unknown", "--shown", UNTOLD)
            check(f"a target down for a cause that cannot be told is asked of the person ({how})",
                  asks_a_question(status, answer), (status, answer))
            _, closed = made.do("close-round")
            check(f"a round on a target down for an unknown cause is not clean ({how})",
                  closed.get("result") != "clean", closed)

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
