from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import config  # noqa: E402

ACCEPTED = ("Approved", "Done")


def waiting(answer: config.Block) -> list[str]:
    listed = config.as_blocks(answer.get("waits_for_the_person"))
    return sorted(config.as_text(entry.get("item")) for entry in listed)


def moved_to_accepted(made: planted.World) -> list[str]:
    return [f"{item} to {status}" for item, status in made.moves if status in ACCEPTED]


def standing_accepted(made: planted.World, numbers: list[str]) -> list[str]:
    return [number for number in numbers if made.items[number]["status"] in ACCEPTED]


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    with planted.world() as made:
        made.open()
        answer = made.round()
        check("a first round without defects ends clean", answer.get("result") == "clean", answer)
        moved = moved_to_accepted(made)
        check("a clean first round moves no item to accepted", not moved, moved)
        standing = standing_accepted(made, ["1", "2"])
        check("the items it read still stand short of accepted", not standing, standing)
        check("its reply lists the items that wait for the person, and not the accepted one",
              waiting(answer) == ["1", "2"], answer.get("waits_for_the_person"))

    with planted.world() as made:
        made.open()
        answer = made.round([("1", planted.LOADS)])
        check("a round with a failing criterion reports defects",
              answer.get("result") == "defects", answer)
        made.fix()
        check("the run has its umbrella item", planted.UMBRELLA in made.created, made.created)
        answer = made.round()
        check("the round after the fix ends clean", answer.get("result") == "clean", answer)
        moved = moved_to_accepted(made)
        check("a run that fixed a defect moves no item to accepted", not moved, moved)
        standing = standing_accepted(made, ["1", "2", planted.UMBRELLA])
        check("the umbrella item and the items still stand short of accepted",
              not standing, standing)
        check("its reply lists the umbrella item among what waits for the person",
              waiting(answer) == sorted(["1", "2", planted.UMBRELLA]),
              answer.get("waits_for_the_person"))

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
