from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import config  # noqa: E402


def last_round(made: planted.World) -> config.Block:
    return config.as_block(made.do("state")[1].get("last_round"))


def same_round(before: config.Block, after: config.Block) -> bool:
    return bool(before) and all(
        before.get(key) == after.get(key) for key in ("commit", "result", "items")
    )


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    def check_no_round_begins(made: planted.World, where: str, before: config.Block) -> None:
        status, answer = made.do("items")
        check(f"{where}: the next round is refused", status == 1, (status, answer))
        status, answer = made.read("1", {planted.LOADS: planted.PASS, planted.SAVES: planted.PASS})
        check(f"{where}: a reading is refused", status == 1, (status, answer))
        after = last_round(made)
        check(f"{where}: the last round is still the one before the fix",
              same_round(before, after), (before, after))

    with planted.world() as made:
        made.open()
        old = made.served
        closed = made.round([("1", planted.LOADS)])
        check("the first round finds a defect", closed.get("result") == "defects", closed)
        fix = made.fix(deploy=False)
        check("the target still serves the old commit", made.served == old != fix, made.served)

        status, answer = made.do("state")
        check("after the merge the redeploy follows",
              status == 0 and "redeploy" in config.as_text(answer.get("next")).lower(),
              (status, answer))
        before = config.as_block(answer.get("last_round"))
        check("the last round was read on the old commit", before.get("commit") == old, before)
        check_no_round_begins(made, "merged and not redeployed", before)

        status, answer = made.do("redeploy")
        check("the redeploy is answered after the merge",
              status == 0 and "go" in answer, (status, answer))
        status, answer = made.do("redeployed")
        check("a target on the old commit does not count as redeployed",
              status == 1, (status, answer))
        check_no_round_begins(made, "redeploy not confirmed", before)

        made.serve(fix)
        status, answer = made.do("redeployed")
        check("a target on the fix counts as redeployed", status == 0, (status, answer))
        status, answer = made.do("items")
        check("the next round begins on the fix",
              status == 0 and answer.get("commit") == fix, (status, answer))

    with planted.world() as made:
        made.open()
        old = made.served
        made.round([("1", planted.LOADS)])
        made.fix()
        before = last_round(made)
        made.serve(old)
        check_no_round_begins(made, "gone back after the confirmation", before)
        status, answer = made.do("redeployed")
        check("a target gone back to the old commit does not count as redeployed",
              status == 1, (status, answer))

    with planted.world(verify={"rounds": 4}) as made:
        made.open()
        original = made.served
        made.round([("1", planted.LOADS)])
        first = made.fix()
        closed = made.round([("2", planted.SAVES)])
        check("the second round finds a defect", closed.get("result") == "defects", closed)
        second = made.fix(deploy=False)
        before = last_round(made)
        check("the second round was read on the first fix", before.get("commit") == first, before)
        for name, commit in (("the first fix", first), ("the original commit", original)):
            made.serve(commit)
            status, answer = made.do("redeployed")
            check(f"a target on {name} does not count as redeployed after the second",
                  status == 1, (status, answer))
            check_no_round_begins(made, f"on {name} after the second fix", before)
        made.serve(second)
        status, answer = made.do("redeployed")
        check("a target on the second fix counts as redeployed", status == 0, (status, answer))
        status, answer = made.do("items")
        check("the third round begins on the second fix",
              status == 0 and answer.get("commit") == second, (status, answer))

    for name, loads in (("passing", planted.PASS), ("failing", planted.FAIL)):
        with planted.world() as made:
            made.open()
            old = made.served
            made.round([("1", planted.LOADS)])
            made.fix()
            status, answer = made.do("items")
            check(f"{name} readings: the round begins on the fix", status == 0, (status, answer))
            status, answer = made.do("smoke")
            check(f"{name} readings: the smoke test is answered", status == 0, (status, answer))
            made.serve(old)
            reads = [
                made.read(item, {planted.LOADS: loads, planted.SAVES: planted.PASS}, commit=old)
                for item in ("1", "2", "3", planted.UMBRELLA)
            ]
            status, answer = made.do("close-round")
            check(f"{name} readings on the old commit do not settle the round",
                  status != 2 and answer.get("result") not in ("clean", "defects"),
                  (reads, status, answer))
            status, answer = made.do("state")
            check(f"{name} readings on the old commit add no round with defects",
                  status == 0 and answer.get("rounds_with_defects") == 1, (status, answer))

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
