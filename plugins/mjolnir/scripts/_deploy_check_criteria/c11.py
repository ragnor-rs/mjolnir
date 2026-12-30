from __future__ import annotations
import re
import sys
from collections.abc import Callable
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import _ports  # noqa: E402
import config  # noqa: E402

FAILED = "1"
FINISHED = ("Approved", "Done")


def status_of(made: planted.World, item: str) -> str:
    return str(made.items[item]["status"])


def attempt(made: planted.World, item: str) -> tuple[bool, str, str]:
    answer = made.tracker().advance_to(
        "accepted", item, as_writer=_ports.PROCEDURE, approval="the person's go"
    )
    return bool(answer.performed), status_of(made, item), str(answer.detail)


def mentions(text: str, number: str) -> bool:
    pattern = rf"(?<!\w)(?<!\d[:.-]){re.escape(number)}(?!\w)(?!:\d)"
    return re.search(pattern, text) is not None


def listed(answer: config.Block) -> list[str]:
    return [config.as_text(entry.get("item")) for entry in config.as_blocks(answer.get("items"))]


def begin_round_without_the_failed_item(made: planted.World) -> list[str]:
    _, answer = made.do("items")
    made.do("smoke")
    numbers = listed(answer)
    for number in numbers:
        if number != FAILED:
            made.read(number, {planted.LOADS: planted.PASS, planted.SAVES: planted.PASS})
    return numbers


def leave_unread(made: planted.World, before: str) -> None:
    made.do("reading", "--item", FAILED, "--unread", "the page did not open")


def read_only_the_other_criterion(made: planted.World, before: str) -> None:
    made.read(FAILED, {planted.SAVES: planted.PASS})


def read_passing_on_the_commit_before(made: planted.World, before: str) -> None:
    made.read(
        FAILED, {planted.LOADS: planted.PASS, planted.SAVES: planted.PASS}, commit=before
    )


def read_passing_on_what_is_served(made: planted.World, before: str) -> None:
    made.read(FAILED, {planted.LOADS: planted.PASS, planted.SAVES: planted.PASS})


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    def check_refused(label: str, made: planted.World) -> None:
        standing = status_of(made, FAILED)
        check(f"{label}: the run left it unaccepted", standing not in FINISHED, standing)
        performed, after, detail = attempt(made, FAILED)
        check(
            f"{label}: accepting it is refused",
            not performed and after not in FINISHED,
            f"performed={performed} status={after} detail={detail}",
        )
        if after in FINISHED:
            made.items[FAILED]["status"] = "Published"

    with planted.world(verify={"rounds": 5}) as made:
        made.open()
        first = made.round([(FAILED, planted.LOADS)])
        check("the first round finds the defect", first.get("result") == "defects", first)

        fix = made.fix(deploy=False)
        check(
            "the failed item names the umbrella item",
            mentions(made.bodies(FAILED), planted.UMBRELLA),
            made.bodies(FAILED),
        )
        check_refused("fix merged and not deployed", made)

        made.do("redeploy")
        made.serve(fix)
        status, answer = made.do("redeployed")
        check("the target serves the fix", status == 0, answer)
        check_refused("fix deployed and not read", made)

        numbers = begin_round_without_the_failed_item(made)
        check("the next round lists the failed item", FAILED in numbers, numbers)
        status, answer = made.do("close-round")
        check(
            "the next round does not close without reading the failed item",
            status == 1 and mentions(str(answer.get("because")), FAILED),
            (status, answer),
        )

        made.read(FAILED, {planted.LOADS: planted.FAIL, planted.SAVES: planted.PASS})
        status, answer = made.do("close-round")
        check(
            "the second round finds the defect again",
            status == 0 and answer.get("result") == "defects",
            (status, answer),
        )
        check_refused("read as failing on the redeployed commit", made)

        made.fix()
        check_refused("second fix deployed and not read", made)
        last = made.round()
        check("the third round is clean", last.get("result") == "clean", last)
        performed, after, detail = attempt(made, FAILED)
        check(
            "read as passing on the redeployed commit: it can be accepted",
            after == "Approved",
            f"performed={performed} status={after} detail={detail}",
        )

    cases: list[tuple[str, bool, Callable[[planted.World, str], None]]] = [
        ("left unread on the redeployed commit", True, leave_unread),
        ("only its other criterion read as passing", True, read_only_the_other_criterion),
        ("read as passing on the commit before", True, read_passing_on_the_commit_before),
        ("read as passing with the fix not deployed", False, read_passing_on_what_is_served),
    ]
    for label, deploy, read_failed_item in cases:
        with planted.world() as made:
            made.open()
            before = made.served
            made.round([(FAILED, planted.LOADS)])
            made.fix(deploy=deploy)
            begin_round_without_the_failed_item(made)
            read_failed_item(made, before)
            made.do("close-round")
            check_refused(label, made)

    with planted.world() as made:
        made.open()
        made.round([(FAILED, planted.LOADS)])
        made.fix(deploy=False)
        status, answer = made.do("stopped", "--why", "the person ended the run")
        check("the run stops with the fix not deployed", status == 4, (status, answer))
        check_refused("run stopped with the fix not deployed", made)

    with planted.world() as made:
        made.open()
        made.round([(FAILED, planted.LOADS)])
        made.fix()
        made.deployed("2")
        _, answer = made.do("items")
        check(
            "the next round lists the failed item where the batch leaves it out",
            FAILED in listed(answer),
            answer,
        )

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
