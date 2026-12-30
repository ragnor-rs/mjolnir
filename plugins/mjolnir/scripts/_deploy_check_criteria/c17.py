from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _planted_deploys as planted  # noqa: E402
import config  # noqa: E402

TOP = Path(__file__).resolve().parents[4]
SCHEMA = "plugins/mjolnir/config/schema"
SKILLS = "plugins/mjolnir/skills"
NEW = "check-and-fix-deploy"
ENTERED = ("accept", "file-work-item", "start", "deploy")

INSIDE = r"\bInside\s+a\s+run\s+of\b"
OUTSIDE = r"\boutside\s+one\b(?!\s+of\b)"
SIDE_END = r"\n(?=\s*(?:\n|[-*]\s|\d+\.\s|\|))|(?<!\\)\|"
CLAUSE_END = (
    r"[.;:,()|?!\u2013\u2014]"
    r"|\b(?:and|but|while|whereas|so|because|since|where|when|if|unless|until)\b"
    r"|\s(?=(?:instead of|in place of|rather than)\b)"
)
NEGATION = (
    r"\b(?:no|not|never|none|neither|nor|nobody|nothing|without|cannot"
    r"|instead of|in place of|rather than)\b|n't\b"
)
FAILING = (
    r"\b(?:does|do|did|is|are|was|were)\s+not\s+(?:yet\s+)?"
    r"(?:hold|pass|passed|met|satisfied|answered|fulfilled)\b"
)
NEVER_WITHOUT = r"\b(?:never|not|no|nothing|none)\b.{0,60}?\bwithout\b"

STEP = (
    r"(?:\b(?:step\w*|moves?|moved|moving|sent|sends?)\b.{0,30}?\bback\b"
    r"|\bstep-back\b|\bback[- ]?step)"
)
STEP_ASKED = rf"\bask\w*\b.{{0,40}}\bfor\b.{{0,40}}{STEP}|{STEP}.{{0,60}}\bask"
ECHO = (
    r"\bit (?:is|does|asks?|starts?)\b|\bask|\bdoes\b|\bholds?\b|\bapplies\b"
    r"|\bas (?:before|ever|always|written|above|below)\b"
)
ASK = r"\bask(?:s|ed|ing)?\b"
GO = r"\bgo\b"
UMBRELLA = r"\bumbrella\b"
GROUP_START = (
    r"\bgroup\w*\b.{0,60}\b(?:start|begin|open)|\b(?:start|begin|open)\w*\b.{0,60}\bgroup"
)
GROUP = r"\bgroup"
STARTS = r"\bstart"
STOPS = r"\bstop|\bends?\b|\bended\b|\bhalt"
SAME_TEST = (
    r"\bsame (?:smoke )?(?:test|one|thing|check|meaning) as\b.{0,60}\u00a7 ?(?:31|56)\b"
)
IDLE = r"\b(?:not[_ -]|non-|isn't |no longer )live\b"
APART = (
    r"\b(?:not|neither|nor|no|other|another|differ\w*|apart|distinct"
    r"|unlike|three|separate|than)\b"
)


class Passage(NamedTuple):
    inside: str
    outside: str


def read(pattern: str) -> str:
    return "\n\n".join(path.read_text(encoding="utf-8") for path in sorted(TOP.glob(pattern)))


def flat(text: str) -> str:
    return " ".join(text.replace("\u2019", "'").split())


def plain(text: str) -> str:
    unlinked = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return flat(re.sub(r"[*`]", "", unlinked))


def outside_half(tail: str) -> str:
    half: str = re.split(SIDE_END, tail, maxsplit=1)[0]
    return tail if half.rstrip(" *\n").endswith(":") else half


def passages(text: str) -> list[Passage]:
    found: list[Passage] = []
    for opening in re.finditer(INSIDE, text):
        body = re.split(rf"\n#{{1,6}}\s|{INSIDE}", text[opening.end() :], maxsplit=1)[0]
        halves = re.split(OUTSIDE, body, maxsplit=1, flags=re.IGNORECASE)
        found.append(Passage(halves[0], outside_half(halves[1]) if len(halves) > 1 else ""))
    return found


def clauses(text: str) -> list[str]:
    return [part for part in re.split(CLAUSE_END, plain(text), flags=re.IGNORECASE) if part]


def negated(clause: str) -> bool:
    settled = re.sub(FAILING, "fails", clause, flags=re.IGNORECASE)
    settled = re.sub(NEVER_WITHOUT, "with", settled, flags=re.IGNORECASE)
    return re.search(NEGATION, settled, re.IGNORECASE) is not None


def says(text: str, pattern: str) -> bool:
    return re.search(pattern, plain(text), re.IGNORECASE) is not None


