from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import config  # noqa: E402

FIRST = "71"
SECOND = "72"
SERVED = ("1", "2", FIRST, SECOND)
BOTH_FAIL = ((FIRST, planted.LOADS), (SECOND, planted.SAVES))
LOOSE = "the footer covers the last row of the table"
LOOSE_SEEN = "on the reports page, second tab, at a narrow width"
LATER = "the search box loses its text after a reload"
LATER_SEEN = "on the archive page, after pressing reload twice"


def plain(text: str) -> str:
    return " ".join(text.split())


def names(item: str, text: str) -> bool:
    return re.search(rf"(?<!\w){item}(?!\w)", text) is not None


def stated(entry: config.Block, field: str) -> str:
    value = entry.get(field)
    return "" if value is None else plain(str(value))


def umbrella_text(made: planted.World) -> str:
    if planted.UMBRELLA not in made.items:
        return ""
    return plain(f"{made.items[planted.UMBRELLA]} {made.bodies(planted.UMBRELLA)}")


def add_items(made: planted.World) -> None:
    made.item(FIRST)
    made.item(SECOND)
    made.deployed(*SERVED)


def find_defects(
    made: planted.World, failing: tuple[tuple[str, str], ...], what: str, seen: str
) -> list[str]:
    refused: list[str] = []
    status, answer = made.do("items")
    if status:
        refused.append(f"items: {answer}")
    listed = [config.as_text(one.get("item")) for one in config.as_blocks(answer.get("items"))]
    status, answer = made.do("smoke")
    if status:
        refused.append(f"smoke: {answer}")
    status, answer = made.do("defect", "--what", what, "--seen", seen)
    if status:
        refused.append(f"defect: {answer}")
    for item in listed:
        readings = {
            criterion: planted.FAIL if (item, criterion) in failing else planted.PASS
            for criterion in (planted.LOADS, planted.SAVES)
        }
        status, answer = made.read(item, readings)
        if status:
            refused.append(f"reading of {item}: {answer}")
    refused.extend(f"{item} was not listed" for item in (FIRST, SECOND) if item not in listed)
    return refused


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    with planted.world(verify={"rounds": 4}) as made:
        add_items(made)
        made.open()

        refused = find_defects(made, BOTH_FAIL, LOOSE, LOOSE_SEEN)
        check("the first round takes every reading and the loose defect", not refused, refused)
        status, early = made.do("fix", "--commit", made.commit(), "--tried", "too early")
        check("no fix is taken while the first round is open", status == 1, (status, early))

        _, closed = made.do("close-round")
        defects = config.as_blocks(closed.get("defects"))
        check("the round closes with defects", closed.get("result") == "defects", closed)
        check("the closed round holds all three defects", len(defects) == 3, defects)
        for item in (FIRST, SECOND):
            check(
                f"the closed round holds the defect of item {item}",
                [one.get("item") for one in defects].count(item) == 1,
                defects,
            )
        check(
            "the closed round holds the defect that belongs to no item",
            any(one.get("item") is None and one.get("what") == LOOSE for one in defects),
            defects,
        )

        _, answer = made.do("entries")
        entries = config.as_blocks(answer.get("entries"))
        check("the umbrella item gets three entries", len(entries) == 3, answer)
        check(
            "every entry says where it came from",
            entries and all(stated(one, "where") for one in entries),
            entries,
        )
        for item in (FIRST, SECOND):
            check(
                f"one entry belongs to item {item}",
                sum(names(item, stated(one, "belongs_to")) for one in entries) == 1,
                entries,
            )
        loose = [one for one in entries if LOOSE in stated(one, "what_failed")]
        check(
            "the loose defect has an entry that belongs to neither item",
            len(loose) == 1
            and not any(names(item, stated(loose[0], "belongs_to")) for item in SERVED),
            entries,
        )

        made.fix(tried="moved the footer and repaired both items")
        check(
            "one item is created for the three defects",
            list(made.created) == [planted.UMBRELLA],
            made.created,
        )
        text = umbrella_text(made)
        for item, criterion in BOTH_FAIL:
            check(
                f"the umbrella item holds the failure of item {item} and names the item",
                plain(criterion) in text and names(item, text),
                text,
            )
        check("the umbrella item holds the loose defect", LOOSE in text, text)
        check("the umbrella item says where the loose defect was seen", LOOSE_SEEN in text, text)
        check("the later defect is not there yet", LATER not in text, text)

        refused = find_defects(made, ((SECOND, planted.LOADS),), LATER, LATER_SEEN)
        check("the later round takes every reading and its defect", not refused, refused)
        status, early = made.do("fix", "--commit", made.commit(), "--tried", "too early again")
        check("no fix is taken while the later round is open", status == 1, (status, early))

        _, closed = made.do("close-round")
        defects = config.as_blocks(closed.get("defects"))
        check("the later round holds both of its defects", len(defects) == 2, closed)
        check(
            "the later round keeps the same umbrella item after the merged fix",
            closed.get("umbrella") == planted.UMBRELLA,
            closed,
        )

        made.fix(tried="kept the search text")
        check(
            "the later round creates no second item",
            list(made.created) == [planted.UMBRELLA],
            made.created,
        )
        text = umbrella_text(made)
        check("the same item holds the later defect", LATER in text, text)
        check("the same item says where the later defect was seen", LATER_SEEN in text, text)
        check("the same item still holds the first loose defect", LOOSE in text, text)

    with planted.world(verify={"rounds": 4}) as made:
        add_items(made)
        made.open()
        refused = find_defects(made, BOTH_FAIL, LOOSE, LOOSE_SEEN)
        check("a round with three defects is read whole", not refused, refused)
        _, closed = made.do("close-round")
        defects = config.as_blocks(closed.get("defects"))
        check("three defects are collected before the fix", len(defects) == 3, closed)
        commit = made.fix(tried="one fix for all three")
        check("the one redeploy serves the one fix", made.served == commit, made.served)
        after = made.round(failing=())
        check("the round after one redeploy is clean", after.get("result") == "clean", after)
        check(
            "three defects count as one round with defects",
            after.get("rounds_with_defects") == 1,
            after,
        )

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
