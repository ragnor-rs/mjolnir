"""The form of an item's test plan, and what is held to it.

The rule is `plugins/mjolnir/config/schema.md § 47`, *The test plan, and the
scenarios written before the first edit*, which states it and the argument
behind it. Neither is restated here.

This module has no command line. `research.py` keeps the documents and reads
them back, and `ledger.py` and `ties.py` ask it whether what they are about to
write says what the plan says. ⛔ It never judges whether a planned test is a
good one, or whether a test does what its line says: the first is the
planner's, and the second is the reviewing role's reading.
"""

from __future__ import annotations

import fnmatch
import json
import os
import subprocess
from typing import Iterable

import config as reader

CITATION = "§ 47 → The test plan"
FORMAT = 1
# The directory `research.py` keeps an item's documents under, in § 11's record store.
SUBDIR = "research"
TESTS = "tests.json"

ACCEPTANCE = "acceptance"
OUTCOME = "outcome"
CONDITIONS: tuple[str, ...] = (ACCEPTANCE, OUTCOME)
END_TO_END = "end_to_end"
# The reason a plan carries where the project has no suite and its configuration says nothing on it.
UNSTATED = "the configuration names no end-to-end suite"

NONE_PLANNED = "none"
UNRECORDED = "unrecorded"
RECORDED = "recorded"
CHANGED = "changed"
STALE = "stale"

PLAN_KEYS = {"format", "item", "criteria", "no_suite", "support"}
CONDITION_KEYS = {"format", "item", "condition", "criteria"}
# Each kind of line a criterion can carry, with the fields every entry of it states.
LINES: dict[str, tuple[str, ...]] = {
    "scenarios": ("does", "expects", "path"),
    "units": ("checks",),
    "checks": ("command", "source"),
    "readings": ("who", "at"),
}
REASONS: tuple[str, ...] = ("reason", "no_scenario")
CRITERION_KEYS = {"id", "text", *LINES, *REASONS}

FORM: reader.Block = {
    "format": FORMAT,
    "item": "the item, by identifier",
    "criteria": [{
        "id": "the kept condition's id for the criterion: c1, c2, ...",
        "text": "the criterion's text, as the kept condition holds it",
        "scenarios": "a list of {does, expects, path}: what a user does, what should happen, and "
                     "the repository-relative file the scenario is written in",
        "units": "a list of {checks, critical}: what the unit test checks, in words, and, where "
                 "the project has an end-to-end suite, why the logic is critical",
        "checks": "a list of {command, source}: a check the repository already runs, and where",
        "readings": "a list of {who, at}: the person who looks, and at what",
        "reason": "why nothing can show the criterion",
        "no_scenario": "where the project has an end-to-end suite and no scenario is planned, why",
    }],
    "no_suite": "where the project has no end-to-end suite, the reason it already states, worded "
                "as it states it; absent otherwise",
    "support": "optional, a list of {path, what}: the suite's own fixtures and helpers that sit "
               "outside its stated root",
}


class PlanError(Exception):
    """A test plan, a condition or a scenario record the rule refuses, named so it can be fixed."""


class Unreadable(Exception):
    """A kept document, the configuration or the tree could not be read."""


def _said(value: reader.Value) -> str:
    """`value` as text with something in it, or an empty string."""
    return value.strip() if isinstance(value, str) else ""


def _same(one: str, other: str) -> bool:
    """Whether two texts are the same once whitespace is normalised."""
    return " ".join(one.split()) == " ".join(other.split())


def _refuse(reasons: list[str]) -> None:
    if reasons:
        raise PlanError(f"{'; '.join(reasons)} ({CITATION}).")


def _named(entry: reader.Block) -> str:
    """A criterion as a refusal names it: its id and its text."""
    return f"criterion {reader.as_text(entry.get('id'))} ({reader.as_text(entry.get('text'))!r})"


# --- the project's end-to-end suite ------------------------------------------


