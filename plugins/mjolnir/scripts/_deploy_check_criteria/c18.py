from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import config  # noqa: E402

TOP = Path(__file__).resolve().parents[4]
PLUGIN = TOP / "plugins" / "mjolnir"
SKILLS = PLUGIN / "skills"
SCHEMA = PLUGIN / "config" / "schema"
SKILL = "check-and-fix-deploy"
CODE = ("deploy_check.py", "_deploy_checks.py")
ROLES_THAT_CHANGE_NO_CODE = {SKILL, "accept", "deploy", "file-work-item"}

MERGE_COMMAND = re.compile(r"\bgh\s+pr\s+merge\b|\bland\.py\b|\bgit\s+merge\b(?!-)")
NEGATION = re.compile(r"\b(no|not|never|none|nothing|nobody|neither|nor|cannot)\b", re.I)
THE_FIX = re.compile(r"\bumbrella\b|(?<!-)\bfix(es)?\b(?!-)", re.I)
TESTS = re.compile(r"\btests?\b|\bCI\b|\bchecks\b", re.I)
REVIEW = re.compile(r"\breview", re.I)
APPROVAL = re.compile(r"\bapprov", re.I)
MERGE = re.compile(r"\bmerg", re.I)
SAMENESS = re.compile(
    r"\bsame\b|\b(any|every|each) (other )?(change|item)\b|\busual\b|\bordinary\b|\bnormal\b"
    r"|\blike any\b|\bas any\b",
    re.I,
)
SKILL_LINK = re.compile(r"\[`?skills/([a-z0-9-]+)/?`?\]")
ENTER = re.compile(r"\benter(s|ed|ing)?\b", re.I)
EXEMPTION = re.compile(
    r"\b(without|skip\w*|waiv\w*|lift\w*|bypass\w*) (an? |the |any |its |their )?"
    r"(tests?|reviews?|merge approval|approval to merge)\b",
    re.I,
)
A_CHANGE = re.compile(r"\bumbrella\b|(?<!-)\bfix(es)?\b(?!-)|\bchanges?\b|\bmerg", re.I)
FENCED = re.compile(r"^\s*```.*?^\s*```", re.M | re.S)


def raw(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def joined(text: str) -> str:
    return " ".join(text.split())


def skill_files(name: str) -> list[Path]:
    home = SKILLS / name
    return [home / "SKILL.md", *sorted((home / "references").glob("*.md"))]


def sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!?])\s+|(?<=[.!?]\*\*)\s+", joined(text))


def states_the_usual_checks(text: str) -> bool:
    whole = joined(text)
    for found in REVIEW.finditer(whole):
        near = whole[max(0, found.start() - 300) : found.end() + 300]
        if all(part.search(near) for part in (THE_FIX, TESTS, APPROVAL, MERGE, SAMENESS)):
            return True
    return False


def roles_entered_for_the_fix(text: str) -> set[str]:
    parts = sentences(text)
    entered: set[str] = set()
    for place, sentence in enumerate(parts):
        if not ENTER.search(sentence):
            continue
        near = " ".join(parts[max(0, place - 2) : place + 2])
        if THE_FIX.search(near):
            entered.update(found.group(1) for found in SKILL_LINK.finditer(sentence))
    return entered - ROLES_THAT_CHANGE_NO_CODE


def carries_the_usual_checks(name: str) -> bool:
    if not (SKILLS / name / "SKILL.md").is_file():
        return False
    text = joined(" ".join(raw(path) for path in skill_files(name)))
    return all(part.search(text) for part in (TESTS, REVIEW, APPROVAL, MERGE))


def merge_instructions(text: str) -> list[str]:
    blocks = [found.group(0) for found in FENCED.finditer(text)]
    fenced = [block for block in blocks if MERGE_COMMAND.search(block)]
    prose = [
        sentence
        for sentence in sentences(FENCED.sub(" ", text))
        if MERGE_COMMAND.search(sentence)
        and not NEGATION.search(sentence)
        and not SKILL_LINK.search(sentence)
    ]
    return fenced + prose


def exemptions(text: str) -> list[str]:
    return [
        sentence
        for sentence in sentences(text)
        if EXEMPTION.search(sentence)
        and A_CHANGE.search(sentence)
        and not NEGATION.search(sentence)
    ]


def rules_inside_a_run(text: str) -> list[str]:
    found = re.finditer(r"Inside a run of.{0,600}", joined(text))
    return [rule.group(0).split("Outside one")[0] for rule in found]


def constant_words(nodes: list[ast.expr]) -> list[str]:
    return [
        node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else ""
        for node in nodes
    ]


def names_a_merge(words: list[str]) -> bool:
    pairs = list(zip(words, words[1:], strict=False))
    return ("pr", "merge") in pairs or ("git", "merge") in pairs


def docstrings(tree: ast.Module) -> set[int]:
    found: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            first = node.body[0] if node.body else None
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                found.add(id(first.value))
    return found


