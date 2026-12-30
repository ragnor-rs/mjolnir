from __future__ import annotations
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import config  # noqa: E402


def asked_text(answer: config.Block) -> str:
    said: list[str] = []
    for question in config.as_blocks(config.as_block(answer.get("question")).get("questions")):
        said.append(config.as_text(question.get("question")))
        for option in config.as_blocks(question.get("options")):
            said.append(config.as_text(option.get("label")))
            said.append(config.as_text(option.get("description")))
    return "\n".join(said)


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    both = (planted.TARGET, planted.OTHER)
    cases: tuple[tuple[str, tuple[str, ...]], ...] = (
        ("no target named", ()),
        ("two targets named", ("--target", planted.TARGET, "--target", planted.OTHER)),
        ("two named, the other first", ("--target", planted.OTHER, "--target", planted.TARGET)),
    )
    for label, arguments in cases:
        with planted.world() as made:
            other_ran = made.root / "other-ran"

            status, answer = made.do("open", *arguments)
            check(f"{label}: a question comes first", status == 3, (status, answer))
            asked = asked_text(answer)
            check(f"{label}: the question offers both targets",
                  all(name in asked for name in both), answer)

            status, answer = made.do("items")
            check(f"{label}: no round begins before the choice", status != 0, (status, answer))
            check(f"{label}: nothing ran on a target before the choice",
                  not other_ran.exists(), "the other target's smoke test ran")
            check(f"{label}: nothing was written before the choice",
                  not made.moves and not made.created, (made.moves, made.created))

            opened = made.open()
            status, answer = made.do("items")
            check(f"{label}: a round begins once one target is chosen",
                  status == 0, (opened, status, answer))
            status, answer = made.do("smoke")
            smoke = config.as_block(answer.get("smoke"))
            check(f"{label}: the chosen target is the one checked",
                  smoke.get("result") == "passed" and not other_ran.exists(),
                  (status, answer, other_ran.exists()))

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