def verdicts(text: str, pattern: str) -> list[bool]:
    return [
        not negated(clause)
        for clause in clauses(text)
        if re.search(pattern, clause, re.IGNORECASE)
    ]


def first(readings: list[bool]) -> str:
    if not readings:
        return "unsaid"
    return "yes" if readings[0] else "no"


def stance(text: str, *patterns: str) -> str:
    for pattern in patterns:
        readings = verdicts(text, pattern)
        if readings:
            return first(readings)
    return "unsaid"


def name_liveness(text: str) -> str:
    stated = (
        r"\b(?:not (?:declared|stated|marked|said)(?: to be| as)?|without|no)"
        r" not[_ -]live\b"
    )
    named = re.sub(stated, "live", plain(text), flags=re.IGNORECASE)
    named = re.sub(r"\bnot_live(?::| is|=)? ?false\b", "live", named, flags=re.IGNORECASE)
    return re.sub(IDLE, "idle", named, flags=re.IGNORECASE)


def live_readings(text: str) -> list[bool]:
    readings: list[bool] = []
    for sentence in re.split(r"(?<=[.;?])\s+|\|", name_liveness(text)):
        if re.search(r"\blive\b", sentence, re.IGNORECASE):
            readings += [
                not negated(clause)
                for clause in clauses(sentence)
                if re.search(ASK, clause, re.IGNORECASE) and "idle" not in clause
            ]
    return readings


def go_stance(text: str) -> str:
    live = first(live_readings(text))
    if live != "unsaid":
        return live
    spoken = ". ".join(part for part in clauses(name_liveness(text)) if "idle" not in part)
    return stance(spoken, ASK, GO)


def go_passages(text: str) -> list[Passage]:
    found = passages(text)
    return [passage for passage in found if live_readings(passage.inside)] or found


def shown(found: list[Passage]) -> str:
    return " || ".join(
        f"inside: {plain(passage.inside)[:260]} / outside: {plain(passage.outside)[:260]}"
        for passage in found
    )


def told_apart(text: str) -> bool:
    bracketed = re.sub(r"\]\([^)]*\)", "]", flat(text))
    for mention in re.finditer(r"smoke", bracketed, re.IGNORECASE):
        near = bracketed[max(0, mention.start() - 450) : mention.end() + 450]
        cited = all(re.search(rf"\[[^\]]*\u00a7\s*{number}\b", near) for number in (31, 56))
        if (
            cited
            and re.search(r"\btarget|\bdeploy", near, re.IGNORECASE)
            and re.search(APART, near, re.IGNORECASE)
        ):
            return True
    return False


def opening_name(cell: str, names: set[str]) -> set[str]:
    bare = re.sub(r"^(?:/?mjolnir:|/|(?:plugins/mjolnir/)?skills/)", "", plain(cell))
    return {name for name in names if re.match(rf"{re.escape(name)}(?![\w-])", bare)}


def quoted_names(cell: str, names: set[str]) -> set[str]:
    prefix = r"`(?:/?mjolnir:|/|skills/)?"
    return {name for name in names if re.search(rf"{prefix}{re.escape(name)}/?`", cell)}


def listings(text: str, names: set[str]) -> list[set[str]]:
    found: list[set[str]] = []
    for table in re.finditer(r"(?:^[ \t]*\|.*\n?)+", text, re.MULTILINE):
        rows: list[list[str]] = [
            re.split(r"(?<!\\)\|", line)[1:-1] for line in table.group(0).splitlines()
        ]
        for index in range(max(len(row) for row in rows)):
            column: set[str] = set()
            for row in rows:
                if index < len(row):
                    column |= opening_name(row[index], names)
            found.append(column)
        for row in rows:
            if row and row[0].strip() != "54":
                found += [quoted_names(cell, names) for cell in row]
    return found


def lists_the_new_one(text: str) -> bool:
    others = {path.parent.name for path in (TOP / SKILLS).glob("*/SKILL.md")} - {NEW}
    return bool(others) and any(
        NEW in listing and 2 * len(listing & others) >= len(others)
        for listing in listings(text, others | {NEW})
    )


def opening_list(loop: str) -> list[str]:
    paragraphs: list[str] = re.split(r"\n\s*\n", loop)
    listing = next((part for part in paragraphs if part.count("\u00b7") >= 3), "")
    entries = plain(listing).split("\u00b7")
    return [entries[0]] + [re.split(r"\.\s", entry)[0] for entry in entries[1:]]


def enters(skill: str, name: str) -> bool:
    link = rf"\[`?skills/{re.escape(name)}/?`?\]\("
    return any(
        re.search(r"\benter", sentence, re.IGNORECASE) and re.search(link, sentence)
        for sentence in re.split(r"(?<=[.;])\s+", flat(skill))
    )


