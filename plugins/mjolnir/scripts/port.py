#!/usr/bin/env python3
"""The ports: one contract, and what happens where an operation is absent.

The shared procedure names **the port and never the thing behind it**. This
is the command; the reading is `_ports.py`, over what `_port_contract.py`
states. They are every port the surface declares: they read the operation list and the
absent case out of the surface beside it -- `../config/schema.md`, each port
from the section its own marker sits in -- answer whether a given operation is
available here, and resolve the one that is not into the fallback the surface
states for it. ⛔ **Which sections those are is not written here.** Naming them
would be the list of ports the first bullet below says these files do not
carry, and the receipt is that it drifted: a sibling change renumbered a section
while this one was open, and every copy of the number had to be walked by hand. One implementation per kind is **discovered** -- a
module in that port's own package beside this one, naming the kind it answers
for -- so the contract itself knows none of them by name and nothing has to
remember an import.

⛔ **Which port is a parameter and never a branch.** § 26 states the marker that
declares one, and the three facts it carries: the key a project writes the kind
on, the section the operation list is read from, and the directory the
implementations live in. A second copy of this machine per port would be a second
place a fallback could be defaulted, which is exactly what the first bullet below
exists to prevent.

Three things it deliberately does not do:

  * **It carries no operation list and no fallback text of its own, and no list
    of ports.** All three are read at run time off the surface, so an operation
    added there is accepted here without this module changing, a fallback
    reworded there is reworded everywhere, and a port declared there is resolved
    here. `_port_suite.py` holds the three files to naming no tracker the surface
    declares, so a branch on one reddens the build rather than being noticed in
    review.
  * **It never raises on an absence, and never on the host being unreachable.**
    A capability that is missing, a role no status maps, a configuration with no
    tracker at all and a tracker whose adapter has not been built yet are four
    different outcomes and none of them is an error. Every one of them comes
    back as an `Outcome` naming the fallback taken. A **fifth** outcome is the
    host refusing to answer -- a timeout, a credential, a repository that is not
    there -- which is neither an absence nor the toolkit's mistake: it comes
    back as an `Outcome` too, with `failed` set so a role cannot read a broken
    call as a missing feature. An implementation reports it by raising
    `HostUnavailable`, which `_port_contract.py` declares rather than each tracker. An
    implementation whose tracker can perform an operation on one shape of a
    facet and not on the shape it was handed raises `AbsentForShape`, and that
    comes back as the absence it is -- the stated fallback, with the reason.

    What raises -- always with the key named, the way `config.py` refuses a
    configuration the surface does not allow -- is a statement that is
    **missing or ambiguous rather than absent**: a port's section stating no
    operation table, two tables stating one under it, an operation table under a
    section no port declares, a port asked for that no marker declares, an
    operation stated twice or in a row with a cell missing, an operation whose
    absent case is blank, an operation asked for or implemented that the surface
    does not state for that port, two adapters for one kind, a module in a port's
    package naming no kind or failing to import, a status word the configuration
    maps that its tracker cannot hold, a role mapped to two status words, and a
    reverse-edge trigger ruled twice. None of those is a tracker or a store that
    cannot do something; each is a text that does not say what the procedure is
    supposed to do. ⚠️ **The last two are one shape and are listed apart on
    purpose**: both are a configuration answering once-asked questions twice,
    and each names its own key, so a reader meeting either is sent to the key
    they would edit rather than to the shape they share.
  * **It does not decide what a role then does.** The port reports which
    fallback was taken; whether that stops the role is the role's business, the
    way `config.py` reports what a configuration cannot support without acting
    on it.

**A capability is the adapter's fact, not the project's** (§ 3). Nothing on the
surface lets a project claim an operation its tracker cannot do, so nothing here
reads one: the query goes to the implementation, which declares an operation by
implementing it.

Usage:
    port.py [--skills-root DIR]   print the tracker port's state here as JSON
    port.py --port <kind key>     print that port's state instead -- the key the
                                  kind is written on, which is its name
    port.py --ports               print every port the surface declares
"""

from __future__ import annotations

import argparse
import json
import os
import sys

import _deploy_checks as deploy_checks
import config
import found_work
import holder
from _ports import (
    ASKED_AS, ASKS_FIRST, CLOSE_ITEM, CLOSING_LIST, FILED_INTO, GROUPING_ITEMS, LINK_DEPENDENCY,
    MARK_RELEASED, OPEN_GROUPINGS, Outcome, Port, READ_CURRENT, READ_RELEASED, TRACKER,
    WRITE_BODY, WROTE_A_STATUS, _agreed_elsewhere, _filing_grouping, _mark_filed, _set_from,
    filing_grouping_refusal, identity_of, invocation_report, load as load, load_every, private_refusal,
    question_report, refusal_report, set_report, tracker_named,
)
from _values import ConfigError


