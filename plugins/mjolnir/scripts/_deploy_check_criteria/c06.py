from __future__ import annotations

import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import config  # noqa: E402


def failing_items(answer: config.Block) -> list[config.Value]:
    return [defect.get("item") for defect in config.as_blocks(answer.get("defects"))]


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    with planted.world(verify={"rounds": 5}) as made:
        made.open()
        first = made.round(failing=(("1", planted.LOADS),))
        check("the first round finds item 1 alone, so item 2 passed in it",
              first.get("result") == "defects" and failing_items(first) == ["1"], first)

        made.fix(tried="a fix of item 1 that breaks item 2")
        second = made.round(failing=(("2", planted.SAVES),))
        check("the second round has defects", second.get("result") == "defects", second)
        check("the second round reports item 2, which the fix broke, and nothing else",
              failing_items(second) == ["2"], second)
        check("the report names the criterion of item 2 that broke",
              any(planted.SAVES in str(defect.get("criterion"))
                  for defect in config.as_blocks(second.get("defects"))
                  if defect.get("item") == "2"), second)
        check("the second round counts as another round with defects",
              second.get("rounds_with_defects") == 2, second)

        status, state = made.do("state")
        check("the run has not ended after the broken item is reported",
              status == 0 and not state.get("ended"), (status, state))
        made.fix(tried="a fix of item 2")
        third = made.round(failing=())
        check("the run goes on to a further fix and a clean round",
              third.get("result") == "clean" and failing_items(third) == [], third)

    with planted.world(verify={"rounds": 5}) as made:
        script = made.where / "smoke-of-c06.sh"
        runs = made.where / "smoke-runs-of-c06"
        broken = made.where / "broken-commit-of-c06"
        served = made.root / "served"
        runs.write_text("", encoding="utf-8")
        broken.write_text("none", encoding="utf-8")
        script.write_text(
            f"echo run >> {shlex.quote(str(runs))}\n"
            "echo executed 3\n"
            f'test "$(cat {shlex.quote(str(served))})" != "$(cat {shlex.quote(str(broken))})"\n',
            encoding="utf-8",
        )
        made.configure(f"sh {shlex.quote(str(script))}", verify={"rounds": 5})

        def times_run() -> int:
            return len(runs.read_text(encoding="utf-8").splitlines())

        made.open()
        first = made.round(failing=(("1", planted.LOADS),))
        after_first = times_run()
        check("the smoke test runs and passes in the first round",
              after_first > 0 and failing_items(first) == ["1"], (after_first, first))

        made.fix(tried="a fix of item 1 that breaks the product elsewhere")
        broken.write_text(made.served, encoding="utf-8")
        before_second = times_run()
        second = made.round(failing=(), smoke_cause="deploy")
        after_second = times_run()
        check("the second round runs the smoke test again",
              after_second > before_second, (before_second, after_second))
        check("a break outside every item's criteria is found though every item passes",
              second.get("result") == "defects" and failing_items(second) == [None], second)
        check("the break outside the items counts as another round with defects",
              second.get("rounds_with_defects") == 2, second)

        status, state = made.do("state")
        check("the run has not ended after the smoke test failed",
              status == 0 and not state.get("ended"), (status, state))
        made.fix(tried="a fix of what the smoke test found")
        before_third = times_run()
        third = made.round(failing=())
        check("the third round runs the smoke test again and is clean",
              times_run() > before_third and third.get("result") == "clean", third)

    with planted.world(verify={"rounds": 5}) as made:
        made.open()
        made.round(failing=(("1", planted.LOADS),))
        made.fix(tried="a fix of item 1")
        status, listed = made.do("items")
        entries = config.as_blocks(listed.get("items"))
        check("the second round lists the item that passed in the first again",
              status == 0 and "2" in [entry.get("item") for entry in entries], (status, listed))
        for entry in entries:
            made.read(config.as_text(entry.get("item")),
                      {planted.LOADS: planted.PASS, planted.SAVES: planted.PASS})
        status, closed = made.do("close-round")
        check("a second round is not clean on the smoke test of the first",
              closed.get("result") != "clean", (status, closed))

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