def self_test() -> int:
    failures = 0

    def check(label: str, held: object, detail: object = "") -> None:
        nonlocal failures
        print(f"{'ok  ' if held else 'FAIL'} {label}" + ("" if held else f": {detail}"))
        failures += not held

    loop = read(f"{SCHEMA}/03-the-loop.md")
    s32 = read(f"{SCHEMA}/35-s32-*.md")
    s33 = read(f"{SCHEMA}/36-s33-*.md")
    s41 = read(f"{SCHEMA}/44-s41-*.md")
    s51 = read(f"{SCHEMA}/54-s51-*.md")
    s63 = read(f"{SCHEMA}/70-s63-*.md")
    rulings = read("docs/divergences-and-rulings/*.md")
    ruling = "\n".join(
        line for line in rulings.splitlines() if re.match(r"\s*\|\s*54\s*\|", line)
    )
    skill = "\n\n".join(
        (read(f"{SKILLS}/{NEW}/SKILL.md"), read(f"{SKILLS}/{NEW}/references/*.md"))
    ).strip()
    accept = "\n\n".join(
        (read(f"{SKILLS}/accept/SKILL.md"), read(f"{SKILLS}/accept/references/*.md"))
    )
    deploy = read(f"{SKILLS}/deploy/SKILL.md")
    the_go = read(f"{SKILLS}/deploy/references/the-go.md")
    own_rules = {"section 63": s63, "the skill": skill}

    two_sided = {
        "The loop": loop,
        "section 32": s32,
        "section 33": s33,
        "section 41": s41,
        "section 51": s51,
        "ruling 54": ruling,
        "the accepting role": accept,
        "the deploying role": deploy,
    }
    for name, text in two_sided.items():
        found = passages(text)
        check(
            f"{name} says what holds inside a run and what holds outside one",
            found and all(plain(part.inside) and plain(part.outside) for part in found),
            shown(found) or "no passage opens with 'Inside a run of'",
        )
        check(
            f"{name} links the skill's own rules where it speaks of a run",
            found and all(re.search(r"\u00a7\s*63\b|s63-", part.inside) for part in found),
            shown(found) or "no passage opens with 'Inside a run of'",
        )

    stepping = {
        "section 32": s32,
        "section 41": s41,
        "ruling 54": ruling,
        "the accepting role": accept,
    }
    for name, text in stepping.items():
        found = [part for part in passages(text) if says(part.inside + part.outside, STEP)]
        within = {stance(part.inside, STEP_ASKED, STEP) for part in found} - {"unsaid"}
        beyond = {stance(part.outside, STEP_ASKED, STEP, ECHO) for part in found} - {"unsaid"}
        check(
            f"{name}: inside a run a failing criterion asks for no step back",
            within == {"no"}
            and not any(any(verdicts(part.inside, STEP_ASKED)) for part in found),
            shown(found) or "no passage on the step back",
        )
        check(
            f"{name}: outside a run a failing criterion asks for the step back",
            beyond == {"yes"}
            and all(all(verdicts(part.outside, STEP_ASKED)) for part in found),
            shown(found) or "no passage on the step back",
        )

    for name, text in {"section 32": s32, "section 41": s41}.items():
        found = passages(text)
        check(
            f"{name}: inside a run the fix is made under the umbrella item",
            any(any(verdicts(part.inside, UMBRELLA)) for part in found),
            shown(found),
        )
        check(
            f"{name}: outside a run no umbrella item carries the fix",
            found and not any(any(verdicts(part.outside, UMBRELLA)) for part in found),
            shown(found),
        )

    for name, text in own_rules.items():
        asked = verdicts(text, STEP_ASKED)
        check(
            f"{name} does not ask for the step back its run leaves out",
            text and (not asked or not all(asked)),
            "every statement in it asks for the step back" if text else "the text is missing",
        )
        check(
            f"{name} fixes under the umbrella item",
            any(verdicts(text, UMBRELLA)),
            "the umbrella item is not named",
        )
        live = live_readings(text)
        check(
            f"{name} does not deny the question before a deploy of a live target",
            text and (not live or any(live)),
            "it says a live target is not asked about" if text else "the text is missing",
        )

    outside_go: dict[str, str] = {}
    for name, text in {
        "section 33": s33,
        "the deploying role": deploy,
        "the deploying role's the-go.md": the_go,
    }.items():
        found = go_passages(text)
        live_said = [first(live_readings(part.inside)) for part in found]
        said = [go_stance(part.inside) for part in found]
        check(
            f"{name}: inside a run a new deploy of a live target is asked about",
            "yes" in said and "no" not in live_said,
            shown(found) or "no passage opens with 'Inside a run of'",
        )
        beyond_said = [go_stance(part.outside) for part in found]
        outside_go[name] = next((one for one in beyond_said if one != "unsaid"), "unsaid")
    check(
        "the texts on the go say the same of a deploy outside a run",
        len(set(outside_go.values()) - {"unsaid"}) == 1,
        outside_go,
    )

    found = passages(s33)
    check(
        "section 33: inside a run a target short of a role stops the run",
        any(
            says(part.inside, r"\brequires_role\b|\bshort\b|\broles?\b")
            and any(verdicts(part.inside, STOPS))
            for part in found
        ),
        shown(found),
    )

    with planted.world(not_live=False) as made:
        made.open()
        made.round([("1", planted.LOADS)])
        made.fix(deploy=False)
        _, answer = made.do("redeploy")
        check(
            "a run asks before a new deploy of a live target, as the texts say",
            answer.get("asks"),
            answer,
        )

    with planted.world(requires_role="accepted") as made:
        made.open()
        made.round([("1", planted.LOADS)])
        made.fix(deploy=False)
        status, answer = made.do("redeploy")
        check(
            "a run stops at a target short of a role, as section 33 says",
            status == 4 and config.as_blocks(answer.get("short")),
            (status, answer),
        )

    found = passages(loop)
    within_loop = plain(" ".join(part.inside for part in found)).replace(NEW, "")
    beyond_loop = plain(" ".join(part.outside for part in found)).replace(NEW, "")
    check(
        "The loop: inside a run the skill enters the other roles",
        any(verdicts(within_loop, r"\benter")),
        shown(found),
    )
    for role, pattern in {
        "accepting": r"\baccept",
        "filing": r"\bfil(?:e|es|ing)\b",
        "starting": r"\bstart",
        "deploying": r"\bdeploy",
    }.items():
        check(
            f"The loop names the {role} role among those a run enters",
            says(within_loop, pattern),
            shown(found),
        )
    check(
        "The loop: outside a run a role is entered by the person and by no skill",
        says(
            beyond_loop,
            r"\bperson\b|\byou\b|\bno (?:role|skill)\b|\bnone\b|\bnobody\b|\bnothing\b",
        ),
        shown(found),
    )
    admits = r"\b(?:admit|allow|permit|cover|authori[sz]|consent|agree)|\bgo\b|\byes\b"
    check(
        "The loop says what a start of the skill admits",
        any(
            re.search(r"\bstart", sentence, re.IGNORECASE)
            and re.search(admits, sentence, re.IGNORECASE)
            for part in found
            for sentence in re.split(r"(?<=[.;])\s+", plain(part.inside + " " + part.outside))
        ),
        shown(found),
    )
    check(
        "The loop does not let a start stand for the go of a live target",
        found and all(all(live_readings(part.inside)) for part in found),
        shown(found),
    )
    for name in ENTERED:
        check(
            f"the skill enters {name}, as The loop says",
            enters(skill, name),
            f"no sentence says enter with a link to skills/{name}/",
        )

    found = passages(s51)
    sides = [
        (
            stance(part.inside, GROUP_START, GROUP, STARTS),
            stance(part.outside, GROUP_START, GROUP, STARTS, ECHO),
        )
        for part in found
    ]
    spoken = [side for side in sides if side[0] != "unsaid"]
    check(
        "section 51: a grouping run starts on one side of a run and not on the other",
        spoken and all(set(side) == {"yes", "no"} for side in spoken),
        shown(found) or "no passage opens with 'Inside a run of'",
    )
    for name, text in own_rules.items():
        grouping = verdicts(text, GROUP_START)
        check(
            f"{name} says of a grouping run what section 51 says",
            text and spoken and (not grouping or (spoken[0][0] == "yes") in grouping),
            f"section 51 says {spoken}, {name} says {grouping}",
        )

    check(
        "README.md lists the new role in its table of roles",
        lists_the_new_one(read("README.md")),
        f"no table listing the roles has {NEW}",
    )
    check(
        "the ruling table of the skills lists the new role",
        lists_the_new_one(rulings),
        f"no table listing the skills has {NEW}",
    )
    entries = opening_list(loop)
    check(
        "The loop's opening list names the new role",
        any(
            re.search(r"\bcheck|\bverif", entry, re.IGNORECASE)
            and re.search(r"\bfix|\bdeploy|\btarget", entry, re.IGNORECASE)
            for entry in entries
        ),
        entries,
    )

    for name, text in {
        "section 63": s63,
        "the skill": skill,
        "section 41": s41,
        "The loop": loop,
        "the configuration surface": read("docs/configuration-surface/46-*.md"),
    }.items():
        check(
            f"{name} tells a target's smoke test from those of sections 31 and 56",
            told_apart(text),
            "no mention of a target's smoke test sets it beside both sections",
        )
        check(
            f"{name} does not call it the same test as either",
            text and not any(verdicts(text, SAME_TEST)),
            "it is called the same test" if text else "the text is missing",
        )

    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
