#!/usr/bin/env python3
"""Run a grouping's items as a set, held to the contract the person agreed for the grouping.

The rule is `plugins/mjolnir/config/schema.md § 51`, which states it and the
argument behind it. Neither is restated here.

⛔ **This module runs no leg, enters no role and judges no work.** It holds the
parts of § 51 a carrier can hold: whether the project's setting runs a grouping
as a set and how wide, the grouping's contract and whether the person agreed to
it as it now stands, whether an item filed into the grouping names criteria of
that contract, which items one link of the chain may start, the arguments of the
workflow that runs that link, and the grouping's QA: every criterion of the
contract with its evidence, or uncovered with its reason. ⛔ It enters no deploy,
no release and no acceptance: each of those stays the person's act.

Usage:
    milestone.py [--skills-root S] decide          whether a grouping runs as a set, and how wide
    milestone.py [--skills-root S] plan --value V [--grouping G] [--root R]
                                                   the stages of a run, each with who carries it
    milestone.py [--skills-root S] contract-write --value V --criterion TEXT [--criterion TEXT]...
                                   [--grouping G] [--root R]
                                                   keep the grouping's proposed criteria
    milestone.py [--skills-root S] contract-agree --value V --answer approved|declined
                                   --given TEXT --by WHO [--grouping G] [--root R]
                                                   record the person's answer about them
    milestone.py [--skills-root S] contract-read --value V [--grouping G] [--root R]
                                                   the criteria, and whether they stand agreed
    milestone.py [--skills-root S] covers --value V --file BODY [--grouping G] [--root R]
                                                   whether an item's body names agreed criteria
    milestone.py [--skills-root S] batch --value V [--held N]... [--landed N]... [--grouping G] [--root R]
                                                   the items one link may start, never past the width
    milestone.py [--skills-root S] script --value V --item N=TREE... [--change N=O/R#K]...
                                   [--comment-asked TEXT]...
                                   [--grouping G]  the link's workflow name and its arguments
    milestone.py [--skills-root S] qa-take --value V --criterion ID --command CMD [--grouping G] [--root R]
                                                   run one reading of a grouping criterion, and keep it
    milestone.py [--skills-root S] qa-uncover --value V --criterion ID --reason TEXT [--grouping G] [--root R]
                                                   stand a grouping criterion uncovered, with its reason
    milestone.py [--skills-root S] qa-read --value V [--grouping G] [--root R]
                                                   every grouping criterion with its evidence or reason
    milestone.py --self-test                       plant each refused shape and assert the refusal

Exit status: 0 the answer was produced (for `decide`: a grouping runs as a set;
for `contract-read`: the criteria stand agreed; for `covers`: the body names
criteria of an agreed contract; for `batch`: an item may be started; for
`qa-read`: every criterion is passing on fresh evidence or uncovered with a
reason), 1 a request was refused, the contract is not agreed, or a criterion is
open, 2 the configuration, the tree, the tracker or a record could not be read,
3 `decide`: the project runs no grouping as a set; `batch`: no item may be started
now, `done` saying whether any item of the grouping is still open.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
from typing import TYPE_CHECKING, Callable, Iterator

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the path is set above

if TYPE_CHECKING:
    import port as ports

    Taken = Callable[[str], tuple[str, str]]

CITATION = "§ 51"
WORKFLOW_PLUGIN = "mjolnir-orchestration"
WORKFLOW_NAME = "milestone"
WORKFLOW = f"{WORKFLOW_PLUGIN}:{WORKFLOW_NAME}"
MARKETPLACE = "mjolnir"
SCRIPT = os.path.join(os.path.dirname(os.path.dirname(HERE)), WORKFLOW_PLUGIN, "workflows",
                      "milestone.js")
MODES: tuple[str, ...] = ("none", "workflow")
DEFAULT_MODE = "none"
MODE_PATH = "orchestration.milestone"
WIDTH_PATH = "orchestration.width"
DEFAULT_WIDTH = 1
SUBDIR = "milestone"
FORMAT = 1
ANSWERS: tuple[str, ...] = ("approved", "declined")
TERMINAL = "terminal"
# The acts a run over a grouping never enters, each the person's. Named here so the plan can say
# so and the suite can hold the workflow to it; the roles that carry them ask their own go.
PERSONS_ACTS: tuple[tuple[str, str], ...] = (
    ("deploy", "mjolnir:deploy"),
    ("release", "mjolnir:cut-release"),
    ("acceptance", "mjolnir:accept"),
)
COVERS_LINE = re.compile(r"^\s*covers\s*:\s*(?P<ids>.+?)\s*$", re.I | re.M)
CRITERION_ID = re.compile(r"^G[1-9][0-9]*$")
PASSING, FAILING, STALE, OPEN, UNCOVERED = "passing", "failing", "stale", "open", "uncovered"


class MilestoneError(Exception):
    """A request § 51 refuses, named so the role can fix it."""


class Unreadable(Exception):
    """The configuration, the tracker, the tree or a record could not be read."""


# --- the setting ------------------------------------------------------------


def width(resolved: reader.Config) -> int:
    """How many item pipelines one link runs at once: one where the project states nothing."""
    stated = resolved.get(WIDTH_PATH)
    return stated if isinstance(stated, int) and not isinstance(stated, bool) else DEFAULT_WIDTH


def decide(resolved: reader.Config) -> reader.Block:
    """Whether the project runs a grouping's items as a set, through what, and how wide."""
    import orchestrate

    stated = resolved.get(MODE_PATH)
    held_back = [path for path in resolved.undeclared()
                 if path in ("orchestration", MODE_PATH)]
    if held_back:
        mode, why = DEFAULT_MODE, (f"`{held_back[0]}` is a key the surface declares nowhere yet, "
                                   "so it resolves nothing")
    elif stated in (None, DEFAULT_MODE):
        mode, why = DEFAULT_MODE, (f"the project states `{MODE_PATH}: none`" if stated else
                                   f"the project states no `{MODE_PATH}`")
    elif stated not in MODES:
        raise MilestoneError(f"`{MODE_PATH}` is {stated!r}, which is none of {', '.join(MODES)} "
                             f"({CITATION}).")
    else:
        mode, why = str(stated), f"the project states `{MODE_PATH}: {stated}`"
    if mode == DEFAULT_MODE:
        return {"mode": mode, "runs": False, "width": width(resolved),
                "reason": f"{why}; items are started one at a time, from the ordering (§ 12, "
                          f"{CITATION})."}
    if not resolved.groupings:
        raise MilestoneError(f"{why}, and the project plans its items into no grouping "
                             f"(`work_item.grouping.carrier: none`), so there is no set to run. "
                             f"State `{MODE_PATH}: none`, or carry a grouping (§ 4.8, {CITATION}).")
    try:
        orchestrate._legs_enterable(resolved.data, why)  # noqa: SLF001 -- one statement of § 50's rule
    except orchestrate.OrchestrateError as error:
        raise MilestoneError(str(error)) from error
    count = width(resolved)
    return {"mode": mode, "runs": True, "width": count,
            "reason": f"{why}; each link of the chain is one workflow running at most {count} "
                      f"item pipeline(s) side by side, and stops at every ask ({CITATION})."}


def grouping_name(resolved: reader.Config, given: str | None) -> str:
    """Which of § 4.8's groupings a run is over: the one named, the contract's, or the only one."""
    if given:
        return reader.as_text(resolved.grouping(given).get("name"))
    if resolved.get("contract.scope") == "grouping":
        named = resolved.get("contract.grouping")
        if isinstance(named, str) and named:
            return reader.as_text(resolved.grouping(named).get("name"))
    return reader.as_text(resolved.grouping(None).get("name"))


def contract_kept(resolved: reader.Config, grouping: str) -> bool:
    """Whether the project keeps a contract for this grouping: `contract.scope: grouping` naming it."""
    return (resolved.get("contract.scope") == "grouping"
            and resolved.get("contract.grouping") == grouping)


def require_kept(resolved: reader.Config, grouping: str) -> None:
    """⛔ Refuse every contract and QA subcommand for a grouping the project keeps no contract for.

    A project stating none of § 51's keys has no contract written or read, and that is held here,
    where the carrier is called, rather than left to the prose of the roles that call it.
    """
    if not contract_kept(resolved, grouping):
        raise MilestoneError(
            f"the project keeps no contract for grouping `{grouping}`: `contract.scope` is "
            f"`{resolved.get('contract.scope') or 'none'}`"
            + (f" and names `{resolved.get('contract.grouping')}`"
               if resolved.get("contract.scope") == "grouping" else "")
            + f", so no grouping criterion is written, agreed or read ({CITATION}, § 46).")


# --- where the grouping's record is kept --------------------------------------


def _safe(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]", "_", text).strip("._-") or "value"


