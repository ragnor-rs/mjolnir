from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import config  # noqa: E402

WORDS = "the export button stays grey"
LATER_WORDS = "saving takes a whole minute"
LOOSE_WORDS = "the footer overlaps the table"
SEEN = "a blank page at noon on the phone"
SMOKE_FAILS = "echo executed 1; exit 1"
ROOMY: config.Block = {"rounds": 6}

NO_ITEM: tuple[str, ...] = ()
ITEM_ONE: tuple[str, ...] = ("--item", "1", "--criterion", planted.LOADS)
ITEM_TWO: tuple[str, ...] = ("--item", "2", "--criterion", planted.SAVES)
OUTSIDE_THE_BATCH: tuple[str, ...] = ("--item", "9", "--criterion", planted.LOADS)

BETWEEN = "between two rounds"
FAILED_AGAIN = "after a later round that failed"
STILL_OPEN = "in a round still open"
CLOSED = "in a round closed with defects"
MOVED = "in a round closed as moved"
ENVIRONMENT = "in a round closed as environment"
CLOSES_AS = {CLOSED: "defects", MOVED: "moved", ENVIRONMENT: "environment"}


def named_as(named: tuple[str, ...]) -> str:
    return f"item {named[1]}" if named else "no item"


def report(made: planted.World, what: str, named: tuple[str, ...] = NO_ITEM) -> int:
    status, _ = made.do("defect", "--what", what, "--seen", SEEN, *named, "--by", "person")
    return status


def check_items(
    made: planted.World,
    listed: config.Block,
    failing: tuple[tuple[str, str], ...] = (),
    cause: str = "",
) -> None:
    made.do("smoke")
    if cause:
        made.do("cause", "--is", cause, "--shown", "planted output")
    numbers = [config.as_text(one.get("item")) for one in config.as_blocks(listed.get("items"))]
    if made.created and made.created[0] not in numbers:
        numbers.append(made.created[0])
    for number in numbers:
        made.read(
            number,
            {
                criterion: planted.FAIL if (number, criterion) in failing else planted.PASS
                for criterion in (planted.LOADS, planted.SAVES)
            },
        )


def umbrella_text(made: planted.World) -> str:
    if not made.created:
        return ""
    number = made.created[0]
    return f"{made.items[number]} {made.bodies(number)}"


def open_with_umbrella(made: planted.World) -> None:
    made.open()
    made.round([("1", planted.LOADS)])
    made.fix()