def suite_of(resolved: reader.Config) -> reader.Block:
    """Whether the project has an end-to-end suite, where its files are, or why it has none.

    Read from the configuration alone: § 15's register, or a § 31 tier whose value is
    `end_to_end`. A tier stating no `named.cases` beside no register says a suite exists and not
    where, so a scenario's path is then held to the repository only.
    """
    facet = reader.as_block(resolved.get("e2e_register"))
    roots: list[reader.Value] = []
    globs: list[reader.Value] = []
    register: reader.Value = None
    stated = False
    if facet.get("carrier") == "file":
        stated = True
        roots.append(reader.as_text(facet.get("suite")).strip().strip("/"))
        register = reader.as_text(facet.get("register"))
    for tier in reader.as_blocks(resolved.get("test_tiers.tiers")):
        if tier.get("tier") != END_TO_END:
            continue
        stated = True
        cases = _said(reader.as_block(tier.get("named")).get("cases"))
        if cases:
            globs.append(cases)
    if stated:
        return {"stated": True, "roots": roots, "globs": globs, "register": register,
                "reason": None}
    why = _said(facet.get("absent_reason")) or _said(resolved.get("test_tiers.absent_reason"))
    return {"stated": False, "roots": [], "globs": [], "register": None, "reason": why or UNSTATED}


def _in_suite(path: str, suite: reader.Block) -> bool:
    """Whether `path` is one of the suite's files; True where the suite's place is unstated."""
    roots, globs = reader.as_texts(suite.get("roots")), reader.as_texts(suite.get("globs"))
    if not roots and not globs:
        return True
    path = os.path.normpath(path)
    return any(path.startswith(f"{root}/") for root in roots if root) \
        or any(fnmatch.fnmatch(path, glob) for glob in globs)


def _path_reason(path: str) -> str | None:
    """Why `path` names no one file or directory of the repository, or None where it does."""
    if os.path.isabs(path):
        return "is absolute"
    if any(character in path for character in "*?["):
        return "holds a wildcard"
    normal = os.path.normpath(path)
    if normal == os.curdir:
        return "is the tree's top"
    if normal.split(os.sep)[0] == os.pardir:
        return "leaves the tree"
    return None


# --- the condition the plan is held to ----------------------------------------


def condition_of(item: str, condition: str, texts: list[str]) -> reader.Block:
    """The item's criteria as the plan is held to them, numbered as § 44's ledger numbers them."""
    if condition not in CONDITIONS:
        raise PlanError(f"the condition is {condition!r}, which is none of "
                        f"{', '.join(CONDITIONS)} ({CITATION}).")
    if not texts:
        raise PlanError(f"no criterion is given ({CITATION}).")
    blank = [str(index) for index, text in enumerate(texts, 1) if not text.strip()]
    if blank:
        raise PlanError(f"criterion {', '.join(blank)} is blank ({CITATION}).")
    if condition == OUTCOME and len(texts) != 1:
        raise PlanError(f"an item stating no acceptance condition is planned against its outcome, "
                        f"which is one criterion, and {len(texts)} were given ({CITATION}).")
    criteria: list[reader.Value] = [{"id": f"c{index}", "text": text.strip()}
                                    for index, text in enumerate(texts, 1)]
    return {"format": FORMAT, "item": item, "condition": condition, "criteria": criteria}


def validate_condition(value: reader.Value, item: str) -> reader.Block:
    """A kept condition, held to the shape `condition_of` gives it."""
    held = reader.as_block(value)
    if set(held) != CONDITION_KEYS or held.get("format") != FORMAT:
        raise PlanError(f"the kept condition does not hold to its format ({CITATION}).")
    if held.get("item") != item:
        raise PlanError(f"the kept condition is item {held.get('item')!r}'s, not {item}'s "
                        f"({CITATION}).")
    texts = [reader.as_text(entry.get("text")) for entry in reader.as_blocks(held.get("criteria"))]
    again = condition_of(item, reader.as_text(held.get("condition")), texts)
    if again != held:
        raise PlanError(f"the kept condition does not hold to its format ({CITATION}).")
    return held


def differs(one: reader.Block, other: reader.Block) -> list[str]:
    """Each criterion two documents do not state alike, by id and text; empty where they agree."""
    left = {reader.as_text(entry.get("id")): entry
            for entry in reader.as_blocks(one.get("criteria"))}
    right = {reader.as_text(entry.get("id")): entry
             for entry in reader.as_blocks(other.get("criteria"))}
    found = [_named(entry) for ident, entry in left.items()
             if ident not in right or not _same(reader.as_text(entry.get("text")),
                                                reader.as_text(right[ident].get("text")))]
    return [*found, *(_named(entry) for ident, entry in right.items() if ident not in left)]


