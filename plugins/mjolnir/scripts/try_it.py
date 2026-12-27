#!/usr/bin/env python3
"""Stand a change up, and hold the run a person's verification is handed with.

The rule is `plugins/mjolnir/config/schema.md § 53`, which states it and the
argument behind it. Neither is restated here. It is also the one source of the
running change the reviewing role drives a plan against, read with `--for review`.

⛔ **This module runs no try-it step.** Which steps exercise a change is the
finishing role's reading of it. What is here is the part a carrier can hold:
whether a target is configured, standing it up from a tree at the change's head
and never a live one, and whether the run record the role wrote is complete
before the check is put. Stopping the stack is § 10's teardown, which the release
runs, so this module stops nothing.

Usage:
    try_it.py decide [--tree T --change C]    whether a target is configured, and what
                                              it is (exit 3 where none is); under none,
                                              for finish with T and C, the question
                                              `human_verification` is put with
    try_it.py start --tree T --head SHA       stand the target up from tree T, which is
                                              clean and at SHA, the change's head
    try_it.py form                            the run record's format and fields
    try_it.py check --file F --tree T         hold a run record to § 53, and print the
                                              comment the change carries and the
                                              question the person is asked, whose facts
                                              stand alone under `facts` for the merge
                                              offer (`merge_offer.py`). Both may carry a
                                              value the record withholds from the change,
                                              so they are for the session alone; the
                                              comment is what is published
    try_it.py --self-test                     plant each refused shape and assert it

`decide` and `start` take `--for finish|review` (default `finish`): the role the
answer is worded for. The reviewing role reads `--for review`.

Exit status: 0 the answer was produced, 1 the record, the tree or the target was
refused or the target did not come up, 2 the configuration or the file could not
be read, 3 no target is configured, from every subcommand.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
from collections.abc import Callable
from typing import TYPE_CHECKING, Protocol
from urllib.parse import quote, quote_plus, unquote, unquote_plus

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import config as reader  # noqa: E402 -- the one reader, never a second parser

if TYPE_CHECKING:
    import _planted_configs as planted_configs

NONE = reader.TRY_IT_NONE
READ = "read"
WRITE = "write"
VISUAL = "visual"
SHA = re.compile(r"^[0-9a-f]{40}$")
SUBCOMMANDS: tuple[str, ...] = ("decide", "start", "form", "check")
# The two roles that stand a change up: the finishing role before `human_verification`, and
# the reviewing role driving the change's plan (§ 53). Only the wording of an answer differs.
FINISH = "finish"
REVIEW = "review"
ROLES: tuple[str, ...] = (FINISH, REVIEW)
START_SECONDS = 900
ADDRESSES_SECONDS = 10
TAIL_LINES = 20
# The first line of the comment a run writes onto the change, naming the whole head it ran at.
# ⛔ This module's own, written by `_render` and read by `run_heads`: the merge guard and the
# merge ask read a run off the change through it, so a note written by hand is no run (§ 53).
RUN_MARKER = "<!-- mjolnir:try-it-run {head} -->"
RUN_MARKER_LINE = re.compile(r"^<!-- mjolnir:try-it-run (?P<head>[0-9a-f]{40}) -->$")

RUN_ASK = "Does the change work on the running stack as these steps say?"
UNSTARTED_ASK = "Have you verified the change yourself, by whatever means you stand it up?"
DIALOG_CHARS = 1900
STEPS_BEFORE = "The steps and the addresses are in the message before this question."
RUNNING_BEFORE = ("No target is configured, so the procedure stood nothing up. What is running is in the "
                  "message before this question.")

# The run record's form. ⛔ Each field's meaning is § 53's; what is written here
# is only the spelling a role writes and this module reads.
FORM: reader.Block = {
    "change": "the change's address on the host, as the ask names it",
    "head": "the full commit the target was started from, which is the change's head",
    "target": "the configured target's name",
    "started": "{command, exit}: what `start` ran and how it exited",
    "steps": "a list, one entry per step run or meant to be run: the project's own steps as "
    "`start` lists them, each address the tree's, kind, command and expected answer unchanged, "
    "then this change's own",
    "only_reads_because": "where every step is a read: why the change has nothing else to "
    "try. Refused beside any step that is not a read",
}
STEP_FORM: reader.Block = {
    "name": "the step, in a few words; unique in the record",
    "kind": "one of the kinds § 53's surface states for a step",
    "command": "the whole command a person runs to repeat it",
    "expected": "what a working change answers",
    "ran": "true where it ran against the running target, false where it could not",
    "observed": "ran only: what the running target answered",
    "restored": "a write that ran: how the data it changed was returned, and what that answered",
    "not_run_because": "not run only: why",
    "design": "a visual step: a list of {page, width, frame}, one for each page read at a width, "
    "the page at one of the tree's addresses and the frame it is read against",
    "no_design_because": "a visual step with no design source: why none exists",
    "ran_by": "ran by another route than `command`: that route. Absent states that the step was "
    "run by `command` as the person is given it",
    "withheld": "a list of {placeholder, value, because}, one for each value the change may not "
    "carry: the text standing in `command` for it, the real value, and why it is withheld. Every "
    "other field writes the placeholder",
}
DESIGN_PAIR = ("page", "width", "frame")
WITHHELD = ("placeholder", "value", "because")
REQUIRED = ("change", "head", "target", "started", "steps")
STEP_REQUIRED = ("name", "kind", "command", "expected", "ran")


class Reads(Protocol):
    """What the reading of a target needs of a configuration: one dotted key at a time."""

    def get(self, path: str, default: reader.Value = None) -> reader.Value: ...


class TryItError(Exception):
    """A target, a tree or a run record § 53 refuses, named so the role can fix it."""


class NotConfigured(TryItError):
    """No target is configured, which every subcommand answers with exit 3 (§ 53)."""


def step_kinds() -> list[str]:
    """The kinds a step may be, read off the surface: the reader's vocabulary, never a copy."""
    with reader.open_surface(reader.SURFACE) as handle:
        facts = reader.surface_facts(handle.read())
    return reader.vocabulary(facts, f"{reader.TRY_IT_STEPS}.kind", "a try-it step's kind")


# --- the configured target --------------------------------------------------


def target(resolved: Reads) -> str | None:
    """The configured target's name, or None where the project states none (§ 53)."""
    stated = resolved.get(reader.TRY_IT_TARGET)
    return stated if isinstance(stated, str) and stated != NONE else None


def run_heads(comments: list[str]) -> list[str]:
    """The head of each run written onto a change, oldest first, read off `RUN_MARKER`.

    ⛔ Only a comment whose first line is the marker counts: a `### Try-it run at` heading
    written by hand, or a marker naming a short head, is no run of this carrier's.
    """
    heads: list[str] = []
    for body in comments:
        first = body.lstrip().split("\n", 1)[0].strip()
        found = RUN_MARKER_LINE.match(first)
        if found:
            heads.append(found.group("head"))
    return heads


def decide(
    resolved: reader.Config, role: str = FINISH, tree: str | None = None,
    change: str | None = None,
) -> reader.Block:
    """Whether a target is configured, and everything a run of it reads, worded for `role`.

    Under `none`, for the finishing role given the item's tree and the change, the answer also
    carries the `human_verification` question § 53's `none` arm states, read off § 10's
    `resources_running` and composed here so the role passes it on rather than wording it.
    """
    name = target(resolved)
    if name is None:
        if role == REVIEW:
            return {"configured": False, "reason": (
                "`try_it.target` is `none`, so the project states no source for a running "
                "change: a plan item that needs one is not run, and is reported under review "
                "step 10 with `try_it.target` named as what would make it runnable. ⛔ Never a "
                "launch this role composes, on the host's ports or another tree's services and "
                "data (§ 53 → The running change a review drives its plan against)."
            )}
        answer: reader.Block = {"configured": False, "reason": (
            "`try_it.target` is `none`, so no target is configured: the finishing role composes "
            "no launch and stops or starts nothing to stand the change up. The merge offer "
            "carries the `facts` of this answer, or points at them in the message before it where "
            "they are too long; its `question` is for `human_verification` put "
            "alone, passed on as printed (§ 53)."
        )}
        if not tree or not change:
            answer["reason"] = reader.as_text(answer["reason"]) + (
                " ⛔ No question was composed: `--tree` and `--change` name the item's tree and "
                "the change, and both are needed for it."
            )
            return answer
        answer.update(_unconfigured_question(resolved, tree, change))
        return answer
    addresses = resolved.get(reader.TRY_IT_ADDRESSES)
    return {
        "configured": True,
        "target": name,
        "services": [dict(one) for one in reader.as_blocks(resolved.get(reader.TRY_IT_SERVICES))],
        "steps": [dict(one) for one in reader.as_blocks(resolved.get(reader.TRY_IT_STEPS))],
        "addresses": addresses if isinstance(addresses, str) else None,
        "addresses_read": (
            f"per tree, by `{addresses}` told the tree in MJOLNIR_TREE: `start` and `check` "
            "name the tree's own (§ 53)."
            if isinstance(addresses, str)
            else "as each service states it, whatever tree runs (§ 53)."
        ),
        "reason": (
            f"`try_it.target` is `{name}`, so the reviewing role starts it from the item's "
            "tree at the change's head and drives its plan against that running copy alone "
            "(§ 53 → The running change a review drives its plan against)."
            if role == REVIEW
            else f"`try_it.target` is `{name}`, so the finishing role stands it up from the "
            "item's tree, runs every step against it and writes the run onto the change before "
            "`human_verification` is put (§ 53)."
        ),
    }


