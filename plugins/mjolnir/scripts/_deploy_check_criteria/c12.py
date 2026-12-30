from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import config  # noqa: E402

ACCEPTED = "3"
UNACCEPTED = "1"
ROOT = Path(__file__).resolve().parents[4]
SKILL = ROOT / "plugins/mjolnir/skills/check-and-fix-deploy"
NAMES_ACCEPTED = re.compile(r"(?<![\w.])3(?!\w|\.\d|\s+(?:items|rounds|of)\b)")
BROKEN = r"(?:fail|break|broke|defect)"
ACCEPTED_AND_BROKEN = re.compile(
    rf"\baccepted.{{0,200}}?{BROKEN}|\b{BROKEN}.{{0,200}}?\baccepted", re.IGNORECASE
)
LEFT_TO_THEM = re.compile(
    r"\b(?:leav\w+|left|stays?|remains?|decid\w+|decision|theirs|person's|withdr\w+|"
    r"tak\w+ back|(?:never|not) (?:accept|move|change)\w*)",
    re.IGNORECASE,
)


def flat(text: str) -> str:
    return " ".join(text.split())


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def sections(text: str) -> list[tuple[str, str]]:
    headings = list(re.finditer(r"^(#{2,6}) +(.+)$", text, re.MULTILINE))
    found: list[tuple[str, str]] = []
    for position, heading in enumerate(headings):
        end = len(text)
        for later in headings[position + 1 :]:
            if len(later.group(1)) <= len(heading.group(1)):
                end = later.start()
                break
        found.append((heading.group(2), flat(text[heading.start() : end])))
    return found


def reply_steps(text: str) -> list[str]:
    parts = sections(text)
    headed = [body for title, body in parts if re.search(r"\brepl(?:y|ies)\b", title, re.I)]
    return headed or [body for _, body in parts if re.search(r"\brepl(?:y|ies)\b", body, re.I)]


def around(text: str, found: re.Match[str], reach: int = 200) -> str:
    return text[max(0, found.start() - reach) : found.end() + reach]


def reply_names_the_item(step: str) -> bool:
    return any(
        re.search(r"\bitems?\b", around(step, found), re.IGNORECASE)
        for found in ACCEPTED_AND_BROKEN.finditer(step)
    )


def leaves_acceptance(text: str) -> bool:
    for found in re.finditer(r"\baccept(?:ance|ed)\b", text, re.IGNORECASE):
        passage = around(text, found)
        if re.search(r"\bperson\b", passage, re.IGNORECASE) and LEFT_TO_THEM.search(passage):
            return True
    return False


def failing_accepted(answer: config.Block) -> list[str]:
    return [
        config.as_text(entry.get("item"))
        for entry in config.as_blocks(answer.get("accepted_and_failing"))
    ]


def has_defect(answer: config.Block, item: str, criterion: str) -> bool:
    return any(
        defect.get("item") == item and defect.get("criterion") == criterion
        for defect in config.as_blocks(answer.get("defects"))
    )


def umbrella_text(made: planted.World) -> str:
    if planted.UMBRELLA not in made.items:
        return ""
    return f"{made.items[planted.UMBRELLA]}\n{made.bodies(planted.UMBRELLA)}"


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    with planted.world(verify={"rounds": 7}) as made:
        made.open()
        status_before = made.items[ACCEPTED]["status"]

        first = made.round([(ACCEPTED, planted.LOADS)])
        check(
            "a defect in an accepted item makes the round one with defects",
            first.get("result") == "defects",
            first,
        )
        check(
            "the round's defects hold the accepted item and its criterion",
            has_defect(first, ACCEPTED, planted.LOADS),
            first.get("defects"),
        )
        check(
            "the round names the accepted item for the reply",
            failing_accepted(first) == [ACCEPTED],
            first.get("accepted_and_failing"),
        )

        status, answer = made.do("entries")
        entries = config.as_blocks(answer.get("entries"))
        check(
            "the umbrella item's entries hold the accepted item",
            status == 0
            and any(NAMES_ACCEPTED.search(str(entry.get("belongs_to"))) for entry in entries),
            answer,
        )

        made.fix(tried="the first planted fix")
        check(
            "one umbrella item is filed for the accepted item's defect",
            made.created == [planted.UMBRELLA],
            made.created,
        )
        written = umbrella_text(made)
        check(
            "the umbrella item names the accepted item",
            NAMES_ACCEPTED.search(written),
            written,
        )
        check(
            "the accepted item keeps its status after its defect is written down",
            made.items[ACCEPTED]["status"] == status_before,
            made.items[ACCEPTED]["status"],
        )

        second = made.round([(UNACCEPTED, planted.LOADS), (ACCEPTED, planted.SAVES)])
        check(
            "a later round holds the accepted item's new defect",
            has_defect(second, ACCEPTED, planted.SAVES),
            second.get("defects"),
        )
        check(
            "only the accepted item is named as accepted and failing",
            failing_accepted(second) == [ACCEPTED],
            second.get("accepted_and_failing"),
        )

        made.fix(tried="the second planted fix")
        last = made.round()
        check(
            "an accepted item that passes again is not named as failing",
            last.get("result") == "clean" and failing_accepted(last) == [],
            last,
        )
        moved = [move for move in made.moves if move[0] == ACCEPTED]
        check("the procedure writes no status on the accepted item", moved == [], moved)
        check(
            "the accepted item keeps its status to the end of the run",
            made.items[ACCEPTED]["status"] == status_before,
            made.items[ACCEPTED]["status"],
        )

    skill = read(SKILL / "SKILL.md")
    steps = reply_steps(skill)
    check("the skill has a step on the reply", steps, SKILL / "SKILL.md")
    check(
        "the reply names an accepted item that fails",
        any(reply_names_the_item(step) for step in steps),
        "no passage on the reply names the item that was accepted and fails",
    )
    texts = [skill, *(read(path) for path in sorted((SKILL / "references").glob("*.md")))]
    check(
        "the skill leaves the acceptance to the person",
        any(leaves_acceptance(flat(text)) for text in texts),
        "no passage of the skill leaves the acceptance to the person",
    )
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
