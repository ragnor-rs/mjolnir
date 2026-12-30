from __future__ import annotations

import ast
import contextlib
import functools
import io
import itertools
import json
import os
import re
import shlex
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING, Callable, Iterator, Mapping, Protocol, Sequence, TypedDict
from unittest import mock

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _exclusive as exclusive  # noqa: E402
import _leases as lease_files  # noqa: E402
import _merge_ahead_suite  # noqa: E402
import _offer as offers  # noqa: E402
import enforce  # noqa: E402
import land  # noqa: E402
import live  # noqa: E402
import performance  # noqa: E402
import rules_files  # noqa: E402
import try_it  # noqa: E402
from _done_checks import (  # noqa: E402
    ASKS, COVERS_COMMIT, COVERS_CONTENT, GATE_BUDGET, MERGE_MODE_PERSON, approval_covers,
    done_held, gate_unread,
)
from _exclusive import (  # noqa: E402
    BACKGROUND_BUDGET, GUARD_ASKS_BY, HAS_ROOM, NO_ROOM, ShellRun, _of_call, _place, _place_key,
    _process_ended, _process_space, _reserve_room, _rewrite, _run_in_shell, _tree_key,
    capacity_guard, end_background, probe_count, probe_reading, process_table, project_id,
    release, resources, resources_here, room_reading,
)
from _guard_answers import GUARD_EVENT, Reading  # noqa: E402
from _host_reads import RERUN, _run_host, host_comments  # noqa: E402
from _leases import (  # noqa: E402
    HOST_TIMEOUT, SHARED_BASE, SHOWN, STATED_FOR, _call_key, _handed_to, _publish, _read_lease,
    _removed, _resource, _run_git, _tickets, _whole, live_leases, live_tickets, occupancy,
    release_tree_places, shared_root, shared_store, shared_stores, store_for, store_key, take,
)
from _merge_record import (  # noqa: E402
    APPROVED, DONE_VOCABULARY, MERGE_QUESTION, PLAN_QUESTION, POLICY_BY, RECORD_COLUMNS,
    RECORD_MARKER, TRY_IT_CHECK, WAIVED, WRITE_UNKNOWN, answers_in, questions, record_body,
    record_rows, recorded_answer, verdicts, write_offer, write_record,
)
from _planted_hosts import A_HEAD, _Loaded, _a_config, _a_host  # noqa: E402
from _values import (  # noqa: E402
    Block, Value, as_block, as_blocks, as_list, as_text, as_texts, as_value,
)
from config import Config, STARTS_COPY  # noqa: E402
from enforce import (  # noqa: E402
    ADMIN_OVERRIDE, ALREADY_GREEN_HERE, ALREADY_RUN, BARE_CITATION, BEHIND, BEHIND_CITATION,
    BEHIND_EVENTS, BEHIND_PREFIX, BEHIND_TIMEOUT, CALL_FINISHED, CREATE_CITATION, ClaimCarrier,
    Configuration, DIRECTION_CITATION, ESCAPE_KINDS, FILING_CITATION, GUARDED_TOOL, GitResult,
    HAND_MADE_CITATION,
    HELD_NOTHING_CADENCE_CITATION, HISTORY_CITATION, LEVEL, LOCAL_PASS_CITATION,
    LOCAL_TESTS_CARRIER, MERGE_MODE_POLICY, NOTHING_CAN_RUN, NOTHING_HAS_RUN, OPERATIONAL,
    OVERRIDE_ALLOWED, PROMPT_ANSWERER, RELEASE_EVENTS, RELEASE_RUNS_CARRIER, SCENARIOS_CARRIER,
    SHARED_CHECKOUT_CITATION, SHARED_READ, THE_HOSTS_TO_RUN, TURN_ENDED, UNESTABLISHED,
    UNRECORDED_DENY, UNRECORDED_PROMPT, WAIT_REST, WORKTREE_KIND, _already_run_reading,
    _at_its_cadence, _claim, _dumps, _handed_path, _in_line, _launched_locally, _only_launched,
    _process_recorded, _this_change, behind_answer, behind_of, background_guard,
    change_is_conflicted,
    create_change_guard, guard_answer, hand_made_tree_guard, held_report, hook, host_merge_method, launched_process,
    linear_flags, main, merge_guard, prompts_for, record_process, release_answer, release_shared,
    unread_merge_guard, wait_for,
)

if TYPE_CHECKING:
    from _leases import ChangeRead, GitRun, Held, HostRun, HostRunIn, Table, TreeRead
    from enforce import Loader


class Check(Protocol):
    """The self-test's own assertion, as a group of cases is handed it."""

    def __call__(self, name: str, ok: bool, detail: str = "", /) -> None: ...


SURFACE = Path(__file__).resolve().parent.parent / "config" / "schema.md"


def _surface_text() -> str:
    """The surface's whole text, read through the one reader of its parts (`config.read_surface`)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import config  # noqa: PLC0415 -- the path is set one line up

    return config.read_surface(str(SURFACE))


# The subsections this script is the carrier for, by the anchors the code host
# would give their headings. Grammar: a heading may be reworded without touching
# this file only if its anchor survives, which is the bargain every citation of
# the surface already makes.
ARM_ANCHORS = {
    "unconfigured": "a-hook-in-a-project-that-states-no-configuration",
    "record": "what-a-hook-refuses-and-the-record-it-reads",
    "direction": "which-direction-a-guard-fails-in",
    # § 19's cadence, which is the reader's rather than this carrier's: the arm
    # below hands it the stop and sends whatever it answers.
    "cadence": "how-often-a-configuration-that-does-not-resolve-is-reported",
    "lease": "a-lease-on-an-exclusive-resource-and-the-exit-paths-that-release-it",
    "shared": "a-resource-several-projects-share-and-the-one-count-they-hold-it-to",
    "already_run": "18-the-guard-on-a-command-the-host-has-already-run",
    "guardable": "what-may-be-guarded-and-the-two-ways-a-refusal-stands-down",
    "local_pass": "the-checks-a-push-starts-run-here-before-it",
    "unchecked_push": "a-push-whose-checks-have-not-passed-here-held-at-the-call",
    "held_nothing_cadence": "how-often-an-answer-that-holds-the-call-to-nothing-is-said",
    "behind": ("a-branch-that-has-fallen-behind-its-base-and-the-two-points-it-is-"
               "reported-at"),
    "prompt": "a-merge-put-to-the-person-at-the-prompt-and-the-record-it-leaves",
    "history": "which-way-a-branchs-history-moves-held-at-the-call",
    "filing": "an-item-created-by-hand-outside-the-filing-role-held-at-the-call",
    "offer": "a-done-check-a-person-answers-holds-the-merge-before-the-ask-does",
    "bare": "a-merge-made-outside-the-finishing-roles-command-held-at-the-call",
    # § 10's rule the sentence probe `unclaimed_acts` holds the shipped skills to.
    "exclusive_acts": "what-a-role-may-do-to-what-an-exclusive-resource-covers",
}

# The carrier, and every event an arm here answers. ⛔ Held rather than assumed:
# an event that stopped being registered leaves the arm dead in every session,
# and a dead guard reports green on every act it was supposed to refuse.
CARRIER = Path(__file__).resolve().parent.parent / "hooks" / "hooks.json"
MERGE_READS = 5
MERGE_COMMIT_METHOD = "merge_commit"

# A sentence putting the merge ask in one question with a person-answered done
# check (issue 712). ⚠️ A reading of prose, so it is held by the self-test over the
# shipped skills rather than at run time, and a negation before the joining words
# reads as the rule restated rather than broken.
MERGE_ASK_WORDS = re.compile(r"merge ask|merge_now|\bask(?:s|ing|ed)? (?:for )?the merge\b",
                             re.IGNORECASE)

JOINING_WORDS = re.compile(r"\b(?:same|one|single) (?:question|ask|prompt)\b|question group|"
                           r"together|alongside|\bbeside\b|bundl\w*|at once", re.IGNORECASE)

# ⛔ Read over the few words just before the joining words, so a negation elsewhere
# in the sentence does not clear a line that bundles the two.
NEGATING_WORDS = re.compile(r"\b(?:never|not|no|nor|without)\b(?:\W+\w+){0,2}\W*$",
                            re.IGNORECASE)

TOLD_APART = re.compile(r"\boptions tell a check that was made from one that was not\b",
                        re.IGNORECASE)


def bundled_asks(text: str) -> list[str]:
    """Every sentence in `text` that puts the merge ask and a person's done check in one.

    ⛔ One is admitted, by § 7: `human_verification` alone, in a sentence saying that the options
    tell a check that was made from one that was not.
    """
    checks = [name for name in questions(vocabulary=DONE_VOCABULARY) if name in questions()]
    found: list[str] = []
    paragraphs: list[str] = re.split(r"\n\s*\n", text)
    for paragraph in paragraphs:
        sentences: list[str] = re.split(r"(?<=[.!?])\s+", " ".join(paragraph.split()))
        for sentence in sentences:
            joined = JOINING_WORDS.search(sentence)
            if TOLD_APART.search(sentence) and not any(
                    name in sentence for name in checks if name != TRY_IT_CHECK):
                continue
            if (joined and MERGE_ASK_WORDS.search(sentence)
                    and any(name in sentence for name in checks)
                    and not NEGATING_WORDS.search(sentence[:joined.start()])):
                found.append(sentence)
    return found


def bundled_skill_lines() -> list[str]:
    """`bundled_asks` over every skill, reference and agent file this plugin ships."""
    plugin = Path(__file__).resolve().parent.parent
    found: list[str] = []
    for path in sorted([*plugin.glob("skills/**/*.md"), *plugin.glob("agents/*.md")]):
        found.extend(f"{path.relative_to(plugin)}: {sentence}"
                     for sentence in bundled_asks(path.read_text(encoding="utf-8")))
    return found


# § The loop → A question that can end the work is put alone, and before the rest (#876): a
# sentence joining such a question to one that has a subject only if the work goes on.
# ⚠️ A reading of prose, held by the self-test over the shipped text and never at run time.
ENDING_WORDS = re.compile(
    r"\bgo\?|\b(?:releas|keep|abandon)\w* (?:\w+ ){0,2}claim\b|\btak\w* (?:\w+ ){0,2}over\b|"
    r"\bclaim (?:question|ask)\b|\btake-?over\b|\bbuilt (?:check|finding|step|question)\b|"
    r"\b(?:the|a|its) go (?:of|on|for)\b|\bapproach (?:ask|go|question)\b|\bexempt\w*|"
    r"\bgate'?s? (?:\w+ )?outcomes?\b|\boutcomes of the gate\b|\bburn-down\b|"
    r"\bcontract (?:ask|question|to the person)\b|"
    r"\b(?:fit|duplicate) (?:ask|gate|question|check)\b|\bend(?:s|ing)? the work\b",
    re.IGNORECASE)

DEPENDENT_WORDS = re.compile(
    r"\bthe split\b|\bhow (?:to do )?the work\b|\bscope\b|\bdesign questions?\b|"
    r"\b(?:other|remaining) (?:questions?|ones)\b|\brest of the questions\b", re.IGNORECASE)

ENDING_JOIN = re.compile(
    r"\b(?:same|one|single) (?:question|ask|prompt|call|confirmation)\b|question group|"
    r"\btogether (?:with|in)\b|\balongside\b|\bbundl\w*", re.IGNORECASE)

# ⛔ Only a sentence about asking is read, so an instruction to act is never one.
ASKING_WORDS = re.compile(r"\b(?:ask|put|question|confirm|prompt)\w*", re.IGNORECASE)
APART_WORDS = re.compile(r"\b(?:alone|on its own|of its own|by itself)\b", re.IGNORECASE)

# A bullet whose question is named only as `the question` takes its subject from the file's title.
UNNAMED_SUBJECT = re.compile(r"\bthe question\b", re.IGNORECASE)


def bundled_endings(text: str) -> list[str]:
    """Every sentence in `text` that joins a question that can end the work to one depending on it.

    A joining phrase is cleared by a negation just before it, or by the ending question having
    been put apart earlier in the sentence, unless that is itself negated.
    """
    def cleared(before: str) -> bool:
        return bool(NEGATING_WORDS.search(before)) or any(
            not NEGATING_WORDS.search(before[:apart.start()])
            for apart in APART_WORDS.finditer(before))

    titled = re.search(r"^# (.+)$", text, re.MULTILINE)
    title = titled.group(1) if titled else ""
    found: list[str] = []
    paragraphs: list[str] = re.split(r"\n\s*\n|\n(?=\s*[-*] )", text)
    for paragraph in paragraphs:
        sentences: list[str] = re.split(r"(?<=[.!?])\s+", " ".join(paragraph.split()))
        for sentence in sentences:
            subject = f"{sentence} {title}" if UNNAMED_SUBJECT.search(sentence) else sentence
            if not (ENDING_WORDS.search(subject) and DEPENDENT_WORDS.search(sentence)
                    and ASKING_WORDS.search(sentence)):
                continue
            if any(not cleared(sentence[:joined.start()])
                   for joined in ENDING_JOIN.finditer(sentence)):
                found.append(sentence)
    return found


def script_strings(source: str) -> list[str]:
    """Every string a script carries, an f-string's fixed parts read as one."""
    tree = ast.parse(source)
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            found.append("…".join(part.value for part in node.values
                                  if isinstance(part, ast.Constant)
                                  and isinstance(part.value, str)))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            found.append(node.value)
    return found


def bundled_ending_lines(plugin: Path | None = None) -> list[str]:
    """`bundled_endings` over every skill, reference and agent, and every script's strings.

    ⛔ This file alone is left out, by its exact path: its suite holds the planted sentences.
    """
    here = Path(__file__).resolve()
    root = plugin if plugin is not None else here.parent.parent
    found: list[str] = []
    for path in sorted([*root.glob("skills/**/*.md"), *root.glob("agents/*.md")]):
        found.extend(f"{path.relative_to(root)}: {sentence}"
                     for sentence in bundled_endings(path.read_text(encoding="utf-8")))
    for path in sorted(root.glob("scripts/**/*.py")):
        if path.resolve() == here:
            continue
        for value in script_strings(path.read_text(encoding="utf-8")):
            found.extend(f"{path.relative_to(root)}: {sentence}"
                         for sentence in bundled_endings(value))
    return found


# § 53 → The running change as the role found it: a step the session is refused is put to the
# person on its own, never inside a person-answered check's question (#732).
SETUP_WORDS = re.compile(
    r"\b(?:re)?start(?:ing)?\b|\b(?:bring|stand|spin)(?:ing)? (?:\w+ )?up\b|"
    r"\brebuild(?:ing)?\b|\breset(?:ting)?\b|\b(?:re)?launch(?:ing)?\b|\brepair(?:ing)?\b|"
    r"\breinstall(?:ing)?\b",
    re.IGNORECASE)

FOLDING_WORDS = re.compile(
    r"\b(?:in|inside|within|into|part of) (?:the|its|that|this|one) "
    r"(?:`[^`]+` |check'?s? )?question\b|\bfold(?:s|ed|ing)?\b|"
    r"(?P<sequence>\b(?:and|then) (?:then )?(?:check|verify|look at|confirm|answer)\b)",
    re.IGNORECASE)


def folded_steps(text: str) -> list[str]:
    """Every sentence in `text` that folds a setup step into a person-answered check's question.

    A sentence naming such a check and a setup act, with a folding phrase no negation stands
    within a few words before in its own clause -- the shape `bundled_asks` reads for the merge
    ask. Every fold in the sentence is read, so a negated one does not clear a later one; a
    sequencing phrase folds only after a setup act in the same clause.
    """
    checks = [name for name in questions(vocabulary=DONE_VOCABULARY) if name in questions()]
    found: list[str] = []
    paragraphs: list[str] = re.split(r"\n\s*\n", text)
    for paragraph in paragraphs:
        sentences: list[str] = re.split(r"(?<=[.!?])\s+", " ".join(paragraph.split()))
        for sentence in sentences:
            if not (SETUP_WORDS.search(sentence) and any(name in sentence for name in checks)):
                continue
            for folded in FOLDING_WORDS.finditer(sentence):
                before = sentence[:folded.start()]
                clause = before[max(before.rfind(";"), before.rfind(":")) + 1:]
                if NEGATING_WORDS.search(clause):
                    continue
                if folded.start("sequence") >= 0 and not SETUP_WORDS.search(clause):
                    continue
                found.append(sentence)
                break
    return found


def folded_skill_lines() -> list[str]:
    """`folded_steps` over every skill, reference and agent file this plugin ships."""
    return _shipped_lines(folded_steps)


def _shipped_lines(probe: Callable[[str], list[str]]) -> list[str]:
    """`probe` over every skill, reference and agent file this plugin ships."""
    plugin = Path(__file__).resolve().parent.parent
    found: list[str] = []
    for path in sorted([*plugin.glob("skills/**/*.md"), *plugin.glob("agents/*.md")]):
        found.extend(f"{path.relative_to(plugin)}: {sentence}"
                     for sentence in probe(path.read_text(encoding="utf-8")))
    return found


def _sentences(text: str) -> list[str]:
    """Every sentence of `text`, paragraph by paragraph, its whitespace folded."""
    found: list[str] = []
    paragraphs: list[str] = re.split(r"\n\s*\n", text)
    for paragraph in paragraphs:
        sentences: list[str] = re.split(r"(?<=[.!?])\s+", " ".join(paragraph.split()))
        found.extend(sentences)
    return found


def _unnegated(sentence: str, act: re.Match[str], beside: re.Pattern[str] | None = None) -> bool:
    """No negation stands within a few words before `act` in its own clause.

    `beside` is a phrase the probe keys on that carries a negating word of its own (`no
    target`), set aside before the clause is read so it does not read as negating the act.
    """
    before = sentence[:act.start()]
    clause = before[max(before.rfind(";"), before.rfind(":"), before.rfind(","),
                        before.rfind("—")) + 1:]
    if beside is not None:
        clause = beside.sub(" ", clause)
    return not CLAUSE_NEGATING_WORDS.search(clause)


# A negation a few words before the act in its clause: wider than `NEGATING_WORDS`, since an
# act is often the object of the negated verb ("never run against a launch").
CLAUSE_NEGATING_WORDS = re.compile(
    r"\b(?:never|not|no|nor|without|nothing)\b(?:\W+\w+){0,4}\W*$", re.IGNORECASE)

# § 53's `none` arm (#818): with no try-it target, no role stands the change up for
# `human_verification`, nor at the person's request. ⚠️ A reading of prose, held by the
# self-test over the shipped skills, as `folded_steps` is.
NO_TARGET_WORDS = re.compile(
    r"\bno (?:try-it )?target\b|`try_it\.target`(?: is)? (?:`none`|unset|unstated)|"
    r"\bunder `none`|\bwith `none`|`try_it\.target: none`",
    re.IGNORECASE)

STAND_UP_WORDS = re.compile(
    r"\b(?:stand|bring|spin)(?:s|ing)? (?:(?:it|them|the|this|that|its|a|\w+'s) )?"
    r"(?:\w+ )?up\b|\blaunch(?:es|ed|ing)?\b|"
    r"\b(?:re)?start(?:s|ed|ing)? (?:(?:the|this|that|its|a|their|\w+'s) )?(?:\w+ )?"
    r"(?:stack|target|services?|containers?|change|app|application)\b|"
    r"\brun(?:s|ning)? the (?:\w+ )?(?:stack|app|application)\b",
    re.IGNORECASE)


def composed_launches(text: str) -> list[str]:
    """Every sentence in `text` that, with no try-it target, has a role stand the change up.

    A sentence stating the `none` arm and a stand-up act no negation stands within a few words
    before in its own clause (`schema.md § 53`, the `none` arm).
    """
    return [
        sentence for sentence in _sentences(text)
        if NO_TARGET_WORDS.search(sentence)
        and any(_unnegated(sentence, act, NO_TARGET_WORDS)
                for act in STAND_UP_WORDS.finditer(sentence))
    ]


def composed_launch_lines() -> list[str]:
    """`composed_launches` over every skill, reference and agent file this plugin ships."""
    return _shipped_lines(composed_launches)


# `schema.md § 10`, what a role does to what an exclusive resource covers (#818): nothing
# such a resource covers is stopped, paused or started outside a call its `claimed_by`
# matches. A sentence handing the step to the person is § 53's refused-step route, read there.
RESOURCE_ACT_WORDS = re.compile(
    r"\b(?:stop|pause|kill|restart|start|tear(?:s|ing)? down|bring(?:s|ing)? down)"
    r"(?:s|ped|ping|ed|ing)?\s+"
    r"(?:(?:the|its|this|that|a|an|every|each|any|another|other|shared|own|main|standing)\s+)"
    r"{0,4}(?:[\w'-]+\s+)?"
    r"(?:stacks?|containers?|services?|daemons?|exclusive resources?)\b",
    re.IGNORECASE)

CLAIMING_WORDS = re.compile(
    r"claimed_by|\bclaiming (?:call|command)\b|`enforce\.py held`", re.IGNORECASE)

HANDED_OVER_WORDS = re.compile(
    r"\b(?:put|handed|hand(?:s|ed)? over|given) to the person\b", re.IGNORECASE)

# Where one act ends and the next begins: a claiming call names the act in its own clause.
ACT_BOUNDARY = re.compile(r"[;:,—]|\b(?:and|then|before|after|once)\b", re.IGNORECASE)


def unclaimed_acts(text: str) -> list[str]:
    """Every sentence in `text` directing a stop, pause or start of what a resource covers
    outside a claiming call.

    Each act is read in its own clause: no negation within a few words before it, and no
    claiming call named in that clause. A claiming call beside another act claims nothing for
    this one. The one act read as a step handed over rather than taken is a gerund (`such as
    starting a stopped stack`) in a sentence putting that step to the person, which is § 53's
    refused-step route.
    """
    found: list[str] = []
    for sentence in _sentences(text):
        handed = bool(HANDED_OVER_WORDS.search(sentence))
        for act in RESOURCE_ACT_WORDS.finditer(sentence):
            if not _unnegated(sentence, act):
                continue
            if handed and act.group(0).split()[0].lower().endswith("ing"):
                continue
            ends = [m.start() for m in ACT_BOUNDARY.finditer(sentence, act.end())]
            starts = [m.end() for m in ACT_BOUNDARY.finditer(sentence, 0, act.start())]
            clause = sentence[max(starts, default=0):min(ends, default=len(sentence))]
            if not CLAIMING_WORDS.search(clause):
                found.append(sentence)
                break
    return found


def unclaimed_act_lines() -> list[str]:
    """`unclaimed_acts` over every skill, reference and agent file this plugin ships."""
    return _shipped_lines(unclaimed_acts)


def already_run_guard(config: Configuration, command: str, *, host: HostRunIn | None = None,
                      probe: ShellRun | None = None,
                      environment: Mapping[str, str] | None = None,
                      code: TreeRead | None = None, cwd: str | None = None,
                      session: str | None = None, change: ChangeRead | None = None) -> Block:
    """§ 18's answer for one call, said to a session as often as the surface states.

    ⛔ **A refusal is returned every time, untouched.** What has a cadence is the
    answer that holds the call to nothing: it asks nothing of anyone, so it is
    said where it is first given and again where it changes, and otherwise the
    call proceeds with nothing said (§ 18 → How often an answer that holds the
    call to nothing is said).

    ⚠️ The two halves below in one call, for a caller nothing else answers
    beside. `_resolved_answer` takes them apart, because an arm after this one
    may refuse the call and the answer is then never sent.
    """
    answered, standing = _already_run_reading(config, command, host=host, probe=probe,
                                              environment=environment, code=code, cwd=cwd,
                                              change=change)
    return _at_its_cadence(answered, standing, session)


def _anchor(heading: str) -> str:
    text = heading.strip().lower().replace("`", "")
    text = re.sub(r"[^\w\s-]", "", text)
    return text.replace(" ", "-")


def check_the_surface_still_states_this(text: str) -> list[str]:
    """Every subsection this script is the carrier for is still there, by anchor."""
    anchors = {
        _anchor(line.lstrip("#").strip())
        for line in text.splitlines()
        if line.startswith("#")
    }
    problems: list[str] = []
    for arm, slug in sorted(ARM_ANCHORS.items()):
        if slug not in anchors:
            problems.append(
                f"the `{arm}` rule cites `{slug}`, which is not a heading of the surface. "
                "Either the subsection was reworded or the rule it holds is gone."
            )
    return problems


OFFER_RULE = ("put in one question only where its options tell a check that was made from one that "
              "was not")


def offer_rule_stated(text: str) -> str:
    whole = " ".join(text.replace("*", "").split()).count(OFFER_RULE)
    lines = text.splitlines()
    starts = [at for at, line in enumerate(lines) if line.startswith("#")]
    unit = next(("\n".join(lines[at:end]) for at, end in zip(starts, starts[1:] + [len(lines)])
                 if _anchor(lines[at].lstrip("#").strip()) == ARM_ANCHORS["offer"]), "")
    inside = " ".join(unit.replace("*", "").split()).count(OFFER_RULE)
    if whole == inside == 1:
        return ""
    return f"stated {whole} time(s) on the surface, {inside} of them under #{ARM_ANCHORS['offer']}"


def check_the_shared_exception_is_stated(text: str) -> list[str]:
    """§ 7 says two repositories never share a place only beside the resource that is shared."""
    inside, body = False, []
    for line in text.splitlines():
        if line.startswith("#"):
            inside = _anchor(line.lstrip("#").strip()) == ARM_ANCHORS["lease"]
        elif inside:
            body.append(line)
    said = [" ".join(part.split()) for part in "\n".join(body).split("\n\n")]
    ruled = [part for part in said if "never share a place" in part]
    if not ruled:
        return ["the lease subsection no longer says when two repositories share a place."]
    return ["the lease subsection says two repositories never share a place and does not "
            "except a resource stating `shared_as`." for part in ruled if "`shared_as`" not in part]


def check_a_call_holds_its_own_place(text: str) -> list[str]:
    inside, body = False, []
    for line in text.splitlines():
        if line.startswith("#"):
            inside = _anchor(line.lstrip("#").strip()) == ARM_ANCHORS["lease"]
        elif inside:
            body.append(line)
    said = " ".join(" ".join(body).split())
    problems = [
        f"the lease subsection says {words!r} without limiting it to `subject: tree`."
        for words in ("takes no second", "is not asked about")
        for one in re.split(r"(?<=[.]) ", said) if words in one and "`subject: tree`" not in one
    ]
    if "the same command run beside itself" not in said:
        problems.append("the lease subsection does not say that the same command run beside "
                        "itself holds a place of its own.")
    if "each invocation holds and releases its own, identical commands included" not in " ".join(
            text.split()):
        problems.append("`subject` does not say that identical commands each hold their own.")
    return problems


def check_every_exit_is_held(text: str, mapped: dict[str, str]) -> list[str]:
    """§ 7's exit table and the events mapped here name the same exits.

    ⛔ Both directions: a row naming an event nothing maps is an exit that holds
    its place until the next sweep, and a mapped event no row names is a release
    the surface does not state. A row with no event is the stated expiry case
    and only that.
    """
    rows: list[list[str]] = []
    inside = False
    for line in text.splitlines():
        if line.startswith("#"):
            inside = _anchor(line.lstrip("#").strip()) == ARM_ANCHORS["lease"]
        elif inside and line.startswith("|"):
            rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    rows = rows[2:]
    if not rows:
        return ["the lease subsection states no exit table, so no exit is held to anything."]
    problems: list[str] = []
    named: set[str] = set()
    for row in rows:
        if len(row) != 3:
            problems.append(f"the exit {row[0]!r} does not state what releases it and the "
                            "events registered for it.")
            continue
        events: list[str] = re.findall(r"`([^`]+)`", row[2])
        named.update(events)
        if not events and (row[2] != "none" or "`background_end`" not in row[1]
                           or "expiry" not in row[1]):
            problems.append(f"the exit {row[0]!r} names no event and is not the backgrounded case.")
        for event in events:
            if event not in mapped:
                problems.append(f"the exit {row[0]!r} is released on {event}, which no release "
                                "arm maps.")
    for event in sorted(set(mapped) - named):
        problems.append(f"{event} releases a place here and no exit of the surface names it.")
    return problems


def check_the_carrier_still_calls_this(text: str) -> list[str]:
    """`hooks.json` still registers this file on the guard event and on every release event.

    ⛔ Every event rather than one: a release event that stopped being registered
    leaks a place on exactly the exit path it covered, and the leak is invisible
    until a cap is pinned with nothing running.
    """
    try:
        parsed: object = json.loads(text)
    except json.JSONDecodeError as error:
        return [f"{CARRIER.name} is not readable as JSON ({error}), so nothing calls this."]
    hooks = as_block(as_block(as_value(parsed)).get("hooks"))
    mine = Path(enforce.__file__).name
    problems: list[str] = []
    for event in [GUARD_EVENT, *sorted(RELEASE_EVENTS)]:
        called: Block | None = None
        for group in as_blocks(hooks.get(event)):
            for item in as_blocks(group.get("hooks")):
                named = " ".join([str(item.get("command") or "")]
                                 + [str(a) for a in as_list(item.get("args"))])
                if mine in named:
                    called = group
        if called is None:
            problems.append(
                f"{CARRIER.name} registers no {event} hook calling {mine}, so whatever that "
                "event covers is covered by nothing."
            )
            continue
        if event == GUARD_EVENT or RELEASE_EVENTS.get(event) == "call":
            matcher = called.get("matcher") or ""
            if GUARDED_TOOL not in str(matcher):

                problems.append(
                    f"{CARRIER.name} calls {mine} on {event} with matcher {matcher!r}, which "
                    f"does not select the one tool a place is held by a call of."
                )
    return problems


A_REPO = "/a-repo"


def _a_config_at_kind(kind: str, root: str) -> _Loaded:
    """`_a_config` stating a branch model kind, at a code root."""
    loaded = _a_config([], root=root)
    as_block(loaded.data["branch_model"])["kind"] = kind
    return loaded


def _a_resource(**overrides: Value) -> Block:
    entry: Block = {
        "name": "a-held-thing",
        "cap": 2,
        "subject": "call",
        "claimed_by": "a-claiming-command",
        "probe": None,
        "ttl": 600,
    }
    entry.update(overrides)
    return entry


A_LATER_HEAD = "b" * 40


def _a_diff(added: str = "+a line", at: int = 1, blob: str = "1111111") -> str:
    return (f"diff --git a/a-file b/a-file\nindex {blob}..2222222 100644\n--- a/a-file\n"
            f"+++ b/a-file\n@@ -{at},2 +{at},3 @@ a heading\n a kept line\n{added}\n a last line\n")


def _a_git(branch: str | None = "a-base", remotes: Sequence[str] = ("a-remote",),
           defaults: dict[str, str] | None = None,
           commits: dict[str, str] | None = None, merges: str | None = "",
           covers: Sequence[str] = (), shared: bool | None = None) -> GitRun:
    """A stand-in for the local repository, answering the reads a local merge makes.

    `merges` is what a read of the commits with two parents prints: none by
    default, and None where that read fails. A span excluding one of `covers`
    finds none, as a merge commit that ref already holds is not new to it.

    ⛔ Placeholder names: `a-base` is what the remote records as its default, and
    nothing here names a branch any project has. `shared` is whether the
    directory is the main working tree, and None where that read fails.
    """
    known = {"a-remote": "a-base"} if defaults is None else defaults
    held = {} if commits is None else commits

    def run(_directory: str, args: list[str]) -> tuple[int, str]:
        if args == SHARED_READ:
            if shared is None:
                return 1, ""
            return 0, ("false\n/a-repo/.git\n/a-repo/.git" if shared
                       else "false\n/a-repo/.git/worktrees/a-tree\n/a-repo/.git")
        if args == ["symbolic-ref", "--short", "-q", "HEAD"]:
            return (0, branch) if branch else (1, "")
        if args == ["remote"]:
            return 0, "\n".join(remotes)
        if args[:3] == ["symbolic-ref", "--short", "-q"]:
            remote = args[-1].split("/")[2]
            return (0, f"{remote}/{known[remote]}") if remote in known else (1, "")
        if args[:3] == ["rev-parse", "--verify", "-q"]:
            ref = args[-1].removesuffix("^{commit}")
            return (0, held[ref]) if ref in held else (1, "")
        if args[0] == "rev-list":
            if any(f"^{ref}" in args for ref in covers):
                return 0, ""
            return (0, merges) if merges is not None else (1, "")
        if args[0] == "for-each-ref":
            return 0, "\n".join(ref for ref in held if ref.startswith(args[-1]))
        return 1, ""

    return run


# ⛔ Placeholder names throughout, as `host_checks.py`'s fixtures are: a workflow
# name, a command or a path belonging to a project is a fact this toolkit must not
# carry, and a fixture is where one would arrive unnoticed.
A_MIRRORED_RUN: list[Value] = [{
    "workflow": "A workflow",
    "mirrors": "a-mirrored-command",
    "triggers": "pull_request -> *",
}]

A_MIRRORED_JOB: list[Value] = [{
    "workflow": "A workflow",
    "triggers": "pull_request -> *",
    "jobs": [{"job": "a-job", "mirrors": "a-mirrored-command"}],
}]

# § 1's case as this guard meets it: one command name in two package
# roots, each mirrored by a workflow of its own, and only one of the two with a
# run for this commit. ⚠️ `a-root-that-has-run` is the root whose workflow the
# fixtures below give a run -- the name says which arm it is for and nothing
# about any project.
TWO_PACKAGE_ROOTS: Block = {
    "a-root-that-has-run": {"path": "a-package-root"},
    "a-root-that-has-not": {"path": "another-package-root"},
}

ONE_COMMAND_IN_TWO_ROOTS: list[Value] = [
    {
        "workflow": "A workflow",
        "mirrors": "a-mirrored-command",
        "command_root": "a-root-that-has-run",
        "triggers": "pull_request -> *",
    },
    {
        "workflow": "Another workflow",
        "mirrors": "a-mirrored-command",
        "command_root": "a-root-that-has-not",
        "triggers": "pull_request -> *",
    },
]

# And the other half of § 1: a root reached through a form, where the call's own
# text is what tells it apart and no directory is asked about.
A_ROOT_REACHED_THROUGH_A_FORM: Block = {
    "a-root-reached-through-a-form": {"invoke": "a-wrapper <command>"},
}

A_FORM_MIRRORED_RUN: list[Value] = [{
    "workflow": "A workflow",
    "mirrors": "a-mirrored-command",
    "command_root": "a-root-reached-through-a-form",
    "triggers": "pull_request -> *",
}]


def _two_code_roots_with_suites(where: Path) -> Config:
    import yaml  # noqa: PLC0415 -- a fixture's dependency, not the arm's
    import config as reader  # noqa: PLC0415 -- the path is set by the caller

    roots: Block = {}
    for name in ("first", "second"):
        (where / name).mkdir(parents=True)
        roots[name] = {"path": str(where / name), "host": {
            "repo": f"an-owner/{name}", "run_checks_locally": False,
            "checks": [{"workflow": f"Suite {name}", "mirrors": f"a-runner {name}",
                        "triggers": "pull_request -> *"}]}}
    with open(SURFACE.parent / "examples" / "github-issues.yaml", encoding="utf-8") as handle:
        loaded: object = yaml.safe_load(handle)
    data = as_block(as_value(loaded))
    as_block(data["roots"])["code"] = roots
    for key in ("repo", "checks"):
        as_block(data["host"]).pop(key, None)
    data["checks_local"] = []
    as_block(data["work_item"])["code_root"] = {
        "carrier": "none", "absent_reason": "the fixture reads no item"}
    data["test_tiers"] = {"carrier": "list", "tiers": [
        {"tier": "unit", "needs": [], "started": "automatic", "selects": "a criterion",
         "workflow": f"Suite {name}"} for name in roots]}
    return reader.load_text(yaml.safe_dump(data), str(where), check_paths=False)


def _a_project(checks: Value, never_guard: list[str] | None = None,
               escape: str | None = None, operational_when: str | None = None,
               repo: str = "an-owner/a-repository", command_roots: Value = None,
               unguarded_when_set: list[str] | None = None, root: str = ".",
               run_checks_locally: bool = False, test_tiers: Value = None,
               resources_stated: Value = None) -> Config:
    """A loadable configuration carrying this facet and this guard's own keys.

    ⛔ Built from an example and loaded through the shared reader rather than
    hand-written here, for the reason `host_checks.py` builds its fixtures that
    way: the records this arm reads are the reader's own walk of § 2, so a plant
    assembling them by hand would assert the plant.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import yaml  # noqa: PLC0415 -- a fixture's dependency, not the arm's
    import config as reader  # noqa: PLC0415 -- the path is set two lines up

    with open(SURFACE.parent / "examples" / "github-issues.yaml", encoding="utf-8") as handle:
        loaded: object = yaml.safe_load(handle)
    data = as_block(as_value(loaded))
    host = as_block(data["host"])
    host["repo"] = repo
    host["checks"] = checks
    host["run_checks_locally"] = run_checks_locally
    # § 1's command roots, absent by default: the example states none, which is
    # the shape every other arm of this suite was written against and the one
    # that has to keep answering identically.
    if command_roots is not None:
        data[reader.COMMAND_ROOTS] = command_roots
    # § 17's collision refusal reads `host.checks`, so the example's own local
    # list is cleared rather than left to collide with a planted entry.
    data["checks_local"] = []
    if test_tiers is not None:
        data["test_tiers"] = test_tiers
    else:
        as_block(data.get("test_tiers")).pop("at_release", None)
    if resources_stated is not None:
        as_block(data["branch_model"])["exclusive_resources"] = resources_stated
    named: list[Value] = list(never_guard or [])
    stated: Block = {"never_guard": named}
    if escape is not None:
        stated["escape"] = escape
    if operational_when is not None:
        stated["operational_when"] = operational_when
    if unguarded_when_set is not None:
        unguarded: list[Value] = list(unguarded_when_set)
        stated["unguarded_when_set"] = unguarded
    data["already_run"] = stated
    return reader.load_text(yaml.safe_dump(data), root, check_paths=False)


class _HostAnswers(TypedDict, total=False):
    """What `_a_host` may be told to answer differently, by its own keywords."""

    code: int
    number: int | None
    head: str | None


class _AlreadyArgs(TypedDict, total=False):
    """The stand-ins an already-run plant may be handed in place of the defaults."""

    tree: TreeRead
    runs: list[Value]
    change: ChangeRead


def _registered_timeout(event: str) -> Value:
    """The timeout `hooks.json` registers this file's hook with on one event."""
    loaded: object = json.loads(CARRIER.read_text(encoding="utf-8"))
    return next(
        hook_entry["timeout"]
        for group in as_blocks(as_block(as_block(as_value(loaded))["hooks"])[event])
        for hook_entry in as_blocks(group["hooks"])
        if Path(enforce.__file__).name in " ".join(as_texts(hook_entry.get("args")))
    )


def _no_reading(_where: str, /, *,
                load: Loader | None = None) -> tuple[str | None, int | None, str]:
    """A base reading that answers nothing, for a plant asserting the other arms."""
    return None, None, ""


def _record_base(tree: str, branch: str, base: str) -> None:

    """Record the base a claim cut `tree`'s branch from, through the claim carrier."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import _git_refs as git_refs  # noqa: PLC0415 -- the path is set one line up

    git_refs.record_base(tree, branch, base)


def _a_run(workflow: str = "A workflow", status: str = "completed",

           conclusion: str | None = "success") -> Block:
    return {
        "databaseId": 1,
        "workflowName": workflow,
        "status": status,
        "conclusion": conclusion,
    }


# A run that genuinely ran: one job, finished, with a step behind it. ⛔ The
# default rather than an empty job list, and the review that reproduced the
# defect is why: with no jobs the fixtures asserted a refusal on a run that had
# executed nothing, which is the state § 2's third precondition exists to catch.
A_JOB_THAT_RAN: list[Value] = [
    {"name": "a-job", "status": "completed", "steps": [{"name": "a-step"}]}
]


def _a_host_making(runs: list[Value] | None = None, jobs: list[Value] | None = None,
                   mergeable: str | None = None, code: int = 0,
                   merge_status: str | None = None,
                   refused: dict[str, str] | None = None) -> HostRunIn:
    """A stand-in for the host, answering the three reads this guard makes.

    `refused` maps a read -- `run list`, `run view`, `pr view` -- to what the client
    prints when the host refuses it, which it then answers with exit 1.
    """

    def run(args: list[str], _root: str, _timeout: int) -> tuple[int, str]:
        if code:
            return code, ""
        printed = (refused or {}).get(" ".join(args[:2]))
        if printed is not None:
            return 1, printed
        if args[:2] == ["run", "list"]:
            return 0, _dumps(runs if runs is not None else [])
        if args[:2] == ["run", "view"]:
            return 0, _dumps({"jobs": jobs if jobs is not None else A_JOB_THAT_RAN})
        if args[:2] == ["pr", "view"]:
            # ⚠️ Non-zero, with the client's own line, is a branch with no change
            # open on it, which is the ordinary state and not a failure to
            # establish anything.
            if mergeable is None:
                return 1, 'no pull requests found for branch "a-branch"'
            view: Block = {"mergeable": mergeable}
            if merge_status is not None:
                view["mergeStateStatus"] = merge_status
            return 0, _dumps(view)
        return 1, ""

    return run


def _a_tree(head: str = "a-commit-in-the-tree", dirty: bool = False,
            unread: str | None = None) -> TreeRead:
    def read(_root: str) -> tuple[str, bool, str | None]:
        return head, dirty, unread

    return read


def _a_change(branch: str = "a-branch", base: str = "a-base",
              paths: Sequence[str] = ("a-file",), unread: str | None = None) -> ChangeRead:
    """The change a tree is pushed as, answered without a repository behind it."""
    def read(_root: str) -> tuple[str, str, list[str], str | None]:
        return branch, base, list(paths), unread

    return read


# A change the plants' workflows reach: they trigger on every change against any base.
A_CHANGE_IT_REACHES = _a_change()

# And one they do not: a tree standing on its base, pushed straight to it, which no
# `pull_request` trigger fires on. ⚠️ The default for every plant written before
# § 18 read the change, so each still asks what it asked — the answer where no run
# reaches the change.
A_CHANGE_NOTHING_WATCHES = _a_change(branch="a-base", base="a-base")


def _a_probe(count: int | None = 0, code: int = 0, prints: str | None = None) -> ShellRun:
    def run(_command: str, _root: str | Path, _timeout: float,
            _told: dict[str, str] | None = None) -> tuple[int, str]:
        if prints is not None:
            return code, prints
        return code, "" if count is None else f"{count}\n"

    return run


def _a_root(where: Path, states: str | None) -> str:
    """A project root stating this configuration, or stating none at all.

    ⛔ Written at the reader's own `CONFIG_PATH` rather than at a path spelled
    out here: a fixture built against a literal would stay green after that path
    moved, while every live hook went silent in every project.
    """
    where.mkdir(parents=True, exist_ok=True)
    if states is not None:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import config as reader  # noqa: PLC0415 -- the path is set one line up

        stated = where / reader.CONFIG_PATH
        stated.parent.mkdir(parents=True, exist_ok=True)
        stated.write_text(states, encoding="utf-8")
    return str(where)


def _in(root: str | Path, *args: str) -> str:
    """A fixture's own git, which raises rather than returning a bad fixture quietly."""
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    if proc.returncode != 0:
        raise AssertionError(
            f"the fixture's `git {' '.join(args)}` failed in {root}: "
            f"{proc.stderr.strip() or proc.stdout.strip()}"
        )
    return proc.stdout.strip()


def _a_commit(root: str | Path, name: str, text: str = "a line\n") -> None:
    (Path(root) / name).write_text(text, encoding="utf-8")
    _in(root, "add", name)
    _in(root, "commit", "--quiet", "-m", f"add {name}")


def _a_published_base(where: Path, branch: str = "a-branch") -> tuple[str, str, str]:
    """(a bare repository standing in for the host, a clone that moves the base, a tree).

    ⛔ **Real repositories and no stand-in anywhere in this arm**, which is the
    one thing the rewritten-base plant below cannot be asserted without: what is
    in question is what git itself says about a base whose hashes changed, and a
    fake would assert the fake's own idea of a patch.

    ⚠️ The integration branch is named explicitly, for the reason the claim
    carrier's own fixture names it: a bare repository's `HEAD` follows this
    machine's default branch name, and a clone of one whose `HEAD` points at a
    ref nothing created has no local integration branch at all.
    """
    # ⚠️ Resolved, and the suite's assertions compare against these: the answer
    # names the tree as git reports it, and the temporary directory this is built
    # under is reached through a symlink on one of the two platforms measured --
    # so a path taken straight from the fixture matches nothing in the report.
    where = where.resolve()
    origin = where / "origin.git"
    subprocess.run(
        ["git", "init", "--quiet", "--bare", "--initial-branch=main", str(origin)], check=True
    )
    seed = where / "a-clone-that-moves-the-base"
    # ⚠️ Captured rather than discarded: a clone of a repository with no commits
    # warns on stderr, which `--quiet` does not cover, and a clone that genuinely
    # fails must still be able to say why.
    subprocess.run(["git", "clone", "--quiet", str(origin), str(seed)],
                   capture_output=True, text=True, check=True)
    for key, value in (("user.email", "a@seed"), ("user.name", "A Seed")):
        _in(seed, "config", key, value)
    _a_commit(seed, "base.txt")
    _in(seed, "branch", "-M", "main")
    _in(seed, "push", "--quiet", "origin", "main")

    tree = where / "a-tree"
    subprocess.run(["git", "clone", "--quiet", str(origin), str(tree)],
                   capture_output=True, text=True, check=True)
    for key, value in (("user.email", "a@tree"), ("user.name", "A Tree")):
        _in(tree, "config", key, value)
    _in(tree, "checkout", "--quiet", "-b", branch)
    return str(origin), str(seed), str(tree)


def _rewrite_the_base(seed: str) -> None:
    """Rewrite every commit the base has, leaving its content identical.

    ⛔ **The plant the whole reading exists for**, and it has to rewrite a commit
    the branch *already carries* to be one: rewriting a commit the branch never
    had is a base that genuinely advanced, which is a different answer and was
    the first form of this plant.
    """
    _in(seed, "commit", "--quiet", "--amend", "--no-edit",
        "--author", "Another Name <another@seed>")
    _in(seed, "push", "--quiet", "--force", "origin", "main")


def _a_carrier_that_will_not_load() -> ClaimCarrier | None:
    return None


class _OneReadMissing:
    """The claim carrier with one of this arm's reads unable to run at all.

    ⛔ **The real carrier with one call replaced, never a stand-in for the whole
    of it**: what is in question is this arm's own failure path, so every other
    read has to answer exactly as it really does — a fake carrier would assert
    the fake.
    """

    def __init__(self, real: ClaimCarrier, which: str) -> None:
        self._real, self._which = real, which

    def remote_url(self, root: str, remote: str) -> str | None:
        return self._real.remote_url(root, remote)

    def base_branch(self, root: str, remote: str, branch: str,
                    timeout: float | None = None) -> tuple[str, bool]:
        return self._real.base_branch(root, remote, branch, timeout)

    def change_in(self, root: str, remote: str, timeout: float | None = None,
                  ) -> tuple[str, str, list[str], str | None]:
        return self._real.change_in(root, remote, timeout)

    def remote_ref_sha(self, root: str, remote: str, branch: str,
                       timeout: float | None = None) -> str | None:
        return self._real.remote_ref_sha(root, remote, branch, timeout)

    def git(self, root: str, *args: str, check: bool = True,
            timeout: float | None = None) -> GitResult:
        if args and args[0] == self._which:
            raise subprocess.TimeoutExpired(cmd=["git", self._which], timeout=timeout or 0)
        return self._real.git(root, *args, check=check, timeout=timeout)


def _a_carrier_that_cannot_run(which: str) -> Loader:
    def load() -> ClaimCarrier | None:
        real = _claim()
        if real is None:
            raise AssertionError("the fixture could not load the claim carrier to break")
        return _OneReadMissing(real, which)

    return load


def _call(command: str, session: str = "a-session", cwd: str = ".",
          background: bool = False, mode: str | None = None) -> Block:
    payload: Block = {
        "tool_name": GUARDED_TOOL,
        "session_id": session,
        "cwd": cwd,
        "tool_input": {"command": command, "run_in_background": background},
    }
    if mode is not None:
        payload[live.PERMISSION_MODE] = mode
    return payload


LAND_SCRIPT = "plugins/mjolnir/scripts/land.py"


def _land_call(*rest: str, change: str = "an-owner/a-repository#7", method: str = "squash",
             item: str | None = "1") -> str:
    """The finishing role's merge command, as the role calls it (§ 7)."""
    tail = ["--item", item] if item is not None else ["--no-item"]
    return " ".join(["python3", LAND_SCRIPT, "--change", change, "--method", method, *rest,
                     *tail])


def _land_local(ref: str, *rest: str, root: str = ".") -> str:
    """The same command landing a ref by a local merge into the held branch at `root`."""
    return " ".join(["python3", LAND_SCRIPT, "--local", ref, "--root", root, *rest,
                     "--item", "1"])


def _exit(event: str, cwd: str, session: str = "a-session", command: str = "") -> Block:
    """An exit payload. ⛔ **The directory is stated and has no default.**

    One arm of the release answer measures the tree the event names against its
    base, so a payload defaulting to `.` would point every lease assertion in
    this suite at **this** repository and reach the network from a suite that
    must not. The directory passed below is one that is no work tree at all.
    """
    return {
        "hook_event_name": event,
        "session_id": session,
        "cwd": cwd,
        "tool_input": {"command": command},
    }


def _plant_in(text: str, what: str, replacement: str) -> str:
    if what not in text:
        raise AssertionError(f"the plant's target {what!r} is not in the text")
    return text.replace(what, replacement, 1)


def _plant_across_lines(text: str, what: str, replacement: str) -> str:
    def replaced(_found: re.Match[str]) -> str:
        return replacement

    planted, times = re.subn(r"\s+".join(re.escape(word) for word in what.split()),
                             replaced, text, count=1)
    if not times:
        raise AssertionError(f"the plant's target {what!r} is not in the text")
    return planted


def _reword_heading(text: str, slug: str) -> str:
    out: list[str] = []
    planted = False

    for line in text.splitlines():
        if line.startswith("#") and _anchor(line.lstrip("#").strip()) == slug:
            out.append("#" * (len(line) - len(line.lstrip("#"))) + " Reworded")
            planted = True
            continue
        out.append(line)
    if not planted:
        raise AssertionError(f"no heading of the surface is anchored {slug!r} to reword")
    return "\n".join(out)


class _Clock:
    """A clock a wait rests on, so that no case waits in real time."""

    def __init__(self) -> None:
        self.at = 1000.0

    def now(self) -> float:
        return self.at

    def rest(self, seconds: float) -> None:
        self.at += seconds


def _a_shared(**overrides: Value) -> Block:
    """`_a_resource` with a cap of one, sharing one name with whoever states it."""
    return _a_resource(**{"name": "the-daemon", "cap": 1, "shared_as": "a-daemon", **overrides})


def _shared_cases(check: Check, fresh: Callable[[str], Path], outside: str) -> None:
    """§ 7's *A resource several projects share*, over two real repositories.

    ⛔ The stores are derived and never handed in, for the reason the per-repository
    cases above give: what is in question is where two projects' places land.
    """
    def repository(name: str) -> str:
        where = fresh(name).resolve()
        _in(where, "init", "--quiet", "--initial-branch=main")
        return str(where)

    in_a, in_b = repository("shared-a"), repository("shared-b")
    names = {in_a: "an-owner/project-a", in_b: "an-owner/project-b"}
    private = {in_a: fresh("shared-a-own"), in_b: fresh("shared-b-own")}
    ran: list[str] = []

    def config(where: str, **stated: Value) -> _Loaded:
        return _a_config([_a_shared(**stated)], repo=names[where], root=where)

    def counting(count: int, background: str = "running") -> ShellRun:
        def run(command: str, _root: str | Path, _timeout: float,
                _told: dict[str, str] | None = None) -> tuple[int, str]:
            ran.append(command)
            return 0, f"{background if 'ask' in command else count}\n"

        return run

    def uncounted(_command: str, _root: str | Path, _timeout: float,
                  _told: dict[str, str] | None = None) -> tuple[int, str]:
        return 1, ""

    def call(where: str, session: str, now: float = 1000.0, background: bool = False,
             asked: ShellRun | None = None, command: str = "a-claiming-command",
             use: str = "", terms: Block | None = None, agent: str = "",
             **stated: Value) -> Block:
        payload = _call(command, session=session, cwd=where, background=background)
        return guard_answer({**payload, "agent_id": agent, **({"tool_use_id": use} if use else {})},
                            config=config(where, **{**(terms or {}), **stated}), now=now,
                            store=private[where], probe=asked)

    def denied(answer: Block) -> bool:
        return _said(answer).startswith("This command puts a resource at stake")

    def wait(where: str, session: str, clock: _Clock, **stated: Value) -> tuple[str, int]:
        return wait_for(config(where, **{"wait_up_to": 1, "wait_holds_for": 30, **stated}), 1,
                        session=session, cwd=where, store=private[where], clock=clock.now,
                        rest=clock.rest)

    def report(where: str, now: float = 1000.0, asked: ShellRun | None = None,
               terms: Block | None = None, **stated: Value) -> str:
        return held_report(config(where, **{**(terms or {}), **stated}), now=now, store=private[where],
                           probe=asked)[0]

    def standing() -> list[Block]:
        return [lease for store in shared_stores() for _path, lease in live_leases(store, 1000.0)]

    def clear() -> None:
        for store in shared_stores():
            for path in store.iterdir():
                path.unlink()
        ran.clear()

    # 1 · one shared name, a cap of one, a place held from the first
    check("a call in the first project takes the shared place",
          not denied(call(in_a, "one")) and len(standing()) == 1)
    refused = call(in_b, "two")
    check("⛔ a call in the second is refused, and the refusal names the first",
          denied(refused) and names[in_a] in _said(refused), _said(refused)[:240])
    holder = f"session one of {names[in_a]}"
    refused = call(in_b, "two", wait_up_to=1, wait_holds_for=30)
    check("⛔ and the session holding the place, with the command that waits",
          f"its leases are 1 from {holder}" in _said(refused)
          and "wait --resource 1" in _said(refused), _said(refused))
    said, status = wait(in_b, "two", _Clock())
    check("⛔ so does a wait that ran out, naming both", status == 1 and holder in said, said)
    check("⛔ and the report of what is held", names[in_a] in report(in_b), report(in_b))
    clear()
    call(in_a, "one")
    check("⛔ one session running one command in both is not answered from its other lease",
          denied(call(in_b, "one")))
    clear()

    # 2 · one line over both projects
    call(in_a, "holder")
    clock = _Clock()
    wait(in_b, "first", clock)
    wait(in_a, "second", clock)
    release_shared("holder", "session", "", "", str, clock.at)
    _said_second, behind = wait(in_a, "second", clock)
    check("⛔ a later wait of another project does not overtake the earlier one", behind == 1)
    third = call(in_a, "third", now=clock.at)
    check("⛔ nor does a call of a project that states no wait at all", denied(third))
    check("and its refusal names the session of each one waiting ahead",
          f"in line ahead are 1 from session first of {names[in_b]}, "
          f"1 from session second of {names[in_a]}" in _said(third), _said(third))
    said, status = wait(in_b, "first", clock)
    check("the earlier one is served", status == 0 and "held for this session" in said, said)
    check("and its next call takes that place rather than a second",
          not denied(call(in_b, "first", now=clock.at, wait_up_to=1, wait_holds_for=30))
          and len(shared_stores()) == 1
          and len(live_leases(shared_stores()[0], clock.at)) == 1)
    clear()

    # 3 · the same resource with nobody opting in
    call(in_a, "one", shared_as=None)
    check("⛔ stated without `shared_as`, a place in one leaves the other's cap alone",
          not denied(call(in_b, "two", shared_as=None)) and standing() == [])
    for store in private.values():
        release(store, "one", "session", "", 1000.0)
        release(store, "two", "session", "", 1000.0)

    # 4 · caps and waits that differ
    terms_a: Block = {"cap": 1, "wait_up_to": 300, "wait_holds_for": 30}
    terms_b: Block = {"cap": 2, "wait_up_to": 600, "wait_holds_for": 30}

    def both(text: str) -> bool:
        return all(one in text for one in (
            f"{names[in_a]} states 1", f"{names[in_b]} states 2", "the smallest, 1, holds",
            f"{names[in_a]} states 300", f"{names[in_b]} states 600"))

    report(in_a, terms=terms_a)
    admitted = call(in_b, "two", terms=terms_b)
    check("⛔ a cap and a wait two projects state differently are said on an admitted call",
          both(_said(admitted)), _said(admitted))
    refused = call(in_b, "three", terms=terms_b)
    unread = call(in_b, "four", terms={**terms_b, "probe": "count", "probe_reaches": "machine"},
                  asked=uncounted)
    check("⛔ and on a call let go because its count could not be established",
          "no place was held" in _said(unread) and both(_said(unread)), _said(unread))
    check("⛔ and on a refusal, the smallest cap holding", denied(refused) and both(_said(refused)),
          _said(refused))
    said, status = wait(in_b, "three", _Clock(), **terms_b)
    check("⛔ and by the wait", status == 1 and both(said), said)
    check("⛔ and in the report", both(report(in_b, terms=terms_b)), report(in_b, terms=terms_b))
    check("while projects stating the same say nothing of it",
          "differs" not in report(in_a, terms=terms_b))
    lapsed = 1000.0 + STATED_FOR + 1
    report(in_a, terms=terms_a)
    check("a statement nobody renews lapses, and its cap with it",
          "cap 2" in report(in_b, now=lapsed, terms=terms_b)
          and "differs" not in report(in_b, now=lapsed, terms=terms_b))
    clear()
    call(in_a, "one", terms=terms_a)
    report(in_a, shared_as=None)
    check("⛔ a statement stands while its project holds a place, whichever tree asks",
          denied(call(in_b, "two", terms=terms_b)))
    clear()
    report(in_a, terms=terms_a)
    report(in_a, shared_as=None)
    check("and one of a project that no longer shares it is dropped by its own report",
          "differs" not in report(in_b, terms=terms_b))
    clear()

    # 5 · whose settings end a lease
    asks: Block = {"probe": "count", "probe_reaches": "machine", "grace": 1,
                   "background_end": "probe", "background_probe": "ask", "background_grace": 1}
    ended = counting(0, "ended")
    call(in_a, "one", background=True, asked=ended, probe_reaches="machine", probe="count")
    ran.clear()
    refused = call(in_b, "two", now=1100.0, asked=ended, terms=asks)
    check("⛔ another project's `grace` and `background_probe` neither end a lease nor uncount it",
          denied(refused) and "ask" not in ran, f"{_said(refused)} / {ran}")
    clear()
    call(in_a, "one", background=True, asked=ended, terms=asks)
    ran.clear()
    held_text = report(in_b, now=1100.0, asked=counting(1, "ended"), terms={**asks, "grace": None})
    check("⛔ a `background_probe` its own project states is run by no other, which says so",
          "ask" not in ran and f"only {names[in_a]}" in held_text, held_text)
    check("a lease past its own grace is left to a probe that reaches the machine",
          not denied(call(in_b, "two", now=1100.0, asked=counting(0), terms=asks)))
    clear()
    call(in_a, "one", background=True, asked=ended, terms=asks)
    check("and its own project's reading is what frees it",
          "0 lease(s)" in report(in_a, now=1100.0, asked=ended, terms=asks))
    clear()
    call(in_a, "one", background=True, background_end="process")
    for store in shared_stores():
        for path, lease in live_leases(store, 1000.0):
            _rewrite(path, {**lease, "processes": [[2**30, "never"]], "space": _process_space()})
    check("a process the first project recorded is read as ended by the second",
          not denied(call(in_b, "two")))
    clear()

    # 6 · every exit, wherever the session stands by then
    unreadable = _a_root(Path(outside).parent / "shared-unreadable", "roots: [")
    for event, scope in sorted(RELEASE_EVENTS.items()):
        for label, where in (("the other project", in_b), ("no configuration", outside),
                             ("one that does not load", unreadable)):
            by = "an-agent" if scope == "agent" else ""
            call(in_a, "one", use="a-call", agent=by)
            answered = release_answer(
                {**_exit(event, where, session="one", command="a-claiming-command"),
                 "tool_use_id": "a-call", "agent_id": by},
                config=config(in_b) if where == in_b else None, now=1000.0,
                store=private[in_b] if where == in_b else None)
            check(f"⛔ {event}, standing in {label}: the shared place comes back",
                  standing() == [], repr(standing()))
            if where == outside:
                check(f"{event}: and in silence there", answered == {}, repr(answered))
            clear()
        if scope == "call":
            call(in_a, "one", cap=2)
            call(in_b, "one", cap=2)
            release_answer(_exit(event, in_b, session="one", command="a-claiming-command"),
                           config=config(in_b), now=1000.0, store=private[in_b])
            check(f"{event}: one command run in two projects gives back its own project's place",
                  [lease.get("project") for lease in standing()] == [names[in_a]],
                  repr(standing()))
            clear()
            for label, first, second in (("another call", "a-call", "b-call"),
                                         ("a call with no id", "", "")):
                call(in_a, "one", use=first)
                release_answer({**_exit(event, in_b, session="one",
                                        command="a-claiming-command"), "tool_use_id": second},
                               config=config(in_b, shared_as=None), now=1000.0,
                               store=private[in_b])
                check(f"⛔ {event}: {label} ending in a project that shares nothing leaves the "
                      "same command's place in another", len(standing()) == 1)
                clear()
    call(in_a, "one", background=True)
    release_answer(_exit("SessionEnd", in_b, session="one"), config=config(in_b), now=1000.0,
                   store=private[in_b])
    check("a backgrounded shared place is skipped by the sweep like any other",
          len(standing()) == 1)
    clear()
    call(in_a, "one", background=True, subject="tree")
    call(in_b, "two", background=True, subject="tree", cap=2)
    call(in_b, "two", background=True, subject="tree", shared_as="b-daemon")
    release_tree_places(private[in_a], in_a, 1000.0)
    check("⛔ a merged tree gives back its shared place, and no other repository's",
          [lease.get("project") for lease in standing()] == [names[in_b]], repr(standing()))
    clear()

    # 7 · one place to look, whatever the environment
    outcomes: list[str] = []
    for who, where in (("one", in_a), ("two", in_b)):
        elsewhere = fresh(f"shared-env-{who}")
        ran_as = subprocess.run(
            [sys.executable, "-c", _ONE_CALL, str(Path(__file__).resolve().parent),
             str(SHARED_BASE), where, who],
            capture_output=True, text=True, timeout=60,
            env={**os.environ, "TMPDIR": str(elsewhere), "HOME": str(elsewhere),
                 "XDG_RUNTIME_DIR": str(elsewhere)},
        )
        outcomes.append(ran_as.stdout.strip() or ran_as.stderr[-300:])
    check("⛔ two sessions with different temporary directories do not each take the last place",
          outcomes == ["admitted", "refused"], repr(outcomes))
    clear()

    # 8 · a probe that sees one project
    call(in_a, "one")
    partial = report(in_b, asked=counting(2), probe="count", probe_reaches="project")
    check("⛔ a probe reaching one project is never reported as the resource's own count",
          "partial count" in partial and "the resource itself reports" not in partial
          and "1 lease(s) of other projects" in partial, partial)
    refused = call(in_b, "two", asked=counting(0), probe="count", probe_reaches="project")
    check("⛔ nor in a refusal", denied(refused) and "partial count" in _said(refused),
          _said(refused))
    whole = report(in_b, asked=counting(2), probe="count", probe_reaches="machine")
    check("one reaching the machine is", "the resource itself reports 2 held" in whole, whole)
    clear()
    seen: Block = {"probe": "count", "probe_reaches": "project", "grace": 60, "cap": 2}
    call(in_a, "one", asked=counting(0), terms=seen)
    check("a project's own holder is not counted twice by its own probe",
          not denied(call(in_a, "two", now=1100.0, asked=counting(1), terms=seen)))
    clear()

    # The directory every user can write in
    kept = SHARED_BASE / f"mjolnir-{os.getuid()}"
    aside = kept.with_name("aside")
    kept.rename(aside)

    def open_to_others() -> None:
        kept.mkdir()
        kept.chmod(0o770)

    def a_file() -> None:
        kept.write_text("", encoding="utf-8")

    def a_link() -> None:
        kept.symlink_to(aside)

    planted: list[tuple[str, Callable[[], None], str]] = [
        ("a symbolic link", a_link, "is a symbolic link"),
        ("one open to others", open_to_others, "open to other users"),
        ("a file", a_file, "is not a directory"),
    ]
    for label, plant, why in planted:
        plant()
        answered = call(in_a, "one")
        said, status = wait(in_a, "one", _Clock())
        check(f"⛔ {label} at the shared path holds no place, says why, and lets the call go",
              not denied(answered) and why in _said(answered) and "no place was held" in
              _said(answered) and status == 2 and why in said, f"{_said(answered)} / {said}")
        if kept.is_dir() and not kept.is_symlink():
            kept.rmdir()
        else:
            kept.unlink()
    aside.rename(kept)
    owned = os.lstat

    def of_another(path: str | Path) -> os.stat_result:
        found = list(owned(path))
        found[stat.ST_UID] = os.getuid() + 1
        return os.stat_result(found)

    setattr(os, "lstat", of_another)
    try:
        root, why = shared_root()
    finally:
        setattr(os, "lstat", owned)
    check("⛔ and so is one of another user", root is None and "belongs to another user" in why, why)

    # One damaged record in a store every project reads
    call(in_b, "one", shared_as=None)
    damaged, _why = shared_store("somebody-elses")
    assert damaged is not None
    for number, bad in enumerate((b'{"taken": 1, "ttl": "soon"}', b'{"taken": [], "ttl": 1}',
                                  b"\xff")):
        (damaged / f"{number}.json").write_bytes(bad)
    release_answer(_exit("Stop", in_b, session="one"), config=config(in_b, shared_as=None),
                   now=1000.0, store=private[in_b])
    check("⛔ a damaged record in a shared store stops no other project's exit",
          live_leases(private[in_b], 1000.0) == [])
    clear()

    # A lease seen whole or not at all
    beside = fresh("shared-publish")
    published, linked = beside / "a.json", os.link
    glimpsed: list[int] = []

    def while_publishing(source: str, target: Path) -> None:
        glimpsed.append(len(live_leases(beside, 1000.0)))
        linked(source, target)

    setattr(os, "link", while_publishing)
    try:
        _publish(published, {"resource": "x", "taken": 1000.0, "ttl": 60})
    finally:
        setattr(os, "link", linked)
    check("⛔ a reader before a lease is whole neither sees it nor deletes it",
          glimpsed == [0] and len(live_leases(beside, 1000.0)) == 1
          and [one.name for one in beside.iterdir()] == ["a.json"])
    try:
        _publish(published, {"resource": "y"})
        taken = False
    except FileExistsError:
        taken = True
    check("and a name already taken is left as it was",
          taken and (_read_lease(published) or {}).get("resource") == "x")

    # 9 · the surface
    text = _surface_text()
    check("⛔ § 7 states when two repositories share a place",
          check_the_shared_exception_is_stated(text) == [])
    check("⛔ and reddens where the exception is gone",
          check_the_shared_exception_is_stated(
              text.replace("share a place, except on a resource that states `shared_as`",
                           "share a place, whatever a resource states")) != [])


class _Counted:

    def __init__(self, store: Path, root: str, outside: str, stated: Block,
                 beside: Sequence[Block] = ()) -> None:
        self.store, self.root, self.outside = store, root, outside
        self.config = _a_config([_a_resource(**stated), *beside], root=root)
        self.clock = _Clock()
        self.asked: list[str] = []
        self.room = "room\n"

    def _probe(self, command: str, _root: str | Path, _timeout: float,
               _told: dict[str, str] | None = None) -> tuple[int, str]:
        self.asked.append(command)
        return 0, self.room

    def call(self, use: str, command: str = "a-claiming-command", session: str = "one",
             background: bool = False, transcript: str = "", agent: str = "") -> bool:
        answer = guard_answer(
            {**_call(command, session=session, cwd=self.root, background=background),
             "transcript_path": transcript, **({"agent_id": agent} if agent else {}),
             **({"tool_use_id": use} if use else {})},
            config=self.config, now=self.clock.at, store=self.store, probe=self._probe)
        return "hookSpecificOutput" not in answer

    def ends(self, use: str, command: str = "a-claiming-command", session: str = "one",
             event: str = "PostToolUse", background: bool = False, agent: str = "") -> None:
        payload = _exit(event, self.outside, session=session, command=command)
        if agent:
            payload["agent_id"] = agent
        as_block(payload["tool_input"])["run_in_background"] = background
        release_answer({**payload, **({"tool_use_id": use} if use else {})},
                       config=self.config, now=self.clock.at, store=self.store)

    def waits(self, session: str = "one", where: str = "") -> int:
        return wait_for(self.config, 1, session=session, cwd=where or self.root, store=self.store,
                        probe=self._probe, clock=self.clock.now, rest=self.clock.rest)[1]

    def entry(self) -> Block:
        return resources_here(self.config)[0]

    def places(self) -> Held:
        at = _place(self.entry(), self.store)
        return [one for one in (live_leases(at, self.clock.at) if at is not None else [])
                if one[1].get("resource") == _resource(self.entry())]

    def line(self) -> list[Value]:
        at = _place(self.entry(), self.store)
        return [] if at is None else [
            ticket.get("session") for _path, ticket in _tickets(self.entry(), at, self.clock.at)]


AT_ONCE = "three identical calls started together do not run past a cap of two"
UNTOLD = "nor do three that carry no id"
ONE_ENDS = "one of two identical calls ending leaves the other counted, and one place free"
LONG_ALIKE = "commands alike in what a lease shows of them give back their own places"
LONG_TREE = "nor does another call of a tree give back the place its first one took"
ROOM_ASKED = "an identical call started while the first runs is asked about room"
WAITED = "several waits of one session end holding one place"
RACED = "one handed place admits one of two calls started together"
TURN_KEPT = "a wait that ran out keeps its turn, and its call takes no second place"
ONE_TREE = "two calls of one tree hold one place, and the second is not asked about room"
LAUNCHED = "a background launch gives back no place of an identical call in the foreground"
AGENTS = "a turn or a subagent ending frees no place of another subagent's running call"


def _identical_cases(check: Check, fresh: Callable[[str], Path], outside: str, run: str) -> None:
    root = str(fresh(f"identical-{run}-project"))

    def transcript(name: str, *answers: tuple[str, bool]) -> str:
        at = fresh(f"identical-{run}-transcripts") / f"{name}.jsonl"
        at.write_text("".join(
            _dumps({"type": "user", "message": {"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": use, "is_error": failed,
                 "content": "an answer"}]}}) + "\n" for use, failed in answers), encoding="utf-8")
        return str(at)

    for kind in ("per repository", "shared"):
        made = itertools.count()

        def held(stated: Block | None = None, beside: Sequence[Block] = (),
                 kind: str = kind, made: Iterator[int] = made) -> _Counted:
            name = f"identical-{run}-{kind.replace(' ', '-')}-{next(made)}"
            return _Counted(fresh(name), root, outside, {
                **(stated or {}), **({"shared_as": name} if kind == "shared" else {})}, beside)

        def said(words: str, ok: bool, detail: str = "", kind: str = kind) -> None:
            check(f"{kind}: {words}", ok, detail)

        one = held()
        admitted = [one.call(use) for use in ("a", "b", "c")]
        said(AT_ONCE, admitted == [True, True, False] and len(one.places()) == 2, repr(admitted))
        one = held()
        admitted = [one.call("") for _number in range(3)]
        said(UNTOLD, admitted == [True, True, False] and len(one.places()) == 2, repr(admitted))
        one = held()
        gate = threading.Barrier(3, timeout=10)
        answers: list[bool] = []

        def together(use: str, one: _Counted = one, gate: threading.Barrier = gate,
                     answers: list[bool] = answers) -> None:
            gate.wait()
            answers.append(one.call(use))

        threads = [threading.Thread(target=together, args=(use,)) for use in ("a", "b", "c")]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(20)
        said("nor do three held at one moment", len(answers) == 3 and sum(answers) <= 2
             and len(one.places()) == sum(answers), repr(answers))

        ended: list[str] = []
        alike: list[str] = []
        long = "a-claiming-command " + "x" * SHOWN
        for event in ("PostToolUse", "PostToolUseFailure"):
            for first, second in (("a", "b"), ("", "")):
                one = held()
                one.call(first)
                one.call(second)
                one.ends(first, event=event)
                seen = [len(one.places()), one.call("c", session="two"),
                        one.call("d", session="three")]
                if seen != [1, True, False]:
                    ended.append(f"{event} with id {first!r}: {seen}")
                one = held()
                one.call(first, long + "1")
                one.call(second, long + "2")
                one.ends(first, long + "1", event=event)
                left = [lease.get("said") for _path, lease in one.places()]
                if left != [_call_key("one", long + "2")]:
                    alike.append(f"{event} with id {first!r}: {len(left)}")
        said(ONE_ENDS, not ended, "; ".join(ended))
        said(LONG_ALIKE, not alike, "; ".join(alike))
        one = held({"subject": "tree"})
        one.call("a", long + "1")
        one.call("b", long + "2")
        one.ends("b", long + "2")
        kept = len(one.places())
        one.ends("a", long + "1")
        said(LONG_TREE, [kept, len(one.places())] == [1, 0], repr([kept, one.places()]))

        roomy: Block = {"room": "a-room-command", "room_grace": 1}
        one = held(roomy)
        one.call("a")
        one.clock.at += 10
        one.room = "no room\n"
        again = one.call("b")
        said(ROOM_ASKED, not again and len(one.asked) == 2, repr([again, one.asked]))
        one = held({"subject": "tree", **roomy})
        first_in = one.call("a")
        one.room = "no room\n"
        said(ONE_TREE, first_in and one.call("b") and len(one.asked) == 1
             and len(one.places()) == 1, repr([one.asked, one.places()]))

        lined: Block = {"wait_up_to": 1, "wait_holds_for": 30}
        one = held(lined)
        waits = [one.waits() for _number in range(3)]
        handed = [lease.get("handed") for _path, lease in one.places()]
        admitted = [one.call(use, f"a-claiming-command {use}") for use in ("a", "b", "c")]
        said(WAITED, waits == [0, 0, 0] and handed == [True]
             and admitted == [True, True, False] and len(one.places()) == 2,
             repr([waits, handed, admitted]))
        one = held({"cap": 1, **lined})
        one.waits()
        inner: list[bool] = []
        linked = os.link

        def meanwhile(source: str, target: Path, one: _Counted = one, inner: list[bool] = inner,
                      linked: Callable[[str, Path], None] = linked) -> None:
            setattr(os, "link", linked)
            inner.append(one.call("b"))
            linked(source, target)

        setattr(os, "link", meanwhile)
        try:
            outer = one.call("a")
        finally:
            setattr(os, "link", linked)
        said(RACED, inner == [True] and not outer and len(one.places()) == 1,
             repr([inner, outer, one.places()]))

        one = held({"cap": 1, **lined})
        one.call("h", session="holder")
        turns = [one.waits(), one.waits("two")]
        one.ends("h", session="holder")
        turns += [one.waits("two"), one.waits(), one.waits("two")]
        said(TURN_KEPT, turns == [1, 1, 1, 0, 1] and one.call("a") and len(one.places()) == 1
             and not one.call("b", session="two"), repr([turns, one.places()]))
        full = _a_resource(name="a-full-thing", cap=1)
        one = held({"cap": 1, **lined}, beside=[full])
        take(full, one.store, "a-key", "holder", "a-command", False, 0, one.clock.at)
        one.waits()
        said("a call another resource refuses gives back the place a wait held, and is in line "
             "where it stood", not one.call("a") and not one.places() and one.line() == ["one"],
             repr([one.places(), one.line()]))
        one = held({"ttl": 600, **lined}, beside=[full])
        at = _place(one.entry(), one.store) or one.store
        for use in ("h", "i"):
            take(one.entry(), at, use, "holder", "a-command", False, 0, one.clock.at)
        one.waits()
        one.waits("two")
        one.clock.at += 20
        one.waits("two")
        one.clock.at += 15
        release(at, "holder", "session", "", one.clock.at)
        take(full, one.store, "a-key", "holder", "a-command", False, 0, one.clock.at)
        said("and one whose turn had lapsed is given none back",
             not one.call("a") and not one.places() and one.line() == ["two"],
             repr([one.places(), one.line()]))
        one = held({"subject": "tree", **lined})
        trees = [str(fresh(f"identical-{run}-{tree}")) for tree in ("tree-a", "tree-b")]
        waits = [one.waits(where=tree) for tree in trees]
        said("waits of one session from two trees are each handed a place",
             waits == [0, 0] and len(one.places()) == 2, repr([waits, one.places()]))

        attempts: tuple[tuple[str, bool, str, bool], ...] = (
            ("a call answered as failed is over, and its place free", False,
             transcript("failed", ("a", True)), True),
            ("one with no answer still counts", False, transcript("another", ("z", True)), False),
            ("a backgrounded one answered as launched still counts", True,
             transcript("launched", ("a", False)), False),
            ("a backgrounded one refused is over", True, transcript("refused", ("a", True)), True),
            ("a transcript that cannot be read frees nothing", False,
             str(Path(root) / "no-such-file"), False),
        )
        for words, background, told, admits in attempts:
            one = held({"cap": 1})
            one.call("a", background=background)
            said(words, one.call("b", transcript=told) is admits and len(one.places()) == 1)

        one = held({"cap": 4})
        one.call("m")
        for use in ("a", "b", "c"):
            one.call(use, agent=f"agent-{use}")
        seen_by: list[list[str]] = []
        for event, by in (("Stop", ""), ("SubagentStop", "agent-a"), ("StopFailure", ""),
                          ("SubagentStop", ""), ("SessionEnd", "")):
            one.ends("", event=event, agent=by)
            seen_by.append(sorted(as_text(lease.get("agent")) for _path, lease in one.places()))
        running = ["agent-b", "agent-c"]
        said(AGENTS, seen_by == [["agent-a", *running], running, running, running, []],
             repr(seen_by))
        one = held()
        one.call("m")
        one.call("a", agent="agent-a")
        one.ends("", event="SubagentStop", agent="agent-a")
        said("nor does a subagent ending free one the session's own call holds",
             [lease.get("call") for _path, lease in one.places()] == ["m"], repr(one.places()))

        left_alone: list[str] = []
        for front, launch in (("a", "b"), ("", "")):
            one = held()
            one.call(front)
            one.call(launch, background=True)
            one.ends(launch, background=True)
            if sorted(bool(lease.get("background")) for _path, lease in one.places()) != [
                    False, True]:
                left_alone.append(f"with id {front!r}: {one.places()!r}")
        said(LAUNCHED, not left_alone, "; ".join(left_alone))

        def same(_pid: int, listed: str) -> str:
            return listed

        command = "a-claiming-command"
        line: Table = {9: (1, "s", "an ancestor"), 10: (9, "s", "the hook")}
        for words, before in (("both under way", (11, 12)), ("one under way", (11,))):
            one = held({"background_end": "process"})
            for use in ("a", "b"):
                one.call(use, background=True)
                one.clock.at += 1
            table = {**line, **{pid: (9, "t", command) for pid in before}}
            missed = record_process([one.entry()], one.store, "one", root, command,
                                    one.clock.at, table, 10, same, call="a")
            table[12] = (9, "t", command)
            missed += record_process([one.entry()], one.store, "one", root, command,
                                     one.clock.at, table, 10, same, call="b")
            named = sorted(repr(lease.get("processes")) for _path, lease in one.places())
            del table[11]
            end_background([one.entry()], one.store, one.clock.at, ".", table=table, started=same)
            said(f"two identical launches record a process each, with {words} at the first "
                 "reading", len(set(named)) == 2 and len(one.places()) == 1 and not missed,
                 repr([missed, named]))
        one = held({"background_end": "process"})
        one.call("a", background=True)
        missed = record_process([one.entry()], one.store, "one", root, command, one.clock.at,
                                line, 10, same, call="a")
        one.clock.at += 1
        one.call("b", background=True)
        missed += record_process([one.entry()], one.store, "one", root, command, one.clock.at,
                                 {**line, 11: (9, "t", command)}, 10, same, call="b")
        said("a launch whose process was never seen keeps no later one from its own",
             not missed and [lease.get("call") for _path, lease in one.places()
                             if lease.get("processes")] == ["b"],
             repr([missed, one.places()]))
        one = held({"background_end": "process"})
        one.call("a")
        one.call("b", background=True)
        table = {**line, 11: (9, "t", command), 12: (9, "t", command)}
        missed = record_process([one.entry()], one.store, "one", root, command, one.clock.at,
                                table, 10, same, call="b")
        said("a launch beside an identical foreground call guesses at neither process",
             len(missed) == 1 and not any(lease.get("processes")
                                          for _path, lease in one.places()), repr(missed))


def _planted_identical(check: Check, fresh: Callable[[str], Path], outside: str) -> None:
    this_module = sys.modules[__name__]

    moments = itertools.count()

    def by_command(entry: Block, session: str, cwd: str, _call: str) -> str:
        return _tree_key(cwd) if entry.get("subject") == "tree" else _call_key(session, "")

    def by_id_in_a_tree(_entry: Block, session: str, _cwd: str, call: str) -> str:
        return _call_key(session, call or os.urandom(16).hex())

    def by_what_is_shown(held: Held, session: str, command: str, _call: str,
                         _project: Callable[[], str]) -> Held:
        return [(path, lease) for path, lease in held if lease.get("session") == session
                and lease.get("command") == command[:SHOWN]]

    def by_the_moment(_entry: Block, store: Path, _key: str | None,
                      _session: str | None) -> Path:
        return store / f"{next(moments)}.handed.json"

    def none_handed(_entry: Block, _held: Held, _session: str | None) -> None:
        return None

    def always(path: Path) -> bool:
        path.unlink(missing_ok=True)
        return True

    def never(_payload: Block, _scope: str) -> bool:
        return False

    swept = {event: "call" if scope == "call" else "session"
             for event, scope in RELEASE_EVENTS.items()}

    plants: tuple[tuple[str, dict[str, object], tuple[str, ...]], ...] = (
        ("identical calls share one place again", {"_place_key": by_command},
         (AT_ONCE, UNTOLD, ONE_ENDS, ROOM_ASKED)),
        ("a finished call is matched by what a lease shows", {"_of_call": by_what_is_shown},
         (ONE_ENDS, LONG_ALIKE)),
        ("a handed place is named by the moment",
         {"_handed_path": by_the_moment, "_handed_to": none_handed}, (WAITED,)),
        ("a handed place is taken without its removal deciding whose it is",
         {"_removed": always}, (RACED,)),
        ("a tree's calls are told apart", {"_place_key": by_id_in_a_tree}, (ONE_TREE,)),
        ("a launch gives back a place", {"_only_launched": never}, (LAUNCHED,)),
        ("every end sweeps the whole session", {"RELEASE_EVENTS": swept}, (AGENTS,)),
    )
    shipped: dict[str, object] = {
        "_place_key": _place_key, "_of_call": _of_call, "_handed_path": _handed_path,
        "_handed_to": _handed_to, "_removed": _removed, "_only_launched": _only_launched,
        "RELEASE_EVENTS": RELEASE_EVENTS, "project_id": project_id,
    }
    for number, (words, replaced, noticed) in enumerate(plants):
        red: list[str] = []

        def collect(name: str, ok: bool, _detail: str = "", red: list[str] = red) -> None:
            if not ok:
                red.append(name)

        broken = {**replaced, "project_id": functools.lru_cache(project_id)}
        homes = [(home, name) for home in (this_module, enforce, exclusive, lease_files) for name in broken
                 if hasattr(home, name)]
        for home, name in homes:
            setattr(home, name, broken[name])
        try:
            _identical_cases(collect, fresh, outside, f"plant-{number}")
        finally:
            for home, name in homes:
                setattr(home, name, shipped[name])
        unseen = [f"{kind}: {one}" for kind in ("per repository", "shared") for one in noticed
                  if f"{kind}: {one}" not in red]
        check(f"⛔ planted, {words}: the cases written for it redden", not unseen,
              "; ".join(unseen))


def _said(answer: Block) -> str:
    """Everything one guard answer says, refused or admitted."""
    inside = as_block(answer.get("hookSpecificOutput"))
    return str(inside.get("permissionDecisionReason") or answer.get("systemMessage") or "")


# One claiming call from a process of its own: the scripts, the shared base, the project
# and the session arrive as arguments, and the environment is the caller's.
_ONE_CALL = """
import sys
from pathlib import Path
scripts, base, where, session = sys.argv[1:]
sys.path.insert(0, scripts)
import enforce
import _enforce_suite as suite
import _leases as leases
import _planted_hosts as planted
leases.SHARED_BASE = Path(base)
answer = enforce.guard_answer(
    suite._call("a-claiming-command", session=session, cwd=where),
    config=planted._a_config([suite._a_shared()], root=where), now=1000.0)
print("refused" if "hookSpecificOutput" in answer else "admitted")
"""


def _hold_hand_made_trees(check: Check, fresh: Callable[[str], Path]) -> None:
    import claim  # noqa: PLC0415
    import holder  # noqa: PLC0415

    where = fresh("hand-made-trees")
    where.mkdir(parents=True, exist_ok=True)
    main_at = Path(_a_published_base(where, branch="main-work")[2]).resolve()
    _in(main_at, "checkout", "--quiet", "main")
    trees = main_at / "trees" / "items"
    commit = "git commit -m 'a message'"

    def project(root: Path = main_at, kind: str = WORKTREE_KIND,
                tree_dir: str = "trees/items") -> _Loaded:
        loaded = _a_config_at_kind(kind, str(root))
        as_block(loaded.data["branch_model"])["tree_dir"] = tree_dir
        as_block(loaded.data["host"])["landing"] = {"protected": ["kept/*"]}
        loaded.data["loop_exempt"] = {"classes": [], "destination": "a-docs-branch"}
        return loaded

    def asked(cwd: Path, command: str = commit, stated: _Loaded | None = None) -> Block:
        return guard_answer(_call(command, cwd=str(cwd)), config=stated or project(), now=1000.0,
                            store=fresh("hand-made"), host=_a_host(listed=()))

    def refused(answer: Block) -> bool:
        inside = as_block(answer.get("hookSpecificOutput"))
        return inside.get("permissionDecision") == "deny" and HAND_MADE_CITATION in _said(answer)

    def by_hand(leaf: str, branch: str, *more: str) -> Path:
        _in(main_at, "worktree", "add", "--quiet", str(trees / leaf), "-b", branch, *more)
        return trees / leaf

    old = by_hand("by-hand", "chore/by-hand")
    _a_commit(old, "earlier.txt")
    (old / "base.txt").write_text("changed\n", encoding="utf-8")
    (old / "new.txt").write_text("untracked\n", encoding="utf-8")
    (old / "deep").mkdir()
    (old / "deep" / "new.txt").write_text("trailing \n", encoding="utf-8")
    (old / "picture.bin").write_bytes(bytes(range(256)))
    _in(old, "add", "base.txt")
    before = _in(old, "status", "--porcelain")

    def hold_refused(when: str) -> None:
        for label, cwd, command in (
                ("from inside it", old, commit),
                ("by its path from the shared checkout", main_at,
                 f"git -C {shlex.quote(str(old))} commit -m 'a message'"),
                ("after a `cd` into it", main_at,
                 f"cd {shlex.quote(str(old))} && git add -A && {commit}")):
            answered = asked(cwd, command)
            check(f"⛔ {when}, a commit {label} is refused, naming the claim command",
                  refused(answered) and "claim.py take --no-item" in _said(answered)
                  and "makes a new worktree" in _said(answered), _said(answered)[:300])
        check(f"⛔ {when}, the edits are as they were",
              _in(old, "status", "--porcelain") == before)

    hold_refused("in a worktree made by hand")
    _in(old, "push", "--quiet", "origin", "chore/by-hand")
    hold_refused("once its branch is pushed")
    adrift = by_hand("adrift", "chore/adrift")
    _in(adrift, "checkout", "--quiet", "--detach")
    check("⛔ a commit on a detached HEAD in one is refused", refused(asked(adrift)))
    kept_arm = hand_made_tree_guard

    def no_arm(*_args: object) -> Block:
        return {}

    setattr(enforce, "hand_made_tree_guard", no_arm)
    try:
        unarmed = asked(old)
    finally:
        setattr(enforce, "hand_made_tree_guard", kept_arm)
    check("with the refusal planted away that commit goes ahead", unarmed == {}, _said(unarmed))
    check("a command with no commit in it is free there", asked(old, "git status") == {})
    elsewhere_root = project()
    elsewhere_root.skills_root = str(where / "settings")
    check("⛔ the claim command carries the project's own skills root",
          f"--skills-root {shlex.quote(str(where / 'settings'))} "
          in _said(asked(old, stated=elsewhere_root)))
    check("⛔ and says how a version's branch is named as its base",
          "--grouping-value" in _said(asked(old)))

    unmade = shlex.quote(str(trees / "unmade"))
    for label, command in (
            ("made and entered", f"git worktree add {unmade} -b chore/unmade && cd {unmade} && "
                                 f"git add -A && {commit}"),
            ("made by a relative path", "git worktree add -b chore/unmade trees/items/unmade && "
                                        "git -C trees/items/unmade commit -m m"),
            ("made with its HEAD detached", f"git worktree add --detach {unmade} && "
                                            f"git -C {unmade} commit -m m")):
        answered = asked(main_at, command)
        check(f"⛔ a commit in the call that makes the worktree is refused, {label}",
              refused(answered) and "Nothing of it ran" in _said(answered)
              and "claim.py take --no-item" in _said(answered), _said(answered)[:300])
    for label, command in (
            ("on a protected branch", f"git worktree add {unmade} -b kept/two && cd {unmade} && "
                                      f"{commit}"),
            ("outside the project's tree directory",
             f"git worktree add {shlex.quote(str(where / 'aside'))} -b chore/aside && "
             f"git -C {shlex.quote(str(where / 'aside'))} commit -m m"),
            ("in a worktree the call claims", f"python3 claim.py take --no-item --branch "
                                              f"chore/unmade --tree {unmade} && cd {unmade} && "
                                              f"{commit}")):
        check(f"and one {label} is free", asked(main_at, command) == {},
              _said(asked(main_at, command)))

    told = [line.strip().replace("<branch>", "chore/carried").replace("<name>", "carried")
            for line in _said(asked(old)).splitlines() if line.startswith("  ")]
    environment = {**os.environ, holder.SESSION_ENV: "a-session-1009"}
    ran = [subprocess.run(line, shell=True, cwd=str(main_at), env=environment,
                          capture_output=True, text=True, check=False) for line in told]
    new = trees / "carried"
    shifted = [line.replace("carried", "shifted") for line in told]
    settings = {**environment, "GIT_CONFIG_COUNT": "2", "GIT_CONFIG_KEY_0": "diff.noprefix",
                "GIT_CONFIG_VALUE_0": "true", "GIT_CONFIG_KEY_1": "apply.whitespace",
                "GIT_CONFIG_VALUE_1": "error"}
    moved = [subprocess.run(line, shell=True, cwd=str(main_at), env=settings,
                            capture_output=True, text=True, check=False) for line in shifted]
    check("⛔ they carry the edits whatever form the person's git settings give a diff",
          all(one.returncode == 0 for one in moved)
          and (trees / "shifted" / "deep" / "new.txt").is_file(),
          "; ".join(one.stderr.strip() for one in moved))
    check("⛔ the commands the refusal gives, run as printed, all succeed",
          len(ran) == 4 and all(one.returncode == 0 for one in ran),
          "; ".join(one.stderr.strip() for one in ran))
    check("⛔ and the new worktree holds the edit, the untracked file, the binary file and the "
          "commit already made",
          all((new / name).is_file() and (new / name).read_bytes() == (old / name).read_bytes()
              for name in ("base.txt", "new.txt", "picture.bin", "earlier.txt")))
    check("⛔ where a commit is free, the change having no issue", asked(new) == {},
          _said(asked(new)))

    numbered, unnamed = trees / "7-x", trees / "unnamed"
    claim.take(str(main_at), "feature/7-x", str(numbered), item="7", session="a-session",
               skills_root=str(main_at))
    claim.take(str(main_at), "chore/unnamed", str(unnamed), no_item=True, session="",
               skills_root=str(main_at))
    check("a commit in a worktree claimed for an issue is free", asked(numbered) == {})
    check("⛔ and in one claimed by a session with no readable identity, which has no holder",
          holder.record_path(unnamed) is not None
          and not (holder.record_path(unnamed) or unnamed).exists() and asked(unnamed) == {},
          _said(asked(unnamed)))
    _in(main_at, "checkout", "--quiet", "main-work")
    _in(main_at, "worktree", "add", "--quiet", str(trees / "base"), "main")
    for label, tree in (("the integration branch", trees / "base"),
                        ("a protected branch", by_hand("kept", "kept/one")),
                        ("the branch exempt changes go to", by_hand("docs", "a-docs-branch"))):
        check(f"a commit on {label} in a worktree nobody claimed is free", asked(tree) == {},
              _said(asked(tree)))
    helper = main_at / ".claude" / "worktrees" / "agent-one"
    _in(main_at, "worktree", "add", "--quiet", str(helper), "-b", "a-helper")
    check("a commit in a worktree the harness made for a helper is free", asked(helper) == {})
    check("⛔ and so where the project keeps its own worktrees in the same place",
          asked(helper, stated=project(tree_dir=".claude/worktrees")) == {})
    attempt = trees / "7-x.attempts" / "1"
    _in(main_at, "worktree", "add", "--quiet", str(attempt), "-b", "an-attempt")
    check("a commit in an attempt's tree is free", asked(attempt) == {})
    elsewhere = where / "elsewhere"
    elsewhere.mkdir()
    other = Path(_a_published_base(elsewhere)[2])
    check("a commit in another repository's worktree is free",
          asked(old, stated=project(root=other)) == {})
    check("and in a project that does not use worktrees",
          asked(old, stated=project(kind="in_place")) == {})

    record = holder.record_path(old)
    if record is None:
        check("the fixture's record is where it is read", False)
        return
    record.write_text("{", encoding="utf-8")
    check("⛔ a commit where the holder record does not parse goes ahead", asked(old) == {})
    record.unlink()
    record.symlink_to(record.name)
    answered = asked(old)
    check("⛔ and where whether there is one cannot be read, which the answer says",
          "hookSpecificOutput" not in answered and "was not held" in _said(answered),
          _said(answered))


def _hold_the_local_pass(check: Check, fresh: Callable[[str], Path],
                         reason: Callable[[Block], str]) -> None:
    import config as reader  # noqa: PLC0415
    import local_checks as pass_  # noqa: PLC0415

    def denied(answer: Block) -> bool:
        return as_block(answer.get("hookSpecificOutput")).get("permissionDecision") == "deny"

    def no_host(_args: list[str], _root: str, _timeout: int) -> tuple[int, str]:
        return 0, "[]"

    def asked(root: str, command: str, runs: HostRunIn = no_host) -> Block:
        return guard_answer(_call(command, cwd=root, background=True), now=1000.0,
                            store=fresh("local-pass"), runs=runs, host=_a_host())

    def ran(root: str, *names: str) -> None:
        pass_.run(reader.load(root), root, list(names))

    checks = [pass_.a_check("Sound", "grep -q sound app/core.txt"),
              pass_.a_check("Reads the change", "true", not_locally="it reads the open change")]
    root = pass_.a_project(str(fresh("local-pass-on")), checks)
    push = "git push -u origin feature/1-a-change"
    check("a push that only publishes a claim starts no check and passes",
          not denied(asked(root, push)), reason(asked(root, push)))
    pass_.commit_in(root, "app/core.txt", "broken\n")
    check("a first push with no pass taken is refused, naming the check and the command to run",
          denied(asked(root, push)) and "Sound" in reason(asked(root, push))
          and "local_checks.py" in reason(asked(root, push)), reason(asked(root, push)))
    check("a check not yet run on this content is let through by itself",
          not denied(asked(root, "grep -q sound app/core.txt")))
    ran(root)
    check("a failed check refuses the first push, naming it and what it exited with",
          denied(asked(root, push)) and "Failed here: Sound" in reason(asked(root, push))
          and "exited 1" in reason(asked(root, push)), reason(asked(root, push)))
    check("a commit and its push in one call are refused as two calls to make",
          "Make it two calls" in reason(asked(root, "git commit -qam fix && git push")))
    pass_.commit_in(root, "app/core.txt", "sound again\n")
    for before_it in ("git checkout main", "git checkout -", "git switch main",
                      "git reset HEAD~1", "git pull"):
        check(f"and so is a push after `{before_it}`, whose commit is not the one read here",
              "Make it two calls" in reason(asked(root, f"{before_it} && git push origin HEAD")))
    check("a command that moves no commit asks for no second call",
          all("Make it two calls" not in reason(asked(root, f"{still} && git push"))
              for still in ("git reset -q", "git reset --hard HEAD", "git checkout -- app")))
    check("a push from a directory that cannot be read is refused, and never let through unread",
          all("could not be read as a git tree" in reason(asked(root, unread))
              for unread in ("cd $TREE && git push", "git -C $TREE push origin HEAD")))
    check("a fix not checked yet is refused, the old result being about another commit",
          denied(asked(root, push)))
    ran(root)
    check("the first push passes once the fix has passed here",
          not denied(asked(root, push)), reason(asked(root, push)))
    check("a check already green on exactly this content is refused, naming that result",
          ALREADY_GREEN_HERE in reason(asked(root, "grep -q sound app/core.txt")),
          reason(asked(root, "grep -q sound app/core.txt")))
    check("and so where the host cannot be read, the result here needing none",
          ALREADY_GREEN_HERE in reason(asked(root, "grep -q sound app/core.txt",
                                            lambda _args, _root, _timeout: (1, ""))))
    kept_at = Path(as_text(pass_.run(reader.load(root), root, [])["record"]))
    kept_text = kept_at.read_text(encoding="utf-8")
    loaded_record: object = json.loads(kept_text)
    earlier = as_block(as_value(loaded_record))
    for one in as_block(earlier["checks"]).values():
        as_block(one)["reused"] = "e" * 40
    kept_at.write_text(json.dumps(earlier), encoding="utf-8")
    said = reason(asked(root, "grep -q sound app/core.txt"))
    check("one that stands from an earlier commit is refused too, naming that commit",
          ALREADY_GREEN_HERE in said and "e" * 12 in said
          and "nothing it read has changed since" in said, said)
    check("and the push rests on it", not denied(asked(root, push)), reason(asked(root, push)))
    kept_at.write_text(kept_text, encoding="utf-8")
    published = str(Path(root).parent / "published.git")
    check("a push that names the remote by its address is answered by the same pass",
          not denied(asked(root, f"git push {published} feature/1-a-change")),
          reason(asked(root, f"git push {published} feature/1-a-change")))
    check("one the project leaves out of the pass keeps the refusal it has",
          THE_HOSTS_TO_RUN in reason(asked(root, "true")), reason(asked(root, "true")))
    _in(root, "push", "-q", "origin", "HEAD")
    made: list[Value] = [_a_run(workflow="Sound")]
    check("one the host has run on exactly this commit is refused, naming the run to read",
          f"{ALREADY_RUN}:" in reason(asked(root, "grep -q sound app/core.txt",
                                            _a_host_making(runs=made, jobs=None))),
          reason(asked(root, "grep -q sound app/core.txt",
                       _a_host_making(runs=made, jobs=None))))

    pass_.write_in(root, "app/core.txt", "an edit\n")
    check("an edit makes the green result out of date for the check itself",
          not denied(asked(root, "grep -q sound app/core.txt")))
    pass_.commit_in(root, "app/core.txt", "broken by a review fix\n")
    ran(root)
    check("a failed check refuses the push of a review fix",
          "Failed here: Sound" in reason(asked(root, "git push")), reason(asked(root, "git push")))
    pass_.commit_in(root, "app/core.txt", "sound after the review\n")
    ran(root)
    check("and passes once fixed", not denied(asked(root, "git push")),
          reason(asked(root, "git push")))

    _in(root, "push", "-q", "origin", "HEAD")
    _in(root, "checkout", "-q", "main")
    pass_.commit_in(root, "app/base.txt", "the base moved\n")
    _in(root, "push", "-q", "origin", "main")
    _in(root, "checkout", "-q", "feature/1-a-change")
    _in(root, "merge", "-q", "--no-commit", "--no-ff", "main")
    pass_.commit_in(root, "app/core.txt", "broken by the merge\n")
    ran(root)
    check("a failed check refuses the push of a base merge",
          "Failed here: Sound" in reason(asked(root, "git push")), reason(asked(root, "git push")))
    pass_.commit_in(root, "app/core.txt", "sound after the merge\n")
    ran(root)
    check("and passes once fixed after the merge", not denied(asked(root, "git push")),
          reason(asked(root, "git push")))

    _in(root, "checkout", "-q", "main")
    pass_.commit_in(root, "app/core.txt", "broken on main\n")
    check("a push to a held branch is read against its own copy on the remote",
          "Sound" in reason(asked(root, "git push origin main")),
          reason(asked(root, "git push origin main")))
    check("a push made from another directory is held to the configuration of the tree it pushes",
          denied(guard_answer(_call(f"git -C {root} push origin main",
                                    cwd=pass_.a_project(str(fresh("elsewhere")), [])),
                              now=1000.0, store=fresh("local-pass"), runs=no_host,
                              host=_a_host())))
    _in(root, "tag", "v1")
    for tagged in ("git push origin v1", "git push origin tag v1"):
        check(f"a tag starts no check: `{tagged}`", not denied(asked(root, tagged)),
              reason(asked(root, tagged)))
    check("and a branch pushed beside a tag is still read",
          "Sound" in reason(asked(root, "git push origin tag v1 main")),
          reason(asked(root, "git push origin tag v1 main")))

    main_only = pass_.a_project(str(fresh("main-only")), [
        pass_.a_check("Main only", "true", triggers=["push -> main"])])
    pass_.commit_in(main_only, "app/more.txt", "more\n")
    ran(main_only)
    _in(main_only, "push", "-q", "origin", "HEAD")
    onto_main = "git push origin HEAD:main"
    check("a commit another branch of the remote holds is still read for the branch it updates",
          "Main only" in reason(asked(main_only, onto_main)), reason(asked(main_only, onto_main)))
    check("and pushed again to the branch that holds it, it starts nothing",
          not denied(asked(main_only, "git push origin HEAD")),
          reason(asked(main_only, "git push origin HEAD")))
    check("a push onto another branch than the tree's names that branch in the command to run",
          "--branch main" in reason(asked(main_only, onto_main)),
          reason(asked(main_only, onto_main)))
    pass_.run(reader.load(main_only), main_only, [], onto="main")
    check("and passes once that command has run", not denied(asked(main_only, onto_main)),
          reason(asked(main_only, onto_main)))

    every: list[Value] = ["push -> main"]
    chosen = pass_.a_project(str(fresh("local-pass-chosen")), [
        pass_.a_check(name, f"echo {name}", triggers=[
            {"trigger": "pull_request -> *", "paths": [f"{name}/**"]}, *every])
        for name in ("near", "far")],
        {"selection": {"mode": "radius", "watched_by_all": ["guard.txt"]}},
        {"levels": {"radius": {"mode": "read", "guarded": ["guard.txt"], "irreversible": [],
                               "uncounted": [".claude/**"], "dependents": {"small": 9, "large": 99}}}},
        {"near/a.txt": "one\n", "far/a.txt": "one\n", "guard.txt": "one\n"})
    _in(chosen, "checkout", "-q", "-B", "feature/1-a-change")
    pass_.commit_in(chosen, "near/a.txt", "two\n")
    ran(chosen, "far")
    check("a push whose selected check has not run is refused, naming it and not the one left out",
          denied(asked(chosen, push)) and "near" in reason(asked(chosen, push))
          and "yet: near." in reason(asked(chosen, push)), reason(asked(chosen, push)))
    pass_.commit_in(chosen, "near/a.txt", "three\n")
    ran(chosen)
    head = _in(chosen, "rev-parse", "HEAD")
    kept = [pass_._names(one) for one in pass_.in_state(
        pass_.read_at(reader.load(chosen), chosen, str(head).strip(), "feature/1-a-change"),
        pass_.LEFT_OUT)]
    check("a push with a check left out by the change's radius goes through once the others passed",
          kept == ["far"] and not denied(asked(chosen, push)), f"{kept} {reason(asked(chosen, push))}")

    off = pass_.a_project(str(fresh("local-pass-off")), checks,
                          host={"run_checks_locally": False})
    pass_.commit_in(off, "app/core.txt", "broken\n")
    check("with the setting off a push is held to no local pass",
          not denied(asked(off, push)), reason(asked(off, push)))
    check("and a mirrored check is refused as the host's to run",
          THE_HOSTS_TO_RUN in reason(asked(off, "grep -q sound app/core.txt")))

    for here in (True, False):
        for whole in (True, False):
            for reached in (None, "sh units.sh --affected"):
                stated: Block = {"tier": "unit", "needs": [], "started": "automatic",
                                 "selects": "every case", "workflow": "Units"}
                if reached is not None:
                    stated["affected"] = {"command": reached}
                suite = pass_.a_project(
                    str(fresh(f"both-{here}-{whole}-{reached is None}")),
                    [pass_.a_check("Units", "sh units.sh")], host={"run_checks_locally": here},
                    more={"test_tiers": {"carrier": "list", "full_suite_locally": whole,
                                         "tiers": [stated]}},
                    files={"units.sh": "true\n"})
                pass_.commit_in(suite, "app/more.txt", "more\n")
                wanted = denied(asked(suite, push))
                runs = [as_text(one["runs"]) for one in as_blocks(as_blocks(
                    reader.load(suite).local_tests()["suites"])[0]["runs"])]
                refused = [one for one in runs if denied(asked(suite, one))]
                allowed = not denied(asked(suite, "sh units.sh"))
                combined = (f"run_checks_locally {here}, full_suite_locally {whole}, "
                            f"{'an' if reached else 'no'} affected command")
                check(f"{combined}: a push waits for the suite only where the setting is on, and "
                      "the suite is let through wherever anything asks for it",
                      wanted is here and allowed is (here or whole or reached is None),
                      f"asked for {wanted}, let through {allowed}")
                check(f"{combined}: what the local tests run is let through, the whole suite only "
                      "where no pass before the push runs it",
                      not refused and runs == ([reached] if reached and (here or not whole)
                                               else [] if here else ["sh units.sh"]),
                      f"runs {runs}, refused {refused}")

    import rules_files  # noqa: PLC0415

    gate = [pass_.a_check("Body", "true", triggers=[
        "pull_request(opened, edited, synchronize) -> *"])]
    merged = pass_.a_project(str(fresh("local-pass-merge")), gate, host={
        "repo": "an-owner/a-repository"})
    pass_.commit_in(merged, "app/more.txt", "more\n")
    ran(merged)
    kept_here = pass_.read_at(reader.load(merged), merged, _in(merged, "rev-parse", "HEAD"),
                              "feature/1-a-change")
    check("every check of the change to merge passed here", pass_.status_of(kept_here) == 0)
    approved = [record_body(MERGE_QUESTION, "yes, merge it now", "a-person",
                            "2026-01-01T00:00:00Z", A_HEAD, APPROVED)]

    def merging(status: str | None, conclusion: str = "") -> Block:
        listed: list[Value] = [] if status is None else [{
            "databaseId": 5, "status": status, "conclusion": conclusion, "event": "pull_request",
            "createdAt": "2026-01-01T00:05:00Z", "startedAt": "2026-01-01T00:05:00Z",
            "url": "https://a-host/runs/5"}]
        return guard_answer(_call(_land_call(), cwd=merged), config=reader.load(merged), now=1000.0,
                            store=fresh("local-pass-merge-ask"),
                            host=_a_host(comments=approved, gate=listed))

    def no_split(_root: str | Path, _base: str, _head: str, _config: Config) -> list[str]:
        return []

    read_split = rules_files.landing_reason
    setattr(rules_files, "landing_reason", no_split)
    try:
        by_run = {"red": merging("completed", "failure"), "missing": merging(None),
                  "unfinished": merging("in_progress"), "green": merging("completed", "success")}
    finally:
        setattr(rules_files, "landing_reason", read_split)
    for state in ("red", "missing", "unfinished"):
        check(f"with every check green here, an approved merge is refused on a {state} host run",
              denied(by_run[state]) and "Body" in reason(by_run[state]), reason(by_run[state]))
    check("and goes ahead once the host's run is green", by_run["green"] == {},
          repr(by_run["green"]))
    scripts = Path(__file__).resolve().parent
    reads_it = [name for name in ("land.py", "merge_policy.py", "host_checks.py", "port.py")
                if "local_checks" in (scripts / name).read_text(encoding="utf-8")]
    check("and nothing that admits a merge reads what passed here", not reads_it, repr(reads_it))


def _conflict_cases(check: Check, fresh: Callable[[str], Path]) -> None:
    import _base_conflict as conflict  # noqa: PLC0415
    import _conflict_watch_suite as watched  # noqa: PLC0415
    import _planted_bases as planted  # noqa: PLC0415

    a_pass = 'python3 "/a/toolkit/local_checks.py" run --root .'

    def stated(claimed_by: str) -> _Loaded:
        return _a_config([_a_resource(cap=1, wait_up_to=6, wait_holds_for=30,
                                      claimed_by=claimed_by)])

    def waits(config: _Loaded, store: Path, root: str) -> tuple[str, int]:
        return enforce.wait_unless_in_conflict(config, 1, within=3, cwd=root, session="first",
                                               store=store, every=planted.FAST)

    def held(name: str, config: _Loaded, command: str) -> Path:
        store = fresh(name)
        guard_answer(_call(command, session="holder", background=True), config=config,
                     now=time.time(), store=store)
        return store

    def line(store: Path) -> list[Value]:
        return [one.get("session") for _path, one in
                live_tickets(store, "a-held-thing", time.time())]

    with planted.read_at_once():
        here = planted.Planted(str(fresh("base-conflict")), "one")
        planted.committed(here.mine, "shared.txt", "one\nmine\nthree\n")
        local = stated("local_checks[.]py")
        store = held("base-conflict-line", local, a_pass)
        report, status = waits(local, store, here.mine)
        check("a wait on a branch with no conflict runs to its bound and keeps its place",
              status == 1 and line(store) == ["first"], report)
        lands = threading.Timer(1, here.moves, ("beside.txt", "beside, moved\n"))
        lands.start()
        report, status = waits(local, store, here.mine)
        lands.join()
        check("and so does one whose base moves with no conflict",
              status == 1 and line(store) == ["first"], report)
        lands = threading.Timer(1, here.moves, ("shared.txt", "one\ntheirs\nthree\n"))
        lands.start()
        report, status = waits(local, store, here.mine)
        lands.join()
        check("⛔ a conflict that arrives ends the wait, naming the file, before its bound",
              status == conflict.ENDED and "shared.txt" in report, report)
        check("and the place in line is given up", line(store) == [], str(line(store)))
        wait_for(local, 1, within=0.1, session="next", store=store)
        check("so the next session is first in line", line(store) == ["next"], str(line(store)))
        store = fresh("base-conflict-free")
        handed = enforce._hand_over

        def and_a_conflict(entry: Block, where: Path, key: str | None, session: str | None,
                           counted: int | None, moment: float, *,
                           asked: float | None = None) -> bool:
            given = handed(entry, where, key, session, counted, moment, asked=asked)
            seen.append(len(live_leases(where, time.time())))
            time.sleep(planted.FAST * 10)
            return given

        seen: list[int] = []
        answers = [conflict.Reading(conflict.CLEAN)]
        found = conflict.read(here.mine)

        def first_clean(*_places: object, **_named: object) -> conflict.Reading:
            return answers.pop(0) if answers else found

        with mock.patch.object(enforce, "_hand_over", and_a_conflict), \
                mock.patch.object(conflict, "read", first_clean):
            report, status = waits(local, store, here.mine)
        check("a place handed over as the conflict arrives is given up",
              status == conflict.ENDED and seen == [1] and not live_leases(store, time.time()),
              f"{report} {seen}")
        report, status = waits(local, store, here.mine)
        check("no place is handed to a branch already in conflict",
              status == conflict.ENDED and not live_leases(store, time.time()), report)
        planted.git(here.mine, "remote", "set-url", "origin", str(fresh("nothing-here")))
        store = held("base-conflict-unread", local, a_pass)
        report, status = waits(local, store, here.mine)
        check("a base that cannot be read ends no wait and gives up no place",
              status == 1 and line(store) == ["first"], report)
        with mock.patch.object(enforce, "_standing_in", return_value=(None, " no root")), \
                mock.patch.object(conflict, "read", side_effect=AssertionError("read")), \
                contextlib.redirect_stderr(io.StringIO()) as unread:
            report, status = waits(local, store, here.mine)
        check("a wait from outside every root reads no branch, and says so",
              status == 1 and "no root" in unread.getvalue(), f"{report} {unread.getvalue()}")
        probed = _a_config([_a_resource(cap=1, wait_up_to=6, wait_holds_for=30, probe_timeout=10,
                                        claimed_by="local_checks[.]py",
                                        probe=f"sh {here.mine}/asks.sh | cat")])
        noted = Path(here.mine) / "asks.pid"
        planted.written(here.mine, "asks.sh", f"echo $$ > {noted}\nexec sleep 20\n")
        answers = [conflict.Reading(conflict.CLEAN)]

        def once_it_counts(*_places: object, **_named: object) -> conflict.Reading:
            until = time.monotonic() + 5
            while not answers and time.monotonic() < until:
                if noted.exists() and noted.stat().st_size:
                    break
                time.sleep(0.05)
            return first_clean()

        with mock.patch.object(conflict, "read", once_it_counts):
            report, status = waits(probed, fresh("base-conflict-probe"), here.mine)
        check("a wait that ends while the project's own count runs leaves nothing of it running",
              status == conflict.ENDED and not planted.is_running(str(noted)), report)
        other = stated("a-claiming-command")
        store = held("base-conflict-other", other, "a-claiming-command")
        with mock.patch.object(conflict, "read", side_effect=AssertionError("read")):
            report, status = waits(other, store, here.mine)
        check("a wait for any other resource reads no base", status == 1, report)

        held_tree = watched.Tree(str(fresh("a-merge-held")), "one")
        merging = {**_call("git merge origin/main", session=watched.MINE), "cwd": held_tree.at,
                   "transcript_path": held_tree.transcript}

        def merges() -> str:
            return watched.refused(guard_answer(merging, config=_a_project([]), now=1000.0,
                                                store=fresh("a-merge-held-store")))

        check("a merge into an item's branch goes through the guard", merges() == "", merges())
        held_tree.says("a-test-writer")
        check("⛔ and is refused there while an agent that writes is running",
              "a-test-writer" in merges(), merges())


def self_test() -> int:  # noqa: PLR0915 -- one assertion per rule, read top to bottom
    import _planted_configs as planted_configs  # noqa: PLC0415

    out: list[str] = []
    failures: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        out.append(f"  {'ok  ' if ok else 'FAIL'}  {name}"
                   + (f" — {detail}" if detail and not ok else ""))
        if not ok:
            failures.append(name)

    def denied(answer: Block) -> bool:
        return as_block(answer.get("hookSpecificOutput", {})).get("permissionDecision") == "deny"

    def reason(answer: Block) -> str:
        return str(as_block(answer.get("hookSpecificOutput", {})).get(
            "permissionDecisionReason", ""))

    with tempfile.TemporaryDirectory() as directory:
        def fresh(name: str) -> Path:
            where = Path(directory) / name
            where.mkdir(parents=True, exist_ok=True)
            return where

        # ⛔ And the store several projects share: a suite on the machine's own would
        # give back a live session's place.
        setattr(sys.modules[__name__], "SHARED_BASE", fresh("a-shared-base"))
        setattr(lease_files, "SHARED_BASE", fresh("a-shared-base"))

        # ⛔ The per-session store under this directory rather than the machine's
        # own -- a second store beside the lease one above, and for the same
        # reason. The answer about an unresolvable configuration is said once per
        # session (§ 19), and every payload below names one session, so a suite
        # claiming on the real store asserts the message on its first run and
        # the silence on every run after it. ⚠️ Measured on this file: the second
        # run of it reddened both § 7 checks.
        os.environ["CLAUDE_PLUGIN_DATA"] = str(Path(directory) / "a-plugin-store")

        # ⛔ What every exit payload below names as its directory, and the reason
        # is the base-reading arm rather than the leases: that arm answers about
        # the tree the event names, so a payload naming `.` would point it at
        # this repository and reach the network from a suite that must not.
        outside = str(fresh("no-work-tree-at-all"))

        # --- a project with nothing exclusive -----------------------------
        out.append("A project with no capacity concept gets no capacity guard:")
        nothing = _a_config([])
        for command in (
            "a-claiming-command --with a-flag",
            "a-command-that-boots-something",
            "a-command naming a host, a port and a container",
        ):
            answered = guard_answer(
                _call(command), config=nothing, now=1000.0, store=fresh("none"),
                host=_a_host(comments=[]),
            )
            check(f"no answer for: {command[:48]}", answered == {}, repr(answered)[:120])
        check(
            "and no event gives anything back, there being nothing to give",
            release_answer(_exit("Stop", outside), config=nothing, now=1000.0,
                           store=fresh("none")) == {},
        )

        # --- the guard branches on the configuration and on nothing else ---
        out.append("")
        out.append("Every resource the guard names is one the configuration stated:")
        one = _a_config([_a_resource(name="the-first-thing", cap=1, claimed_by="claims-the-first")])
        two = _a_config([_a_resource(name="the-second-thing", cap=1, claimed_by="claims-the-second")])
        where = fresh("differential")
        first = guard_answer(_call("claims-the-first"), config=one, now=1000.0, store=where)
        check("a claiming call under one configuration takes a place", first == {})
        again = guard_answer(_call("claims-the-first", session="another"), config=one,
                             now=1000.0, store=where)
        check("and the next one is refused, the cap being one", denied(again))
        check("and the refusal names the resource the configuration named",
              "the-first-thing" in reason(again), reason(again)[:120])
        check("and names nothing the other configuration states",
              "the-second-thing" not in reason(again))
        check("the same call under the other configuration claims nothing",
              guard_answer(_call("claims-the-first"), config=two, now=1000.0,
                           store=fresh("differential-2")) == {})

        # --- what claims a place ------------------------------------------
        out.append("")
        out.append("A list of claiming commands is read where a command stands:")
        listed = _a_resource(
            claimed_by=[{"command": "./a-wrapper"},
                        {"command": "a-tool", "args_match": r"^compose (.* )?up\b"}],
            never_claims=[{"command": "./a-wrapper", "args_match": r"(^| )--status\b"},
                          {"command": "a-tool", "args_match": r"--dry-run\b"}],
        )

        def takes(command: str, entry: Block = listed,
                  launchers: list[Value] | None = None) -> bool:
            loaded = _a_config([entry])
            if launchers:
                loaded.data["command_position"] = {"launchers": launchers}
            at = Path(tempfile.mkdtemp(dir=directory))
            guard_answer(_call(command), config=loaded, now=1000.0, store=at)
            return bool(live_leases(at, 1000.0))

        for command in (
            "./a-wrapper build", "./a-wrapper", "a-wrapper build", "a-tool compose -f x up -d",
            "A=1 ./a-wrapper build", "cd x && ./a-wrapper build", "ls; a-tool compose up",
            "ls\n./a-wrapper build", "ls | ./a-wrapper build", "timeout 5 ./a-wrapper build",
            "env A=1 ./a-wrapper build", "! ./a-wrapper build", "echo $(./a-wrapper build)",
            "if ./a-wrapper build; then ls; fi", "while ! a-tool compose up; do ls; done",
            "until ./a-wrapper build; do ls; done",
            "cat > f <<'EOF'\nit's text\nEOF\n./a-wrapper build",
            "cat <<EOF | ./a-wrapper build\nit's text\nEOF",
            # A form that never claims spares its own position alone.
            "./a-wrapper --status && ./a-wrapper build", "./a-wrapper build; ./a-wrapper --status",
        ):
            check(f"a place is taken by: {command!r}", takes(command))
        for command in (
            "cat ./a-wrapper", "ls -l a-wrapper", "echo a-tool compose up",
            "grep -rn 'a-tool compose up' .", "printf '%s' './a-wrapper build'",
            'git commit -m "x; a-tool compose up"', "a-tool compose ps",
            "cat <<'EOF'\na-tool compose up\nEOF", "cat <<'EOF'\nit's\na-tool compose up\nEOF",
            "./a-wrapper --status", "timeout 5 ./a-wrapper --status",
            "a-tool compose --dry-run up", "another-a-wrapper build",
        ):
            check(f"no place is taken by: {command!r}", not takes(command))
        check("a listed launcher's inner command takes a place",
              takes("a-shell -c 'ls; ./a-wrapper build'",
                    launchers=[{"command": "a-shell", "string_flags": ["-c"]}]))
        check("a full resource refuses a claiming command and passes one that never claims",
              denied(guard_answer(_call("./a-wrapper build"), config=_a_config(
                  [{**listed, "cap": 1, "probe": "a-count"}]), now=1000.0,
                  store=fresh("listed-full"), probe=_a_probe(1)))
              and guard_answer(_call("./a-wrapper --status"), config=_a_config(
                  [{**listed, "cap": 1, "probe": "a-count"}]), now=1000.0,
                  store=fresh("listed-full"), probe=_a_probe(1)) == {})
        check("a single pattern is still searched for in the whole call",
              takes("echo a-claiming-command", entry=_a_resource())
              and takes("cd x && a-claiming-command", entry=_a_resource())
              and not takes("ls", entry=_a_resource()))

        # --- the exit paths -----------------------------------------------
        out.append("")
        out.append("Every exit path either gives the place back or is covered by the sweep:")
        paths = [
            ("the call finished", "PostToolUse", False),
            ("the call failed", "PostToolUseFailure", False),
            ("the turn ended", "Stop", False),
            ("an API error ended the turn", "StopFailure", False),
            ("the session ended", "SessionEnd", False),
            ("a subagent stopped", "SubagentStop", False),
        ]
        for label, event, background in paths:
            where = fresh(f"exit-{event}")
            config = _a_config([_a_resource(cap=1)])
            by: Block = {"agent_id": "an-agent"} if event == "SubagentStop" else {}
            check(f"{label}: the place is taken",
                  guard_answer({**_call("a-claiming-command", background=background), **by},
                               config=config, now=1000.0, store=where) == {})
            check(f"{label}: and the cap is then full",
                  denied(guard_answer(_call("a-claiming-command", session="another"),
                                      config=config, now=1000.0, store=where)))
            release_answer({**_exit(event, outside, command="a-claiming-command"), **by},
                           config=config, now=1000.0, store=where)
            check(f"{label}: and the place comes back on `{event}`",
                  guard_answer(_call("a-claiming-command", session="another"),
                               config=config, now=1001.0, store=where) == {})

        check("and every release event is one of those paths",
              {event for _label, event, _background in paths} == set(RELEASE_EVENTS))

        # ⛔ A failure is the exit of one call, so it gives back that call's place
        # and leaves its sibling's, rather than sweeping the session.
        where = fresh("exit-failed-sibling")
        config = _a_config([_a_resource(cap=2, subject="call")])
        guard_answer(_call("a-claiming-command --one"), config=config, now=1000.0, store=where)
        guard_answer(_call("a-claiming-command --two"), config=config, now=1000.0, store=where)
        release_answer(_exit("PostToolUseFailure", outside, command="a-claiming-command --one"),
                       config=config, now=1000.0, store=where)
        left = [lease.get("command") for _path, lease in live_leases(where, 1000.0)]
        check("a failed call gives back its own place and not its sibling's",
              left == ["a-claiming-command --two"], repr(left))

        # --- leases counted per repository (§ 7 → A lease) ---------------
        # ⛔ Real repositories and real work trees, and the store derived rather
        # than handed in: what is in question is what git resolves from inside a
        # tree, and a fixture that passed one store to both sessions would assert
        # the fixture. The machine's temp directory is swapped for this one so
        # the derived stores are written nowhere a later run reads.
        out.append("")
        out.append("Two trees of one repository count their leases in one store:")
        machine_temp = tempfile.tempdir
        tempfile.tempdir = str(fresh("a-temp-directory"))
        try:
            repository = fresh("one-repository").resolve()
            _in(repository, "init", "--quiet", "--initial-branch=main")
            for key, value in (("user.email", "a@repo"), ("user.name", "A Repo")):
                _in(repository, "config", key, value)
            _a_commit(repository, "base.txt")
            (repository / "a-project").mkdir()
            _a_commit(repository, "a-project/marker.txt")
            sibling = Path(directory).resolve() / "a-sibling-tree"
            _in(repository, "worktree", "add", "--quiet", "-b", "a-branch", str(sibling))
            check("the tree and the main checkout resolve one store",
                  store_for(repository) == store_for(sibling),
                  f"{store_for(repository)} vs {store_for(sibling)}")
            check("and so does the same project inside each of them",
                  store_for(repository / "a-project") == store_for(sibling / "a-project"))
            check("while two projects in one repository still count apart",
                  store_for(repository) != store_for(repository / "a-project"))

            entry = _a_resource(name="a-shared-stack", cap=1, subject="tree")
            in_a, in_b = _a_config([entry], root=str(repository)), _a_config(
                [entry], root=str(sibling))
            taken_here = guard_answer(_call("a-claiming-command", cwd=str(repository)),
                                      config=in_a,
                                now=1000.0, store=store_for(in_a.skills_root))
            check("a claiming call in one tree takes the place", taken_here == {},
                  repr(taken_here)[:120])
            queued = guard_answer(_call("a-claiming-command", session="another",
                                        cwd=str(sibling)),
                                  config=in_b, now=1000.0, store=store_for(in_b.skills_root))
            check("and one in the sibling tree is refused, with no probe to count it",
                  denied(queued), repr(queued)[:160])

            other = fresh("another-repository").resolve()
            _in(other, "init", "--quiet", "--initial-branch=main")
            check("two repositories on one machine never share a store",
                  store_for(other) != store_for(repository))
            elsewhere = guard_answer(
                _call("a-claiming-command", session="a-third", cwd=str(other)),
                config=_a_config([entry], root=str(other)), now=1000.0,
                store=store_for(other))
            check("so the other repository's call takes a place of its own",
                  elsewhere == {}, repr(elsewhere)[:120])

            bare_directory = fresh("no-repository-here").resolve()
            check("a directory with no repository is keyed by its own path, as before",
                  store_key(bare_directory, git=lambda _root, _args: (128, ""))
                  == str(bare_directory))
            check("and a git that answers nothing reads the same as no repository",
                  store_key(repository, git=lambda _root, _args: (1, ""))
                  == str(repository))

            # ⛔ The note store is reached on every guarded call, so a git
            # process there is paid by every project, resources or none.
            asked_git: list[tuple[str, list[str]]] = []
            real_git = _run_git

            def asking_git(directory: str, args: list[str]) -> tuple[int, str]:
                asked_git.append((directory, args))
                return 1, ""

            homes = [home for home in (enforce, exclusive, lease_files)
                     if hasattr(home, "_run_git")]
            for home in homes:
                setattr(home, "_run_git", asking_git)
            try:
                prompts_for(_a_config([], root=str(repository)), None)
            finally:
                for home in homes:
                    setattr(home, "_run_git", real_git)
            check("and the per-call note store asks git nothing", asked_git == [],
                  repr(asked_git)[:120])
        finally:
            tempfile.tempdir = machine_temp

        # ⛔ The path the harness publishes no event for. What is asserted is
        # not that an event fires: it is that the sweep at the end of the turn
        # releases a place whose call never reached a completion at all, which
        # is the only thing that can cover it.
        where = fresh("exit-denied")
        config = _a_config([_a_resource(cap=1)])
        guard_answer(_call("a-claiming-command"), config=config, now=1000.0, store=where)
        check("a call refused before it ran reaches no completion, and nothing registers one",
              "PermissionDecision" not in RELEASE_EVENTS
              and not any("denial" in event.lower() for event in RELEASE_EVENTS))
        check("so the end-of-turn sweep is what gives that place back",
              bool(release(where, "a-session", "session", "", 1000.0)))
        check("and the cap is free again",
              guard_answer(_call("a-claiming-command", session="another"), config=config,
                           now=1000.0, store=where) == {})

        # --- the backgrounded path ----------------------------------------
        out.append("")
        out.append("A backgrounded call's place is skipped by every sweep and expires instead:")
        where = fresh("background")
        config = _a_config([_a_resource(cap=1, ttl=120)])
        check("it is taken",
              guard_answer(_call("a-claiming-command", background=True), config=config,
                           now=1000.0, store=where) == {})
        for event in sorted(RELEASE_EVENTS):
            release_answer(_exit(event, outside, command="a-claiming-command"), config=config,
                           now=1000.0, store=where)
        check("and no event released it, the work still running",
              denied(guard_answer(_call("a-claiming-command", session="another"),
                                  config=config, now=1010.0, store=where)))
        check("and it is gone once its lifetime is up",
              guard_answer(_call("a-claiming-command", session="another"), config=config,
                           now=1121.0, store=where) == {})

        # --- how the end of background work is established -----------------
        out.append("")
        out.append("A backgrounded call's place is freed when its work has ended, as stated:")

        def left_at(config: Reading, where: Path, at: float,
                    probe: ShellRun | None = None) -> tuple[int, str]:
            held, _status = held_report(config, now=at, store=where, probe=probe)
            return len(live_leases(where, at)), held

        # ⛔ A process the suite starts, so that what is read is the machine's own
        # table and not the shape a fixture gave one.
        quoted = "sleep 60; echo \"it's a-claiming-command\""
        for subject in ("call", "tree"):
            where = fresh(f"background-process-{subject}")
            config = _a_config([_a_resource(cap=1, subject=subject, background_end="process")])
            guard_answer(_call(quoted, background=True), config=config, now=1000.0, store=where)
            launched = _exit("PostToolUse", ".", command=quoted)
            as_block(launched["tool_input"])["run_in_background"] = True
            work = subprocess.Popen(
                ["sh", "-c", "eval " + shlex.quote(quoted)], start_new_session=True,
                stdout=subprocess.DEVNULL,
            )
            try:
                said = _process_recorded(config, launched, "PostToolUse", now=1000.0, store=where)
                check(f"{subject}: the launched process is identified", said == "", said)
                count, held = left_at(config, where, 1500.0)
                check(f"{subject}: the place is held while the process runs",
                      count == 1 and "until it expires" not in held, held)
                check(f"{subject}: and another session is refused", denied(guard_answer(
                    _call("a-claiming-command", session="another", cwd=directory),
                    config=config, now=1500.0, store=where)))
                release_answer(_exit("Stop", outside), config=config, now=1500.0, store=where)
                check(f"{subject}: and no sweep frees it", len(live_leases(where, 1500.0)) == 1)
            finally:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(work.pid, signal.SIGKILL)
                work.wait()
            check(f"{subject}: and it is free on the next reading once the process has ended",
                  guard_answer(_call("a-claiming-command", session="another", cwd=directory),
                               config=config, now=1500.0, store=where) == {})

        where = fresh("background-waited")
        config = _a_config([_a_resource(cap=1, background_end="process", wait_up_to=5)])
        guard_answer(_call("a-claiming-command", background=True), config=config, now=1000.0,
                     store=where)
        path, lease = live_leases(where, 1000.0)[0]
        lease.update(processes=[[os.getpid(), "another start"]], space=_process_space())
        _rewrite(path, lease)
        printed, status = wait_for(config, 1, store=where, clock=itertools.count(1001).__next__,
                                   rest=lambda _seconds: None)
        check("an identifier reused by an unrelated process holds no place", status == 0, printed)

        line = {9: (1, "s", "an ancestor"), 10: (9, "s", "the hook")}
        shell = "sh -c eval 'a-claiming-command --it'\"'\"'s' < /dev/null"
        def same(_pid: int, listed: str) -> str:
            return listed

        command = "a-claiming-command --it's"
        check("a child of the harness carrying the command is the process",
              launched_process(command, {**line, 11: (9, "t", shell)}, set(), 10, same)
              == [11, "t"])
        check("one belonging to another session is not",
              launched_process(command, {**line, 11: (7, "t", shell)}, set(), 10, same) is None)
        check("two that match identify neither",
              launched_process(command, {**line, 11: (9, "t", shell), 12: (9, "t", shell)},
                               set(), 10, same) is None)
        check("and one already recorded is not matched again",
              launched_process(command, {**line, 11: (9, "t", shell), 12: (9, "t", shell)},
                               {(11, "t")}, 10, same) == [12, "t"])

        just_begun = "Thu Jan  1 00:16:41 1970"
        long_before = "Thu Jan  1 00:10:00 1970"
        started_beside: Table = {
            12: (9, just_begun, "another hook"), 13: (9, long_before, "a server"),
            14: (7, just_begun, "another session's"), 15: (9, "unread", "a start nobody reads")}

        def those(*pids: int) -> Table:
            return {pid: started_beside[pid] for pid in pids}

        def left_after(label: str, launched: Table, later: Table, at: float = 1001.0) -> int:
            where = fresh(f"background-early-{label}")
            config = _a_config([_a_resource(cap=1, ttl=120, background_end="process")])
            guard_answer(_call(command, background=True), config=config, now=1000.0, store=where)
            record_process(resources(config), where, "a-session", ".", command, 1000.0,
                           {**line, **launched}, 10, same)
            end_background(resources(config), where, at, ".", table={**line, **later}, started=same)
            return len(live_leases(where, at))

        check("work that ended before it was looked for gives its place back",
              left_after("gone", those(13, 14), those(13)) == 0)
        check("⛔ and not while anything the harness started since then runs",
              left_after("other", started_beside, those(12, 15)) == 1
              and left_after("unread", started_beside, those(15)) == 1)
        check("and it does once that has ended",
              left_after("then", started_beside, those(13, 14)) == 0)

        where = fresh("background-early-machine")
        config = _a_config([_a_resource(cap=1, ttl=120, background_end="process")])
        guard_answer(_call(command, background=True), config=config, now=1000.0, store=where)
        record_process(resources(config), where, "a-session", ".", command, 1000.0, line, 10, same)
        end_background(resources(config), where, 1001.0, ".")
        check("and with nothing else begun it is free on a reading of the machine's own table",
              not live_leases(where, 1001.0))
        upper: Table = {1: (0, "s", "the first process"), 17: (1, just_begun, "a system service")}
        check("what the harness's own parents start holds no place",
              left_after("above", upper, upper) == 0)
        wrapped: Table = {
            10: (18, "s", "the hook"), 18: (9, "s", "sh -c 'python3 enforce.py release'")}
        check("⛔ and the harness is found behind the shell a hook runs in",
              left_after("behind", {**wrapped, **those(12)}, those(12)) == 1)

        where = fresh("background-early-beside")
        config = _a_config([_a_resource(name=its_command, cap=1, ttl=120, background_end="process",
                                        claimed_by=[{"command": its_command}])
                            for its_command in ("claim-one", "claim-two")])
        two_running: Table = {**line, 11: (9, just_begun, "sh -c claim-two")}
        for its_command in ("claim-one", "claim-two"):
            guard_answer(_call(its_command, background=True), config=config, now=1000.0, store=where)
        for its_command in ("claim-one", "claim-two"):
            record_process(resources(config), where, "a-session", ".", its_command, 1000.0,
                           two_running, 10, same)
        end_background(resources(config), where, 1001.0, ".", table=two_running, started=same)
        check("⛔ a launch that ended early takes no other launch's process from it",
              [[11, just_begun]] in [lease.get("processes")
                                     for _path, lease in live_leases(where, 1001.0)])

        outsider: Table = {16: (7, just_begun, shell)}
        check("⛔ and not while a process of another parent, begun since then, carries the command",
              left_after("elsewhere", outsider, outsider) == 1
              and left_after("elsewhere-ended", outsider, {}) == 0)
        check("⛔ two that match still wait for expiry", left_after(
            "two", {11: (9, just_begun, shell), 12: (9, just_begun, shell)}, {}) == 1)

        where = fresh("background-two")
        config = _a_config([_a_resource(cap=1, subject="tree", background_end="process")])
        guard_answer(_call(command, background=True), config=config, now=1000.0, store=where)
        table = {**line, 11: (9, "t", shell)}
        record_process(resources(config), where, "a-session", ".", command, 1000.0,
                       table, 10, same)
        table[12] = (9, "t", shell)
        record_process(resources(config), where, "a-session", ".", command, 1000.0,
                       table, 10, same)
        del table[12]
        end_background(resources(config), where, 1001.0, ".", table=table, started=same)
        check("a tree's place outlives the second of two pieces of work, the first still running",
              len(live_leases(where, 1001.0)) == 1)
        del table[11]
        end_background(resources(config), where, 1001.0, ".", table=table, started=same)
        check("and is freed once both have ended", not live_leases(where, 1001.0))

        changes: tuple[tuple[str, Block, str], ...] = (
            ("a process never identified", {}, "not identified"),
            ("one of two never identified",
             {"processes": [[1, "s"]], "unidentified": True, "space": _process_space()},
             "not identified"),
            ("an identifier from another process space",
             {"processes": [[1, "s"]], "space": "another"}, "identifier means another"),
        )
        for label, change, reason_given in changes:
            where = fresh(f"background-{label}")
            config = _a_config([_a_resource(cap=1, ttl=120, background_end="process")])
            guard_answer(_call("a-claiming-command", background=True), config=config,
                         now=1000.0, store=where)
            path, lease = live_leases(where, 1000.0)[0]
            lease.update(change)
            _rewrite(path, lease)
            count, held = left_at(config, where, 1100.0)
            check(f"{label}: the place is held and the report says it waits for expiry",
                  count == 1 and "counting until it expires" in held and reason_given in held,
                  held)
            refusal = guard_answer(_call("a-claiming-command", session="another"), config=config,
                                   now=1100.0, store=where)
            check(f"{label}: and the refusal says so",
                  denied(refusal) and "until it expires" in reason(refusal), reason(refusal))
            count, _held = left_at(config, where, 1121.0)
            check(f"{label}: and its lifetime frees it", count == 0)

        unread = _process_ended(
            {"processes": [[1, "s"]], "space": _process_space()}, None, same)
        check("a process table that cannot be read ends nothing",
              unread[0] is False and "could not be read" in unread[1], repr(unread))

        where = fresh("background-unfound")
        config = _a_config([_a_resource(cap=1, background_end="process")])
        run_by_two = "sleep 60; a-claiming-command"
        guard_answer(_call(run_by_two, background=True), config=config, now=1000.0, store=where)
        launched = _exit("PostToolUse", outside, command=run_by_two)
        as_block(launched["tool_input"])["run_in_background"] = True
        twins = [subprocess.Popen(["sh", "-c", run_by_two], start_new_session=True) for _ in range(2)]
        try:
            reported = release_answer(launched, config=config, now=1000.0, store=where)
        finally:
            for twin in twins:
                os.killpg(twin.pid, signal.SIGKILL)
                twin.wait()
        check("a launch whose process cannot be told is reported at the launch",
              "counts until it expires" in str(reported.get("systemMessage", "")),
              repr(reported))

        where = fresh("background-launcher")
        config = _a_config([_a_resource(cap=1, background_end="process",
                                        claimed_by=[{"command": "a-claiming-command"}])])
        config.data["command_position"] = {
            "launchers": [{"command": "a-shell", "string_flags": ["-c"]}]}
        inner = "a-shell -c 'a-claiming-command'"
        guard_answer(_call(inner, background=True), config=config, now=1000.0, store=where)
        launched = _exit("PostToolUse", outside, command=inner)
        as_block(launched["tool_input"])["run_in_background"] = True
        release_answer(launched, config=config, now=1000.0, store=where)
        path, lease = live_leases(where, 1000.0)[0]
        check("a launch that claims through a listed launcher is looked for too",
              "begun_since" in lease, repr(lease))
        lease.pop("begun_since", None)
        lease.update(processes=[[os.getpid(), "another start"]], space=_process_space())
        _rewrite(path, lease)
        check("and its ended work frees the place for a call through one",
              guard_answer(_call(inner, session="another"), config=config, now=1001.0,
                           store=where) == {})

        asked: list[dict[str, str]] = []

        def answering(code: int, printed: str) -> ShellRun:
            def run(_command: str, _root: str | Path, _limit: float,
                    told: dict[str, str] | None = None) -> tuple[int, str]:
                asked.append(told if told is not None else {})
                return code, printed
            return run

        config = _a_config([_a_resource(cap=1, ttl=120, background_end="probe", background_grace=10,
                                        background_probe="a-command-that-says")])
        for label, code, printed, asked_at, kept, said_so in (
            ("ended, past the grace", 0, "ended\n", 1011.0, 0, False),
            ("ended, inside the grace", 0, "ended\n", 1010.0, 1, False),
            ("running", 0, "running\n", 1011.0, 1, False),
            ("nothing printed", 0, "", 1011.0, 1, True),
            ("ended, and a failed exit", 1, "ended\n", 1011.0, 1, True),
            ("running, past the lifetime", 0, "running\n", 1120.0, 0, False),
        ):
            where = fresh(f"background-probe-{label}")
            guard_answer(_call("a-claiming-command", background=True), config=config,
                         now=1000.0, store=where)
            count, held = left_at(config, where, asked_at, answering(code, printed))
            check(f"a probe saying {label}: {'kept' if kept else 'freed'}",
                  count == kept and ("counting until it expires" in held) == said_so, held)
        check("and the probe is told which place it is asked about",
              bool(asked) and all(told["MJOLNIR_PLACE_COMMAND"] == "a-claiming-command"
                                  and told["MJOLNIR_PLACE_KEY"] for told in asked), repr(asked))
        check("what the probe is told reaches a command run for real",
              _run_in_shell('printf %s "$MJOLNIR_PLACE_KEY"', ".", 5,
                            {"MJOLNIR_PLACE_KEY": "a-key"}) == (0, "a-key"))
        where = fresh("background-probe-waited")
        spent = _a_config([_a_resource(cap=1, wait_up_to=60, probe="a-count", ttl=120,
                                       background_end="probe", background_grace=1,
                                       background_probe="a-command-that-says")])
        guard_answer(_call("a-claiming-command", background=True), config=spent, now=1000.0,
                     store=where, probe=_a_probe(prints="0"))
        at: list[float] = [1010.0]
        limits: list[float] = []

        def slow(_command: str, _root: str | Path, limit: float,
                 told: dict[str, str] | None = None) -> tuple[int, str]:
            if told is None:
                at[0] += 4
                return 0, "1"
            limits.append(limit)
            return 0, "running"

        def rests(seconds: float) -> None:
            at[0] += seconds

        wait_for(spent, 1, within=5, store=where, probe=slow, clock=lambda: at[0], rest=rests)
        check("a wait gives the background probe only the time its count left",
              bool(limits) and max(limits) <= 1, repr(limits))
        where = fresh("background-probe-foreground")
        guard_answer(_call("a-claiming-command"), config=config, now=1000.0, store=where)
        check("a call not put in the background is not asked about",
              left_at(config, where, 1050.0, answering(0, "ended"))[0] == 1)

        expiries: tuple[Block, ...] = ({}, {"background_end": "expiry"})
        for expiry in expiries:
            where = fresh(f"background-expiry-{len(expiry)}")
            config = _a_config([_a_resource(cap=1, ttl=120, **expiry)])
            guard_answer(_call("a-claiming-command", background=True), config=config,
                         now=1000.0, store=where)
            launched = _exit("PostToolUse", outside, command="a-claiming-command")
            as_block(launched["tool_input"])["run_in_background"] = True
            check("expiry alone, stated or not: nothing is said at launch",
                  release_answer(launched, config=config, now=1000.0, store=where) == {})
            count, held = left_at(config, where, 1119.0)
            check("and it is held to the end of its lifetime, with nothing reported",
                  count == 1 and "until it expires" not in held, held)

        # --- the sum, and the maximum that let a third through -------------
        out.append("")
        out.append("What is compared against the cap is the sum, never the maximum:")
        where = fresh("sum")
        config = _a_config([_a_resource(cap=2, probe="a-command-that-counts-them")])
        taken = guard_answer(_call("a-claiming-command"), config=config, now=1000.0,
                             store=where, probe=_a_probe(count=1))
        check("a call joins a resource the probe already reports one of", taken == {})
        third = guard_answer(_call("a-claiming-command", session="another"), config=config,
                             now=1000.0, store=where, probe=_a_probe(count=1))
        check("and the next is refused: one reported plus one young lease is the cap",
              denied(third), repr(third)[:140])
        leases = live_leases(where, 1000.0)
        standing, keys, _added = occupancy(
            as_blocks(config.get("branch_model.exclusive_resources"))[0], leases, 1, 1000.0)
        check("the sum is what reached the cap", standing == 2, f"was {standing}")
        check("and a maximum would have left a place free",
              max(1, len(keys)) < 2, f"maximum was {max(1, len(keys))}")

        out.append("")
        out.append("A holder is counted once, whether its lease, the probe or both report it:")

        def second_call(label: str, at: float, stated: Block, count: int = 1,
                        session: str = "another",
                        cwd: str | None = None) -> tuple[Block, Path, _Loaded]:
            where = fresh(label)
            config = _a_config([_a_resource(**stated)])
            first = _call("a-claiming-command")
            later = _call("a-claiming-command", session=session)
            if cwd is not None:
                first["cwd"] = later["cwd"] = cwd
            guard_answer(first, config=config, now=1000.0, store=where, probe=_a_probe(count=0))
            answer = guard_answer(later, config=config, now=at, store=where,
                                  probe=_a_probe(count=count))
            return answer, where, config

        graced: Block = {"cap": 2, "probe": "a-command-that-counts-them", "grace": 60}
        check("a lease past its grace is not added to the probe's count",
              second_call("grace-past", 1061.0, graced)[0] == {})
        check("one exactly at its grace still is",
              denied(second_call("grace-at", 1060.0, graced)[0]))
        check("a build started outside the loop and a just-launched one count as two",
              denied(second_call("grace-young", 1001.0, graced)[0]))
        check("a project stating no grace adds every live lease, however old",
              denied(second_call("grace-unstated", 1500.0, {**graced, "grace": None})[0]))
        check("a resource with no probe is counted by its leases alone, grace or none",
              denied(second_call("grace-no-probe", 1061.0,
                                 {"cap": 1, "probe": None, "grace": 60})[0]))
        check("a tree past its grace still holds its own place at a full cap",
              second_call("grace-own", 1061.0, {**graced, "cap": 1, "subject": "tree"},
                          cwd=str(outside))[0] == {})
        _answer, where, config = second_call("grace-report", 1061.0, graced)
        printed, _ = held_report(config, now=1061.0, store=where, probe=_a_probe(count=1))
        check("the report adds only the young lease and names the one left out",
              "1 lease(s) still counting, so 2 against" in printed
              and printed.count("past its grace") == 1, " ".join(printed.split())[:200])
        printed, _ = held_report(config, now=1061.0, store=where, probe=_a_probe(code=1))
        check("and leaves none out where the count could not be established",
              "2 lease(s) still counting" in printed and "past its grace" not in printed,
              " ".join(printed.split())[:200])

        limits = []

        def _a_timed_probe(_command: str, _root: str | Path, timeout: float,
                           _told: dict[str, str] | None = None) -> tuple[int, str]:
            limits.append(timeout)
            return 0, "0\n"

        probe_count(_a_resource(probe="a-command", probe_timeout=7), outside, run=_a_timed_probe)
        probe_count(_a_resource(probe="a-command"), outside, run=_a_timed_probe)
        check("a stated probe time limit is the one used, and an unstated one is unchanged",
              limits == [7, 5], repr(limits))

        out.append("")
        out.append("A wait is bounded, holds nothing, and refuses naming who holds the places:")

        class _Clock:
            def __init__(self) -> None:
                self.at = 1000.0
                self.rests: list[float] = []

            def now(self) -> float:
                return self.at

            def rest(self, seconds: float) -> None:
                self.rests.append(seconds)
                self.at += seconds

        def waited(label: str, probe: Callable[[_Clock], ShellRun] | None = None,
                   within: float | None = None, held: bool = True, cwd: str = ".",
                   on_rest: Callable[[Path, _Clock], object] | None = None,
                   **entry: Value) -> tuple[str, int, _Clock, Path]:
            where = fresh(label)
            config = _a_config([_a_resource(cap=1, **entry)])
            if held:
                guard_answer(_call("a-claiming-command", cwd=cwd), config=config, now=1000.0,
                             store=where, probe=_a_probe(count=0))
            clock = _Clock()

            def rest(seconds: float) -> None:
                clock.rest(seconds)
                if on_rest:
                    on_rest(where, clock)

            report, status = wait_for(config, 1, within=within, cwd=cwd, store=where,
                                      probe=probe(clock) if probe else _a_probe(count=0),
                                      clock=clock.now, rest=rest)
            return report, status, clock, where

        report, status, clock, where = waited("wait-out", wait_up_to=7)
        check("a wait that runs out refuses", status == 1, report[:140])
        check("naming who holds the place", "session a-session" in report, report[:200])
        check("and never past its bound", clock.at == 1007.0, str(clock.at))
        check("and it wrote no lease of its own", len(live_leases(where, 1000.0)) == 1)
        _r, _s, clock, _w = waited("wait-within", wait_up_to=60, within=3)
        check("a caller with less time waits that long and no longer", clock.at == 1003.0,
              str(clock.at))
        _r, _s, clock, _w = waited("wait-within-more", wait_up_to=5, within=60)
        check("and one with more is still held to the bound", clock.at == 1005.0, str(clock.at))
        report, status, clock, _w = waited(
            "wait-freed", wait_up_to=60,
            on_rest=lambda where, _c: release(where, "a-session", "session", "", 1000.0))
        check("a place given back ends the wait", status == 0 and clock.at == 1002.0, report)
        report, status, clock, _w = waited("wait-expired", wait_up_to=60, ttl=5)
        check("and so does a lease that expires", status == 0 and clock.at < 1010.0, report)
        report, status, clock, _w = waited("wait-none")
        check("a resource stating no wait is refused at once", status == 1 and not clock.rests
              and "states no wait" in report, report)
        report, status, clock, _w = waited("wait-null", wait_up_to=None)
        check("and one stating refuse is the same", status == 1 and not clock.rests, report)
        report, status, clock, _w = waited("wait-free", held=False, wait_up_to=60)
        check("a free place is answered without resting", status == 0 and not clock.rests, report)
        report, status, clock, _w = waited("wait-own", wait_up_to=60, subject="tree",
                                           cwd=str(outside))
        check("a tree already holding its place is not made to wait",
              status == 0 and not clock.rests, report)
        limits_given: list[float] = []

        def slowly(clock: _Clock) -> ShellRun:
            def run(_command: str, _root: str | Path, limit: float,
                    _told: dict[str, str] | None = None) -> tuple[int, str]:
                limits_given.append(limit)
                clock.at += 4
                return 0, "1\n"
            return run

        where = fresh("wait-slow")
        config = _a_config([_a_resource(cap=1, probe="a-command", wait_up_to=9)])
        # ⛔ A session's lease beside the probe's count, so the wait has a holder that can
        # leave and rests: a count with no lease behind it is stopped at once (issue 727).
        guard_answer(_call("a-claiming-command"), config=config, now=1000.0, store=where,
                     probe=_a_probe(count=0))
        clock = _Clock()
        report, status = wait_for(config, 1, store=where, probe=slowly(clock), clock=clock.now,
                                  rest=clock.rest)
        check("a probe is given no longer than the wait has left",
              status == 1 and limits_given == [5, 3.0], f"{status} {limits_given}")
        report, status = wait_for(config, 1, store=where, probe=_a_probe(code=1),
                                  clock=_Clock().now, rest=_Clock().rest)
        check("a count nobody can read is reported and not waited on",
              status == 0 and "no place" in report, report)
        limits_given.clear()
        clock = _Clock()
        wait_for(config, 1, within=3, store=where, probe=slowly(clock), clock=clock.now,
                 rest=clock.rest)
        check("and the first one no longer than its caller has", limits_given == [3],
              repr(limits_given))
        for seconds in (0, -1, float("nan")):
            check(f"a caller with {seconds} seconds is misuse",
                  wait_for(config, 1, within=seconds, store=where)[1] == 2)
        check("a resource that is not stated is misuse",
              wait_for(config, 2, store=where)[1] == 2)

        out.append("")
        out.append("A wait no holder will end stops at once, and every holder is named with its "
                   "kind:")
        stack = "the main checkout's stack"
        naming = _a_probe(prints=f"{stack}\n")

        def unowned(label: str, probe: ShellRun, held: bool = False,
                    **entry: Value) -> tuple[str, int, _Clock, Path, _Loaded]:
            where = fresh(label)
            stated: Block = {"cap": 1, "probe": "a-command", "wait_up_to": 3600}
            stated.update(entry)
            config = _a_config([_a_resource(**stated)])
            if held:
                guard_answer(_call("a-claiming-command"), config=config, now=1000.0,
                             store=where,
                             probe=_a_probe(prints="" if stated.get("probe_prints") else "0\n"))
            clock = _Clock()
            report, status = wait_for(config, 1, store=where, probe=probe, clock=clock.now,
                                      rest=clock.rest)
            return report, status, clock, where, config

        report, status, clock, _w, _c = unowned("unowned-named", naming, probe_prints="holders")
        check("a probe's holder with no lease behind it stops the wait within one reading",
              status == 1 and not clock.rests, report[:200])
        check("naming the holder as the probe's, inferred, and the person's call",
              f"{stack}, the probe's" in report and "inferred" in report
              and "person's call" in report, report)
        report, status, clock, _w, _c = unowned("unowned-count", _a_probe(count=1))
        check("a counting probe's place with no lease stops it too, said to be unnamed",
              status == 1 and not clock.rests and "unnamed" in report, report)
        report, status, clock, _w, _c = unowned(
            "unowned-standing", naming, held=True, probe_prints="holders",
            standing=["main checkout"])
        check("a holder the project marks standing stops it even beside a session's lease",
              status == 1 and not clock.rests and "stated" in report
              and "stated standing by the project" in report, report)
        report, status, clock, _w, _c = unowned(
            "unowned-leased", naming, held=True, probe_prints="holders", ttl=7200)
        check("a probe's holder beside a session's lease is still waited on",
              status == 1 and bool(clock.rests) and "inferred" not in report, report[:200])
        report, status, clock, _w, _c = unowned(
            "unowned-later", _a_probe(count=1), held=True, ttl=5, wait_up_to=60)
        check("a lease ending mid-wait leaves work that may be ending, so the wait runs on",
              status == 1 and clock.at == 1060.0 and "inferred" not in report,
              f"{clock.at} {report[:200]}")
        report, status, clock, _w, _c = unowned(
            "unowned-leased", naming, held=True, probe_prints="holders", ttl=7200)
        check("and the refusal after the bound names each holder with its kind",
              "a lease of session a-session" in report and f"{stack}, the probe's" in report,
              report)
        lined = _a_config([_a_resource(cap=1, probe="a-command", wait_up_to=3600,
                                       wait_holds_for=30, probe_prints="holders")])
        where = fresh("unowned-lined")
        clock = _Clock()
        report, status = wait_for(lined, 1, session="first", store=where, probe=naming,
                                  clock=clock.now, rest=clock.rest)
        check("a stopped wait leaves no place in line behind it",
              status == 1 and not live_tickets(where, "a-held-thing", clock.at), report[:200])
        _r, _s, _c2, where, config = unowned("unowned-held", naming, held=True,
                                             probe_prints="holders", ttl=7200)
        printed, _ = held_report(config, now=1000.0, store=where, probe=naming)
        check("the report names the session's lease and the probe's holder, each as its kind",
              "a lease of session a-session" in printed and f"{stack}, the probe's" in printed,
              printed)
        check("⛔ and the claiming route beside them, a pattern-form `claimed_by` as its pattern",
              "claimed through: a call matching `a-claiming-command`" in printed, printed)
        routed = _a_config([_a_resource(cap=1, probe="a-command", probe_prints="holders",
                                        claimed_by=[{"command": "./a-wrapper",
                                                     "args_match": "^up"},
                                                    {"command": "a-deploy"}])])
        printed, _ = held_report(routed, now=1000.0, store=fresh("held-route-list"),
                                 probe=naming)
        check("⛔ a list-form `claimed_by` names each command with its argument pattern, beside "
              "the probe's holders",
              "claimed through: `./a-wrapper` with arguments matching `^up`; `a-deploy`"
              in printed and f"{stack}, the probe's" in printed, printed)
        lined_count, lined_holders, _none = probe_reading(
            _a_resource(probe="a-command", probe_prints="holders"), outside,
            run=_a_probe(prints="one\n\ntwo\n"))
        check("a probe printing holders counts them by line",
              lined_count == 2 and lined_holders == ["one", "two"])

        out.append("")
        out.append("A wait for the full local pass ends when the branch conflicts with its base:")
        _conflict_cases(check, fresh)

        # ⛔ The guard answers at once whatever a resource states: waiting in a
        # hook is what its own time limit ends.
        guarding: tuple[tuple[str, Block, bool], ...] = (
            ("wait-guard", {"wait_up_to": 600}, True), ("wait-guard-none", {}, False))
        for label, waits_stated, named in guarding:
            where = fresh(label)
            config = _a_config([_a_resource(cap=1, **waits_stated)])
            guard_answer(_call("a-claiming-command"), config=config, now=1000.0, store=where)
            before = time.monotonic()
            answered = guard_answer(_call("a-claiming-command", session="another"),
                                    config=config, now=1000.0, store=where)
            check(f"{label}: a full resource is refused without waiting",
                  denied(answered) and time.monotonic() - before < 5)
            check(f"{label}: the wait is " + ("named" if named else "not named"),
                  (f"`python3 \"{Path(enforce.__file__).resolve()}\" wait --resource 1" in reason(answered))
                  is named, reason(answered)[-160:])

        out.append("")
        out.append("A resource that keeps a line serves its waits in arrival order, each one "
                   "ending holding its place:")
        lined = _a_config([_a_resource(cap=1, wait_up_to=1, wait_holds_for=30)])
        where = fresh("line")
        shared = _Clock()

        def claim(session: str) -> Block:
            return guard_answer(_call("a-claiming-command", session=session), config=lined,
                                now=shared.at, store=where)

        def wait_as(session: str) -> tuple[str, int]:
            return wait_for(lined, 1, session=session, store=where, clock=shared.now,
                            rest=shared.rest)

        def done(session: str) -> None:
            release(where, session, "call", "a-claiming-command", shared.at)

        check("a holder is admitted", not denied(claim("holder")))
        refused = claim("first")
        check("a full resource with a line names the wait with the session it holds for",
              denied(refused) and '--session "first"' in reason(refused), reason(refused)[-220:])
        check("a refused caller that never waits takes no ticket",
              live_tickets(where, "a-held-thing", shared.at) == [])
        for session in ("first", "second", "third"):
            report, status = wait_as(session)
            check(f"{session}: a wait that runs out keeps its place in line",
                  status == 1 and "in line" in report, report[-160:])
        order = [t.get("session") for _p, t in live_tickets(where, "a-held-thing", shared.at)]
        check("the line is the order the waits began in", order == ["first", "second", "third"],
              repr(order))
        done("holder")
        report, status = wait_as("third")
        check("a place coming back is not taken by a waiter behind others", status == 1,
              report[:160])
        report, status = wait_as("second")
        check("nor by the second", status == 1, report[:160])
        check("a caller that never waited is refused while the line holds the place",
              denied(claim("fourth")), reason(claim("fourth"))[-160:])
        report, status = wait_as("first")
        check("the first arrival's wait ends holding the place", status == 0 and "held" in report,
              report)
        check("and a session arriving at that moment is refused", denied(claim("fourth")))
        check("the waiter's next claiming call is the one admitted", not denied(claim("first")))
        check("and the place it was handed is the one it holds, not a second",
              len([1 for _p, lease in live_leases(where, shared.at)
                   if lease.get("resource") == "a-held-thing"]) == 1)
        done("first")
        report, status = wait_as("third")
        check("the third still waits behind the second", status == 1, report[:160])
        report, status = wait_as("second")
        check("and the second is served next", status == 0, report)
        claim("second")
        done("second")
        report, status = wait_as("third")
        check("and the third after it", status == 0, report)

        where = fresh("line-stale")
        stale = _Clock()
        guard_answer(_call("a-claiming-command", session="holder"), config=lined,
                     now=stale.at, store=where)
        wait_for(lined, 1, session="gone", store=where, clock=stale.now, rest=stale.rest)
        stale.at += 31
        check("a place in line nobody keeps is given up after `wait_holds_for`",
              live_tickets(where, "a-held-thing", stale.at) == [])
        where = fresh("line-unclaimed")
        unclaimed = _Clock()
        wait_for(lined, 1, session="idle", store=where, clock=unclaimed.now,
                 rest=unclaimed.rest)
        check("a free place is held for the waiter",
              len(live_leases(where, unclaimed.at)) == 1)
        check("and given back when no call comes for it",
              live_leases(where, unclaimed.at + 31) == [])
        check("a wait for a resource keeping a line names its session or is misuse",
              wait_for(lined, 1, store=where)[1] == 2)

        treed = _a_config([_a_resource(cap=2, subject="tree", wait_up_to=1,
                                       wait_holds_for=30)])
        where = fresh("line-tree")
        trees = {name: fresh(f"line-tree-{name}") for name in ("t", "x", "y", "c")}
        in_sibling = _Clock()

        def claim_in(session: str, tree: str) -> Block:
            return guard_answer(_call("a-claiming-command", session=session,
                                      cwd=str(trees[tree])),
                                config=treed, now=in_sibling.at, store=where)

        claim_in("x", "x")
        claim_in("y", "y")
        wait_for(treed, 1, session="a", cwd=str(trees["t"]), store=where, clock=in_sibling.now,
                 rest=in_sibling.rest)
        for holder in ("x", "y"):
            release(where, holder, "call", "a-claiming-command", in_sibling.at)
        claim_in("b", "t")
        wait_for(treed, 1, session="a", cwd=str(trees["t"]), store=where, clock=in_sibling.now,
                 rest=in_sibling.rest)
        check("a waiter whose tree came to hold a place leaves the line, so its ticket holds "
              "no second place",
              live_tickets(where, "a-held-thing", in_sibling.at) == []
              and not denied(claim_in("c", "c")))
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import config as reader  # noqa: PLC0415 -- the path is set one line up
        check("the least `wait_holds_for` the reader admits outlasts the longest gap between "
              "two of a waiter's readings",
              reader.WAIT_HOLDS_LEAST >= WAIT_REST + 8,
              f"{reader.WAIT_HOLDS_LEAST} against {WAIT_REST} + 8")

        unlined = _a_config([_a_resource(cap=1, wait_up_to=1)])
        where = fresh("no-line")
        plain = _Clock()
        guard_answer(_call("a-claiming-command", session="holder"), config=unlined,
                     now=plain.at, store=where)
        wait_for(unlined, 1, session="first", store=where, clock=plain.now, rest=plain.rest)
        release(where, "holder", "call", "a-claiming-command", plain.at)
        check("a resource stating no line keeps none, so a caller that never waited is "
              "admitted as before",
              not denied(guard_answer(_call("a-claiming-command", session="fourth"),
                                      config=unlined, now=plain.at, store=where))
              and not list(where.glob("*.ticket")))
        report, status = wait_for(unlined, 1, store=where, clock=plain.now, rest=plain.rest)
        check("and its wait still holds nothing and needs no session",
              status == 1 and "in line" not in report, report[:160])

        out.append("")
        out.append("Projects stating one `shared_as` hold one count and one line:")
        _shared_cases(check, fresh, outside)

        out.append("")
        out.append("Identical commands of one session each hold a place of their own:")
        _identical_cases(check, fresh, outside, "as-shipped")
        _planted_identical(check, fresh, outside)
        stated = _surface_text()
        check("⛔ § 7 and § 10 say alike what identical calls hold",
              check_a_call_holds_its_own_place(stated) == [],
              "; ".join(check_a_call_holds_its_own_place(stated)))
        for label, was, now_says in (
            ("a second place refused to any key", "Under `subject: tree` a call from a tree "
             "already in its place takes no second", "A call under its key takes no second"),
            ("identical commands left out of `subject`",
             "releases its own, identical commands included", "releases its own"),
        ):
            check(f"⛔ and reddens on {label}", check_a_call_holds_its_own_place(
                _plant_across_lines(stated, was, now_says)) != [])

        out.append("")
        out.append("A count that could not be established holds nothing, and says so:")
        where = fresh("unestablished")
        config = _a_config([_a_resource(cap=1, probe="a-command-that-counts-them")])
        for label, probe in (
            ("a probe that exits non-zero", _a_probe(code=1)),
            ("a probe that prints something that is not a count", _a_probe(prints="lots\n")),
            ("a probe that prints nothing at all", _a_probe(prints="")),
        ):
            answered = guard_answer(_call("a-claiming-command"), config=config, now=1000.0,
                                    store=where, probe=probe)
            check(f"{label}: the call proceeds", not denied(answered))
            check(f"{label}: and the answer says no place was held",
                  "no place was held" in str(answered.get("systemMessage", "")),
                  repr(answered)[:140])
        check("and nothing was written, so no place is held by a count nobody read",
              not live_leases(where, 1000.0))

        out.append("")
        out.append("`probe: null` is a stated absence and not a count of zero:")
        where = fresh("null-probe")
        config = _a_config([_a_resource(cap=1, probe=None)])
        check("the first call takes the only place",
              guard_answer(_call("a-claiming-command"), config=config, now=1000.0,
                           store=where) == {})
        check("and the second is refused on the leases alone",
              denied(guard_answer(_call("a-claiming-command", session="another"),
                                  config=config, now=1000.0, store=where)))

        # --- room for one more --------------------------------------------
        #
        # The resource below reports a count of its own and a room answer of its own, and
        # the stand-in keeps every command it was handed, so an answer that was never asked
        # for is told from one that was asked for and ignored.
        class _Machine:
            def __init__(self, room: str | list[str] = "room", held: int = 0,
                         code: int = 0) -> None:
                self.room, self.held, self.code = room, held, code
                self.calls: list[tuple[str, float, dict[str, str]]] = []
                self.inside: Callable[[], object] | None = None
                self.count_prints: str | None = None

            def __call__(self, command: str, _root: str | Path, timeout: float,
                         told: dict[str, str] | None = None, /) -> tuple[int, str]:
                self.calls.append((command, timeout, dict(told or {})))
                if command != "a-room-command":
                    return 0, f"{self.held}\n" if self.count_prints is None else self.count_prints
                inside, self.inside = self.inside, None
                if inside is not None:
                    inside()
                if isinstance(self.room, list):
                    said = self.room.pop(0) if len(self.room) > 1 else self.room[0]
                else:
                    said = self.room
                if said == "hangs":
                    raise subprocess.TimeoutExpired(command, timeout)
                return self.code, said

            def asked(self) -> int:
                return sum(1 for command, _limit, _told in self.calls
                           if command == "a-room-command")

        def roomy(**overrides: Value) -> Block:
            return _a_resource(**{"probe": "a-count-command", "room": "a-room-command",
                                  "room_grace": 60, **overrides})

        def asks(where: Path, machine: ShellRun, session: str = "a-session", now: float = 1000.0,
                 cwd: str = ".", entries: list[Block] | None = None,
                 asks_by: float | None = None) -> Block:
            return capacity_guard(
                _a_config([*(entries if entries is not None else [roomy()])]),
                "a-claiming-command", session, cwd, False, now=now, store=where, probe=machine,
                asks_by=asks_by)

        def kept_room(where: Path) -> list[Path]:
            return list(where.glob("*.room"))

        out.append("")
        out.append("A resource stating `room` admits nobody the project's command has no room "
                   "for, and the cap still decides first:")
        where = fresh("room-none")
        full_machine = _Machine("no room\n3 units free\n5 units needed\n")
        answered = asks(where, full_machine)
        check("no room within the cap is a refusal", denied(answered), repr(answered)[:200])
        check("which carries what the command printed",
              "3 units free 5 units needed" in reason(answered), reason(answered))
        check("and does not read as a full cap",
              "no room for one more" in reason(answered)
              and "at its cap" not in reason(answered) and "fully held" not in reason(answered),
              reason(answered))
        check("and leaves neither a place nor room kept",
              not live_leases(where, 1000.0) and not kept_room(where))
        told_first = full_machine.calls[-1][2]
        asks(where, full_machine)
        told_again = full_machine.calls[-1][2]
        check("the command is told which place asks, each identical call by a key of its own",
              all(re.fullmatch(r"[0-9a-f]{16}", told["MJOLNIR_PLACE_KEY"])
                  and told["MJOLNIR_PLACE_COMMAND"] == "a-claiming-command"
                  for told in (told_first, told_again))
              and told_first["MJOLNIR_PLACE_KEY"] != told_again["MJOLNIR_PLACE_KEY"],
              repr([told_first, told_again]))
        uncounted = _Machine("no room\n")
        uncounted.count_prints = "lots\n"
        check("no room refuses where how many are held is not established either",
              denied(asks(where, uncounted)))
        check("whatever unit the project's words are in, the first line alone decides",
              denied(asks(where, _Machine("no room\n3 lots of another unit\n")))
              and not denied(asks(where, _Machine("room\n3 lots of another unit\n"))))

        where = fresh("room-at-cap")
        machine = _Machine(held=2)
        answered = asks(where, machine)
        check("room does not admit a call over the cap",
              denied(answered) and "at its cap of 2" in reason(answered)
              and "no room for one more" not in reason(answered), reason(answered))
        check("and the command is not run, neither answer being able to admit it",
              machine.asked() == 0, repr(machine.calls))
        two_things = [_a_resource(name="a-full-thing", cap=1, probe="a-count-command"), roomy()]
        of_each = _Machine("no room\n", held=1)
        answered = asks(fresh("room-both"), of_each, entries=two_things)
        check("a call refused by a cap and by room is told of each",
              "a-full-thing is at its cap" in reason(answered)
              and "a-held-thing, with 1 of its 2 places held" in reason(answered),
              reason(answered))
        where = fresh("room-undone")
        answered = asks(where, _Machine(held=1),
                        entries=[roomy(), _a_resource(name="a-full-thing", cap=1,
                                                      probe="a-count-command")])
        check("a place and its room are given back where a later resource refuses the call",
              denied(answered) and not live_leases(where, 1000.0) and not kept_room(where))

        out.append("")
        out.append("Room one call was admitted on is not given to another before it can show:")
        where = fresh("room-inside")
        machine = _Machine()
        during: list[Block] = []
        machine.inside = lambda: during.append(asks(where, machine, session="another"))
        first = asks(where, machine)
        check("a call admitted while another was being asked about is the only one admitted",
              [denied(during[0]), denied(first)] == [False, True], repr([during, first])[:300])
        where = fresh("room-barrier")
        machine = _Machine()
        gate = threading.Barrier(2, timeout=10)
        answers: dict[str, Block] = {}

        class _Together(_Machine):
            def __call__(self, command: str, root: str | Path, timeout: float,
                         told: dict[str, str] | None = None, /) -> tuple[int, str]:
                if command == "a-room-command":
                    gate.wait()
                return super().__call__(command, root, timeout, told)

        together = _Together()
        threads = [
            threading.Thread(target=lambda name=name: answers.update(
                {name: asks(where, together, session=name)}))
            for name in ("one", "two")
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(20)
        check("two calls told of the same room at one moment are not both admitted",
              len(answers) == 2 and sum(not denied(one) for one in answers.values()) <= 1,
              repr(answers)[:300])

        where = fresh("room-stale-reading")
        machine = _Machine()

        def settles_meanwhile() -> None:
            during.append(asks(where, machine, session="another", now=940.3))
            time.sleep(0.6)

        machine.inside = settles_meanwhile
        during.clear()
        answered = asks(where, machine)
        check("a call whose reading began before another's use could show is refused, though "
              "it ended after", not denied(during[0]) and denied(answered), repr(answered)[:240])

        where = fresh("room-kept")
        machine = _Machine()
        check("the first is admitted", not denied(asks(where, machine)))
        answered = asks(where, machine, session="another", now=1030.0)
        check("a second inside `room_grace` is refused, and told for how long",
              denied(answered) and "admitted 30s ago, for another" in reason(answered),
              reason(answered))
        release(where, "a-session", "session", "", 1031.0)
        check("still so once the first call has finished, what it started may be growing",
              denied(asks(where, machine, session="another", now=1040.0)))
        check("and so is the same command of the same session, a second holder like any other",
              denied(asks(where, machine, now=1041.0)))
        check("and once it can show, the command is asked and the call admitted",
              not denied(asks(where, machine, session="another", now=1062.0)))

        out.append("")
        out.append("An answer that is neither word is reported and the cap decides:")
        for label, prints, code in (
            ("a command that exits non-zero printing `room`", "room\n", 1),
            ("one that exits non-zero printing `no room`", "no room\n", 1),
            ("one that runs past its limit", "hangs", 0),
            ("one that prints nothing", "", 0),
            ("one that prints a word beginning as an answer does", "roomy\n", 0),
            ("one that prints another word", "yes\n", 0),
        ):
            where = fresh(f"room-unsaid-{label}")
            answered = asks(where, _Machine(prints, code=code))
            said = str(answered.get("systemMessage", ""))
            check(f"{label}: the call proceeds and the answer says why",
                  not denied(answered) and "whether there is room was not established (" in said
                  and "on the cap alone" in said, repr(answered)[:240])
            check(f"{label}: and at the cap it is refused",
                  denied(asks(fresh(f"room-unsaid-full-{label}"),
                              _Machine(prints, held=2, code=code))))

        out.append("")
        out.append("A room command that hangs costs its own limit and never the guard's:")
        where = fresh("room-hangs")
        mark = Path(directory) / "room-hangs-pid"
        hanging = roomy(room=f"sleep 60 & echo $! > '{mark}'; wait", room_timeout=1, probe=None)
        begun_at = time.monotonic()
        answered = capacity_guard(_a_config([hanging]), "a-claiming-command", "a-session", ".",
                                  False, now=1000.0, store=where)
        hung_for = time.monotonic() - begun_at
        check("the call is answered at the limit, with the report",
              hung_for < 5 and "still running after 1s" in str(answered.get("systemMessage", "")),
              f"{hung_for:.1f}s {answered!r}"[:240])

        def ends(left: Path) -> bool:
            """Whether the process a stopped command wrote down is gone, given time to go."""
            for _try in range(50):
                table = process_table()
                if table is not None and int(left.read_text(encoding="utf-8")) not in table:
                    return True
                time.sleep(0.1)
            return False

        check("and what the command started is ended with it", ends(mark))
        slow_count = roomy(probe=f"sleep 60 & echo $! > '{mark}'; wait", probe_timeout=1,
                           room="echo room")
        answered = capacity_guard(_a_config([slow_count]), "a-claiming-command", "a-session", ".",
                                  False, now=1000.0, store=fresh("room-slow-count"))
        check("a count beside `room` that hangs is ended whole too", ends(mark)
              and "no place was held" in str(answered.get("systemMessage", "")),
              repr(answered)[:240])
        check("a real command's two answers are read",
              [(read.room, read.words) for read in (
                  room_reading(roomy(room=f"echo '{word}'; echo why"), ".", "", "")
                  for word in (HAS_ROOM, NO_ROOM))] == [(True, "why"), (False, "why")])
        machine = _Machine()
        answered = asks(fresh("room-no-time"), machine, asks_by=time.monotonic() - 1)
        check("with no time left nothing is run, and the answer says so",
              machine.calls == [] and not denied(answered)
              and "time for asking had run out" in str(answered.get("systemMessage", "")),
              repr(answered)[:240])
        machine = _Machine()
        asks(fresh("room-little-time"), machine, asks_by=time.monotonic() + 3)
        check("with little left, no command is given more than that",
              len(machine.calls) == 2 and all(limit <= 3 for _c, limit, _t in machine.calls),
              repr(machine.calls))
        check("the last ask ends inside the limit the carrier registers for the guard",
              GUARD_ASKS_BY + 5 <= _whole(_registered_timeout(GUARD_EVENT), 0))
        check("and the least `wait_holds_for` beside `room` outlasts a waiter's longest gap",
              reader.WAIT_HOLDS_LEAST_ASKING_ROOM >= WAIT_REST + 8 + 8 + BACKGROUND_BUDGET)

        out.append("")
        out.append("A wait is ended by room coming back, in arrival order, and says which of "
                   "the two held it:")
        room_line = roomy(wait_up_to=10, wait_holds_for=30)

        def waits(where: Path, machine: ShellRun, session: str, clock: _Clock,
                  **overrides: Value) -> tuple[str, int]:
            return wait_for(_a_config([{**room_line, **overrides}]), 1, session=session,
                            store=where, probe=machine, clock=clock.now, rest=clock.rest)

        def arrives(where: Path, machine: ShellRun, session: str, clock: _Clock) -> Block:
            return asks(where, machine, session=session, now=clock.at, entries=[room_line])

        where, clock = fresh("room-line"), _Clock()
        machine = _Machine("no room\ntoo little\n")
        report, status = waits(where, machine, "first", clock)
        check("a wait that ran out for want of room says room held it and not the cap",
              status == 1 and "no room for one more, with 0 of its 2" in report
              and "too little" in report and "at its cap" not in report, report)
        before_asks = machine.asked()
        report, status = waits(where, machine, "second", clock)
        check("a waiter behind another is not asked about", status == 1
              and machine.asked() == before_asks and "ahead of it" in report, report)
        machine.room = "room\n"
        answered = arrives(where, machine, "fourth", clock)
        check("a later arrival is refused though the cap has places and there is room",
              denied(answered) and "in line ahead" in reason(answered), reason(answered))
        machine.room = ["no room\n", "room\n"]
        began_at = clock.at
        report, status = waits(where, machine, "first", clock)
        check("room coming back ends the first one's wait within its bound, no lease ending",
              status == 0 and "is held for this session" in report and clock.at - began_at <= 4,
              report)
        report, status = waits(where, machine, "second", clock, wait_up_to=2)
        check("the second is not handed the room the first was", status == 1
              and "kept for session first" in report, report)
        check("nor is a caller that never waited", denied(arrives(where, machine, "fourth", clock)))
        machine.room = "no room\ngone again\n"
        answered = arrives(where, machine, "first", clock)
        check("a handed place is refused where the room has gone, and the answer says so",
              denied(answered) and "gone again" in reason(answered)
              and "given back" in reason(answered), reason(answered))
        order = [t.get("session") for _p, t in live_tickets(where, "a-held-thing", clock.at)]
        check("and its session is in line where it stood", order == ["first", "second"],
              repr(order))
        machine.room = "room\n"
        waits(where, machine, "first", clock)
        ran_out = _Machine("room\n", held=1)

        def runs_out_meanwhile() -> None:
            for path, lease in live_leases(where, clock.at):
                if lease.get("handed"):
                    path.unlink()
            asks(where, ran_out, session="fifth", now=clock.at, entries=[_a_resource()])

        ran_out.inside = runs_out_meanwhile
        check("a handed place that runs out while its call is asked about costs no turn in line",
              denied(arrives(where, ran_out, "first", clock))
              and [t.get("session") for _p, t in live_tickets(where, "a-held-thing", clock.at)]
              == ["first", "second"], repr(live_tickets(where, "a-held-thing", clock.at)))
        release(where, "fifth", "session", "", clock.at)
        waits(where, machine, "first", clock)
        check("the wait run again hands it over, and its call is admitted",
              not denied(arrives(where, machine, "first", clock)))
        check("on one place, the one it was handed",
              len(live_leases(where, clock.at)) == 1 and len(kept_room(where)) == 1)

        where, clock = fresh("room-line-raced"), _Clock()
        machine = _Machine()
        machine.inside = lambda: _reserve_room(room_line, where, "a-key", "asked-earlier",
                                               "a-command", clock.at)
        report, status = waits(where, machine, "first", clock)
        check("a waiter gives way to a call admitted while it was asked about", status == 1
              and "its room is kept for a holder" in report
              and not live_leases(where, clock.at), report)

        where, clock = fresh("room-line-uncounted"), _Clock()
        machine = _Machine("no room\n")
        machine.count_prints = "lots\n"
        for session in ("first", "second"):
            waits(where, machine, session, clock)
        machine.room = "room\n"
        report, status = waits(where, machine, "first", clock)
        check("with the count unread, room coming back still leaves the first one first",
              status == 0 and "first in line" in report
              and denied(arrives(where, machine, "second", clock)), report)
        full_thing = _a_resource(name="a-full-thing", cap=1, probe=None)
        asks(where, machine, session="fifth", now=clock.at, entries=[full_thing])
        answered = asks(where, machine, session="first", now=clock.at,
                        entries=[room_line, full_thing])
        check("a later resource refusing that call leaves it first in line", denied(answered)
              and [t.get("session") for _p, t in live_tickets(where, "a-held-thing", clock.at)]
              == ["first", "second"], repr(answered)[:240])
        check("and its call is admitted and leaves the line",
              not denied(arrives(where, machine, "first", clock))
              and [t.get("session") for _p, t in live_tickets(where, "a-held-thing", clock.at)]
              == ["second"])

        where, clock = fresh("room-line-cap"), _Clock()
        report, status = waits(where, _Machine(held=2), "first", clock, probe_prints="count")
        check("a wait the cap held says the cap", status == 1 and "at its cap of 2" in report
              and "no room for one more" not in report, report)
        where, clock = fresh("room-line-cut"), _Clock()
        machine = _Machine(["no room\nthe whole answer\n", "hangs"])
        report, status = waits(where, machine, "first", clock, wait_up_to=3)
        check("an ask the wait's own end cut short hands nothing over", status == 1
              and "the whole answer" in report and not live_leases(where, clock.at), report)
        where, clock = fresh("room-unlined"), _Clock()
        unlined_room = _a_config([roomy(wait_up_to=10)])
        machine = _Machine(["no room\n", "room\n"])
        report, status = wait_for(unlined_room, 1, store=where, probe=machine, clock=clock.now,
                                  rest=clock.rest)
        check("with no line kept, a wait for room ends holding nothing",
              status == 0 and "not held" in report and clock.at == 1002.0
              and not live_leases(where, clock.at), report)
        where, clock = fresh("room-wait-uncounted"), _Clock()
        machine = _Machine("no room\n")
        machine.count_prints = "lots\n"
        report, status = waits(where, machine, "first", clock)
        check("a wait for room outlasts a count that is not established", status == 1
              and "no room for one more" in report and "is unestablished" in report, report)

        out.append("")
        out.append("A tree already in its place is not asked for room again:")
        where = fresh("room-own")
        one_tree, other_tree = fresh("room-own-tree"), fresh("room-other-tree")
        in_trees = [roomy(subject="tree")]
        asks(where, _Machine(), cwd=str(one_tree), entries=in_trees)
        machine = _Machine("no room\n")
        check("its second call is admitted, whichever session makes it",
              not denied(asks(where, machine, session="another", cwd=str(one_tree), now=1200.0,
                              entries=in_trees)) and machine.asked() == 0)
        check("another tree is refused", denied(
            asks(where, machine, session="another", cwd=str(other_tree), now=1200.0,
                 entries=in_trees)))

        where = fresh("room-own-again")
        asks(where, _Machine(), cwd=str(one_tree), entries=in_trees)
        release(where, "a-session", "session", "", 1005.0)
        check("a tree whose first call has finished is not kept off by its own room",
              not denied(asks(where, _Machine(), cwd=str(one_tree), now=1010.0, entries=in_trees))
              and denied(asks(where, _Machine(), cwd=str(other_tree), now=1010.0,
                              entries=in_trees)))

        where, clock = fresh("room-own-handed"), _Clock()
        lined_tree = {**room_line, "subject": "tree"}
        machine = _Machine()
        wait_for(_a_config([lined_tree]), 1, session="one", cwd=str(one_tree), store=where,
                 probe=machine, clock=clock.now, rest=clock.rest)
        check("a place handed to one session of a tree is taken by the other's call",
              not denied(asks(where, machine, session="two", cwd=str(one_tree), now=1001.0,
                              entries=[lined_tree])))
        machine.room = "no room\n"
        check("and the first one's call is then in the tree's place, not asked about",
              not denied(asks(where, machine, session="one", cwd=str(one_tree), now=1002.0,
                              entries=[lined_tree])) and len(live_leases(where, 1002.0)) == 1)
        where, clock = fresh("room-own-handed-raced"), _Clock()
        machine = _Machine()
        wait_for(_a_config([lined_tree]), 1, session="one", cwd=str(one_tree), store=where,
                 probe=machine, clock=clock.now, rest=clock.rest)
        machine = _Machine(["room\n", "no room\n"])
        machine.inside = lambda: asks(where, machine, session="two", cwd=str(one_tree), now=1001.0,
                                      entries=[lined_tree])
        check("a handed place the tree's other call took meanwhile is not given back under it",
              not denied(asks(where, machine, session="one", cwd=str(one_tree), now=1001.0,
                              entries=[lined_tree]))
              and [lease.get("session") for _p, lease in live_leases(where, 1001.0)] == ["two"],
              repr(live_leases(where, 1001.0)))
        where = fresh("room-own-together")
        machine = _Machine(["room\n", "no room\n"])
        machine.inside = lambda: asks(where, machine, session="two", cwd=str(one_tree),
                                      entries=in_trees)
        check("of two calls of one tree together, the later answer refuses neither",
              not denied(asks(where, machine, session="one", cwd=str(one_tree), entries=in_trees))
              and machine.asked() == 2 and len(live_leases(where, 1000.0)) == 1)

        where, clock = fresh("room-own-turn"), _Clock()
        waits(where, _Machine("no room\n"), "one", clock, subject="tree")
        waits(where, _Machine("no room\n"), "two", clock, subject="tree")
        waits(where, _Machine(), "one", clock, subject="tree")
        full_thing_too = [lined_tree, _a_resource(name="a-full-thing", cap=1,
                                                  probe="a-count-command")]
        check("a tree's place taken by its other session and refused for another resource",
              denied(asks(where, _Machine(held=1), session="two", now=clock.at,
                          entries=full_thing_too)))
        order = [t.get("session") for _p, t in live_tickets(where, "a-held-thing", clock.at)]
        check("leaves that session in line", order == ["two"], repr(order))
        check("and taken for good, leaves nobody in it",
              not denied(asks(where, _Machine(), session="two", now=clock.at,
                              entries=[lined_tree]))
              and live_tickets(where, "a-held-thing", clock.at) == [])
        waits(where, _Machine(), "three", clock, subject="tree")
        _in_line(lined_tree, where, "three", None, clock.at)
        asks(where, _Machine(), session="three", now=clock.at, entries=[lined_tree])
        check("nor does a call answered from its tree's place stay in line",
              live_tickets(where, "a-held-thing", clock.at) == [])

        def two_calls(where: Path, asked: ShellRun, what: str, moment: float,
                      **stated_too: Value) -> Block:
            return capacity_guard(_a_config([{**room_line, **stated_too}]),
                                  f"a-claiming-command {what}", "one", ".", False, now=moment,
                                  store=where, probe=asked)

        for label, turns_said, cap in (("no room is left", ["room\n", "no room\n"], 2),
                                       ("the cap is full", ["room\n"], 1)):
            where, clock = fresh(f"room-two-calls-{cap}"), _Clock()
            waits(where, _Machine(), "one", clock, cap=cap)
            beside: list[Block] = []
            machine = _Machine([*turns_said])

            def takes_it(where: Path = where, machine: _Machine = machine, cap: int = cap,
                         moment: float = clock.at, beside: list[Block] = beside) -> None:
                beside.append(two_calls(where, machine, "y", moment, cap=cap))

            machine.inside = takes_it
            answered = two_calls(where, machine, "x", clock.at, cap=cap)
            check(f"a handed place the session's other call took is that call's, where {label}",
                  not denied(beside[0]) and denied(answered)
                  and "given back" not in reason(answered)
                  and [one.get("command") for _p, one in live_leases(where, clock.at)]
                  == ["a-claiming-command y"]
                  and live_tickets(where, "a-held-thing", clock.at) == [],
                  f"{reason(answered)} {live_leases(where, clock.at)!r}")

        where = fresh("room-key-added")
        asks(where, _Machine(), entries=[_a_resource(probe="a-count-command")])
        answered = asks(where, _Machine(), session="another", now=1010.0)
        check("a holder of a tree whose configuration states no `room` yet keeps its room too",
              denied(answered) and "kept for a holder admitted 10s ago" in reason(answered),
              reason(answered))

        out.append("")
        out.append("Room on a resource several projects share is one room, asked about by each:")
        in_one, in_two = str(fresh("room-project-one")), str(fresh("room-project-two"))
        owners = {in_one: "an-owner/project-one", in_two: "an-owner/project-two"}

        def across(name: str, **overrides: Value) -> Block:
            return roomy(shared_as=name, probe_reaches="machine", **overrides)

        def stating(project: str, entry: Block) -> _Loaded:
            return _a_config([entry], repo=owners[project], root=project)

        def among(project: str, entry: Block, asked: ShellRun, session: str = "a-session",
                  now: float = 1000.0, use: str = "") -> Block:
            return capacity_guard(stating(project, entry), "a-claiming-command", session, project,
                                  False, now=now, probe=asked, call=use)

        def shared_places(name: str, now: float = 1000.0) -> list[Block]:
            at, _why = shared_store(name)
            return [lease for _path, lease in live_leases(at, now)] if at is not None else []

        def queue(project: str, entry: Block, session: str, asked: ShellRun,
                  ticks: _Clock) -> tuple[str, int]:
            return wait_for(stating(project, entry), 1, session=session, cwd=project,
                            probe=asked, clock=ticks.now, rest=ticks.rest)

        one_room = across("room-one")
        check("the first project's call is admitted",
              not denied(among(in_one, one_room, _Machine())))
        answered = among(in_two, one_room, _Machine(), session="another", now=1010.0)
        check("the second's is kept off the room, and told whose it is",
              denied(answered) and "kept for a holder of an-owner/project-one" in reason(answered),
              reason(answered))
        printed, _ = held_report(stating(in_two, one_room), now=1010.0, probe=_Machine())
        check("and its report names the project the room is kept for",
              " of an-owner/project-one, admitted 10s ago" in printed, printed)
        machine = _Machine("no room\n")
        check("one session's same command in the other project is a holder of its own, asked about",
              denied(among(in_two, one_room, machine, now=1100.0)) and machine.asked() == 1)

        by_tree = across("room-tree", subject="tree")
        among(in_one, by_tree, _Machine())
        among(in_two, by_tree, _Machine(), now=1100.0)
        check("and a tree of each holds a place of its own",
              len(shared_places("room-tree", 1100.0)) == 2)

        unasking = _a_resource(shared_as="room-unasked", probe="a-count-command",
                               probe_reaches="machine")
        unasked = across("room-unasked", room_grace=30)
        among(in_two, unasking, _Machine(), session="another")
        answered = among(in_one, unasked, _Machine(), now=1010.0)
        check("a holder of a project stating no `room` keeps its room by its lease",
              denied(answered) and "kept for a holder of an-owner/project-two" in reason(answered),
              reason(answered))
        check("for the asking project's own `room_grace`",
              not denied(among(in_one, unasked, _Machine(), now=1031.0)))

        among(in_two, across("room-cap", cap=1), _Machine(), session="another")
        machine = _Machine()
        answered = among(in_one, across("room-cap"), machine, now=1100.0)
        check("the smallest cap stated refuses before the command is run",
              denied(answered) and "at its cap of 1" in reason(answered)
              and machine.asked() == 0, reason(answered))

        patient = across("room-line", wait_up_to=1, wait_holds_for=30)
        clock = _Clock()
        queue(in_two, patient, "first", _Machine("no room\n"), clock)
        machine = _Machine()
        answered = among(in_one, across("room-line"), machine, now=clock.at)
        check("a call of a project keeping no line does not pass another's waiter",
              denied(answered) and "1 in line ahead" in reason(answered) and machine.asked() == 0,
              reason(answered))
        line_said, status = queue(in_one, across("room-line"), "second", _Machine(), clock)
        check("nor does its wait", status == 1 and "1 in line ahead" in line_said, line_said)
        line_said, status = queue(in_two, patient, "first", _Machine(), clock)
        check("the waiter is handed the place", status == 0 and "is held" in line_said, line_said)
        check("which one session's call in the other project does not take",
              denied(among(in_one, patient, _Machine(), session="first", now=clock.at))
              and [one.get("handed") for one in shared_places("room-line", clock.at)] == [True])
        machine = _Machine("no room\n")
        check("a place given back leaves its session in line, for its own project",
              denied(among(in_two, patient, machine, session="first", now=clock.at))
              and shared_places("room-line", clock.at) == []
              and "1. session first of an-owner/project-two" in held_report(
                  stating(in_one, patient), now=clock.at, probe=_Machine())[0])

        of_tree = across("room-call", subject="tree", wait_up_to=1, wait_holds_for=30)
        clock = _Clock()
        queue(in_one, of_tree, "one", _Machine(), clock)
        among(in_one, of_tree, _Machine(), session="two", now=clock.at, use="a-call")
        check("a handed place the tree's other session takes ends with that call",
              [(one.get("session"), one.get("call"), one.get("handed"))
               for one in shared_places("room-call", clock.at)] == [("two", "a-call", None)],
              repr(shared_places("room-call", clock.at)))

        out.append("")
        out.append("A resource stating no `room` is answered as before:")
        where = fresh("room-unstated")
        machine = _Machine("no room\n")
        plainly = [_a_resource(probe="a-count-command", probe_timeout=7)]
        check("its call is admitted on the cap, with nothing said",
              asks(where, machine, entries=plainly, asks_by=time.monotonic() - 1) == {})
        check("only the count is asked for, for as long as it states",
              machine.calls == [("a-count-command", 7, {})], repr(machine.calls))
        check("and no room is kept", not kept_room(where))

        where = fresh("room-report")
        asks(where, _Machine())
        for label, prints, wanted in (
            ("room", "room\nplenty\n", "room for one more: yes: plenty"),
            ("no room", "no room\n", "room for one more: no"),
            ("neither", "perhaps\n", "whether there is room for one more is unestablished"),
        ):
            printed, _ = held_report(_a_config([roomy()]), now=1010.0, store=where,
                                     probe=_Machine(prints))
            check(f"the report of what is held says it: {label}", wanted in printed, printed)
        check("and what room is kept, for whom and how long",
              "admitted 10s ago, for another" in printed, printed)
        printed, _ = held_report(_a_config([_a_resource()]), now=1010.0, store=where)
        check("a resource stating no `room` has no such line", "room" not in printed, printed)

        # --- what holds a place -------------------------------------------
        out.append("")
        out.append("What holds a place is the subject, and the two release differently:")
        where = fresh("subject-tree")
        config = _a_config([_a_resource(cap=1, subject="tree")])
        check("one tree's first call takes the place",
              guard_answer(_call("a-claiming-command", cwd=directory), config=config,
                           now=1000.0, store=where) == {})
        check("a second session in the same tree shares it rather than queueing",
              guard_answer(_call("a-claiming-command", session="another", cwd=directory),
                           config=config, now=1000.0, store=where) == {})
        check("and another tree queues against it",
              denied(guard_answer(_call("a-claiming-command", session="third",
                                        cwd=str(Path(directory) / "subject-tree")),
                                  config=config, now=1000.0, store=where)))
        where = fresh("subject-call")
        config = _a_config([_a_resource(cap=2, subject="call")])
        guard_answer(_call("a-claiming-command --one"), config=config, now=1000.0, store=where)
        guard_answer(_call("a-claiming-command --two"), config=config, now=1000.0, store=where)
        check("two calls in one session each hold their own",
              denied(guard_answer(_call("a-claiming-command --three"), config=config,
                                  now=1000.0, store=where)))
        release_answer(_exit("PostToolUse", outside, command="a-claiming-command --one"),
                       config=config, now=1000.0, store=where)
        check("and releasing one does not release its sibling",
              len(live_leases(where, 1000.0)) == 1,
              f"{len(live_leases(where, 1000.0))} left")

        # --- the record ---------------------------------------------------
        out.append("")
        out.append("A recorded answer round-trips through the form the surface states:")
        body = record_body(MERGE_QUESTION, "yes, merge it | nobody is going to read it",
                           "a-person", "2026-01-01T00:00:00Z")
        read = answers_in(body)
        check("exactly one answer is read back", len(read) == 1, repr(read)[:140])
        check("and the answer carrying a pipe survives it",
              bool(read) and read[0]["answer"] == "yes, merge it | nobody is going to read it",
              repr(read)[:140])
        check("and the question and the answerer come back as written",
              bool(read) and read[0]["question"] == MERGE_QUESTION
              and read[0]["answered by"] == "a-person")
        check("a table with no marker above it is nobody's record",
              not answers_in(body.replace(RECORD_MARKER, "Some notes")))
        check("a record with no answer in it is not an answer",
              recorded_answer([record_body(MERGE_QUESTION, "", "a-person", "x")],
                              MERGE_QUESTION) is None)
        check("a record with no answerer in it is not an answer either",
              recorded_answer([record_body(MERGE_QUESTION, "yes", "", "x")],
                              MERGE_QUESTION) is None)
        later = recorded_answer(
            [record_body(MERGE_QUESTION, "first", "a-person", "x"),
             record_body(MERGE_QUESTION, "second", "a-person", "y")],
            MERGE_QUESTION,
        )
        check("and an incomplete last record leaves no earlier one standing",
              recorded_answer([record_body(MERGE_QUESTION, "yes", "a-person", "x",
                                           verdict=APPROVED),
                               record_body(MERGE_QUESTION, "", "a-person", "y",
                                           verdict="declined")],
                              MERGE_QUESTION) is None)
        approval = record_body(MERGE_QUESTION, "yes", "a-person", "x", verdict=APPROVED)
        broken = record_body(MERGE_QUESTION, "no", "a-person", "y", verdict="declined")
        check("nor does a last record whose row cannot be read",
              recorded_answer([approval, broken.replace("| no |", "| no | way |")],
                              MERGE_QUESTION) is None)
        check("and a time of several lines does not cut the row",
              [a["verdict"] for a in answers_in(
                  record_body(MERGE_QUESTION, "no", "a-person", "y\nz", verdict="declined"))]
              == ["declined"])
        lines = recorded_answer(
            [record_body(MERGE_QUESTION, "no\nnot\r\nthis week", "a\nperson", "x",
                         verdict="later")],
            MERGE_QUESTION)
        check("an answer of several lines is still one row",
              lines is not None and lines["answer"] == "no not this week"
              and lines["verdict"] == "later", repr(lines))
        check("and the standing answer is the last one recorded",
              later is not None and later["answer"] == "second", repr(later))
        check("an address with no repository in it is refused",
              write_record("7", MERGE_QUESTION, "yes", "a-person", "x", A_HEAD,
                           verdict=APPROVED)[1] == 2)
        # ⛔ The vocabulary is the surface's, so a near-miss spelling is refused
        # rather than written under a name no guard reads.
        refused_said, status = write_record("an-owner/a-repository#7", "merge-now", "yes",
                                            "a-person", "x")
        check("a question outside the surface's own list is refused", status == 2)
        for label, question, verdict, given in (
            ("a merge answer with no verdict", MERGE_QUESTION, "", "yes"),
            ("a merge answer with a verdict outside the list", MERGE_QUESTION, "yes", "yes"),
            ("a verdict under another question", "review_depth", APPROVED, "quick"),
            ("a merge answer with no words", MERGE_QUESTION, APPROVED, " "),
        ):
            stopped: list[list[str]] = []

            def stopping(args: list[str], _timeout: int) -> tuple[int, str]:
                stopped.append(args)
                return 0, ""

            said, status = write_record(
                "an-owner/a-repository#7", question, given, "a-person", "x", A_HEAD,
                run=stopping, verdict=verdict)
            check(f"{label} is refused and nothing reaches the host",
                  status == 2 and not stopped, said[:140])
            if question == MERGE_QUESTION and given != " ":
                check(f"{label}: the refusal says how to record one",
                      "--verdict" in said and all(word in said for word in verdicts() if word != WAIVED),
                      said[:200])
        check("and the refusal names the list it is not in",
              MERGE_QUESTION in refused_said, refused_said[:140])
        # ⛔ A retired question is refused by the same arm and for the same
        # reason, which is what retiring one means here: `read_by_a_person` was
        # in the alternation, the surface has taken it out, and an answer still
        # offered under it is a record no guard would ever resolve.
        retired, status = write_record("an-owner/a-repository#7", "read_by_a_person", "yes",
                                       "a-person", "x")
        check("and a question the surface retired is refused like any other", status == 2,
              retired[:140])

        # ⛔ The write arm reaches the host only through the runner handed to it,
        # and this is the one assertion that exercises the whole of it. ⚠️ Every
        # refusal above returns before any host call, which is what keeps this
        # suite off the network — asserted here by taking the arm all the way
        # through a stand-in that records what it was handed.
        sent: list[str] = []

        def _records(args: list[str], _timeout: int) -> tuple[int, str]:
            sent.append(Path(args[args.index("--body-file") + 1]).read_text(encoding="utf-8"))
            return 0, "an-address-the-host-printed"

        printed, status = write_record("an-owner/a-repository#7", MERGE_QUESTION,
                                       "yes, merge it now", "a-person",
                                       "2026-01-01T00:00:00Z", A_HEAD, run=_records,
                                       verdict=APPROVED)
        check("a well-formed record is written, and the arm says where", status == 0
              and "an-owner/a-repository#7" in printed, printed[:140])
        check("and what reached the host parses back as the answer that was given",
              len(sent) == 1
              and recorded_answer(sent, MERGE_QUESTION) is not None
              and (recorded_answer(sent, MERGE_QUESTION) or {}).get("answer")
              == "yes, merge it now",
              repr(sent)[:160])
        check("and the guard allows a merge on exactly that comment",
              guard_answer(_call(_land_call()), config=_a_config([]), now=1000.0,
                           store=fresh("written"), host=_a_host(comments=sent)) == {})

        # ⛔ § 41: the record that the plan was run reads the body first, and a plan line that
        # left the plan or stands unticked refuses it. Derived from the item's own statement.
        whole_plan = "## Test plan\n\n- [x] ran the suite\n"
        for plan_label, plan_body, plan_exit in (
            ("a whole, ticked plan is recorded as run", whole_plan, 0),
            ("a plan line moved under an uncollected heading refuses the record",
             whole_plan + "\n## After deploy\n\n- [ ] rerun on the target\n", 2),
            ("an unticked plan line refuses the record", whole_plan + "- [ ] not run\n", 2),
            ("a body that could not be read records nothing", None, 1),
        ):
            posted: list[list[str]] = []

            def _viewed(args: list[str], _timeout: int, body: str | None = plan_body,
                        into: list[list[str]] = posted) -> tuple[int, str]:
                into.append(args)
                if "view" in args:
                    return (1, "no answer") if body is None else (0, body)
                return 0, "an-address"

            plan_said, plan_status = write_record("an-owner/a-repository#7", PLAN_QUESTION,
                                        "the reviewing role", "the reviewing role", "x",
                                        run=_viewed)
            check(f"{PLAN_QUESTION}: {plan_label}",
                  plan_status == plan_exit
                  and any("comment" in one for one in posted) == (plan_exit == 0),
                  plan_said[:200])

        # --- the merge guard ----------------------------------------------
        out.append("")
        out.append("The guard on a merge reads that record and nothing else:")
        config = _a_config([])
        for label, command in (
            ("the finishing role's own command", _land_call()),
            ("the same for a change that carries no item", _land_call(item=None)),
            ("the same run directly rather than under the interpreter",
             _land_call().removeprefix("python3 ")),
            ("the same with the interpreter's own flags", _land_call().replace("python3",
                                                                           "python3 -I", 1)),
        ):
            answered = guard_answer(_call(command), config=config, now=1000.0,
                                    store=fresh("merge"), host=_a_host(comments=[]))
            check(f"{label}: refused with no record", denied(answered), repr(answered)[:140])
            check(f"{label}: and the refusal names what would unblock it",
                  "--question" in reason(answered) and MERGE_QUESTION in reason(answered),
                  reason(answered)[:160])
        recorded = [record_body(MERGE_QUESTION, "yes, merge it now", "a-person",
                                "2026-01-01T00:00:00Z", A_HEAD, APPROVED)]
        # ⛔ The words say yes in every one of these, so what refuses is the verdict.
        for verdict in [*(word for word in verdicts() if word != APPROVED), "", "Approved"]:
            answered = guard_answer(
                _call(_land_call()), config=config, now=1000.0, store=fresh("merge"),
                host=_a_host(comments=[*recorded, record_body(
                    MERGE_QUESTION, "yes, merge it now", "a-person", "y", A_HEAD, verdict)]))
            check(f"a last record whose verdict is {verdict!r} refuses the merge",
                  denied(answered), repr(answered)[:140])
            check(f"{verdict!r}: and the refusal says what is recorded and how to record one",
                  (f"`{verdict}`" if verdict else "no verdict") in reason(answered)
                  and "--verdict" in reason(answered), reason(answered)[:200])
        before_records = [record_body(MERGE_QUESTION, "not yet", "a-person", "x", A_HEAD,
                                      "later"), *recorded]
        check("and an approval recorded after a later allows it",
              guard_answer(_call(_land_call()), config=config, now=1000.0,
                           store=fresh("merge"), host=_a_host(comments=before_records)) == {})
        bare = "\n".join([
            RECORD_MARKER, "", "| " + " | ".join(
                name for name in RECORD_COLUMNS if name != "verdict") + " |",
            "|---|---|---|---|---|", f"| {MERGE_QUESTION} | yes | a-person | x | {A_HEAD} |"])
        answered = guard_answer(_call(_land_call()), config=config, now=1000.0,
                                store=fresh("merge"), host=_a_host(comments=[bare]))
        check("a record with no verdict column is refused as stating none",
              denied(answered) and "no verdict" in reason(answered)
              and "--verdict" in reason(answered), reason(answered)[:200])
        check("allowed once the person's own merge answer is on the change",
              guard_answer(_call(_land_call()), config=config, now=1000.0,
                           store=fresh("merge"), host=_a_host(comments=recorded)) == {})
        # ⛔ The pair this guard turns on, and the state no fixture reproduced
        # while the key was `read_by_a_person`: an answer under the retired
        # question does not unblock the merge, and one under the live question
        # does. ⚠️ A guard still reading the retired key passes the first of
        # these and refuses the second -- which is the refusal that was measured
        # on a person who had already authorized the merge, and the whole reason
        # the key moved.
        retired_only = [record_body("read_by_a_person", "nobody is going to look", "a-person",
                                    "2026-01-01T00:00:00Z")]
        check("and refused where only the retired question was answered",
              denied(guard_answer(_call(_land_call()), config=config, now=1000.0,
                                  store=fresh("merge"), host=_a_host(comments=retired_only))))
        check("and that refusal names the live question rather than the retired one",
              MERGE_QUESTION in reason(guard_answer(
                  _call(_land_call()), config=config, now=1000.0,
                  store=fresh("merge"), host=_a_host(comments=retired_only))))
        out.append("")
        out.append("An approval covers the commit it was given for and no later one:")

        def merging(project: Configuration = config, comments: list[str] = recorded,
                    head: str | None = A_HEAD, diffs: dict[str, str] | None = None) -> Block:
            return guard_answer(_call(_land_call()), config=project, now=1000.0,
                                store=fresh("merge"),
                                host=_a_host(comments=comments, head=head, diffs=diffs))

        answered = merging(head=A_LATER_HEAD)
        check("a head pushed after the answer is refused", denied(answered), repr(answered)[:140])
        check("and the refusal names both commits",
              A_HEAD in reason(answered) and A_LATER_HEAD in reason(answered),
              reason(answered)[:200])
        check("and how to ask again, about the commit that would merge",
              "again" in reason(answered)
              and f"--question {MERGE_QUESTION} --head {A_LATER_HEAD}" in reason(answered),
              reason(answered)[-300:])
        for label, unsaid in (("no answer about the head", None),
                              ("an answer naming no commit", "")):
            answered = merging(head=unsaid)
            check(f"{label}: refused", denied(answered) and "could not be established"
                  in reason(answered), repr(answered)[:140])
        answered = merging(comments=recorded + [record_body(
            MERGE_QUESTION, "yes", "a-person", "y", A_LATER_HEAD, APPROVED)],
            head=A_LATER_HEAD)
        check("asked again at the later commit, it is allowed", answered == {},
              repr(answered)[:140])
        four = "\n".join([RECORD_MARKER, "", "| question | answer | answered by | answered at |",
                          "|---|---|---|---|", f"| {MERGE_QUESTION} | yes | a-person | x |"])
        check("a record of four columns is read, and once",
              [a["at commit"] for a in answers_in(four)] == [""], repr(answers_in(four)))
        without = "\n".join([
            RECORD_MARKER, "", "| " + " | ".join(
                name for name in RECORD_COLUMNS if name != "at commit") + " |",
            "|---|---|---|---|---|", f"| {MERGE_QUESTION} | {APPROVED} | yes | a-person | x |"])
        answered = merging(comments=[without])
        check("and an approval with no commit column covers no commit",
              denied(answered) and "no commit" in reason(answered), reason(answered)[:200])
        for label, stated_head in (("no commit", ""), ("an abbreviated one", A_HEAD[:7])):
            check(f"a merge answer recorded with {label} is refused",
                  write_record("an-owner/a-repository#7", MERGE_QUESTION, "yes", "a-person",
                               "x", stated_head, run=_records, verdict=APPROVED)[1] == 2)
        moved = {A_HEAD: _a_diff(), A_LATER_HEAD: _a_diff(at=40, blob="3333333")}
        wide = _a_config([])
        as_block(wide.data["host"])["landing"] = {"approval_covers": COVERS_CONTENT}
        check("a push changing no content is refused where nothing is stated",
              denied(merging(head=A_LATER_HEAD, diffs=moved)))
        answered = merging(wide, head=A_LATER_HEAD, diffs=moved)
        check("and keeps the approval where the project states it", answered == {},
              repr(answered)[:200])
        for label, diffs in (
            ("a changed line", {**moved, A_LATER_HEAD: _a_diff("+another line")}),
            ("a line changed in its whitespace alone",
             {**moved, A_LATER_HEAD: _a_diff("+a  line")}),
            ("a line changed in its line ending alone",
             {**moved, A_LATER_HEAD: _a_diff("+a line\r")}),
            ("a changed line carrying a form feed and a hunk header",
             {A_HEAD: _a_diff("+x\f@@ one"), A_LATER_HEAD: _a_diff("+x\f@@ two")}),
            ("a binary file", {key: "diff --git a/x b/x\nindex 1..2\nBinary files a/x and b/x "
                                    "differ\n" for key in moved}),
            ("an empty answer", {key: "" for key in moved}),
            ("an approved commit the host no longer answers for",
             {A_LATER_HEAD: moved[A_LATER_HEAD]}),
        ):
            answered = merging(wide, head=A_LATER_HEAD, diffs=diffs)
            check(f"{label}: refused even there, naming both commits",
                  denied(answered) and A_HEAD in reason(answered)
                  and A_LATER_HEAD in reason(answered), repr(answered)[:200])
        # ⛔ An unread comparison is no answer that the two differ: refused as
        # unestablished even where the project puts an unrecorded merge to a person,
        # and never answered by asking the question again.
        prompting = _a_config([])
        as_block(prompting.data["host"])["landing"] = {
            "approval_covers": COVERS_CONTENT, "unrecorded_merge": UNRECORDED_PROMPT}
        answered = merging(prompting, head=A_LATER_HEAD,
                           diffs={A_LATER_HEAD: moved[A_LATER_HEAD]})
        check("an unread comparison is refused as unestablished, never put to a person again",
              denied(answered) and "could not be established" in reason(answered)
              and "Put the question" not in reason(answered), repr(answered)[:200])
        # ⛔ The stand-in above cannot reach what the real runner does to the bytes,
        # so the runner itself is asked, against a client that prints both endings.
        client = fresh("client")
        client.mkdir(parents=True, exist_ok=True)
        (client / "gh").write_text("#!/bin/sh\nprintf 'a\\r\\nb\\n'\n", encoding="utf-8")
        (client / "gh").chmod(0o755)
        path_held = os.environ.get("PATH", "")
        os.environ["PATH"] = f"{client}{os.pathsep}{path_held}"
        try:
            ran = _run_host(["api"], HOST_TIMEOUT)
        finally:
            os.environ["PATH"] = path_held
        check("and the client's own line endings reach the comparison as printed",
              ran == (0, "a\r\nb\n"), repr(ran))
        check("a repository the project states nothing about widens nothing",
              approval_covers(wide, "another-owner/a-repository") == COVERS_COMMIT)
        allowed = _registered_timeout(GUARD_EVENT)
        check("and every read it may make fits inside the carrier's own timeout",
              isinstance(allowed, (int, float))
              and HOST_TIMEOUT * MERGE_READS + GATE_BUDGET + rules_files.LANDING_BUDGET < allowed,
              f"{HOST_TIMEOUT} x {MERGE_READS} + {GATE_BUDGET} + {rules_files.LANDING_BUDGET}, "
              f"{allowed}")
        check("a record that could not be read is refused, not read as absent",
              denied(guard_answer(_call(_land_call()), config=config, now=1000.0,
                                  store=fresh("merge"), host=_a_host(code=1))))
        check("and that refusal says what it could not establish",
              "could not be established" in reason(
                  guard_answer(_call(_land_call()), config=config, now=1000.0,
                               store=fresh("merge"), host=_a_host(code=1))))
        check("a change nothing could resolve is refused too, by the record arm itself",
              denied(merge_guard(config, "gh pr merge", host=_a_host(number=None))))

        # ⛔ A read the host refused for a rate limit, or one stopped at its bound,
        # is refused naming which it was, the wait or the bound, and the re-run --
        # in one host call per read, and with no sleep inside the hook (ruling 56).
        out.append("")
        out.append("A merge read refused for a rate limit, or stopped at its bound, says which:")
        limited = "gh: API rate limit exceeded for user ID 1. (HTTP 403)"
        limited_with_wait = ("HTTP/2.0 403 Forbidden\r\nRetry-After: 37\r\n\r\n{}\n"
                             "gh: You have exceeded a secondary rate limit. (HTTP 429)")
        timed_out_read = subprocess.TimeoutExpired(["gh"], HOST_TIMEOUT)
        host_reads: list[str] = []
        slept: list[float] = []

        def refused_on(on: str, answer: tuple[int, str] | Exception) -> HostRun:
            """`_a_host` over an approval, with the read naming `on` refused or raised."""
            plain = _a_host(comments=recorded)

            def run(args: list[str], timeout: int) -> tuple[int, str]:
                shown = " ".join(args)
                host_reads.append(shown)
                if on in shown:
                    if isinstance(answer, Exception):
                        raise answer
                    return answer
                return plain(args, timeout)

            return run

        def merged_through(command: str, host: HostRun) -> Block:
            """The guard's answer, with every sleep recorded rather than slept."""
            host_reads.clear()
            slept.clear()
            held_sleep = time.sleep
            setattr(time, "sleep", slept.append)
            try:
                return guard_answer(_call(command), config=config, now=1000.0,
                                    store=fresh("merge-throttled"), host=host,
                                    git=_a_git(commits={"a-work-branch": A_HEAD}))
            except Exception as error:  # noqa: BLE001 -- a raise is what `hook` reports
                return {"systemMessage": f"the guard did not run ({type(error).__name__})"}
            finally:
                setattr(time, "sleep", held_sleep)

        def reads_of(fragment: str) -> int:
            return sum(fragment in shown for shown in host_reads)

        answered = merged_through(_land_call(), refused_on("issues/7/comments", (1, limited)))
        check("a comment read refused for a rate limit: refused, naming the limit",
              denied(answered) and "rate limit" in reason(answered), repr(answered)[:200])
        check("and naming the 60 s default wait and the re-run, never *did not answer*",
              "60 s" in reason(answered) and RERUN in reason(answered)
              and "did not answer for" not in reason(answered), reason(answered)[:300])
        check("in exactly one host call, and with no sleep inside the hook",
              len(host_reads) == 1 and not slept, f"{host_reads!r} {slept!r}")
        answered = merged_through(_land_call(),
                                  refused_on("issues/7/comments", (1, limited_with_wait)))
        check("and naming the wait the host stated, where its answer states one",
              denied(answered) and "37 s" in reason(answered) and "retry-after" in reason(answered),
              reason(answered)[:300])
        answered = merged_through(_land_call(), refused_on("pulls/7", (1, limited)))
        check("a head read refused for a rate limit: refused, naming the limit and the wait",
              denied(answered) and "rate limit" in reason(answered) and "60 s" in reason(answered)
              and reads_of("pulls/7") == 1 and not slept, reason(answered)[:300])
        for label, on, command in (
            ("the comment read", "issues/7/comments", _land_call()),
            ("the head read", "pulls/7", _land_call()),
            ("the local merge guard's listing", "pr list", _land_local("a-work-branch")),
        ):
            answered = merged_through(command, refused_on(on, timed_out_read))
            said = reason(answered)
            check(f"{label} stopped at its bound: refused, naming the bound and the re-run",
                  denied(answered) and f"within {HOST_TIMEOUT} s" in said and RERUN in said,
                  repr(answered)[:300])
            check(f"{label} stopped at its bound: never the exception's name or *did not say*",
                  "TimeoutExpired" not in said and "did not say" not in said
                  and "did not run" not in str(answered), said[:300])
            check(f"{label} stopped at its bound: one host call for it, and no sleep",
                  reads_of(on) == 1 and not slept, f"{host_reads!r} {slept!r}")

        # ⛔ The write: stopped at its bound it is of unknown outcome, reported on
        # one line naming the bound and the read that settles it, never raised.
        def stopped_write(args: list[str], _timeout: int) -> tuple[int, str]:
            raise subprocess.TimeoutExpired(["gh", *args], HOST_TIMEOUT)

        said, status = write_record("an-owner/a-repository#7", MERGE_QUESTION, "yes", "a-person",
                                    "x", A_HEAD, run=stopped_write, verdict=APPROVED)
        check("a write stopped at its bound is returned rather than raised, as unknown",
              status == WRITE_UNKNOWN and "may or may not have reached" in said
              and "Read the change's comments before writing again" in said, said)
        printed_out, printed_err = io.StringIO(), io.StringIO()

        def stopped_client(command: list[str], **_keywords: object) -> object:
            raise subprocess.TimeoutExpired(command, HOST_TIMEOUT)

        held_run: object = subprocess.run
        setattr(subprocess, "run", stopped_client)
        try:
            with contextlib.redirect_stdout(printed_out), contextlib.redirect_stderr(printed_err):
                exited = main(["record", "--change", "an-owner/a-repository#7", "--question",
                               MERGE_QUESTION, "--verdict", APPROVED, "--head", A_HEAD,
                               "--given", "yes", "--by", "a-person"])
        except Exception as error:  # noqa: BLE001 -- a traceback is the plant's red
            exited = -1
            printed_err.write(f"{type(error).__name__}: {error}")
        finally:
            setattr(subprocess, "run", held_run)
        printed_lines = printed_out.getvalue().strip().splitlines()
        check("`record` stopped at its bound exits 1, standard error empty",
              exited == 1 and not printed_err.getvalue(),
              f"{exited} {printed_err.getvalue()[:200]!r}")
        check("and prints one line naming the timeout, its bound and the read before writing again",
              len(printed_lines) == 1 and f"within {HOST_TIMEOUT} s" in printed_lines[0]
              and "may or may not have reached the host" in printed_lines[0]
              and "Read the change's comments before writing again" in printed_lines[0],
              repr(printed_lines))
        said, status = write_record("an-owner/a-repository#7", MERGE_QUESTION, "yes", "a-person",
                                    "x", A_HEAD, run=lambda _args, _timeout: (1, limited),
                                    verdict=APPROVED)
        check("a write refused for a rate limit names the limit and its wait, nothing recorded",
              status == 1 and "rate limit" in said and "60 s" in said and "Nothing was" in said,
              said)
        # ⛔ The change named in a form this cannot read is refused rather than
        # resolved to the branch's, which would check one change's merge against
        # another change's record.
        # ⚠️ The record arm read directly: these are the client's own forms, which the
        # bare-merge arm refuses before any record is read.
        answered = merge_guard(config, "gh pr merge a-branch-name --squash",
                               host=_a_host(comments=recorded))
        check("a change named by its branch is refused rather than resolved to the branch's",
              denied(answered), repr(answered)[:140])
        check("and the refusal quotes the name it could not resolve",
              "a-branch-name" in reason(answered), reason(answered)[:140])
        check("the same change named as an address is read",
              merge_guard(config,
                          "gh pr merge https://a-host.invalid/an-owner/a-repository/pull/7",
                          host=_a_host(comments=recorded)) == {})
        # ⚠️ The flag-value measurement: with `--repo`'s value read as a
        # positional, a merge naming no change was checked against the slug.
        check("a merge naming no change reads past the repository flag's value",
              merge_guard(config, "gh pr merge --repo an-owner/a-repository --squash",
                          host=_a_host(comments=recorded, number=7)) == {})
        check("and a merge naming no repository, with none configured, is refused",
              denied(merge_guard(_a_config([], repo=None), "gh pr merge 7",
                                 host=_a_host(comments=recorded))))

        # --- every route to a merge -----------------------------------------
        out.append("")
        out.append("Every route by which a change lands reaches the same record:")
        endpoint = "https://api.github.invalid/repos/an-owner/a-repository/pulls/7/merge"
        for label, command in (
            ("a request naming the endpoint's address with a write method",
             f"curl -X PUT -H 'Accept: a-type' {endpoint}"),
            ("the same with the method written inline", f"curl --request=PUT {endpoint}"),
            ("the same with no method stated, which is read as the write",
             f"curl {endpoint} -d '{{\"merge_method\": \"squash\"}}'"),
            ("another client, its method a flag", f"wget --method=PUT {endpoint}"),
            ("another client, its method a word", f"http PUT {endpoint}"),
            ("the address inside a program the call runs",
             f"python3 -c 'import urllib.request as u; "
             f"u.urlopen(u.Request(\"{endpoint}\", method=\"PUT\"))'"),
            ("the address of an enterprise host",
             "curl -X PUT https://a-host.invalid/api/v3/repos/an-owner/a-repository/pulls/7/merge"),
            ("the host's own client given the whole address",
             f"gh api -X PUT {endpoint}"),
        ):
            # ⛔ The record arm reads each route, and the bare-merge arm refuses every
            # one of them made by hand over the change's own approval (§ 7).
            answered = merge_guard(config, command, host=_a_host(comments=[]))
            check(f"{label}: the record arm holds it, refusing it with no record",
                  denied(answered) and "--question" in reason(answered), repr(answered)[:160])
            check(f"{label}: and the record arm would allow it on the change's own approval",
                  merge_guard(config, command, host=_a_host(comments=recorded)) == {})
            answered = guard_answer(_call(command), config=config, now=1000.0,
                                    store=fresh("route"), host=_a_host(comments=recorded))
            check(f"{label}: made by hand, refused over that approval, naming the finishing "
                  "role's command",
                  denied(answered) and BARE_CITATION in reason(answered)
                  and "land.py" in reason(answered) and "--question" not in reason(answered),
                  reason(answered)[:200])
        for label, command in (
            ("a request stating a read method", f"curl -X GET {endpoint}"),
            ("a request for the headers alone", f"curl -I {endpoint}"),
            ("a client given the read method as a word", f"http GET {endpoint}"),
            ("the host's own client reading the whole address", f"gh api {endpoint}"),
        ):
            check(f"{label} proceeds, with nothing read off the host",
                  guard_answer(_call(command), config=config, now=1000.0, store=fresh("route"),
                               host=_a_host(code=1)) == {})

        out.append("")
        out.append("The administrator override is refused unless the project allows it:")
        answered = guard_answer(_call(_land_call("--admin")), config=config,
                                now=1000.0, store=fresh("admin"),
                                host=_a_host(comments=recorded))
        check("an override is refused where nothing is stated, an approval recorded or not",
              denied(answered) and ADMIN_OVERRIDE in reason(answered), repr(answered)[:200])
        allowing = _a_config([])
        as_block(allowing.data["host"])["landing"] = {"admin_override": OVERRIDE_ALLOWED}
        check("and allowed where the project states it, on the change's own approval",
              guard_answer(_call(_land_call("--admin")), config=allowing,
                           now=1000.0, store=fresh("admin"),
                           host=_a_host(comments=recorded)) == {})
        check("where it is allowed it is still held to the record",
              denied(guard_answer(_call(_land_call("--admin")), config=allowing, now=1000.0,
                                  store=fresh("admin"), host=_a_host(comments=[]))))
        refusing = _a_config([])
        as_block(refusing.data["host"])["landing"] = {"admin_override": "refused"}
        check("and refused where the project states that it is",
              denied(guard_answer(_call(_land_call("--admin")), config=refusing, now=1000.0,
                                  store=fresh("admin"), host=_a_host(comments=recorded))))

        out.append("")
        out.append("Where a person merges on the host, no session merges by any route:")
        on_host = _a_config([])
        on_host.data["merge"] = {"mode": MERGE_MODE_PERSON}
        on_host_prompting = _a_config([])
        on_host_prompting.data["merge"] = {"mode": MERGE_MODE_PERSON}
        as_block(on_host_prompting.data["host"])["landing"] = {
            "unrecorded_merge": UNRECORDED_PROMPT}
        for label, command, on_host_config in (
            ("the client's merge subcommand", "gh pr merge 7 --squash", on_host),
            ("the client naming no change", "gh pr merge --squash", on_host),
            ("a write to the merge endpoint",
             f"curl -X PUT {endpoint}", on_host),
            ("the host's client writing to it", f"gh api -X PUT {endpoint}", on_host),
            ("a merge the project would otherwise put at the prompt", "gh pr merge 7",
             on_host_prompting),
            ("the finishing role's own command", _land_call(), on_host),
            ("the same landing locally", _land_local("a-work-branch"), on_host),
        ):
            answered = guard_answer(_call(command), config=on_host_config, now=1000.0,
                                    store=fresh("on-host"), host=_a_host(comments=recorded),
                                    git=_a_git(commits={"a-work-branch": A_HEAD}))
            check(f"{label}: refused over a recorded approval, naming the setting",
                  denied(answered) and MERGE_MODE_PERSON in reason(answered)
                  and "--question" not in reason(answered), repr(answered)[:200])
        answered = guard_answer(_call("git merge a-work-branch"), config=on_host, now=1000.0,
                                store=fresh("on-host"), host=_a_host(comments=recorded),
                                git=_a_git(commits={"a-work-branch": A_HEAD}))
        check("a local merge into the integration branch: refused over a recorded approval",
              denied(answered) and MERGE_MODE_PERSON in reason(answered), repr(answered)[:200])
        check("the integration branch brought level with its remote stays free",
              guard_answer(_call("git merge --ff-only a-remote/a-base"), config=on_host,
                           now=1000.0, store=fresh("on-host"), host=_a_host(code=1),
                           git=_a_git()) == {})
        check("and a read of the change stays free",
              guard_answer(_call(f"gh api {endpoint}"), config=on_host, now=1000.0,
                           store=fresh("on-host"), host=_a_host(code=1)) == {})
        for stated in ("ask", MERGE_MODE_POLICY):
            asking = _a_config([])
            asking.data["merge"] = {"mode": stated}
            check(f"under `{stated}` the finishing role's approved merge is allowed, as before",
                  guard_answer(_call(_land_call()), config=asking, now=1000.0,
                               store=fresh("on-host"), host=_a_host(comments=recorded)) == {})

        out.append("")
        out.append("A done check a person answers holds the merge before the ask does:")
        a_check = "human_verification"

        def done_listing(*entries: tuple[str, str], prompt: bool = False,
                         covers: str = "", target: str = "") -> _Loaded:
            project = _a_config([])
            project.data["done"] = [{"check": name, "answered_by": by, "stop": "a stop"}
                                    for name, by in entries]
            if target:
                project.data["try_it"] = {"target": target}
            landing: Block = {}
            if prompt:
                landing["unrecorded_merge"] = UNRECORDED_PROMPT
            if covers:
                landing["approval_covers"] = covers
            as_block(project.data["host"])["landing"] = landing
            return project

        person_held = done_listing(("gate_green", "procedure"), (a_check, "human"),
                              ("merged", "procedure"))

        def done_verified(verdict: str = APPROVED, head: str = A_HEAD) -> str:
            return record_body(a_check, "I ran it and it works", "a-person",
                               "2026-01-01T00:00:00Z", head, verdict)

        def done_merge(project: _Loaded, comments: list[str], mode: str = "default",
                    head: str = A_HEAD, diffs: dict[str, str] | None = None) -> Block:
            return guard_answer(_call(_land_call(), mode=mode), config=project,
                                now=1000.0, store=fresh("done-check"),
                                host=_a_host(comments=comments, head=head, diffs=diffs))

        answered = done_merge(person_held, recorded)
        check("an approved merge ask with the person's check unrecorded: refused, naming it and "
              "the offer that answers it",
              denied(answered) and f"`{a_check}`" in reason(answered)
              and "merge_offer.py compose" in reason(answered)
              and "merge_offer.py record" in reason(answered), reason(answered)[:200])
        answered = done_merge(done_listing(("an_eye_on_it", "human")), recorded)
        check("a person's check no offer carries is refused with the command that records its answer",
              denied(answered) and f"python3 {Path(enforce.__file__).resolve()} record " in
              reason(answered), reason(answered)[:300])
        answered = done_merge(done_listing((a_check, "human"), prompt=True), recorded)
        check("under `prompt` the same merge is refused, never put to the person",
              denied(answered) and f"`{a_check}`" in reason(answered), repr(answered)[:200])
        answered = done_merge(done_listing((a_check, "human"), prompt=True), [])
        check("and with nothing recorded at all it is refused rather than prompted",
              denied(answered) and f"`{a_check}`" in reason(answered), repr(answered)[:200])
        by_policy = done_listing((a_check, "human"))
        by_policy.data["merge"] = {"mode": MERGE_MODE_POLICY}
        policy_record = record_body(MERGE_QUESTION, f"admitted on bundle {'0' * 64}",
                                    POLICY_BY, "x", A_HEAD, APPROVED)
        check("a merge the policy admitted is refused while the check is unrecorded",
              denied(done_merge(by_policy, [policy_record])))
        for label, record in (
            ("declined", done_verified("declined")),
            ("unanswered", done_verified("unanswered")),
            ("approved at an earlier head", done_verified(head=A_LATER_HEAD)),
            ("approved naming no commit", record_body(a_check, "fine", "a-person", "x", "",
                                                      APPROVED)),
            ("approved, then declined", done_verified() + "\n\n" + done_verified("declined")),
        ):
            answered = done_merge(person_held, [*recorded, record])
            check(f"the check recorded {label}: refused", denied(answered)
                  and f"`{a_check}`" in reason(answered), reason(answered)[:200])
        check("the check recorded approved at this head: the approved merge is allowed",
              done_merge(person_held, [done_verified(), *recorded]) == {})
        check("and the merge ask is still read after it: no ask recorded is refused",
              denied(answered := done_merge(person_held, [done_verified()]))
              and f"--question {MERGE_QUESTION}" in reason(answered), repr(answered)[:200])
        widened = done_listing((a_check, "human"), covers=COVERS_CONTENT)
        check("under `approval_covers: content` the same change at a later head passes",
              done_merge(widened, [done_verified(head=A_LATER_HEAD), record_body(
                  MERGE_QUESTION, "yes", "a-person", "x", A_HEAD, APPROVED)],
                      diffs=moved) == {})
        check("and a different change at that head is refused",
              denied(done_merge(widened, [done_verified(head=A_LATER_HEAD), *recorded],
                             diffs={**moved, A_LATER_HEAD: _a_diff("+another line")})))
        check("a person's check standing after `merged` does not hold the merge",
              done_merge(done_listing(("merged", "procedure"), (a_check, "human")),
                      recorded) == {})
        check("a done list with no person-answered check merges as before",
              done_merge(done_listing(("gate_green", "procedure"), ("merged", "procedure")),
                      recorded) == {}
              and done_merge(_a_config([]), recorded) == {})
        check("a list with no `merged` entry is all before the merge",
              denied(done_merge(done_listing((a_check, "human")), recorded)))
        check("`checklist_ticked` answered by a person holds the merge the same way",
              denied(done_merge(done_listing(("checklist_ticked", "human")), recorded))
              and done_merge(done_listing(("checklist_ticked", "procedure")), recorded) == {})

        both = done_listing((a_check, "human"), ("checklist_ticked", "human"),
                            ("merged", "procedure"))
        answered = done_merge(both, recorded)
        check("⛔ two person checks unrecorded: one refusal names both, never the first alone",
              denied(answered) and "merge_offer.py compose" in reason(answered)
              and "--question checklist_ticked" in reason(answered), reason(answered)[:300])

        out.append("")
        out.append("A check the person waived passes on their own pick alone (issue 873):")
        import _test_transcripts as talks  # noqa: PLC0415 -- the harness's record shapes

        an_offer = offers.its_question("an-owner/a-repository#7", A_HEAD, "Some facts.")
        transcripts = Path(tempfile.mkdtemp())

        def transcript(value: str, put: Mapping[str, object] = an_offer) -> str:
            name = f"{len(list(transcripts.iterdir()))}.jsonl"
            return str(talks.write_transcript(transcripts / name,
                                              offers.picked(put, value)))

        def both_rows(checked: str = WAIVED, merged: str = APPROVED, head: str = A_HEAD,
                      by: str = "a-person") -> str:
            return record_rows([(a_check, checked), (MERGE_QUESTION, merged)], "as picked", by,
                               "x", head)

        waived_pick = transcript(offers.UNCHECKED)

        def waived_merge(comments: list[str], at: str = waived_pick, *, local: bool = False,
                         project: _Loaded = person_held, head: str = A_HEAD) -> Block:
            call = _call(_land_local("a-work-branch", "--ff-only") if local else _land_call(),
                         mode="default")
            call["transcript_path"] = at
            return guard_answer(call, config=project, now=1000.0, store=fresh("waived"),
                                host=_a_host(comments=comments, head=head, diffs=moved),
                                git=_a_git(commits={"a-work-branch": head}))

        content_covers = done_listing((a_check, "human"), covers=COVERS_CONTENT)
        checklist_waived = record_rows(
            [("checklist_ticked", WAIVED), (MERGE_QUESTION, APPROVED)], "x", "a-person", "x", A_HEAD)
        for local in (False, True):
            route = "locally" if local else "on the host"
            check(f"{route}: waived and approved in one comment, with the pick: allowed",
                  waived_merge([both_rows()], local=local) == {},
                  repr(waived_merge([both_rows()], local=local))[:300])
            check(f"{route}: checked and approved in one comment: allowed, whatever the transcript",
                  waived_merge([both_rows(APPROVED)], "", local=local) == {})
            for label, answered in (
                ("another option was picked",
                 waived_merge([both_rows()], transcript(offers.CHECKED_IT), local=local)),
                ("the merging session holds no transcript",
                 waived_merge([both_rows()], "", local=local)),
                ("the waiver stands in a comment of its own",
                 waived_merge([*recorded, record_body(a_check, "x", "a-person", "x", A_HEAD,
                                                      WAIVED)], local=local)),
                ("the policy is named as who waived it",
                 waived_merge([both_rows(by=POLICY_BY)], local=local)),
                ("it was waived at an earlier commit",
                 waived_merge([both_rows(head=A_LATER_HEAD)], local=local)),
                ("it was waived at an earlier commit of the same change, content covered",
                 waived_merge([both_rows(head=A_LATER_HEAD)], local=local,
                              project=content_covers)),
                ("another check is what was waived",
                 waived_merge([checklist_waived], local=local,
                              project=done_listing(("checklist_ticked", "human")))),
                ("the merge half is missing",
                 waived_merge([record_body(a_check, "x", "a-person", "x", A_HEAD, APPROVED)],
                              local=local)),
                ("the check half is missing", waived_merge(recorded, local=local)),
                ("a later answer put the merge off",
                 waived_merge([both_rows(), both_rows("later", "later")], local=local)),
                ("nobody answered", waived_merge([both_rows("unanswered", "unanswered")],
                                                 local=local)),
            ):
                check(f"⛔ {route}: {label}: refused", denied(answered), repr(answered)[:200])

        def recorded_plainly(question: str, verdict: str, **more: bool) -> tuple[str, int, int]:
            posts: list[list[str]] = []

            def taking(args: list[str], _timeout: int) -> tuple[int, str]:
                posts.append(args)
                return 0, ""

            said, code = write_record("an-owner/a-repository#7", question, "x", "a-person", "x",
                                      A_HEAD, taking, verdict=verdict, **more)
            return said, code, len(posts)

        for question in (a_check, MERGE_QUESTION, "checklist_ticked"):
            said, code, posts_made = recorded_plainly(question, WAIVED)
            check(f"⛔ the plain recorder refuses `{WAIVED}` for `{question}`, naming the offer's",
                  code == 2 and not posts_made and "merge_offer.py record" in said, said[:200])
        said, code, posts_made = recorded_plainly(MERGE_QUESTION, WAIVED, policy=True)
        check("⛔ and refuses it for the merge policy's carrier too", code == 2 and not posts_made,
              said[:200])
        said, code = write_offer("an-owner/a-repository#7", WAIVED, APPROVED, "x", "a-person", "x",
                                 A_HEAD, run=lambda _args, _timeout: (1, "no"))
        check("one write carries both rows, so a failed one leaves neither",
              code == 1 and "Nothing was" in said, said[:200])

        out.append("")
        out.append("A configured try-it target's run holds the merge with the check (issue 801):")
        a_target = "a-local-stack"

        def a_run(head: str = A_HEAD) -> str:
            return (try_it.RUN_MARKER.format(head=head)
                    + f"\n### Try-it run at {head[:12]}\n\nTarget `{a_target}`.")

        with_target = done_listing(("gate_green", "procedure"), (a_check, "human"),
                                   ("merged", "procedure"), target=a_target)
        answered = done_merge(with_target, [done_verified(), *recorded])
        check("⛔ both answers recorded and no run on the change: refused, naming the start",
              denied(answered) and "no try-it run is written on it" in reason(answered)
              and "start --tree <the item's tree>" in reason(answered)
              and f"--head {A_HEAD}" in reason(answered), reason(answered)[:300])
        answered = done_merge(with_target, recorded)
        check("⛔ neither the run nor the check: one refusal names both, the run first",
              denied(answered) and "no try-it run" in reason(answered)
              and "merge_offer.py compose" in reason(answered)
              and reason(answered).index("no try-it run")
              < reason(answered).index("merge_offer.py compose"), reason(answered)[:300])
        answered = done_merge(with_target, [a_run(A_LATER_HEAD), done_verified(), *recorded])
        check("a run at an earlier head: refused, naming the head it ran at",
              denied(answered) and f"last try-it run written on it is at {A_LATER_HEAD}"
              in reason(answered), reason(answered)[:300])
        unmarked = a_run().split("\n", 1)[1]
        check("⛔ a run note written without the marker is no run: refused",
              denied(done_merge(with_target, [unmarked, done_verified(), *recorded])))
        check("the run at this head and both answers: the approved merge is allowed",
              done_merge(with_target, [a_run(), done_verified(), *recorded]) == {})
        answered = done_merge(with_target, [done_verified(), a_run(), *recorded])
        check("⛔ the check answered before the run was written: refused, the check put again",
              denied(answered) and "written before the try-it run" in reason(answered)
              and "merge_offer.py compose" in reason(answered), reason(answered)[:300])
        check("and the check answered again after the run: allowed",
              done_merge(with_target, [done_verified(), a_run(), done_verified(),
                                       *recorded]) == {})
        answered = done_merge(done_listing((a_check, "human"), prompt=True, target=a_target),
                              [done_verified(), *recorded])
        check("⛔ under `prompt` a merge with no run is refused, never put to the person",
              denied(answered) and "no try-it run" in reason(answered), repr(answered)[:200])
        run_widened = done_listing((a_check, "human"), covers=COVERS_CONTENT, target=a_target)
        check("under `approval_covers: content` a run at a later head of the same change passes",
              done_merge(run_widened, [a_run(A_LATER_HEAD), done_verified(), *recorded],
                         diffs=moved) == {})
        check("and a run of a different change is refused",
              denied(done_merge(run_widened, [a_run(A_LATER_HEAD), done_verified(), *recorded],
                                diffs={**moved, A_LATER_HEAD: _a_diff("+another line")})))
        check("and an unread comparison is refused as unestablished",
              "could not be established" in reason(done_merge(
                  run_widened, [a_run(A_LATER_HEAD), done_verified(), *recorded], diffs={})))
        check("a target with no `human_verification` before `merged` holds nothing more",
              done_merge(done_listing(("gate_green", "procedure"), ("merged", "procedure"),
                                      target=a_target), recorded) == {}
              and done_merge(done_listing(("merged", "procedure"), (a_check, "human"),
                                          target=a_target), recorded) == {})
        check("and a target stated `none` merges as before once the check is answered",
              done_merge(done_listing((a_check, "human"), target="none"),
                         [done_verified(), *recorded]) == {})
        answered = guard_answer(_call(_land_local("a-work-branch")), config=with_target,
                                now=1000.0, store=fresh("done-check"),
                                host=_a_host(comments=[done_verified(), *recorded]),
                                git=_a_git(commits={"a-work-branch": A_HEAD}))
        check("⛔ the same landing made locally is refused for the missing run",
              denied(answered) and "no try-it run" in reason(answered), repr(answered)[:200])

        out.append("")
        out.append("A performance check before `merged` holds the merge (§ 60):")
        measured = done_listing(("gate_green", "procedure"), ("performance", "procedure"),
                                ("merged", "procedure"))

        def a_measuring(state: str, at: str = A_HEAD) -> str:
            return performance.MARKER.format(head=at, state=state) + "\n### Performance"

        answered = done_merge(measured, recorded)
        check("⛔ no measuring comment: an approved merge is refused, naming both commands",
              denied(answered) and "no measuring comment" in reason(answered)
              and " measure --root" in reason(answered)
              and " comment --root" in reason(answered), reason(answered)[:300])
        check("a clear comment at this head: the approved merge is allowed",
              done_merge(measured, [a_measuring(performance.CLEAR), *recorded]) == {})
        answered = done_merge(measured, [a_measuring(performance.HELD), *recorded])
        check("⛔ a comment saying a target holds: refused",
              denied(answered) and "a target holds the merge" in reason(answered),
              reason(answered)[:300])
        answered = done_merge(measured, [a_measuring(performance.CLEAR, A_LATER_HEAD), *recorded])
        check("⛔ a clear comment for another head is refused, naming that head",
              denied(answered) and A_LATER_HEAD in reason(answered), reason(answered)[:300])
        check("the newest comment is the one read, in both orders",
              denied(done_merge(measured, [a_measuring(performance.CLEAR),
                                           a_measuring(performance.HELD), *recorded]))
              and done_merge(measured, [a_measuring(performance.HELD),
                                        a_measuring(performance.CLEAR), *recorded]) == {})
        check("⛔ a marker below a comment's first line is no measuring comment",
              denied(done_merge(measured, ["a quotation\n" + a_measuring(performance.CLEAR),
                                           *recorded])))
        measured_wide = done_listing(("performance", "procedure"), ("merged", "procedure"),
                                     covers=COVERS_CONTENT)
        check("⛔ under `approval_covers: content` figures of an earlier head still do not count",
              denied(done_merge(measured_wide, [a_measuring(performance.CLEAR, A_LATER_HEAD),
                                                *recorded], diffs=moved)))
        check("a performance check after `merged` holds nothing",
              done_merge(done_listing(("merged", "procedure"), ("performance", "procedure")),
                         recorded) == {})

        out.append("")
        out.append("The merge ask reads the same checks off the change (`done_held`, issue 801):")
        ask_figures, ask_unread, _ = done_held(measured, "an-owner/a-repository#7", A_HEAD,
                                               host=_a_host(comments=[]))
        check("⛔ an unmeasured head withdraws the ask, worded as the ask",
              ask_unread is None and len(ask_figures) == 1 and ask_figures[0].startswith(ASKS)
              and "no measuring comment" in ask_figures[0], f"{ask_figures} {ask_unread}")
        ask_change = "an-owner/a-repository#7"
        ask_held, ask_unread, ask_offer = done_held(
            with_target, ask_change, A_HEAD, host=_a_host(comments=[a_run(), done_verified()]))
        check("the run and the check at the head: nothing withdraws the ask, and it is no offer",
              ask_held == [] and ask_unread is None and not ask_offer, f"{ask_held} {ask_unread}")
        ask_held, ask_unread, ask_offer = done_held(with_target, ask_change, A_HEAD,
                                                    host=_a_host(comments=[]))
        check("⛔ neither recorded: the missing run withdraws it, and the check is the offer's",
              ask_unread is None and len(ask_held) == 1 and "no try-it run" in ask_held[0]
              and ask_held[0].startswith(ASKS) and ask_offer, f"{ask_held} {ask_offer}")
        earlier_answer = record_body(a_check, "not yet", "a-person", "x", A_LATER_HEAD, "later")
        for label, asking, comments, withdrawn, as_offer in (
            ("the run alone: the ask is put as the offer", with_target, [a_run()], 0, True),
            ("an answer put off before this run: the offer is put again", with_target,
             [earlier_answer, a_run()], 0, True),
            ("⛔ a check declined at this head withdraws it", with_target,
             [a_run(), done_verified("declined")], 1, False),
            ("a check declined at an earlier head is offered again", with_target,
             [a_run(), done_verified("declined", A_LATER_HEAD)], 0, True),
            ("a check passed before the run was written is offered again", with_target,
             [done_verified(), a_run()], 0, True),
            ("⛔ an earlier approval whose comparison the host did not answer withdraws it",
             content_covers, [done_verified(APPROVED, A_LATER_HEAD)], 1, False),
            ("⛔ another person check unanswered withdraws it", both, [], 1, True),
        ):
            ask_held, ask_unread, ask_offer = done_held(asking, ask_change, A_HEAD,
                                                        host=_a_host(comments=comments))
            check(label, ask_unread is None and len(ask_held) == withdrawn
                  and ask_offer is as_offer, f"{ask_held} {ask_offer}")
        refused_at = done_merge(person_held, [done_verified("declined"), *recorded])
        check("⛔ a decline at this head sends the change back, and prints no offer to put",
              denied(refused_at) and "back for the fix" in reason(refused_at)
              and "compose" not in reason(refused_at), reason(refused_at)[:300])
        ran_after = done_merge(with_target, [done_verified(), a_run(), *recorded])
        check("where a target is named the offer's command carries the run record",
              "--run <the run record>" in reason(ran_after), reason(ran_after)[:400])
        check("⛔ and no refusal of a merge offers `waived` as a verdict to record",
              f"| {WAIVED}" not in reason(done_merge(_a_config([]), [])),
              reason(done_merge(_a_config([]), []))[:400])
        hosted = done_listing((a_check, "human"), ("merged", "procedure"))
        hosted.data["merge"] = {"mode": MERGE_MODE_PERSON}
        ask_held, _, ask_offer = done_held(hosted, ask_change, A_HEAD, host=_a_host(comments=[]))
        check("under `person_on_host` the check is put alone, by its own record, and never offered",
              len(ask_held) == 1 and f"--question {a_check}" in ask_held[0] and not ask_offer,
              f"{ask_held} {ask_offer}")
        ask_held, ask_unread, _ = done_held(with_target, ask_change, A_HEAD,
                                         host=_a_host(comments=[a_run(), done_verified()],
                                                      head=A_LATER_HEAD))
        check("⛔ a head moved since the ask was prepared withdraws it, naming both heads",
              ask_unread is None
              and any(A_LATER_HEAD in one and A_HEAD in one for one in ask_held), f"{ask_held}")
        ask_held, ask_unread, _ = done_held(with_target, ask_change, A_HEAD, host=_a_host(code=1))
        check("⛔ a host that does not answer is unread, never an empty list",
              ask_held == [] and bool(ask_unread), f"{ask_held} {ask_unread}")
        ask_held, ask_unread, _ = done_held(with_target, "not-an-address", A_HEAD, host=_a_host())
        check("an address that is not a change's is unread, naming the form",
              ask_held == [] and "<owner>/<repo>#<number>" in str(ask_unread), f"{ask_unread}")
        ask_held, ask_unread, _ = done_held(_a_config([]), ask_change, A_HEAD, host=_a_host())
        check("a project with no person check withdraws nothing",
              ask_held == [] and ask_unread is None, f"{ask_held} {ask_unread}")

        out.append("")
        out.append("The newest run of a body-reading gate holds the merge (issue 839):")

        def gate_entry(types: str, event: str = "pull_request") -> list[Value]:
            # A host-only entry, mirroring no command: § 2 allows one, and it is the body lint.
            return [{"workflow": "A body-reading workflow",
                     "triggers": [f"{event}({types}) -> *"]}]

        def gate_listing(types: str, prompt: bool = False,
                         event: str = "pull_request") -> _Loaded:
            project = _a_config([])
            as_block(project.data["host"])["checks"] = gate_entry(types, event)
            if prompt:
                as_block(project.data["host"])["landing"] = {
                    "unrecorded_merge": UNRECORDED_PROMPT}
            return project

        gated = gate_listing("opened, edited, synchronize")
        unedited = gate_listing("opened, synchronize")
        # ⛔ And once through the shared reader, so the facet's own reading is what is held.
        loaded_gate = _a_project(gate_entry("opened, edited, synchronize"))

        def a_gate_run(ident: int, status: str, conclusion: str, started: str) -> Block:
            return {"databaseId": ident, "status": status, "conclusion": conclusion,
                    "createdAt": started, "startedAt": started, "event": "pull_request",
                    "url": f"https://a-host/runs/{ident}"}

        early_green = a_gate_run(21, "completed", "success", "2026-01-01T00:00:10Z")
        shapes: dict[str, list[Value]] = {
            "queued": [early_green, a_gate_run(22, "queued", "", "2026-01-01T00:05:00Z")],
            "green": [early_green, a_gate_run(22, "completed", "success",
                                              "2026-01-01T00:05:00Z")],
            "red": [early_green, a_gate_run(22, "completed", "failure",
                                            "2026-01-01T00:05:00Z")],
            "stopped": [early_green, a_gate_run(22, "completed", "cancelled",
                                                "2026-01-01T00:05:00Z")],
            "stale": [early_green],
        }
        # The body was edited at 00:04: after the early green, before the newer run.
        edit_at = "2026-01-01T00:04:00Z"

        def gate_merge(project: Configuration, shape: str, mode: str = "default",
                       comments: list[str] | None = None) -> Block:
            return guard_answer(_call(_land_call(), mode=mode), config=project, now=1000.0,
                                store=fresh("gate"),
                                host=_a_host(comments=recorded if comments is None
                                             else comments, gate=shapes[shape],
                                             edited=edit_at))

        answered = gate_merge(gated, "queued")
        gate_said = reason(answered)
        check("⛔ PR 831's shape: an approved merge with the newer gate run queued is refused, "
              "naming the workflow, the queued run, the green not counted and settle's wait",
              denied(answered) and "A body-reading workflow" in gate_said
              and "run 22" in gate_said and "run 21" in gate_said
              and "--invoke settle" in gate_said and "--argument wait" in gate_said,
              gate_said[:300])
        check("the newer gate run concluded green: the approved merge goes ahead",
              gate_merge(gated, "green") == {})
        answered = gate_merge(gated, "red")
        check("⛔ the newer gate run concluded red: refused, the earlier green not counted",
              denied(answered) and "run 22" in reason(answered) and "run 21" in reason(answered)
              and "did not conclude green" in reason(answered), reason(answered)[:300])
        answered = gate_merge(gated, "stopped")
        check("⛔ the newer gate run was cancelled: refused, and never called a failure to fix",
              denied(answered) and "run 22" in reason(answered)
              and "not a failed one" in reason(answered)
              and "--invoke rerun" in reason(answered), reason(answered)[:300])
        answered = gate_merge(gated, "stale")
        check("⛔ the newest green started before the last body edit: refused, naming the "
              "run to re-run",
              denied(answered) and "--invoke rerun" in reason(answered)
              and "--argument 21" in reason(answered), reason(answered)[:300])
        listing = gate_listing("opened, edited, synchronize")
        gate_check = as_blocks(as_block(listing.data["host"])["checks"])[0]
        gate_check["triggers"] = [{"trigger": one, "paths": ["a.py"]}
                                  for one in as_texts(gate_check["triggers"])]
        check("⛔ and so does a workflow whose trigger states what it watches",
              denied(gate_merge(listing, "red")))
        requeued = [a_gate_run(23, "queued", "", "2026-01-01T00:06:00Z"),
                    a_gate_run(24, "completed", "success", "2026-01-01T00:05:00Z")]
        shapes["requeued"] = list(requeued)
        check("⛔ a queued re-run of an older run beside a newer green: refused",
              denied(gate_merge(gated, "requeued")))
        shapes["none"] = []
        check("⛔ no gate run at the head: refused, naming settle",
              "--invoke settle" in reason(gate_merge(gated, "none")))
        answered = guard_answer(_call(_land_call()), config=gated, now=1000.0,
                                store=fresh("gate"),
                                host=_a_host(comments=recorded, gate_code=1))
        check("⛔ a gate listing the host does not answer: denied as unread",
              denied(answered) and "could not be established" in reason(answered),
              reason(answered)[:300])
        for shape in ("queued", "green", "red", "stale"):
            check(f"a workflow whose triggers do not name `edited` holds nothing ({shape})",
                  gate_merge(unedited, shape) == {})
        # ⚠️ The project's root is no clone of that repository, and § 38's reading of one is held
        # by its own cases below, so it is stood in for here.
        read_split = rules_files.landing_reason

        def no_split(_root: str | Path, _base: str, _head: str, _config: Config) -> list[str]:
            return []

        setattr(rules_files, "landing_reason", no_split)
        try:
            through_reader = (gate_merge(loaded_gate, "queued"), gate_merge(loaded_gate, "green"))
        finally:
            setattr(rules_files, "landing_reason", read_split)
        check("⛔ through the shared reader, a host-only entry naming `edited` holds the merge",
              denied(through_reader[0]) and through_reader[1] == {})
        check("⛔ an `edited` comment is not the change's body: a comment event's entry holds "
              "nothing",
              gate_merge(gate_listing("created, edited", event="issue_comment"), "none") == {})
        shapes["pushed"] = [a_gate_run(25, "completed", "failure", "2026-01-01T00:05:00Z"),
                            {**a_gate_run(26, "completed", "success", "2026-01-01T00:06:00Z"),
                             "event": "push"}]
        check("⛔ a push run at the same head is not a reading of the body: the red change run "
              "still holds", denied(gate_merge(gated, "pushed")))
        cased, cased_unread = gate_unread(gated, "AN-OWNER/A-Repository", "7", A_HEAD,
                                          host=_a_host(gate=shapes["queued"], edited=edit_at))
        check("⛔ a change address in another case reaches the same repository's gate",
              cased_unread is None and len(cased) == 1, f"{cased} {cased_unread}")
        check("⛔ under `prompt` the gate's hold is refused, never put to the person",
              denied(answered := gate_merge(gate_listing("opened, edited", prompt=True),
                                            "queued"))
              and "--invoke settle" in reason(answered), reason(answered)[:200])
        gate_policy = [record_body(MERGE_QUESTION, "admitted by the policy", POLICY_BY,
                                     "2026-01-01T00:00:00Z", A_HEAD, APPROVED)]
        check("⛔ over a policy's record the gate's hold is refused too",
              denied(answered := gate_merge(gated, "queued", comments=gate_policy))
              and "--invoke settle" in reason(answered), reason(answered)[:200])
        asked_gate: list[list[str]] = []

        def counting(args: list[str], timeout: int) -> tuple[int, str]:
            asked_gate.append(args)
            return _a_host(comments=recorded)(args, timeout)

        guard_answer(_call(_land_call()), config=unedited, now=1000.0, store=fresh("gate"),
                     host=counting)
        check("and asks the host for no run listing",
              not any(args[:2] == ["run", "list"] for args in asked_gate), f"{asked_gate}")
        for shape, withdrawn in (("queued", True), ("green", False), ("red", True),
                                 ("stale", True)):
            gate_ask, gate_unread_reason, _ = done_held(
                gated, ask_change, A_HEAD,
                host=_a_host(comments=[], gate=shapes[shape], edited=edit_at))
            check(f"the merge ask reads the same gate ({shape}): "
                  + ("withdrawn, worded as the ask" if withdrawn else "not withdrawn"),
                  gate_unread_reason is None
                  and (bool(gate_ask) and all(one.startswith(ASKS) for one in gate_ask)
                       if withdrawn else gate_ask == []), f"{gate_ask}")

        out.append("")
        out.append("A split of a rules file that lost text holds the merge (§ 38, issue 857):")
        clone = rules_files._Project(str(fresh("split")), "clone")  # noqa: SLF001 -- its fixture
        rules_files._configured(clone.root, 900)  # noqa: SLF001
        stated_at = Path(clone.root, ".claude", "mjolnir.yaml")
        stated_at.write_text(stated_at.read_text(encoding="utf-8").replace(
            "OWNER/REPO", "an-owner/a-repository"), encoding="utf-8")
        unsplit = rules_files.OLD
        clone.commit({"CLAUDE.md": unsplit, "docs/runbook.md": "# Runbook\n"})
        clone.push("a-base/ref")
        clone.git("fetch", "-q", "origin")
        whole = rules_files._split_of(unsplit)  # noqa: SLF001
        kept_head = clone.commit(whole, "kept")
        clone.git("checkout", "-q", "main")
        lost_head = clone.commit({**whole, "docs/build.md": str(whole["docs/build.md"]).replace(
            "It is quick.", "")}, "lost")
        clone.git("checkout", "-q", "main")
        plain_head = clone.commit({"src/a.py": "a = 1\n"}, "plain")
        import config as reader  # noqa: PLC0415 -- the path is set at import time

        split_project = reader.load(clone.root)

        def split_merge(head: str) -> Block:
            return guard_answer(
                _call(_land_call()), config=split_project, now=1000.0, store=fresh("split-store"),
                host=_a_host(head=head, comments=[record_body(
                    MERGE_QUESTION, "yes", "a-person", "2026-01-01T00:00:00Z", head, APPROVED)]))

        answered = split_merge(lost_head)
        check("⛔ an approved merge whose split lost a sentence is denied, naming it",
              denied(answered) and "It is quick." in reason(answered), reason(answered)[:400])
        check("an approved merge whose split carried everything goes ahead",
              split_merge(kept_head) == {}, repr(split_merge(kept_head))[:400])
        split_ask = done_held(split_project, ask_change, lost_head, host=_a_host(head=lost_head))
        check("⛔ and the merge ask on the lossy one is withdrawn, naming the same sentence",
              split_ask[1] is None and any("It is quick." in one for one in split_ask[0]),
              repr(split_ask)[:400])
        clone.git("remote", "set-url", "origin", str(Path(clone.root).parent / "gone.git"))
        check("⛔ a split whose base cannot be fetched is denied as unread",
              denied(answered := split_merge(kept_head))
              and "could not be established" in reason(answered), reason(answered)[:400])
        check("a change touching no rules file reads the clone alone, with no fetch to fail",
              split_merge(plain_head) == {}, repr(split_merge(plain_head))[:400])

        def done_record(question: str, verdict: str, head: str) -> tuple[str, int]:
            return write_record("an-owner/a-repository#7", question, "it works", "a-person",
                                "x", head, run=lambda _args, _timeout: (0, ""), verdict=verdict)

        check("the record arm writes a done check's answer with a verdict and the head",
              done_record(a_check, APPROVED, A_HEAD)[1] == 0)
        check("and refuses one with no verdict",
              done_record(a_check, "", A_HEAD)[1] == 2)
        check("and refuses one with no head",
              done_record(a_check, APPROVED, "")[1] == 2)
        check("a question no done check names still carries no verdict",
              done_record("review_depth", APPROVED, A_HEAD)[1] == 2)

        out.append("")
        out.append("No skill puts the merge ask in one question with a person-answered check:")
        planted = ("Put `human_verification` and the merge ask in one question group, so the "
                   "person answers both at once.")
        check("a planted line bundling them reddens", bool(bundled_asks(planted)),
              repr(bundled_asks(planted)))
        for prose in (
            "Ask the merge alongside `human_verification`, together, in the same question.",
            "Offer `merge_now` beside the `checklist_ticked` question.",
            "Without waiting for an answer, put `human_verification` and the merge ask in one "
            "question group.",
            "Put `human_verification` and `merge_now` to the person in a single question.",
            "Ask the merge in the same prompt as `checklist_ticked`.",
        ):
            check(f"so does {prose[:40]!r}", bool(bundled_asks(prose)))
        for prose in (
            "Offer `merge_now` beside `human_verification` in one question, so one answer covers "
            "both.",
            "Put the merge ask and `checklist_ticked` in one question whose options tell a check "
            "that was made from one that was not.",
        ):
            check(f"⛔ and so does the offer's shape without its options, or for another check: "
                  f"{prose[:40]!r}", bool(bundled_asks(prose)))
        for prose in (
            "The merge ask and `human_verification` go in one question, whose options tell a check "
            "that was made from one that was not.",
            "The merge ask is put only once every such check is recorded as passing, and "
            "never in the same question group as `human_verification`.",
            "Put `human_verification` on its own, then the merge ask.",
            "The merge ask is not put in one question with `human_verification`.",
            "A `done:` check a person answers is not the merge ask either.",
        ):
            check(f"the conforming {prose[:40]!r} stays green", not bundled_asks(prose),
                  repr(bundled_asks(prose)))
        shipped = bundled_skill_lines()
        check("the shipped skills and references carry no bundling sentence", not shipped,
              "; ".join(shipped)[:300])

        out.append("")
        out.append("Nothing shipped joins a question that can end the work to one depending on it:")
        # The measured line (#876), under its file's own title, which is where its subject is named.
        exempt_ask = (
            "# File a work item: a unit the project exempts\n\n"
            "- **`ask`** ⇒ the question goes into the same confirmation the split does, with the "
            "class and its\n  kinds named. Not resolved by filing anyway.\n")
        check("the exemption line as it shipped reddens", bool(bundled_endings(exempt_ask)),
              repr(bundled_endings(exempt_ask)))
        joining = (
            "Put whether to release the claim and the scope in one call.",
            "Ask the take-over together with the remaining questions.",
            "The built finding goes in the same question as the design questions.",
            "Ask the go on the approach alongside how the work is split, and the other questions.",
            "Put the `Claim: go?` question and the design question in a single prompt.",
            "Ask for the go of the deploy in the same call as the remaining questions.",
            "Put the gate's three outcomes in one call with the design questions.",
            "Put the contract to the person together with the remaining questions.",
            "Offer to file the burn-down in the same question as the scope.",
            "The claim question is not put alone: it goes in the same call as the design questions.",
        )
        for prose in joining:
            check(f"the planted {prose[:44]!r} reddens", bool(bundled_endings(prose)))
        for prose in (
            "Put the claim question alone, then the design questions in one call.",
            "The exemption is asked first, never in the same call as the split.",
            "The built finding is not put in one question with the design questions.",
            "The remaining questions may share one call where none depends on another.",
            "Release the claim and read its scope in one call.",
            "Take the claim and read the scope of the item at once.",
        ):
            check(f"the conforming {prose[:44]!r} stays green", not bundled_endings(prose),
                  repr(bundled_endings(prose)))
        with tempfile.TemporaryDirectory() as planted_at:
            planted_plugin = Path(planted_at)
            (planted_plugin / "scripts").mkdir()
            (planted_plugin / "scripts" / "ask.py").write_text(
                f"ASK = {joining[0]!r}\nSAID = f'{{ASK}} once'\n", encoding="utf-8")
            carried = bundled_ending_lines(planted_plugin)
            check("a script carrying such a sentence in a string reddens, named by its file",
                  len(carried) == 1 and carried[0].startswith("scripts/ask.py: "), repr(carried))
        joined_lines = bundled_ending_lines()
        check("the shipped skills, references, agents and scripts carry no such sentence",
              not joined_lines, "; ".join(joined_lines)[:300])

        out.append("")
        out.append("No skill folds a setup step into a person-answered check's question:")
        # The case (#732): a stopped stack's restart put to the person inside the check leaves
        # the answer unrecordable, and the check comes twice.
        for prose in (
            "Put `human_verification` asking the person to start the stack and then check the bot.",
            "Fold the restart of the containers into the `human_verification` question.",
            "Ask the person to restart the services inside the `checklist_ticked` question.",
            "Where the stack is down, put `human_verification` as: bring it up, then verify.",
            # A negated fold early in the sentence does not clear a later one.
            "The step is not folded into the check; ask the person to restart the stack and "
            "then verify in `human_verification`.",
        ):
            check(f"the planted {prose[:40]!r} reddens", bool(folded_steps(prose)),
                  repr(folded_steps(prose)))
        for prose in (
            "A step the session is refused, such as starting the stack, is put to the person on "
            "its own before `human_verification`, and is never part of the check's question.",
            "Put `human_verification` on its own once the stack reads as started again.",
            "`human_verification` is put only after this role has exercised the running change.",
            "Ask the person to start the stack, read it back, and only then put "
            "`human_verification`.",
            # Ordinary sequencing after no setup act, and an inflection naming no step.
            "Put `human_verification` once the stack reads as started, and then confirm the "
            "answer is recorded.",
        ):
            check(f"the conforming {prose[:40]!r} stays green", not folded_steps(prose),
                  repr(folded_steps(prose)))
        folded = folded_skill_lines()
        check("the shipped skills and references fold no setup step into such a question",
              not folded, "; ".join(folded)[:300])

        out.append("")
        out.append("No skill stands the change up under `none` (§ 53, #818):")
        # The case (#818): with no target and the person asked to read the change, a session
        # must not stand the tree's stack up itself.
        for prose in (
            "Under `none`, where the person asks, start the stack from the tree and then put "
            "`human_verification`.",
            "With no target configured, stand the change up from the item's tree before the "
            "check is put.",
            "Where `try_it.target` is `none`, launch the services so the person can read the "
            "change.",
            # The arm's own `no` is not a negation of the act (review of #818).
            "Where no target is configured stand the change up from the item's tree.",
        ):
            check(f"the planted {prose[:40]!r} reddens", bool(composed_launches(prose)),
                  repr(composed_launches(prose)))
        for prose in (
            "Under `none` the role composes no launch and stops or starts nothing to stand the "
            "change up.",
            "Each item needing the running change is step 10's, never run against a launch this "
            "role composes.",
            "A request to stand the change up is answered with the same statement and "
            "`try_it.target`, never with a launch.",
            # A stand-up act with no `none` arm stated is the configured target's route.
            "The finishing role stands the target up from the item's tree.",
        ):
            check(f"the conforming {prose[:40]!r} stays green", not composed_launches(prose),
                  repr(composed_launches(prose)))
        launch_lines = composed_launch_lines()
        check("the shipped skills and references stand nothing up under `none`",
              not launch_lines, "; ".join(launch_lines)[:300])

        out.append("")
        out.append("No skill stops or starts what an exclusive resource covers outside a "
                   "claiming call (§ 10, #818):")
        for prose in (
            "Stop the shared stack and start this tree's own.",
            "Pause the main checkout's containers, then run the selective deploy from the tree.",
            "Restart the standing services once the person has read the change.",
            # A claiming call beside another act claims nothing for this one, and a hand-over
            # elsewhere in the sentence clears no act the role takes (review of #818).
            "Stop the shared stack and start this tree's own through the claiming command.",
            "Stop the shared stack and ask the person to check the change.",
        ):
            check(f"the planted {prose[:40]!r} reddens", bool(unclaimed_acts(prose)),
                  repr(unclaimed_acts(prose)))
        for prose in (
            "A step the session is refused, such as starting a stopped stack, is put to the "
            "person on its own.",
            "The process holding it is never killed to unblock a tool, and the stack is not "
            "stopped to free its port.",
            "Start the stack through the project's claiming command, which `claimed_by` "
            "matches.",
            "A role stops nothing an exclusive resource covers.",
        ):
            check(f"the conforming {prose[:40]!r} stays green", not unclaimed_acts(prose),
                  repr(unclaimed_acts(prose)))
        unclaimed_lines = unclaimed_act_lines()
        check("the shipped skills and references stop or start nothing a resource covers "
              "outside a claiming call", not unclaimed_lines, "; ".join(unclaimed_lines)[:300])

        out.append("")
        out.append("A local merge into a held branch is held to the change it lands:")

        def locally(command: str, project: Configuration = config,
                    comments: list[str] = recorded, git: GitRun | None = None,
                    listed: Sequence[int] = (7,)) -> Block:
            return guard_answer(_call(command), config=project, now=1000.0,
                                store=fresh("local"),
                                host=_a_host(comments=comments, listed=listed),
                                git=git if git is not None else _a_git(
                                    commits={"a-work-branch": A_HEAD,
                                             "a-remote/a-work-branch": A_HEAD}))

        for command, linear in (
                (_land_local("a-work-branch"), _land_local("a-work-branch", "--ff-only")),
                (_land_local("a-remote/a-work-branch"),
                 _land_local("a-remote/a-work-branch", "--squash", "--subject", "a-subject")),
                (_land_local("a-work-branch", root="a-directory"),
                 _land_local("a-work-branch", "--ff-only", root="a-directory"))):
            answered = locally(command, comments=[])
            check(f"`{command}` into the integration branch: refused with no record",
                  denied(answered) and "--question" in reason(answered), repr(answered)[:160])
            answered = locally(command)
            check(f"`{command}`: refused over the change's approval, as a merge commit",
                  denied(answered) and HISTORY_CITATION in reason(answered),
                  reason(answered)[:200])
            check(f"`{linear}`: allowed on the change's own approval at its head",
                  locally(linear) == {})
        for command in ("git merge a-work-branch", "git merge --ff-only a-work-branch",
                        "git merge --squash a-remote/a-work-branch",
                        "git -C a-directory merge --ff-only a-work-branch",
                        "cd a-directory && git merge --ff-only a-work-branch",
                        "git pull --rebase a-remote a-work-branch"):
            answered = locally(command)
            check(f"`{command}` made by hand: refused over the change's approval, naming the "
                  "finishing role's command",
                  denied(answered) and BARE_CITATION in reason(answered)
                  and "--local" in reason(answered), reason(answered)[:200])
        answered = locally(_land_local("a-work-branch", "--ff-only"),
                           git=_a_git(commits={"a-work-branch": A_LATER_HEAD}))
        check("a local ref that is not the change's head is refused, naming both",
              denied(answered) and A_HEAD in reason(answered)
              and A_LATER_HEAD in reason(answered), reason(answered)[:200])
        check("and a local ref that resolves to nothing is refused",
              denied(locally(_land_local("a-work-branch", "--ff-only"),
                             git=_a_git(commits={}))))
        opened: tuple[tuple[str, tuple[int, ...]], ...] = (
            ("no open change", ()), ("two open changes", (7, 8)))
        for label, numbers in opened:
            answered = locally(_land_local("a-work-branch", "--ff-only"), listed=numbers)
            check(f"a branch that is the head of {label} is refused, naming the branch",
                  denied(answered) and "a-work-branch" in reason(answered),
                  reason(answered)[:200])
        for redirected in ("git merge a-work-branch 2>&1", "git merge a-work-branch >a-file",
                           "git merge a-work-branch 2>/dev/null"):
            answered = locally(redirected, listed=())
            check(f"a redirected merge names the branch it takes, not the descriptor: "
                  f"{redirected}",
                  denied(answered) and "`a-work-branch`" in reason(answered)
                  and "`2`" not in reason(answered) and "a-file" not in reason(answered),
                  reason(answered)[:200])
        check("two refs merged at once are refused",
              denied(locally("git merge a-work-branch another-work-branch")))
        released = _a_git(branch="release/one", commits={"a-work-branch": A_HEAD})
        check("a branch nothing names as held is free",
              locally("git merge a-work-branch", comments=[], git=released) == {})
        guarded = _a_config([])
        as_block(guarded.data["host"])["landing"] = {"protected": ["release/*"]}
        check("and held once the project names it as protected",
              denied(locally("git merge a-work-branch", project=guarded, comments=[],
                             git=released)))
        as_block(guarded.data["host"])["landing"] = {"protected": "release/*"}
        check("and held where that one name is written without the list",
              denied(locally("git merge a-work-branch", project=guarded, comments=[],
                             git=released)))
        for label, command, git in (
            ("the base merged into a work branch", "git merge a-remote/a-base",
             _a_git(branch="a-work-branch")),
            ("the base pulled into a work branch", "git pull a-remote a-base",
             _a_git(branch="a-work-branch")),
            ("the integration branch brought level with its remote", "git merge --ff-only a-remote/a-base",
             None),
            ("the same with its output redirected and piped",
             "git merge --ff-only a-remote/a-base 2>&1 | tail -2", None),
            ("the same with its errors sent to a file", "git merge --ff-only a-remote/a-base 2>/dev/null",
             None),
            ("the same by its upstream's name", "git merge --ff-only @{u}", None),
            ("the same by a pull naming nothing", "git pull --ff-only", None),
            ("the same by a pull naming the branch itself", "git pull --rebase a-remote a-base",
             None),
            ("a merge already begun, abandoned", "git merge --abort", None),
            ("a merge with no branch checked out", "git merge a-work-branch",
             _a_git(branch=None)),
        ):
            check(f"{label} is free, with nothing read off the host",
                  guard_answer(_call(command), config=config, now=1000.0, store=fresh("local"),
                               host=_a_host(code=1),
                               git=git if git is not None else _a_git()) == {})
        work_git = _a_git(branch="a-work-branch", commits={"a-work-branch": A_HEAD})
        for label, command, git in (
            ("a write whose call goes on to read HEAD", f"curl -X PUT {endpoint} && "
             "git rev-parse HEAD", None),
            ("a write whose call carries the word GET in another command",
             f"curl -X PUT {endpoint}; echo GET", None),
            ("the base checked out and merged into in one call",
             "git checkout a-base && git merge a-work-branch", work_git),
            ("the same by switching", "git switch a-base; git merge a-work-branch", work_git),
            ("the branch checked out before this one, merged by its dash", "git merge -", None),
        ):
            check(f"{label}: refused with no record",
                  denied(guard_answer(_call(command), config=config, now=1000.0,
                                      store=fresh("local"), host=_a_host(comments=[]),
                                      git=git if git is not None else _a_git())))
        check("and a work branch created in the same call and merged into is free",
              guard_answer(_call("git checkout -b another-work-branch && git merge a-remote/a-base"),
                           config=config, now=1000.0, store=fresh("local"),
                           host=_a_host(code=1), git=_a_git()) == {})
        out.append("")
        out.append("History moves one way: the base merged into an item branch, nothing merged "
                   "onto a held branch:")

        def history_call(command: str, project: Configuration = config, git: GitRun | None = None,
                  listed: Sequence[int] = (7,), code: int = 0) -> Block:
            return guard_answer(_call(command), config=project, now=1000.0,
                                store=fresh("history"), host=_a_host(listed=listed, code=code),
                                git=git if git is not None else _a_git(branch="a-work-branch"))

        for command in ("git push --force a-remote a-work-branch",
                        "git push -f a-remote a-work-branch",
                        "git push --force-with-lease a-remote a-work-branch",
                        "git push --force-with-lease=a-work-branch:abc a-remote a-work-branch",
                        "git push a-remote +a-work-branch",
                        "git push a-remote +HEAD:a-work-branch",
                        "git push --force"):
            answered = history_call(command)
            check(f"`{command}` to a branch with an open change: refused, naming the change",
                  denied(answered) and "#7" in reason(answered)
                  and "`a-work-branch`" in reason(answered), reason(answered)[:200])
        check("the same push without force is free",
              history_call("git push a-remote a-work-branch") == {})
        check("a force push to a branch with no open change is free",
              history_call("git push --force a-remote a-work-branch", listed=()) == {})
        answered = history_call("git push --force a-remote a-work-branch", code=1)
        check("a force push whose open change could not be read is refused, saying so",
              denied(answered) and "could not be established" in reason(answered),
              reason(answered)[:200])
        check("and a branch deleted by an empty source is not read as a force push",
              history_call("git push a-remote :a-work-branch", code=1) == {})
        for command in ("git merge a-remote/a-base", "git merge --no-ff a-remote/a-base",
                        "git pull", "git pull --no-rebase a-remote a-base", "git merge @{u}",
                        "git pull --rebase=false"):
            answered = history_call(command, git=_a_git())
            check(f"`{command}` into the integration branch: refused as a merge commit",
                  denied(answered) and HISTORY_CITATION in reason(answered)
                  and "`a-base`" in reason(answered), reason(answered)[:200])
        for command in ("git merge --ff-only a-remote/a-base", "git pull --ff-only",
                        "git pull --rebase", "git pull -r a-remote a-base",
                        "git pull --rebase=merges"):
            check(f"`{command}` into the integration branch is free",
                  history_call(command, git=_a_git()) == {})
        check("and the base merged into an item branch with no flag is free",
              history_call("git merge a-remote/a-base") == {})
        tracked = {"refs/remotes/a-remote/a-base": A_HEAD}
        for command in ("git push a-remote a-base", "git push a-remote HEAD:a-base",
                        "git push a-remote a-work-branch:refs/heads/a-base"):
            answered = history_call(command, git=_a_git(commits=tracked, merges=A_LATER_HEAD))
            check(f"`{command}` carrying a commit with two parents: refused, naming it",
                  denied(answered) and A_LATER_HEAD[:12] in reason(answered),
                  reason(answered)[:200])
            check(f"`{command}` carrying none is free",
                  history_call(command, git=_a_git(commits=tracked)) == {})
        answered = history_call("git push a-remote a-base", git=_a_git(merges=None))
        check("a push onto a held branch whose commits could not be read is refused",
              denied(answered) and "could not be read" in reason(answered),
              reason(answered)[:200])
        guarded_release = _a_config([])
        as_block(guarded_release.data["host"])["landing"] = {"protected": ["release/*"]}
        check("a push onto a branch `protected` names is held the same way",
              denied(history_call("git push a-remote release/one", project=guarded_release,
                           git=_a_git(merges=A_LATER_HEAD))))
        check("and the same commit pushed to an item branch is free",
              history_call("git push a-remote a-work-branch",
                           git=_a_git(merges=A_LATER_HEAD)) == {})
        out.append("")
        out.append("Under the worktree model, the shared checkout takes no commit, push or cut "
                   "on a branch with no claim:")
        cutting = _a_config([], root=A_REPO)
        as_block(cutting.data["branch_model"])["kind"] = WORKTREE_KIND
        claimed = {"refs/remotes/origin/a-prefix/7-a-thing": A_HEAD,
                   "refs/remotes/a-remote/a-prefix/7-a-thing": A_HEAD}

        def shared_call(command: str, project: Configuration = cutting,
                        branch: str | None = "an-unclaimed-branch", shared: bool | None = True,
                        commits: dict[str, str] | None = None) -> Block:
            return guard_answer(_call(command), config=project, now=1000.0,
                                store=fresh("shared"), host=_a_host(listed=()),
                                git=_a_git(branch=branch, shared=shared,
                                           commits=claimed if commits is None else commits))

        for command in ("git switch -c an-unclaimed-branch",
                        "git checkout -b an-unclaimed-branch",
                        "git commit -m 'a message'",
                        "git push -u a-remote an-unclaimed-branch",
                        "git push",
                        "git add a-file && git commit -m 'a message' && git push",
                        "git -C ../a-checkout commit -m 'a message'"):
            answered = shared_call(command)
            check(f"`{command}` in the shared checkout on a branch with no claim: refused, "
                  f"naming the starting role",
                  denied(answered) and SHARED_CHECKOUT_CITATION in reason(answered)
                  and "`start`" in reason(answered)
                  and "`an-unclaimed-branch`" in reason(answered), reason(answered)[:200])
        answered = shared_call("git commit -m 'a message'", branch=None)
        check("a commit on no branch in the shared checkout is refused, saying so",
              denied(answered) and "no branch checked out" in reason(answered),
              reason(answered)[:200])
        for label, command, branch in (
                ("a commit on a branch whose claim is published", "git commit -m 'a message'",
                 "a-prefix/7-a-thing"),
                ("a push of it", "git push a-remote a-prefix/7-a-thing", "a-prefix/7-a-thing"),
                ("a cut of a claimed name", "git switch -c a-prefix/7-a-thing", "a-base"),
                ("the bookkeeping role's commit on the integration branch",
                 "git commit -m 'a message'", "a-base"),
                ("a fast-forward push of the integration branch", "git push a-remote a-base",
                 "a-base"),
                ("a call making no commit, push or cut", "git status && git log -1",
                 "an-unclaimed-branch")):
            check(f"{label} in the shared checkout is free",
                  shared_call(command, branch=branch) == {})
        destined = _a_config([], root=A_REPO)
        as_block(destined.data["branch_model"])["kind"] = WORKTREE_KIND
        destined.data["loop_exempt"] = {"classes": [], "destination": "a-docs-branch"}
        check("an exempt change committed to § 30's stated destination is free",
              shared_call("git commit -m 'a message'", project=destined,
                          branch="a-docs-branch") == {})
        check("a commit on an unclaimed branch in a linked tree outside the tree directory is free",
              shared_call("git commit -m 'a message'", shared=False) == {})
        check("a commit where the checkout could not be read proceeds, being undoable",
              shared_call("git commit -m 'a message'", shared=None) == {})
        answered = shared_call("git push a-remote an-unclaimed-branch", shared=None)
        check("a push where the checkout could not be read is refused, saying so",
              denied(answered) and "could not be read" in reason(answered),
              reason(answered)[:200])
        in_place = _a_config([], root=A_REPO)
        as_block(in_place.data["branch_model"])["kind"] = "in_place"
        check("under `in_place` the arm holds nothing",
              shared_call("git switch -c an-unclaimed-branch && git commit -m 'a message'",
                          project=in_place) == {})
        check("and with no branch model stated it holds nothing",
              shared_call("git commit -m 'a message'", project=_a_config([])) == {})
        answered = shared_call("git push --force a-remote an-unclaimed-branch")
        check("a force push the direction admits is still refused in the shared checkout",
              denied(answered) and SHARED_CHECKOUT_CITATION in reason(answered),
              reason(answered)[:200])
        tagged = dict(claimed, **{"refs/tags/a-tag": A_HEAD})
        check("a tag pushed from the integration branch updates no branch, and is free",
              shared_call("git tag a-tag && git push a-remote a-tag", branch="a-base",
                          commits=tagged) == {})
        check("and a branch named like a tag is still read as the branch",
              denied(shared_call("git push a-remote a-tag", commits=dict(
                  tagged, **{"refs/heads/a-tag": A_HEAD}))))
        check("the main tree of another repository is no project's shared checkout",
              shared_call("git -C ../a-scratch commit -m 'a message'",
                          project=_a_config_at_kind(WORKTREE_KIND, "/a-scratch-elsewhere")) == {})
        check("and a configuration naming no code root holds nothing",
              shared_call("git commit -m 'a message'",
                          project=_a_config_at_kind(WORKTREE_KIND, "")) == {})
        for command in ("git switch --detach && git commit -m 'a message'",
                        "git checkout --detach && git commit -m 'a message'",
                        "git switch -d && git commit -m 'a message'"):
            answered = shared_call(command, branch="a-base")
            check(f"`{command}` on the integration branch: refused as a commit on no branch",
                  denied(answered) and "no branch checked out" in reason(answered),
                  reason(answered)[:200])
        check("a branch checked out by `-t` is followed to its published name",
              shared_call("git checkout -t origin/a-prefix/7-a-thing && git commit -m 'a message'",
                          branch="a-base") == {})
        for stated, method_command, refused_here in (
                ("squash", _land_call(method="merge"), True),
                ("rebase", _land_call(method="merge"), True),
                ("squash", "gh pr merge 7 --merge", True),
                ("squash", f"gh api -X PUT {endpoint}", True),
                ("squash", f"gh api -X PUT {endpoint} -f merge_method=merge", True),
                ("squash", _land_call(method="squash"), False),
                ("rebase", _land_call(method="rebase"), False),
                (MERGE_COMMIT_METHOD, _land_call(method="merge"), False)):
            landing = _a_config([])
            as_block(landing.data["host"])["landing"] = {"method": stated}
            answered = guard_answer(_call(method_command), config=landing, now=1000.0,
                                    store=fresh("history"), host=_a_host(comments=recorded))
            check(f"`{method_command}` where the project lands by `{stated}`: "
                  + ("refused, naming the method" if refused_here else "allowed on its record"),
                  (denied(answered) and stated in reason(answered)
                   and HISTORY_CITATION in reason(answered)) if refused_here
                  else answered == {}, reason(answered)[:200])

        out.append("")
        out.append("An item created by hand, outside the filing role, is refused (§ 7):")

        def filing_call(command: str) -> Block:
            return guard_answer(_call(command), config=_a_config([]), now=1000.0,
                                store=fresh("filing"), host=_a_host(comments=[]))

        issues = "repos/an-owner/a-repository/issues"
        for refused_call in (
                "gh issue create --repo an-owner/a-repository --label bug --title a-title",
                "gh issue -R an-owner/a-repository create --title a-title",
                "gh project item-create 1 --owner an-owner --title a-title",
                "jira issue create -tTask -s a-summary",
                "acli jira workitem create --summary a-summary",
                f"gh api {issues} -f title=a-title",
                f"gh api -X POST /{issues} --input a-body.json",
                "gh api graphql -f query='mutation { createIssue(input: {}) { issue { id } } }'",
                f"curl -X POST https://api.github.invalid/{issues} -d @a-body.json",
                f"curl -s https://api.github.invalid/{issues} --json @a-body.json",
                "curl -XPOST https://a-site.invalid/rest/api/3/issue -H a-header",
                "curl --request POST 'https://a-site.invalid/rest/api/2/issue/bulk'",
                "curl -d name=a-card 'https://api.trello.invalid/1/cards?idList=a-list'",
                "http POST https://a-site.invalid/rest/api/3/issue summary=a-summary",
                "http https://a-site.invalid/rest/api/3/issue summary=a-summary",
                f"gh api https://api.github.invalid/{issues} -f title=a-title",
                f"curl -sd @a-body.json https://api.github.invalid/{issues}",
                f"curl --data=@a-body.json https://api.github.invalid/{issues}",
                "env GH_REPO=an-owner/a-repository gh issue create --title a-title",
                "git status && gh issue create --title a-title"):
            answered = filing_call(refused_call)
            check(f"`{refused_call[:60]}` is refused, naming the filing role",
                  denied(answered) and FILING_CITATION in reason(answered)
                  and "filing role" in reason(answered), reason(answered)[:200])
        for allowed_call in (
                "python3 plugins/mjolnir/scripts/port.py --invoke create_item --argument a-body",
                "gh issue list --repo an-owner/a-repository",
                "gh issue view 738 --json title",
                "gh issue comment 738 --body a-comment",
                f"gh api {issues}",
                f"gh api {issues} --jq '.[].number'",
                f"gh api -X PATCH {issues}/7 -f state=closed",
                f"gh api {issues}/7/comments -f body=a-comment",
                f"curl -s https://api.github.invalid/{issues}",
                f"curl -X POST https://api.github.invalid/{issues}/7/comments -d @a-body.json",
                "curl -G https://a-site.invalid/rest/api/3/issue -d fields=summary",
                "http https://a-site.invalid/rest/api/3/issue fields==summary",
                f"gh api {issues}/7/comments -F 'body=see https://api.github.invalid/{issues}'",
                f"curl -d @a-body.json -H 'Link: https://api.github.invalid/{issues}' "
                "https://a-site.invalid/a-hook",
                "gh issue create --help",
                "grep -rn 'gh issue create' plugins",
                "git commit -m 'gh issue create is refused'"):
            answered = filing_call(allowed_call)
            check(f"`{allowed_call[:60]}` creates nothing and is not refused",
                  not denied(answered), reason(answered)[:200])

        out.append("")
        out.append("A change opened outside the finishing role's command is refused (§ 7):")
        pulls = "repos/an-owner/a-repository/pulls"
        raw_create = "gh pr create --repo an-owner/a-repository --base main --body-file b.md"
        for refused_call in (
                raw_create,
                f"gh pr create -d --title a-title --body 'see https://api.github.invalid/{issues}'",
                "gh pr -R an-owner/a-repository create --fill",
                "gh pr new --fill",
                f"gh api {pulls} -f title=a-title -f head=a -f base=main",
                f"gh api -X POST /{pulls} --input a-body.json",
                "gh api graphql -f query='mutation { createPullRequest(input: {}) { id } }'",
                f"curl -X POST https://api.github.invalid/{pulls} -d @a-body.json",
                f"curl -sd @a-body.json https://api.github.invalid/{pulls}",
                f"curl -d @a-body.json api.github.invalid/{pulls}",
                f"wget --post-file=a-body.json https://api.github.invalid/{pulls}",
                f"http POST https://api.github.invalid/{pulls} title=a-title",
                "env GH_REPO=an-owner/a-repository gh pr create --fill",
                "git push origin a-branch && gh pr create --fill"):
            answered = filing_call(refused_call)
            check(f"`{refused_call[:60]}` is refused, naming the finishing role and its command",
                  denied(answered) and CREATE_CITATION in reason(answered)
                  and "finishing role" in reason(answered)
                  and "open_change.py" in reason(answered), reason(answered)[:200])
        for allowed_call in (
                "python3 plugins/mjolnir/scripts/open_change.py --repo an-owner/a-repository "
                "--branch feature/7-x --title 'gh pr create is refused' --body-file b.md "
                "--repo-root . --source-root .",
                "gh pr view 7 --json milestone",
                "gh pr list --head feature/7-x",
                "gh pr edit 7 --body-file b.md",
                "gh pr reopen 7",
                "gh pr create --help",
                f"gh api {pulls}",
                f"gh api {pulls} --jq '.[].number'",
                f"gh api -X PATCH {pulls}/7 -f title=a-title",
                f"gh api {pulls}/7/comments -f body=a-comment",
                f"curl -s https://api.github.invalid/{pulls}",
                "grep -rn 'gh pr create' plugins",
                f"wget -qO- https://api.github.invalid/{pulls}",
                "git commit -m 'gh pr create is refused'"):
            answered = filing_call(allowed_call)
            check(f"`{allowed_call[:60]}` opens nothing and is not refused",
                  not denied(answered), reason(answered)[:200])
        # ⛔ Planted: with the arm removed, the raw create reads as allowed, so the refusal
        # above is this arm's and no other's.
        kept_arm = create_change_guard

        def no_arm(_config: Reading, _command: str) -> Block:
            return {}

        setattr(enforce, "create_change_guard", no_arm)
        try:
            unarmed = filing_call(raw_create)
        finally:
            setattr(enforce, "create_change_guard", kept_arm)
        check("planted: with the arm removed, the raw create is no longer refused",
              not denied(unarmed), reason(unarmed)[:200])

        out.append("")
        out.append("A merge made outside the finishing role's command is refused (§ 7):")
        by_hand = (
            "gh pr merge 7 --squash",
            "gh pr merge 7 --repo an-owner/a-repository --squash --delete-branch",
            "gh pr merge --squash",
            "gh api --method PUT repos/an-owner/a-repository/pulls/7/merge",
            f"curl -X PUT {endpoint}",
            "git merge --ff-only a-work-branch",
            "git pull --rebase a-remote a-work-branch",
        )
        local_git = _a_git(commits={"a-work-branch": A_HEAD,
                                    "a-remote/a-work-branch": A_HEAD})
        policy_mode = _a_config([])
        policy_mode.data["merge"] = {"mode": MERGE_MODE_POLICY}
        prompt_mode = _a_config([])
        as_block(prompt_mode.data["host"])["landing"] = {"unrecorded_merge": UNRECORDED_PROMPT}
        policy_said = record_body(MERGE_QUESTION, f"admitted on bundle {'0' * 64}", POLICY_BY,
                                  "x", A_HEAD, APPROVED)

        def merged_by(command: str, project: Configuration = config,
                      comments: Sequence[str] = tuple(recorded),
                      mode: str | None = None) -> Block:
            return guard_answer(_call(command, mode=mode), config=project, now=1000.0,
                                store=fresh("bare"), host=_a_host(comments=list(comments)),
                                git=local_git)

        for command in by_hand:
            answered = merged_by(command)
            check(f"`{command}` over an approved record at the head: refused, naming the "
                  "finishing role and its command",
                  denied(answered) and BARE_CITATION in reason(answered)
                  and "finishing role" in reason(answered) and "land.py" in reason(answered),
                  reason(answered)[:200])
            check(f"`{command}` under `prompt`: refused, never put to the person",
                  denied(merged_by(command, project=prompt_mode, mode="default")))
            check(f"`{command}` over the policy's record under `{MERGE_MODE_POLICY}`: refused",
                  denied(answered := merged_by(command, project=policy_mode,
                                               comments=[policy_said]))
                  and BARE_CITATION in reason(answered), reason(answered)[:200])
            check(f"`{command}` under `{MERGE_MODE_PERSON}`: that setting's refusal, unchanged",
                  denied(answered := merged_by(command, project=on_host))
                  and MERGE_MODE_PERSON in reason(answered)
                  and BARE_CITATION not in reason(answered), reason(answered)[:200])
        for label, command in (
            ("the finishing role's command, naming the item", _land_call()),
            ("the same for a change that carries no item, stated", _land_call(item=None)),
            ("the same landing locally", _land_local("a-work-branch", "--ff-only")),
        ):
            check(f"{label}: allowed on the approved record",
                  merged_by(command) == {}, reason(merged_by(command))[:200])
            check(f"{label}: and refused with no record, naming the merge ask",
                  denied(answered := merged_by(command, comments=()))
                  and "--question" in reason(answered), reason(answered)[:200])
        check(f"under `{MERGE_MODE_POLICY}` the policy's record admits the finishing role's "
              "command",
              merged_by(_land_call(), project=policy_mode, comments=[policy_said]) == {})
        # ⛔ The command read in a form the guard cannot read exactly fails closed: the shell
        # may hand it words the guard never saw (a review finding, reproduced).
        for label, command in (
            ("a call the command's own grammar refuses",
             f"python3 {LAND_SCRIPT} --change an-owner/a-repository#7 --method squash"),
            ("a change the shell expands",
             f"C=an-owner/a-repository#7; python3 {LAND_SCRIPT} --change $C --method squash "
             "--no-item"),
        ):
            check(f"{label}: refused over an approved record, as a change nothing resolves",
                  denied(answered := merged_by(command)) and "resolve" in reason(answered),
                  reason(answered)[:200])
        for label, command in (
            ("under an interpreter flag that takes a value",
             _land_call().replace("python3", "python3 -X utf8", 1)),
            ("through `uv run`", _land_call().replace("python3", "uv run", 1)),
            ("followed by a shell comment", _land_call() + " # landing it"),
        ):
            check(f"the command {label}: held to the record, refused with none",
                  denied(answered := merged_by(command, comments=()))
                  and "--question" in reason(answered), reason(answered)[:200])
        answered = merged_by(_land_call() + " && gh pr merge 8 --squash --repo "
                             "an-owner/a-repository")
        check("a merge by hand chained behind the command is refused, the `#` of its change "
              "hiding nothing after it",
              denied(answered) and BARE_CITATION in reason(answered), reason(answered)[:200])
        for label, command, git in (
            ("the base merged into a work branch", "git merge a-remote/a-base",
             _a_git(branch="a-work-branch")),
            ("a held branch brought level with its own remote",
             "git merge --ff-only a-remote/a-base", None),
            ("a merge already begun, continued", "git merge --continue", None),
            ("a merge already begun, abandoned", "git merge --abort", None),
            ("a change's merge state read", "gh pr view 7 --json state,mergedAt,mergeCommit",
             None),
        ):
            check(f"{label} lands no change and stays free",
                  guard_answer(_call(command), config=config, now=1000.0, store=fresh("bare"),
                               host=_a_host(code=1),
                               git=git if git is not None else _a_git()) == {})
        # ⛔ The planted violation: the same bare merge over the same approved record,
        # read by the record arm alone with this arm stood down, is allowed -- which the
        # first assertion of this section reddens on, so that assertion is the arm's.
        stood_down = merge_guard(config, "gh pr merge 7 --squash",
                              host=_a_host(comments=recorded))
        check("planted: with the arm stood down the bare merge is allowed, so the refusal "
              "above is the arm's", stood_down == {}, repr(stood_down)[:200])

        out.append("")
        out.append("Every call in a command is read, whatever comes before it:")
        answered = history_call("git push --force a-remote a-work-branch && gh pr merge 7 --squash")
        check("a force push beside a host merge is still read",
              denied(answered) and "force-pushes" in reason(answered), reason(answered)[:200])
        answered = history_call("git pull --ff-only && git merge a-remote/a-base", git=_a_git())
        check("a linear pull before a merge does not hide the merge",
              denied(answered) and HISTORY_CITATION in reason(answered), reason(answered)[:200])
        check("a force push naming a branch beside `--tags` is read",
              denied(history_call("git push --force --tags a-remote a-work-branch")))
        check("and `--tags` alone updates no branch, so nothing is read for it",
              history_call("git push --force --tags", code=1) == {})
        check("a push onto a held branch beside `--tags` is read",
              denied(history_call("git push --tags a-remote a-base",
                                  git=_a_git(merges=A_LATER_HEAD))))
        escaped_body = ("curl -X PUT -d \"{\\\"merge_method\\\":\\\"squash\\\"}\" "
                        "https://api.github.invalid/repos/an-owner/a-repository/pulls/7/merge")
        check("an endpoint body with escaped quotes is read for its method",
              host_merge_method(escaped_body) == "squash", repr(host_merge_method(escaped_body)))
        check("a pull stating `--ff-only` beside `--no-rebase` is a fast-forward",
              linear_flags("pull", ["--no-rebase", "--ff-only"]))
        two_held = {"refs/remotes/a-remote/a-base": A_HEAD,
                    "refs/remotes/a-remote/release/one": A_HEAD}
        check("a fast-forward of one held branch onto another carries no new merge commit",
              history_call("git push a-remote a-base:release/one", project=guarded_release,
                           git=_a_git(commits=two_held, merges=A_LATER_HEAD,
                                      covers=("refs/remotes/a-remote/a-base",))) == {})
        check("and a merge commit no held branch holds is still refused on the same push",
              denied(history_call("git push a-remote a-base:release/one",
                                  project=guarded_release,
                                  git=_a_git(commits=two_held, merges=A_LATER_HEAD))))
        prompting_squash = _a_config([])
        as_block(prompting_squash.data["host"])["landing"] = {
            "unrecorded_merge": UNRECORDED_PROMPT, "method": "squash"}
        answered = guard_answer(_call("gh pr merge 7 --merge", mode="default"),
                                config=prompting_squash, now=1000.0, store=fresh("history"),
                                host=_a_host(comments=[]))
        check("a merge commit the project would put to the person is refused instead",
              denied(answered) and HISTORY_CITATION in reason(answered), reason(answered)[:200])
        squashing = _a_config([])
        as_block(squashing.data["host"])["landing"] = {"method": "squash"}
        answered = guard_answer(_call(_land_call(method="merge")), config=squashing, now=1000.0,
                                store=fresh("history"), host=_a_host(comments=[]))
        check("a merge commit with no record names both refusals, the direction first",
              denied(answered) and reason(answered).index(HISTORY_CITATION)
              < reason(answered).index("--question"), reason(answered)[:300])

        check("a configuration that does not resolve refuses a local merge into the "
              "integration branch",
              denied(unread_merge_guard("git merge a-work-branch", "", git=_a_git())))
        check("and leaves the base merged into a work branch alone",
              unread_merge_guard("git merge a-remote/a-base", "",
                                 git=_a_git(branch="a-work-branch")) == {})

        # --- a merge put to the person at the prompt ----------------------
        out.append("")
        out.append("A project may put a merge no approval covers to the person at the prompt:")
        prompting = _a_config([])
        as_block(prompting.data["host"])["landing"] = {"unrecorded_merge": UNRECORDED_PROMPT}
        refusing = _a_config([])
        as_block(refusing.data["host"])["landing"] = {"unrecorded_merge": UNRECORDED_DENY}
        notes = itertools.count()

        def decision(answer: Block) -> str:
            return str(as_block(answer.get("hookSpecificOutput")).get("permissionDecision") or "")

        def at_prompt(project: Configuration = prompting, comments: Sequence[str] = (),
                      mode: str = "default", where: Path | None = None,
                      command: str = _land_call(), code: int = 0, number: int | None = 7,
                      head: str | None = A_HEAD) -> Block:
            return guard_answer(_call(command, mode=mode), config=project, now=1000.0,
                                store=where or fresh(f"prompt-{next(notes)}"),
                                host=_a_host(comments=list(comments), code=code, number=number,
                                             head=head))

        for mode in sorted(live.ANSWERED_BY_A_PERSON):
            answered = at_prompt(mode=mode)
            check(f"no record, in {mode!r}: put to the person", decision(answered) == "ask",
                  repr(answered)[:160])
        answered = at_prompt()
        check("and the prompt names the change, the commit and that the answer is recorded",
              "an-owner/a-repository#7" in reason(answered) and A_HEAD in reason(answered)
              and "recorded" in reason(answered), reason(answered)[:200])
        for mode in [*sorted(live.ANSWERED_BY_THE_SESSION), "", "a-mode-nobody-named"]:
            answered = at_prompt(mode=mode)
            check(f"in {mode!r}, where no person answers: refused, saying why",
                  denied(answered) and "no person answers" in reason(answered)
                  and "--question" in reason(answered), repr(answered)[:160])
        check("a project stating nothing is refused in a mode a person answers",
              denied(at_prompt(project=config)))
        check("and so is one stating deny", denied(at_prompt(project=refusing)))
        for verdict in [*(word for word in verdicts() if word != APPROVED), ""]:
            check(f"a last record whose verdict is {verdict!r}: put to the person",
                  decision(at_prompt(comments=[record_body(
                      MERGE_QUESTION, "not now", "a-person", "x", A_HEAD, verdict)])) == "ask")
        check("an approval given at an earlier commit: put to the person",
              decision(at_prompt(comments=recorded, head=A_LATER_HEAD)) == "ask")
        check("an approval covering this commit is allowed without a prompt",
              at_prompt(comments=recorded) == {})
        unanswered: tuple[tuple[str, _HostAnswers], ...] = (
            # ⚠️ No change left unresolved: the finishing role's command always names its
            # change, and the client's form naming none is refused as a merge by hand.
            ("a record the host did not answer for", {"code": 1}),
            ("a head the host did not answer for", {"head": None}))
        for label, host in unanswered:
            check(f"{label}: refused even where the project prompts",
                  denied(at_prompt(**host)))

        out.append("")
        out.append("An approval given at the prompt is recorded, or the report says it was not:")
        bodies: list[str] = []

        def recording(code: int = 0) -> HostRun:
            def run(args: list[str], _timeout: int) -> tuple[int, str]:
                bodies.append(Path(args[args.index("--body-file") + 1]).read_text(
                    encoding="utf-8"))
                return code, "an-address-the-host-printed"
            return run

        def finished(where: Path, event: str = "PostToolUse", project: Configuration = prompting,
                     code: int = 0) -> Block:
            return release_answer({**_call(_land_call(), mode="default"),
                                   "hook_event_name": event},
                                  config=project, now=1000.0, store=where,
                                  host=recording(code),
                                  read=_no_reading)

        where = fresh("prompt-recorded")
        at_prompt(where=where)
        said = str(finished(where).get("systemMessage") or "")
        written = answers_in(bodies[-1]) if bodies else []
        check("the call having run, the answer is recorded as the merge ask's own",
              [(a["question"], a["verdict"], a["at commit"]) for a in written]
              == [(MERGE_QUESTION, APPROVED, A_HEAD)], repr(written))
        check("and names the route as who answered, and no person",
              [a["answered by"] for a in written] == [PROMPT_ANSWERER], repr(written))
        check("and the report says it was recorded",
              "recorded on the change" in said and "NOT" not in said, said[:200])
        check("and the record it wrote is one the guard then allows",
              at_prompt(comments=bodies[-1:]) == {})
        before = len(bodies)
        finished(where)
        check("a second exit event for the same call writes nothing more", len(bodies) == before)
        where = fresh("prompt-unwritten")
        at_prompt(where=where)
        said = str(finished(where, code=1).get("systemMessage") or "")
        check("a record the host refused is reported as not recorded",
              "NOT recorded" in said and "record" in said, said[:200])

        def raising(error: Exception) -> HostRun:
            def run(args: list[str], _timeout: int) -> tuple[int, str]:
                raise error
            return run

        raised_by: tuple[tuple[str, Exception, bool], ...] = (
            ("a write that times out", subprocess.TimeoutExpired(["gh"], HOST_TIMEOUT), True),
            ("a client that is not there", FileNotFoundError("gh"), False))
        for label, raised, unknown in raised_by:
            where = fresh(f"prompt-raised-{next(notes)}")
            at_prompt(where=where)
            said = str(release_answer(
                {**_call(_land_call(), mode="default"), "hook_event_name": CALL_FINISHED},
                config=prompting, now=1000.0, store=where, host=raising(raised),
                read=_no_reading).get("systemMessage") or "")
            if unknown:
                # ⛔ A write stopped at its bound may have landed, so it is never
                # reported as not recorded: the comments are read before `record`.
                check(f"{label}: reported as unknown, naming the comments to read before "
                      "`record` runs again, never as not recorded",
                      "unknown" in said and "change's comments" in said and "`record`" in said
                      and "NOT recorded" not in said, said[:300])
            else:
                check(f"{label}: reported as not recorded rather than raised",
                      "NOT recorded" in said, said[:200])
        where = fresh("prompt-failed")
        at_prompt(where=where)
        before = len(bodies)
        said = str(finished(where, event="PostToolUseFailure").get("systemMessage") or "")
        check("a call that failed records nothing", len(bodies) == before)
        check("and says that nothing was recorded", "no answer" in said and "recorded" in said,
              said[:200])
        where = fresh("prompt-replaced")
        at_prompt(where=where)
        at_prompt(where=where, comments=recorded)
        before = len(bodies)
        finished(where)
        check("a note a declined prompt left is cleared by the next answer to the same call",
              len(bodies) == before)
        where = fresh("prompt-never-asked")
        at_prompt(where=where, comments=recorded)
        before = len(bodies)
        finished(where)
        check("a merge a recorded approval allowed writes no second record",
              len(bodies) == before)
        check("the finishing role's local landing with no record is put to the person too",
              decision(guard_answer(_call(_land_local("a-work-branch", "--ff-only"),
                                          mode="default"), config=prompting,
                                    now=1000.0, store=fresh("prompt-route"),
                                    host=_a_host(comments=[]),
                                    git=_a_git(commits={"a-work-branch": A_HEAD})))
              == "ask")
        for label, command in (
            ("the client's merge subcommand", "gh pr merge 7 --squash"),
            ("a local merge into the integration branch", "git merge --ff-only a-work-branch"),
            ("a write to the endpoint by its address",
             "curl -X PUT https://api.github.invalid/repos/an-owner/a-repository/pulls/7/merge"),
        ):
            answered = guard_answer(_call(command, mode="default"), config=prompting,
                                    now=1000.0, store=fresh("prompt-route"),
                                    host=_a_host(comments=[]),
                                    git=_a_git(commits={"a-work-branch": A_HEAD}))
            check(f"{label} made by hand is refused, never put to the person",
                  denied(answered) and BARE_CITATION in reason(answered), reason(answered)[:200])
        allowed_after = _registered_timeout(CALL_FINISHED)
        check("and the write and the reads after it fit inside the exit hook's own timeout",
              isinstance(allowed_after, (int, float))
              and HOST_TIMEOUT + 2 * BEHIND_TIMEOUT < allowed_after,
              f"{HOST_TIMEOUT} + 2 x {BEHIND_TIMEOUT}, {allowed_after}")

        # ⛔ The measured leak, asserted directly rather than implied by the
        # ordering of the code: a place taken by a call that is then refused is a
        # place nothing releases, a call refused before it runs reaching no event
        # at all.
        out.append("")
        out.append("A call this guard refuses leaves no place behind:")
        where = fresh("ordering")
        both = _a_config([_a_resource(cap=1, claimed_by="pr merge")])
        answered = guard_answer(_call("gh pr merge 7"), config=both, now=1000.0,
                                store=where, host=_a_host(comments=[]))
        check("the merge is refused", denied(answered))
        check("and nothing was held on its way to being refused",
              not live_leases(where, 1000.0),
              f"{len(live_leases(where, 1000.0))} lease(s) left behind")

        # ⛔ The same rule across resources rather than across arms: one call may
        # claim several, and a place taken for a call a later resource refuses is
        # a place nothing releases.
        out.append("")
        out.append("A call refused on one resource gives back the place it took on another:")
        where = fresh("several")
        several = _a_config([
            _a_resource(name="the-free-one", cap=2, claimed_by="a-claiming-command"),
            _a_resource(name="the-full-one", cap=1, claimed_by="a-claiming-command"),
        ])
        guard_answer(_call("a-claiming-command", session="the-holder"), config=several,
                     now=1000.0, store=where)
        before = len(live_leases(where, 1000.0))
        answered = guard_answer(_call("a-claiming-command", session="another"), config=several,
                                now=1000.0, store=where)
        check("the call is refused on the resource that is full", denied(answered))
        check("and names only that one", "the-full-one" in reason(answered)
              and "the-free-one" not in reason(answered), reason(answered)[:140])
        check("and left no place behind on the one that had room",
              len(live_leases(where, 1000.0)) == before,
              f"{len(live_leases(where, 1000.0))} lease(s), was {before}")

        out.append("")
        out.append("And it answers for a merge and for nothing else:")
        for label, command in (
            ("a read of the same change", "gh pr view 7 --json state"),
            ("a path that merely contains the word", "gh api repos/an-owner/a-repository/merges"),
            ("a local merge of branches", "git -C . merge --no-ff a-branch"),
            ("a tool that is not the guarded one", ""),
            # ⚠️ The same path, read rather than written — which is one of the
            # reads the finishing role makes *before* it merges anything, so a
            # grammar firing on the path alone would refuse it.
            ("the raw arm read rather than written",
             "gh api repos/an-owner/a-repository/pulls/7/merge"),
            ("and the same read with its method stated",
             "gh api --method GET repos/an-owner/a-repository/pulls/7/merge"),
        ):
            payload: Block = (_call(command) if command
                              else {"tool_name": "Write", "tool_input": {}})
            answered = guard_answer(payload, config=config, now=1000.0, store=fresh("merge"),
                                    host=_a_host(comments=[]), git=_a_git("a-work-branch"))
            check(f"{label}: no answer", answered == {}, repr(answered)[:140])

        # --- the run the host has already made ------------------------------
        out.append("")
        out.append("A command the host has already run for this commit is refused:")

        def already(command: str, project: Config | None = None, runs: list[Value] | None = None,
                    jobs: list[Value] | None = None, mergeable: str | None = None,
                    host_code: int = 0, tree: TreeRead | None = None,
                    merge_status: str | None = None,
                    environment: Mapping[str, str] | None = None, probe: ShellRun | None = None,
                    cwd: str | None = None, session: str | None = None,
                    change: ChangeRead = A_CHANGE_NOTHING_WATCHES,
                    refused: dict[str, str] | None = None) -> Block:
            return already_run_guard(
                project if project is not None else _a_project(A_MIRRORED_RUN),
                command,
                host=_a_host_making(runs=runs if runs is not None else [_a_run()],
                                    jobs=jobs, mergeable=mergeable, code=host_code,
                                    merge_status=merge_status, refused=refused),
                code=tree if tree is not None else _a_tree(),
                environment=environment if environment is not None else {},
                probe=probe,
                cwd=cwd,
                session=session,
                change=change,
            )

        def message_of(answer: Block) -> str:
            return str(answer.get("systemMessage", ""))

        answered = already("a-mirrored-command")
        check("the mirrored command in command position is refused", denied(answered),
              repr(answered)[:160])
        check("and the refusal names the run it was refused on",
              "A workflow" in reason(answered), reason(answered)[:160])
        check("and names what would unblock it",
              "`settle`" in reason(answered), reason(answered)[:200])

        # ⛔ The measured defect this answer exists against (issue 654): read on the
        # runs alone, a tree the host had not seen yet let every mirrored command
        # through, and a session ran each one locally before every push and then
        # waited for the host to run the same commands on the same code.
        out.append("")
        out.append("A mirrored command the host will run for the change is refused before the push:")
        unpushed_states: tuple[tuple[str, _AlreadyArgs], ...] = (
            ("a tree carrying edits",
             {"tree": _a_tree(dirty=True), "change": A_CHANGE_IT_REACHES}),
            ("a commit the host has no run of yet",
             {"tree": _a_tree(head="an-unpushed-commit"), "runs": [],
              "change": A_CHANGE_IT_REACHES}),
            ("a commit whose only run is another workflow's",
             {"runs": [_a_run(workflow="Another workflow")], "change": A_CHANGE_IT_REACHES}),
        )
        for label, kwargs in unpushed_states:
            unpushed = already("a-mirrored-command", **kwargs)
            check(f"{label}: refused", denied(unpushed), repr(unpushed)[:200])
            check(f"{label}: and the answer is `{THE_HOSTS_TO_RUN}`",
                  THE_HOSTS_TO_RUN in reason(unpushed), reason(unpushed)[:200])
            check(f"{label}: naming the workflow and the remedy",
                  "A workflow" in reason(unpushed) and "push" in reason(unpushed)
                  and "`settle`" in reason(unpushed), reason(unpushed)[:300])
        for label, call in (
            ("a command no workflow mirrors", "an-unmirrored-command"),
            ("a call whose prose merely carries the mirrored one",
             "a-printing-command a-mirrored-command"),
        ):
            allowed = already(call, tree=_a_tree(dirty=True), change=A_CHANGE_IT_REACHES)
            check(f"{label}, on the same unpushed tree: allowed", allowed == {},
                  repr(allowed)[:200])
        only_releases = _a_project([{"workflow": "A workflow", "mirrors": "a-mirrored-command",
                                     "triggers": "pull_request -> a-release-branch"}])
        for label, project, read_as, expected in (
            ("a workflow whose triggers do not fire on the change",
             only_releases, A_CHANGE_IT_REACHES, NOTHING_HAS_RUN),
            ("a change that could not be read", None,
             _a_change(unread="a reason the change was not read"), UNESTABLISHED),
        ):
            answered = already("a-mirrored-command", project=project, tree=_a_tree(dirty=True),
                               change=read_as)
            check(f"{label}: proceeds", not denied(answered), repr(answered)[:200])
            check(f"{label}: and the answer is `{expected}`", expected in message_of(answered),
                  message_of(answered)[:200])
        def triggered(triggers: str) -> Config:
            return _a_project([{"workflow": "A workflow", "mirrors": "a-mirrored-command",
                                "triggers": triggers}])

        check("a trigger naming both types the next push may produce reaches the change",
              denied(already("a-mirrored-command",
                             project=triggered("pull_request (opened, synchronize) -> *"),
                             tree=_a_tree(dirty=True), change=A_CHANGE_IT_REACHES)))
        # ⛔ Measured by review: read as reached where either type reached, a
        # workflow filtering on `opened` refused a call for an already-open change
        # the host would not run it for.
        one_type = already("a-mirrored-command", project=triggered("pull_request (opened) -> *"),
                           tree=_a_tree(dirty=True), change=A_CHANGE_IT_REACHES)
        check("a trigger naming one of the two is unestablished, and the call proceeds",
              not denied(one_type) and UNESTABLISHED in message_of(one_type),
              repr(one_type)[:200])
        check("a tree standing on its base is read as a push to it",
              denied(already("a-mirrored-command", project=triggered("push -> a-base"),
                             tree=_a_tree(dirty=True),
                             change=_a_change(branch="a-base", base="a-base"))))
        # ⛔ Measured by review: read as the change against the base alone, a
        # workflow triggered on a push to any branch was read as reaching nothing.
        check("a branch's own push is read beside the change it opens",
              denied(already("a-mirrored-command", project=triggered("push -> *"),
                             tree=_a_tree(dirty=True), change=A_CHANGE_IT_REACHES)))
        # ⛔ Measured by review: asked whether the change is conflicted before the
        # reach was read, an uncomputed merge state — the ordinary state just after a
        # push — let a pushed commit with no run yet through, and a conflicted one
        # proceeded where an edited tree on the same branch was refused.
        for label, mergeable in (("uncomputed", "UNKNOWN"), ("conflicted", "CONFLICTING")):
            unread_state = already("a-mirrored-command", runs=[], mergeable=mergeable,
                                   tree=_a_tree(head="a-pushed-commit"),
                                   change=A_CHANGE_IT_REACHES)
            check(f"a commit with no run yet whose merge state is {label} is still refused",
                  denied(unread_state), repr(unread_state)[:200])
        # ⛔ A read refused for a rate limit proceeds, in this guard's open direction,
        # and says it was refused -- never *nothing has run* or *no change open*.
        limit = "gh: API rate limit exceeded for user ID 1. (HTTP 403)"
        conflict_unread = change_is_conflicted(
            "an-owner/a-repository", ".", run=lambda _args, _root, _timeout: (1, limit))
        check("a conflict read refused for a rate limit is unread naming the limit",
              conflict_unread[0] is False and "rate limit" in str(conflict_unread[1]),
              repr(conflict_unread))
        conflict_failed = change_is_conflicted(
            "an-owner/a-repository", ".",
            run=lambda _args, _root, _timeout: (1, "gh: Server Error (HTTP 500)"))
        check("and one that failed for any other reason is unread too, never `(False, None)`",
              conflict_failed[0] is False and conflict_failed[1] is not None,
              repr(conflict_failed))
        throttled_reads: tuple[tuple[str, str, list[Value]], ...] = (
            ("the conflict read", "pr view", []),
            ("the runs listing", "run list", []),
            ("the jobs read", "run view", [_a_run()]),
        )
        for label, refused_read, runs_listed in throttled_reads:
            throttled_answer = message_of(already(
                "a-mirrored-command", runs=runs_listed, refused={refused_read: limit}))
            check(f"{label} refused for a rate limit: the answer says so, never *nothing has run*",
                  "rate limit" in throttled_answer and f"— {NOTHING_HAS_RUN}:"
                  not in throttled_answer and "no change" not in throttled_answer,
                  throttled_answer[:300])
        check("and the conflict read's refusal is named as that read's",
              "conflicts with its base" in message_of(already(
                  "a-mirrored-command", runs=[], refused={"pr view": limit})))
        check("and a conflicted change is named in that refusal, with `settle` as what reports it",
              "conflicted" in reason(already("a-mirrored-command", runs=[],
                                             mergeable="CONFLICTING",
                                             change=A_CHANGE_IT_REACHES)))

        # ⛔ The real reading of the change, over real repositories: every case above
        # hands the guard a stand-in, so without this one the branch, the base and
        # the paths it derives would pass the suite whether or not they were read.
        published = fresh("a-change-read")
        _origin, _seed, worktree = _a_published_base(published)
        _a_commit(Path(worktree), "a-committed-file.txt")
        Path(worktree, "base.txt").write_text("an edit\n", encoding="utf-8")
        Path(worktree, "an-untracked-file.txt").write_text("new\n", encoding="utf-8")
        change_read = _this_change(worktree)
        check("the change's branch and base are read off the tree and the claim carrier",
              (change_read[0], change_read[1], change_read[3]) == ("a-branch", "main", None),
              repr(change_read))
        check("and its paths are every path it differs from the base by, committed or not",
              change_read[2] == ["a-committed-file.txt", "an-untracked-file.txt", "base.txt"],
              repr(change_read))
        _in(worktree, "mv", "base.txt", "a-new-name.txt")
        renamed_read = _this_change(worktree)
        check("a renamed file is listed under the name it left and the one it took",
              renamed_read[2] == ["a-committed-file.txt", "a-new-name.txt",
                                  "an-untracked-file.txt", "base.txt"], repr(renamed_read))
        _in(worktree, "checkout", "--quiet", "--detach")
        check("a tree whose branch cannot be read is unestablished, never a change",
              _this_change(worktree)[3] is not None, repr(_this_change(worktree)))
        check("and a run that started no step still proceeds, the host having answered nothing",
              not denied(already("a-mirrored-command", change=A_CHANGE_IT_REACHES,
                                 runs=[_a_run(conclusion="startup_failure")])))

        # ⛔ The defect this arm exists against: a predicate matching the
        # raw string takes a build slot for a text search whose prose merely
        # carries the command.
        out.append("")
        out.append("A call whose prose merely carries that command is not that command:")
        for label, command in (
            ("a search for it", "a-searching-command 'a-mirrored-command' a-file"),
            ("a message naming it", "a-printing-command a-mirrored-command"),
            ("it as a flag's value", "a-command --with-argument a-mirrored-command"),
            ("a longer word beginning with it", "a-mirrored-command-that-is-another"),
        ):
            answered = already(command)
            check(f"{label}: no answer", answered == {}, repr(answered)[:160])
        for label, command in (
            ("after a separator", "a-command && a-mirrored-command"),
            ("after a leading assignment", "A_VARIABLE=a-value a-mirrored-command"),
            ("with flags of its own", "a-mirrored-command --with-a-flag"),
        ):
            check(f"{label}: still the command, and refused", denied(already(command)),
                  repr(already(command))[:160])

        # --- how often an answer that holds nothing is said ------------------
        #
        # ⛔ The measured defect: a tree carrying edits the host has not seen
        # answers every mirrored call the same way, and the sentence reached the
        # person on each one. Each session below is this block's own, so no
        # answer given elsewhere in the suite is what silences or speaks here.
        out.append("")
        out.append("An answer that holds the call to nothing is said once while it stands:")
        told = "a-session-told-once"
        unseen = _a_tree(dirty=True)
        moved_on = _a_tree(head="a-later-commit", dirty=True)
        pushed = _a_tree(head="a-later-commit")

        def notice(session: str | None = told, tree: TreeRead = unseen,
                   runs: list[Value] | None = None, project: Config | None = None,
                   command: str = "a-mirrored-command") -> Block:
            return already(command, project=project, runs=runs, tree=tree, session=session)

        opening = notice()
        check("the first call against an edited tree is told nothing has run",
              NOTHING_HAS_RUN in message_of(opening), repr(opening)[:160])
        check("and is told how often, citing where that is stated",
              HELD_NOTHING_CADENCE_CITATION in message_of(opening), message_of(opening)[-160:])
        check("the same call again, the tree and the commit unchanged, is told nothing",
              all(notice() == {} for _ in range(3)))
        check("and so is another mirrored form of it, the answer being the same one",
              notice(command="a-mirrored-command --with-a-flag") == {})
        check("a caller naming no session is told every time",
              all(NOTHING_HAS_RUN in message_of(notice(session=None)) for _ in range(2)))
        check("and another session is told its own first time",
              NOTHING_HAS_RUN in message_of(notice(session="a-session-told-later")))
        another_tree = _a_project(A_MIRRORED_RUN, root=str(fresh("another-tree")))
        check("a second tree of the same session is told its own first time",
              NOTHING_HAS_RUN in message_of(notice(project=another_tree)))
        check("which did not unsay the first tree's, still standing", notice() == {})

        out.append("")
        out.append("And it is said again where the answer changes:")
        check("the commit moving under the same edits is told again",
              NOTHING_HAS_RUN in message_of(notice(tree=moved_on)))
        clean = notice(tree=pushed, runs=[])
        check("the tree becoming clean, with no run for its commit, is a different answer and told",
              "no run of" in message_of(clean), repr(clean)[:200])
        check("and that one is not repeated either", notice(tree=pushed, runs=[]) == {})
        not_started = notice(tree=pushed, runs=[_a_run(conclusion="startup_failure")])
        check("the host's runs for the commit changing what is read is told",
              "startup_failure" in message_of(not_started), repr(not_started)[:200])
        unread_commit = notice(tree=_a_tree(unread="the commit could not be read"))
        check("a different reason is told",
              UNESTABLISHED in message_of(unread_commit), repr(unread_commit)[:200])
        check("and an answer that returns after another one is told again, not kept as said",
              NOTHING_HAS_RUN in message_of(notice(tree=moved_on)))

        out.append("")
        out.append("What is remembered is per mirrored command, and per arm that answered:")
        two_checks = _a_project([
            {"workflow": "A workflow", "mirrors": "a-mirrored-command",
             "triggers": "pull_request -> *"},
            {"workflow": "Another workflow", "mirrors": "another-mirrored-command",
             "triggers": "pull_request -> *"},
        ])
        in_turn = [
            message_of(notice(session="a-session-running-two", tree=pushed, runs=[],
                              project=two_checks, command=each))
            for each in ("a-mirrored-command", "another-mirrored-command") * 3
        ]
        check("two checks run in turn are each told their own answer the first time",
              "A workflow" in in_turn[0] and "Another workflow" in in_turn[1], repr(in_turn[:2]))
        check("and neither is told again for the other having been run between",
              in_turn[2:] == [""] * 4, repr(in_turn[2:])[:200])
        exempting = _a_project(A_MIRRORED_RUN, never_guard=["a-mirrored-command --with-a-flag"])
        mixed = [
            message_of(notice(session="a-session-running-an-exempt", project=exempting,
                              command=each))
            for each in ("a-mirrored-command --with-a-flag", "a-mirrored-command") * 2
        ]
        check("an exempt form and the guarded one are each told once, run in turn",
              "never_guard" in mixed[0] and NOTHING_HAS_RUN in mixed[1] and mixed[2:] == ["", ""],
              repr(mixed)[:240])
        check("and the commit moving is a change under an exempt form too, which reads no tree",
              "never_guard" in message_of(
                  notice(session="a-session-running-an-exempt", project=exempting,
                         tree=moved_on, command="a-mirrored-command --with-a-flag")))

        out.append("")
        out.append("A refusal is never one of the answers that goes quiet:")
        check("the same refused call is refused every time it is made, and says why",
              all(denied(a) and "A workflow" in reason(a)
                  for a in (already("a-mirrored-command", session="a-session-refused")
                            for _ in range(3))))
        check("and a refusal does not stand in for the notice that follows it",
              NOTHING_HAS_RUN in message_of(notice(session="a-session-refused")))
        check("nor is it silenced by the notice having been said",
              denied(already("a-mirrored-command", session=told)))

        # --- § 1's command roots, on this side of the facet -----------------
        #
        # ⛔ The defect the facet exists against, reproduced as a plant: two
        # package roots run a command of the same name, and only one of them has
        # a host run for this commit. Matched on the text alone, the call in the
        # root that has NOT run is refused on the strength of the other root's
        # run -- which is a verdict about code nobody checked.
        out.append("")
        out.append("One command name in two package roots is told apart by where the call ran:")
        rooted = _a_project(ONE_COMMAND_IN_TWO_ROOTS, command_roots=TWO_PACKAGE_ROOTS)
        at_run, at_pending = (
            str(Path(rooted.code_root, str(as_block(TWO_PACKAGE_ROOTS[name])["path"])))
            for name in ("a-root-that-has-run", "a-root-that-has-not")
        )
        answered = already("a-mirrored-command", project=rooted, cwd=at_run)
        check("the root whose workflow has a run for this commit is refused",
              denied(answered), repr(answered)[:200])
        check("and the refusal names that root, not the command alone",
              "a-root-that-has-run" in reason(answered), reason(answered)[:200])
        answered = already("a-mirrored-command", project=rooted, cwd=at_pending)
        check("while the same command in the other root is not refused",
              not denied(answered), repr(answered)[:200])
        check("and says nothing has run rather than nothing is mirrored",
              NOTHING_HAS_RUN in message_of(answered), message_of(answered)[:200])
        # ⚠️ And a call whose directory could not be read holds nothing, which is
        # this guard's open direction: a refusal taken on a guess about where a
        # call was made is the expensive mistake.
        answered = already("a-mirrored-command", project=rooted, cwd=None)
        check("a call whose directory is unknown is held to neither root",
              answered == {}, repr(answered)[:200])
        # ⛔ And a directory under the root counts, not only the root itself: a
        # command is run from a subdirectory of its package root as readily as
        # from its top.
        answered = already("a-mirrored-command", project=rooted,
                           cwd=str(Path(at_run, "a-subdirectory")))
        check("a call from below the root is still in that root",
              denied(answered), repr(answered)[:200])

        out.append("")
        out.append("A root reached through a form is matched on the command as it runs:")
        formed = _a_project(A_FORM_MIRRORED_RUN,
                            command_roots=A_ROOT_REACHED_THROUGH_A_FORM)
        answered = already("a-wrapper a-mirrored-command", project=formed)
        check("the resolved form in command position is refused", denied(answered),
              repr(answered)[:200])
        check("and the refusal names the command that would run, not the one written",
              "a-wrapper a-mirrored-command" in reason(answered),
              reason(answered)[:200])
        # ⛔ The complement, and the one that would be a false refusal: the
        # written form is not what this project runs anywhere, so a call of it is
        # not the mirrored command.
        answered = already("a-mirrored-command", project=formed)
        check("while the written form alone is not the command the host ran",
              answered == {}, repr(answered)[:200])
        # ⚠️ The green side of the whole facet, stated rather than assumed: every
        # arm above this section runs against a project declaring no command
        # root, and answers as it did before the key existed.
        check("a project declaring no command roots is refused as it always was",
              denied(already("a-mirrored-command")),
              repr(already("a-mirrored-command"))[:200])

        # ⛔ The exit-status measurement. The client exits non-zero while runs are
        # pending *and* when one has failed, so both readings are planted: a
        # pending run is not green, and a failed one is not absent.
        out.append("")
        out.append("A pending run does not read as green, and a failed one does not read as absent:")
        for label, run_state in (
            ("a run still in progress", _a_run(status="in_progress", conclusion=None)),
            ("a run that concluded red", _a_run(conclusion="failure")),
            ("a run still queued", _a_run(status="queued", conclusion=None)),
        ):
            answered = already("a-mirrored-command", runs=[run_state])
            check(f"{label}: refused, the run existing for this commit", denied(answered),
                  repr(answered)[:160])
        check("and the host answering nothing at all proceeds rather than refusing",
              not denied(already("a-mirrored-command", host_code=1)))
        check("naming it as unestablished rather than as no run",
              UNESTABLISHED in message_of(already("a-mirrored-command", host_code=1)),
              message_of(already("a-mirrored-command", host_code=1))[:160])

        out.append("")
        out.append("Each state where the host's run does not answer about this code proceeds:")
        proceeding: tuple[tuple[str, _AlreadyArgs, str], ...] = (
            ("the tree carries uncommitted work",
             {"tree": _a_tree(dirty=True)}, NOTHING_HAS_RUN),
            # ⚠️ The head having moved is this same answer and reaches it by the
            # same route: the runs are asked for by commit, so a commit the host
            # has no run of comes back empty however many runs the branch has.
            ("the commit in the tree is one the host has no run of",
             {"tree": _a_tree(head="a-commit-the-host-has-not-seen"), "runs": []},
             NOTHING_HAS_RUN),
            # ⛔ The path-filtered case, which is why *some live check* says
            # nothing about the command in hand: the host ran something for this
            # commit, and it was not the run that mirrors this command.
            ("a run exists for this commit and the mirroring workflow is not it",
             {"runs": [_a_run(workflow="Another workflow")]}, NOTHING_HAS_RUN),
            # ⛔ § 2's environment failure, which is a fact about where the run
            # was made rather than about the change — and therefore a run that
            # answered nothing, not a fact this arm could not establish.
            ("the host never started the run",
             {"runs": [_a_run(conclusion="startup_failure")]}, NOTHING_HAS_RUN),
            ("the run is awaiting an action",
             {"runs": [_a_run(conclusion="action_required")]}, NOTHING_HAS_RUN),
            ("the commit in the tree could not be read",
             {"tree": _a_tree(unread="a reason")}, UNESTABLISHED),
        )
        for label, kwargs, expected in proceeding:
            answered = already("a-mirrored-command", **kwargs)
            check(f"{label}: the call proceeds", not denied(answered), repr(answered)[:160])
            check(f"{label}: and the answer is `{expected}`", expected in message_of(answered),
                  message_of(answered)[:200])

        # ⛔ § 2's third precondition, reproduced in review as a defect: with the
        # jobs read only where the facet names one, every one of these refused
        # the local check on the strength of a run that had executed nothing —
        # and a run cancelled in the queue is routine on an account whose runners
        # take one job at a time, so this was firing rather than theoretical.
        out.append("")
        out.append("A run that concluded without executing a step is no answer about the command:")
        no_step: list[Value] = [{"name": "a-job", "status": "completed", "steps": []}]
        for label, conclusion, run_status, jobs in (
            ("cancelled in the queue", "cancelled", "completed", no_step),
            ("skipped entirely", "skipped", "completed", no_step),
            ("concluded neutral having run nothing", "neutral", "completed", no_step),
            ("with no job listed at all", "cancelled", "completed", []),
        ):
            answered = already("a-mirrored-command",
                               runs=[_a_run(status=run_status, conclusion=conclusion)], jobs=jobs)
            check(f"a run {label}: the call proceeds", not denied(answered),
                  repr(answered)[:160])
            check(f"a run {label}: and the answer is `{NOTHING_HAS_RUN}`",
                  NOTHING_HAS_RUN in message_of(answered), message_of(answered)[:200])
        # ⛔ And the other side of the same condition, which is what keeps the
        # check from being met by standing every refusal down: a run the host is
        # still working on has executed no step either, and is the duplicate this
        # guard exists for rather than an absence.
        for label, run_status in (("queued", "queued"), ("in progress", "in_progress")):
            check(f"a run still {label} is refused, the time being spent now",
                  denied(already("a-mirrored-command",
                                 runs=[_a_run(status=run_status, conclusion=None)],
                                 jobs=no_step)))
        cut: Block = {"name": "a-step", "conclusion": "cancelled"}
        failed: Block = {"name": "an-earlier-step", "conclusion": "failure"}
        for label, conclusion, steps, held_off in (
            ("a run cancelled after it had started", "cancelled", [cut], False),
            ("a run cancelled after a step of it had failed", "cancelled", [failed, cut], True),
            ("a run that failed", "failure", [failed], True),
        ):
            its_job: list[Value] = [{"name": "a-job", "status": "completed",
                                     "conclusion": conclusion, "steps": [*steps]}]
            answered = already("a-mirrored-command", runs=[_a_run(conclusion=conclusion)],
                               jobs=its_job)
            check(f"{label}: the call {'is refused' if held_off else 'proceeds'}",
                  denied(answered) is held_off
                  and (held_off or NOTHING_HAS_RUN in message_of(answered)), repr(answered)[:300])

        # ⛔ § 2's ranking across a command two entries mirror, reproduced in
        # review as the mirror image of what the facet states: with one record
        # read, a command mirrored twice reported *nothing has run* and named a
        # workflow that was not the one the host had run.
        out.append("")
        out.append("A command two entries mirror is answered on whichever of them the host ran:")
        twice = _a_project([
            {"workflow": "A workflow", "mirrors": "a-mirrored-command",
             "triggers": "pull_request -> *"},
            {"workflow": "Another workflow", "mirrors": "a-mirrored-command",
             "triggers": "pull_request -> *"},
        ])
        check("the facet states two records for the one command",
              len(twice.mirrors()) == 2, f"{len(twice.mirrors())} record(s)")
        for label, workflow in (
            ("the entry written first", "A workflow"),
            ("the entry written second", "Another workflow"),
        ):
            answered = already("a-mirrored-command", project=twice,
                               runs=[_a_run(workflow=workflow)])
            check(f"a run of {label} refuses the call", denied(answered),
                  repr(answered)[:160])
            check(f"and the refusal names {label} rather than a sibling",
                  workflow in reason(answered), reason(answered)[:160])
        check("and neither having run leaves the call proceeding",
              not denied(already("a-mirrored-command", project=twice,
                                 runs=[_a_run(workflow="A third workflow")])))

        # ⛔ The fourth value, and the reason it is not folded into the first: an
        # empty run list on a conflicted change has the opposite remedy, and a
        # reader told *nothing has run* is sent to run a suite that cannot land.
        out.append("")
        out.append("A conflicted change is told apart from one nothing has run for:")
        conflicted = already("a-mirrored-command", runs=[], mergeable="CONFLICTING")
        check("the call proceeds", not denied(conflicted))
        check("and the answer is the conflict rather than the absence",
              NOTHING_CAN_RUN in message_of(conflicted) and NOTHING_HAS_RUN not in message_of(conflicted),
              message_of(conflicted)[:200])
        check("and it names the remedy as resolving it rather than running anything",
              "conflicted" in message_of(conflicted), message_of(conflicted)[:200])
        check("while the same empty list with no conflict is the other answer",
              NOTHING_HAS_RUN in message_of(already("a-mirrored-command", runs=[], mergeable="MERGEABLE")))
        dirty = already("a-mirrored-command", runs=[], mergeable="UNKNOWN", merge_status="DIRTY")
        check("a conflict the state word names is the conflict too",
              NOTHING_CAN_RUN in message_of(dirty), message_of(dirty)[:200])
        pending = already("a-mirrored-command", runs=[], mergeable="UNKNOWN", merge_status="UNKNOWN")
        check("and a merge state the host has not computed is unestablished, not nothing-has-run",
              "has not computed" in message_of(pending) and NOTHING_CAN_RUN not in message_of(pending),
              message_of(pending)[:200])

        # ⛔ The keying rule, held on the one shape that can disagree with it: a
        # workflow whose job mirrors the command, where a job-keyed reading
        # refused a build on the strength of a check that validated a title.
        out.append("")
        out.append("Where the facet names a job, the job is what the run is read on:")
        jobbed = _a_project(A_MIRRORED_JOB)
        check("a run whose job executed steps is refused",
              denied(already("a-mirrored-command", project=jobbed,
                             jobs=[{"name": "a-job", "steps": [{"name": "a-step"}]}])))
        check("a run that executed no job of that name proceeds",
              not denied(already("a-mirrored-command", project=jobbed,
                                 jobs=[{"name": "another-job", "steps": [{"name": "a-step"}]}])))
        check("and a job that executed no step proceeds, which is not its conclusion",
              not denied(already("a-mirrored-command", project=jobbed,
                                 jobs=[{"name": "a-job", "steps": []}])))
        # ⛔ The in-flight arm read one level down, and the only plant that
        # reaches it: a workflow still going is answered for at the workflow
        # level before any job is read, so without a job of its own in flight
        # that arm could be deleted with the suite staying green — measured by
        # deleting it and watching nothing redden.
        check("a job the host is still running is refused, no step having executed yet",
              denied(already("a-mirrored-command", project=jobbed,
                             runs=[_a_run(status="in_progress", conclusion=None)],
                             jobs=[{"name": "a-job", "status": "in_progress",
                                    "steps": []}])))

        out.append("")
        out.append("A check that is a step of a shared job is read on that step:")
        one_job = _a_project([{
            "workflow": "A workflow", "triggers": "pull_request -> *", "jobs": [
                {"job": "a-job", "step": "One check", "mirrors": "a-mirrored-command"},
                {"job": "a-job", "step": "Another check", "mirrors": "a-second-command"}]}])

        def in_a_group(ended: str | None, red: bool = False, status: str = "completed",
                       named: str = "One check", times: int = 1) -> str:
            its_step: Block = {"name": named, "status": "completed", "conclusion": ended}
            steps: list[Value] = [
                {"name": "A setup step", "status": "completed", "conclusion": "success"},
                *([its_step] * times),
                {"name": "Another check", "status": "completed",
                 "conclusion": "failure" if red else "success"}]
            answer = already(
                "a-mirrored-command", project=one_job,
                runs=[_a_run(status=status, conclusion=("failure" if red else "success")
                             if status == "completed" else None)],
                jobs=[{"name": "A job shown otherwise", "status": status, "steps": steps}])
            said = reason(answer) if denied(answer) else message_of(answer)
            return f"{'refused' if denied(answer) else 'let go'}: {said}"

        beside_a_red = in_a_group("success", red=True)
        check("the refusal names the check and gives its own result, the group being red",
              beside_a_red.startswith("refused") and "`One check`" in beside_a_red
              and "reports success" in beside_a_red, beside_a_red[:300])
        its_own = in_a_group("failure", red=True)
        check("and a check that failed is refused with that result",
              its_own.startswith("refused") and "reports failure" in its_own, its_own[:300])
        for unended in ("skipped", "cancelled"):
            unrun = in_a_group(unended)
            check(f"a check that was {unended} in a green group lets the local run go on",
                  unrun.startswith("let go") and unended in unrun, unrun[:300])
            while_going = in_a_group(unended, status="in_progress")
            check(f"and so does one already {unended} while the run goes on",
                  while_going.startswith("let go") and unended in while_going,
                  while_going[:300])
        doubled = in_a_group("success", times=2)
        check("a check two steps carry the name of is not established",
              doubled.startswith("let go") and "2 steps" in doubled, doubled[:300])
        absent = in_a_group("success", named="A renamed check")
        check("and so does one the run has no step for", absent.startswith("let go"), absent[:300])
        going = in_a_group(None, status="in_progress")
        check("a check the host is still to run is refused",
              going.startswith("refused") and "in progress" in going, going[:300])

        full = already("a-mirrored-command",
                       runs=[_a_run(workflow=f"Run {number}") for number in range(100)])
        check("a full listing without the workflow is not established, and is not *no run*",
              not denied(full) and "is not known" in message_of(full), message_of(full)[:300])

        with tempfile.TemporaryDirectory() as shown_in:
            os.makedirs(os.path.join(shown_in, ".github", "workflows"))
            with open(os.path.join(shown_in, ".github", "workflows", "a.yml"), "w",
                      encoding="utf-8") as handle:
                handle.write("name: A workflow\non:\n  pull_request:\njobs:\n  a-job:\n"
                             "    name: A job shown otherwise\n    runs-on: a-runner\n")
            import check_host_checks  # noqa: PLC0415

            check("a job is looked up under the name its file shows it by",
                  check_host_checks.shown_job_name(shown_in, "github", "A workflow", "a-job")
                  == "A job shown otherwise"
                  and check_host_checks.shown_job_name(shown_in, "github", "Another", "a-job")
                  == "a-job")
        how_it_stands = enforce._how_the_run_stands(
            _a_run(), {"job": "a-job", "mirrored_by": "a job"}, "o/r", "/",
            run=_a_host_making(jobs=[{"name": "A job shown otherwise", "status": "completed",
                                      "steps": [{"name": "a-step"}]}]),
            shown="A job shown otherwise")
        check("and its run is found under that name", how_it_stands == (None, None),
              repr(how_it_stands))

        launching = _a_project(A_MIRRORED_RUN)
        launching.data["command_position"] = {"launchers": [
            {"command": "a-shell", "string_flags": ["-c"], "operands": "command"}]}
        check("a mirrored command inside a listed launcher is refused",
              denied(already("a-shell -c 'a-mirrored-command'", project=launching)))
        check("and one it only prints is not", not denied(already(
            "a-shell -c 'a-printing-command a-mirrored-command'", project=launching)))
        check("and an unlisted launcher's text is not read",
              not denied(already("a-shell -c 'a-mirrored-command'")))

        # ⛔ § 18's compound mirror, reproduced at `af2edba` as matching nothing --
        # its own call included, the call being cut at its separators and the
        # mirror not.
        out.append("")
        out.append("A compound mirror is matched as the commands it runs, in order:")
        compound = _a_project([{"workflow": "A workflow",
                                "mirrors": "a-first-command && a-second-command",
                                "triggers": "pull_request -> *"}])
        check("the same compound call is refused",
              denied(already("a-first-command && a-second-command", project=compound)))
        check("and the same commands behind another separator are the same compound",
              denied(already("a-first-command; a-second-command", project=compound)))
        check("and a flag on the last of them is still its flagged form",
              denied(already("a-first-command && a-second-command --a-flag", project=compound)))
        check("while a flag on one before the last is a different chain",
              not denied(already("a-first-command --a-flag && a-second-command",
                                 project=compound)))
        check("one of its commands alone is not the compound",
              not denied(already("a-second-command", project=compound)))
        check("nor are its commands with another between them",
              not denied(already("a-first-command && a-third-command && a-second-command",
                                 project=compound)))
        check("and a call that only carries its text is not matched",
              not denied(already("a-printing-command 'a-first-command && a-second-command'",
                                 project=compound)))

        # ⛔ § 2's `parts`: a call running one task of a mirrored multi-task
        # command matched nothing at `af2edba`, the test being a prefix.
        out.append("")
        out.append("A part a mirrored command states is answered for by the same run:")
        parted = _a_project([{"workflow": "A workflow", "mirrors": "a-task-runner every-task",
                              "parts": ["a-task-runner one-task", "a-task-runner another-task"],
                              "triggers": "pull_request -> *"}])
        check("a stated part is refused",
              denied(already("a-task-runner one-task", project=parted)))
        check("and the refusal names the workflow whose run answers for it",
              "A workflow" in reason(already("a-task-runner one-task", project=parted)))
        check("and names the part that would run, as a part of the command",
              "`a-task-runner one-task`, a part of `a-task-runner every-task`" in reason(
                  already("a-task-runner one-task", project=parted)),
              reason(already("a-task-runner one-task", project=parted))[:300])
        check("a part the list does not state is not guarded",
              not denied(already("a-task-runner a-third-task", project=parted)))
        check("and a call that only carries a part's text is not matched",
              not denied(already("a-printing-command 'a-task-runner one-task'", project=parted)))
        check("while the command itself is still refused",
              denied(already("a-task-runner every-task", project=parted)))
        unparted = _a_project([{"workflow": "A workflow", "mirrors": "a-task-runner every-task",
                                "triggers": "pull_request -> *"}])
        check("and a project stating no parts guards no part, as before",
              not denied(already("a-task-runner one-task", project=unparted)))
        jobbed_parts = _a_project([{
            "workflow": "A workflow", "triggers": "pull_request -> *",
            "jobs": [{"job": "a-job", "mirrors": "a-task-runner every-task",
                      "parts": ["a-task-runner one-task"]}],
        }])
        check("a job's own part is refused on that job's run",
              denied(already("a-task-runner one-task", project=jobbed_parts,
                             jobs=[{"name": "a-job", "steps": [{"name": "a-step"}]}])))
        formed_parts = _a_project([{**as_block(A_FORM_MIRRORED_RUN[0]),
                                    "mirrors": "a-task-runner every-task",
                                    "parts": ["a-task-runner one-task"]}],
                                  command_roots=A_ROOT_REACHED_THROUGH_A_FORM)
        check("a part in a root reached through a form is matched as that root runs it",
              denied(already("a-wrapper a-task-runner one-task", project=formed_parts)))
        check("and not in the form the project wrote it, which is not what runs",
              not denied(already("a-task-runner one-task", project=formed_parts)))
        check("and proceeds where that job executed nothing",
              not denied(already("a-task-runner one-task", project=jobbed_parts,
                                 jobs=[{"name": "another-job",
                                        "steps": [{"name": "a-step"}]}])))

        out.append("")
        out.append("The commands § 31 names for the session's own machine, and nothing beside them:")
        suite_and_lint: list[Value] = [
            {"workflow": "A suite", "mirrors": "a-suite-runner --all",
             "parts": ["a-suite-runner one-part"], "triggers": "pull_request -> *"},
            {"workflow": "Another suite", "mirrors": "another-suite-runner",
             "triggers": "pull_request -> *"},
            {"workflow": "A lint", "mirrors": "a-lint-command", "triggers": "pull_request -> *"},
            {"workflow": "A bare runner", "mirrors": "a-suite-runner",
             "triggers": "pull_request -> *"},
        ]

        def tiered(affected: str | None, whole: bool | None = None,
                   affected_root: str | None = None, roots: Value = None) -> Config:
            unit: Block = {"tier": "unit", "needs": [], "started": "automatic",
                           "selects": "a criterion the cases are chosen by",
                           "workflow": "A suite"}
            if affected is not None:
                stated_command: Block = {"command": affected}
                if affected_root is not None:
                    stated_command["command_root"] = affected_root
                unit["affected"] = stated_command
            tiers: Block = {"carrier": "list", "tiers": [unit, {
                "tier": "integration", "needs": ["dependency"], "stood_up_by": "run",
                "started": "automatic", "selects": "a criterion the cases are chosen by",
                "workflow": "Another suite"}]}
            if whole is not None:
                tiers["full_suite_locally"] = whole
            return _a_project(suite_and_lint, test_tiers=tiers, command_roots=roots)

        reaching = "a-suite-runner --affected"
        with_affected, set_whole = tiered(reaching), tiered(reaching, True)
        none_stated = tiered(None)
        reading_a_file = 'a-suite-runner $(cat "$MJOLNIR_CHANGED_FILES")'
        told_by_a_file = tiered(reading_a_file)

        def before_a_push(call: str, project: Config, cwd: str | None = None) -> Block:
            return already(call, project=project, tree=_a_tree(dirty=True), cwd=cwd,
                           change=A_CHANGE_IT_REACHES)

        for label, call, project in (
            ("the affected-tests command", reaching, with_affected),
            ("it with its output redirected", f"{reaching} > a-file 2>&1", with_affected),
            ("it told a variable", f"MJOLNIR_BASE=a-base {reaching}", with_affected),
            ("the whole suite, no affected command stated", "a-suite-runner --all", none_stated),
            ("a stated part of that suite", "a-suite-runner one-part", none_stated),
            ("the whole suite, the setting on", "a-suite-runner --all", set_whole),
            ("the affected command, the setting on", reaching, set_whole),
            ("an affected command stated with a substitution", reading_a_file, told_by_a_file),
            ("it with its output redirected, the substitution kept", f"{reading_a_file} > a-file",
             told_by_a_file),
        ):
            for state, let_through in (("before a push", before_a_push(call, project)),
                                  ("over a run the host made", already(
                                      call, project=project,
                                      runs=[_a_run(workflow="A suite"),
                                            _a_run(workflow="A bare runner")]))):
                check(f"{label}, {state}: proceeds, naming the carrier that records it",
                      not denied(let_through) and LOCAL_TESTS_CARRIER in message_of(let_through),
                      repr(let_through)[:250])
        for label, call, project in (
            ("the whole suite, the setting off", "a-suite-runner --all", with_affected),
            ("a part of it, the setting off", "a-suite-runner one-part", with_affected),
            ("the affected command with an argument added", f"{reaching} --all", with_affected),
            ("the affected command with an argument a substitution prints",
             f"{reaching} $(echo --all)", with_affected),
            ("a command stated with a substitution, printing something else",
             "a-suite-runner $(echo --all)", told_by_a_file),
            ("the affected command with a lint in a substitution",
             f"{reaching} && echo $(a-lint-command)", with_affected),
            ("a command stated with a substitution, joined to a lint",
             f"{reading_a_file} && a-lint-command", told_by_a_file),
            ("the affected command joined to a lint", f"{reaching} && a-lint-command",
             with_affected),
            ("a lint joined to the affected command", f"a-lint-command; {reaching}",
             with_affected),
            ("the affected command joined to the whole suite",
             f"{reaching} && a-suite-runner --all", with_affected),
            ("the integration suite, stating no affected command", "another-suite-runner",
             set_whole),
            ("a lint, an affected command stated", "a-lint-command", with_affected),
            ("a lint, none stated", "a-lint-command", none_stated),
            ("a lint, the setting on", "a-lint-command", set_whole),
        ):
            check(f"{label}: refused", denied(before_a_push(call, project)),
                  repr(before_a_push(call, project))[:250])
        refused_whole = reason(before_a_push("a-suite-runner --all", with_affected))
        check("and a refused suite names the command a session does run, and the setting",
              f"`{reaching}`" in refused_whole and "full_suite_locally" in refused_whole,
              refused_whole[:600])
        check("while a refused lint names neither",
              "full_suite_locally" not in reason(before_a_push("a-lint-command", with_affected)))
        rooted = tiered(reaching, affected_root="a-root-that-has-run", roots=TWO_PACKAGE_ROOTS)
        check("an affected command is let through in the package root it names",
              not denied(before_a_push(reaching, rooted, cwd=str(Path("a-package-root").resolve()))))
        check("and refused in another one",
              denied(before_a_push(reaching, rooted,
                                   cwd=str(Path("another-package-root").resolve()))))

        carrier_call = f"python3 a-root/{LOCAL_TESTS_CARRIER} --skills-root . run"
        check("the carrier's run launches what § 31 names",
              _launched_locally(with_affected, carrier_call, ".") == [reaching],
              repr(_launched_locally(with_affected, carrier_call, ".")))
        for label, call in (
            ("its plan", f"python3 a-root/{LOCAL_TESTS_CARRIER} plan"),
            ("its record read", f"python3 a-root/{LOCAL_TESTS_CARRIER} read"),
            ("another script's run", "python3 a-root/another.py run"),
            ("a call only naming it", f"a-printing-command {LOCAL_TESTS_CARRIER} run"),
        ):
            check(f"{label} launches nothing", _launched_locally(with_affected, call, ".") == [])
        two_roots = _two_code_roots_with_suites(fresh("local-tests-roots"))
        for label, call, stands, started_there in (
            ("the root the carrier is told, wherever the session stands",
             f"{carrier_call} --root {two_roots.views['second'].code_root}",
             two_roots.views["first"].code_root, ["a-runner second"]),
            ("the root the session stands in, where it is told none", carrier_call,
             two_roots.views["first"].code_root, ["a-runner first"]),
            ("every root, where the one it is told has no answer", f"{carrier_call} --root $TREE",
             "/", ["a-runner first", "a-runner second"]),
        ):
            launches = _launched_locally(two_roots, call, stands)
            check(f"{label}: its suites are what is launched", launches == started_there, repr(launches))
        scenarios_call = f"python3 a-root/{SCENARIOS_CARRIER} --skills-root . run --item 7"

        def driven(starts_copy: bool) -> Config:
            import config as reader  # noqa: PLC0415

            copied: object = json.loads(json.dumps(with_affected.data))
            data = planted_configs._with_try_it(target_over={"command": "a-copy-starter"})(
                as_block(as_value(copied)))
            as_list(as_block(data["test_tiers"])["tiers"]).append({
                "tier": "end_to_end", "needs": ["deploy"], "started": "automatic",
                "selects": "a criterion the cases are chosen by", STARTS_COPY: starts_copy,
                "named": {"cases": "e2e/*.py", "command": "a-scenario-runner"}})
            return reader.load_text(json.dumps(data), ".", check_paths=False)

        check("the scenarios' run launches the suite's command and what starts the copy",
              _launched_locally(driven(False), scenarios_call, ".")
              == ["a-scenario-runner", "a-copy-starter"],
              repr(_launched_locally(driven(False), scenarios_call, ".")))
        check("and the suite's command alone where it starts its own copy",
              _launched_locally(driven(True), scenarios_call, ".") == ["a-scenario-runner"])
        check("its plan and its record read launch nothing",
              not _launched_locally(driven(False), scenarios_call.replace(" run ", " plan "), ".")
              and not _launched_locally(driven(False), scenarios_call.replace(" run ", " read "),
                                        "."))
        check("and a project with no end-to-end suite launches nothing by it",
              _launched_locally(with_affected, scenarios_call, ".") == [])
        releasing = f"python3 a-root/{RELEASE_RUNS_CARRIER} --skills-root . run --version 1.0.0"

        def cut_from(starts_copy: bool) -> Config:
            import config as reader  # noqa: PLC0415

            copied: object = json.loads(json.dumps(driven(starts_copy).data))
            data = as_block(as_value(copied))
            tiers = as_block(data["test_tiers"])
            tiers["at_release"] = {"full_suite": [
                {"tier": tier} for tier in sorted(
                    {as_text(one["tier"]) for one in as_blocks(tiers["tiers"])})]}
            return reader.load_text(json.dumps(data), ".", check_paths=False)

        begun = _launched_locally(cut_from(False), releasing, ".")
        check("a release's run launches its suites' commands and what starts the copy",
              "a-scenario-runner" in begun and "a-copy-starter" in begun, repr(begun))
        check("and no copy where the suite starts its own",
              "a-copy-starter" not in _launched_locally(cut_from(True), releasing, "."))
        check("its record read launches nothing",
              not _launched_locally(cut_from(False), releasing.replace(" run ", " read "), "."))
        claimed_store = fresh("local-tests-places")
        held_by_suite = _a_config([_a_resource(cap=1, claimed_by="a-suite-runner")])
        taken_place = capacity_guard(held_by_suite, carrier_call, "a-session", ".", False,
                                     now=1000.0, store=claimed_store, carried=[reaching])
        check("a resource the affected command claims is taken by the carrier's call",
              taken_place == {} and len(live_leases(claimed_store, 1000.0)) == 1, repr(taken_place)[:200])
        check("and refused at its cap to another session's",
              denied(capacity_guard(held_by_suite, carrier_call, "another-session", ".", False,
                                    now=1000.0, store=claimed_store, carried=[reaching])))
        release(claimed_store, "a-session", "call", carrier_call, 1001.0)
        check("and given back when that call ends",
              not live_leases(claimed_store, 1001.0), repr(live_leases(claimed_store, 1001.0)))

        # ⛔ § 18's `unguarded_when_set`: a run against a project's own database
        # is not the host's verdict, and the variable the call sets is what says
        # so -- named, its value never stated.
        out.append("")
        out.append("A call setting a variable the project names is not held to the host's runs:")
        setting = _a_project(A_MIRRORED_RUN, unguarded_when_set=["A_DATABASE"])
        for label, call in (
            ("assigned before the command", "A_DATABASE=a-value a-mirrored-command"),
            ("exported earlier in the same call",
             "export A_DATABASE=a-value && a-mirrored-command"),
        ):
            check(f"a call setting it {label} proceeds",
                  not denied(already(call, project=setting)))
        set_once = already("A_DATABASE=a-secret-value a-mirrored-command", project=setting)
        check("and the answer names the variable and never its value",
              "A_DATABASE" in message_of(set_once) and "a-secret-value" not in message_of(set_once),
              message_of(set_once)[:200])
        for label, call in (
            ("before another command", "A_DATABASE=a-value another-command && a-mirrored-command"),
            ("standing alone, handed to no command", "A_DATABASE=a-value; a-mirrored-command"),
            ("exported after the command", "a-mirrored-command && export A_DATABASE=a-value"),
        ):
            check(f"an assignment {label} does not reach it, and is refused",
                  denied(already(call, project=setting)))
        check("an argument spelled like an assignment sets nothing, and is refused",
              denied(already("a-mirrored-command A_DATABASE=a-value", project=setting)))
        check("a variable the project does not name is refused",
              denied(already("ANOTHER_VARIABLE=a-value a-mirrored-command", project=setting)))
        check("and a project naming none refuses the same call, as before",
              denied(already("A_DATABASE=a-value a-mirrored-command")))

        # --- the two ways a refusal stands down -----------------------------
        out.append("")
        out.append("The two ways a refusal stands down, and the way that is not one:")
        exempted = _a_project(A_MIRRORED_RUN, never_guard=["a-mirrored-command --with-a-flag"])
        check("a `never_guard` command is not refused",
              not denied(already("a-mirrored-command --with-a-flag", project=exempted)))
        check("and the answer names the list it was exempted by",
              "never_guard" in message_of(already("a-mirrored-command --with-a-flag",
                                            project=exempted)))
        check("while the shorter form it is a variant of is still refused",
              denied(already("a-mirrored-command", project=exempted)))
        escaped = _a_project(A_MIRRORED_RUN, escape="A_VARIABLE")
        # ⛔ Every reason § 18 admits, each held here, and every reason it does not:
        # the escape honoured whatever it said was set to "the tree changed since
        # the host's run" on every call (issue 654), which is the state it refuses in.
        either_run: tuple[tuple[str, _AlreadyArgs], ...] = (
            ("over a run the host made", {}),
            ("over a run the host is still to make",
             {"tree": _a_tree(dirty=True), "change": A_CHANGE_IT_REACHES}),
        )
        for kind in ESCAPE_KINDS:
            given = f"{kind}: a reason given for it"
            for label, kwargs in either_run:
                stood = already("a-mirrored-command", project=escaped,
                                environment={"A_VARIABLE": given}, **kwargs)
                check(f"the escape set to `{kind}: …` stands the refusal down {label}",
                      not denied(stood), repr(stood)[:200])
                check(f"and the answer carries the reason given, {label}",
                      "a reason given for it" in message_of(stood), message_of(stood)[:200])
        for label, value in (
            ("set to nothing", "   "),
            ("set to a kind with no reason after it", "probe:   "),
            ("set to the tree having changed", "the tree changed since the host's run"),
            ("set to the commit being unpushed", "unpushed: the commit is not on the host"),
            ("set to a kind § 18 does not name", "changed: the tree changed"),
            ("set to the person having asked, which a person runs themselves",
             "asked: the person asked for it"),
        ):
            for state, kwargs in either_run:
                refused = already("a-mirrored-command", project=escaped,
                                  environment={"A_VARIABLE": value}, **kwargs)
                check(f"the escape {label} is not an escape, {state}", denied(refused),
                      repr(refused)[:200])
                check(f"and the refusal names the reasons that are, {state}",
                      all(f"{kind}: " in reason(refused) for kind in ESCAPE_KINDS),
                      reason(refused)[-300:])
        unadmitted = reason(already("a-mirrored-command", project=escaped,
                                    environment={"A_VARIABLE": "the tree changed"}))
        check("and names the value it was set to as one that stood nothing down",
              "the tree changed" in unadmitted and "stood nothing down" in unadmitted,
              unadmitted[-300:])
        # ⛔ The escape written in the call itself, which is the form the refusal
        # names: a hook runs in the harness's environment, so an assignment the
        # call writes never reaches it as a variable (#784). Asserted with the
        # environment empty, so only the call's own text can stand it down.
        for label, call in (
            ("set before the mirrored command in its own segment",
             "A_VARIABLE='probe: a reason given for it' a-mirrored-command"),
            ("exported earlier in the same call",
             "export A_VARIABLE='probe: a reason given for it'; a-mirrored-command"),
        ):
            stood = already(call, project=escaped, environment={})
            check(f"the escape {label} stands the refusal down", not denied(stood),
                  repr(stood)[:200])
        # ⛔ What the call sets answers before the environment, and the value
        # is the one the shell hands the command: the last export, replaced by
        # the command's own assignment.
        for label, call, environment in (
            ("set inline to nothing beside an admitted value in the environment",
             "A_VARIABLE= a-mirrored-command", {"A_VARIABLE": "probe: a reason"}),
            ("set inline to an unadmitted reason beside an admitted one in the environment",
             "A_VARIABLE='the tree changed' a-mirrored-command",
             {"A_VARIABLE": "probe: a reason"}),
            ("exported, then set to nothing on the command",
             "export A_VARIABLE='probe: a reason'; A_VARIABLE= a-mirrored-command", {}),
            ("exported twice, the last time to nothing",
             "export A_VARIABLE='probe: a reason'; export A_VARIABLE=; a-mirrored-command", {}),
        ):
            check(f"the escape {label} stands nothing down",
                  denied(already(call, project=escaped, environment=environment)))
        stood = already("A_VARIABLE='probe: a reason given for it' a-mirrored-command",
                        project=escaped, environment={"A_VARIABLE": "the tree changed"})
        check("the escape set inline stands down over an unadmitted value in the environment",
              not denied(stood), repr(stood)[:200])
        for label, call in (
            ("written after the command, as an argument",
             "a-mirrored-command A_VARIABLE='probe: a reason given for it'"),
            ("set inline to a reason § 18 does not admit",
             "A_VARIABLE='the tree changed' a-mirrored-command"),
        ):
            check(f"the escape {label} stands nothing down",
                  denied(already(call, project=escaped, environment={})))

        out.append("")
        out.append("A project's own probe answers the operational condition, and only that one:")
        probed = _a_project(A_MIRRORED_RUN, operational_when="a-command-that-probes")
        check("a probe printing the stated word leaves the refusal standing",
              denied(already("a-mirrored-command", project=probed,
                             probe=_a_probe(prints=f"{OPERATIONAL}\n"))))
        for label, probe in (
            ("a probe printing anything else", _a_probe(prints="a-state-of-some-kind\n")),
            ("a probe that exits non-zero", _a_probe(code=1)),
            ("a probe that prints nothing", _a_probe(prints="")),
        ):
            answered = already("a-mirrored-command", project=probed, probe=probe)
            check(f"{label}: the call proceeds", not denied(answered), repr(answered)[:160])
            check(f"{label}: and the answer names the probe rather than the host",
                  "operational_when" in message_of(answered), message_of(answered)[:200])

        # ⛔ The project with nothing mirrored, which is a configuration rather
        # than a misconfiguration: there is no command to match, so no call here
        # is ever answered.
        out.append("")
        out.append("A project whose host runs no check is guarded by nothing:")
        empty = _a_project([])
        for command in ("a-mirrored-command", "a-command-of-any-kind --with-a-flag"):
            check(f"no answer for: {command}", already(command, project=empty) == {},
                  repr(already(command, project=empty))[:140])

        # ⛔ The ordering, asserted on this arm as it is on the merge guard: a
        # place taken by a call this arm then refuses is a place nothing releases.
        out.append("")
        out.append("A call this arm refuses leaves no place behind either:")
        where = fresh("already-run-ordering")
        claiming = _a_project(A_MIRRORED_RUN)
        as_block(claiming.data["branch_model"])["exclusive_resources"] = [
            _a_resource(cap=1, claimed_by="a-mirrored-command")
        ]
        answered = guard_answer(
            _call("a-mirrored-command"), config=claiming, now=1000.0, store=where,
            host=_a_host(comments=[]), runs=_a_host_making(runs=[_a_run()]),
            code=_a_tree(),
        )
        check("the call is refused", denied(answered), repr(answered)[:160])
        check("and nothing was held on its way to being refused",
              not live_leases(where, 1000.0),
              f"{len(live_leases(where, 1000.0))} lease(s) left behind")

        out.append("")
        out.append("A check run and a wait made in the foreground are refused before any place:")

        stores = itertools.count()

        def made(command: str, *, behind: bool, agent: str = "",
                 where: Path | None = None) -> Block:
            return guard_answer(
                {**_call(command, background=behind), "agent_id": agent}, config=claiming,
                now=1000.0, store=where or fresh(f"background-arm-{next(stores)}"),
                host=_a_host(comments=[]), runs=_a_host_making(runs=[]),
                code=_a_tree(), change=A_CHANGE_NOTHING_WATCHES)

        scripts = "python3 plugins/mjolnir/scripts"
        as_block(claiming.data["branch_model"])["exclusive_resources"] = [
            _a_resource(cap=1, claimed_by=r"local_checks\.py run|^a-mirrored-command")]
        for command in ("a-mirrored-command", f"{scripts}/local_checks.py run --root ."):
            where = fresh(f"background-arm-taken-{next(stores)}")
            made(command, behind=True, where=where)
            check(f"in the background, it takes the place it claims: {command}",
                  len(live_leases(where, 1000.0)) == 1)
        for command in (
            "a-mirrored-command",
            f"{scripts}/local_checks.py run --root .",
            f"{scripts}/local_tests.py run",
            f"{scripts}/scenarios.py run --item 1",
            f"{scripts}/release_runs.py run --version 1.0.0",
            f"{scripts}/performance.py measure",
            f"{scripts}/enforce.py wait --resource 1",
            f"{scripts}/port.py --port host.runs.kind --invoke settle --argument a-commit "
            "--argument 7 --argument wait",
            f"{scripts}/port.py --port host.runs.kind --invoke conclusion --argument 7 "
            "--argument yes",
            f"{scripts}/port.py --port host.runs.kind --invoke await_merge --argument 7",
        ):
            where = fresh("background-arm-refused")
            answered = made(command, behind=False, where=where)
            check(f"in the foreground, refused: {command}",
                  denied(answered) and "run_in_background" in reason(answered),
                  repr(answered)[:200])
            check(f"and it left no place behind: {command}", not live_leases(where, 1000.0))
            answered = made(command, behind=True)
            check(f"in the background, let through: {command}", not denied(answered),
                  repr(answered)[:200])
            answered = made(command, behind=False, agent="an-agent")
            check(f"an agent's own call, let through: {command}", not denied(answered),
                  repr(answered)[:200])
        for command in (
            f"{scripts}/port.py --port host.runs.kind --invoke cancel --argument {'a' * 40}",
            f"{scripts}/local_checks.py report",
            f"{scripts}/scenarios.py read --item 1",
            f"{scripts}/port.py --port host.runs.kind --invoke settle --argument a-commit "
            "--argument 7 --argument no",
            "a-printing-command a-mirrored-command",
        ):
            for behind in (False, True):
                answered = made(command, behind=behind)
                check(f"a call that reads is let through: {command} ({behind})",
                      not denied(answered), repr(answered)[:200])

        exempting = _a_project(A_MIRRORED_RUN)
        as_block(exempting.data["already_run"])["never_guard"] = ["a-mirrored-command --fix"]
        rooted = _a_project(ONE_COMMAND_IN_TWO_ROOTS[:1], command_roots=TWO_PACKAGE_ROOTS)
        inside = str(Path(rooted.code_root, "a-package-root"))
        parted = _a_project([{"workflow": "A workflow", "mirrors": "a-task-runner every-task",
                              "parts": ["a-task-runner one-task"],
                              "triggers": "pull_request -> *"}])
        for label, project, command, stands_in, stops in (
            ("a command the project never guards", exempting, "a-mirrored-command --fix", ".",
             False),
            ("the same one without the flag", exempting, "a-mirrored-command", ".", True),
            ("a mirrored command in the root its entry states", rooted, "a-mirrored-command",
             inside, True),
            ("the same one in another root", rooted, "a-mirrored-command",
             str(Path(rooted.code_root, "another-package-root")), False),
            ("a part a mirrored command states", parted, "a-task-runner one-task", ".", True),
            ("a part it does not state", parted, "a-task-runner a-third-task", ".", False),
        ):
            answered = background_guard(project, command, stands_in, backgrounded=False, agent="")
            check(f"{label} is {'refused' if stops else 'let through'} in the foreground",
                  denied(answered) is stops, repr(answered)[:200])

        a_full_line = _a_project([])
        as_block(a_full_line.data["branch_model"])["exclusive_resources"] = [
            _a_resource(cap=1, wait_up_to=60)]
        where = fresh("background-arm-line")
        capacity_guard(a_full_line, "a-claiming-command", "one", ".", True, now=1000.0,
                       store=where, call="k1")
        for agent, told_so in (("", True), ("an-agent", False)):
            answered = capacity_guard(a_full_line, "a-claiming-command", "two", ".", False,
                                      now=1001.0, store=where, call="k2", agent=agent)
            check(f"the wait a full place names is {'' if told_so else 'not '}said to go in the "
                  f"background to {'an agent' if agent else 'a session'}",
                  "wait --resource" in reason(answered)
                  and ("in the background" in reason(answered)) is told_so, reason(answered)[:300])

        # ⛔ § 18's cadence on the route a session's call actually takes: the
        # guard is told the session by the event, so an arm handing none over
        # would answer every call and pass every check on the arm alone.
        out.append("")
        out.append("And the event's own session is what the cadence is kept for:")

        def at_the_event(session: str) -> Block:
            return guard_answer(
                _call("a-mirrored-command", session=session, background=True),
                config=_a_project(A_MIRRORED_RUN),
                now=1000.0, store=fresh("already-run-cadence"), host=_a_host(comments=[]),
                runs=_a_host_making(runs=[_a_run()]), code=_a_tree(dirty=True),
                change=A_CHANGE_NOTHING_WATCHES,
            )

        check("a session's first proceeding call is told nothing has run",
              NOTHING_HAS_RUN in message_of(at_the_event("a-session-at-the-event")),
              repr(at_the_event("another-session-at-the-event"))[:160])
        check("and its next one is told nothing, the answer standing",
              at_the_event("a-session-at-the-event") == {},
              repr(at_the_event("a-session-at-the-event"))[:160])

        # ⛔ An answer the next arm drops is not an answer the session was given:
        # remembered there, it would never be said to that session at all.
        contended = _a_project(A_MIRRORED_RUN)
        as_block(contended.data["branch_model"])["exclusive_resources"] = [
            _a_resource(cap=1, claimed_by="a-mirrored-command")
        ]
        places = fresh("already-run-cadence-contended")

        def contending(session: str, at: float) -> Block:
            return guard_answer(
                _call("a-mirrored-command", session=session, background=True), config=contended,
                now=at,
                store=places, host=_a_host(comments=[]), runs=_a_host_making(runs=[]),
                code=_a_tree(dirty=True), change=A_CHANGE_NOTHING_WATCHES,
            )

        contending("a-session-holding-the-place", 1000.0)
        check("a call refused for want of a place is refused, the notice dropped with it",
              denied(contending("a-session-refused-a-place", 1001.0)))
        check("and the notice it never got is still owed to that session's next call",
              NOTHING_HAS_RUN in message_of(contending("a-session-refused-a-place", 9000.0)))

        # --- what a project that states no configuration gets ---------------
        #
        # ⛔ Every answer the arm has, in a project that has adopted nothing:
        # none of them. ⚠️ Reached through the reader rather than by handing the
        # arm a `None`, here and in the pair below: the arm resolves its own
        # configuration where none is passed, so a plant that passed one would be
        # asserting about a branch no session takes.
        out.append("")
        out.append("A project that states no configuration is answered with nothing at all:")
        for label, root in (
            ("a root that is not there", "/nonexistent-root-for-the-self-test"),
            ("a root with no configuration in it", _a_root(Path(directory) / "adopted-nothing",
                                                           None)),
        ):
            where = fresh("unconfigured")
            answered = guard_answer(_call("a-claiming-command", cwd=root), now=1000.0,
                                    store=where)
            check(f"{label}: a claiming call is answered with nothing", answered == {},
                  repr(answered)[:140])
            # ⛔ The irreversible act too, which is the one this arm exists to
            # refuse: a host answering no record would deny if it were reached.
            merge_answer = guard_answer(_call("gh pr merge 7", cwd=root), now=1000.0,
                                        store=where, host=_a_host(comments=[]))
            check(f"{label}: and a merge is not refused either", merge_answer == {},
                  repr(merge_answer)[:140])
            check(f"{label}: and no place was held", not live_leases(where, 1000.0))
            check(f"{label}: and no exit event gives anything back",
                  release_answer(_exit("Stop", outside, command="a-claiming-command"), now=1000.0,
                                 store=where) == {})

        # --- the two directions a guard fails in ---------------------------
        out.append("")
        out.append("The two directions a guard fails in are the two the surface states:")
        # ⛔ A configuration that is *there* and does not resolve, which is the
        # other half of the pair above: the file is the project's own facts badly
        # written, so it is reported rather than read as a project that adopted
        # nothing. A plant pointed at an absent file would take the silent branch
        # and assert this message on a route no session reaches.
        # ⚠️ The fixture's own words are deliberately not the reader's: a file
        # saying `not a block of keys` would make the assertion below pass on an
        # echo of the file as readily as on the reader's answer about it.
        unreadable = _a_root(Path(directory) / "states-something-unreadable",
                             "- not a configuration\n")
        answered = guard_answer(
            _call("a-claiming-command", cwd=unreadable),
            now=1000.0, store=fresh("unreadable"),
        )
        check("a configuration that could not be read holds the call to nothing, and says so",
              "held to nothing" in str(answered.get("systemMessage", "")), repr(answered)[:140])
        # ⛔ Held against the reader's own answer and never a substring of it
        # (§ 19), which a first pass got wrong here twice over: it matched a
        # phrase the fixture file itself contained.
        import config as reader  # noqa: PLC0415 -- the path is set at import time

        stop = reader.why_refused(unreadable)
        check("and it carries the reader's own stop, whole, rather than that there was one",
              bool(stop) and stop in str(answered.get("systemMessage", "")),
              f"stop={stop[:70]!r} said={str(answered.get('systemMessage', ''))[:130]!r}")
        check("and gives nothing back on an exit either, there being nothing read to release",
              release_answer(_exit("Stop", outside), now=1000.0,
                             store=fresh("unreadable")) == {})
        # ⛔ The cadence, which is what makes that one answer rather than one per
        # guard per call, and the arm this file got most wrong: its own sentence
        # was the one of the four that cited no section at all. ⚠️ Asserted here
        # as well as in the reader because an arm that composed its own again
        # would pass both checks above -- those read the message, and only these
        # read how often it comes and whose it is (§ 19 -> How often).
        out.append("")
        out.append("And it is said once for the session rather than on every call:")
        mine = _call("a-claiming-command", session="a-session-of-this-suite", cwd=unreadable)
        first = guard_answer(mine, now=1000.0, store=fresh("once"))
        again = guard_answer(mine, now=1000.0, store=fresh("once"))
        check("the first guarded call of a session is answered",
              bool(first.get("systemMessage")), repr(first)[:160])
        check("and the next one is not, the fact having been said",
              again == {}, repr(again)[:160])
        check("the answer names every guard the configuration makes inert, not this one",
              "every guard" in str(first.get("systemMessage")),
              str(first.get("systemMessage"))[:160])
        check("and it cites the section the cadence is stated in, which this arm cited none of",
              reader.INERT_CITATION in str(first.get("systemMessage")),
              str(first.get("systemMessage"))[:200])
        # ⛔ A second configuration whose stop is a different one, because the
        # claim is keyed on the fact: a key repaired and the reader stopping on
        # the next one is news rather than a repeat.
        other_root = _a_root(Path(directory) / "states-something-else",
                             "roots: [this is not a mapping]\n")
        check("the second fixture's stop is a different one, or this asserts nothing",
              reader.why_refused(other_root) not in ("", stop),
              reader.why_refused(other_root)[:80])
        check("a different stop in the same session is said too",
              bool(guard_answer(_call("a-claiming-command", session="a-session-of-this-suite",
                                      cwd=other_root), now=1000.0,
                                store=fresh("once")).get("systemMessage")))
        check("an event naming no session is never silenced",
              all(bool(guard_answer(_call("a-claiming-command", session="", cwd=unreadable),
                                    now=1000.0, store=fresh("once")).get("systemMessage"))
                  for _ in range(2)))
        out.append("")
        out.append("A merge is refused under a configuration that does not resolve:")
        for merge in ("gh pr merge 7", "gh pr merge", "gh pr merge a-branch --squash",
                      "gh pr merge 7 --repo an-owner/a-name",
                      "cd elsewhere && gh pr merge 7",
                      "gh api -X PUT repos/an-owner/a-name/pulls/7/merge",
                      _land_call(change="an-owner/a-name#7")):
            refusal = guard_answer(_call(merge, cwd=unreadable), now=1000.0,
                                   store=fresh("unreadable-merge"), host=_a_host())
            said = str(as_block(refusal.get("hookSpecificOutput")).get(
                "permissionDecisionReason"))
            check(f"`{merge}` is refused, carrying the reader's own stop",
                  denied(refusal) and stop in said and DIRECTION_CITATION in said, said[:200])
        merging_twice = _call("gh pr merge 7", session="a-session-that-merges", cwd=unreadable)
        check("every time it is made, the cadence being the report's and not the refusal's",
              all(denied(guard_answer(merging_twice, now=1000.0,
                                      store=fresh("unreadable-merge")))
                  for _ in range(2)))
        check("and the session's one report is still owed to the next other call",
              bool(guard_answer(_call("a-claiming-command", session="a-session-that-merges",
                                      cwd=unreadable), now=1000.0,
                                store=fresh("unreadable-merge")).get("systemMessage")))
        for other_call in ("gh pr view 7", "gh pr merge-queue", "git merge a-branch",
                           "gh api repos/an-owner/a-name/pulls/7/merge",
                           "sed -i s/a/b/ .claude/mjolnir.yaml"):
            check(f"`{other_call}` proceeds",
                  not denied(guard_answer(_call(other_call, cwd=unreadable), now=1000.0,
                                          store=fresh("unreadable-other"))))
        edit = _call("", cwd=unreadable)
        edit.update(tool_name="Edit", tool_input={"command": "gh pr merge 7"})
        check("and a call to any other tool proceeds whatever it carries, the repairing edit among them",
              guard_answer(edit, now=1000.0, store=fresh("unreadable-other")) == {})
        check("a merge in a project stating no configuration is unguarded and silent",
              guard_answer(_call("gh pr merge 7", cwd=str(outside)), now=1000.0,
                           store=fresh("unconfigured-merge")) == {})

        out.append("")
        out.append(f"The checks a push starts, run here before it ({LOCAL_PASS_CITATION}):")
        _hold_the_local_pass(check, fresh, reason)
        out.append("")
        out.append("A commit in a worktree made by hand, with no claim recorded, is refused (§ 7):")
        _hold_hand_made_trees(check, fresh)

        # ⛔ The same merge typed after a `cd` into the project, which a guard
        # reading the event's directory alone holds to nothing (§ 7): that
        # directory follows the shell, the harness's project directory does not.
        below = Path(unreadable) / "a-package" / "src"
        below.mkdir(parents=True)
        held_project = os.environ.get("CLAUDE_PROJECT_DIR")
        try:
            os.environ["CLAUDE_PROJECT_DIR"] = str(unreadable)
            check("a merge typed in a subdirectory of the project is refused as at its root",
                  denied(guard_answer(_call("gh pr merge 7", cwd=str(below)), now=1000.0,
                                      store=fresh("subdirectory-merge"))))
            os.environ["CLAUDE_PROJECT_DIR"] = str(outside)
            check("while a project directory not containing it reaches nothing above it",
                  guard_answer(_call("gh pr merge 7", cwd=str(below)), now=1000.0,
                               store=fresh("subdirectory-merge")) == {})
        finally:
            if held_project is None:
                os.environ.pop("CLAUDE_PROJECT_DIR", None)
            else:
                os.environ["CLAUDE_PROJECT_DIR"] = held_project

        check("while a merge whose record could not be read is refused",
              denied(guard_answer(_call("gh pr merge 7"), config=_a_config([]), now=1000.0,
                                  store=fresh("merge"), host=_a_host(code=1))))

        # § 1's collection of one root stating command roots in its entry, which
        # the reader accepts. ⛔ Through the hook and from the project's own
        # file, because that is where it failed: the already-run arm read the
        # facet off the project and refused the root's own command root, and the
        # hook answered with the exception's type and nothing else.
        out.append("")
        out.append("A collection of one root is held as that root:")
        import yaml  # noqa: PLC0415 -- a fixture's dependency, not the arm's

        one_collection = planted_configs._a_one_root_collection_with_command_roots()
        for one_entry in as_block(as_block(one_collection["roots"])["code"]).values():
            as_block(one_entry)["path"] = "."
        one_root = _a_root(Path(directory) / "states-one-root", yaml.safe_dump(one_collection))
        printed_out = io.StringIO()
        hook(io.StringIO(_dumps(_call("ls", session="a-one-root-session", cwd=one_root))),
             lambda payload: guard_answer(payload, now=1000.0, store=fresh("one-root")),
             printed_out)
        check("a call there is held rather than let through by a guard that did not run",
              "did not run" not in printed_out.getvalue()
              and "held to nothing" not in printed_out.getvalue(),
              printed_out.getvalue()[:200])

        # And several roots, called from a directory inside none of them: which
        # root the call addresses has no answer, so the guard names the reader's
        # stop rather than raising on its first per-root read.
        several_roots = _a_root(Path(directory) / "states-several-roots",
                                yaml.safe_dump(planted_configs._a_collection_example()))
        nowhere = guard_answer(_call("ls", session="a-session-standing-nowhere",
                                     cwd=several_roots),
                               now=1000.0, store=fresh("several"))
        said = str(nowhere.get("systemMessage", ""))
        check("several roots and a call inside none of them is reported with the cause named",
              reader.REFUSAL_PREFACE in said and "roots.code" in said
              and "did not run" not in said, said[:240])
        merged = guard_answer(_call("gh pr merge 7", cwd=several_roots), now=1000.0,
                              store=fresh("several"))
        merged_reason = str(as_block(merged.get("hookSpecificOutput")).get(
            "permissionDecisionReason"))
        check("and a merge made there is refused naming the same cause",
              denied(merged) and "roots.code" in merged_reason
              and DIRECTION_CITATION in merged_reason,
              merged_reason[:240])

        # ⛔ A place the guard takes on a resource one of several roots states is
        # given back, by the exit event and by the sweep from outside every root.
        # The guard leases off the root it resolved, so a release reading the key
        # off the project was refused and the place held until its `ttl`. ⚠️ The
        # configuration is handed in: loading it from inside a root is a separate
        # question from which root a loaded configuration addresses.
        collection = as_block(planted_configs._a_collection_example())
        code_roots = as_block(as_block(collection["roots"])["code"])
        names = list(code_roots)
        for name in names:
            as_block(code_roots[name])["path"] = name
        first_root = as_block(code_roots[names[0]])
        first_root.setdefault("branch_model", {})
        as_block(first_root["branch_model"])["exclusive_resources"] = [_a_resource(cap=1)]
        nested = Path(_a_root(Path(directory) / "states-a-rooted-resource",
                              yaml.safe_dump(collection)))
        for name in names:
            (nested / name).mkdir(exist_ok=True)
        project = reader.load(str(nested), check_paths=False)
        for event, cwd in (("PostToolUse", nested / names[0]), ("Stop", nested)):
            at_store = fresh(f"rooted-{event}")
            leased = _call("a-claiming-command", session=f"a-rooted-{event}",
                           cwd=str(nested / names[0]))
            guard_answer(leased, config=project, now=1000.0, store=at_store)
            held_count = len(live_leases(at_store, 1000.0))
            ended: Block = {**leased, "hook_event_name": event, "cwd": str(cwd)}
            release_answer(ended, config=project, now=1001.0, store=at_store,
                           load=lambda: None)
            check(f"a place a root's own resource was leased on is given back by `{event}`"
                  + (" from outside every root" if cwd == nested else ""),
                  held_count == 1 and not live_leases(at_store, 1001.0),
                  f"held {held_count}, then {len(live_leases(at_store, 1001.0))}")

        out.append("")
        out.append("A payload neither arm can read interrupts nothing:")
        answered_out = io.StringIO()
        check("a broken payload exits 0", hook(io.StringIO("not json"), guard_answer,
                                               answered_out) == 0)
        check("and reports that nothing held the command",
              "held to nothing" in answered_out.getvalue(), answered_out.getvalue()[:140])
        released_out = io.StringIO()
        check("and the release arm says nothing at all",
              hook(io.StringIO("not json"), release_answer, released_out) == 0
              and not released_out.getvalue())

        # --- the report ---------------------------------------------------
        out.append("")
        out.append("The report says what is held, and what it could not establish:")
        where = fresh("report")
        config = _a_config([_a_resource(cap=2, probe="a-command-that-counts-them")])
        guard_answer(_call("a-claiming-command"), config=config, now=1000.0, store=where,
                     probe=_a_probe(count=1))
        printed, status = held_report(config, now=1000.0, store=where,
                                      probe=_a_probe(count=1))
        check("it exits 0", status == 0)
        check("and names the resource and the sum against its cap",
              "a-held-thing" in printed and "2 against the cap" in printed,
              " ".join(printed.split())[:160])
        printed, _ = held_report(config, now=1000.0, store=where, probe=_a_probe(code=1))
        check("and an unestablished count is named rather than shown as zero",
              "unestablished" in printed, " ".join(printed.split())[:160])
        printed, _ = held_report(_a_config([]), now=1000.0, store=where)
        check("a project with nothing exclusive is reported as stating so",
              "states it" in printed, " ".join(printed.split())[:160])

        # --- the branch against its base ----------------------------------
        #
        # ⛔ Real repositories and a real remote on disk, with no stand-in
        # anywhere: what is in question is what git itself says about a base
        # whose hashes changed, and a fake would assert the fake's own idea of a
        # patch. ⚠️ The remote is a bare repository beside the tree, so the suite
        # reaches no network.
        out.append("")
        out.append("A branch level with its base is reported as level, naming the tree:")
        _origin, _seed, tree = _a_published_base(fresh("level"))
        _a_commit(tree, "mine.txt")
        answer, figure, said = behind_of(tree)
        check(f"the answer is `{LEVEL}`", answer == LEVEL, f"was {answer!r}: {said}")
        check("and the figure is nought rather than absent", figure == 0, f"was {figure!r}")
        check("and it names the tree the answer was taken in", tree in said, said[:200])
        check("and the branch in it", "a-branch" in said, said[:200])

        out.append("")
        out.append("A base that has genuinely advanced is reported behind, with its figure:")
        _origin, seed, tree = _a_published_base(fresh("behind"))
        _a_commit(tree, "mine.txt")
        _a_commit(seed, "theirs.txt")
        _a_commit(seed, "theirs-again.txt")
        _in(seed, "push", "--quiet", "origin", "main")
        answer, figure, said = behind_of(tree)
        check("a head the remote reports and this tree does not hold is behind with no figure",
              answer == BEHIND and figure is None, f"{answer!r}, {figure!r}: {said}")
        check("and never level", answer != LEVEL, f"was {answer!r}")
        check("and it names the fetch that would establish the figure",
              "fetch" in said, said[:240])
        _in(tree, "fetch", "--quiet", "origin")
        answer, figure, said = behind_of(tree)
        check("once the tree holds the base the figure is the commits it gained",
              answer == BEHIND and figure == 2, f"{answer!r}, {figure!r}: {said}")
        check("and what clears it is named rather than described",
              "brought into this branch" in said, said[:240])

        # ⛔ The plant the whole reading exists for, and the two readings § 7
        # forbids are computed beside it rather than argued about: both of them
        # call this branch behind, and the base carries every patch it has.
        out.append("")
        out.append("A base whose history was rewritten is level, where ancestry and a count are not:")
        _origin, seed, tree = _a_published_base(fresh("rewritten"))
        _a_commit(tree, "mine.txt")
        _rewrite_the_base(seed)
        _in(tree, "fetch", "--quiet", "origin")
        head = _in(tree, "rev-parse", "origin/main")
        answer, figure, said = behind_of(tree)
        check(f"the answer is `{LEVEL}`", answer == LEVEL and figure == 0,
              f"{answer!r}, {figure!r}: {said}")
        counted = _in(tree, "rev-list", "--count", "--right-only", f"HEAD...{head}")
        check("a plain count of the base's commits would have said behind",
              int(counted) > 0, f"the count was {counted}, so the plant is a no-op")
        ancestry = subprocess.run(
            ["git", "-C", tree, "merge-base", "--is-ancestor", head, "HEAD"],
            capture_output=True, text=True,
        )
        check("and ancestry would have said behind too",
              ancestry.returncode != 0,
              f"ancestry exited {ancestry.returncode}, so the plant is a no-op")
        _a_commit(seed, "theirs.txt")
        _in(seed, "push", "--quiet", "origin", "main")
        _in(tree, "fetch", "--quiet", "origin")
        answer, figure, said = behind_of(tree)
        check("while a rewritten base that also advanced is behind by what it gained",
              answer == BEHIND and figure == 1, f"{answer!r}, {figure!r}: {said}")

        # ⚠️ The surface says the figure is a floor and not a total, because a
        # merge commit carries no patch of its own. Held by a run rather than
        # left as a sentence: the base here gains two commits and one of them is
        # the merge, and the figure is one.
        out.append("")
        out.append("A merge commit on the base carries no patch, so the figure is a floor:")
        _origin, seed, tree = _a_published_base(fresh("a-merge-on-the-base"))
        _a_commit(tree, "mine.txt")
        _in(seed, "checkout", "--quiet", "-b", "a-sibling")
        _a_commit(seed, "theirs.txt")
        _in(seed, "checkout", "--quiet", "main")
        _in(seed, "merge", "--quiet", "--no-ff", "-m", "merge the sibling", "a-sibling")
        _in(seed, "push", "--quiet", "origin", "main")
        _in(tree, "fetch", "--quiet", "origin")
        answer, figure, said = behind_of(tree)
        check("the base gained two commits, one of them the merge",
              int(_in(tree, "rev-list", "--count", "--right-only",
                      f"HEAD...{_in(tree, 'rev-parse', 'origin/main')}")) == 2,
              "the plant put no merge commit on the base")
        check("and the figure is the one commit that carries a patch",
              answer == BEHIND and figure == 1, f"{answer!r}, {figure!r}: {said}")

        # ⚠️ The one limit the surface states, held by a run rather than left as
        # a sentence: a squash is a patch no commit of the branch matches.
        out.append("")
        out.append("A branch whose own work landed as a squash reads as behind by that one commit:")
        _origin, seed, tree = _a_published_base(fresh("squashed"))
        _a_commit(tree, "mine-one.txt")
        _a_commit(tree, "mine-two.txt")
        _in(tree, "push", "--quiet", "origin", "a-branch")
        _in(seed, "fetch", "--quiet", "origin", "a-branch")
        _in(seed, "merge", "--quiet", "--squash", "FETCH_HEAD")
        _in(seed, "commit", "--quiet", "-m", "the squash of the branch")
        _in(seed, "push", "--quiet", "origin", "main")
        _in(tree, "fetch", "--quiet", "origin")
        answer, figure, said = behind_of(tree)
        check("it is behind by one, the squash matching neither of its commits",
              answer == BEHIND and figure == 1, f"{answer!r}, {figure!r}: {said}")

        out.append("")
        out.append("A base that could not be reached or named is unestablished, never level:")
        _origin, _seed, tree = _a_published_base(fresh("unreachable"))
        _a_commit(tree, "mine.txt")
        _in(tree, "remote", "set-url", "origin",
            str(Path(directory) / "a-remote-that-is-not-there.git"))
        answer, _figure, said = behind_of(tree)
        check(f"a remote that does not answer is `{UNESTABLISHED}`", answer == UNESTABLISHED,
              f"was {answer!r}: {said}")
        check("and never level", answer != LEVEL, f"was {answer!r}")
        check("and it names the tree and which half it could not read",
              tree in said and "could not be read" in said, said[:240])
        origin, _seed, tree = _a_published_base(fresh("no-such-base"))
        _a_commit(tree, "mine.txt")
        _in(origin, "update-ref", "-d", "refs/heads/main")
        answer, _figure, said = behind_of(tree)
        check("a remote carrying no such branch is unestablished too",
              answer == UNESTABLISHED, f"was {answer!r}: {said}")
        check("and says the base is what it could not find",
              "no branch named" in said, said[:240])
        # ⛔ A tree cut from a grouping's branch is measured against the branch
        # its claim recorded (§ 10), never the remote's default. The default
        # moves past the point the grouping's branch was cut at, so a reading
        # taken against it calls a level tree behind.
        out.append("")
        out.append("A tree whose claim recorded its base is measured against that base:")
        _origin, seed, tree = _a_published_base(fresh("recorded-base"))
        _a_commit(tree, "mine.txt")
        _in(seed, "push", "--quiet", "origin", "main:release/x")
        _a_commit(seed, "theirs.txt")
        _in(seed, "push", "--quiet", "origin", "main")
        _in(tree, "fetch", "--quiet", "origin")
        answer, figure, said = behind_of(tree)
        check("with nothing recorded it reads against the remote's default, as it always did",
              answer == BEHIND and figure == 1 and "origin/main" in said,
              f"{answer!r}, {figure!r}: {said}")
        _record_base(tree, "a-branch", "release/x")
        answer, figure, said = behind_of(tree)
        check("⛔ with `release/x` recorded it is level with `release/x`, the default moved or not",
              answer == LEVEL and figure == 0 and "origin/release/x" in said,
              f"{answer!r}, {figure!r}: {said}")
        check("and it says the base is the recorded one", "recorded as cut from" in said,
              said[:240])
        _record_base(tree, "a-branch", "release/gone")
        answer, _figure, said = behind_of(tree)
        check("⛔ a recorded base the remote carries no branch for is unestablished, never the "
              "default", answer == UNESTABLISHED and "release/gone" in said,
              f"{answer!r}: {said}")

        answer, _figure, said = behind_of(outside, load=_a_carrier_that_will_not_load)
        check("and a claim carrier that could not be loaded is unestablished, not silence",
              answer == UNESTABLISHED and "claim carrier" in said, f"{answer!r}: {said}")

        # ⛔ The defect the review of this change reproduced: three of this arm's
        # reads were unwrapped, so a read that could not run escaped the arm
        # rather than being answered — and took the sweep's own message with it,
        # two arms of one event lost to one read.
        out.append("")
        out.append("A read this arm cannot make at all is unestablished, and takes nothing with it:")
        _origin, _seed, tree = _a_published_base(fresh("unrunnable"))
        _a_commit(tree, "mine.txt")
        # ⚠️ Each call is caught here, and that is the plant rather than caution:
        # the defect's own shape is an escape, so a plant that let one propagate
        # would kill this suite instead of reddening the assertion written for
        # it — measured by restoring the defect and watching the run die with no
        # failure named at all.
        def answered_for(which: str) -> tuple[str | None, int | None, str]:
            try:
                return behind_of(tree, load=_a_carrier_that_cannot_run(which))
            except Exception as error:  # noqa: BLE001 -- the defect is the escape
                return None, None, f"escaped the arm as {type(error).__name__}"

        for which in ("rev-parse", "cat-file", "cherry"):
            answer, figure, said = answered_for(which)
            check(f"a `{which}` that cannot run is `{UNESTABLISHED}` rather than an escape",
                  answer == UNESTABLISHED and figure is None, f"{answer!r}, {figure!r}: {said}")
            check(f"and the answer names `{which}` as what could not be run",
                  which in said, said[:240])
        check("while a `cat-file` that runs and finds nothing is behind, not unestablished",
              behind_of(tree)[0] == LEVEL, repr(behind_of(tree))[:200])
        where = fresh("unrunnable-store")
        config = _a_config([_a_resource(cap=1)])
        guard_answer(_call("a-claiming-command", cwd=tree), config=config, now=1000.0,
                     store=where)
        try:
            answered = release_answer(
                _exit(TURN_ENDED, tree, command="a-claiming-command"), config=config,
                now=1000.0, store=where, load=_a_carrier_that_cannot_run("cherry"),
            )
        except Exception as error:  # noqa: BLE001 -- the defect is the escape
            answered = {"systemMessage": f"the whole answer escaped as {type(error).__name__}"}
        said = str(answered.get("systemMessage", ""))
        check("the sweep's message survives a read this arm could not make",
              "gave back" in said, said[:240])
        check("and this arm's own answer is beside it, as unestablished",
              UNESTABLISHED in said, said[:240])

        # ⛔ The other direction of § 7's absent-against-unreadable split, and the
        # one that keeps this arm from being switched off: a project with no base
        # answers nothing at all rather than unestablished on every turn.
        out.append("")
        out.append("While a project with no base to fall behind answers nothing at all:")
        alone = fresh("no-remote")
        subprocess.run(
            ["git", "init", "--quiet", "--initial-branch=main", str(alone)], check=True
        )
        for key, value in (("user.email", "a@alone"), ("user.name", "A Name")):
            _in(alone, "config", key, value)
        _a_commit(alone, "base.txt")
        check("a code root with no remote is silent",
              behind_of(str(alone)) == (None, None, ""), repr(behind_of(str(alone)))[:200])
        check("and a directory that is no work tree is silent too",
              behind_of(outside) == (None, None, ""), repr(behind_of(outside))[:200])

        out.append("")
        out.append("It answers at the turn's end and after a merge, and at no other exit:")

        def _a_reading(_where: str, /, *,
                       load: Loader | None = None) -> tuple[str | None, int | None, str]:
            return BEHIND, 3, "in a-tree on `a-branch`, three commits"

        for label, payload in (
            ("the turn ended", _exit(TURN_ENDED, outside)),
            ("a merge finished",
             {**_call("gh pr merge 7"), "hook_event_name": CALL_FINISHED}),
            ("a merge through the raw arm finished",
             {**_call("gh api --method PUT repos/an-owner/a-repository/pulls/7/merge"),
              "hook_event_name": CALL_FINISHED}),
        ):
            behind_said = behind_answer(payload, read=_a_reading)
            check(f"{label}: the answer is made", BEHIND_PREFIX in behind_said,
                  repr(behind_said)[:160])
            check(f"{label}: and it cites the rule it holds", BEHIND_CITATION in behind_said,
                  repr(behind_said)[:200])
        silent: tuple[tuple[str, Block], ...] = (
            ("the session ended", _exit("SessionEnd", outside)),
            ("a subagent stopped", _exit("SubagentStop", outside)),
            ("an API error ended the turn", _exit("StopFailure", outside)),
            ("a merge call failed",
             {**_call("gh pr merge 7"), "hook_event_name": "PostToolUseFailure"}),
            ("a call that merged nothing finished",
             {**_call("a-command-of-some-kind"), "hook_event_name": CALL_FINISHED}),
            ("a read of the same change finished",
             {**_call("gh pr view 7 --json state"), "hook_event_name": CALL_FINISHED}),
            ("a call of a tool that is not the guarded one finished",
             {"hook_event_name": CALL_FINISHED, "tool_name": "Write", "tool_input": {}}),
            ("an event no arm here answers at all", _exit("Notification", outside)),
        )
        for label, payload in silent:
            check(f"{label}: no answer at all", behind_answer(payload, read=_a_reading) == "",
                  repr(behind_answer(payload, read=_a_reading))[:160])

        # ⛔ Two arms answering one event must not silence each other, which is
        # the same rule the guard's two arms are held to one event over.
        out.append("")
        out.append("The sweep's answer and this one share one message rather than replacing it:")
        where = fresh("two-arms")
        config = _a_config([_a_resource(cap=1)])
        guard_answer(_call("a-claiming-command"), config=config, now=1000.0, store=where)
        answered = release_answer(
            _exit(TURN_ENDED, outside, command="a-claiming-command"), config=config,
            now=1000.0, store=where, read=_a_reading,
        )
        said = str(answered.get("systemMessage", ""))
        check("the places given back are in it", "gave back" in said, said[:200])
        check("and so is the branch against its base", BEHIND_PREFIX in said, said[:200])

    # --- the surface and the carrier ---------------------------------------
    out.append("")
    out.append("This file is still the carrier the surface and the hooks name:")
    surface = _surface_text()
    problems = check_the_surface_still_states_this(surface)
    check("the surface still states every rule this file holds", not problems,
          "; ".join(problems))
    for arm, slug in sorted(ARM_ANCHORS.items()):
        check(f"and reddens when the `{arm}` subsection is reworded",
              bool(check_the_surface_still_states_this(_reword_heading(surface, slug))))

    problems = check_every_exit_is_held(surface, RELEASE_EVENTS)
    check("every exit the surface states is held to a mapped event or to expiry",
          not problems, "; ".join(problems))
    for event in sorted(RELEASE_EVENTS):
        unmapped = {name: scope for name, scope in RELEASE_EVENTS.items() if name != event}
        check(f"and reddens when `{event}` stops being mapped",
              bool(check_every_exit_is_held(surface, unmapped)))

        check(f"and reddens when the surface stops naming `{event}`",
              bool(check_every_exit_is_held(
                  surface.replace(f"`{event}`", "`Reworded`"), RELEASE_EVENTS)))
    for stated in ("as the resource's `background_end` establishes it", ", and expiry. ⛔"):
        check(f"and reddens when the backgrounded case stops stating {stated!r}",
              bool(check_every_exit_is_held(
                  _plant_in(surface, stated, "a sweep."), RELEASE_EVENTS)))
    check("and reddens when the table is gone",
          bool(check_every_exit_is_held(
              _reword_heading(surface, ARM_ANCHORS["lease"]), RELEASE_EVENTS)))

    # ⛔ The question the guard matches is the surface's own word, held by this
    # run rather than by whoever edits either file. A rename there with no rename
    # here leaves every merge refused and every record ignored, green.
    stated_questions = questions(surface)
    check("the question the guard holds a merge on is one the surface states",
          MERGE_QUESTION in stated_questions, f"the surface states {stated_questions}")
    check("and reddens when the surface stops stating it",
          MERGE_QUESTION not in questions(
              surface.replace(MERGE_QUESTION, "something_else", 1)))
    check("the verdict the guard allows a merge on is one the surface states",
          APPROVED in verdicts(surface), f"the surface states {verdicts(surface)}")
    check("and the verdicts that refuse one are the surface's too",
          {"declined", "later", "unanswered"} <= set(verdicts(surface)))
    check("and the one the person's waiver is recorded under",
          WAIVED in verdicts(surface), f"the surface states {verdicts(surface)}")
    check("⛔ which reddens once the surface stops listing it",
          WAIVED not in verdicts(surface.replace(f" | {WAIVED}", "", 1)))
    offer_rule = offer_rule_stated(surface)
    check("the surface states the one question a check and the merge may share, once and in the "
          "subsection this guard cites", offer_rule == "", offer_rule)
    for label, planted in (
        ("reworded out of it", surface.replace("only where its options tell a check", "where")),
        ("stated a second time", surface + "\n\nThe merge and such a check are put in one "
         "question only where its options tell a check that was\nmade from one that was not.\n"),
    ):
        check(f"⛔ and that reddens with the rule {label}", bool(offer_rule_stated(planted)))
    check("and reddens when the surface stops stating it",
          APPROVED not in verdicts(
              surface.replace(f"verdict: {APPROVED} |", "verdict: something_else |")))

    # ⛔ The four answer names and the word a probe is compared against are a
    # vocabulary § 18 publishes, carried here as strings because the code needs
    # them. What keeps that from being a second statement of the table is this
    # loop — the discipline `host_checks.py` applies to § 2's own four, and the
    # one this arm was missing until the review went looking for it.
    for answer in (ALREADY_RUN, THE_HOSTS_TO_RUN, NOTHING_HAS_RUN, NOTHING_CAN_RUN,
                   UNESTABLISHED):
        check(
            f"§ 18 names the `{answer}` answer",
            f"**{answer}**" in surface,
            "this arm reports under a name the surface does not state, so its "
            "vocabulary is held to nothing",
        )
    check(
        "and reddens when the surface stops naming one",
        f"**{NOTHING_CAN_RUN}**" not in surface.replace(
            f"**{NOTHING_CAN_RUN}**", "**reworded**", 1),
    )
    # ⛔ And the escape's reasons, which are the surface's list and not this file's:
    # a kind admitted here and named nowhere there is an override nobody stated.
    for kind in ESCAPE_KINDS:
        check(
            f"§ 18 admits `{kind}: …` as a reason the escape stands a refusal down for",
            f"`{kind}: <" in surface,
            "the guard admits a reason the surface does not state",
        )
    check(
        f"§ 18 states `{OPERATIONAL}` as what a project's own probe prints",
        f"`{OPERATIONAL}`" in surface,
        "the one word a probe's output is compared against is not on the surface, "
        "so the comparison is held to nothing",
    )
    for word in (HAS_ROOM, NO_ROOM):
        check(
            f"§ 10 states `{word}` as a first line a project's `room` command prints",
            f"`{word}`" in surface,
            "an answer this reads is not on the surface, so a project cannot know to print it",
        )

    # ⛔ The base-reading arm's own three answers, held the same way, and
    # `UNESTABLISHED` is deliberately not re-asserted here: § 18's loop above
    # already holds that spelling, and a second assertion of one name would be
    # the duplication this discipline exists to catch.
    for answer in (LEVEL, BEHIND):
        check(
            f"§ 7 names the `{answer}` answer",
            f"**{answer}**" in surface,
            "this arm reports under a name the surface does not state, so its "
            "vocabulary is held to nothing",
        )
    check(
        "and reddens when the surface stops naming one",
        f"**{LEVEL}**" not in surface.replace(f"**{LEVEL}**", "**reworded**", 1),
    )

    carrier = CARRIER.read_text(encoding="utf-8")
    problems = check_the_carrier_still_calls_this(carrier)
    check("the carrier still calls this file on every event an arm answers", not problems,
          "; ".join(problems))
    check("and reddens when it stops calling it at all",
          bool(check_the_carrier_still_calls_this(
              _plant_in(carrier, Path(enforce.__file__).name, "something_else.py"))))
    for event in [GUARD_EVENT, *sorted(RELEASE_EVENTS)]:
        planted = carrier.replace(f'"{event}"', '"Notification"')
        check(f"and reddens when `{event}` stops being registered",
              planted != carrier and bool(check_the_carrier_still_calls_this(planted)),
              "the plant was a no-op" if planted == carrier else "stayed green")
    check("and reddens when the guard's matcher stops selecting the guarded tool",
          bool(check_the_carrier_still_calls_this(
              carrier.replace(f'"matcher": "{GUARDED_TOOL}"', '"matcher": "Read"'))))

    # ⛔ An install whose reader cannot be loaded: every hook arm answers nothing and
    # exits clean, and an arm somebody asked for stops on the missing reader. Run from a
    # copy of the scripts with no reader beside them, since the import is what is held.
    for unloaded, without in (("reader", "config.py"), ("reader's values", "_values.py")):
        with tempfile.TemporaryDirectory() as bare:
            for script in Path(__file__).resolve().parent.glob("*.py"):
                if script.name != without:
                    (Path(bare) / script.name).write_bytes(script.read_bytes())
            copied = str(Path(bare) / Path(enforce.__file__).name)
            unread_payload = _dumps({"tool_name": GUARDED_TOOL,
                                     "tool_input": {"command": "gh pr merge 1"}})
            for arm in ("guard", "release"):
                unread_arm: subprocess.CompletedProcess[str] = subprocess.run(
                    [sys.executable, copied, arm], input=unread_payload, capture_output=True, text=True,
                    check=False, timeout=60)
                check(f"with no {unloaded} beside it, the `{arm}` arm answers nothing and exits clean",
                      unread_arm.returncode == 0 and not unread_arm.stdout.strip()
                      and not unread_arm.stderr.strip(),
                      f"exit {unread_arm.returncode}: {unread_arm.stderr.strip()[-160:]}")
            unread_held = subprocess.run([sys.executable, copied, "held"], capture_output=True,
                                         text=True, check=False, timeout=60)
            check(f"and an arm somebody asked for stops on the missing {unloaded}",
                  unread_held.returncode != 0 and Path(without).stem in unread_held.stderr,
                  f"exit {unread_held.returncode}: {unread_held.stderr.strip()[-160:]}")

    # ⛔ The base-reading arm rides the release registration and registers
    # nothing of its own, so each point it answers at has to be one of those
    # events — a point added here with no event behind it would be an arm that
    # never fires, which reads from a green run exactly like one that does.
    check("every point the base-reading arm answers at is a registered release event",
          all(event in RELEASE_EVENTS for event in BEHIND_EVENTS),
          f"{[e for e in BEHIND_EVENTS if e not in RELEASE_EVENTS]} is registered by nothing")
    check("and it answers at fewer of them than the sweep does",
          set(BEHIND_EVENTS) < set(RELEASE_EVENTS),
          "it answers at every release event, so the two points are not two")

    # Issue 695: the guard's comment read asks for full pages, so a change with
    # 150 comments is two requests rather than five, and the last record read is
    # the same. ⛔ The host is many_comments as it pages: `per_page` absent is thirty,
    # and each page is one request, counted.
    many_comments = [f"comment {index}" for index in range(149)] + [
        "<!-- a-last-record -->"]
    pages_asked: list[int] = []

    def paging_host(args: list[str], _timeout: int) -> tuple[int, str]:
        path = args[-1]
        size = 30
        matched = re.search(r"[?&]per_page=(\d+)", path)
        if matched:
            size = min(int(matched.group(1)), 100)
        pages = [many_comments[at:at + size] for at in range(0, len(many_comments), size)]
        pages_asked.append(len(pages))
        return 0, "".join(_dumps([{"body": body} for body in page]) for page in pages)

    read_bodies, unread_why = host_comments("an-owner/a-repo", "7", run=paging_host)
    check("the merge guard reads a change's 150 comments in two requests, not five",
          pages_asked == [2], f"asked {pages_asked} page(s)")
    check("and reads every comment, the last record last",
          unread_why is None and read_bodies == many_comments,
          f"read {len(read_bodies)} comments, ending {read_bodies[-1:]!r}")

    print("\n".join(out))
    print()
    # ⛔ The finishing role's merge command is the half of the merge rule this guard
    # admits, so its own suite runs here, with the guard that holds it.
    print("The finishing role's merge command (land.py):")
    if land.self_test() != 0:
        failures.append("land.py's own self-test")
    print()
    print("The approval given in advance and its record (merge_ahead.py):")
    if _merge_ahead_suite.self_test() != 0:
        failures.append("merge_ahead.py's own self-test")
    print()
    if failures:
        print(f"FAILED: {len(failures)} — " + "; ".join(failures))
        return 1
    print("Every exit path is covered or proved not to fire, both fail directions hold, and the "
          "carrier still calls this file on each event.")
    return 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