def dialog_length(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def whole_or(text: str, line: str, room: int) -> str:
    return text if dialog_length(text) <= room else line


def _asked(change: str, facts: list[str], line: str, ask: str) -> str:
    room = DIALOG_CHARS - dialog_length(ask) - 2
    pointed = f"The change: {change}.\n\n{line}"
    return "\n".join([whole_or("\n".join(facts), pointed, room), "", ask])


def _unconfigured_question(resolved: reader.Config, tree: str, change: str) -> reader.Block:
    """`listing`, `running`, `facts` and `question` for `human_verification` under `none` (§ 53).

    What is running is read through § 10's `resources_running`, never assumed: unstated reads
    `unread`, a listing that fails or runs late reads `unanswered` with why. Nothing is started
    or stopped here; the listing is the project's own read.
    """
    import claim  # noqa: PLC0415 -- the one reader of the listing, needed on this arm alone

    command = resolved.get("branch_model.resources_running")
    here = os.path.realpath(tree)
    running: list[reader.Value] = []
    why: str | None = None
    unread_lines: list[str] = []
    if not isinstance(command, str) or not command.strip():
        listing = "unread"
    else:
        try:
            pairs, unread_lines, why = claim.resources_listed(
                tree, command, claim.RESOURCE_UP_SECONDS)
        except claim.ClaimError as error:
            pairs, why = [], " ".join(str(error).split())
        listing = "unanswered" if why is not None else READ
        for at, resource in pairs:
            this_tree = at == here or at.startswith(here + os.sep)
            running.append({"tree": at, "resource": resource, "this_tree": this_tree})
    facts = [
        "No target is configured (`try_it.target: none`), so the procedure stands "
        "nothing up for this change, and stops or starts nothing to.",
        "",
    ]
    if listing == "unread":
        facts.append(
            "What is running: unread, since the project states no "
            "`branch_model.resources_running` listing. Whatever an address you open serves was "
            "not read by the procedure."
        )
    elif listing == "unanswered":
        facts.append(f"What is running: unanswered, the `resources_running` listing {why}.")
    elif not running:
        facts.append(
            "What is running: the `resources_running` listing names nothing, for this "
            "change's tree or any other."
        )
    else:
        facts.append("What is running, by the `resources_running` listing:")
        for one in reader.as_blocks(running):
            whose = "this item's tree" if one["this_tree"] else "another tree, not this change"
            facts.append(f"- {one['resource']}: from {one['tree']} ({whose})")
        if not any(one["this_tree"] for one in reader.as_blocks(running)):
            facts.append("Nothing listed serves this change.")
    if unread_lines:
        facts.append("Lines the listing printed naming no tree: " + "; ".join(unread_lines))
    facts += [
        "",
        "Setting `try_it.target` to a § 33 target is what would make the change runnable here.",
        f"The change: {change}.",
    ]
    return {
        "listing": listing,
        "running": running,
        "facts": "\n".join(facts),
        "question": _asked(change, facts, RUNNING_BEFORE, UNSTARTED_ASK),
    }


def _refuse_unstartable(answer: reader.Block) -> None:
    """A resolved target this carrier may not start: live, not a command, or not fully stated."""
    target = answer.get("target")
    if answer.get("not_live") is not True:
        raise TryItError(
            f"the target `{target}` is live, so it is never started to exercise a change (§ 53)."
        )
    if answer.get("reached_by") != "command":
        raise TryItError(
            f"the target `{target}` is reached by `{answer.get('reached_by')}`, which stands "
            "nothing up in the tree (§ 53)."
        )
    if answer.get("background") is not None:
        raise TryItError(
            f"the target `{target}` states a `background` run, and a start waits for a command "
            "that returns once the stack is up (§ 53)."
        )
    for condition in reader.as_blocks(answer.get("tree")):
        if condition.get("holds") in ("deploy", "both") and condition.get("condition") != "clean":
            raise TryItError(
                f"the target `{target}` holds its tree to `{condition.get('condition')}`, and the "
                "start stands in the item's tree, clean and at the change's head (§ 53)."
            )
    if answer.get("grouping_unhanded"):
        raise TryItError(
            f"the target `{target}` places a grouping value this run has none of (§ 33), so its "
            "command cannot be run as stated."
        )


def _invocation(resolved: reader.Config, decided: reader.Block, tree: str) -> reader.Block:
    """The target's command as a run would invoke it, moved from the checkout into `tree`.

    ⛔ A live target is refused here as well as at the load, since this is the
    call that starts something: the reader's refusal is what keeps a
    configuration out, and this one is what keeps a run out.
    """
    answer = resolved.deploy_target(reader.as_text(decided["target"]))
    _refuse_unstartable(answer)
    name = answer.get(reader.DEPLOY_CODE_ROOT)
    view = resolved.root(name) if isinstance(name, str) else resolved.only_root
    relative = os.path.relpath(reader.as_text(answer["runs_at"]), view.code_root)
    if relative.split(os.sep)[0] == "..":
        raise TryItError(
            f"the target's command runs at `{answer['runs_at']}`, outside its code root, so no "
            "path inside the item's tree answers for it (§ 53)."
        )
    return {"command": reader.as_text(answer["command"]),
            "runs_at": os.path.normpath(os.path.join(tree, relative))}


# --- the tree ---------------------------------------------------------------


def _git(tree: str, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", tree, *args], capture_output=True, text=True, check=False
    )
    if done.returncode != 0:
        raise TryItError(
            f"`git {' '.join(args)}` failed in `{tree}`: {done.stderr.strip() or done.returncode}"
        )
    return done.stdout


def tree_head(tree: str) -> str:
    return _git(tree, "rev-parse", "HEAD").strip()


def _at_head(tree: str, head: str) -> None:
    """The tree is clean and at `head`, so what is started is built from the change."""
    if not SHA.match(head):
        raise TryItError(f"the head `{head}` is not a full commit; it is the change's head (§ 53).")
    actual = tree_head(tree)
    if actual != head:
        raise TryItError(
            f"the tree `{tree}` is at {actual}, not at the change's head {head}, so what would "
            "run is not what the person is asked about (§ 53). Push, or check the head out."
        )
    # Untracked files count: a source file never committed is built into the stack as
    # readily as an edited one, and § 33's `clean` reads them the same way.
    dirty = _git(tree, "status", "--porcelain", "--untracked-files=normal").strip()
    if dirty:
        raise TryItError(
            f"the tree `{tree}` carries changes its head does not, so what would run is not "
            f"the change (§ 53):\n{dirty}"
        )


def _run(command: str, cwd: str, seconds: int, variables: dict[str, str]) -> reader.Block:
    """Run one command, its output to files: a stack it leaves running holds a pipe open."""
    environment = {**os.environ, **variables}
    with tempfile.TemporaryFile() as output:
        try:
            done = subprocess.run(
                command, shell=True, cwd=cwd, env=environment, stdout=output,
                stderr=subprocess.STDOUT, timeout=seconds, start_new_session=True, check=False,
            )
            code: int | None = done.returncode
        except subprocess.TimeoutExpired:
            code = None
        output.seek(0)
        printed = output.read().decode("utf-8", "replace")
    return {"command": command, "runs_at": cwd, "exit": code,
            "tail": [*(line for line in printed.splitlines()[-TAIL_LINES:])]}


def _mechanism_present(runs_at: str) -> None:
    """The directory the target runs in exists in the tree: a branch cut from a ref older than
    the project's run mechanism carries none, which is a launch this tree cannot take (§ 53)."""
    if not os.path.isdir(runs_at):
        raise TryItError(
            f"the directory `{runs_at}` is not in the tree, so the target's mechanism is absent "
            "on this branch: it is a launch this tree cannot take, runnable once the branch "
            "carries what the target runs (§ 53)."
        )


def main_checkout(tree: str) -> str:
    """The repository's main checkout, which git lists first, whichever tree `tree` is."""
    for line in _git(tree, "worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            return line[len("worktree "):]
    raise TryItError(f"the main checkout of `{tree}` could not be read.")


def tree_services(decided: reader.Block, tree: str) -> list[reader.Block]:
    """Each service at the address it answers on for `tree`.

    ⛔ Where `try_it.addresses` is stated it is the one source: run at the main
    checkout, told the tree, as § 10's commands are. Anything but one well-formed
    line for every service is refused, so no address is read as some tree's by
    default (§ 53 → The address a tree's stack answers on).
    """
    services = [dict(one) for one in reader.as_blocks(decided.get("services"))]
    command = decided.get("addresses")
    if not isinstance(command, str):
        return services
    tree = os.path.realpath(tree)
    at = main_checkout(tree)
    try:
        done = subprocess.run(
            command, shell=True, cwd=at, env={**os.environ, "MJOLNIR_TREE": tree},
            capture_output=True, text=True, timeout=ADDRESSES_SECONDS, check=False,
        )
    except subprocess.TimeoutExpired:
        raise TryItError(
            f"`try_it.addresses` (`{command}`) did not return within {ADDRESSES_SECONDS} "
            f"seconds for the tree `{tree}`, so no address is known for it (§ 53)."
        ) from None
    if done.returncode != 0:
        tail = (done.stderr or done.stdout).strip().splitlines()[-TAIL_LINES:]
        raise TryItError(
            f"`try_it.addresses` (`{command}`) exited {done.returncode} for the tree `{tree}`, "
            f"so no address is known for it (§ 53): {' / '.join(tail) or 'nothing printed'}"
        )
    names = [reader.as_text(one["name"]) for one in services]
    read: dict[str, str] = {}
    for line in done.stdout.splitlines():
        if not line.strip():
            continue
        name, tab, address = line.partition("\t")
        if not tab or not name.strip() or not address.strip():
            raise TryItError(
                f"`try_it.addresses` printed {line!r}, which is not a service's name, a tab and "
                "its address (§ 53)."
            )
        if name.strip() not in names:
            raise TryItError(
                f"`try_it.addresses` printed an address for {name.strip()!r}, which "
                f"`try_it.services` does not name; it names {', '.join(names)} (§ 53)."
            )
        read[name.strip()] = address.strip()
    missing = [name for name in names if name not in read]
    if missing:
        raise TryItError(
            f"`try_it.addresses` printed no address for {', '.join(missing)} for the tree "
            f"`{tree}`, so the ask could not say where it runs (§ 53)."
        )
    return [{**one, "address": read[reader.as_text(one["name"])]} for one in services]


def placed(command: str, services: list[reader.Block]) -> str:
    """A standing step's command with each `{address:<service>}` replaced by its address."""
    at = {reader.as_text(one["name"]): reader.as_text(one.get("address", "")) for one in services}
    def swap(found: re.Match[str]) -> str:
        return at.get(found.group(1), found.group(0))

    return reader.TRY_IT_ADDRESS_PLACEHOLDER.sub(swap, command)


def start(resolved: reader.Config, tree: str, head: str, role: str = FINISH) -> reader.Block:
    decided = decide(resolved, role)
    if not decided["configured"]:
        raise NotConfigured(reader.as_text(decided["reason"]))
    tree = os.path.realpath(tree)
    _at_head(tree, head)
    invocation = _invocation(resolved, decided, tree)
    _mechanism_present(reader.as_text(invocation["runs_at"]))
    ran = _run(reader.as_text(invocation["command"]), reader.as_text(invocation["runs_at"]),
               START_SECONDS, {"MJOLNIR_TREE": tree})
    started = ran["exit"] == 0
    # The tree's addresses are read once the stack is up, so a project reading its ports off
    # what it started answers the same as one deriving them from the tree (§ 53).
    services = (tree_services(decided, tree) if started
                else [dict(one) for one in reader.as_blocks(decided["services"])])
    listed: list[reader.Value] = [*services]
    standing: list[reader.Value] = [
        {**one, "command": placed(reader.as_text(one["command"]), services)}
        for one in reader.as_blocks(decided["steps"])
    ]
    if started:
        reason = (
            "the target is up; drive the change's plan against it and nothing else (§ 53)."
            if role == REVIEW
            else "the target is up; run every step against it and record the run (§ 53)."
        )
    elif role == REVIEW:
        reason = (
            "the target did not come up from this tree, which is a launch this tree cannot "
            "take: no plan item needing the running change is run, and each is reported under "
            "review step 10 with this exit and tail and what would make it runnable. What the "
            "start left running is the teardown's, which the release runs (§ 53)."
        )
    else:
        reason = (
            "the target did not come up, which is a stop: no step ran, so the check is "
            "not put. Name this exit and tail in the reply; what the start left running is the "
            "teardown's, which the release runs (§ 53)."
        )
    return {
        "started": started,
        "target": decided["target"],
        "head": head,
        **ran,
        "services": listed,
        "steps": standing,
        "reason": reason,
    }


# --- the run record ---------------------------------------------------------


def _text(block: reader.Block, key: str, where: str) -> str:
    value = block.get(key)
    if not isinstance(value, str) or not value.strip():
        raise TryItError(f"{where}`{key}` is {value!r}; it is required text (§ 53).")
    return value.strip()


# --- a value left to fill in, and a value withheld --------------------------

# ⛔ A value left to fill in, as `placeholders` reads it: `<the contact>`, `[the contact]`,
# `{your token}`, `YOUR_TOKEN`. What each lookaround keeps out is a heredoc, a regular
# expression's named group, a process substitution and a redirection. A letter is one of any
# script, since a record is written in the project's own language.
ANGLE = re.compile(
    r"(?<!<)(?<!\(\?)(?<!\(\?P)(?<!\\k)(?<!\\g)"
    r"<(?P<inner>(?=[^<>]*[^\W\d_])[^\W_]"
    r"(?:[^<>\n=&|;\"$`@]*[^<>\n=&|;\"$`@\s/]|[\w-]*(?:\|[\w-]+)+)?)>"
    r"(?![A-Za-z0-9>(]|&\d)"
)
WORDED = re.compile(r"[\[{](?i:the|your|an|their|some|my)\s[^\[\]{}\n]*[\]}]")
STAND_IN = re.compile(
    r"(?<![\w$%-])(?<!\$\{)(?:YOUR[_-][A-Z0-9][A-Z0-9_-]*|CHANGE_?ME|REPLACE_?ME)(?![\w=-])"
)
VOID_TAGS = frozenset("area base br col embed hr img input link meta source track wbr".split())
# A page's elements, which a search looks for whole: `grep "<title>"` leaves nothing to fill in.
PAGE_TAGS = VOID_TAGS | frozenset(
    "a article aside b body button canvas code dd div dl dt em fieldset footer form h1 h2 h3 h4 "
    "h5 h6 head header html i iframe label li main nav ol option p pre script section select "
    "span strong style svg table tbody td textarea tfoot th thead title tr u ul video".split()
)
# A search with its pattern's quote still open, read quote by quote: a bar inside one is no pipe.
SEARCHED = re.compile(
    r"\b(?:e?grep|rg|ack|ag|sed|awk)\b(?:[^|\"']|\"[^\"]*\"|'[^']*')*(?:\"[^\"]*|'[^']*)$"
)
OPEN_QUOTE = re.compile(r"^(?:[^\"']|\"[^\"]*\"|'[^']*')*(?:\"[^\"]*|'[^']*)$")
WITHHELD_LABEL = "Withheld from the change, so it stays in this session:"
WITHHELD_ON_CHANGE = "Withheld from this page, and given to the person in the session:"
SHORT_VALUE = 4
# Scripts written with no space between words: Thai, Lao, Tibetan, Burmese, Khmer, and from
# U+2E80 on Chinese, Japanese and Korean.
UNSPACED = re.compile("[\u0e00-\u109f\u1780-\u17ff\u2e80-\U0010ffff]")


def placeholders(command: str) -> list[str]:
    """Each value `command` leaves to fill in, in the order it stands there (§ 53).

    ⚠️ What a text alone cannot settle is read one way and said here. `sort <in> out` reads as a
    placeholder, so a redirection is written with a space after `<`. `<file.json> target` and
    `<in 2> err` read as redirections. A page's element quoted in a search is what is searched
    for. `{contact}` alone is not read, since awk, jq and brace expansion write it, and neither
    is a variable nothing set.
    """
    return [text for _, _, text in _left(command)]


def _left(command: str) -> list[tuple[int, int, str]]:
    """`placeholders`, each with where it starts and ends."""
    found = [one for pattern in (WORDED, STAND_IN, reader.TRY_IT_ADDRESS_PLACEHOLDER)
             for one in pattern.finditer(command)]
    found += [one for one in ANGLE.finditer(command) if not _no_placeholder(command, one)]
    return sorted({(one.start(), one.end(), one.group()) for one in found})


def _no_placeholder(command: str, found: re.Match[str]) -> bool:
    """Whether an angle-bracketed text is an address, markup, a type's parameters or files."""
    inner: str = found.group("inner")
    before, after = command[:found.start()], command[found.end():]
    first = inner.split()[0]
    if "://" in inner:
        return True
    if f"</{first}>" in command or (first.lower() in VOID_TAGS and "</" in command):
        return True
    if inner.lower() in PAGE_TAGS and SEARCHED.search(before):
        return True
    if re.search(r"(?<!\w)[A-Z]\w+$", before) and re.fullmatch(r"\w+(?:\s*,\s*\w+)*", inner):
        return True
    into_a_file = re.match(r"\s+[^\s<]|[^\s<\"')\]}]", after) is not None
    if re.search(r"\s\d$", inner):
        return into_a_file and not OPEN_QUOTE.match(before)
    return bool(into_a_file and re.search(r"\.\w{1,5}$", first)
                and re.search(r"(?:^|[\s\d])$", before))


def _any_of(texts: list[str]) -> re.Pattern[str]:
    """One pattern finding any of `texts`, the longest first, so none is read inside another."""
    return re.compile("|".join(re.escape(one) for one in sorted(texts, key=len, reverse=True)))


def _marks(step: reader.Block) -> list[str]:
    """The placeholders of the values a step withholds."""
    return [reader.as_text(one["placeholder"]) for one in reader.as_blocks(step.get("withheld"))]


def _withheld(step: reader.Block, where: str) -> None:
    """Hold `withheld` to its form. ⛔ No refusal here prints a value: a refusal is quoted on."""
    if "withheld" not in step:
        return
    entries = step["withheld"]
    if not isinstance(entries, list) or not entries:
        raise TryItError(f"{where}`withheld` is not a list naming a value; a step that withholds "
                         "none leaves the field out (§ 53).")
    command = reader.as_text(step["command"])
    named: list[str] = []
    for index, entry in enumerate(entries):
        at = f"{where}withheld[{index}]"
        if not isinstance(entry, dict) or set(entry) != set(WITHHELD):
            raise TryItError(f"{at} is not a mapping of exactly {', '.join(WITHHELD)} (§ 53).")
        for key in WITHHELD:
            held = entry[key]
            if not isinstance(held, str) or not held.strip():
                raise TryItError(f"{at}.`{key}` is not text; it is required (§ 53).")
        placeholder = reader.as_text(entry["placeholder"])
        if placeholder not in command:
            raise TryItError(f"{at}.`placeholder` is {placeholder!r}, which does not stand in "
                             "`command`, so nothing says where the value goes (§ 53).")
        if placeholder in named:
            raise TryItError(f"{at}.`placeholder` repeats {placeholder!r}; one placeholder stands "
                             "for one value in a step (§ 53).")
        named.append(placeholder)
        value = reader.as_text(entry["value"])
        if carried(placeholder, value):
            raise TryItError(f"{at}.`placeholder` holds the value it stands for, and the change "
                             "shows the placeholder (§ 53).")
        if placeholder in value or placeholders(value):
            raise TryItError(f"{at}.`value`, for {placeholder!r}, is itself left to fill in; it is "
                             "the real value the person types (§ 53).")


def _nothing_left(step: reader.Block, where: str) -> None:
    """Refuse a command holding a value left to fill in that the step does not withhold."""
    command, marks = reader.as_text(step["command"]), _marks(step)
    covered = [one.span() for one in _any_of(marks).finditer(command)] if marks else []
    for start_at, end_at, left in _left(command):
        if not any(low <= start_at and end_at <= high for low, high in covered):
            raise TryItError(
                f"{where}`command` of step {step['name']!r} leaves {left} to fill in, so nobody "
                "can run it as written. Write the real value, or name it under `withheld` with "
                "why the change may not carry it. A redirection is written with a space after "
                "`<` (§ 53)."
            )


def _filled(step: reader.Block) -> reader.Block:
    """The step with each withheld value in its placeholder's place, for the session alone.

    One pass over each text, the longest placeholder first, so a value is never filled again.
    """
    values = {reader.as_text(one["placeholder"]): reader.as_text(one["value"])
              for one in reader.as_blocks(step.get("withheld"))}
    if not values:
        return step
    any_of = _any_of(list(values))

    def value(one: re.Match[str]) -> str:
        return values[one.group()]

    return _each_text(step, lambda text: any_of.sub(value, text))


def _marked(text: str, marks: list[str]) -> str:
    """`text` as the page shows it: a placeholder outside a code span is put in one, since the
    host drops a bare `<the contact>` as a tag it does not know."""
    if not marks:
        return text
    any_of = _any_of(marks)
    parts: list[str] = re.split(r"(`[^`]*`)", text)
    return "".join(part if part.startswith("`") else any_of.sub(r"`\g<0>`", part)
                   for part in parts)


def _shown(step: reader.Block) -> reader.Block:
    """The step as the page shows it. A command is in a code span already."""
    marks = _marks(step)
    return {**_each_text(step, lambda text: _marked(text, marks)), "command": step["command"]}


def _each_text(step: reader.Block, change: Callable[[str], str]) -> reader.Block:
    """`step` with `change` made to each of its texts, design pairs included, `withheld` as is."""
    out: reader.Block = {}
    for key, value in step.items():
        if key == "design":
            pairs: list[reader.Value] = [_each_text(pair, change)
                                         for pair in reader.as_blocks(value)]
            out[key] = pairs
        elif isinstance(value, str) and key != "kind":
            out[key] = change(value)
        else:
            out[key] = value
    return out


def _folded(text: str) -> str:
    plain = unicodedata.normalize("NFKC", text.replace("\\|", "|"))
    return " ".join(plain.split()).casefold()


def _unescaped(text: str) -> str:
    """`text` with a JSON text's escapes read back."""
    def letter(one: re.Match[str]) -> str:
        read: object = json.loads(f'"{one.group()}"')
        return str(read)

    letters = re.sub(r"(?:\\u[0-9a-fA-F]{4})+", letter, text)
    return re.sub(r'\\(["\\/])', r"\1", letters)


def _readings(text: str) -> list[str]:
    """`text` as written, and as an address, a JSON text or markup would be read back."""
    every = html.unescape(unquote(_unescaped(text)))
    return [_folded(one) for one in (text, unquote(text), unquote_plus(text), _unescaped(text),
                                     html.unescape(text), every)]


def _value_pattern(held: str) -> re.Pattern[str]:
    """`held`, a value. A short one is found only where no letter, or no digit, runs on from it,
    or it would be read inside other words. A script with no spaces has no such edge."""
    if len(held) >= SHORT_VALUE or UNSPACED.search(held):
        return re.compile(re.escape(held), re.IGNORECASE)
    edge = [r"\d" if one.isdigit() else r"[^\W\d_]" for one in (held[0], held[-1])]
    return re.compile(rf"(?<!{edge[0]}){re.escape(held)}(?!{edge[1]})", re.IGNORECASE)


def _times(held: re.Pattern[str], text: str) -> int:
    found: list[str] = held.findall(text)
    return len(found)


def carried(text: str, value: str, beside: str = "") -> bool:
    """Whether `text` holds `value` more often than `beside` does, in any case, spacing or
    encoding. ⚠️ A part of it, or an inflected form, is not found."""
    held = _value_pattern(_folded(value))
    return any(_times(held, one) > _times(held, other)
               for one, other in zip(_readings(text), _readings(beside), strict=True))


def _holds_no_withheld(comment: str, steps: list[reader.Block], own: str = "") -> None:
    """⛔ Refuse a comment carrying a withheld value, by step and placeholder, never the value.

    `own` is the comment with nothing of the record in it, so a value that is also a word this
    carrier writes itself, such as the surname Page, is not read as a leak. Refused and not
    rewritten, so the record is what is fixed and no text changes unseen.
    """
    for n, step in enumerate(steps, 1):
        for one in reader.as_blocks(step.get("withheld")):
            if carried(comment, reader.as_text(one["value"]), own):
                raise TryItError(
                    f"the comment would carry the value step {n} withholds as "
                    f"{one['placeholder']}. Write the placeholder in its place in every field of "
                    "the record but `value` (§ 53)."
                )


BLANK = "-"


def _emptied(record: reader.Block) -> reader.Block:
    """The record with each of its texts blanked, so what is composed from it is this carrier's."""
    steps: list[reader.Value] = []
    for step in reader.as_blocks(record["steps"]):
        bare = _each_text(step, lambda _: BLANK)
        if "withheld" in step:
            bare["withheld"] = [{key: BLANK for key in WITHHELD} for _ in _marks(step)]
        steps.append(bare)
    return {**_each_text(record, lambda _: BLANK), "steps": steps}


def check(record: reader.Value, decided: reader.Block, tree: str) -> reader.Block:
    """Refuse a record § 53 refuses; otherwise the comment and the question.

    ⛔ A refusal is quoted on, so a withheld value a field of the record brought into one is
    shown there as its placeholder.
    """
    try:
        return _checked(record, decided, tree)
    except TryItError as error:
        steps = reader.as_blocks(record.get("steps")) if isinstance(record, dict) else []
        said = _unsaid(str(error), steps)
        if said == str(error):
            raise
        raise type(error)(said) from None


def _unsaid(refusal: str, steps: list[reader.Block]) -> str:
    """`refusal` with each withheld value shown as its placeholder.

    ⚠️ A number of under four characters is left, since a refusal counts steps with such numbers.
    """
    for step in steps:
        for one in reader.as_blocks(step.get("withheld")):
            value, mark = one.get("value"), one.get("placeholder")
            if not isinstance(value, str) or not value.strip():
                continue
            if value.strip().isdigit() and len(value.strip()) < SHORT_VALUE:
                continue
            shown = mark if isinstance(mark, str) and not carried(mark, value) else "…"
            literal = shown.replace("\\", r"\\")
            refusal = _value_pattern(value.strip()).sub(literal, refusal)
            if carried(refusal, value):
                return ("the record is refused, and the reason would repeat a value it withholds: "
                        "write the placeholder in its place in every field but `value`, and check "
                        "again (§ 53).")
    return refusal


def _checked(record: reader.Value, decided: reader.Block, tree: str) -> reader.Block:
    """What `check` answers, each refusal as it is first worded."""
    if not decided.get("configured"):
        raise NotConfigured(
            "no target is configured, so there is no run to record; put the check with the "
            "question `decide --for finish --tree --change` prints (§ 53)."
        )
    if not isinstance(record, dict):
        raise TryItError("the record is not a mapping of the fields `form` prints (§ 53).")
    for key in record:
        if key not in FORM:
            raise TryItError(f"`{key}` is not a field of the record; it carries {', '.join(FORM)}.")
    for key in REQUIRED:
        if key not in record:
            raise TryItError(f"`{key}` is missing; the record carries {', '.join(REQUIRED)} (§ 53).")
    change = _text(record, "change", "")
    head = _text(record, "head", "")
    if not SHA.match(head):
        raise TryItError(f"`head` is {head!r}, not a full commit (§ 53).")
    actual = tree_head(os.path.realpath(tree))
    if actual != head:
        raise TryItError(
            f"`head` is {head}, and the tree is at {actual}: the run is not of the change as it "
            "stands, so it is run again at its head (§ 53)."
        )
    if record["target"] != decided["target"]:
        raise TryItError(
            f"`target` is {record['target']!r}; the configured target is "
            f"{decided['target']!r} (§ 53)."
        )
    started = record["started"]
    if not isinstance(started, dict) or started.get("exit") != 0:
        raise TryItError(
            f"`started` is {started!r}; a target that did not start, exit 0, ran no step, so "
            "there is no run to hand over (§ 53)."
        )
    steps = record["steps"]
    if not isinstance(steps, list) or not steps:
        raise TryItError("`steps` is empty; the person would be handed nothing to repeat (§ 53).")
    kinds = step_kinds()
    services = tree_services(decided, tree)
    addresses = [reader.as_text(one["address"]) for one in services]
    seen: list[str] = []
    stated: dict[str, reader.Block] = {}
    for index, step in enumerate(steps):
        where = f"steps[{index}]."
        if not isinstance(step, dict):
            raise TryItError(f"steps[{index}] is not a mapping of the fields `form` prints.")
        for key in step:
            if key not in STEP_FORM:
                raise TryItError(f"{where}`{key}` is not a field of a step; it carries "
                                 f"{', '.join(STEP_FORM)}.")
        for key in STEP_REQUIRED:
            if key not in step:
                raise TryItError(f"{where}`{key}` is missing (§ 53).")
        name = _text(step, "name", where)
        if name in seen:
            raise TryItError(f"{where}`name` repeats {name!r}; a name answers for one step.")
        seen.append(name)
        stated[name] = step
        if step["kind"] not in kinds:
            raise TryItError(f"{where}`kind` is {step['kind']!r}; it is {' | '.join(kinds)}.")
        _text(step, "command", where)
        _text(step, "expected", where)
        ran = step["ran"]
        if ran is True:
            _text(step, "observed", where)
            if "not_run_because" in step:
                raise TryItError(f"{where}`not_run_because` is stated on a step that ran.")
            if step["kind"] == WRITE:
                _text(step, "restored", where)
            if "ran_by" in step and _text(step, "ran_by", where) == step["command"]:
                raise TryItError(f"{where}`ran_by` is the command itself; it names another route, "
                                 "and is left out where the command was run as given (§ 53).")
        elif ran is False:
            _text(step, "not_run_because", where)
            for key in ("observed", "restored", "ran_by"):
                if key in step:
                    raise TryItError(
                        f"{where}`{key}` is stated on a step that did not run, which reads as "
                        "a run that happened (§ 53)."
                    )
        else:
            raise TryItError(f"{where}`ran` is {ran!r}; it is true or false.")
        _visual(step, where, addresses)
        _withheld(step, where)
    for own in reader.as_blocks(decided.get("steps")):
        name = reader.as_text(own["name"])
        if name not in stated:
            raise TryItError(
                f"the project's own step {name!r} is not in the record; every run includes it "
                "(§ 53)."
            )
        own = {**own, "command": placed(reader.as_text(own["command"]), services)}
        for key in ("kind", "command", "expected"):
            if stated[name].get(key) != own.get(key):
                raise TryItError(
                    f"the project's own step {name!r} is recorded with {key} "
                    f"{stated[name].get(key)!r}, where the project states {own.get(key)!r}. A "
                    "standing step is run and handed over as stated (§ 53)."
                )
    for index, step in enumerate(reader.as_blocks(steps)):
        _nothing_left(step, f"steps[{index}].")
    # A visual step changes nothing, so it counts with the reads (§ 53).
    only_reads = all(step.get("kind") in (READ, VISUAL) for step in reader.as_blocks(steps))
    if only_reads:
        _text(record, "only_reads_because", "")
    elif "only_reads_because" in record:
        raise TryItError("`only_reads_because` is stated beside a step that is not a read.")
    resolved_services: list[reader.Value] = [*services]
    placed_at: reader.Block = {**decided, "services": resolved_services}
    answer = _render(change, head, record, placed_at)
    own = _render(change, head, _emptied(record), placed_at)
    _holds_no_withheld(reader.as_text(answer["comment"]), reader.as_blocks(steps),
                       reader.as_text(own["comment"]))
    return answer


def _visual(step: reader.Block, where: str, addresses: list[str]) -> None:
    """A visual step carries its design pairs or why there are none; no other step carries either.

    ⛔ Each page opens on one of the tree's addresses, so the frame is compared with the
    stack serving this change, and no page is read at one width twice (§ 53 → A visual
    change, and the design it is read against).
    """
    carried = [key for key in ("design", "no_design_because") if key in step]
    if step["kind"] != VISUAL:
        if carried:
            raise TryItError(
                f"{where}`{carried[0]}` is stated on a step of kind {step['kind']!r}; only a "
                f"`{VISUAL}` step is read against a design (§ 53)."
            )
        return
    if len(carried) != 1:
        raise TryItError(
            f"{where}a `{VISUAL}` step carries "
            + ("both `design` and `no_design_because`" if carried else "neither `design` nor "
               "`no_design_because`")
            + "; it carries the frames each page is read against, or why no design source "
            "exists (§ 53)."
        )
    if carried == ["no_design_because"]:
        _text(step, "no_design_because", where)
        return
    pairs = step["design"]
    if not isinstance(pairs, list) or not pairs:
        raise TryItError(f"{where}`design` is {pairs!r}; it lists each page at a width beside "
                         "its frame (§ 53).")
    paired: set[tuple[str, str]] = set()
    for index, pair in enumerate(pairs):
        at = f"{where}design[{index}]."
        if not isinstance(pair, dict):
            raise TryItError(f"{at[:-1]} is not a mapping of {', '.join(DESIGN_PAIR)} (§ 53).")
        for key in pair:
            if key not in DESIGN_PAIR:
                raise TryItError(f"{at}`{key}` is not a field of a pair; it carries "
                                 f"{', '.join(DESIGN_PAIR)}.")
        page = _text(pair, "page", at)
        _text(pair, "frame", at)
        width = pair.get("width")
        if isinstance(width, int) and not isinstance(width, bool) and width > 0:
            width = str(width)
        if not isinstance(width, str) or not width.strip():
            raise TryItError(f"{at}`width` is {width!r}; it is the width the page is read at "
                             "(§ 53).")
        if not any(_at_address(page, address) for address in addresses):
            raise TryItError(
                f"{at}`page` is {page!r}, at none of the tree's addresses "
                f"({', '.join(addresses)}), so the frame would be compared with a stack serving "
                "another change (§ 53)."
            )
        if (page, width.strip()) in paired:
            raise TryItError(f"{at}pairs {page!r} at {width} a second time; a page at a width is "
                             "read against one frame (§ 53).")
        paired.add((page, width.strip()))


def _cell(value: reader.Value) -> str:
    """One table cell: a line break or a pipe would end the cell or the row it is in."""
    return " ".join(reader.as_text(value).splitlines()).replace("|", "\\|")


UNREAD_ADDRESSES = ("as each service states them, not read for this tree: the project sets no "
                    "`try_it.addresses` (§ 53)")


def _route(step: reader.Block) -> str:
    """What is said beside an observation taken by another route than the command given."""
    return (f" (run by another route, not by this command: {step['ran_by']})"
            if "ran_by" in step else "")


def _withheld_lines(steps: list[reader.Block]) -> list[str]:
    """One line for each withheld value: its step, its placeholder and why. Never the value."""
    return [f"- step {n}, `{one['placeholder']}`: "
            + _marked(reader.as_text(one["because"]), _marks(step))
            for n, step in enumerate(steps, 1) for one in reader.as_blocks(step.get("withheld"))]


def _render(change: str, head: str, record: reader.Block, decided: reader.Block) -> reader.Block:
    """The comment, off the steps as recorded, and the question, off the steps filled in.

    ⛔ Only `question` and its `facts` carry a withheld value, so they are put in the session and
    posted nowhere.
    """
    recorded = reader.as_blocks(record["steps"])
    steps = [_shown(step) for step in recorded]
    given = [_filled(step) for step in recorded]
    withheld = _withheld_lines(recorded)
    other_route = [step for step in given if "ran_by" in step]
    not_run = [step for step in recorded if step["ran"] is False]
    where = [f"{one['name']}: {one['address']}" for one in reader.as_blocks(decided["services"])]
    # Where the project sets no `try_it.addresses`, nothing read this tree's own addresses: a tree
    # on another slot may run elsewhere, so the line says what it is rather than reading as the
    # tree's (§ 53).
    unread = "" if isinstance(decided.get("addresses"), str) else f" ({UNREAD_ADDRESSES})"
    lines = [
        RUN_MARKER.format(head=head),
        f"### Try-it run at {head[:12]}",
        "",
        f"Target `{decided['target']}`, started from the item's tree at `{head}`.",
        *([] if not unread else ["", f"Addresses{unread}."]),
        "",
        "| Step | Kind | Ran | Observed |",
        "|---|---|---|---|",
    ]
    for step in steps:
        observed = (
            reader.as_text(step["observed"])
            + (f" (restored: {step['restored']})" if step.get("restored") else "")
            + _route(step)
            if step["ran"]
            else f"not run: {step['not_run_because']}"
        )
        lines.append(
            f"| {_cell(step['name'])} | {_cell(step['kind'])} | {'yes' if step['ran'] else 'no'} "
            f"| {_cell(observed)} |"
        )
    if record.get("only_reads_because"):
        marks = [mark for step in recorded for mark in _marks(step)]
        why = _marked(reader.as_text(record["only_reads_because"]), marks)
        lines += ["", f"Every step is a read: {why}"]
    compare = _design_lines(steps)
    if compare:
        lines += ["", "Each page beside the design frame it is read against:", ""]
        lines += [f"- {line}" for line in compare]
    lines += ["", "Steps for a person to repeat:", ""]
    lines += [f"{n}. {step['name']}: `{step['command']}` (expected: {step['expected']})"
              for n, step in enumerate(steps, 1)]
    if withheld:
        lines += ["", WITHHELD_ON_CHANGE, "", *withheld]
    # ⛔ In lines and grouped, the ask last and alone (§ 8, a question laid out in lines): what
    # runs, then the steps under their one label, a blank line between the groups.
    facts = [
        f"The change: {change}.",
        "Running at: " + "; ".join(where) + unread + ".",
        "",
        "Repeat these steps; the procedure's own run observed what follows each:",
    ]
    for n, step in enumerate(given, 1):
        seen = (f"observed: {step['observed']}{_route(step)}" if step["ran"]
                else f"NOT RUN by the procedure: {step['not_run_because']}")
        facts.append(f"{n}. {step['name']}: {step['command']} -- expected {step['expected']}; "
                     f"{seen}")
    if compare:
        facts += ["", DESIGN_LABEL, *_design_lines(given)]
    if withheld:
        facts += ["", WITHHELD_LABEL, *withheld]
    if other_route:
        facts += [
            "",
            f"{len(other_route)} of {len(steps)} step(s) were run by another route, so the "
            "command given was not itself run by the procedure: "
            + ", ".join(reader.as_text(step["name"]) for step in other_route) + ".",
        ]
    if not_run:
        facts += [
            "",
            f"{len(not_run)} of {len(steps)} step(s) were not exercised by the procedure: "
            + ", ".join(reader.as_text(step["name"]) for step in given if not step["ran"]) + ".",
        ]
    pointed = STEPS_BEFORE + ("" if not not_run else (
        f"\nNot every step was run: {len(not_run)} of {len(steps)} were left out by the procedure, and "
        "that message says which and why."))
    answer: reader.Block = {
        "all_run": not not_run,
        "not_run": [step["name"] for step in not_run],
        "comment": "\n".join(lines),
        "facts": "\n".join(facts),
        "pointed": pointed,
        "question": _asked(change, facts, pointed, RUN_ASK),
    }
    if withheld:
        answer["withheld"] = [
            {"step": step["name"], "placeholder": one["placeholder"], "because": one["because"]}
            for step in recorded for one in reader.as_blocks(step.get("withheld"))
        ]
    if other_route:
        answer["ran_by_other_route"] = [step["name"] for step in recorded if "ran_by" in step]
    return answer


def _at_address(page: str, address: str) -> bool:
    """`page` is `address` or under it: a port or a path continuing past the address is another."""
    base = address.rstrip("/")
    return page == base or page[len(base):len(base) + 1] in ("/", "?", "#") and page.startswith(base)


DESIGN_LABEL = "Open each page beside the design frame it is read against:"


def _design_lines(steps: list[reader.Block]) -> list[str]:
    """One line per page at a width with its frame, and one per visual step with no design."""
    out: list[str] = []
    for step in steps:
        if step.get("kind") != VISUAL:
            continue
        if "no_design_because" in step:
            out.append(f"{step['name']}: no design source: {step['no_design_because']}")
            continue
        for pair in reader.as_blocks(step.get("design")):
            out.append(f"{pair['page']} at {pair['width']} <-> {pair['frame']}")
    return out


def form() -> reader.Block:
    return {
        "format": "JSON, one mapping of the fields below",
        "fields": dict(FORM),
        "step": dict(STEP_FORM),
    }


# --- the invocation ---------------------------------------------------------


def _exit_for(error: TryItError) -> int:
    """3 where no target is configured, from every subcommand; 1 for any other refusal."""
    return 3 if isinstance(error, NotConfigured) else 1


def _arg(args: argparse.Namespace, name: str) -> str | None:
    given: object = getattr(args, name, None)
    return given if isinstance(given, str) else None


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("command", nargs="?", choices=SUBCOMMANDS)
    parser.add_argument("--tree")
    parser.add_argument("--head")
    parser.add_argument("--file")
    parser.add_argument("--change")
    parser.add_argument("--for", dest="role", choices=ROLES, default=FINISH)
    parser.add_argument("--skills-root", default=".")
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)
    self_testing: object = args.self_test
    if self_testing:
        return self_test()
    command = _arg(args, "command")
    if command == "form":
        print(json.dumps(form(), indent=2, ensure_ascii=False))
        return 0
    if command is None:
        parser.print_usage(sys.stderr)
        return 2
    tree, head, file = _arg(args, "tree"), _arg(args, "head"), _arg(args, "file")
    if command != "decide" and not tree:
        parser.error(f"`{command}` takes --tree")
    if command == "start" and not head:
        parser.error("`start` takes --head, the change's head")
    if command == "check" and not file:
        parser.error("`check` takes --file, the run record")
    try:
        resolved = reader.load(_arg(args, "skills_root") or ".")
    except reader.ConfigError as error:
        print(f"{reader.REFUSAL_PREFACE} {error}", file=sys.stderr)
        return 2
    role = _arg(args, "role") or FINISH
    try:
        if command == "decide":
            answer = decide(resolved, role, tree, _arg(args, "change"))
            code = 0 if answer["configured"] else 3
        elif command == "start":
            answer = start(resolved, tree or "", head or "", role)
            code = 0 if answer["started"] else 1
        else:
            try:
                with open(file or "", encoding="utf-8") as handle:
                    loaded: object = json.load(handle)
            except (OSError, ValueError) as error:
                print(f"the record could not be read: {error}", file=sys.stderr)
                return 2
            answer = check(reader.as_value(loaded), decide(resolved), tree or "")
            code = 0
    except TryItError as error:
        refusal: reader.Block = {"holds": False, "refused": str(error)}
        print(json.dumps(refusal, indent=2, ensure_ascii=False))
        return _exit_for(error)
    except reader.ConfigError as error:
        print(f"{reader.REFUSAL_PREFACE} {error}", file=sys.stderr)
        return 2
    print(json.dumps(answer, indent=2, ensure_ascii=False))
    return code


# --- the suite --------------------------------------------------------------


def _resolved(root: str, mutation: planted_configs.Mutation | None) -> reader.Config:
    """A single-root example that cuts trees, with a § 53 target planted where `mutation` is given."""
    import yaml  # noqa: PLC0415 -- the suite's own fixture writer

    example = os.path.join(HERE, "..", "config", "examples", "github-issues.yaml")
    with open(example, encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if mutation is not None:
        data = mutation(data)
    return reader.load_text(yaml.safe_dump(data), root, check_paths=False)


def self_test() -> int:
    import _planted_configs as planted_configs  # noqa: PLC0415

    failures = 0

    def check_that(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        if not ok:
            failures += 1

    def refused(call: Callable[[], object], fragment: str) -> tuple[bool, str]:
        try:
            answer = call()
        except TryItError as error:
            return fragment in str(error), str(error)
        return False, f"held: {answer}"

    with tempfile.TemporaryDirectory() as scratch:
        root = os.path.join(os.path.realpath(scratch), "checkout")
        os.makedirs(root)
        for args in (["init", "-q", "-b", "main"], ["config", "user.email", "t@t"],
                     ["config", "user.name", "t"]):
            subprocess.run(["git", "-C", root, *args], check=True)
        with open(os.path.join(root, "app.txt"), "w", encoding="utf-8") as handle:
            handle.write("app\n")
        subprocess.run(["git", "-C", root, "add", "app.txt"], check=True)
        subprocess.run(["git", "-C", root, "commit", "-q", "-m", "app"], check=True)
        head = tree_head(root)
        # The item's tree is a tree of its own, so a start that ran at the checkout instead
        # of the tree it was handed reads differently from one that did not.
        item = os.path.join(os.path.realpath(scratch), "item")
        subprocess.run(["git", "-C", root, "worktree", "add", "-q", "-b", "item", item],
                       check=True)
        marker = os.path.join(os.path.realpath(scratch), "stack-up")

        def planted(command: str | None = None) -> planted_configs.Mutation:
            def mutate(data: reader.Block) -> reader.Block:
                return planted_configs._with_try_it(  # noqa: SLF001 -- the reader's own fixture
                    target_over={"command": command or f"pwd > {marker}"},
                )(data)
            return mutate

        print("Whether a target is configured:")
        unstated = _resolved(root, None)
        check_that("an unstated block configures nothing, and says the hand-over names it",
                   decide(unstated)["configured"] is False
                   and "no target is configured" in reader.as_text(decide(unstated)["reason"]))
        on = _resolved(root, planted())
        decided = decide(on)
        check_that("a stated target is configured, with its services and steps",
                   decided["configured"] is True
                   and decided["target"] == planted_configs.TRY_IT_PLANTED_TARGET
                   and reader.as_blocks(decided["services"])[0]["name"] == "api"
                   and reader.as_blocks(decided["steps"])[0]["name"] == "health",
                   f"{decided}")

        print("\nThe question `human_verification` is put with under `none` (§ 53, #818):")
        change = "https://example.invalid/change/7"
        other = os.path.join(os.path.realpath(scratch), "other-tree")

        def listing(command: str | None) -> planted_configs.Mutation:
            def mutate(data: reader.Block) -> reader.Block:
                model = dict(reader.as_block(data.get("branch_model")))
                if command is None:
                    model.pop("resources_running", None)
                else:
                    model["resources_running"] = command
                return {**data, "branch_model": model}
            return mutate

        both = _resolved(root, listing(
            f"printf '{item}\\tstack-a\\n{other}\\tstack-b\\n'; touch {marker}-listed"))
        answer = decide(both, FINISH, item, change)
        asked = reader.as_text(answer.get("question"))
        asked_lines = asked.split("\n")
        check_that("⛔ a listing naming this tree and another marks each, read rather than "
                   "assumed",
                   answer["listing"] == READ
                   and f"stack-a: from {item} (this item's tree)" in asked
                   and f"stack-b: from {other} (another tree, not this change)" in asked,
                   asked)
        check_that("⛔ the question says no target is configured, the procedure stands nothing "
                   "up, and `try_it.target` is what would make the change runnable here",
                   "No target is configured" in asked
                   and "the procedure stands nothing up" in asked
                   and "`try_it.target`" in asked and "runnable here" in asked
                   and change in asked, asked)
        check_that("⛔ the ask is last and alone, after a blank line (§ 8)",
                   asked_lines[-1].endswith("?") and asked_lines[-2] == "", asked)
        check_that("the project's own listing is what was read, run once for the question",
                   os.path.exists(f"{marker}-listed") and answer["configured"] is False, asked)
        check_that("⛔ deciding starts nothing: a planted target's command is never run by it",
                   decide(on, FINISH, item, change)["configured"] is True
                   and not os.path.exists(marker), marker)
        empty = decide(_resolved(root, listing("true")), FINISH, item, change)
        check_that("an empty listing says it names nothing, and claims nothing beyond it",
                   empty["listing"] == READ and "listing names nothing" in reader.as_text(
                       empty["question"]), f"{empty}")
        away = decide(_resolved(root, listing(f"printf '{other}\\tstack-b\\n'")),
                      FINISH, item, change)
        check_that("a listing naming only another tree says nothing listed serves this change",
                   "Nothing listed serves this change." in reader.as_text(away["question"]),
                   reader.as_text(away["question"]))
        crowded = decide(_resolved(root, listing(
            f"for one in $(seq 60); do printf '{other}\\tstack-%s\\n' $one; done")),
            FINISH, item, change)
        check_that("⛔ a listing longer than the dialog shows leaves one line saying where what is "
                   "running is, and none about steps, and the facts hold it whole",
                   reader.as_text(crowded["question"])
                   == f"The change: {change}.\n\n{RUNNING_BEFORE}\n\n{UNSTARTED_ASK}"
                   and "stack-60: from" in reader.as_text(crowded["facts"]),
                   reader.as_text(crowded["question"]))
        unread = decide(_resolved(root, listing(None)), FINISH, item, change)
        check_that("⛔ an unstated listing reads unread, never nothing running",
                   unread["listing"] == "unread" and unread["running"] == []
                   and "What is running: unread" in reader.as_text(unread["question"]),
                   f"{unread}")
        failed = decide(_resolved(root, listing("echo away >&2; exit 5")), FINISH, item, change)
        check_that("⛔ a listing that fails reads unanswered, with its exit",
                   failed["listing"] == "unanswered"
                   and "exited 5" in reader.as_text(failed["question"]), f"{failed}")
        bare = decide(both, FINISH)
        check_that("without --tree and --change no question is composed, and the reason says so",
                   "question" not in bare and "`--tree` and `--change`"
                   in reader.as_text(bare["reason"]), f"{bare}")
        check_that("and the review's answer is unchanged by either flag",
                   "question" not in decide(both, REVIEW, item, change))
        reference = os.path.join(HERE, "..", "skills", "finish", "references", "person-checks.md")
        with open(reference, encoding="utf-8") as handle:
            shipped = " ".join(handle.read().split())
        check_that("⛔ the shipped finish reference reads the question from this carrier, passes "
                   "it on, and answers a request to stand the change up with the key",
                   'try_it.py" decide --for finish --tree' in shipped
                   and "--change" in shipped and "never reworded" in shipped
                   and "never with a launch" in shipped and "`try_it.target`" in shipped,
                   shipped[:300])

        print("\nStanding it up:")
        ok, detail = refused(lambda: start(on, item, "0" * 40), "not at the change's head")
        check_that("a tree not at the change's head is refused before anything starts",
                   ok and not os.path.exists(marker), detail)
        with open(os.path.join(item, "app.txt"), "a", encoding="utf-8") as handle:
            handle.write("edit\n")
        ok, detail = refused(lambda: start(on, item, head), "carries changes")
        check_that("a tree with an edit is refused before anything starts",
                   ok and not os.path.exists(marker), detail)
        subprocess.run(["git", "-C", item, "checkout", "-q", "app.txt"], check=True)
        untracked = os.path.join(item, "new.py")
        with open(untracked, "w", encoding="utf-8") as handle:
            handle.write("x\n")
        ok, detail = refused(lambda: start(on, item, head), "carries changes")
        check_that("⛔ a tree with an untracked file is refused, since it would be built too",
                   ok and not os.path.exists(marker), detail)
        os.remove(untracked)
        ok, detail = refused(lambda: start(unstated, item, head), "no target is configured")
        check_that("a start with no target configured is refused as not configured",
                   ok and detail.startswith("`try_it.target` is `none`"), detail)
        answer = start(on, item, head)
        with open(marker, encoding="utf-8") as handle:
            ran_in = handle.read().strip()
        check_that("⛔ a clean tree at the head starts the target in that tree, not the checkout",
                   answer["started"] is True and answer["runs_at"] == item and ran_in == item,
                   f"{answer}; the command ran in {ran_in}")
        failing = _resolved(root, planted("echo it broke && exit 4"))
        answer = start(failing, item, head)
        check_that("⛔ a start that did not come up is a stop, naming its exit and tail",
                   answer["started"] is False and answer["exit"] == 4
                   and answer["tail"] == ["it broke"]
                   and "the check is not put" in reader.as_text(answer["reason"]),
                   f"{answer}")
        print("\nThe running change a review drives its plan against (§ 53):")
        # The case (#760): with no target and no ledger, a pass composes a launch of its own and
        # runs it on whatever state it finds. The answer under `none` is a stop naming the key.
        unset = reader.as_text(decide(unstated, REVIEW)["reason"])
        check_that("⛔ with no target, the review answer names `try_it.target` as unset, the "
                   "item reported under step 10, and no composed launch",
                   decide(unstated, REVIEW)["configured"] is False
                   and "`try_it.target` is `none`" in unset and "review step 10" in unset
                   and "Never a launch this role composes" in unset
                   and "human_verification" not in unset, unset)
        check_that("and a configured target is the review's one source, started from the tree",
                   "reviewing role starts it from the item's tree"
                   in reader.as_text(decide(on, REVIEW)["reason"]))
        ok, detail = refused(lambda: start(unstated, item, head, REVIEW), "review step 10")
        check_that("⛔ a review start with no target is refused as not configured, naming step 10",
                   ok, detail)
        # A tree cut from a ref older than the project's run mechanism: the start finds nothing
        # to run, so it is the launch this tree cannot take, never one composed in its place.
        absent = _resolved(root, planted("test -f stack.yml || (echo no stack.yml; exit 1)"))
        answer = start(absent, item, head, REVIEW)
        reason = reader.as_text(answer["reason"])
        check_that("⛔ a review start the tree cannot take names itself so, with what would make "
                   "it runnable, and puts no check",
                   answer["started"] is False and answer["tail"] == ["no stack.yml"]
                   and "a launch this tree cannot take" in reason
                   and "what would make it runnable" in reason
                   and "check is not put" not in reason, f"{answer}")
        ok, detail = refused(lambda: _mechanism_present(os.path.join(item, "stack")),
                             "mechanism is absent on this branch")
        check_that("⛔ a target whose directory the tree lacks is named as the launch the tree "
                   "cannot take, with what would make it runnable",
                   ok and "a launch this tree cannot take" in detail
                   and "runnable once the branch carries" in detail, detail)
        check_that("and a directory the tree carries is no refusal",
                   not refused(lambda: _mechanism_present(item), "")[0])
        review_up = start(on, item, head, REVIEW)
        check_that("and a review start that came up drives the plan against it alone",
                   review_up["started"] is True
                   and "nothing else" in reader.as_text(review_up["reason"]), f"{review_up}")
        skill = os.path.join(HERE, "..", "skills", "review", "SKILL.md")
        with open(skill, encoding="utf-8") as handle:
            body = handle.read()
        step_six = body.split("## 6. ", 1)[-1].split("\n## ", 1)[0]
        ledgerless = body.split("### 8b. ", 1)[-1].split("\n## ", 1)[0]
        check_that("⛔ the shipped review step 6 reads its running change from this carrier",
                   'try_it.py" decide --for review' in step_six
                   and "try_it.target" in step_six, step_six[:200])
        check_that("⛔ and 8b's absent-ledger case names step 6's source", "step 6's source"
                   in ledgerless, ledgerless[:200])

        resolved_target = on.deploy_target(planted_configs.TRY_IT_PLANTED_TARGET)
        ok, detail = refused(lambda: _refuse_unstartable({**resolved_target, "not_live": False}),
                             "is live")
        check_that("⛔ a live target is refused at the start as well as at the load", ok, detail)
        ok, detail = refused(
            lambda: _refuse_unstartable({**resolved_target, "reached_by": "dispatch"}),
            "stands nothing up",
        )
        check_that("⛔ a dispatching target is refused at the start", ok, detail)
        ok, detail = refused(lambda: _refuse_unstartable(resolved_target), "")
        check_that("and the configured not-live command target is not", not ok, detail)
        ok, detail = refused(
            lambda: _refuse_unstartable({**resolved_target, "background": {"log": "up.log"}}),
            "`background` run",
        )
        check_that("⛔ a target run in the background is refused at the start", ok, detail)
        ok, detail = refused(
            lambda: _refuse_unstartable({**resolved_target, "tree": [
                {"condition": "primary_checkout", "holds": "deploy"}]}),
            "primary_checkout",
        )
        check_that("⛔ a target held to another tree is refused at the start", ok, detail)

        print("\nThe run record:")

        def record(**over: reader.Value) -> reader.Block:
            base: reader.Block = {
                "change": "owner/repo#38",
                "head": head,
                "target": planted_configs.TRY_IT_PLANTED_TARGET,
                "started": {"command": "make up", "exit": 0},
                "steps": [
                    {"name": "health", "kind": "read", "command": "curl localhost:8000/health",
                     "expected": "200", "ran": True, "observed": "200"},
                    {"name": "create a clinic", "kind": "write",
                     "command": "curl -X POST localhost:8000/clinics", "expected": "201",
                     "ran": True, "observed": "201 id 7", "restored": "DELETE /clinics/7: 204"},
                    {"name": "a disabled clinic is refused", "kind": "refusal",
                     "command": "curl -X POST localhost:8000/clinics/9/bookings",
                     "expected": "409", "ran": True, "observed": "409"},
                ],
            }
            base.update(over)
            return {k: v for k, v in base.items() if v is not None}

        def steps_with(index: int, **over: reader.Value) -> list[reader.Value]:
            steps = [dict(one) for one in reader.as_blocks(record()["steps"])]
            for key, value in over.items():
                if value is None:
                    steps[index].pop(key, None)
                else:
                    steps[index][key] = value
            listed: list[reader.Value] = [*steps]
            return listed

        answer = check(record(), decided, root)
        question = reader.as_text(answer["question"])
        check_that("a complete run holds, and the ask carries the address, where it runs, the "
                   "steps and what the run observed",
                   answer["all_run"] is True and "owner/repo#38" in question
                   and "http://localhost:8000" in question
                   and "curl -X POST localhost:8000/clinics" in question
                   and "observed: 201 id 7" in question, f"{answer}")
        running_line = next((line for line in question.split("\n")
                             if line.startswith("Running at: ")), "")
        check_that("⛔ with no `try_it.addresses` the running line says its addresses were not "
                   "read for this tree, and the comment says so too",
                   decided.get("addresses") is None
                   and running_line.endswith(f"({UNREAD_ADDRESSES}).")
                   and f"Addresses ({UNREAD_ADDRESSES})." in reader.as_text(answer["comment"]),
                   running_line)
        asked_lines = question.split("\n")
        check_that("the ask is the question's last line, alone, after the facts it rests on "
                   "(§ 8)", asked_lines[-1].endswith("?") and asked_lines[-2] == "", question)
        run_on = question.replace("\n\nDoes the change", " Does the change")
        planted_lines = run_on.split("\n")
        check_that("an ask run onto the last fact's line is caught",
                   not (planted_lines[-1].endswith("?") and planted_lines[-2] == ""), run_on)

        steps_label = "Repeat these steps; the procedure's own run observed what follows each:"

        def grouped(text: str) -> bool:
            """What runs and the steps are two groups: a blank line before the steps' one label,
            each step numbered under it, the label said once (§ 8, grouped)."""
            lines = text.split("\n")
            if lines.count(steps_label) != 1:
                return False
            at = lines.index(steps_label)
            return lines[at - 1] == "" and lines[at + 1].startswith("1. ")

        check_that("⛔ what runs and the steps are two groups, a blank line before the steps' "
                   "one label (§ 8)", grouped(question), question)
        flat = question.replace(f"\n\n{steps_label}", f"\n{steps_label}", 1)
        check_that("⛔ the steps run into what runs, with no blank line, are caught",
                   not grouped(flat), flat)
        check_that("the comment the change carries names the head and every step",
                   head in reader.as_text(answer["comment"])
                   and "a disabled clinic is refused" in reader.as_text(answer["comment"]))
        comment = reader.as_text(answer["comment"])
        check_that("⛔ the comment opens on the marker naming the whole head, which the merge "
                   "guard and the merge ask read",
                   comment.split("\n", 1)[0] == RUN_MARKER.format(head=head), comment[:120])
        check_that("and the run is read back off the change by its head",
                   run_heads(["an unrelated comment", comment]) == [head],
                   f"{run_heads([comment])}")
        by_hand = comment.split("\n", 1)[1]
        check_that("⛔ a `### Try-it run at` note written without the marker is no run",
                   by_hand.startswith("### Try-it run at") and run_heads([by_hand]) == [],
                   by_hand[:80])
        check_that("⛔ a marker naming a short head is no run",
                   run_heads([RUN_MARKER.format(head=head[:12])]) == [])
        check_that("⛔ a marker below the first line is no run",
                   run_heads([f"a note\n{RUN_MARKER.format(head=head)}"]) == [])
        check_that("the configured target is read by name, and `none` reads as no target",
                   target(on) == planted_configs.TRY_IT_PLANTED_TARGET and target(unstated) is None,
                   f"{target(on)}, {target(unstated)}")
        not_run = check(record(steps=steps_with(
            2, ran=False, observed=None, not_run_because="no disabled clinic in the seed data"
        )), decided, root)
        check_that("⛔ a step not run is named as not run with why, and the ask says so",
                   not_run["all_run"] is False
                   and not_run["not_run"] == ["a disabled clinic is refused"]
                   and "NOT RUN by the procedure: no disabled clinic" in
                   reader.as_text(not_run["question"])
                   and "1 of 3 step(s) were not exercised" in reader.as_text(not_run["question"]),
                   f"{not_run}")
        unexercised = reader.as_text(not_run["question"])

        def summary_apart(text: str) -> bool:
            """The not-exercised summary is a group of its own, a blank line before it (§ 8)."""
            lines = text.split("\n")
            at = next((n for n, line in enumerate(lines) if "were not exercised" in line), 0)
            return at > 0 and lines[at - 1] == ""

        check_that("⛔ the not-exercised summary is set apart from the steps by a blank line",
                   summary_apart(unexercised), unexercised)
        check_that("⛔ a summary run onto the last step is caught",
                   not summary_apart(unexercised.replace("\n\n1 of 3", "\n1 of 3", 1)),
                   unexercised)

        for name, planted_record, fragment in (
            ("a write with no restoration", record(steps=steps_with(1, restored=None)),
             "`restored`"),
            ("a step that ran with nothing observed", record(steps=steps_with(0, observed=None)),
             "`observed`"),
            ("a step not run with no reason",
             record(steps=steps_with(2, ran=False, observed=None)), "`not_run_because`"),
            ("a step not run that carries an observation",
             record(steps=steps_with(2, ran=False, not_run_because="x")),
             "did not run"),
            ("a run of reads alone that says nothing about why",
             record(steps=[steps_with(0)[0]]), "`only_reads_because`"),
            ("a run missing the project's own step", record(steps=steps_with(0, name="ping")),
             "'health'"),
            ("a run at another head", record(head="1" * 40), "the tree is at"),
            ("a run of a target that did not start",
             record(started={"command": "make up", "exit": 1}), "did not start"),
            ("a run of another target", record(target="staging"), "configured target"),
            ("a run with no steps", record(steps=[]), "nothing to repeat"),
            ("a step of a kind outside the alternation",
             record(steps=steps_with(0, kind="look")), "`kind`"),
            ("a field the record does not carry", record(restore="x"), "not a field"),
            ("the project's own step recorded with another command",
             record(steps=steps_with(0, command="true")), "recorded with command"),
            ("the project's own step recorded as another kind",
             record(steps=steps_with(0, kind="write", restored="n/a")), "recorded with kind"),
        ):
            def run_check(planted_one: reader.Block = planted_record) -> reader.Block:
                return check(planted_one, decided, root)
            ok, detail = refused(run_check, fragment)
            check_that(f"⛔ {name} is refused", ok, detail)
        reads = check(record(steps=[steps_with(0)[0]],
                             only_reads_because="the change adds a read-only report"),
                      decided, root)
        check_that("a run of reads alone holds where it states why", reads["all_run"] is True)
        ok, detail = refused(lambda: check(record(), decide(unstated), root),
                             "no target is configured")
        check_that("a record with no target configured is refused, naming the absence", ok, detail)
        multiline = check(record(steps=steps_with(
            1, name="create | list", observed="HTTP/1.1 201\n{\"id\": 7}"
        )), decided, root)
        rows = [line for line in reader.as_text(multiline["comment"]).splitlines()
                if line.startswith("| create")]
        check_that("⛔ an observation over several lines, and a pipe in a name, stay in one row",
                   len(rows) == 1 and rows[0].endswith("|") and "create \\| list" in rows[0]
                   and "HTTP/1.1 201 {\"id\": 7}" in rows[0], f"{rows}")
        # The two kinds this module branches on are the surface's, so a renamed kind there
        # reddens here rather than leaving a rule that reads a word nothing states.
        check_that("the step kinds are read off the surface, and carry the two this module reads",
                   {READ, WRITE} <= set(step_kinds()), f"{step_kinds()}")
        check_that("the form names the format `check` reads",
                   "JSON" in reader.as_text(form()["format"]))

        print("\nA visual step, and the design it is read against (§ 53, #802):")
        frame_wide = "https://www.figma.com/design/k/page?node-id=1-2"
        frame_narrow = "https://www.figma.com/design/k/page?node-id=1-3"

        def visual(**over: reader.Value) -> reader.Block:
            step: reader.Block = {
                "name": "the clinics page against its frames", "kind": VISUAL,
                "command": "open http://localhost:8000/clinics", "expected": "matches the frames",
                "ran": True, "observed": "matches at both widths",
                "design": [
                    {"page": "http://localhost:8000/clinics", "width": 1440, "frame": frame_wide},
                    {"page": "http://localhost:8000/clinics", "width": "375", "frame": frame_narrow},
                ],
            }
            for key, value in over.items():
                if value is None:
                    step.pop(key, None)
                else:
                    step[key] = value
            return step

        with_visual = check(record(steps=[*steps_with(0), visual()]), decided, root)
        asked = reader.as_text(with_visual["question"])
        check_that("⛔ the ask pairs each page at its width with its frame, one to one",
                   "http://localhost:8000/clinics at 1440 <-> " + frame_wide in asked
                   and "http://localhost:8000/clinics at 375 <-> " + frame_narrow in asked, asked)
        check_that("and the comment the change carries names the same pairs",
                   frame_wide in reader.as_text(with_visual["comment"])
                   and frame_narrow in reader.as_text(with_visual["comment"]))

        def design_grouped(text: str) -> bool:
            """The pairs are a group of their own: a blank line before their one label, each pair
            under it, and the ask still last and alone (§ 8, grouped)."""
            lines = text.split("\n")
            if lines.count(DESIGN_LABEL) != 1:
                return False
            at = lines.index(DESIGN_LABEL)
            return (lines[at - 1] == "" and "<->" in lines[at + 1]
                    and lines[-1].endswith("?") and lines[-2] == "")

        check_that("⛔ the pairs are a group of their own after the steps, the ask last (§ 8)",
                   design_grouped(asked) and asked.index(steps_label) < asked.index(DESIGN_LABEL),
                   asked)
        check_that("⛔ pairs run onto the steps, with no blank line, are caught",
                   not design_grouped(asked.replace(f"\n\n{DESIGN_LABEL}", f"\n{DESIGN_LABEL}")),
                   asked)
        undesigned = check(record(steps=[*steps_with(0), visual(
            design=None, no_design_because="the page predates the design file")]), decided, root)
        check_that("a visual step with no design source says so in the ask, with why",
                   "no design source: the page predates the design file"
                   in reader.as_text(undesigned["question"]), f"{undesigned}")
        looked = check(record(steps=[steps_with(0)[0], visual()],
                              only_reads_because="the change only restyles a page"),
                       decided, root)
        check_that("a visual step counts with the reads, so reads and a look state why",
                   looked["all_run"] is True)
        for name, planted_step, fragment in (
            ("a visual step with neither design nor a reason", visual(design=None), "neither"),
            ("a visual step with both", visual(no_design_because="x"), "both"),
            ("a design on a step of another kind",
             visual(kind="read", command="curl localhost:8000/x"), "only a `visual` step"),
            ("a pair with no frame", visual(design=[
                {"page": "http://localhost:8000/clinics", "width": "1440"}]), "`frame`"),
            ("a pair with no width", visual(design=[
                {"page": "http://localhost:8000/clinics", "frame": frame_wide}]), "`width`"),
            ("a page at none of the tree's addresses", visual(design=[
                {"page": "http://localhost:8001/clinics", "width": "1440",
                 "frame": frame_wide}]), "none of the tree's addresses"),
            ("a page on a port the tree's address is only a prefix of", visual(design=[
                {"page": "http://localhost:80001/clinics", "width": "1440",
                 "frame": frame_wide}]), "none of the tree's addresses"),
            ("a page paired twice at one width", visual(design=[
                {"page": "http://localhost:8000/clinics", "width": "1440", "frame": frame_wide},
                {"page": "http://localhost:8000/clinics", "width": 1440,
                 "frame": frame_narrow}]), "second time"),
            ("an empty design", visual(design=[]), "`design`"),
        ):
            def run_visual(one: reader.Block = planted_step) -> reader.Block:
                return check(record(steps=[*steps_with(0), one]), decided, root)
            ok, detail = refused(run_visual, fragment)
            check_that(f"⛔ {name} is refused", ok, detail)
        check_that("the surface states the visual kind this module reads",
                   VISUAL in step_kinds(), f"{step_kinds()}")

        print("\nA value left to fill in, a value withheld, another route (§ 53, #893):")
        for command, wanted in (
            ("/ask <the contact>", ["<the contact>"]),
            ("/ask <the contact> what is new", ["<the contact>"]),
            ("curl localhost:8000/clinics/<id>/bookings", ["<id>"]),
            ('curl "x?a=<id>&b=2"', ["<id>"]),
            ("set <on|off>", ["<on|off>"]),
            ("send [the contact]", ["[the contact]"]),
            ("send {your token}", ["{your token}"]),
            ("login YOUR_TOKEN", ["YOUR_TOKEN"]),
            ("curl {address:api}/x", ["{address:api}"]),
            ('curl -d "<note><to><the contact></to></note>" x', ["<the contact>"]),
            ("copy <from> <to>", ["<from>", "<to>"]),
            ("/compare <contact 1> <contact 2>", ["<contact 1>", "<contact 2>"]),
            ("login <2FA code>", ["<2FA code>"]),
            ("login {YOUR_TOKEN}", ["YOUR_TOKEN"]),
            ("login [Your token]", ["[Your token]"]),
            ("/ask <\u0438\u043c\u044f>", ["<\u0438\u043c\u044f>"]),
            ("grep <title> notes.txt", ["<title>"]),
            ('/ask "<contact 1>"', ["<contact 1>"]),
            ('/ask "<contact 1> now"', ["<contact 1>"]),
        ):
            check_that(f"⛔ `{command}` leaves a value to fill in",
                       placeholders(command) == wanted, f"{placeholders(command)}")
        for command in (
            "cat < in > out", "cat <in >out", "cat <in>out", "cat <in 2> err", "cat <in 2>&1",
            "sort <names.txt> out.txt", "cat <<EOF > out", "diff <(ls a) <(ls b) > c",
            "cat <<<word", 'curl -d "<note><to>x</to><br></note>" x', "run List<String> x",
            "mail <a@b.c>", "open <https://x.y/z>", 'grep -P "(?<year>\\d+)" f',
            "echo $YOUR_TOKEN", "echo ${YOUR_TOKEN}", 'awk "{print}" f', "test 1 <2> f",
            'curl -s localhost:8000/ | grep "<title>"',
            'curl -s localhost:8000/ | grep -E "<h1>|<title>"',
            *(reader.as_text(one["command"]) for one in reader.as_blocks(record()["steps"])),
        ):
            check_that(f"`{command}` leaves nothing to fill in", placeholders(command) == [],
                       f"{placeholders(command)}")

        secret = "Quill Zephyrson"
        mark = "<the contact>"

        def asking(**over: reader.Value) -> reader.Block:
            step: reader.Block = {
                "name": "ask about a contact", "kind": READ, "command": f"/ask {mark}",
                "expected": f"a summary of {mark}", "ran": True,
                "observed": f"three lines about {mark}",
                "withheld": [{"placeholder": mark, "value": secret,
                              "because": "a person's name out of private data"}],
            }
            for key, value in over.items():
                if value is None:
                    step.pop(key, None)
                else:
                    step[key] = value
            return step

        def asked_with(**over: reader.Value) -> reader.Block:
            return check(record(steps=[*steps_with(0), asking(**over)]), decided, root)

        def step_line(text: str) -> str:
            return next((line for line in text.split("\n") if line.startswith("4. ")), "")

        ok, detail = refused(lambda: asked_with(withheld=None), mark)
        check_that("⛔ a command with a value left to fill in is refused, by step and placeholder",
                   ok and "'ask about a contact'" in detail, detail)
        check_that("an ordinary redirection holds",
                   asked_with(command="cat < in > out", withheld=None)["all_run"] is True)
        kept = asked_with()
        page, put = reader.as_text(kept["comment"]), reader.as_text(kept["question"])
        check_that("⛔ the ask carries the whole command with the real value, and no placeholder "
                   "in its step", f"/ask {secret} --" in step_line(put)
                   and mark not in step_line(put), put)
        put_lines = put.split("\n")
        check_that("the ask says what is withheld, a group of its own, and ends on the ask alone",
                   put_lines[put_lines.index(WITHHELD_LABEL) - 1] == ""
                   and put_lines[-1].endswith("?") and put_lines[-2] == "", put)
        check_that("⛔ the comment shows the placeholder, says it is withheld and why",
                   f"`/ask {mark}`" in page and WITHHELD_ON_CHANGE in page
                   and f"- step 4, `{mark}`: a person's name out of private data" in page, page)
        check_that("and outside a command it stands in backticks, or the host drops it as a tag",
                   f"three lines about `{mark}`" in page, page)
        some = check(record(steps=[*steps_with(2, ran=False, observed=None, not_run_because="no data"),
                                   asking(expected="three lines, " * 200)]), decided, root)
        some_asked = reader.as_text(some["question"])
        check_that("⛔ a question too long over a run with a step left out says how many were, and the "
                   "facts say which and why",
                   f"{STEPS_BEFORE}\nNot every step was run: 1 of 4 were left out" in some_asked
                   and "no data" not in some_asked and "Running at:" not in some_asked
                   and "NOT RUN by the procedure: no data" in reader.as_text(some["facts"]), some_asked)
        rest: reader.Block = {k: v for k, v in kept.items() if k not in ("question", "facts")}
        check_that("the facts are the question without its ask, for the merge offer to carry",
                   put == f"{kept['facts']}\n\n{RUN_ASK}" and RUN_ASK not in
                   reader.as_text(kept["facts"]), f"{kept}")
        long = asked_with(expected="three lines, " * 200)
        whole = reader.as_text(long["facts"])
        check_that("⛔ a question longer than the dialog shows holds the change, one line saying "
                   "where the steps are and the ask, no step and no address, and the facts stay "
                   "whole",
                   reader.as_text(long["question"])
                   == f"The change: owner/repo#38.\n\n{STEPS_BEFORE}\n\n{RUN_ASK}"
                   and "three lines, " * 200 in whole and "Running at:" in whole
                   and "\n1. " in whole and STEPS_BEFORE not in whole,
                   reader.as_text(long["question"]))
        check_that("⛔ no part of the answer but the question and its facts holds the value",
                   secret not in json.dumps(rest),
                   f"{kept}")
        holding = []
        for folder, _, files in os.walk(scratch):
            for one_file in files:
                with open(os.path.join(folder, one_file), "rb") as raw:
                    if secret.encode() in raw.read():
                        holding.append(one_file)
        check_that("⛔ the check wrote the value to no file", holding == [], f"{holding}")
        twice = check(record(steps=[*steps_with(0), asking(), asking(
            name="ask about another", withheld=[{"placeholder": mark, "value": "Bram Oxley",
                                                 "because": "private"}])]), decided, root)
        twice_asked = reader.as_text(twice["question"])
        check_that("two steps using one placeholder are each filled with their own value",
                   f"/ask {secret} --" in twice_asked and "/ask Bram Oxley --" in twice_asked,
                   twice_asked)
        asked_steps = [asking()]
        ok, detail = refused(lambda: _holds_no_withheld(f"a page naming {secret}", asked_steps),
                             mark)
        check_that("⛔ a comment planted with the value is refused, and the value is not repeated",
                   ok and secret not in detail, detail)
        leaks: list[tuple[str, reader.Block]] = [
            ("observed", {"observed": f"found {secret}"}),
            ("expected", {"expected": f"a summary of {secret}"}),
            ("name", {"name": f"ask about {secret}"}),
            ("ran_by", {"ran_by": f"the script with {secret}"}),
            ("restored", {"kind": WRITE, "restored": f"removed {secret}"}),
            ("not_run_because", {"ran": False, "observed": None,
                                 "not_run_because": f"{secret} was away"}),
            ("because", {"withheld": [{"placeholder": mark, "value": secret,
                                       "because": f"{secret} is a person"}]}),
            ("observed in another case", {"observed": f"found {secret.upper()}"}),
            ("observed, URL-encoded", {"observed": f"GET /?q={quote(secret)}"}),
            ("observed, plus-encoded", {"observed": f"GET /?q={quote_plus(secret)}"}),
            ("name, beside a second placeholder",
             {"name": f"ask about {secret}", "command": f"/ask {mark} <the topic>"}),
            ("placeholder", {"command": f"/ask <{secret}>", "withheld": [
                {"placeholder": f"<{secret}>", "value": secret, "because": "private"}]}),
        ]
        for name, over in leaks:
            def run_leak(one: reader.Block = over) -> reader.Block:
                return asked_with(**one)

            ok, detail = refused(run_leak, {
                "name, beside a second placeholder": "<the topic>",
                "placeholder": "holds the value it stands for",
            }.get(name, "the comment would carry the value"))
            check_that(f"⛔ the value in `{name}` is refused before it is published",
                       ok and secret not in detail, detail)
        leaked = check(record(steps=[steps_with(0)[0], asking()], only_reads_because="reads"),
                       decided, root)
        check_that("a run of reads withholding a value holds", leaked["all_run"] is True)
        ok, detail = refused(lambda: check(record(
            steps=[steps_with(0)[0], asking()], only_reads_because=f"{secret} only reads"),
            decided, root), "the comment would carry the value")
        check_that("⛔ the value in `only_reads_because` is refused", ok, detail)
        for text, value, held in (
            ('{"q": "Zo\\u00eb \\"Z\\""}', 'Zo\u00eb "Z"', True), ("a &lt;b&gt; c", "<b>", True),
            ("one\\|two", "one|two", True), ("Quill\n  Zephyrson", secret, True),
            ("the answer", "an", False), ("asked for An today", "an", True),
            ("chat_Ann_12", "Ann", True), ("status 2001", "200", False),
            ("\u627e\u5230\u738b\u4f1f\u7684\u8bb0\u5f55", "\u738b\u4f1f", True),
            ("\u0e1e\u0e1a\u0e19\u0e01\u0e27\u0e31\u0e19\u0e19\u0e35\u0e49", "\u0e19\u0e01", True),
            ('a lone "\\ud83d" escape', secret, False),
            ("<b>Pat O&#39;Brien</b>", "Pat O'Brien", True),
            ("GET /?q=Pat%20O'Brien", "Pat O'Brien", True),
        ):
            check_that(f"the value {value!r} in {text!r} reads {held}",
                       carried(text, value) is held)
        for private, step_name, wanted_name in (
            ("06 12 34 56 78", "call 06 12 34 56 78", f"'call {mark}'"),
            ("An", "ask", "<the channel>"),
        ):
            def run_second(value: str = private, named: str = step_name) -> reader.Block:
                return asked_with(name=named, command=f"/ask {mark} <the channel>", withheld=[
                    {"placeholder": mark, "value": value, "because": "private"}])
            ok, detail = refused(run_second, "leaves <the channel> to fill in")
            check_that(f"⛔ a refusal shows {private!r} as its placeholder, and nothing else changes",
                       ok and wanted_name in detail and private not in detail, detail)
        for own_word in ("4", "Page", "Ran"):
            alike = asked_with(withheld=[{"placeholder": mark, "value": own_word,
                                          "because": "private"}])
            check_that(f"the value {own_word!r} is not a leak where only the comment's own text "
                       "says it", f"/ask {own_word} --" in reader.as_text(alike["question"]))
        ok, detail = refused(lambda: asked_with(observed="found Page", withheld=[
            {"placeholder": mark, "value": "Page", "because": "private"}]),
            "the comment would carry the value")
        check_that("⛔ and is one where a field says it too", ok, detail)
        spanned = reader.as_text(asked_with(observed=f"status `ok` for {mark}")["comment"])
        check_that("a placeholder beside a code span is still shown",
                   f"status `ok` for `{mark}`" in spanned, spanned)
        ok, detail = refused(lambda: asked_with(command="/ask team-<id> <id>", withheld=[
            {"placeholder": "team-<id>", "value": "team-Quill", "because": "private"}]),
            "leaves <id>")
        check_that("⛔ a placeholder is covered by where it stands, not by its text", ok, detail)

        routed = asked_with(ran_by=f"the service's test client with {mark}")
        for where_said in ("comment", "question"):
            check_that(f"⛔ a step run by another route names it in the {where_said}",
                       "run by another route, not by this command: the service's test client"
                       in reader.as_text(routed[where_said]), f"{routed[where_said]}")
        check_that("and the ask says how many commands were not themselves run",
                   "1 of 4 step(s) were run by another route" in reader.as_text(routed["question"])
                   and routed["ran_by_other_route"] == ["ask about a contact"], f"{routed}")
        entry: reader.Block = {"placeholder": mark, "value": secret, "because": "private"}
        for name, over_step, fragment in (
            ("an empty `withheld`", asking(withheld=[]), "`withheld` is not a list"),
            ("a withheld value with no reason",
             asking(withheld=[{"placeholder": mark, "value": secret}]), "exactly"),
            ("a withheld value with an empty reason",
             asking(withheld=[{**entry, "because": " "}]), "`because`"),
            ("a placeholder not in the command",
             asking(withheld=[{**entry, "placeholder": "<who>"}]), "does not stand in"),
            ("a placeholder named twice", asking(withheld=[entry, entry]), "repeats"),
            ("a value that is itself left to fill in",
             asking(withheld=[{**entry, "value": "<a name>"}]), "itself left to fill in"),
            ("a second placeholder nothing withholds",
             asking(command=f"/ask {mark} <the topic>"), "<the topic>"),
            ("an empty route", asking(ran_by=""), "`ran_by`"),
            ("a route that is the command", asking(ran_by=f"/ask {mark}"), "the command itself"),
            ("a route on a step that did not run",
             asking(ran=False, observed=None, not_run_because="x", ran_by="a script"),
             "did not run"),
        ):
            def run_form(one: reader.Block = over_step) -> reader.Block:
                return check(record(steps=[*steps_with(0), one]), decided, root)
            ok, detail = refused(run_form, fragment)
            check_that(f"⛔ {name} is refused, with no value in the refusal",
                       ok and secret not in detail, detail)

        plain_page = "\n".join((
            f"<!-- mjolnir:try-it-run {head} -->",
            f"### Try-it run at {head[:12]}", "",
            f"Target `{planted_configs.TRY_IT_PLANTED_TARGET}`, started from the item's tree at `{head}`.",
            "", f"Addresses ({UNREAD_ADDRESSES}).", "",
            "| Step | Kind | Ran | Observed |", "|---|---|---|---|",
            "| health | read | yes | 200 |",
            "| create a clinic | write | yes | 201 id 7 (restored: DELETE /clinics/7: 204) |",
            "| a disabled clinic is refused | refusal | yes | 409 |", "",
            "Steps for a person to repeat:", "",
            "1. health: `curl localhost:8000/health` (expected: 200)",
            "2. create a clinic: `curl -X POST localhost:8000/clinics` (expected: 201)",
            "3. a disabled clinic is refused: `curl -X POST localhost:8000/clinics/9/bookings` "
            "(expected: 409)",
        ))
        plain_ask = "\n".join((
            "The change: owner/repo#38.",
            f"Running at: api: http://localhost:8000 ({UNREAD_ADDRESSES}).", "",
            steps_label,
            "1. health: curl localhost:8000/health -- expected 200; observed: 200",
            "2. create a clinic: curl -X POST localhost:8000/clinics -- expected 201; observed: "
            "201 id 7",
            "3. a disabled clinic is refused: curl -X POST localhost:8000/clinics/9/bookings -- "
            "expected 409; observed: 409", "",
            "Does the change work on the running stack as these steps say?",
        ))
        plain = check(record(), decided, root)
        check_that("⛔ a record using neither field is answered as it was before either existed",
                   plain == {"all_run": True, "not_run": [], "comment": plain_page,
                             "facts": plain_ask.removesuffix(f"\n\n{RUN_ASK}"),
                             "question": plain_ask, "pointed": STEPS_BEFORE}, f"{plain}")
        for wanted_text in ("`withheld`", "`ran_by`", "in the session alone",
                            "never in a tree"):
            check_that(f"⛔ the shipped finish reference tells the role about {wanted_text}",
                       wanted_text in shipped, wanted_text)

        print("\nThe address a tree's stack answers on (§ 53, #802):")
        ran_at = os.path.join(os.path.realpath(scratch), "addresses-ran-at")

        def per_tree(addresses: str) -> reader.Config:
            def mutate(data: reader.Block) -> reader.Block:
                return planted_configs._with_try_it(  # noqa: SLF001 -- the reader's own fixture
                    target_over={"command": f"pwd > {marker}"},
                    try_it_over={
                        "addresses": addresses, "services": [{"name": "api"}],
                        "steps": [{"name": "health", "kind": "read",
                                   "command": "curl {address:api}/health", "expected": "200"}],
                    },
                )(data)
            return _resolved(root, mutate)

        slotted = per_tree(
            f'pwd > {ran_at}; printf "api\\thttp://localhost:81%s\\n" '
            '"$(basename "$MJOLNIR_TREE" | wc -c | tr -d " ")"'
        )
        slot_address = f"http://localhost:81{len('item') + 1}"
        up = start(slotted, item, head)
        with open(ran_at, encoding="utf-8") as handle:
            addresses_ran_in = handle.read().strip()
        check_that("⛔ start names the tree's own address, read by the project's command",
                   up["started"] is True
                   and reader.as_blocks(up["services"]) == [{"name": "api",
                                                             "address": slot_address}],
                   f"{up}")
        check_that("⛔ the command runs at the main checkout, told the tree, as § 10's do",
                   addresses_ran_in == root, addresses_ran_in)
        check_that("⛔ and a standing step's placeholder is the tree's address in what start lists",
                   reader.as_blocks(up["steps"])[0]["command"] == f"curl {slot_address}/health",
                   f"{up['steps']}")
        slotted_decided = decide(slotted)
        check_that("decide says the addresses are read per tree",
                   "per tree" in reader.as_text(slotted_decided["addresses_read"]))
        tree_record = record(steps=[
            {"name": "health", "kind": "read", "command": f"curl {slot_address}/health",
             "expected": "200", "ran": True, "observed": "200"},
            visual(command=f"open {slot_address}/clinics",
                   design=[{"page": f"{slot_address}/clinics", "width": "1440",
                            "frame": frame_wide}]),
        ], only_reads_because="the change only restyles a page")
        on_tree = check(tree_record, slotted_decided, item)
        tree_question = reader.as_text(on_tree["question"])
        check_that("⛔ check's question names the tree's address, never a stated one",
                   f"api: {slot_address}" in tree_question
                   and "localhost:8000" not in tree_question, tree_question)
        check_that("addresses read for the tree carry no unread clause",
                   UNREAD_ADDRESSES not in tree_question
                   and UNREAD_ADDRESSES not in reader.as_text(on_tree["comment"]), tree_question)
        ok, detail = refused(lambda: check(record(
            steps=[{"name": "health", "kind": "read", "command": "curl {address:api}/health",
                    "expected": "200", "ran": True, "observed": "200"}],
            only_reads_because="x"), slotted_decided, item), "recorded with command")
        check_that("⛔ a standing step recorded with its placeholder unreplaced is refused",
                   ok, detail)
        ok, detail = refused(lambda: check(record(steps=[
            reader.as_blocks(tree_record["steps"])[0],
            visual()], only_reads_because="x"), slotted_decided, item),
            "none of the tree's addresses")
        check_that("⛔ a page at the stated address, not the tree's, is refused", ok, detail)
        global ADDRESSES_SECONDS  # noqa: PLW0603 -- the timeout arm, shortened for the suite
        kept_seconds = ADDRESSES_SECONDS
        ADDRESSES_SECONDS = 1
        try:
            for name, command, fragment in (
                ("a command that fails", "echo no slot >&2; exit 3", "exited 3"),
                ("a command that does not return", "sleep 5", "did not return"),
                ("a line with no tab", "echo api http://localhost:8100", "not a service's name"),
                ("a service nobody names", 'printf "web\\thttp://x\\napi\\thttp://y\\n"',
                 "does not name"),
                ("a service left out", "true", "no address for api"),
            ):
                broken = per_tree(command)

                def read_broken(config: reader.Config = broken) -> list[reader.Block]:
                    return tree_services(decide(config), item)

                ok, detail = refused(read_broken, fragment)
                check_that(f"⛔ {name} is refused, so no address is read as some tree's", ok,
                           detail)
        finally:
            ADDRESSES_SECONDS = kept_seconds

        print("\nThe exit a role reads:")
        unconfigured: list[tuple[str, Callable[[], reader.Block]]] = [
            ("start", lambda: start(unstated, item, head)),
            ("check", lambda: check(record(), decide(unstated), item)),
        ]
        for what, call in unconfigured:
            try:
                call()
                check_that(f"⛔ `{what}` with no target configured is not-configured (exit 3)",
                           False, "it held")
            except TryItError as error:
                check_that(f"⛔ `{what}` with no target configured is not-configured (exit 3)",
                           _exit_for(error) == 3, f"{type(error).__name__}: {error}")
        check_that("and a refusal of a configured target is exit 1",
                   _exit_for(TryItError("refused")) == 1)

    print(f"\n{'FAILED' if failures else 'passed'}: {failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