def path_for(resolved: reader.Config, root: str, grouping: str, value: str) -> str:
    """The grouping value's record: the store § 11 resolves, outside every tree, keyed by repository."""
    import ledger

    # ⛔ Every contract and QA record is reached through this path, so the refusal for a project
    # keeping no contract here holds for every caller and not only for the command line.
    require_kept(resolved, grouping)
    if not value.strip():
        raise MilestoneError(f"a grouping value is a non-empty string ({CITATION}).")
    try:
        repository = ledger.repository_key(root)
    except ledger.Unreadable as error:
        raise Unreadable(str(error)) from error
    leaf = f"{_safe(value)}-{hashlib.sha256(value.encode('utf-8')).hexdigest()[:8]}.json"
    return os.path.join(ledger.record_store(resolved, root), SUBDIR, repository, _safe(grouping),
                        leaf)


def empty(grouping: str, value: str) -> reader.Block:
    return {"format": FORMAT, "grouping": grouping, "value": value, "criteria": [],
            "agreement": None, "qa": {}}


def load(path: str, grouping: str, value: str) -> reader.Block:
    """The record at `path`, held to being this grouping value's; an empty one where none is."""
    if not os.path.isfile(path):
        return empty(grouping, value)
    try:
        with open(path, encoding="utf-8") as handle:
            loaded: object = json.load(handle)
    except (OSError, ValueError) as error:
        raise Unreadable(f"the grouping's record {path} could not be read: {error}") from error
    record = reader.as_block(reader.as_value(loaded))
    if record.get("format") != FORMAT or record.get("grouping") != grouping \
            or record.get("value") != value:
        raise Unreadable(f"the record at {path} is not grouping {grouping!r} = {value!r} in "
                         f"format {FORMAT} ({CITATION}).")
    for criterion in reader.as_blocks(record.get("criteria")):
        if not CRITERION_ID.match(reader.as_text(criterion.get("id"))) \
                or not reader.as_text(criterion.get("text")).strip():
            raise Unreadable(f"the record at {path} carries a criterion with no id or no text "
                             f"({CITATION}).")
    return record


