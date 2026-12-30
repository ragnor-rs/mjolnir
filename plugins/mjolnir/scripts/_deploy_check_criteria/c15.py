from __future__ import annotations

import re
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import _planted_deploys as planted  # noqa: E402
import config  # noqa: E402
import milestone  # noqa: E402
import verify  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
PLUGIN = ROOT / "plugins" / "mjolnir"
ORCHESTRATION = ROOT / "plugins" / "mjolnir-orchestration"
SKILL = "check-and-fix-deploy"
SECTIONS = (
    "03-the-loop",
    "34-s31-",
    "35-s32-",
    "36-s33-",
    "44-s41-",
    "54-s51-",
    "59-s56-",
)
READ_SUFFIXES = {".js", ".mjs", ".cjs", ".ts", ".json", ".md", ".py", ".toml", ".yaml", ".yml"}

INSIDE = r"inside a run of.{0,300}?(?:s63-|§ ?63)"
OUTSIDE = r"outside (?:of )?(?:one|a run|such a run|any run|that run)\b"
STEPS_BACK = r"\bstep(?:s|ped|ping)?\b.{0,60}?\bback\b|acceptance_rejected|\brevert"
FIXES_NOTHING = (
    r"\b(?:fix|fixes|fixed|repairs?)\b(?: \w+){0,3},? (?:nothing|no)\b"
    r"|\b(?:not|never|nor|neither|nothing is)(?: \w+)? (?:fix|fixes|fixed|repairs?|repaired)\b"
)
FILES_NOTHING = (
    r"\b(?:file|files|filed|creates?|opens?)\b(?: \w+){0,3},? (?:nothing|no (?:\w+ )?items?)\b"
    r"|\b(?:not|never|nor|neither|nothing is)(?: (?!an?\b|the\b|in\b|this\b|that\b)\w+)?"
    r" (?:file|files|filed)\b"
    r"|\b(?:no|never a|not a) (?:new|second|separate) (?:\w+ )?(?:item|issue|ticket)\b"
)
OWN_NUMBER = (
    r"\b(?:own|same|its|original) (?:\w+ )?number\b"
    r"|\bsame (?:work )?item\b"
    r"|\b(?:no|never a|not a) (?:new|second|separate) (?:\w+ )?(?:item|issue|ticket|number)\b"
)
LEFT_TO_THE_PERSON = r"\b(?:not|never|no|none|nor|neither|without|cannot)\b|n't\b|\bperson"


def flat(path: Path) -> str:
    if not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8", errors="replace")
    return " ".join(text.replace("*", "").replace("`", "").split())


def says(pattern: str, text: str) -> bool:
    return re.search(pattern, text, re.IGNORECASE) is not None


def after_outside(text: str) -> list[str]:
    found = re.finditer(OUTSIDE, text, re.IGNORECASE)
    return [text[match.start() : match.start() + 700] for match in found]


def starts_of_the_skill() -> list[str]:
    starts: list[str] = []
    for path in sorted(ORCHESTRATION.rglob("*")):
        if path.suffix not in READ_SUFFIXES or "node_modules" in path.parts:
            continue
        text = flat(path)
        for match in re.finditer(rf"{SKILL}|deploy_check\.py", text):
            around = text[max(0, match.start() - 240) : match.end() + 240]
            if not says(LEFT_TO_THE_PERSON, around):
                starts.append(f"{path.relative_to(ROOT)}: {around}")
    return starts


def sections_without_the_other_half() -> list[str]:
    lost: list[str] = []
    for prefix in SECTIONS:
        for path in sorted((PLUGIN / "config" / "schema").glob(f"{prefix}*.md")):
            text = flat(path)
            if says(INSIDE, text) and not says(OUTSIDE, text):
                lost.append(path.name)
    return lost


def row(criterion: str, reading: str) -> config.Block:
    return {
        "criterion": criterion,
        "bucket": "on_target",
        "reading": reading,
        "environment": planted.TARGET,
        "instrument": "the page opened in a browser",
        "at": (datetime.now(UTC) + timedelta(seconds=5)).isoformat(timespec="seconds"),
    }


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    check(
        "the skill that runs the rounds is a skill of its own",
        (PLUGIN / "skills" / SKILL / "SKILL.md").is_file(),
        f"no skills/{SKILL}/SKILL.md",
    )

    accept = flat(PLUGIN / "skills" / "accept" / "SKILL.md")
    outside = after_outside(accept)
    check(
        "the accepting role says what differs inside a run, by section 63",
        says(INSIDE, accept),
        "no 'Inside a run of' linking section 63",
    )
    check(
        "the accepting role says what holds outside a run",
        outside,
        "no 'Outside one'",
    )
    check(
        "outside a run a failed item is stepped back",
        any(says(STEPS_BACK, passage) for passage in outside),
        outside,
    )
    check(
        "the accepting role still asks for the step back of a rejected item",
        says(r"--revert-on[ =]acceptance_rejected", accept),
        "no port.py --revert-on acceptance_rejected",
    )
    check(
        "the failed item keeps its own number",
        says(OWN_NUMBER, accept),
        "nothing says the item steps back under its own number",
    )
    check(
        "an accepting pass by itself fixes nothing",
        says(FIXES_NOTHING, accept),
        "nothing says the pass fixes nothing",
    )
    check(
        "an accepting pass by itself files nothing",
        says(FILES_NOTHING, accept),
        "nothing says the pass files nothing",
    )

    lost = sections_without_the_other_half()
    check("each section that states a run's rule keeps the rule outside one", not lost, lost)

    check(
        "a milestone run counts this skill among the acts it leaves to the person",
        any(SKILL in str(skill) for _, skill in milestone.PERSONS_ACTS),
        milestone.PERSONS_ACTS,
    )
    check(
        "the milestone run has workflow scripts to read",
        any(ORCHESTRATION.rglob("*.js")),
        ORCHESTRATION,
    )
    starts = starts_of_the_skill()
    check("nothing in the milestone run starts this skill", not starts, starts)

    with planted.world() as made:
        commits = made.git("rev-list", "--all", "--count")
        head = made.git("rev-parse", "HEAD")
        served = made.served
        numbers = sorted(made.items)
        rows: list[config.Value] = [
            row(planted.LOADS, planted.FAIL),
            row(planted.SAVES, planted.PASS),
        ]
        reading: config.Block = {"criteria": rows, "parity": {"baseline": 1, "subject": 1}}
        verify.record(config.load(str(made.root)), planted.TARGET, "1", reading)

        check(
            "a failing pass recorded outside a run files no item",
            not made.created and sorted(made.items) == numbers,
            made.created,
        )
        check(
            "a failing pass recorded outside a run commits no fix",
            made.git("rev-list", "--all", "--count") == commits
            and made.git("rev-parse", "HEAD") == head,
            made.git("rev-parse", "HEAD"),
        )
        check(
            "a failing pass recorded outside a run deploys nothing",
            made.served == served,
            made.served,
        )
        check(
            "a failing pass recorded outside a run moves no item but the failed one",
            all(str(moved[0]) == "1" for moved in made.moves),
            made.moves,
        )

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
