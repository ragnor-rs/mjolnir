from __future__ import annotations
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import config  # noqa: E402

REFUSED = 1
NOT_JUDGED: config.Block = {"carrier": "none", "absent_reason": "planted"}


def names(setting: str, answer: config.Block) -> bool:
    return re.search(rf"\b{setting}\b", str(answer.get("missing"))) is not None


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    def stops(made: planted.World, lacking: str, setting: str) -> None:
        for asked, arguments in (
            ("no target named", ()),
            ("a target named", ("--target", planted.TARGET)),
        ):
            status, answer = made.do("open", *arguments)
            label = f"{lacking}, {asked}"
            check(f"{label}: the run is refused", status == REFUSED, (status, answer))
            check(f"{label}: the missing setting `{setting}` is named",
                  names(setting, answer), answer)
        check(f"{lacking}: no item is created", not made.created, made.created)
        check(f"{lacking}: no status is written", not made.moves, made.moves)

    with planted.world() as made:
        status, answer = made.do("open", "--target", planted.TARGET)
        check("a project that states both parts: the run opens", status == 0, (status, answer))
        check("a project that states both parts: nothing is named as missing",
              not answer.get("missing"), answer)

    with planted.world(deploy=[], verify=NOT_JUDGED) as made:
        stops(made, "no deploy target stated", "deploy")

    with planted.world(verify=NOT_JUDGED) as made:
        stops(made, "nothing judged on a deploy target", "verify")

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
