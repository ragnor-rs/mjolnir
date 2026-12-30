from __future__ import annotations
import re
import sys
from collections.abc import Callable
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import config  # noqa: E402

PLUGIN = Path(__file__).resolve().parents[4] / "plugins" / "mjolnir"
SKILL = PLUGIN / "skills" / "check-and-fix-deploy"
DEPLOY = PLUGIN / "skills" / "deploy"
SCHEMA = PLUGIN / "config" / "schema"
GO_PARAGRAPH = "A go given for an earlier round"


def pattern(*alternatives: str) -> re.Pattern[str]:
    return re.compile("|".join(alternatives), re.IGNORECASE)


COVER = (
    r"(?:cover(?:s|ed|ing)?|holds?|counts?|carr(?:y|ies|ied)|stands?|suffices?|appl(?:y|ies)"
    r"|reach(?:es)?|extends?|authori[sz]es?|permits?|allows?|answers?|stretch(?:es)?|reused?|valid)"
)
NOT = r"(?:\bnot|\bnever|\bcannot|\bno longer|n['’]t)"
LINKING = (
    r"(?:go|one|later|next|other|further|second|deploy|redeploy|round|earlier|previous|old|given"
    r"|said|from|for|in|of|at|is|are|was|that|an|a|the)"
)
GO = pattern(r"\bgo\b")
TIME = pattern(
    r"\b(?:earlier|previous|prior|old|older|former|past|last|first|before|later|next|second"
    r"|other|another|each|every|one)\b"
)
EARLIER = pattern(r"\b(?:earlier|previous|prior|old|older|former|past|before)\b")
NOT_COVERED = pattern(
    rf"{NOT}\s+(?:\w+\s+){{0,2}}{COVER}\b",
    rf"{NOT}\s+(?:enough|sufficient|used|taken|relied|good)\b",
    r"\b(?:is|are|was|as)\s+(?:not|never|no)\s+(?:(?:an?|the|this|that)\s+)?"
    r"(?:go|one|yes|answer|consent|permission|approval|leave)\b",
    r"\b(?:is|are|was)\s+(?:not|never)\s+(?:for\s+)?(?:this|the next|a later|the later)\s+"
    r"(?:round|deploy|redeploy|one)\b",
    rf"\b{COVER}\s+(?:\w+\s+)?(?:no|nothing|none|neither|only|just)\b",
    rf"\b(?:no|none)(?:\s+{LINKING})*\s+{COVER}\b",
    rf"\b{COVER}\b[^.;]{{0,80}}(?:\band|\bbut|,)\s+(?:no|not|none|nothing)\s+(?:\w+\s+){{0,2}}?"
    r"(?:other|later|next|further|else|more|this|second)\s*(?:deploy|redeploy|round|one)?"
    r"\s*(?:[.,;:)]|$)",
    r"\b(?:lapses|expires|is spent|is void)\b",
)
ONE_DEPLOY = pattern(
    rf"\b(?:{COVER}|is)\s+(?:for\s+)?(?:only\s+|just\s+)?(?:one|a single|its own)\s+(?:\w+\s+)?"
    r"(?:deploy|redeploy|round)\b"
)
ASKED_AGAIN = pattern(
    r"\b(?:asks?|asked|asking)\b(?:\s+\w+){0,4}\s+(?:again|anew|afresh|each time|every time)\b"
)
NOT_ASKED = pattern(
    rf"(?:{NOT}|\bnobody|\bnothing|\bno one|\bno|\bwithout)\b(?:\s+\w+){{0,4}}\s+ask"
)
OLD_GO_COVERS = pattern(
    r"\bgo\b[^.;:]{0,60}\b(?:earlier|previous|old|prior)\b[^.;:]{0,60}"
    r"\b(?:covers?|holds for|still holds|counts|carries|stands"
    r"|suffices|applies|is enough|is a go)\b",
    r"\b(?:earlier|previous|old|prior)\s+go\b[^.;:]{0,40}"
    r"\b(?:covers?|holds for|still holds|counts|carries|stands|suffices|applies|is enough)\b",
    r"\b(?:is|are)\s+covered\s+by[^.;:]{0,40}\bgo\b[^.;:]{0,40}\b(?:earlier|previous|old|prior)\b",
)
REFUSED = pattern(r"\b(?:refus\w+|declin\w+|den(?:y|ied)|withh\w+|says no)\b")
UNANSWERED = pattern(
    r"\bunanswered\b",
    r"\bno(?:body)? answers?\b",
    r"\bsilence\b",
    r"\bwithout an answer\b",
    rf"{NOT}\s+answer(?:s|ed)?\b",
)
NOT_DEPLOYED = pattern(
    r"\bnothing\s+(?:\w+\s+){0,3}(?:re)?deployed\b",
    r"\bnothing\s+(?:goes|is put|reaches|runs|changes)\b",
    r"\b(?:re)?deploy(?:s|ing)?\s+nothing\b",
    r"\bno\s+(?:re)?deploy(?:ment)?\b(?!\s+is\s+(?:held|stopped|blocked))",
    rf"{NOT}\s+(?:be\s+|been\s+|yet\s+|to be\s+|then\s+)?(?:re)?deploy(?:s|ed)?\b",
    rf"{NOT}\s+(?:run|start|make)s?\s+(?:a|the|any)\s+(?:\w+\s+)?(?:re)?deploy\b",
    r"\bwithout\s+(?:a\s+|any\s+)?(?:re)?deploy",
    r"\btarget\s+(?:stays|keeps|remains)\b",
    r"\brun\s+(?:(?!not\b|never\b|no\b)\w+\s+){0,3}(?:stops|ends|stopped)\b",
    r"(?<!not )(?<!never )\b(?:stops?|ends?)\s+(?:the|this)\s+run\b",
    r"\bstopped --why\b",
)
DEPLOYED_ANYWAY = pattern(
    r"\b(?:re)?deploy(?:s|ed)?\s+(?:\w+\s+){0,3}"
    r"(?:anyway|anyhow|all the same|regardless|nonetheless)\b",
    r"\bgoes ahead\b",
    r"\beverything is (?:re)?deployed\b",
    r"(?<!before )(?<!until )\bit is (?:re)?deployed\b",
)
FIX_NOT_THERE = pattern(
    rf"\bfix(?:es)?\b[^.]{{0,80}}?{NOT}\b[^.]{{0,40}}"
    r"\b(?:on|reach\w*|deployed|serves?|served|carr\w+|has|have|hold\w*|there)\b",
    rf"{NOT}\s+(?:yet\s+)?(?:deployed|on the target)\b[^.]{{0,60}}\bfix(?:es)?\b",
    r"\bundeployed fix",
    r"\bfix(?:es)?\b[^.]{0,60}\bmissing\b",
)
NAMING = pattern(r"\b(?:repl(?:y|ies)|names?|naming|named|lists?|listed|says?|reports?|reported)\b")
NOT_NAMING = pattern(rf"{NOT}\s+(?:\w+\s+)?(?:names?|named|lists?|listed|says?|reports?)\b")
OUTSIDE = pattern(r"^[\s|#+-]*outside\b")