def merges_in_code(source: str) -> list[str]:
    tree = ast.parse(source)
    described = docstrings(tree)
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if id(node) not in described and MERGE_COMMAND.search(node.value):
                found.append(f"line {node.lineno}: {node.value[:80]!r}")
        elif isinstance(node, ast.Import):
            if any(alias.name == "land" for alias in node.names):
                found.append(f"line {node.lineno}: imports land")
        elif isinstance(node, ast.ImportFrom):
            if node.module == "land":
                found.append(f"line {node.lineno}: imports from land")
        elif isinstance(node, ast.List | ast.Tuple):
            if names_a_merge(constant_words(node.elts)):
                found.append(f"line {node.lineno}: a merge command")
        elif isinstance(node, ast.Call):
            words = constant_words(node.args)
            called = ast.unparse(node.func).rsplit(".", 1)[-1].strip("_")
            if names_a_merge(words) or (called in {"git", "run_git"} and "merge" in words[:2]):
                found.append(f"line {node.lineno}: a merge command")
    return found


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    home = SKILLS / SKILL
    own = [path for path in skill_files(SKILL) if path.is_file()]
    rules = sorted(SCHEMA.glob("70-s63-*.md"))
    check("the skill has its instructions", (home / "SKILL.md").is_file(), home)
    check("the skill has its own section of rules", rules, SCHEMA)
    texts = {path: raw(path) for path in [*own, *rules]}

    check(
        "the fix is said to take the same tests, review and merge approval as any other change",
        any(states_the_usual_checks(text) for text in texts.values()),
        "no passage of the skill or of section 63 says so",
    )

    entered: set[str] = set()
    for path in own:
        entered |= roles_entered_for_the_fix(texts[path])
    check("the skill enters another role for the fix", entered, "no such sentence")
    check(
        "the role entered for the fix is one that has tests, review and merge approval",
        any(carries_the_usual_checks(name) for name in entered),
        sorted(entered),
    )

    instructed = [
        f"{path.name}: {said}"
        for path, text in texts.items()
        for said in merge_instructions(text)
    ]
    check("the skill gives no merge command of its own", texts and not instructed, instructed)

    exempted = [
        f"{path.name}: {said}" for path, text in texts.items() for said in exemptions(text)
    ]
    check("the skill exempts the fix from no check", texts and not exempted, exempted)

    lifted = [
        f"{path.relative_to(PLUGIN)}: {said}"
        for path in [*sorted(SKILLS.glob("**/*.md")), *sorted(SCHEMA.glob("*.md"))]
        for rule in rules_inside_a_run(raw(path))
        for said in [*exemptions(rule), *merge_instructions(rule)]
    ]
    check("no other text lifts a check inside a run", not lifted, lifted)

    for name in CODE:
        source = raw(PLUGIN / "scripts" / name)
        check(f"{name} is there to be read", source, "missing or empty")
        merging = merges_in_code(source)
        check(f"{name} runs no merge", source and not merging, merging)

    with planted.world(verify={"rounds": 5}) as made:
        made.open()
        first = made.round([("1", planted.LOADS)])
        check("a round with a defect calls for a fix", first.get("result") == "defects", first)

        before = int(made.git("rev-list", "--count", "HEAD").strip())
        merged = made.fix()
        after = int(made.git("rev-list", "--count", "HEAD").strip())
        check(
            "recording and redeploying a merged fix adds no commit to it",
            after == before + 1 and made.git("rev-parse", "HEAD").strip() == merged.strip(),
            f"{before} commits before, {after} after, the fix is {merged}",
        )

        second = made.round([("1", planted.LOADS)])
        check(
            "the next round has the umbrella item and a defect",
            second.get("result") == "defects"
            and config.as_text(second.get("umbrella")) == planted.UMBRELLA,
            second,
        )
        told = made.do("tell")[1]

        branch = made.git("rev-parse", "--abbrev-ref", "HEAD").strip()
        made.git("checkout", "-q", "-b", "unmerged-fix")
        unmerged = made.commit().strip()
        made.git("checkout", "-q", branch)
        head = made.git("rev-parse", "HEAD").strip()
        branches = made.git("for-each-ref", "refs/heads")

        recorded = made.do("fix", "--commit", unmerged, "--tried", "a change nobody merged")[1]
        check(
            "handing over an unmerged fix does not merge it",
            head != unmerged
            and made.git("rev-parse", "HEAD").strip() == head
            and made.git("for-each-ref", "refs/heads") == branches,
            recorded,
        )

        redeploy = made.do("redeploy")[1]
        redeployed = made.do("redeployed")[1]
        check(
            "the redeploy does not merge it either",
            made.git("rev-parse", "HEAD").strip() == head
            and made.git("for-each-ref", "refs/heads") == branches,
            redeploy,
        )

        answers = [first, second, told, recorded, redeploy, redeployed, made.do("state")[1]]
        sent = [str(answer) for answer in answers if MERGE_COMMAND.search(str(answer))]
        check("no answer of the run hands over a merge command", not sent, sent)

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