# --- the plan ------------------------------------------------------------------


def _line_reasons(entry: reader.Block, suite: reader.Block) -> list[str]:
    """Every way one criterion's lines fall short of the form; empty where they hold."""
    name = _named(entry)
    has_suite = suite.get("stated") is True
    reasons: list[str] = []
    extra = sorted(set(entry) - CRITERION_KEYS)
    if extra:
        reasons.append(f"{name} carries {', '.join(extra)}, which the form does not have")
    for key in REASONS:
        if key in entry and not _said(entry.get(key)):
            reasons.append(f"{name} gives a blank `{key}`")
    for key, fields in LINES.items():
        if key not in entry:
            continue
        given = entry.get(key)
        lines = reader.as_blocks(given)
        if not lines or len(lines) != len(reader.as_list(given)):
            reasons.append(f"{name} states `{key}` and lists nothing under it in the form")
            continue
        allowed = {*fields, "critical"} if key == "units" else set(fields)
        for line in lines:
            blank = [field for field in fields if not _said(line.get(field))]
            if blank:
                reasons.append(f"{name} has a line under `{key}` with no {', no '.join(blank)}")
            unknown = sorted(set(line) - allowed)
            if unknown:
                reasons.append(f"{name} has a line under `{key}` carrying {', '.join(unknown)}")
    if not any(key in entry for key in (*LINES, "reason")):
        reasons.append(f"{name} has no line: it names no scenario, no unit test, no check, no "
                       f"person's reading and no reason why nothing can show it")
    scenarios = reader.as_blocks(entry.get("scenarios"))
    if not has_suite:
        if scenarios:
            reasons.append(f"{name} is planned with a scenario, and the project has no "
                           f"end-to-end suite")
        return reasons
    if "scenarios" not in entry and not any(key in entry for key in REASONS):
        reasons.append(f"{name} is planned with no scenario and does not say why "
                       f"(`no_scenario`)")
    for line in reader.as_blocks(entry.get("units")):
        if not _said(line.get("critical")):
            reasons.append(f"{name} plans the unit test {reader.as_text(line.get('checks'))!r} "
                           f"and does not say what makes its logic critical")
    for line in scenarios:
        path = _said(line.get("path"))
        if not path:
            continue
        why = _path_reason(path)
        if why is not None:
            reasons.append(f"{name} plans a scenario at `{path}`, which {why}")
        elif not _in_suite(path, suite):
            reasons.append(f"{name} plans a scenario at `{path}`, which is outside the project's "
                           f"end-to-end suite")
    return reasons


def _support_reasons(plan: reader.Block) -> list[str]:
    if "support" not in plan:
        return []
    given = plan.get("support")
    lines = reader.as_blocks(given)
    if len(lines) != len(reader.as_list(given)) or not isinstance(given, list):
        return ["`support` is not a list of {path, what}"]
    reasons: list[str] = []
    for line in lines:
        path = _said(line.get("path"))
        if set(line) != {"path", "what"} or not path or not _said(line.get("what")):
            reasons.append("a `support` entry does not state its path and what it is")
            continue
        why = _path_reason(path)
        if why is not None:
            reasons.append(f"the `support` path `{path}` {why}")
    return reasons