def body_write_refusal(item: str, skills_root: str) -> str:
    import claim

    through = ("its text is corrected with `research.py correction` and "
               "`research.py write-corrections` (§ 47)")
    session = holder.identity()
    if not session:
        return ""
    try:
        wanted = claim.tracker_identifier(item, skills_root=skills_root)
        held = [one.item for one in found_work.standing_for(session, os.getcwd(), skills_root)
                if one.held]
        for one in held:
            if claim.tracker_identifier(one, skills_root=skills_root) == wanted:
                return f"this session holds item {wanted}, so {through}."
    except (claim.ClaimError, holder.HolderError, OSError) as error:
        return (f"whether this session holds item {item} could not be read ({error}). Where it "
                f"does, {through}.")
    return ""


def _umbrella_of(run: str, outcome: Outcome, root: str, start: int | None) -> dict[str, object]:
    created = identity_of(outcome.result)
    try:
        if created is None:
            raise deploy_checks.CheckError("the tracker's answer names no identifier")
        deploy_checks.created(root, run, str(created), holder.identity(), start)
    except (deploy_checks.CheckError, OSError) as error:
        return {"deploy_check": f"⛔ the item was created and the run {run!r} does not hold it: "
                f"{error}. Create no other. Name it with `deploy_check.py open --umbrella`"}
    return {"deploy_check": f"the run {run!r} holds {created} as its umbrella item"}


# --- entry point -----------------------------------------------------------