TURNS = (
    (r"\bno longer\b", "still"),
    (r"\bcannot\b", "can"),
    (r"n['’]t\b", ""),
    (r"\b(?:nothing|none|neither)\b", "everything"),
    (r"\b(?:not|never)\b\s*", ""),
    (r"\bwithout\b", "with"),
    (r"\b(?:again|anew|afresh|each time|every time)\b", "once"),
    (r"\b(?:a single|its own|no|one|only|alone|just)\b", "every"),
    (r"\b(?:stops?|ends?)\b", "goes on"),
    (r"\bstopped\b", "continued"),
    (r"\b(?:stays|keeps|remains)\b", "changes"),
    (r"\b(?:lapses|expires|spent|void)\b", "good"),
    (r"\b(?:undeployed|missing)\b", "deployed"),
)
OLD_GO_ACCEPTED = (
    "A go given for an earlier round covers a later deploy, and nobody is asked again."
)
REFUSAL_IGNORED = "With the go refused or left unanswered, the fix is deployed anyway."
FIXES_UNNAMED = "The reply does not name the fixes that are not on the target."


def text_of(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def sentences(raw: str) -> list[str]:
    unlinked = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", raw)
    plain = re.sub(r"[_>⛔]", " ", re.sub(r"[*`]", "", unlinked))
    found: list[str] = []
    blocks: list[str] = re.split(r"\n\s*\n|\n(?=\s*(?:[-+|#]|\d+\.\s))", plain)
    for block in blocks:
        joined = " ".join(block.split())
        found += [part for part in re.split(r"(?<=[.!?])\s+(?=[^a-z])", joined) if part]
    return found


def paragraph_holding(raw: str, words: str) -> str:
    parts: list[str] = re.split(r"\n\s*\n", raw)
    held = [part for part in parts if words in " ".join(part.split())]
    return "\n\n".join(held)


def turned(said: list[str]) -> list[str]:
    opposite: list[str] = []
    for sentence in said:
        for found, instead in TURNS:
            sentence = re.sub(found, instead, sentence, flags=re.IGNORECASE)
        opposite.append(sentence)
    return opposite


def about_a_go(said: list[str], at: int) -> bool:
    return any(GO.search(sentence) for sentence in said[max(0, at - 1):at + 1])


def denies_an_old_go(sentence: str) -> bool:
    if ONE_DEPLOY.search(sentence):
        return True
    if TIME.search(sentence) and NOT_COVERED.search(sentence):
        return "not only" not in sentence
    asked = EARLIER.search(sentence) and ASKED_AGAIN.search(sentence)
    return bool(asked) and not NOT_ASKED.search(sentence)


def old_go_does_not_cover(said: list[str]) -> bool:
    stated = False
    for at, sentence in enumerate(said):
        if OUTSIDE.search(sentence) or not about_a_go(said, at):
            continue
        if denies_an_old_go(sentence):
            stated = True
        elif OLD_GO_COVERS.search(sentence):
            return False
    return stated


def outcome_is_no_deploy(said: list[str], trigger: re.Pattern[str], span: int) -> bool:
    stated = False
    for at, sentence in enumerate(said):
        met = trigger.search(sentence)
        if met is None or OUTSIDE.search(sentence) or not about_a_go(said, at):
            continue
        if DEPLOYED_ANYWAY.search(sentence, met.end()) and not NOT_DEPLOYED.search(sentence):
            return False
        following: list[str] = []
        for later in said[at:at + span]:
            if OUTSIDE.search(later):
                break
            following.append(later)
        stated = stated or bool(NOT_DEPLOYED.search(" ".join(following)))
    return stated


def no_go_no_deploy_in_one_sentence(said: list[str]) -> bool:
    return all(outcome_is_no_deploy(said, each, 1) for each in (REFUSED, UNANSWERED))


def no_go_no_deploy(said: list[str]) -> bool:
    return all(outcome_is_no_deploy(said, each, 3) for each in (REFUSED, UNANSWERED))


def reply_names_the_fixes(said: list[str]) -> bool:
    stated = False
    for at, sentence in enumerate(said):
        if not FIX_NOT_THERE.search(sentence):
            continue
        if NOT_NAMING.search(sentence):
            return False
        stated = stated or bool(NAMING.search(" ".join(said[max(0, at - 3):at + 1])))
    return stated


def same_commit(one: str, other: str) -> bool:
    return bool(one and other) and (one.startswith(other) or other.startswith(one))


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    for manner, why in (
        ("refused", "the person refused the go for the second redeploy"),
        ("unanswered", "the go for the second redeploy was left unanswered"),
    ):
        with planted.world(not_live=False, verify={"rounds": 4}) as made:
            made.open()
            deploys = made.deploys

            answer = made.round([("1", planted.LOADS)])
            check(f"{manner}: round 1 finds the defect", answer.get("result") == "defects", answer)
            first = made.fix(deploy=False, tried="a first way")
            status, answer = made.do("redeploy")
            check(
                f"{manner}: the first redeploy asks",
                answer.get("asks") is True and answer.get("go"),
                (status, answer),
            )
            made.serve(first)
            status, answer = made.do("redeployed")
            check(f"{manner}: the first fix is on the target", status == 0, (status, answer))

            answer = made.round([("1", planted.LOADS)])
            check(f"{manner}: round 2 finds the defect", answer.get("result") == "defects", answer)
            second = made.fix(deploy=False, tried="a second way")
            status, answer = made.do("redeploy")
            check(
                f"{manner}: the second redeploy asks again after the first go",
                answer.get("asks") is True and answer.get("go"),
                (status, answer),
            )

            status, answer = made.do("stopped", "--why", why)
            check(f"{manner}: the run stops", status == 4, (status, answer))
            check(
                f"{manner}: nothing is deployed",
                made.deploys == deploys,
                f"{deploys} deploys before, {made.deploys} after",
            )
            check(
                f"{manner}: the target still serves the first fix",
                same_commit(made.served.strip(), first),
                made.served,
            )
            left = [
                config.as_text(fix.get("commit"))
                for fix in config.as_blocks(answer.get("fixes_not_on_the_target"))
            ]
            check(
                f"{manner}: the second fix alone is named as not on the target",
                len(left) == 1 and same_commit(left[0], second),
                f"{left}, where the second fix is {second} and the first {first}",
            )

    skill = [
        *sentences(text_of(SKILL / "SKILL.md")),
        *sentences(text_of(SKILL / "references" / "stops.md")),
    ]
    section = [
        sentence
        for path in sorted(SCHEMA.glob("70-s63-*.md"))
        for sentence in sentences(text_of(path))
    ]
    the_go = text_of(DEPLOY / "references" / "the-go.md")
    role = [*sentences(text_of(DEPLOY / "SKILL.md")), *sentences(the_go)]
    paragraph = sentences(paragraph_holding(the_go, GO_PARAGRAPH))

    readings: tuple[tuple[str, list[str], Callable[[list[str]], bool], str], ...] = (
        ("the skill: an old go covers no later deploy",
         skill, old_go_does_not_cover, OLD_GO_ACCEPTED),
        ("section 63: an old go covers no later deploy",
         section, old_go_does_not_cover, OLD_GO_ACCEPTED),
        ("the deploying role: an old go covers no later deploy",
         role, old_go_does_not_cover, OLD_GO_ACCEPTED),
        ("the skill: a go refused or unanswered deploys nothing",
         skill, no_go_no_deploy, REFUSAL_IGNORED),
        ("section 63: a go refused or unanswered deploys nothing",
         section, no_go_no_deploy, REFUSAL_IGNORED),
        ("the deploying role: a go refused or unanswered deploys nothing",
         paragraph, no_go_no_deploy_in_one_sentence, REFUSAL_IGNORED),
        ("the skill: the reply names the fixes not on the target",
         skill, reply_names_the_fixes, FIXES_UNNAMED),
    )
    for label, said, holds, opposite in readings:
        check(label, holds(said), "not stated, or the opposite is" if said else "no such text")
        check(f"{label}; turned round it is refused", said and not holds(turned(said)))
        check(
            f"{label}; the opposite beside it is refused",
            said and not holds([opposite]) and not holds([*said, opposite]),
        )

    without = [
        sentence
        for sentence in paragraph
        if not (REFUSED.search(sentence) or UNANSWERED.search(sentence))
    ]
    check(
        "the deploying role: without its sentence on a refused go the paragraph is refused",
        len(without) < len(paragraph) and not no_go_no_deploy_in_one_sentence(without),
        paragraph,
    )

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
