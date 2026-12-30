from __future__ import annotations

import re
import sys
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import config  # noqa: E402

SECOND = "2"
SUPPLIER = "the data protection officer"


def passes(made: planted.World) -> None:
    made.read(SECOND, {planted.LOADS: planted.PASS, planted.SAVES: planted.PASS})


def states_no_criteria(made: planted.World) -> None:
    made.do("reading", "--item", SECOND, "--no-criteria")


def nobody_can_answer(made: planted.World) -> None:
    unanswered = {planted.LOADS: SUPPLIER, planted.SAVES: SUPPLIER}
    made.read(SECOND, unanswered, bucket="no_referent")


def later_target_answers(made: planted.World) -> None:
    held = {planted.LOADS: planted.OTHER, planted.SAVES: planted.OTHER}
    made.read(SECOND, held, bucket="later_target")


def close_round(
    made: planted.World, read_second: Callable[[planted.World], None], first_loads: str
) -> config.Block:
    listed = made.do("items")[1]
    made.do("smoke")
    for block in config.as_blocks(listed.get("items")):
        item = config.as_text(block.get("item"))
        if item == SECOND:
            read_second(made)
        else:
            loads = first_loads if item == "1" else planted.PASS
            made.read(item, {planted.LOADS: loads, planted.SAVES: planted.PASS})
    return made.do("close-round")[1]


def mentions(text: str, mark: str) -> int:
    return sum(1 for _ in re.finditer(rf"(?<!\w){re.escape(mark)}(?!\w)", text))


def unnamed(closed: config.Block, field: str, marks: tuple[str, ...]) -> list[str]:
    text = "\n".join(config.as_texts(closed.get(field)))
    return [mark for mark in marks if not mentions(text, mark)]


def beside_a_defect(
    read_second: Callable[[planted.World], None],
) -> tuple[config.Block, list[config.Block], str]:
    with planted.world() as made:
        made.open()
        closed = close_round(made, read_second, planted.FAIL)
        entries = config.as_blocks(made.do("entries")[1].get("entries"))
        made.fix(deploy=False)
        umbrella = f"{made.items[planted.UMBRELLA]}\n{made.bodies(planted.UMBRELLA)}"
        return closed, entries, umbrella


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    with planted.world() as made:
        made.open()
        closed = close_round(made, passes, planted.PASS)
        check("a round where every item passes is clean", closed.get("result") == "clean", closed)

    _, usual_entries, usual_umbrella = beside_a_defect(passes)
    check("one defect gives one umbrella entry", len(usual_entries) == 1, usual_entries)

    criteria = (SECOND, planted.LOADS, planted.SAVES)
    cases = (
        ("an item without criteria", states_no_criteria, "not_read", (SECOND,), "incomplete"),
        ("a criterion nobody can answer", nobody_can_answer, "not_read", criteria, "incomplete"),
        (
            "a criterion for a later target",
            later_target_answers,
            "held_for_a_later_target",
            criteria,
            "clean",
        ),
    )
    for label, read_second, field, marks, result in cases:
        with planted.world() as made:
            made.open()
            closed = close_round(made, read_second, planted.PASS)
            missing = unnamed(closed, field, marks)
            check(f"{label} is named", not missing, f"{missing} not in {closed}")
            check(f"{label} closes the round {result}", closed.get("result") == result, closed)
            check(f"{label} is no defect", closed.get("defects") == [], closed)

        closed, entries, umbrella = beside_a_defect(read_second)
        missing = unnamed(closed, field, marks)
        check(f"{label} is named beside a defect", not missing, f"{missing} not in {closed}")
        defective = [
            config.as_text(defect.get("item"))
            for defect in config.as_blocks(closed.get("defects"))
        ]
        check(f"{label} adds nothing to the defects", defective == ["1"], defective)
        check(f"{label} gives no umbrella entry", len(entries) == 1, entries)
        added = [
            mark
            for mark in (SECOND, planted.LOADS, planted.SAVES, SUPPLIER)
            if mentions(umbrella, mark) > mentions(usual_umbrella, mark)
        ]
        check(f"{label} is not in the umbrella item", not added, f"{added} in {umbrella}")

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