def validate(value: reader.Value, condition: reader.Block, suite: reader.Block) -> reader.Block:
    """The test plan, held to the condition and the form whole; every refusal named at once."""
    plan = reader.as_block(value)
    if not plan:
        raise PlanError(f"a test plan is one JSON object ({CITATION}).")
    reasons: list[str] = []
    extra = sorted(set(plan) - PLAN_KEYS)
    if extra:
        reasons.append(f"the test plan carries {', '.join(extra)}, which the form does not have")
    if plan.get("format") != FORMAT or isinstance(plan.get("format"), bool):
        reasons.append(f"the test plan is not `format: {FORMAT}`")
    if plan.get("item") != condition.get("item"):
        reasons.append(f"the test plan names item {plan.get('item')!r}, not "
                       f"{condition.get('item')}")
    given = plan.get("criteria")
    entries = reader.as_blocks(given)
    if len(entries) != len(reader.as_list(given)):
        reasons.append("an entry of `criteria` is not an object")
    wanted = {reader.as_text(entry.get("id")): entry
              for entry in reader.as_blocks(condition.get("criteria"))}
    seen: set[str] = set()
    for entry in entries:
        ident = reader.as_text(entry.get("id"))
        if ident in seen:
            reasons.append(f"criterion {ident} is planned twice")
            continue
        seen.add(ident)
        if ident not in wanted:
            reasons.append(f"{_named(entry)} is no criterion of the item")
            continue
        if not _same(reader.as_text(entry.get("text")), reader.as_text(wanted[ident].get("text"))):
            reasons.append(f"{_named(wanted[ident])} is planned under another text, "
                           f"{reader.as_text(entry.get('text'))!r}")
        reasons.extend(_line_reasons(entry, suite))
    reasons.extend(f"{_named(entry)} has no line in the test plan"
                   for ident, entry in wanted.items() if ident not in seen)
    if suite.get("stated") is True:
        if "no_suite" in plan:
            reasons.append("the test plan states `no_suite`, and the project has an end-to-end "
                           "suite")
    elif not _same(reader.as_text(plan.get("no_suite")), reader.as_text(suite.get("reason"))):
        reasons.append(f"the project has no end-to-end suite, so the test plan says so once under "
                       f"`no_suite`, with the reason the project states: {suite.get('reason')!r}")
    reasons.extend(_support_reasons(plan))
    _refuse(reasons)
    return plan


def planned_paths(plan: reader.Block) -> list[str]:
    """Every file a planned scenario is written in, once each."""
    return sorted({os.path.normpath(_said(line.get("path")))
                   for entry in reader.as_blocks(plan.get("criteria"))
                   for line in reader.as_blocks(entry.get("scenarios"))})


# --- the scenarios, recorded before the implementation's first edit ------------


def _git(root: str, *args: str) -> str:
    try:
        done = subprocess.run(["git", "-C", root, *args], capture_output=True, check=False)
    except OSError as error:
        raise Unreadable(f"git could not be run: {error}") from error
    if done.returncode != 0:
        said = done.stderr.decode("utf-8", "replace").strip()
        raise Unreadable(f"`git {' '.join(args)}` in {root} failed: {said}")
    return done.stdout.decode("utf-8", "surrogateescape")


def _names(listed: str) -> set[str]:
    return {name for name in listed.split("\0") if name}


def _base_of(root: str, branch: str) -> str:
    """The commit the branch left its base at.

    ⚠️ `check_e2e_register.merge_base` is not asked: it refuses a base that is the head, which is
    the ordinary state of a branch just cut and says here that nothing is committed yet.
    """
    for ref in (f"origin/{branch}", branch):
        try:
            _git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
            return _git(root, "merge-base", ref, "HEAD").strip()
        except Unreadable:
            continue
    raise Unreadable(f"no merge base against `{branch}` could be found, so what the branch already "
                     f"changes is unread and no scenario is recorded ({CITATION}).")


def _exempt(path: str, plan: reader.Block, suite: reader.Block) -> bool:
    """Whether a changed file is the scenarios' own: planned, the suite's, or named as support."""
    if path in planned_paths(plan):
        return True
    if (reader.as_texts(suite.get("roots")) or reader.as_texts(suite.get("globs"))) \
            and _in_suite(path, suite):
        return True
    if path == suite.get("register"):
        return True
    for line in reader.as_blocks(plan.get("support")):
        support = os.path.normpath(_said(line.get("path")))
        if path == support or path.startswith(f"{support}/"):
            return True
    return False


def other_changes(root: str, branch: str, plan: reader.Block, suite: reader.Block) -> list[str]:
    """Every file the tree changes that is not the scenarios' own, committed or not."""
    top = _git(root, "rev-parse", "--show-toplevel").strip()
    base = _base_of(top, branch)
    changed = _names(_git(top, "diff", "--name-only", "--no-renames", "-z", base, "HEAD"))
    changed |= _names(_git(top, "diff", "--name-only", "--no-renames", "-z", "HEAD"))
    changed |= _names(_git(top, "diff", "--cached", "--name-only", "--no-renames", "-z", "HEAD"))
    changed |= _names(_git(top, "ls-files", "--others", "--exclude-standard", "-z"))
    return sorted(path for path in changed if not _exempt(path, plan, suite))