def save(path: str, record: reader.Block) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temporary = f"{path}.{os.getpid()}.tmp"
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(record, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    os.replace(temporary, path)


@contextlib.contextmanager
def _locked(path: str) -> Iterator[None]:
    import ledger

    with ledger._locked(path):  # noqa: SLF001 -- one lock discipline for every store record
        yield


# --- the contract -------------------------------------------------------------


def criteria_digest(criteria: list[reader.Block]) -> str:
    """What an agreement is bound to: every criterion's id and text, in their order."""
    pairs: list[list[str]] = [[reader.as_text(c.get("id")), reader.as_text(c.get("text"))]
                              for c in criteria]
    text = json.dumps(pairs, ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def contract_write(path: str, grouping: str, value: str, texts: list[str]) -> reader.Block:
    """Keep the proposed criteria. ⛔ A rewrite drops any agreement and every QA reading."""
    cleaned = [" ".join(text.split()) for text in texts]
    if not cleaned or any(not text for text in cleaned):
        raise MilestoneError(f"a grouping's contract is one criterion or more, each a non-empty "
                             f"statement ({CITATION}).")
    if len(set(cleaned)) != len(cleaned):
        raise MilestoneError(f"a criterion is stated twice; each is one statement ({CITATION}).")
    criteria: list[reader.Block] = [{"id": f"G{index}", "text": text}
                                    for index, text in enumerate(cleaned, start=1)]
    with _locked(path):
        record = load(path, grouping, value)
        before = reader.as_blocks(record.get("criteria"))
        dropped = record.get("agreement") is not None and criteria_digest(before) \
            != criteria_digest(criteria)
        if criteria_digest(before) != criteria_digest(criteria):
            record["agreement"] = None
            record["qa"] = {}
        record["criteria"] = [*criteria]
        save(path, record)
    return {"grouping": grouping, "value": value, "criteria": [*criteria],
            "agreement_dropped": dropped, "path": path}


def contract_agree(path: str, grouping: str, value: str, answer: str, given: str, by: str,
                   at: str | None = None) -> reader.Block:
    """Record the person's answer about the criteria as they now stand."""
    import approach
    import ledger

    if answer not in ANSWERS:
        raise MilestoneError(f"the answer {answer!r} is not one of {' | '.join(ANSWERS)} "
                             f"({CITATION}).")
    if not given.strip() or not by.strip():
        raise MilestoneError(f"an agreement records the person's own words and who gave them "
                             f"({CITATION}).")
    route = approach.names_the_route(by)
    if route:
        raise MilestoneError(f"`{by}` names the route ({route!r}) rather than a person: the "
                             f"criteria are agreed by the person who ordered the work, and a "
                             f"route recording its own agreement records none ({CITATION}).")
    with _locked(path):
        record = load(path, grouping, value)
        criteria = reader.as_blocks(record.get("criteria"))
        if not criteria:
            raise MilestoneError(f"grouping {grouping!r} = {value!r} keeps no proposed criteria "
                                 f"to agree to; write them first ({CITATION}).")
        agreement: reader.Block = {"answer": answer, "given": given, "by": by,
                                   "digest": criteria_digest(criteria),
                                   "at": at or ledger._now()}  # noqa: SLF001 -- one clock
        record["agreement"] = agreement
        save(path, record)
    return {"grouping": grouping, "value": value, "agreement": agreement}


def contract_read(record: reader.Block) -> reader.Block:
    """The criteria, and whether the person agreed to them as they now stand."""
    criteria = reader.as_blocks(record.get("criteria"))
    agreement = record.get("agreement")
    if not criteria:
        agreed, why = False, "no criteria are kept for this grouping value"
    elif not isinstance(agreement, dict):
        agreed, why = False, "the criteria were never put to the person, or were rewritten since"
    elif agreement.get("digest") != criteria_digest(criteria):
        agreed, why = False, "the criteria changed since the person answered"
    elif agreement.get("answer") != "approved":
        agreed, why = False, f"the person declined them ({agreement.get('given')!r})"
    else:
        agreed, why = True, (f"approved by {agreement.get('by')} at {agreement.get('at')}: "
                             f"{agreement.get('given')!r}")
    return {"grouping": record.get("grouping"), "value": record.get("value"),
            "criteria": [*criteria], "agreed": agreed, "why": why}


def covers(record: reader.Block, body: str) -> reader.Block:
    """The agreed criteria an item's body names on its `Covers:` line.

    ⛔ Refused where the contract is not agreed, where no line names one, and where a line names
    an id the contract does not hold: an item filed into the grouping is derived from its agreed
    criteria, and one naming none was derived from nothing anybody agreed to.
    """
    read = contract_read(record)
    if read["agreed"] is not True:
        raise MilestoneError(f"the grouping's contract does not stand agreed ({read['why']}), so "
                             f"no item is filed into it yet: its criteria are agreed first "
                             f"({CITATION}).")
    known = [reader.as_text(c.get("id")) for c in reader.as_blocks(read.get("criteria"))]
    named: list[str] = []
    for found in COVERS_LINE.finditer(body):
        listed: str = found.group("ids")
        for word in listed.replace(",", " ").split():
            if word and word.upper() not in named:
                named.append(word.upper())
    if not named:
        raise MilestoneError(f"the body names no criterion it covers; it carries a line "
                             f"`Covers: G1, G2` naming criteria of {', '.join(known)} "
                             f"({CITATION}).")
    strays = [ident for ident in named if ident not in known]
    if strays:
        raise MilestoneError(f"the body names {', '.join(strays)}, which the agreed contract "
                             f"does not hold; it holds {', '.join(known)} ({CITATION}).")
    return {"covers": [*named], "of": [*known]}


# --- one link: which items may start ------------------------------------------


def ordering(resolved: reader.Config) -> tuple[list[str] | None, str]:
    """The § 12 ordering, as its command printed it, or `None` with why it could not be read."""
    if resolved.get("ordering.carrier") != "command":
        return None, ("the project keeps no ordering (`ordering.carrier: none`), so no item is "
                      "offered by position: a run over a grouping takes items in the ordering's "
                      "order and has none to read (§ 12)")
    command = reader.as_text(resolved.get("ordering.command"))
    try:
        done = subprocess.run(command, shell=True, cwd=os.path.abspath(resolved.skills_root),
                              capture_output=True, text=True, timeout=300, check=False)
    except (OSError, subprocess.SubprocessError) as error:
        return None, f"the ordering command could not be run ({type(error).__name__}) (§ 12)"
    if done.returncode != 0:
        return None, (f"the ordering command failed with {done.returncode}: "
                      f"{done.stderr.strip()[-300:]} (§ 12)")
    return [line.strip() for line in done.stdout.splitlines() if line.strip()], "read"


def _number(item: reader.Block) -> str:
    """The identifier of one item as the port names it in a placing (`item`), or as the host does."""
    for key in ("item", "number", "key", "id"):
        if item.get(key) not in (None, ""):
            return str(item.get(key))
    return ""


def batch(tracker: ports.Port, grouping: str, value: str, offered: list[str] | None,
          offered_why: str, taken: Taken, count: int,
          held_here: list[str] | None = None, landed_here: list[str] | None = None,
          repo: str | None = None, clears_at: str = TERMINAL) -> reader.Block:
    """The items one link may start: open in the grouping, offered, unblocked, unclaimed, ≤ width.

    ⛔ The ordering is read and never re-derived: an open item the ordering does not offer is not
    started, and is named. ⛔ An item whose blockers or claim could not be read is not started
    either, and is named as unread rather than as free. ⛔ An item that has landed is not open
    work, whatever status the tracker still shows: it waits on the status's own writer, is never
    started again, and as a blocker of this repository it holds nothing back. It has landed where
    this run merged it, which `landed_here` names, or where its claim reads landed. The run's own
    record comes first because a released claim has neither ref nor branch left and reads free.
    `held_here` names the items this run claimed for an earlier link and that are still open; each
    is resumed first, before any new item, inside the same width, and an item named under both is
    refused. `repo` is the repository the claims are read in: an item or a blocker stating another
    one is never read landed or claimed here. `clears_at` is the status role a blocker clears at,
    § 5's `no_open_blockers` bar as `load.blocker_bar` reads it, so a link and a start never
    disagree about the same item.
    """
    if offered is None:
        raise MilestoneError(f"{offered_why}; name the items to start instead ({CITATION}).")
    outcome = tracker.items_in(grouping, value)
    if outcome.failed or not outcome.performed:
        raise Unreadable(f"the items in grouping {grouping!r} = {value!r} could not be read: "
                         f"{outcome.detail}")
    listing = reader.as_block(reader.as_value(outcome.result))
    items = reader.as_blocks(listing.get("items"))
    placed = tracker.short_of(TERMINAL, [*items])
    short = [_number(reader.as_block(one)) for one in reader.as_list(placed.get("short"))]
    unplaced = [_number(reader.as_block(one)) for one in reader.as_list(placed.get("unanswered"))]
    cut = listing.get("at_limit") is True
    ours = [number for number in (held_here or []) if number]
    merged = [number for number in (landed_here or []) if number]
    both = sorted(set(ours) & set(merged))
    if both:
        raise MilestoneError(f"item {', '.join(both)} is named both held and landed; a run holds "
                             f"an item it has not merged, so one of the two is wrong ({CITATION}).")
    # An item of the grouping that states another repository is not this root's to claim or to
    # read a landing of: a claim read here under its number is another item's.
    abroad_items = {_number(one): reader.as_text(one.get("repo")) for one in items
                    if reader.as_text(one.get("repo")).lower() not in ("", (repo or "").lower())}
    readings: dict[str, tuple[str, str]] = {
        number: (ELSEWHERE, f"in {where}, not the repository this run claims in")
        for number, where in abroad_items.items()}

    def claim_of(number: str) -> tuple[str, str]:
        # Each claim is read once per link, however many candidates name it as a blocker: a
        # reading is git and host requests, and the host's hourly limit is shared.
        if number not in readings:
            readings[number] = ((LANDED, "merged by this run") if number in merged
                                else taken(number))
        return readings[number]

    claims = {number: claim_of(number) for number in short}
    landed = [number for number in short if claims[number][0] == LANDED]
    open_items = [number for number in short if number not in landed]
    chosen: list[str] = []
    resumed: list[str] = []
    skipped: list[reader.Value] = []
    for number in landed:
        skipped.append({"item": number, "why": f"landed ({claims[number][1]}); its status waits "
                                               "on its own writer, and it is not started again"})
    for number in ours:
        if number not in open_items:
            continue
        if len(chosen) >= count:
            skipped.append({"item": number, "why": f"held by this run, and past the width of "
                                                   f"{count}; a later link resumes it"})
            continue
        chosen.append(number)
        resumed.append(number)
    for number in open_items:
        if number not in offered and number not in ours:
            skipped.append({"item": number, "why": "open in the grouping, and not offered by the "
                                                   "ordering (§ 12)"})
    for number in [n for n in offered if n in open_items and n not in ours]:
        if len(chosen) >= count:
            skipped.append({"item": number, "why": f"past the width of {count}; a later link "
                                                   f"takes it"})
            continue
        blockers = tracker.invoke("read_blockers", number)
        if blockers.failed or not blockers.performed:
            skipped.append({"item": number, "why": f"its blockers could not be read: "
                                                   f"{blockers.detail}"})
            continue
        listed = reader.as_blocks(reader.as_block(reader.as_value(blockers.result))
                                  .get("blockers"))
        # A number listed under another repository at all is held to its status.
        abroad = {_number(b) for b in listed
                  if reader.as_text(b.get("repo")).lower() not in ("", (repo or "").lower())}
        still: list[str] = []
        unread: list[str] = []
        cannot: list[str] = []
        for listed_one in listed:
            # ⛔ Read as `load.blockers_of` reads one: cleared at or past the bar or closed with
            # its work done, open where it was closed without it, whatever bar is stated.
            stood = tracker.standing(clears_at, listed_one)
            ident = _number(listed_one)
            if stood.get("dropped"):
                still.append(ident)
                continue
            if stood.get("reached") or stood.get("closed"):
                continue
            if stood.get("reached") is None:
                cannot.append(ident)
                continue
            # ⛔ A blocker of this repository that has landed blocks nothing, whatever status it
            # still shows: its code is on the base the dependent's claim is cut from. One stating
            # another repository is held to its status, a landing read here being another item's.
            if ident in abroad:
                still.append(ident)
                continue
            state = claim_of(ident)[0]
            if state == UNREAD_CLAIM:
                unread.append(ident)
            elif state != LANDED:
                still.append(ident)
        if still or unread or cannot:
            why = [f"blocked by {', '.join(still)}"] if still else []
            if unread:
                why.append(f"blocked by {', '.join(unread)}, whose claim could not be read, so "
                           "whether it landed is unread")
            if cannot:
                why.append(f"its blockers {', '.join(cannot)} could not be placed")
            skipped.append({"item": number, "why": "; ".join(why)})
            continue
        state, detail = claims[number]
        if state != FREE:
            skipped.append({"item": number, "why": detail})
            continue
        chosen.append(number)
    return {"grouping": grouping, "value": value, "width": count, "items": [*chosen],
            "resumed": [*resumed], "skipped": skipped, "open": [*open_items],
            "landed": [*landed], "unplaced": [*unplaced], "at_limit": cut,
            # ⛔ A listing cut at the tracker's bound is a grouping nobody read whole, so it never
            # reads done, however empty the part that was read.
            "done": not open_items and not unplaced and not cut}


def link_batch(resolved: reader.Config, tracker: ports.Port, grouping: str, value: str,
               root: str, taken: Taken, held_here: list[str],
               landed_here: list[str]) -> reader.Block:
    """One link's batch as the CLI takes it: the ordering run through its own command again."""
    import load  # noqa: PLC0415 -- the one reading of the bar a blocker clears at

    offered, why = ordering(resolved)
    return batch(tracker, grouping, value, offered, why, taken, width(resolved), held_here,
                 landed_here, repo_at(resolved, root),
                 load.blocker_bar(resolved.get("readiness")))


def repo_at(resolved: reader.Config, root: str) -> str | None:
    """The repository a call standing in `root` addresses, by § 1's own reading, or None."""
    try:
        return reader.as_text(resolved.standing_in(root).get("host.repo")) or None
    except reader.ConfigError:
        return None


FREE, HELD, LANDED, UNREAD_CLAIM, ELSEWHERE = "free", "held", "landed", "unread", "elsewhere"


def claim_reading(root: str, tree_dir: str) -> Taken:
    """What the claim says of an item: free, held, landed, or unread, with the detail."""
    import claim

    def taken(number: str) -> tuple[str, str]:
        try:
            held = claim.status_for_item(root, number, tree_dir=tree_dir)
        except Exception as error:  # noqa: BLE001 -- any failure is an unread claim, never free
            return UNREAD_CLAIM, f"its claim could not be read ({type(error).__name__})"
        contending = held.contending()
        if contending:
            return HELD, f"claimed: {contending[0][0]}"
        for branch, status in held.readings:
            if status.taken and status.liveness and status.liveness.landed:
                return LANDED, f"`{branch}` has landed"
        return FREE, "free"
    return taken


# --- one link: the workflow's arguments ---------------------------------------


def script_args(resolved: reader.Config, grouping: str, value: str,
                pairs: list[tuple[str, str]],
                changes: dict[str, str] | None = None, *,
                asked: list[str] | None = None) -> reader.Block:
    """The link's workflow name and arguments. ⛔ Refused past the width, and over a tree no claim knows."""
    import claim
    import orchestrate

    decided = decide(resolved)
    if decided["runs"] is not True:
        raise MilestoneError(f"{decided['reason']} So no link is run ({CITATION}).")
    count = width(resolved)
    if not pairs:
        raise MilestoneError(f"a link carries one item or more, each named with its claim tree "
                             f"as N=TREE ({CITATION}).")
    if len(pairs) > count:
        raise MilestoneError(f"{len(pairs)} items were named and `{WIDTH_PATH}` is {count}: a "
                             f"link never runs more item pipelines than its width ({CITATION}).")
    items: list[reader.Value] = []
    seen: set[str] = set()
    for item, tree in pairs:
        if item in seen:
            raise MilestoneError(f"item {item} is named twice ({CITATION}).")
        seen.add(item)
        branch = orchestrate._branch(tree) if os.path.isdir(tree) else ""  # noqa: SLF001
        if not branch or not claim.ref_is_for_item(branch, item):
            raise MilestoneError(f"{tree} is not a tree on item {item}'s claim (it is on "
                                 f"`{branch or 'no branch'}`): a link's pipeline runs in the tree "
                                 f"the starting role cut, so claim the item first ({CITATION}).")
        # A resumed item's open change goes over as § 50's own `change`, so its pipeline picks
        # up the change rather than opening another, and runs no attempts over settled work.
        change = (changes or {}).get(item)
        if change is not None and not orchestrate.CHANGE.match(change):
            raise MilestoneError(f"`{change}` is not a change named as owner/repo#number "
                                 f"({CITATION}).")
        items.append({"item": item, "tree": os.path.abspath(tree),
                      "args": orchestrate.pipeline_args(resolved, item, os.path.abspath(tree),
                                                        change, tag=f"#{item}", asked=asked)})
    return {"name": WORKFLOW, "plugin": f"{WORKFLOW_PLUGIN}@{MARKETPLACE}",
            "args": {"grouping": grouping, "value": value, "width": count, "items": items}}


# --- the grouping's QA --------------------------------------------------------


def _criterion(record: reader.Block, ident: str) -> str:
    for criterion in reader.as_blocks(record.get("criteria")):
        if criterion.get("id") == ident:
            return reader.as_text(criterion.get("text"))
    raise MilestoneError(f"the grouping's contract holds no criterion {ident!r} ({CITATION}).")


def _agreed(record: reader.Block) -> None:
    read = contract_read(record)
    if read["agreed"] is not True:
        raise MilestoneError(f"the grouping's contract does not stand agreed ({read['why']}), so "
                             f"nothing is read against it ({CITATION}).")


def qa_take(path: str, resolved: reader.Config, grouping: str, value: str, ident: str,
            root: str, command: str, timeout: float | None = None,
            environ: dict[str, str] | None = None) -> reader.Block:
    """Run one reading of a grouping criterion at `root`, and keep what it showed."""
    import executed
    import ledger
    import qa

    if not command.strip():
        raise MilestoneError(f"a reading runs a command ({CITATION}).")
    record = load(path, grouping, value)
    _agreed(record)
    text = _criterion(record, ident)
    try:
        qa.refuse_live(resolved, command)
    except qa.QAError as error:
        raise MilestoneError(str(error)) from error
    shell = qa.handed(resolved, dict(os.environ) if environ is None else environ)
    config = ledger.config_digest(resolved)
    before = ledger.binding(root, config)
    try:
        done = subprocess.run(command, shell=True, cwd=root, capture_output=True, env=shell,
                              timeout=timeout, check=False)
        status, raw = done.returncode, done.stdout + done.stderr
    except subprocess.TimeoutExpired as expired:
        status = 124
        raw = (expired.stdout or b"") + (expired.stderr or b"") + b"\n(timed out)"
    moved = ledger.stale_by(before, ledger.binding(root, config))
    if moved:
        raise MilestoneError(f"the tree's {', '.join(moved)} changed while the reading ran, so "
                             f"it is evidence about no one state of it; nothing was kept "
                             f"({CITATION}).")
    output = raw.decode("utf-8", "replace")
    report = [line.strip() for line in output.splitlines()
              if executed.EXECUTED_LINE.match(line.strip())
              or executed.SKIPPED_LINE.match(line.strip())]
    count, skipped = qa.counts("\n".join(report))
    reading: reader.Block = {
        "text": ledger.text_digest(text), **before,
        "environment": {"tree": ledger.top(root), "platform": platform.platform()},
        "command": command, "status": status, "executed": count, "skipped": skipped,
        "output": "\n".join(output.rstrip("\n").splitlines()[-ledger.OUTPUT_LINES:]),
        "state": PASSING if qa.passes(status, count, skipped) else FAILING,
        "taken": ledger._now(),  # noqa: SLF001 -- one clock
    }
    with _locked(path):
        record = load(path, grouping, value)
        held = reader.as_block(record.get("qa"))
        entry = dict(reader.as_block(held.get(ident)))
        entry.pop("reason", None)
        entry["readings"] = [*reader.as_list(entry.get("readings")), reading]
        held = dict(held)
        held[ident] = entry
        record["qa"] = held
        save(path, record)
    return reading


def qa_uncover(path: str, grouping: str, value: str, ident: str, reason: str) -> reader.Block:
    """Stand a grouping criterion no reading can establish as uncovered, with its reason."""
    if not reason.strip():
        raise MilestoneError(f"criterion {ident} cannot stand as uncovered with no written reason "
                             f"({CITATION}).")
    with _locked(path):
        record = load(path, grouping, value)
        _agreed(record)
        _criterion(record, ident)
        held = dict(reader.as_block(record.get("qa")))
        held[ident] = {"reason": reason}
        record["qa"] = held
        save(path, record)
    return {"id": ident, "reason": reason}


def qa_read(record: reader.Block, now: reader.Block) -> reader.Block:
    """Every grouping criterion with its evidence at `now`, or uncovered with its reason."""
    import ledger

    _agreed(record)
    held = reader.as_block(record.get("qa"))
    rows: list[reader.Value] = []
    open_ids: list[reader.Value] = []
    for criterion in reader.as_blocks(record.get("criteria")):
        ident, text = reader.as_text(criterion.get("id")), reader.as_text(criterion.get("text"))
        entry = reader.as_block(held.get(ident))
        row: reader.Block = {"id": ident, "text": text}
        if isinstance(entry.get("reason"), str):
            row["reading"], row["reason"] = UNCOVERED, entry.get("reason")
            rows.append(row)
            continue
        readings = reader.as_blocks(entry.get("readings"))
        if not readings:
            row["reading"] = OPEN
            row["why"] = "no reading was taken and no reason stands it uncovered"
            open_ids.append(ident)
            rows.append(row)
            continue
        latest = readings[-1]
        row["evidence"] = {part: latest.get(part) for part in
                           ("command", "status", "executed", "skipped", "environment", "head",
                            "taken")}
        moved = ledger.stale_by(latest, now)
        if latest.get("text") != ledger.text_digest(text):
            row["reading"], row["why"] = STALE, "the criterion was reworded since the reading"
        elif moved:
            row["reading"] = STALE
            row["why"] = (f"evidence from an earlier {', '.join(moved)}: taken at "
                          f"{reader.as_text(latest.get('head'))[:12]}")
        else:
            row["reading"] = reader.as_text(latest.get("state"))
        if row["reading"] != PASSING:
            open_ids.append(ident)
        rows.append(row)
    return {"grouping": record.get("grouping"), "value": record.get("value"), "criteria": rows,
            "open": open_ids, "holds": not open_ids}


# --- the plan -----------------------------------------------------------------


def plan(resolved: reader.Config, grouping: str, value: str) -> reader.Block:
    """The stages of a run over one grouping value, each with who carries it and whether it runs."""
    decided = decide(resolved)
    count = width(resolved)
    kept = contract_kept(resolved, grouping)
    stages: list[reader.Value] = [
        {"stage": "contract", "carried_by": "the filing role", "runs": kept,
         "why": (f"`contract.scope: grouping` names `{grouping}`: its criteria are written, read "
                 f"by the contract critic, and agreed by the person before any item is filed "
                 f"into {value!r}, and each item names the criteria it covers") if kept else
                (f"the project keeps no contract for `{grouping}`, so its items are judged by "
                 f"their own conditions alone (§ 46)")},
        {"stage": "batch", "carried_by": "the session", "runs": True,
         "why": (f"`milestone.py batch` reads the grouping's open items, offered by the ordering, "
                 f"unblocked and unclaimed, at most {count}, read again for every link")},
        {"stage": "claims", "carried_by": "the starting role", "runs": True,
         "why": "each item of the link gated and claimed, its tree cut and not entered, the work "
                "being the link's"},
        {"stage": "link", "carried_by": "the session", "runs": True,
         "why": (f"one workflow, `{WORKFLOW}`, running at most {count} item pipeline(s) side by "
                 f"side, each stopping at its first ask (§ 50)")},
        {"stage": "asks", "carried_by": "the session", "runs": True,
         "why": "every merge ask, question and stop a link returned, put to the person before "
                "the next link starts: a workflow takes no input once it runs"},
        {"stage": "qa", "carried_by": "the session", "runs": kept,
         "why": ("once no item of the grouping is open, every grouping criterion read with its "
                 "evidence or stood uncovered with its reason (`milestone.py qa-read`)") if kept
                else "no grouping contract is kept, so no grouping criterion is read"},
    ]
    for act, skill in PERSONS_ACTS:
        stages.append({"stage": act, "carried_by": "the person", "runs": False,
                       "why": f"the person's own act, through `{skill}` and the go it asks; "
                              f"the run enters none of it"})
    return {"grouping": grouping, "value": value, "mode": decided["mode"],
            "runs": decided["runs"], "width": count, "stages": stages}


# --- the command line -------------------------------------------------------


def _arg(args: argparse.Namespace, name: str) -> str | None:
    value: object = getattr(args, name, None)
    return value if isinstance(value, str) else None


def _print(answer: object) -> None:
    print(json.dumps(answer, indent=2, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="operation")
    sub.add_parser("decide", help="whether a grouping runs as a set, and how wide")

    def valued(name: str, said: str) -> argparse.ArgumentParser:
        node = sub.add_parser(name, help=said)
        node.add_argument("--value", required=True)
        node.add_argument("--grouping")
        node.add_argument("--root", default=".")
        return node

    valued("plan", "the stages of a run, each with who carries it")
    valued("contract-write", "keep the grouping's proposed criteria").add_argument(
        "--criterion", action="append", required=True)
    agree = valued("contract-agree", "record the person's answer about the criteria")
    agree.add_argument("--answer", required=True, choices=ANSWERS)
    agree.add_argument("--given", required=True)
    agree.add_argument("--by", required=True)
    valued("contract-read", "the criteria, and whether they stand agreed")
    valued("covers", "whether an item's body names agreed criteria").add_argument(
        "--file", required=True)
    batched = valued("batch", "the items one link may start")
    batched.add_argument(
        "--held", action="append",
        help="an item this run claimed for an earlier link and that is still open, once each")
    batched.add_argument(
        "--landed", action="append",
        help="an item this run merged in an earlier link, once each")
    linked = valued("script", "the link's workflow name and arguments")
    linked.add_argument("--item", action="append", required=True, help="N=TREE, once per item")
    linked.add_argument("--comment-asked", action="append", default=None,
                        help="a comment in code the person asked for, in their own words, "
                             "once per ask")
    linked.add_argument("--change", action="append",
                        help="N=OWNER/REPO#NUMBER, the open change of an item this link resumes")
    take = valued("qa-take", "run one reading of a grouping criterion")
    take.add_argument("--criterion", required=True)
    take.add_argument("--command", required=True)
    uncover = valued("qa-uncover", "stand a grouping criterion uncovered")
    uncover.add_argument("--criterion", required=True)
    uncover.add_argument("--reason", required=True)
    valued("qa-read", "every grouping criterion with its evidence or reason")
    return parser


def _pairs(given: list[str]) -> list[tuple[str, str]]:
    pairs: list[tuple[str, str]] = []
    for one in given:
        item, sep, tree = one.partition("=")
        if not sep or not item.strip() or not tree.strip():
            raise MilestoneError(f"`{one}` is not N=VALUE ({CITATION}).")
        pairs.append((item.strip(), tree.strip()))
    return pairs


def main(argv: list[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    testing: object = args.self_test
    if testing:
        return self_test()
    chosen = _arg(args, "operation")
    if chosen is None:
        parser.print_usage(sys.stderr)
        return 2
    import ledger

    root = os.path.abspath(_arg(args, "root") or ".")
    try:
        resolved = reader.load(_arg(args, "skills_root") or ".")
        if chosen == "decide":
            answer = decide(resolved)
            _print(answer)
            return 0 if answer["runs"] is True else 3
        grouping = grouping_name(resolved, _arg(args, "grouping"))
        value = _arg(args, "value") or ""
        if chosen == "plan":
            _print(plan(resolved, grouping, value))
            return 0
        if chosen == "script":
            import orchestrate

            items: object = getattr(args, "item", None)
            given: object = getattr(args, "change", None)
            _print(script_args(resolved, grouping, value,
                               _pairs([str(i) for i in items] if isinstance(items, list) else []),
                               dict(_pairs([str(c) for c in given]
                                           if isinstance(given, list) else [])),
                               asked=orchestrate.comments_asked(args)))
            return 0
        if chosen == "batch":
            import port as ports

            tree_dir = reader.as_text(resolved.get("branch_model.tree_dir")) or ".claude/worktrees"
            ours: object = getattr(args, "held", None)
            merged: object = getattr(args, "landed", None)
            answer = link_batch(resolved, ports.load(_arg(args, "skills_root") or "."), grouping,
                                value, root, claim_reading(root, tree_dir),
                                [str(n) for n in ours] if isinstance(ours, list) else [],
                                [str(n) for n in merged] if isinstance(merged, list) else [])
            _print(answer)
            return 0 if answer["items"] else 3
        path = path_for(resolved, root, grouping, value)
        if chosen == "contract-write":
            texts: object = getattr(args, "criterion", None)
            _print(contract_write(path, grouping, value,
                                  [str(t) for t in texts] if isinstance(texts, list) else []))
            return 0
        if chosen == "contract-agree":
            _print(contract_agree(path, grouping, value, _arg(args, "answer") or "",
                                  _arg(args, "given") or "", _arg(args, "by") or ""))
            return 0
        if chosen == "contract-read":
            read = contract_read(load(path, grouping, value))
            _print(read)
            return 0 if read["agreed"] is True else 1
        if chosen == "covers":
            with open(_arg(args, "file") or "", encoding="utf-8") as handle:
                body = handle.read()
            _print(covers(load(path, grouping, value), body))
            return 0
        if chosen == "qa-take":
            _print(qa_take(path, resolved, grouping, value, _arg(args, "criterion") or "", root,
                           _arg(args, "command") or ""))
            return 0
        if chosen == "qa-uncover":
            _print(qa_uncover(path, grouping, value, _arg(args, "criterion") or "",
                              _arg(args, "reason") or ""))
            return 0
        read = qa_read(load(path, grouping, value),
                       ledger.binding(root, ledger.config_digest(resolved)))
        _print(read)
        return 0 if read["holds"] is True else 1
    except (reader.ConfigError, Unreadable, ledger.Unreadable, OSError) as error:
        print(str(error), file=sys.stderr)
        return 2
    except MilestoneError as error:
        _print({"refused": str(error)})
        return 1


# --- the suite --------------------------------------------------------------

EXAMPLES = os.path.join(HERE, "..", "config", "examples")
# The example carrying one grouping, a native milestone, and mapping the finishing and reviewing
# roles: the plants start from it.
BASE = "github-issues.yaml"


def _example(**overrides: reader.Value) -> reader.Config:
    import yaml

    with open(os.path.join(EXAMPLES, BASE), encoding="utf-8") as handle:
        loaded: object = yaml.safe_load(handle)
    data = reader.as_block(reader.as_value(loaded))
    for path, value in overrides.items():
        block, *rest = path.split(".")
        if rest:
            inner = dict(reader.as_block(data.get(block)))
            inner[rest[0]] = value
            data[block] = inner
        elif value is None:
            data.pop(block, None)
        else:
            data[block] = value
    return reader.load_text(yaml.safe_dump(data, sort_keys=False), EXAMPLES)


def _scratch(where: str, branch: str | None = None) -> str:
    root = os.path.join(where, "repo")
    os.makedirs(root)
    steps: tuple[tuple[str, ...], ...] = (
        ("init", "-q", "-b", "main"), ("config", "user.email", "the-suite"),
        ("config", "user.name", "suite"), ("config", "commit.gpgsign", "false"))
    for step in steps:
        subprocess.run(["git", "-C", root, *step], check=True, capture_output=True, text=True)
    with open(os.path.join(root, "a.txt"), "w", encoding="utf-8") as handle:
        handle.write("one\n")
    after: tuple[tuple[str, ...], ...] = (("add", "a.txt"), ("commit", "-q", "-m", "one"))
    for step in after:
        subprocess.run(["git", "-C", root, *step], check=True, capture_output=True, text=True)
    if branch:
        subprocess.run(["git", "-C", root, "checkout", "-q", "-b", branch], check=True,
                       capture_output=True, text=True)
    return root


# The link's workflow run under node with a planted `agent` that hands every leg over after a
# beat, counting how many pipelines are inside a leg at once and every label it is asked for.
LINK_HARNESS = r"""
const fs = require('fs')
const src = fs.readFileSync(process.argv[2], 'utf8').replace('export const meta', 'const meta')
const F = Object.getPrototypeOf(async function () {}).constructor
async function run(count, width) {
  let inside = 0, most = 0
  const labels = []
  const agent = async (p, o) => {
    labels.push(o.label)
    if (o.schema && o.schema.properties.verdict) return { verdict: 'met', detail: 'm' }
    inside++
    most = Math.max(most, inside)
    await new Promise(r => setTimeout(r, 5))
    inside--
    return { status: 'handed_over', detail: 'h' }
  }
  const parallel = async ts => Promise.all(ts.map(t => t()))
  const one = n => ({ item: String(n), args: { tag: '#' + n, readers: ['mjolnir:critic'],
    max_rounds: 6, budget: 3, order: ['implement'],
    legs: [{ key: 'implement', phase: 'Implementation', prompt: 'p' },
           { key: 'goal', phase: 'Goal', prompt: 'g' }] } })
  const items = Array.from({ length: count }, (_, i) => one(i + 1))
  const args = { grouping: 'g', value: 'v', width, items }
  const r = await new F('args', 'agent', 'parallel', 'log', src)(args, agent, parallel, () => {})
  return { outcome: r.outcome, most, labels, outcomes: (r.items || []).map(i => [i.item, i.outcome]) }
}
;(async () => {
  console.log(JSON.stringify({ fits: await run(2, 2), over: await run(3, 2) }))
})()
"""


def _run_link() -> reader.Block:
    with tempfile.TemporaryDirectory() as where:
        harness = os.path.join(where, "link.js")
        with open(harness, "w", encoding="utf-8") as handle:
            handle.write(LINK_HARNESS)
        try:
            done = subprocess.run(["node", harness, SCRIPT], capture_output=True, text=True,
                                  timeout=60, check=False)
        except (OSError, subprocess.SubprocessError) as error:
            return {"unrun": f"node could not be run ({type(error).__name__})"}
    if done.returncode != 0:
        return {"unrun": done.stderr.strip()[-300:]}
    parsed: object = json.loads(done.stdout)
    return reader.as_block(reader.as_value(parsed))


def _planted_tracker(resolved: reader.Config, items: list[reader.Block],
                     blockers: dict[str, list[reader.Block]], *, failing: bool = False
                     ) -> ports.Port:
    import port as ports

    def grouping_items(value: str, *, grouping: reader.Block) -> reader.Block:
        if failing:
            raise ports.HostUnavailable("planted")
        return {"grouping": grouping.get("name"), "value": value, "items": [*items],
                "at_limit": False, "limit": 100}

    def read_blockers(number: object) -> reader.Block:
        return {"number": str(number), "blockers": [*blockers.get(str(number), [])]}

    return ports.Port(resolved, ports.port_spec(), adapter=ports.Adapter(
        {"grouping_items": grouping_items, "read_blockers": read_blockers}))


def self_test() -> int:
    # ⛔ The run records are kept under `$TMPDIR`, which a host's runner may not set; the suite
    # points it at a scratch directory of its own so it writes nothing outside that directory.
    before = os.environ.get("TMPDIR")
    with tempfile.TemporaryDirectory() as scratch:
        os.environ["TMPDIR"] = scratch
        try:
            return _suite()
        finally:
            if before is None:
                os.environ.pop("TMPDIR", None)
            else:
                os.environ["TMPDIR"] = before


def _suite() -> int:  # noqa: C901 -- one plant after another, read top to bottom
    import ledger
    import orchestrate

    failures = 0

    def check(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'} {name}" + ("" if ok or not detail else f": {detail}"))
        if not ok:
            failures += 1

    def refused(call: Callable[[], object]) -> str | None:
        try:
            call()
        except MilestoneError as error:
            return str(error)
        return None

    print(f"{CITATION}, whether a grouping runs as a set:")
    unstated, at_default = _example(orchestration=None), _example()
    check("⛔ a project stating nothing runs no grouping as a set",
          decide(unstated)["runs"] is False and decide(unstated)["mode"] == "none")
    check("and reads exactly as one stating `none`, its width one",
          decide(unstated) | {"reason": ""} == decide(at_default) | {"reason": ""}
          and width(unstated) == 1, repr(decide(at_default)))
    running = _example(orchestration={"milestone": "workflow", "width": 2})
    check("⛔ and the item pipeline's plan is unchanged by a stated mechanism and width",
          orchestrate.plan(unstated, "7", HERE, None)["stages"]
          == orchestrate.plan(running, "7", HERE, None)["stages"]
          and running.get("orchestration.width") == 2
          and running.get("orchestration.milestone") == "workflow")
    check("a stated `workflow` over a carried grouping runs, at the stated width",
          decide(running)["runs"] is True and decide(running)["width"] == 2)
    import yaml

    with open(os.path.join(EXAMPLES, "none.yaml"), encoding="utf-8") as handle:
        bare: object = yaml.safe_load(handle)
    bare_data = reader.as_block(reader.as_value(bare))
    bare_data["orchestration"] = {"milestone": "workflow"}
    ungrouped = reader.load_text(yaml.safe_dump(bare_data, sort_keys=False), EXAMPLES)
    why = refused(lambda: decide(ungrouped))
    check("⛔ a stated `workflow` over a project planning in no grouping is refused",
          why is not None and "no grouping" in why, str(why))

    print(f"\n{CITATION}, the grouping's contract:")
    with tempfile.TemporaryDirectory() as where:
        root = _scratch(where)
        keeping = _example(orchestration={"milestone": "workflow", "width": 2},
                           contract={"scope": "grouping", "grouping": "grouping"})
        path = path_for(keeping, root, "grouping", "Sprint 4")
        why = refused(lambda: path_for(running, root, "grouping", "Sprint 4"))
        check("⛔ no record is reached for a grouping the project keeps no contract for",
              why is not None and "no contract" in why, str(why))
        check("the record is kept outside the work tree, in the clone's record store",
              os.path.abspath(path).startswith(
                  os.path.join(ledger.common_dir(root), ledger.RECORDS) + os.sep)
              and os.path.join(SUBDIR, "") in path, path)
        check("an unwritten contract does not stand agreed",
              contract_read(load(path, "grouping", "Sprint 4"))["agreed"] is False)
        written = contract_write(path, "grouping", "Sprint 4",
                                 ["the export reaches every account", "a failed export is retried"])
        check("criteria are numbered G1, G2 in their order",
              [reader.as_block(c).get("id") for c in reader.as_list(written.get("criteria"))]
              == ["G1", "G2"])
        check("⛔ and written criteria stand unagreed until the person answers",
              contract_read(load(path, "grouping", "Sprint 4"))["agreed"] is False)
        why = refused(lambda: contract_agree(path, "grouping", "Sprint 4", "approved", "yes",
                                             "the autonomous orchestrator"))
        check("⛔ an agreement recorded by the route itself is refused",
              why is not None and "route" in why, str(why))
        contract_agree(path, "grouping", "Sprint 4", "approved", "yes, these two", "Renat")
        check("the person's approval makes them stand agreed",
              contract_read(load(path, "grouping", "Sprint 4"))["agreed"] is True)
        rewritten = contract_write(path, "grouping", "Sprint 4",
                                   ["the export reaches every account"])
        check("⛔ criteria rewritten after the answer drop the agreement, and say so",
              rewritten["agreement_dropped"] is True
              and contract_read(load(path, "grouping", "Sprint 4"))["agreed"] is False)
        contract_write(path, "grouping", "Sprint 4",
                       ["the export reaches every account", "a failed export is retried"])
        contract_agree(path, "grouping", "Sprint 4", "declined", "not yet", "Renat")
        check("a declined contract does not stand agreed",
              contract_read(load(path, "grouping", "Sprint 4"))["agreed"] is False)
        why = refused(lambda: covers(load(path, "grouping", "Sprint 4"), "Covers: G1"))
        check("⛔ no item is filed against a contract that does not stand agreed",
              why is not None and "agreed first" in why, str(why))
        contract_agree(path, "grouping", "Sprint 4", "approved", "yes", "Renat")
        record = load(path, "grouping", "Sprint 4")
        check("an item naming agreed criteria on its `Covers:` line is admitted",
              covers(record, "### Outcome\n\nx\n\nCovers: G2, g1\n")["covers"] == ["G2", "G1"])
        why = refused(lambda: covers(record, "### Outcome\n\nx\n"))
        check("⛔ an item naming no criterion is refused", why is not None and "Covers:" in why,
              str(why))
        why = refused(lambda: covers(record, "Covers: G1, G9"))
        check("and so is one naming a criterion the contract does not hold",
              why is not None and "G9" in why, str(why))
        check("every proposed contract is refused empty, or with a criterion stated twice",
              refused(lambda: contract_write(path, "grouping", "Sprint 4", [])) is not None
              and refused(lambda: contract_write(path, "grouping", "Sprint 4", ["a", " a "]))
              is not None)

        print(f"\n{CITATION}, the grouping's QA:")
        now = ledger.binding(root, ledger.config_digest(running))
        unread = qa_read(load(path, "grouping", "Sprint 4"), now)
        check("⛔ every grouping criterion is reported, a criterion with neither evidence nor "
              "reason as open", [reader.as_block(r).get("reading") for r in
                                 reader.as_list(unread.get("criteria"))] == [OPEN, OPEN]
              and unread["holds"] is False, repr(unread))
        taken = qa_take(path, running, "grouping", "Sprint 4", "G1", root,
                        "echo 'executed 3'", environ={"PATH": os.environ.get("PATH", "")})
        check("a reading that exits zero and executed cases passes",
              taken.get("state") == PASSING and taken.get("executed") == 3, repr(taken))
        failing = qa_take(path, running, "grouping", "Sprint 4", "G2", root, "true",
                          environ={"PATH": os.environ.get("PATH", "")})
        check("⛔ and one that executed nothing does not, whatever it exited",
              failing.get("state") == FAILING, repr(failing))
        partial = qa_read(load(path, "grouping", "Sprint 4"), now)
        check("the read names the failing criterion open, with its evidence",
              partial["open"] == ["G2"] and "evidence" in reader.as_block(
                  reader.as_list(partial["criteria"])[1]), repr(partial))
        why = refused(lambda: qa_uncover(path, "grouping", "Sprint 4", "G2", " "))
        check("⛔ a criterion stood uncovered with no reason is refused", why is not None, str(why))
        qa_uncover(path, "grouping", "Sprint 4", "G2", "retries are read from the host's logs only")
        whole = qa_read(load(path, "grouping", "Sprint 4"), now)
        check("⛔ every criterion with its evidence or its reason, and the QA holds",
              whole["holds"] is True and [reader.as_block(r).get("reading") for r in
                                          reader.as_list(whole["criteria"])]
              == [PASSING, UNCOVERED], repr(whole))
        with open(os.path.join(root, "a.txt"), "a", encoding="utf-8") as handle:
            handle.write("moved\n")
        moved = qa_read(load(path, "grouping", "Sprint 4"),
                        ledger.binding(root, ledger.config_digest(running)))
        check("⛔ evidence taken at another state of the tree reads stale, and the QA is open",
              moved["holds"] is False and reader.as_block(
                  reader.as_list(moved["criteria"])[0]).get("reading") == STALE, repr(moved))
        contract_write(path, "grouping", "Sprint 4", ["a third reading"])
        why = refused(lambda: qa_read(load(path, "grouping", "Sprint 4"), now))
        check("⛔ and a rewritten contract drops its readings, nothing read until it is agreed "
              "again", why is not None and reader.as_block(
                  load(path, "grouping", "Sprint 4").get("qa")) == {}, str(why))

    print(f"\n{CITATION}, the items one link may start:")
    words = {reader.as_text(reader.as_block(s).get("role")): reader.as_text(
        reader.as_block(s).get("name")) for s in reader.as_list(running.get("statuses"))}

    def item(number: int, role: str) -> reader.Block:
        return {"number": number, "title": f"item {number}", "state": words[role]}

    planted = [item(1, "initial"), item(2, "initial"), item(3, "initial"), item(4, "initial"),
               item(5, "terminal"), item(6, "initial")]
    blocking = {"3": [item(1, "initial")], "4": [item(5, "terminal")]}
    held = {"2": "claimed: feature/2-held"}
    tracker = _planted_tracker(running, planted, blocking)
    got = batch(tracker, "grouping", "Sprint 4", ["2", "3", "1", "4", "5"], "read",
                lambda n: ("held", held[n]) if n in held else ("free", "free"), 2)
    skipped = {reader.as_text(reader.as_block(s).get("item")): reader.as_text(
        reader.as_block(s).get("why")) for s in reader.as_list(got.get("skipped"))}
    check("⛔ a link takes at most its width, in the ordering's order",
          got["items"] == ["1", "4"], repr(got["items"]))
    check("skipping a claimed item and a blocked one, each named with why",
          skipped.get("2", "").startswith("claimed") and "blocked by 1" in skipped.get("3", ""),
          repr(skipped))
    check("⛔ an open item the ordering does not offer is not started, and is named",
          "not offered" in skipped.get("6", ""), repr(skipped))
    check("and a landed item is neither started nor counted open",
          "5" not in reader.as_list(got.get("items"))
          and "5" not in reader.as_list(got.get("open")))
    narrow = batch(tracker, "grouping", "Sprint 4", ["1", "4"], "read", lambda n: ("free", "free"), 1)
    check("⛔ at width one a link takes one item, the rest named past the width",
          narrow["items"] == ["1"] and any("past the width" in reader.as_text(
              reader.as_block(s).get("why")) for s in reader.as_list(narrow["skipped"])),
          repr(narrow))
    landed = batch(_planted_tracker(running, [item(5, "terminal")], {}), "grouping", "Sprint 4",
                   [], "read", lambda n: ("free", "free"), 2)
    check("a grouping with nothing open starts nothing and reads done, the QA next",
          landed["items"] == [] and landed["done"] is True, repr(landed))
    waiting = batch(_planted_tracker(running, [item(1, "initial")], {}), "grouping", "Sprint 4",
                    ["1"], "read", lambda n: (LANDED, "`feature/1-x` has landed"), 2)
    check("⛔ an item whose claim landed is never started again, and does not hold the QA back, "
          "whatever status the tracker still shows", waiting["items"] == []
          and waiting["landed"] == ["1"] and waiting["done"] is True, repr(waiting))

    # A run of links over one world that moves between them, each link taken through
    # `link_batch`, the composition the CLI's `batch` runs: the ordering command run again, the
    # tracker read again and the claims read again. Item 2 rests on item 1; the first link takes
    # item 1, which then lands with its status left behind by a writer the run does not hold.
    with tempfile.TemporaryDirectory() as where:
        queue = os.path.join(where, "queue")
        with open(queue, "w", encoding="utf-8") as handle:
            handle.write("1\n")
        ordered = _example(orchestration={"milestone": "workflow", "width": 1},
                           **{"ordering.command": f"cat '{queue}'"})
        # The root is handed as a directory inside the code root, and every blocker states the
        # project's own repository, as the code host's adapters write one on every blocker.
        view = next(iter(ordered.views.values()))
        here = os.path.join(view.code_root, "inside")
        world: dict[str, str] = {"1": "initial"}
        claimed: dict[str, tuple[str, str]] = {}

        def link(merged: list[str]) -> reader.Block:
            blocker = dict(item(1, world["1"]))
            blocker["repo"] = reader.as_text(view.get("host.repo"))
            return link_batch(ordered, _planted_tracker(
                running, [item(1, world["1"]), item(2, "initial")], {"2": [blocker]}),
                "grouping", "Sprint 4", here, lambda n: claimed.get(n, (FREE, "free")), [], merged)

        first = link([])
        with open(queue, "w", encoding="utf-8") as handle:
            handle.write("1\n2\n")
        # The merged ref was deleted on the merge, so the claim reads free; the run's own record
        # of what it merged is what reads the landing.
        deleted = link(["1"])
        claimed["1"] = (LANDED, "`feature/1-x` has landed")
        standing = link([])
        world["1"] = "terminal"
        closed = link(["1"])
    check("⛔ in a run where an item lands, no later link dispatches it, and the item it unblocked "
          "is dispatched while its status lags, its ref deleted on the merge",
          first["items"] == ["1"] and deleted["items"] == ["2"] and deleted["landed"] == ["1"],
          repr((first, deleted)))
    check("and the same where the ref survives the merge and the claim reads it landed",
          standing["items"] == ["2"] and standing["landed"] == ["1"], repr(standing))
    check("and once its status reaches terminal too", closed["items"] == ["2"], repr(closed))
    unread = batch(_planted_tracker(running, [item(2, "initial")], {"2": [item(1, "initial")]}),
                   "grouping", "Sprint 4", ["2"], "read",
                   lambda n: (UNREAD_CLAIM, "unread") if n == "1" else (FREE, "free"), 1)
    unread_why = reader.as_text(reader.as_block(reader.as_list(unread["skipped"])[0]).get("why"))
    check("⛔ a blocker whose claim could not be read still blocks, and is named unread",
          unread["items"] == [] and "could not be read" in unread_why, unread_why)
    foreign = dict(item(13, "initial"))
    foreign["repo"] = "someone/elsewhere"
    abroad = batch(_planted_tracker(running, [item(2, "initial")], {"2": [foreign]}),
                   "grouping", "Sprint 4", ["2"], "read",
                   lambda n: (LANDED, "landed") if n == "13" else (FREE, "free"), 1,
                   landed_here=["13"], repo="ours/here")
    check("⛔ a blocker in another repository is held to its status, never cleared by a landing "
          "read here under the same number", abroad["items"] == [], repr(abroad))
    # § 5's `clears_at` (#748): this fixture maps two roles, so the bar is lowered to the first
    # to read a blocker standing at it as cleared, which the default bar reads as open.
    barred = [
        batch(_planted_tracker(running, [item(2, "initial")], {"2": [item(1, "initial")]}),
              "grouping", "Sprint 4", ["2"], "read", lambda n: (FREE, "free"), 1),
        batch(_planted_tracker(running, [item(2, "initial")], {"2": [item(1, "initial")]}),
              "grouping", "Sprint 4", ["2"], "read", lambda n: (FREE, "free"), 1,
              clears_at="initial"),
    ]
    check("⛔ a link reads a blocker against the project's bar: open short of terminal by "
          "default, cleared once it stands at a lower bar stated",
          barred[0]["items"] == [] and barred[1]["items"] == ["2"], repr(barred))
    dropped = {**item(1, "terminal"), "state_reason": "not_planned"}
    held_by_dropped = [
        batch(_planted_tracker(running, [item(2, "initial")], {"2": [dropped]}),
              "grouping", "Sprint 4", ["2"], "read", lambda n: (FREE, "free"), 1),
        batch(_planted_tracker(running, [item(2, "initial")], {"2": [dropped]}),
              "grouping", "Sprint 4", ["2"], "read", lambda n: (FREE, "free"), 1,
              clears_at="initial"),
    ]
    check("⛔ a blocker closed without its work holds a link at every bar, as it holds a start",
          [one["items"] for one in held_by_dropped] == [[], []], repr(held_by_dropped))
    asked: list[str] = []

    def counting(number: str) -> tuple[str, str]:
        asked.append(number)
        return FREE, "free"

    batch(_planted_tracker(running, [item(2, "initial"), item(3, "initial")],
                           {"2": [item(9, "initial")], "3": [item(9, "initial")]}),
          "grouping", "Sprint 4", ["2", "3"], "read", counting, 2)
    check("a blocker two candidates share has its claim read once in a link",
          asked.count("9") == 1, repr(asked))
    why = refused(lambda: batch(_planted_tracker(running, [item(1, "initial")], {}), "grouping",
                                "Sprint 4", ["1"], "read", lambda n: (FREE, "free"), 1,
                                held_here=["1"], landed_here=["1"]))
    check("⛔ an item named both held and landed is refused, never read as either",
          why is not None and "both held and landed" in why, str(why))
    stranger = dict(item(7, "initial"))
    stranger["repo"] = "someone/elsewhere"
    span = batch(_planted_tracker(running, [stranger], {}), "grouping", "Sprint 4", ["7"], "read",
                 lambda n: (LANDED, "landed") if n == "7" else (FREE, "free"), 1,
                 landed_here=["7"], repo="ours/here")
    check("⛔ an item of the grouping in another repository is neither landed nor started here, "
          "and stays open", span["landed"] == [] and span["items"] == []
          and span["open"] == ["7"] and span["done"] is False, repr(span))

    def cut_listing(value: str, *, grouping: reader.Block) -> reader.Block:
        return {"items": [item(5, "terminal")], "at_limit": True, "limit": 1}

    import port as ports

    cut = batch(ports.Port(running, ports.port_spec(), adapter=ports.Adapter(
        {"grouping_items": cut_listing})), "grouping", "Sprint 4", [], "read",
        lambda n: ("free", "free"), 2)
    check("⛔ a listing cut at the tracker's bound never reads done",
          cut["done"] is False and cut["at_limit"] is True, repr(cut))
    resumed = batch(tracker, "grouping", "Sprint 4", ["1", "4"], "read",
                    lambda n: ("held", "claimed: ours") if n == "2" else ("free", "free"), 2,
                    ["2"])
    check("⛔ an item this run holds is resumed first, inside the same width",
          resumed["items"] == ["2", "1"] and resumed["resumed"] == ["2"], repr(resumed))
    why = refused(lambda: batch(tracker, "grouping", "Sprint 4", None, "no ordering", lambda n: ("free", "free"),
                                2))
    check("⛔ with no ordering to read, the link is refused rather than taken by position",
          why is not None and "no ordering" in why, str(why))
    unreadable: Exception | None = None
    try:
        batch(_planted_tracker(running, [], {}, failing=True), "grouping", "Sprint 4", ["1"],
              "read", lambda n: ("free", "free"), 2)
    except Unreadable as error:
        unreadable = error
    check("⛔ a grouping the tracker could not list is unread, never an empty set",
          unreadable is not None, str(unreadable))

    print(f"\n{CITATION}, the link's workflow arguments:")
    with tempfile.TemporaryDirectory() as where:
        tree = _scratch(where, "feature/7-the-export")
        other = os.path.join(where, "other")
        subprocess.run(["git", "-C", tree, "worktree", "add", "-q", "-b", "feature/8-the-import",
                        other], check=True, capture_output=True, text=True)
        handed = reader.as_block(script_args(running, "grouping", "Sprint 4",
                                             [("7", tree), ("8", other)]).get("args"))
        items = [reader.as_block(i) for i in reader.as_list(handed.get("items"))]
        check("the link names its workflow by the second plugin's name",
              script_args(running, "grouping", "Sprint 4", [("7", tree)])["name"] == WORKFLOW)
        check("⛔ each item is handed exactly the pipeline `orchestrate.py script` would run alone, "
              "tagged", [i.get("args") for i in items] == [
                  orchestrate.pipeline_args(running, n, t, None, tag=f"#{n}")
                  for n, t in (("7", tree), ("8", other))], repr(items))
        unit = "the unit beside each timeout"
        with_asks = reader.as_block(script_args(running, "grouping", "Sprint 4", [("7", tree)],
                                                asked=[unit]).get("args"))
        check("a comment the person asked for reaches each item's pipeline",
              [reader.as_block(i).get("args") for i in reader.as_list(with_asks.get("items"))]
              == [orchestrate.pipeline_args(running, "7", tree, None, tag="#7", asked=[unit])]
              and unit in json.dumps(with_asks), repr(with_asks))
        why = refused(lambda: script_args(_example(orchestration={"milestone": "workflow"}),
                                          "grouping", "Sprint 4", [("7", tree), ("8", other)]))
        check("⛔ more items than the width are refused, and none is handed",
              why is not None and "width" in why, str(why))
        why = refused(lambda: script_args(running, "grouping", "Sprint 4", [("9", tree)]))
        check("⛔ a tree that is not the item's claim is refused",
              why is not None and "claim" in why, str(why))
        reopened = reader.as_block(reader.as_block(reader.as_list(reader.as_block(script_args(
            running, "grouping", "Sprint 4", [("7", tree)], {"7": "o/r#9"}).get("args"))
            .get("items"))[0]).get("args"))
        check("⛔ a resumed item's open change is handed to its pipeline, as § 50's own `change`",
              reopened.get("change") == "o/r#9"
              and reopened == orchestrate.pipeline_args(running, "7", tree, "o/r#9", tag="#7"),
              repr(reopened.get("change")))
        why = refused(lambda: script_args(running, "grouping", "Sprint 4", [("7", tree)],
                                          {"7": "not a change"}))
        check("and a change not named as owner/repo#number is refused", why is not None, str(why))
        why = refused(lambda: script_args(at_default, "grouping", "Sprint 4", [("7", tree)]))
        check("and a project running no grouping as a set is handed no link", why is not None,
              str(why))

    print(f"\n{CITATION}, the link run under node:")
    ran = _run_link()
    fits = reader.as_block(ran.get("fits"))
    over = reader.as_block(ran.get("over"))
    check("the link's script was run", "unrun" not in ran, repr(ran.get("unrun")))
    check("⛔ two items at width two run side by side, never more than two inside a leg at once",
          fits.get("outcome") == "link" and fits.get("most") == 2, repr(fits))
    check("and each item's outcome is handed back for the session to put",
          fits.get("outcomes") == [["1", "merge_ask"], ["2", "merge_ask"]], repr(fits))
    check("every label names the item it belongs to",
          all(reader.as_text(label).startswith("#") for label in reader.as_list(
              fits.get("labels"))), repr(fits.get("labels")))
    check("⛔ three items at width two start nothing at all",
          over.get("outcome") == "stopped" and over.get("labels") == [], repr(over))
    with open(SCRIPT, encoding="utf-8") as handle:
        source = handle.read()
    check("the script's meta name is the handed-over name's own",
          f"\n  name: '{WORKFLOW_NAME}',\n" in source.split("\n  phases:", 1)[0])
    check("⛔ and it enters no deploy, release or acceptance",
          not any(skill in source for _, skill in PERSONS_ACTS)
          and not re.search(r"isolation\s*:", source))

    print(f"\n{CITATION}, the plan:")
    laid = {reader.as_text(reader.as_block(s).get("stage")): reader.as_block(s)
            for s in reader.as_list(plan(running, "grouping", "Sprint 4").get("stages"))}
    check("⛔ deploy, release and acceptance are the person's, and the run carries none of them",
          all(laid[act]["carried_by"] == "the person" and laid[act]["runs"] is False
              for act, _ in PERSONS_ACTS), repr({a: laid.get(a) for a, _ in PERSONS_ACTS}))
    check("no grouping contract kept, no contract and no QA stage runs",
          laid["contract"]["runs"] is False and laid["qa"]["runs"] is False)
    contracted = _example(orchestration={"milestone": "workflow"},
                          contract={"scope": "grouping", "grouping": "grouping"})
    kept = {reader.as_text(reader.as_block(s).get("stage")): reader.as_block(s)
            for s in reader.as_list(plan(contracted, "grouping", "Sprint 4").get("stages"))}
    check("a grouping contract kept, both run",
          kept["contract"]["runs"] is True and kept["qa"]["runs"] is True)
    check("and the grouping a run is over is the contract's",
          grouping_name(contracted, None) == "grouping")
    why = refused(lambda: require_kept(running, "grouping"))
    check("⛔ a project keeping no contract for the grouping has every contract and QA subcommand "
          "refused", why is not None and "no contract" in why, str(why))
    check("and one keeping it has them admitted", refused(lambda: require_kept(contracted,
                                                                               "grouping")) is None)


    print(f"\n{failures} failure(s)." if failures else "\nAll checks hold.")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
