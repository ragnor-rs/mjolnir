from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import _planted_deploys as planted  # noqa: E402
import config  # noqa: E402


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    both_fail = [("1", planted.LOADS), ("2", planted.SAVES)]

    with planted.world(requires_role="accepted") as made:
        made.open()
        closed = made.round(both_fail)
        check("the round before the redeploy found defects", closed.get("result") == "defects",
              closed)
        served_before = made.served
        fix = made.fix(deploy=False)

        status, answer = made.do("redeploy")
        short = [config.as_text(entry.get("item"))
                 for entry in config.as_blocks(answer.get("short"))]
        check("the refused redeploy stops the run", status == 4, (status, answer))
        check("the stop names item 1, which is not accepted", "1" in short, answer)
        check("the stop names item 2, which is not accepted", "2" in short, answer)
        check("the stop does not name item 3, which is accepted", short and "3" not in short,
              answer)

        again, repeated = made.do("redeploy")
        check("asking again does not get the redeploy through", again != 0, (again, repeated))

        check("no deploy command ran", made.deploys == 0, made.deploys)
        check("the target serves what it served before",
              made.served == served_before and made.served != fix,
              (served_before, made.served, fix))
        accepted = [move for move in made.moves if move[1] in ("Approved", "Done")]
        check("no item was moved to accepted to get past the target", not accepted, accepted)

    with planted.world() as made:
        made.open()
        made.round(both_fail)
        made.fix(deploy=False)
        status, answer = made.do("redeploy")
        check("a target that takes items not accepted does not stop the same redeploy",
              status != 4 and not config.as_blocks(answer.get("short")), (status, answer))

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
