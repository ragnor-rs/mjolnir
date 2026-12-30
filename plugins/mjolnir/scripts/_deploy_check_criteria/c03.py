from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import config  # noqa: E402

EARLIER = "701"
ACCEPTED = "703"
DEPLOYED = ("1", "2", "3", EARLIER, ACCEPTED)
ACCEPTED_ITEMS = {"3", ACCEPTED}
WHY = "its page asks for an account nobody has"


def deploy_twice(made: planted.World) -> None:
    made.item(EARLIER, title="Brought by the earlier deploy")
    made.deployed("1", "2", "3", EARLIER)
    made.serve(made.commit())
    made.item(ACCEPTED, status="Approved", title="Accepted before the run")
    made.deployed(*DEPLOYED)
    made.serve(made.commit())


def begin_round(made: planted.World) -> list[config.Block]:
    _, listing = made.do("items")
    made.do("smoke")
    return config.as_blocks(listing.get("items"))


def read_passing(made: planted.World, items: tuple[str, ...]) -> list[str]:
    refused: list[str] = []
    for item in items:
        status, answer = made.read(
            item, {planted.LOADS: planted.PASS, planted.SAVES: planted.PASS}
        )
        if status != 0:
            refused.append(f"{item}: {answer}")
    return refused


def all_but(left_out: str) -> tuple[str, ...]:
    return tuple(item for item in DEPLOYED if item != left_out)


def names(texts: list[str], item: str) -> bool:
    return any(re.search(rf"\b{item}\b", text) for text in texts)


def not_read(answer: config.Block) -> list[str]:
    return config.as_texts(answer.get("not_read")) if "not_read" in answer else []


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    with planted.world() as made:
        deploy_twice(made)
        made.open()
        listed = begin_round(made)
        numbers = sorted(config.as_text(entry.get("item")) for entry in listed)
        check(
            "every deployed item is listed, though nobody named one",
            numbers == sorted(DEPLOYED),
            listed,
        )
        accepted = {
            config.as_text(entry.get("item")) for entry in listed if entry.get("accepted")
        }
        check("the accepted items are listed as accepted", accepted == ACCEPTED_ITEMS, listed)
        refused = read_passing(made, DEPLOYED)
        check("a reading of every deployed item is taken", not refused, refused)
        _, closed = made.do("close-round")
        check(
            "the round is clean once every deployed item is read",
            closed.get("result") == "clean" and not not_read(closed),
            closed,
        )

    for item, kind in ((EARLIER, "earlier deployed"), (ACCEPTED, "accepted")):
        with planted.world() as made:
            deploy_twice(made)
            made.open()
            begin_round(made)
            read_passing(made, all_but(item))
            _, closed = made.do("close-round")
            told = [*not_read(closed), str(closed.get("because", ""))]
            check(
                f"a round that skipped the {kind} item is not clean",
                closed.get("result") != "clean",
                closed,
            )
            check(f"the skipped {kind} item is named", names(told, item), closed)

        with planted.world() as made:
            deploy_twice(made)
            made.open()
            begin_round(made)
            read_passing(made, all_but(item))
            made.do("reading", "--item", item, "--unread", WHY)
            _, closed = made.do("close-round")
            check(
                f"the {kind} item that cannot be read is named",
                names(not_read(closed), item),
                closed,
            )
            check(
                f"only the {kind} item is named as not read",
                len(not_read(closed)) == 1,
                closed,
            )
            check(
                f"the run is not free of defects with the {kind} item unread",
                closed.get("result") == "incomplete",
                closed,
            )

    with planted.world() as made:
        deploy_twice(made)
        made.open()
        begin_round(made)
        read_passing(made, ("2", "3", ACCEPTED))
        made.read("1", {planted.LOADS: planted.FAIL, planted.SAVES: planted.PASS})
        made.do("reading", "--item", EARLIER, "--unread", WHY)
        _, closed = made.do("close-round")
        check(
            "an unread item is named beside a defect of another item",
            names(not_read(closed), EARLIER),
            closed,
        )
        check(
            "a round with a defect and an unread item is not clean",
            closed.get("result") in ("defects", "incomplete"),
            closed,
        )

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