def _digests(root: str, paths: Iterable[str]) -> dict[str, str]:
    """Each path as it was given, with its digest: the ledger names a link by what it points at."""
    import ledger  # noqa: PLC0415 -- the one digest of a test file, and it imports this module

    try:
        return {path: reader.as_text(entry.get("digest")) for path in paths
                for entry in reader.as_blocks(ledger.file_digests(root, [path]))}
    except ledger.LedgerError as error:
        raise PlanError(str(error)) from error
    except ledger.Unreadable as error:
        raise Unreadable(str(error)) from error


def record_of(root: str, item: str, branch: str, plan: reader.Block,
              suite: reader.Block) -> reader.Block:
    """The planned scenarios by content, refused while the tree holds any other change."""
    paths = planned_paths(plan)
    if not paths:
        raise PlanError(f"the test plan names no scenario, so there is none to record "
                        f"({CITATION}).")
    others = other_changes(root, branch, plan, suite)
    if others:
        raise PlanError(f"the tree already changes {', '.join(others)}, so the scenarios were not "
                        f"written before the implementation's first edit and are not recorded "
                        f"({CITATION}).")
    files: list[reader.Value] = [{"path": path, "digest": digest}
                                 for path, digest in sorted(_digests(root, paths).items())]
    return {"format": FORMAT, "item": item, "head": _git(root, "rev-parse", "HEAD").strip(),
            "files": files}


def _descends(root: str, commit: str) -> bool:
    try:
        done = subprocess.run(["git", "-C", root, "merge-base", "--is-ancestor", commit, "HEAD"],
                              capture_output=True, check=False)
    except OSError as error:
        raise Unreadable(f"git could not be run: {error}") from error
    return done.returncode == 0


def scenario_state(root: str, plan: reader.Block, record: reader.Block | None) -> reader.Block:
    """Where the planned scenarios stand against their record, naming the files that moved."""
    paths = planned_paths(plan)
    if not paths:
        return {"state": NONE_PLANNED, "files": []}
    if record is None:
        return {"state": UNRECORDED, "files": [*paths]}
    if not _descends(root, reader.as_text(record.get("head"))):
        return {"state": STALE, "files": [*paths]}
    held = {reader.as_text(entry.get("path")): reader.as_text(entry.get("digest"))
            for entry in reader.as_blocks(record.get("files"))}
    unheld = [path for path in paths if path not in held]
    if unheld:
        return {"state": UNRECORDED, "files": [*unheld]}
    moved: list[reader.Value] = []
    for path in paths:
        try:
            now = _digests(root, [path]).get(path)
        except PlanError:
            now = None
        if now != held[path]:
            moved.append(path)
    return {"state": CHANGED if moved else RECORDED, "files": moved}


# --- what the ledger and its ties may say beside the plan -----------------------


def _load(path: str) -> reader.Block | None:
    """One kept document, or None where it is not kept."""
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except (OSError, ValueError) as error:
        raise Unreadable(f"{path} could not be read: {error}") from error
    value = reader.as_value(loaded)
    if not isinstance(value, dict):
        raise Unreadable(f"{path} holds no JSON object")
    return value


def kept(resolved: reader.Config, root: str, item: str) -> reader.Block | None:
    """The item's kept test plan, or None where none is, which compares nothing."""
    import ledger  # noqa: PLC0415 -- § 11's record store, and it imports this module

    try:
        directory = os.path.join(ledger.record_store(resolved, root), SUBDIR,
                                 ledger.repository_key(root), item)
    except ledger.Unreadable as error:
        raise Unreadable(str(error)) from error
    return _load(os.path.join(directory, TESTS))


def form_of(planned: reader.Block) -> str:
    """The form § 44 reads a planned criterion in: `test`, `check` or `reading`."""
    if "scenarios" in planned or "units" in planned:
        return "test"
    if "checks" in planned:
        return "check"
    return "reading" if "readings" in planned else "test"


