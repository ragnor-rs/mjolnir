from __future__ import annotations

import contextlib
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import _test_transcripts as shapes  # noqa: E402
import config  # noqa: E402
import port  # noqa: E402

CREATED = 0
REFUSED = 2
ASKS_THE_PERSON = 5
ENDED_WITHOUT_A_STATUS = -1

SKILL_START = "<command-name>/mjolnir:check-and-fix-deploy</command-name>"
OTHER_PROMPT = "fix the login page"
OTHER_TITLE = "The export button is missing from the report page"
BODY = "The start page does not load on staging."


def transcript_path(made: planted.World) -> Path:
    store = made.home / config.HARNESS_STORE
    return Path(store / "projects" / "-p" / f"{planted.SESSION}.jsonl")


def person_typed(made: planted.World, text: str) -> None:
    path = transcript_path(made)
    path.parent.mkdir(parents=True, exist_ok=True)
    shapes.write_transcript(path, [shapes.prompt(text)])


def create(made: planted.World, title: str, *flags: str) -> tuple[int, str]:
    def load(*_args: object, **_kwargs: object) -> object:
        return made.tracker()

    arguments = [
        "--skills-root", str(made.root),
        "--invoke", "create_item",
        "--argument", title,
        "--argument", BODY,
        *flags,
    ]
    printed = io.StringIO()
    original = port.load
    setattr(port, "load", load)
    try:
        with (
            planted.environment(CLAUDE_CONFIG_DIR=str(made.home / config.HARNESS_STORE)),
            contextlib.redirect_stdout(printed),
            contextlib.redirect_stderr(printed),
        ):
            status = port.main(arguments)
    except SystemExit as ended:
        return ENDED_WITHOUT_A_STATUS, f"SystemExit({ended.code}) {printed.getvalue()}"
    finally:
        setattr(port, "load", original)
    return status, printed.getvalue()


def umbrella_title(made: planted.World) -> str:
    _, answer = made.do("entries")
    return config.as_text(answer.get("title"))


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    def check_create(
        label: str,
        made: planted.World,
        title: str,
        flags: list[str],
        allowed: tuple[int, ...],
        created_after: list[str],
    ) -> None:
        status, printed = create(made, title, *flags)
        created = list(made.created)
        check(
            label,
            status in allowed and created == created_after,
            f"status {status}, created {created}, printed {printed!r}",
        )

    def title_after_a_defect(label: str, made: planted.World) -> str:
        made.open()
        closed = made.round([("1", planted.LOADS)])
        title = umbrella_title(made)
        check(
            f"{label}: a round closed with a defect and names the umbrella item",
            closed.get("result") == "defects" and title and not made.created,
            f"{closed}, title {title!r}, created {made.created}",
        )
        return title

    with planted.world() as made:
        title = title_after_a_defect("started by the person", made)
        person_typed(made, SKILL_START)
        run = ["--deploy-check", made.run]
        not_created = (REFUSED, ASKS_THE_PERSON)
        check_create("the start admits no filing made outside the run",
                     made, OTHER_TITLE, [], not_created, [])
        check_create("the start admits no other item filed under the run",
                     made, OTHER_TITLE, run, not_created, [])
        check_create("the start admits the umbrella item",
                     made, title, run, (CREATED,), [planted.UMBRELLA])
        check_create("a second umbrella item in the same run is refused",
                     made, title, run, (REFUSED,), [planted.UMBRELLA])
        check_create("a second item with another title in the same run is refused",
                     made, OTHER_TITLE, run, (REFUSED,), [planted.UMBRELLA])
        check_create("the start admits no filing outside the run after the umbrella item",
                     made, OTHER_TITLE, [], not_created, [planted.UMBRELLA])

    with planted.world() as made:
        title_after_a_defect("a later round", made)
        made.fix()
        closed = made.round([("1", planted.SAVES)])
        check("a later round: it closed with a defect and the run has its umbrella item",
              closed.get("result") == "defects" and list(made.created) == [planted.UMBRELLA],
              f"{closed}, created {made.created}")
        person_typed(made, SKILL_START)
        check_create("a second new item in a later round of the same run is refused",
                     made, umbrella_title(made), ["--deploy-check", made.run],
                     (REFUSED,), [planted.UMBRELLA])

    with planted.world() as made:
        title = title_after_a_defect("no transcript", made)
        transcript_path(made).unlink(missing_ok=True)
        run = ["--deploy-check", made.run]
        check_create("without a transcript the umbrella item is refused",
                     made, title, run, (REFUSED,), [])
        check_create("without a transcript, words handed over do not create the umbrella item",
                     made, title, [*run, "--asked", OTHER_PROMPT],
                     (REFUSED, ASKS_THE_PERSON), [])
        person_typed(made, SKILL_START)
        check_create("the same create is admitted once the start is read as the person's",
                     made, title, run, (CREATED,), [planted.UMBRELLA])

    with planted.world() as made:
        title = title_after_a_defect("another prompt", made)
        person_typed(made, OTHER_PROMPT)
        run = ["--deploy-check", made.run]
        check_create("where the person typed something else the umbrella item is refused",
                     made, title, run, (REFUSED,), [])
        check_create("where the call carries the person's other words the person is asked",
                     made, title, [*run, "--asked", OTHER_PROMPT], (ASKS_THE_PERSON,), [])

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