def _none_yet() -> list[str]:
    """An empty list for a repeated flag's default, one per flag."""
    return []


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="A port: what is available here, and what each absence does.",
    )
    parser.add_argument(
        "--skills-root",
        default=".",
        help="the root the configuration is resolved relative to; defaults to the "
        "working directory, which is where a role invoked inside a project finds it",
    )
    parser.add_argument(
        "--port",
        default=TRACKER,
        help="which port to report: the configuration key its kind is written on, "
        f"which is the port's name. Defaults to `{TRACKER}`, the port every role "
        "but the day log's asks for",
    )
    parser.add_argument(
        "--ports",
        action="store_true",
        help="report every port the surface declares rather than one",
    )
    parser.add_argument(
        "--root",
        help="which of § 1's named code roots to resolve the kind under, where "
        "this port's kind sits in a block a root may narrow and the project "
        "states it per root. Omitted, the project's own statement answers",
    )
    parser.add_argument(
        "--invoke",
        metavar="OPERATION",
        help="perform one of this port's operations rather than reporting it, and "
        "print the outcome. Every value is passed as written but a list, which "
        "`--argument` says how to write; an implementation holds what it will "
        "accept",
    )
    parser.add_argument(
        "--argument",
        action="append",
        default=_none_yet(),
        metavar="VALUE",
        help="one argument for `--invoke`, repeated in the order the operation "
        "takes them. Passed as text, except where the operation takes a list "
        "there: that one is written as a JSON array of strings, "
        "`--argument '[\"a\", \"b\"]'`, and anything else is refused",
    )
    parser.add_argument(
        "--type",
        metavar="NAME",
        help="the native type a `create_item` filing states (§ 4.1), in the "
        "tracker's own word. Omitted, the filing states none; an operation taking "
        "no type refuses it",
    )
    parser.add_argument(
        "--grouping-value",
        metavar="VALUE",
        help="the § 4.8 milestone a `create_item` filing places the item in, by its "
        "own value. Required where every grouping the project carries is a "
        "milestone and the tracker places it at creation; an operation that is not a filing refuses it",
    )
    parser.add_argument(
        found_work.ASKED_FLAG,
        metavar="WORDS",
        help="the person's own typed words asking for a `create_item` filing, quoted as "
        "they typed them, in a prompt or in an answer of their own to a question. Required where "
        "this session holds an item or has landed one, since work found then belongs to that item "
        "(§ Nothing is deferred), and held to the session's transcript. Words out of a message that "
        "speaks of filing and does not refuse it file, until the person calls the filing off. Any "
        f"other message of theirs files nothing: the call exits {ASKS_FIRST} and prints `question`, "
        "the question tool's input to put to the person as it stands, and the same call run again "
        "reads their answer. Any other operation refuses it",
    )
    parser.add_argument(
        found_work.ALSO_FLAG,
        metavar="TITLE",
        action="append",
        default=_none_yet(),
        help="the title of another item of the same request, repeated for each one. Read only where "
        "the person has to be asked, so that one question lists every title of the request and one "
        "answer covers them. Any other operation refuses it",
    )
    parser.add_argument(
        deploy_checks.FLAG,
        metavar="RUN",
        help="the run of the check of a deploy the item is the umbrella of, with `--invoke "
        "create_item`: the person's own start of that skill admits this one item, once (§ 63). "
        "Any other operation refuses it",
    )
    parser.add_argument(
        "--covers",
        metavar="FILE",
        help="the reading `covers.py check` holds, of what a blocked item needs against its "
        "blocker (§ 3). Required on `link_dependency`, and on a `create_item` whose body leaves "
        "something out; any other operation refuses it",
    )
    parser.add_argument(
        "--advance-to",
        metavar="ROLE",
        help="ask for an advance to one of § 4.2's status **roles**, never to a "
        "status word: the port resolves the role to the word this project mapped "
        "and § 4.2's writer guard decides. ⛔ This is the only route that reaches "
        "that guard -- `--invoke set_state` names the operation underneath it and "
        "is refused for exactly that reason",
    )
    parser.add_argument(
        "--revert-on",
        metavar="TRIGGER",
        help="ask for a step **back**, on one of § 32's triggers. The role it "
        "steps to is the project's own entry and never the caller's, and that "
        "entry's writer guard decides -- checked exactly as the forward one is. "
        "⛔ This is the only route that reaches the reverse edge: `--invoke "
        "set_state` is refused for the same reason it is refused for an advance, "
        "and ⚠️ a project ruling no edge for the trigger refuses the ask with "
        "`reversals` named, which is that facet working rather than an obstacle",
    )
    parser.add_argument(
        "--mark-released",
        metavar="GROUPING",
        nargs="?",
        const="",
        help="ask for one of § 4.8's groupings to be marked released, by the name "
        "that facet keys it on -- omitted where the project carries one. The "
        "writer read is § 4.8's `closed_by` and never a status's, and ⛔ this is "
        "the only route that reaches that guard: `--invoke mark_grouping_released` "
        "names the operation underneath it and is refused for the same reason the "
        "status move's is",
    )
    parser.add_argument(
        "--default-of",
        metavar="GROUPING",
        nargs="?",
        const="",
        help="the grouping one item goes into under § 4.8, by the name that facet "
        "keys it on -- omitted where the project carries one: the value given, "
        "else the project's map from `--from-value`, else `ask`. Under "
        "`default_by: position` the position is counted over `open_groupings` in "
        "the tracker's own order, and under `default_from: order` it is the first open "
        "one in the stated order",
    )
    parser.add_argument(
        "--from-value",
        metavar="VALUE",
        help="with `--default-of`: the item's value of the facet the map reads, as "
        "handed or already on the item -- never derived (§ 4.6)",
    )
    parser.add_argument(
        "--given",
        metavar="VALUE",
        help="with `--default-of`: the grouping given on the request, which wins "
        "over any map (§ 4.8)",
    )
    parser.add_argument(
        "--current-of",
        metavar="GROUPING",
        nargs="?",
        const="",
        help="the value the tracker itself marks open for one of § 4.8's "
        "groupings, by the name that facet keys it on -- omitted where the "
        "project carries one. Asked only under `current: discoverable`; the "
        "answer lists every open value, and none or several is the role's to ask",
    )
    parser.add_argument(
        "--released-of",
        metavar="GROUPING",
        nargs="?",
        const="",
        help="whether the value given with `--argument` of one of § 4.8's groupings "
        "carries the mark `mark_grouping_released` writes, by the name that facet "
        "keys the grouping on -- omitted where the project carries one. A read: "
        "nothing is written, and a value not answered is not released (§ 3)",
    )
    parser.add_argument(
        "--in-grouping",
        metavar="GROUPING",
        nargs="?",
        const="",
        help="the items the tracker holds in one of § 4.8's groupings, by the name "
        "that facet keys it on -- omitted where the project carries one. The "
        "grouping's own value goes in `--argument` where that facet says `stated`",
    )
    parser.add_argument(
        "--short-of",
        metavar="ROLE",
        help="which items in a set have not reached one of § 4.2's **roles**, "
        "which is § 33's precondition on a publishing target. The set is the one "
        "`--in-grouping` names, or the identifiers given with `--argument` read "
        "through `read_item` where no grouping is named -- § 33's two arms. The "
        "answer places every item and names the ones it could not, and it ⛔ "
        "carries no verdict about whether the target may be invoked",
    )
    parser.add_argument(
        "--excluding-for",
        metavar="TARGET",
        help="the § 33 deploy target whose `excludes` leaves items out of the set "
        "before `--short-of` places it, by the name the target is asked for by. "
        "Every item left out is reported under `excluded` with the label or type "
        "that left it out, and the bar reads none of them",
    )
    parser.add_argument(
        "--closing-of",
        metavar="CHANGE",
        help="whether what merging one change closes is what was meant, which is "
        "§ 3's comparison before a merge. Exits 0 where the two are the same, 1 "
        "where they differ, and 3 where the list could not be read",
    )
    parser.add_argument(
        "--intend",
        metavar="ITEM",
        action="append",
        default=_none_yet(),
        help="one item the change is meant to close, for `--closing-of`; repeated, "
        "and left off where it is meant to close none",
    )
    parser.add_argument(
        "--landing-text",
        metavar="TEXT",
        action="append",
        default=_none_yet(),
        help="text the merge call itself will supply, for `--closing-of`: a "
        "squash subject is the case",
    )
    parser.add_argument(
        "--as-writer",
        metavar="WRITER",
        default=ASKED_AS,
        help="which of § 4.2's writers the ask is made as. Defaults to the "
        "procedure, which is what every role but § 33's deploying one asks as",
    )
    parser.add_argument(
        "--approval",
        metavar="RECORD",
        help="with `--advance-to`: the address of the person's recorded go, for a status "
        "written `orderer` (§ 4.2). Handed, the procedure makes that move; omitted, it is "
        "refused for the person to make",
    )
    parser.add_argument(
        "--after-merge",
        metavar="ITEM",
        help="whose move the item's terminal status is once its change has merged, read on "
        "the item's own type's workflow and, for a status several writers reach, on the "
        "`--path` each handed (§ 4.2). The answer's `move` is `Port.after_merge`'s",
    )
    parser.add_argument(
        "--path",
        action="append",
        default=_none_yet(),
        metavar="PATH",
        help="one repository-relative path the item's change touched, for "
        "`--advance-to` or `--after-merge`; repeated. Read only where § 4.2's "
        "status states several writers with a class each",
    )
    parser.add_argument(
        "--empty-change",
        action="store_true",
        help="for `--advance-to`: the item was answered with no change, which "
        "§ 4.2's `empty` class answers. Never written beside `--path`",
    )
    parser.add_argument(
        "--no-check-paths",
        action="store_true",
        help="resolve without testing that the configured code root exists",
    )
    args = parser.parse_args(argv)
    skills_root: str = args.skills_root
    port_name: str = args.port
    every_port: bool = args.ports
    root: str | None = args.root
    invoked: str | None = args.invoke
    arguments: list[str] = args.argument
    filed_type: str | None = args.type
    filed_into: str | None = args.grouping_value
    advance_to: str | None = args.advance_to
    revert_on: str | None = args.revert_on
    mark_released: str | None = args.mark_released
    default_of: str | None = args.default_of
    from_value: str | None = args.from_value
    given_value: str | None = args.given
    current_of: str | None = args.current_of
    released_of: str | None = args.released_of
    in_grouping: str | None = args.in_grouping
    short_of: str | None = args.short_of
    excluding_for: str | None = args.excluding_for
    closing_of: str | None = args.closing_of
    intend: list[str] = args.intend
    landing_text: list[str] = args.landing_text
    as_writer: str = args.as_writer
    paths: list[str] = args.path
    approval: str | None = args.approval
    after_merge: str | None = args.after_merge
    empty_change: bool = args.empty_change
    no_check_paths: bool = args.no_check_paths
    covers_reading: str | None = args.covers

    if filed_type is not None and not invoked:
        print(
            "Refused: `--type` is what a filing states, so it is asked for with "
            "`--invoke create_item` and nothing else reads it.",
            file=sys.stderr,
        )
        return 2
    asked_words: str | None = args.asked
    if asked_words is not None and invoked != "create_item":
        print(
            f"Refused: `{found_work.ASKED_FLAG}` quotes what admits a filing, so it is "
            "asked for with `--invoke create_item` and nothing else reads it.",
            file=sys.stderr,
        )
        return 2
    also_titles: list[str] = args.also_title
    if also_titles and invoked != "create_item":
        print(
            f"Refused: `{found_work.ALSO_FLAG}` names the other items of a filing, so it is asked "
            "for with `--invoke create_item` and nothing else reads it.",
            file=sys.stderr,
        )
        return 2
    checked_deploy: str | None = args.deploy_check
    if checked_deploy is not None and invoked != "create_item":
        print(
            f"Refused: `{deploy_checks.FLAG}` names the run an umbrella item is filed for, so it "
            "is asked for with `--invoke create_item` and nothing else reads it.",
            file=sys.stderr,
        )
        return 2
    if covers_reading is not None and invoked not in ("create_item", LINK_DEPENDENCY):
        print(
            "Refused: `--covers` is the reading a filing and a relation are held to, so it is "
            f"asked for with `--invoke create_item` or `--invoke {LINK_DEPENDENCY}` and nothing "
            "else reads it.",
            file=sys.stderr,
        )
        return 2
    if filed_into is not None and invoked != "create_item":
        print(
            "Refused: `--grouping-value` is what a filing places the item in, so it is "
            "asked for with `--invoke create_item` and nothing else reads it.",
            file=sys.stderr,
        )
        return 2
    # ⛔ Performing an operation is a separate request from reporting one, and the
    # two are not combined. ⚠️ This exists because a port whose operations no role
    # can reach is a contract nobody can keep: the tracker port's roles have a
    # host client of their own to perform with, and § 26's has none -- its adapter
    # *is* the only writer. Without this the day-log role was told to call five
    # operations and left to compose a path by hand, which is the one thing its
    # own text forbids.
    # ⛔ The status move is asked for by **role**, through its own flag, and the
    # operation underneath it is refused by name. Without this refusal § 4.2's
    # writer guard is reachable from no invocation and avoidable from every one:
    # `--invoke set_state` goes straight to the implementation with a status word
    # the caller chose, which is the indirection § 3 forbids a role and the guard
    # § 33's advance rests on. ⚠️ It refuses rather than silently rerouting --
    # the two take different arguments, and a reroute would guess which.
    # ⛔ **Both directions, which is why the condition names both flags.** § 32
    # states that the reverse edge is checked exactly as the forward one is, so a
    # refusal that cleared only on `--advance-to` would leave the step back
    # reachable through the operation alone -- the guard avoidable in the one
    # direction whose writer is most often a person.
    if invoked == "set_state" and not (advance_to or revert_on):
        print(
            "Refused: `set_state` is reached through `--advance-to <role>` or "
            "`--revert-on <trigger>`, which resolve § 4.2's role and § 32's edge "
            "to the status word this project mapped and are where the writer "
            "guard sits. Naming the operation instead would write a status word "
            "the caller chose, past the guard.",
            file=sys.stderr,
        )
        return 2
    # ⛔ Neither direction at once. The two name different things -- a role to
    # advance into and a trigger to step back on -- and a call stating both has
    # asked for two moves on one item with nothing saying which happens first.
    if advance_to and revert_on:
        print(
            "Refused: `--advance-to` and `--revert-on` are two moves on one item "
            "and the order between them is stated nowhere. Ask for one.",
            file=sys.stderr,
        )
        return 2
    if approval is not None and not (advance_to and approval.strip()):
        print(
            "Refused: `--approval` is the person's recorded go for an `orderer` status, handed "
            "with `--advance-to` and naming where the go is recorded (§ 4.2).",
            file=sys.stderr,
        )
        return 2
    if after_merge is not None:
        try:
            answering = load(skills_root, port_name, root=root, check_paths=not no_check_paths)
            answer = answering.after_merge(after_merge, paths)
        except ConfigError as error:
            print(json.dumps(refusal_report(port_name, "after_merge", error), indent=2,
                             ensure_ascii=False))
            return 1
        print(json.dumps(answer, indent=2, ensure_ascii=False, default=str))
        return 0
    # ⛔ A path on any other route is a class nothing would read: § 32's reverse
    # edge carries a writer of its own and no class.
    if paths and not advance_to:
        print(
            "Refused: `--path` says which of § 4.2's classes an item is in, which "
            "only `--advance-to` and `--after-merge` read.",
            file=sys.stderr,
        )
        return 2
    # ⛔ `--empty-change` is the same kind of statement as `--path`, read by the
    # same route, and never beside it: the two describe one change two ways.
    if empty_change and not advance_to:
        print(
            "Refused: `--empty-change` says an item was answered with no change, "
            "which only `--advance-to` reads (§ 4.2).",
            file=sys.stderr,
        )
        return 2
    if empty_change and paths:
        print(
            "Refused: `--empty-change` and `--path` are two descriptions of one "
            "change, and § 4.2 reads one.",
            file=sys.stderr,
        )
        return 2
    # ⛔ The close is reached through the move that decides who may make it, and
    # never by name, for `set_state`'s reason above.
    if invoked == CLOSE_ITEM:
        print(
            f"Refused: `{CLOSE_ITEM}` is reached through `--advance-to terminal "
            "--empty-change`, where § 4.2's writer guard decides the move first. "
            "Naming the operation would close an item no writer was held to.",
            file=sys.stderr,
        )
        return 2
    if invoked == WRITE_BODY and arguments:
        why = body_write_refusal(arguments[0], skills_root)
        if why:
            print(f"Refused: {why}", file=sys.stderr)
            return 2
    # ⛔ The same refusal for the grouping close, and for the same reason one
    # direction over: § 4.8's `closed_by` guard sits inside `--mark-released`, so
    # naming the operation would close a grouping past the one writer check the
    # surface states for it. ⚠️ Independent of the status guard above rather than
    # folded into it -- the two read different keys about different objects, and a
    # single refusal would have had to pick one of them to name.
    if invoked == MARK_RELEASED and mark_released is None:
        print(
            f"Refused: `{MARK_RELEASED}` is reached through `--mark-released "
            "[<grouping>]`, which reads § 4.8's `closed_by` for that grouping and "
            "is where its writer guard sits. Naming the operation instead would "
            "mark a release past the guard -- and, where a person writes it, "
            "past a writer that is a person.",
            file=sys.stderr,
        )
        return 2
    if invoked == READ_CURRENT and current_of is None:
        print(
            f"Refused: `{READ_CURRENT}` is reached through `--current-of "
            "[<grouping>]`, which hands the implementation § 4.8's block for that "
            "grouping and refuses one whose `current` is `stated`.",
            file=sys.stderr,
        )
        return 2
    if invoked == READ_RELEASED and released_of is None:
        print(
            f"Refused: `{READ_RELEASED}` is reached through `--released-of "
            "[<grouping>] --argument <value>`, which hands the implementation § 4.8's "
            "block for that grouping.",
            file=sys.stderr,
        )
        return 2
    if invoked == OPEN_GROUPINGS:
        print(
            f"Refused: `{OPEN_GROUPINGS}` is reached through `--default-of "
            "[<grouping>]`, which hands the implementation § 4.8's block for that "
            "grouping and counts a positional default over what it answers.",
            file=sys.stderr,
        )
        return 2
    if (from_value is not None or given_value is not None) and default_of is None:
        print(
            "Refused: `--from-value` and `--given` are `--default-of`'s inputs, and "
            "asked without it they answer nothing (§ 4.8).",
            file=sys.stderr,
        )
        return 2
    if default_of is not None:
        if every_port:
            print(
                "Refused: `--default-of` reads one grouping on one port, so it is "
                "not asked of every port at once.",
                file=sys.stderr,
            )
            return 2
        try:
            answering = load(
                skills_root,
                port_name,
                root=root,
                check_paths=not no_check_paths,
            )
            answer = answering.default_in(
                default_of or None, from_value=from_value, given=given_value
            )
        except ConfigError as error:
            print(
                json.dumps(
                    refusal_report(port_name, OPEN_GROUPINGS, error),
                    indent=2,
                    ensure_ascii=False,
                )
            )
            return 1
        print(json.dumps(answer, indent=2, ensure_ascii=False, default=str))
        return 1 if answer.get("source") == "none_open" else 0
    if current_of is not None:
        if every_port:
            print(
                "Refused: `--current-of` reads one grouping on one port, so it is "
                "not asked of every port at once.",
                file=sys.stderr,
            )
            return 2
        try:
            answering = load(
                skills_root,
                port_name,
                root=root,
                check_paths=not no_check_paths,
            )
            outcome = answering.current_in(current_of or None)
        except ConfigError as error:
            print(
                json.dumps(
                    refusal_report(port_name, READ_CURRENT, error),
                    indent=2,
                    ensure_ascii=False,
                )
            )
            return 1
        print(
            json.dumps(
                invocation_report(answering.name, READ_CURRENT, outcome),
                indent=2,
                ensure_ascii=False,
                default=str,
            )
        )
        return 0 if outcome.performed else 1
    if released_of is not None:
        if every_port:
            print(
                "Refused: `--released-of` reads one grouping on one port, so it is "
                "not asked of every port at once.",
                file=sys.stderr,
            )
            return 2
        try:
            answering = load(
                skills_root,
                port_name,
                root=root,
                check_paths=not no_check_paths,
            )
            outcome = answering.released_in(released_of or None, *arguments)
        except ConfigError as error:
            print(
                json.dumps(
                    refusal_report(port_name, READ_RELEASED, error),
                    indent=2,
                    ensure_ascii=False,
                )
            )
            return 1
        print(
            json.dumps(
                invocation_report(answering.name, READ_RELEASED, outcome),
                indent=2,
                ensure_ascii=False,
                default=str,
            )
        )
        return 0 if outcome.performed else 1
    if mark_released is not None:
        if every_port:
            print(
                "Refused: `--mark-released` marks one grouping on one port, so it "
                "is not asked of every port at once.",
                file=sys.stderr,
            )
            return 2
        try:
            answering = load(
                skills_root,
                port_name,
                root=root,
                check_paths=not no_check_paths,
            )
            outcome = answering.mark_released(
                mark_released or None,
                *arguments,
                as_writer=as_writer,
            )
        except ConfigError as error:
            print(
                json.dumps(
                    refusal_report(port_name, MARK_RELEASED, error),
                    indent=2,
                    ensure_ascii=False,
                )
            )
            return 1
        print(
            json.dumps(
                invocation_report(answering.name, MARK_RELEASED, outcome),
                indent=2,
                ensure_ascii=False,
                default=str,
            )
        )
        return 0 if outcome.performed else 1

    if (intend or landing_text) and closing_of is None:
        print(
            "Refused: `--intend` and `--landing-text` say what one change is "
            "compared with, and `--closing-of` names no change.",
            file=sys.stderr,
        )
        return 2
    if closing_of is not None:
        if every_port:
            print(
                "Refused: what a merge closes is one port's answer, so it is not "
                "asked of every port at once.",
                file=sys.stderr,
            )
            return 2
        try:
            answering = load(
                skills_root,
                port_name,
                root=root,
                check_paths=not no_check_paths,
            )
            verdict = answering.closing_against(
                closing_of, intend, tuple(landing_text)
            )
        except ConfigError as error:
            print(
                json.dumps(
                    refusal_report(port_name, CLOSING_LIST, error),
                    indent=2,
                    ensure_ascii=False,
                )
            )
            # ⛔ 2 and never 1: a question that could not be put is not a merge
            # that closes the wrong items.
            return 2
        print(json.dumps(verdict, indent=2, ensure_ascii=False))
        exits: dict[object, int] = {True: 0, False: 1, None: 3}
        return exits[verdict["matches"]]

    if excluding_for and not short_of:
        print(
            "Refused: `--excluding-for` narrows the set `--short-of` places, so "
            "it is asked with that flag and never alone.",
            file=sys.stderr,
        )
        return 2
    if in_grouping is not None or short_of:
        if every_port:
            print(
                "Refused: the publishing set and the bar it is held to are one "
                "project's on one port, so neither is asked of every port at once.",
                file=sys.stderr,
            )
            return 2
        try:
            answering = load(
                skills_root,
                port_name,
                root=root,
                check_paths=not no_check_paths,
            )
            read_grouping: Outcome | None = None
            held: list[object]
            if in_grouping is not None:
                read_grouping = answering.items_in(
                    in_grouping or None, *arguments
                )
                # ⛔ An unread grouping is not an empty one. The capability's own
                # fallback says what happens instead, and the exit status below
                # carries it: a set nobody could read is never a set that cleared
                # a bar (§ 2's absence-of-signal rule, § 3's stated fallback).
                held = _set_from(read_grouping)
            else:
                # ⛔ Each identifier is read through the port's own `read_item`,
                # and an item it could not answer about goes into the set
                # **unread** rather than being dropped: § 33's precondition
                # reports what it could not place, and an item quietly left out
                # would make a held release read as a clear one.
                held = []
                for given in arguments:
                    read = answering.invoke("read_item", given)
                    held.append(read.result if read.performed else {"unread": given})
            excludes = (
                answering.excludes_of(excluding_for)
                if excluding_for
                else None
            )
            bar = (
                answering.short_of(short_of, [config.as_value(one) for one in held], excludes)
                if short_of
                else None
            )
        except ConfigError as error:
            print(
                json.dumps(
                    refusal_report(
                        port_name,
                        WROTE_A_STATUS if short_of else GROUPING_ITEMS,
                        error,
                    ),
                    indent=2,
                    ensure_ascii=False,
                )
            )
            return 1
        reported = set_report(answering.name, read_grouping, held, bar)
        print(json.dumps(reported, indent=2, ensure_ascii=False, default=str))
        # ⛔ Nonzero where the grouping could not be read, or where anything is
        # short **or unanswered**: each of the three is a precondition a target
        # has not cleared, and a set nobody could place is not a clear one.
        if read_grouping is not None and not read_grouping.performed:
            return 1
        if bar is None:
            return 0
        return 0 if not (bar["short"] or bar["unanswered"]) else 1
    if advance_to or revert_on:
        if every_port:
            print(
                "Refused: a status move touches one item on one port, so it is "
                "not asked of every port at once.",
                file=sys.stderr,
            )
            return 2
        try:
            answering = load(
                skills_root,
                port_name,
                root=root,
                check_paths=not no_check_paths,
            )
            # ⛔ One shared branch for the two directions, which is § 32's rule
            # read as code: the reports, the exit status and the refusal handling
            # are the same because a reverse move reported differently from a
            # forward one is a move a reader weighs differently.
            outcome = (
                answering.revert_to(
                    revert_on, *arguments, as_writer=as_writer
                )
                if revert_on
                else answering.advance_to(
                    advance_to or "",
                    *arguments,
                    as_writer=as_writer,
                    paths=paths,
                    approval=approval,
                    empty_change=empty_change,
                )
            )
        except ConfigError as error:
            print(
                json.dumps(
                    refusal_report(port_name, "set_state", error),
                    indent=2,
                    ensure_ascii=False,
                )
            )
            return 1
        print(
            json.dumps(
                invocation_report(answering.name, "set_state", outcome),
                indent=2,
                ensure_ascii=False,
                default=str,
            )
        )
        return 0 if outcome.performed else 1

    if invoked:
        if every_port:
            print(
                "Refused: `--invoke` performs one port's operation, so it is not "
                "asked of every port at once.",
                file=sys.stderr,
            )
            return 2
        loaded: list[Port] = []

        def answering_port() -> Port:
            if not loaded:
                loaded.append(load(
                    skills_root,
                    port_name,
                    root=root,
                    check_paths=not no_check_paths,
                ))
            return loaded[0]

        import covers  # noqa: PLC0415

        private = private_refusal(invoked, arguments, skills_root, filed_type)
        if private:
            print(f"Refused: {private}", file=sys.stderr)
            return 2
        filing = found_work.Verdict()
        covered: dict[str, object] = {}
        if invoked == LINK_DEPENDENCY and covers_reading is None:
            print(f"Refused: {covers.NO_READING}.", file=sys.stderr)
            return 2
        try:
            if invoked == "create_item":
                # ⛔ Before the port is loaded: a filing this session may not make is refused
                # whatever its configuration says, and before anything is asked of the host.
                # The tracker is named, and so the port loaded, only for a question.
                if not _agreed_elsewhere(skills_root):
                    filing = found_work.create_verdict(
                        asked_words, title=arguments[0] if arguments else "",
                        tracker=lambda: tracker_named(answering_port()),
                        session=holder.identity(), cwd=os.getcwd(), skills_root=skills_root,
                        also=tuple(also_titles), deploy_check=checked_deploy,
                    )
                if filing.refusal:
                    print(f"Refused: {filing.refusal}.", file=sys.stderr)
                    return 2
                uncovered = covers.create_refusal(
                    covers_reading, arguments[0] if arguments else "",
                    arguments[1] if len(arguments) > 1 else "",
                    answering_port() if covers_reading is not None else None, skills_root,
                )
                if uncovered:
                    print(f"Refused: {uncovered}.", file=sys.stderr)
                    return 2
            if invoked == LINK_DEPENDENCY and covers_reading is not None:
                if len(arguments) != 2:
                    print(f"Refused: `{LINK_DEPENDENCY}` takes the blocked item and then its "
                          "blocker, and nothing else.", file=sys.stderr)
                    return 2
                uncovered, covered = covers.link_verdict(
                    covers_reading, arguments[0], arguments[1], answering_port(), skills_root)
                if uncovered:
                    print(f"Refused: {uncovered}.", file=sys.stderr)
                    return 2
            answering = answering_port()
            stated: dict[str, object] = {} if filed_type is None else {"type": filed_type}
            if invoked == "create_item":
                unplaced = filing_grouping_refusal(*_filing_grouping(answering), filed_into)
                if unplaced is not None:
                    print(f"Refused: {unplaced}.", file=sys.stderr)
                    return 2
                if filed_into is not None:
                    stated[FILED_INTO] = filed_into
                if filing.question is not None:
                    print(json.dumps(
                        question_report(answering.name, invoked, filing.why, filing.question),
                        indent=2, ensure_ascii=False))
                    return ASKS_FIRST
            outcome = answering.invoke(
                invoked,
                *answering.from_command_line(invoked, arguments),
                **stated,
            )
        except ConfigError as error:
            # ⛔ Reported as a refusal and never as a traceback. A value the
            # configuration states badly, or an operation this port does not
            # state, is an answer a role can put in its report -- and the
            # alternative measured here was a raw exception reaching a role that
            # had been told the absence would be reported to it.
            print(
                json.dumps(
                    refusal_report(port_name, invoked, error),
                    indent=2,
                    ensure_ascii=False,
                )
            )
            return 1
        said = {**invocation_report(answering.name, invoked, outcome), **covered}
        if (invoked == "create_item" and (outcome.performed or outcome.failed)
                and len(arguments) > 1):
            said.update(_mark_filed(arguments, outcome, skills_root))
        if checked_deploy is not None and outcome.performed:
            said.update(_umbrella_of(checked_deploy, outcome, skills_root, filing.start))
        if asked_words is not None:
            # Printed so whoever reads the reply can judge them, and as the person's only where
            # they are: a session that took no item files without them, and they went unchecked.
            # Beside them stands what they were about, a `file` or a yes naming no work itself.
            said.update(found_work.asked_report(
                asked_words, filing.request
                or found_work.typed_request(asked_words, holder.identity())))
        print(
            json.dumps(
                said,
                indent=2,
                ensure_ascii=False,
                default=str,
            )
        )
        return 0 if outcome.performed else 1

    # ⛔ One port by default and never all of them. A role reads this output for
    # the fallbacks it must take, and a report carrying a second port's fallbacks
    # is a role being handed decisions about a store it is not writing to.
    out: dict[str, object]
    try:
        if every_port:
            every = load_every(skills_root, check_paths=not no_check_paths)
            out = {"ports": {name: port.to_dict() for name, port in every.items()}}
        else:
            out = load(
                skills_root,
                port_name,
                root=root,
                check_paths=not no_check_paths,
            ).to_dict()
    except ConfigError as error:
        print(str(error), file=sys.stderr)
        return 1
    print(json.dumps(out, indent=2, ensure_ascii=False, sort_keys=False))
    return 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
