from __future__ import annotations

import re
import sys
from pathlib import Path

TOP = Path(__file__).resolve().parents[4]
PLUGIN = TOP / "plugins" / "mjolnir"
SKILLS = PLUGIN / "skills"
NAME = "check-and-fix-deploy"
SKILL = SKILLS / NAME

ENTRY = re.compile(
    r"\b(?P<verb>enter|enters|entering|invoke|invokes|invoking)\b"
    r"(?P<gap>[^.;`\[\]]{0,60}?)[\[`*]*(?:skills/|/?mjolnir:|/)?" + NAME,
    re.IGNORECASE,
)
SENTENCE_END = re.compile(r"[.!?][*)\"]*\s|\|")
DENIAL = re.compile(
    r"\b(?:never|not|no|none|nobody|nothing|neither|nor|cannot)\b|n't", re.IGNORECASE
)
DENYING_SUBJECT = re.compile(r"[\s*>-]*(?:no|none|nobody|nothing|neither)\b", re.IGNORECASE)
BY_A_PERSON = re.compile(r"\bperson\s+(?:\w+\s+)?$", re.IGNORECASE)
IMPERATIVE = re.compile(r"\s*(?:and\s+)?(?:then\s+)?", re.IGNORECASE)
PRELOADED = re.compile(r"^skills:.*(?:\n[ \t-].*)*", re.MULTILINE)
STARTS = re.compile(
    r"\b(?:start|starts|started|begin|begins|enter|enters|entered|invoke|invokes|invoked"
    r"|type|types|typed|typing|run|runs)\b",
    re.IGNORECASE,
)
EXCLUSIVE = re.compile(r"\b(?:only|alone|without|except|unless)\b", re.IGNORECASE)
A_PERSON = re.compile(r"\b(?:person|person's|typed|types|typing)\b", re.IGNORECASE)
A_ROLE = re.compile(r"\broles?\b|skills/(?:deploy|accept)/", re.IGNORECASE)


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def joined(text: str) -> str:
    return " ".join(text.split())


def front_matter(text: str) -> str:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return ""
    for at, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            return "\n".join(lines[1:at])
    return ""


def states(front: str, key: str, value: str) -> bool:
    return re.search(rf"^{key}:[ \t]*{value}[ \t]*$", front, re.MULTILINE) is not None


def is_denied(before: str, gap: str) -> bool:
    clause = str(re.split(r"[,;:]", before)[-1])
    if DENIAL.search(clause + gap) or BY_A_PERSON.search(before):
        return True
    if IMPERATIVE.fullmatch(clause):
        return False
    if DENYING_SUBJECT.match(before):
        return True
    return re.search(r"\bor\b", clause) is not None and DENIAL.search(before) is not None


def entries(text: str) -> list[str]:
    flat = joined(text)
    found: list[str] = []
    for match in ENTRY.finditer(flat):
        before = str(SENTENCE_END.split(flat[: match.start()])[-1])
        if not is_denied(before, match.group("gap")):
            found.append(before + match.group(0))
    for one in PRELOADED.finditer(front_matter(text)):
        preloaded = str(one.group(0))
        if NAME in preloaded:
            found.append(joined(preloaded))
    return found


def named_in_code(text: str) -> list[str]:
    return [
        line.strip() for line in text.splitlines() if NAME in line and not DENIAL.search(line)
    ]


def files_under(directory: Path) -> list[Path]:
    return sorted(
        path
        for path in directory.rglob("*")
        if path.is_file() and not {"__pycache__", "node_modules"} & set(path.parts)
    )


def starting_places(files: list[Path]) -> list[str]:
    found: list[str] = []
    for path in files:
        text = read(path)
        places = entries(text) if path.suffix == ".md" else named_in_code(text)
        found += [f"{path.relative_to(TOP)}: {place}" for place in places]
    return found


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    def check_none_starts(label: str, files: list[Path]) -> None:
        found = starting_places(files)
        check(f"{label} is there to read", files, "no file found")
        check(f"{label} does not start the skill", not found, found)

    front = front_matter(read(SKILL / "SKILL.md"))
    check("the skill opens with its front matter", front, SKILL / "SKILL.md")
    check(
        "the harness starts the skill only by its typed name",
        states(front, "disable-model-invocation", "true"),
        front,
    )
    check(
        "a person can start the skill by its typed name",
        front and not states(front, "user-invocable", "false"),
        front,
    )

    own_texts = [
        *sorted(SKILL.rglob("*.md")),
        *sorted((PLUGIN / "config" / "schema").glob("70-s63-*.md")),
    ]
    sentences = [
        sentence for path in own_texts for sentence in SENTENCE_END.split(joined(read(path)))
    ]
    check(
        "the skill's rules say that only a person starts it",
        any(
            A_PERSON.search(sentence)
            and STARTS.search(sentence)
            and (EXCLUSIVE.search(sentence) or DENIAL.search(sentence))
            for sentence in sentences
        ),
        "no sentence says so",
    )
    check(
        "the skill's rules say that no role enters it",
        any(
            A_ROLE.search(sentence)
            and re.search(r"\b(?:enter|start|invoke)(?:s|ed)?\b", sentence, re.IGNORECASE)
            and DENIAL.search(sentence)
            for sentence in sentences
        ),
        "no sentence says so",
    )

    check_none_starts("the deploying role", files_under(SKILLS / "deploy"))
    check_none_starts("the accepting role", files_under(SKILLS / "accept"))
    check_none_starts(
        "every other role",
        [
            path
            for path in files_under(SKILLS)
            if path.relative_to(SKILLS).parts[0] not in {NAME, "deploy", "accept"}
        ],
    )
    check_none_starts("the schema", files_under(PLUGIN / "config" / "schema"))
    check_none_starts("every agent", files_under(PLUGIN / "agents"))
    check_none_starts("every hook", files_under(PLUGIN / "hooks"))
    check_none_starts("every workflow", files_under(TOP / "plugins" / "mjolnir-orchestration"))

    return 1 if failures else 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