def _entry_reasons(planned: reader.Block, entry: reader.Block) -> list[str]:
    """How one ledger criterion says something other than its plan; empty where it does not."""
    name, form, wanted = _named(planned), entry.get("form"), form_of(planned)
    tested = any(key in planned for key in ("scenarios", "units", "checks"))
    if form is None and entry.get("state") != "uncovered":
        return []
    if form is not None and form != wanted:
        return [f"{name} is classified `{reader.as_text(form)}`, and the test plan reads it as "
                f"`{wanted}`"]
    if form == "check":
        held = reader.as_block(entry.get("check"))
        if not any(_same(reader.as_text(held.get("command")), reader.as_text(line.get("command")))
                   and _same(reader.as_text(held.get("source")), reader.as_text(line.get("source")))
                   for line in reader.as_blocks(planned.get("checks"))):
            return [f"{name} is read by the check {reader.as_text(held.get('command'))!r} at "
                    f"{reader.as_text(held.get('source'))!r}, which the test plan does not name"]
        return []
    if form == "reading":
        reason = " ".join(reader.as_text(entry.get("reason")).split()).casefold()
        absent = [part for line in reader.as_blocks(planned.get("readings"))
                  for part in (_said(line.get("who")), _said(line.get("at")))
                  if " ".join(part.split()).casefold() not in reason]
        return [f"{name} is a person's reading whose reason does not name "
                f"{', '.join(repr(part) for part in absent)}, as the test plan does"] \
            if absent else []
    if "test" in entry and not tested:
        return [f"{name} is read by a test, and the test plan says nothing can show it: change "
                f"the plan first"]
    if entry.get("state") == "uncovered" and tested:
        return [f"{name} stands uncovered, and the test plan names what shows it: change the "
                f"plan first"]
    return []


def ledger_disagreements(plan: reader.Block, held: reader.Block) -> list[str]:
    """Every criterion the ledger states otherwise than the test plan; empty where they agree."""
    apart = [f"{name} is not stated alike in the ledger and the test plan"
             for name in differs(plan, held)]
    planned = {reader.as_text(entry.get("id")): entry
               for entry in reader.as_blocks(plan.get("criteria"))}
    for entry in reader.as_blocks(held.get("criteria")):
        one = planned.get(reader.as_text(entry.get("id")))
        if one is not None:
            apart.extend(_entry_reasons(one, entry))
    return apart


def hold_entry(plan: reader.Block | None, ident: str, proposed: reader.Block) -> None:
    """Refuse a ledger write that would leave criterion `ident` saying other than its plan."""
    if plan is None:
        return
    for entry in reader.as_blocks(plan.get("criteria")):
        if entry.get("id") == ident:
            _refuse(_entry_reasons(entry, proposed))


def tie_disagreements(plan: reader.Block, resolved: reader.Config, root: str,
                      tied: dict[str, list[str]], only: str | None = None) -> list[str]:
    """Every criterion whose ties leave the plan; `only` narrows the reading to one criterion.

    `tied` is each criterion's tests by id. A tie its suites do not hold is `ties.py`'s own
    refusal and is passed over here.
    """
    import ties  # noqa: PLC0415 -- the one reading of which suite holds a test

    suites = ties.suites(resolved)
    end_to_end = any(suite.get("tier") == END_TO_END for suite in suites)
    others = any(suite.get("tier") != END_TO_END for suite in suites)
    try:
        tracked = ties._tracked(root)
    except ties.Unreadable as error:
        raise Unreadable(str(error)) from error
    apart: list[str] = []
    for entry in reader.as_blocks(plan.get("criteria")):
        ident = reader.as_text(entry.get("id"))
        if only is not None and ident != only:
            continue
        scenario_files: set[str] = set()
        unit_tests = 0
        for test in tied.get(ident, []):
            try:
                suite = ties.holder(resolved, root, test, tracked)
            except ties.TieError:
                continue
            if suite.get("tier") == END_TO_END:
                scenario_files.add(test.split("::")[0])
            else:
                unit_tests += 1
        paths = {os.path.normpath(_said(line.get("path")))
                 for line in reader.as_blocks(entry.get("scenarios"))}
        untied, unplanned = sorted(paths - scenario_files), sorted(scenario_files - paths)
        if end_to_end and untied:
            apart.append(f"{_named(entry)} is planned with a scenario in {', '.join(untied)} and "
                         f"is tied to none there")
        if unplanned:
            apart.append(f"{_named(entry)} is tied to an end-to-end scenario in "
                         f"{', '.join(unplanned)}, and the test plan names none there")
        if "units" in entry and others and not unit_tests:
            apart.append(f"{_named(entry)} is planned with a unit test and is tied to none")
    return apart