def report_at(made: planted.World, place: str) -> config.Block:
    if place == BETWEEN:
        report(made, WORDS)
        return {}
    if place == FAILED_AGAIN:
        made.round([("1", planted.LOADS)])
        report(made, WORDS)
        return {}
    if place == ENVIRONMENT:
        made.configure(SMOKE_FAILS, verify=ROOMY)
    listed = made.do("items")[1]
    report(made, WORDS)
    if place == STILL_OPEN:
        return {}
    check_items(made, listed, cause="environment" if place == ENVIRONMENT else "")
    if place == MOVED:
        made.serve(made.commit())
    return made.do("close-round")[1]


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    def check_repaired(
        label: str,
        made: planted.World,
        closed: config.Block,
        words: tuple[str, ...] = (WORDS,),
        *,
        ends_clean: bool = True,
    ) -> None:
        found = str(closed.get("defects"))
        check(f"{label}: the round has defects", closed.get("result") == "defects", closed)
        for said in (*words, SEEN):
            check(f"{label}: the round's defects hold '{said}'", said in found, closed)
        if closed.get("result") != "defects":
            return
        entries = made.do("entries")[1]
        for said in words:
            check(f"{label}: the entries name '{said}'", said in str(entries), entries)
        made.fix()
        text = umbrella_text(made)
        for said in words:
            check(f"{label}: the umbrella item holds '{said}'", said in text, repr(text))
        check(f"{label}: one umbrella item holds it all", len(made.created) == 1, made.created)
        if ends_clean:
            after = made.round()
            check(f"{label}: clean once fixed", after.get("result") == "clean", after)

    for named in (NO_ITEM, ITEM_ONE):
        for moment in ("before", "after"):
            label = f"report on {named_as(named)} {moment} readings that pass"
            with planted.world(verify=ROOMY) as made:
                made.open()
                listed = made.do("items")[1]
                status = report(made, WORDS, named) if moment == "before" else 0
                check_items(made, listed)
                if moment == "after":
                    status = report(made, WORDS, named)
                check(f"{label}: taken", status == 0, status)
                closed = made.do("close-round")[1]
                counted = closed.get("rounds_with_defects")
                check(f"{label}: the round counts", counted == 1, closed)
                check_repaired(label, made, closed)

    with planted.world(verify=ROOMY) as made:
        made.open()
        listed = made.do("items")[1]
        report(made, WORDS, ITEM_ONE)
        check_items(made, listed, failing=(("1", planted.LOADS),))
        report(made, LATER_WORDS, ITEM_ONE)
        report(made, LOOSE_WORDS)
        closed = made.do("close-round")[1]
        check_repaired(
            "reports beside a failed reading of the same criterion",
            made,
            closed,
            (WORDS, LATER_WORDS, LOOSE_WORDS),
        )

    for named in (NO_ITEM, ITEM_ONE, OUTSIDE_THE_BATCH):
        label = f"report on {named_as(named)} before the first round"
        with planted.world(verify=ROOMY) as made:
            if named == OUTSIDE_THE_BATCH:
                made.item("9", status="In Progress", title="planted outside the batch")
            made.open()
            status = report(made, WORDS, named)
            check(f"{label}: taken", status == 0, status)
            check_repaired(label, made, made.round(), ends_clean=named != OUTSIDE_THE_BATCH)

    for named in (NO_ITEM, ITEM_ONE, ITEM_TWO):
        for moment in ("before", "after"):
            label = f"report on {named_as(named)} between rounds, {moment} the fix"
            with planted.world(verify=ROOMY) as made:
                made.open()
                made.round([("1", planted.LOADS)])
                status = report(made, WORDS, named) if moment == "before" else 0
                made.fix()
                if moment == "after":
                    status = report(made, WORDS, named)
                else:
                    text = umbrella_text(made)
                    check(f"{label}: told with the round", WORDS in text, repr(text))
                check(f"{label}: taken", status == 0, status)
                check_repaired(label, made, made.round())

    for place in (BETWEEN, FAILED_AGAIN, STILL_OPEN, CLOSED, MOVED, ENVIRONMENT):
        label = f"stopped with a report {place}"
        with planted.world(verify=ROOMY) as made:
            open_with_umbrella(made)
            closed = report_at(made, place)
            if place in CLOSES_AS:
                result = closed.get("result")
                check(f"{label}: closed so", result == CLOSES_AS[place], closed)
            status, answer = made.do("stopped", "--why", "the person ends it")
            check(f"{label}: the run stopped", status == 4, answer)
            text = umbrella_text(made)
            check(f"{label}: the umbrella item holds it", WORDS in text, repr(text))

    for place in (MOVED, ENVIRONMENT):
        with planted.world(verify=ROOMY) as made:
            open_with_umbrella(made)
            report_at(made, place)
            if place == ENVIRONMENT:
                made.configure(planted.PASSES, verify=ROOMY)
            check_repaired(f"gone on with a report {place}", made, made.round())

    for place in ("before the first round", STILL_OPEN, "after the first round"):
        label = f"stopped without an umbrella item, report {place}"
        with planted.world(verify=ROOMY) as made:
            made.open()
            if place == STILL_OPEN:
                made.do("items")
            elif place == "after the first round":
                made.round([("1", planted.LOADS)])
            report(made, WORDS)
            status, answer = made.do("stopped", "--why", "the person ends it")
            check(f"{label}: the run stopped", status == 4, answer)
            check(f"{label}: the answer names it", WORDS in str(answer), answer)

    for named in (NO_ITEM, ITEM_ONE):
        for moment in ("before", "inside"):
            label = f"report on {named_as(named)} {moment} a round whose target is down"
            with planted.world(verify=ROOMY) as made:
                made.open()
                status = report(made, WORDS, named) if moment == "before" else 0
                (made.root / "served").unlink()
                made.do("items")
                if moment == "inside":
                    status = report(made, WORDS, named)
                check(f"{label}: taken", status == 0, status)
                made.do("cause", "--is", "deploy", "--shown", "the target prints no commit")
                check_repaired(label, made, made.do("close-round")[1])

        label = f"report on {named_as(named)} after a round whose target was down"
        with planted.world(verify=ROOMY) as made:
            made.open()
            (made.root / "served").unlink()
            made.do("items")
            made.do("cause", "--is", "deploy", "--shown", "the target prints no commit")
            made.do("close-round")
            status = report(made, WORDS, named)
            check(f"{label}: taken", status == 0, status)
            made.fix()
            text = umbrella_text(made)
            check(f"{label}: told with the round", WORDS in text, repr(text))
            check_repaired(label, made, made.round())

    for named in (NO_ITEM, ITEM_ONE):
        for moved_on in (False, True):
            served = "another commit without item 1" if moved_on else "the same commit"
            label = f"report on {named_as(named)}, the round begun again on {served}"
            with planted.world(verify=ROOMY) as made:
                made.open()
                made.do("items")
                report(made, WORDS, named)
                if moved_on:
                    made.serve(made.commit())
                    made.deployed("2", "3")
                check_items(made, made.do("items")[1])
                closed = made.do("close-round")[1]
                check_repaired(label, made, closed, ends_clean=not moved_on)

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
