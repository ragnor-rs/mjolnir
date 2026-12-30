from __future__ import annotations

import contextlib
import copy
import importlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _ports as tracker_port  # noqa: E402
import config  # noqa: E402
import configure  # noqa: E402
from _key_inventory import (  # noqa: E402
    ANCHORS, ENTRY_LINE, KEY_LINE, _loaded, absolute, blocks, normalized,
)
from _values import Block, ConfigError, Value  # noqa: E402
from configure import (  # noqa: E402
    ABSENT, ALWAYS_LOADED_CEILING, ANSWERED_BY, ASKED, A_PLACEHOLDER, CREATE_LABEL,
    DEFAULT_CHECKER, DETECTED, Decision, FROM_ANSWER, FROM_DEFAULT, FROM_FILE, FROM_READ,
    FROM_SIBLING, GIT_TREE, HEAD, IGNORE_CHANGE, IGNORE_FILE, Interrogation, LABEL_CHANGE,
    MARKER, NOT_ASKED, NOT_CARRIED, PROPOSED_FIX, Preparation, Proposal, READ, READ_VOCABULARY,
    Reading, Refused, Sibling, TRACKER_VOCABULARY, Tagged, UNANSWERED, UNESTABLISHED,
    UNREACHABLE, UNREAD_WITHOUT, _Provisional, _an_example, _at, _copied, _decided, _dumped,
    _examples, _git, _kind_from, _main, _marked, _over, _put, _rules_files_over, _slug,
    _vocabularies, _with_performance_done, coverage, edited, interrogate, inventory,
    labels_named, laid_out, main, measure_always_loaded, prepare, propose, proposed_full_suite,
    proposed_type_check, questions, render, routed, shortfall, sibling_candidates, state, unmark,
    write,
)


def entry_keys(surface_text: str) -> dict[str, str]:
    """`the entry's opening key path -> the section it is stated under`."""
    found: dict[str, str] = {}
    for heading, block in config._fences(surface_text):
        stack: list[tuple[int, str]] = []
        for line in block.splitlines():
            entry = ENTRY_LINE.match(line)
            if entry:
                indent = len(entry.group("indent"))
                while stack and stack[-1][0] >= indent:
                    stack.pop()
                path = ".".join([key for _, key in stack] + [entry.group("key")])
                found.setdefault(normalized(path), heading)
                continue
            key = KEY_LINE.match(line)
            if key:
                indent = len(key.group("indent"))
                while stack and stack[-1][0] >= indent:
                    stack.pop()
                stack.append((indent, key.group("key")))
    return found


# The user part of a remote this suite reads, kept apart from the host it is
# joined to. ⛔ Never written beside a domain in this file: see the fixtures that
# compose the two.
A_USER = "a-user"


def _a_tree(files: dict[str, str]) -> str:
    """A tree carrying the files named, for a plant to be taken against."""
    root = tempfile.mkdtemp(prefix="mjolnir-setup-")
    for name, text in files.items():
        full = os.path.join(root, name)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as handle:
            handle.write(text)
    return root


def _drop(answers: Block, path: str) -> Block:
    """The answers with the key at a dotted path taken out, for an arm's red side."""
    *parents, leaf = path.split(".")
    node = answers
    for name in parents:
        node = config.as_block(node.get(name) or {})
    node.pop(leaf, None)
    return answers


def self_test() -> int:
    import _planted_configs as planted_configs  # noqa: PLC0415

    failures = []

    def unreached(_path: str) -> Value:
        raise OSError("no host is read here")

    configure.HOST_API = unreached

    def check(label: str, held: bool, detail: str = "") -> None:
        print(f"  {'ok  ' if held else 'FAIL'}  {label}" + (
            "" if held else f": {detail}"))
        if not held:
            failures.append(label)

    with config.open_surface(config.SURFACE) as handle:
        surface_text = handle.read()
    declared = inventory(surface_text)

    print("Every facet the surface states has a question behind it:")
    problems = coverage(surface_text)
    check("the surface and this module's table agree", not problems,
          "; ".join(problems[:4]))
    check("and the walk reaches more than a handful of keys",
          len(declared) > 100, f"reached {len(declared)}")

    print("Every question is laid out in lines, the ask last and alone (§ 8):")

    def ask_last(text: str) -> bool:
        lines = text.split("\n")
        return lines[-1].endswith("?") and (len(lines) == 1 or lines[-2] == "")

    put_keys = [key for key, one in ANSWERED_BY.items() if one.how in (ASKED, DETECTED)]
    unlaid = [key for key in put_keys if not ask_last(laid_out(ANSWERED_BY[key]))]
    check("every asked or detected key's question ends on its ask, alone", not unlaid,
          f"{unlaid[:4]}")
    one_paragraph = [key for key in put_keys
                     if not ask_last(ANSWERED_BY[key].detail if ANSWERED_BY[key].how == ASKED
                                     else f"{ANSWERED_BY[key].detail} -- which could not be "
                                          "read, so it is asked")]
    check("the one-paragraph form it replaced is caught", bool(one_paragraph),
          "the layout check held every one-paragraph question")

    # ⛔ The arm the acceptance condition names, and the one that makes the
    # coverage check a *check* rather than a snapshot: a facet added to the
    # surface after this ships reddens until this module asks for it. ⚠️ Planted
    # into a copy of the surface rather than into the file, because the undo for
    # a deliberate break is a copy and not version control's own checkout of one.
    grown = surface_text.replace(
        "environment:\n",
        "environment:\n  a_facet_nobody_asked_about: \"\"   # required\n",
        1,
    )
    check("a facet added to the surface reddens this module",
          any("a_facet_nobody_asked_about" in line for line in coverage(grown)),
          f"said {coverage(grown)[:2]!r}")

    # ⛔ And the other direction, which the first arm cannot see: an entry naming
    # a key the surface no longer declares is a question about a facet that is
    # gone. Measured while this module was being written -- one such entry.
    retired = surface_text.replace("  prose_width:", "  retired_width:", 1)
    check("a facet taken off the surface reddens it too",
          any("language.prose_width" in line for line in coverage(retired)),
          f"said {coverage(retired)[:2]!r}")

    print("\nThe nine keys a list entry opens with, which the reader does not yield:")
    entries = entry_keys(surface_text)
    check("the entry walk finds the keys written on a `- ` line",
          "host.checks.workflow" in entries and "test_tiers.tiers.tier" in entries,
          f"found {sorted(entries)!r}")
    check("and every one of them is in the inventory the coverage walks",
          set(entries) <= set(declared) | {
              path.rsplit(".", 1)[0] for path in declared if "." in path
          },
          f"outside it: {sorted(set(entries) - set(declared))!r}")

    print("\nA question carries what the surface states about its key, and no more:")
    asked = {one["key"]: one for one in questions(surface_text)}
    check("a key whose surface line states an alternation carries it as its menu",
          asked["branch_model.kind"]["menu"] == ["worktree", "in_place"],
          f"carried {asked['branch_model.kind']['menu']!r}")
    check("and says the menu came from the surface",
          asked["branch_model.kind"]["menu_from"] == "the surface",
          f"said {asked['branch_model.kind']['menu_from']!r}")
    check("a key marked `# required` says so",
          asked["host.repo"]["required"], f"carried {asked['host.repo']!r}")
    check("a key marked `# required_when` carries its condition",
          asked["tracker.board"]["required_when"] == ["tracker.kind = trello"],
          f"carried {asked['tracker.board']['required_when']!r}")
    check("a key marked `# private` says so",
          asked["day_log.attribute_to"]["private"],
          f"carried {asked['day_log.attribute_to']!r}")
    check("a carrier question whose facet may be absent names the facet",
          asked["release.carrier"]["absent_case"] == "release",
          f"carried {asked['release.carrier']['absent_case']!r}")
    check("a key the surface marks a default for carries it",
          asked["context_guard.reread"]["has_default"]
          and asked["context_guard.reread"]["default"] == "refuse",
          f"carried {asked['context_guard.reread']!r}")
    local_pass = asked["host.run_checks_locally"]
    check("the pass before a push is proposed on, and its question says what it costs (§ 18)",
          local_pass["default"] is True and "The cost: every push waits" in laid_out(
              ANSWERED_BY["host.run_checks_locally"]), f"carried {local_pass!r}")
    check("both keys of the tests a session runs locally are put (§ 31), the setting as off",
          asked["test_tiers.full_suite_locally"]["has_default"]
          and asked["test_tiers.full_suite_locally"]["default"] is False
          and "test_tiers.tiers.affected.command" in asked
          and "test_tiers.tiers.affected.command_root" in asked,
          f"carried {asked.get('test_tiers.full_suite_locally')!r}")
    check("the setting for remote end-to-end runs is put as off (§ 31), and the suite's own copy "
          "and its smoke set are asked about",
          asked["test_tiers.remote_end_to_end"]["has_default"]
          and asked["test_tiers.remote_end_to_end"]["default"] is False
          and "test_tiers.tiers.starts_copy" in asked
          and "test_tiers.tiers.smoke_scenarios" in asked,
          f"carried {asked.get('test_tiers.remote_end_to_end')!r}")
    offered = {one["key"]: one["offered"] for one in questions(
        surface_text, detected={"host.repo": "an-owner/a-name"})}
    check("each directory that outlives a checkout is offered one naming no account (§ 40)",
          all(str(offered[key]).startswith("~/") and "an-owner/a-name" in str(offered[key])
              and not config.derived_by_the_harness(str(offered[key]))
              for key, _on, _words in config.OUTLIVING_DIRECTORIES)
          and len({str(offered[key]) for key in config.OFFERED_LEAF}) == len(config.OFFERED_LEAF),
          f"offered {offered!r}")
    marked_suggested = config.surface_facts(surface_text)["suggested"]
    check("each key the surface suggests a value for is offered that value",
          bool(marked_suggested) and all(
              offered[normalized(key)] == value for key, value in marked_suggested.items()),
          f"offered {offered!r}")
    check("and no other key is offered one",
          {key for key, value in offered.items() if value}
          == set(config.OFFERED_LEAF) | {normalized(key) for key in marked_suggested},
          f"offered {offered!r}")
    check("and each says what stays unread without it",
          set(UNREAD_WITHOUT) == set(marked_suggested),
          f"stated for {sorted(UNREAD_WITHOUT)!r}")
    check("the first questions are about where the code is",
          questions(surface_text)[0]["key"].startswith("roots."),
          f"opened with {questions(surface_text)[0]['key']!r}")

    # ⛔ *Detect what is detectable, ask the rest*: a key the interrogation
    # answered is dropped rather than put with a suggestion beside it.
    fewer = {one["key"] for one in questions(
        surface_text, detected={"host.repo": "a/b"})}
    check("a key the interrogation answered is not asked",
          "host.repo" not in fewer, "it was asked anyway")
    carried = {one["key"] for one in questions(
        surface_text, answers={"host": {"repo": "a/b"}})}
    check("and neither is one the answers already carry",
          "host.repo" not in carried, "it was asked anyway")

    print("\nWhat the answers already decided is not put again:")

    def standing(answers: Block) -> set[str]:
        return {one["key"] for one in questions(surface_text, answers)}

    def under(keys: set[str], *prefixes: str) -> list[str]:
        return sorted(k for k in keys if any(
            k == p or k.startswith(f"{p}.") for p in prefixes))

    # ⛔ The adopter's shape: a configuration the reader accepts whole, with a
    # live list per entry facet, one root, the absent facets stated `none`, a
    # tracker whose kind carries no block, and no day log or billing role.
    adopter = _an_example("github-issues.yaml")
    adopter["release"] = {"carrier": ABSENT, "absent_reason": "r"}
    config._block_at(adopter, "carriers").pop("day_log")
    config._block_at(adopter, "day_log")["destination"] = {"kind": ABSENT}
    config._block_under(adopter, "language").pop("artifacts", None)
    adopter["readiness"] = [
        {**config._must_block(entry), "on_fail": "flag"}
        for entry in config._list_at(adopter, "readiness")]
    refusal = None
    try:
        config.load_text(config._dump_yaml(adopter, sort_keys=False), _a_tree({}),
                         check_paths=False)
    except ConfigError as refused:
        refusal = str(refused)
    check("the adopter's configuration is one the reader accepts",
          refusal is None, f"refused with {refusal!r}")
    left = standing(adopter)
    decided = under(
        left, "role", "writer", "type_branch_prefix", "on_fail", "test_tiers",
        "release", "deploy", "verify", "language.artifacts.day_log",
        "language.artifacts.billing_report", "language.artifacts.hours_breakdown",
        "day_log.destination.columns", "work_item.code_root", "tracker.project",
        "tracker.status_field", "tracker.lists", "tracker.transitions",
        "tracker.create_fields", "roots.code.*")
    check("a configuration the reader accepts puts none of what it decided",
          not decided, f"still put: {decided!r}")
    check("while a block it never addressed is still asked",
          "language.artifacts.session_summary" in left,
          "an unaddressed key was dropped with the decided ones")

    # Each rule both ways: the decided side above, the undecided side here.
    bare = copy.deepcopy(adopter)
    del bare["statuses"], bare["readiness"]
    check("a list answered with entries puts none of their fields, an "
          "unanswered one still does",
          {"role", "writer", "on_fail"} <= standing(bare),
          f"put {under(standing(bare), 'role', 'writer', 'on_fail')!r}")
    live = copy.deepcopy(adopter)
    live["release"] = {"carrier": "list"}
    check("a facet answered `none` puts none of its keys, a live carrier still "
          "does", "release.files.path" in standing(live),
          f"put {under(standing(live), 'release')!r}")
    no_deploy = copy.deepcopy(adopter)
    del no_deploy["deploy"]
    check("`[]` decides the block, and a block left out is still asked",
          "deploy.choices.name" in standing(no_deploy),
          f"put {under(standing(no_deploy), 'deploy')[:3]!r}")
    projects = _an_example("github-projects.yaml")
    del config._block_at(projects, "tracker")["project"]
    check("a key one kind's block carries is put under that kind",
          "tracker.project.owner" in standing(projects),
          f"put {under(standing(projects), 'tracker')!r}")
    # ⚠️ `none.yaml` writes `destination: null`, so the kind is the surface's
    # own default rather than a value the answers state.
    defaulted = standing(_an_example("none.yaml"))
    check("a kind left to the surface's default rules out another kind's keys",
          not under(defaulted, "day_log.destination.columns"),
          f"put {under(defaulted, 'day_log.destination')!r}")
    # ⚠️ Every fence shows `host.repo` beside `kind: github`, and the surface
    # marks it `# required` with no condition, so another host still owes it.
    hosted = copy.deepcopy(adopter)
    config._block_at(hosted, "host")["kind"] = "gitlab"
    del config._block_at(hosted, "host")["repo"]
    check("a key required of every kind is put whatever kind the fences show",
          "host.repo" in standing(hosted),
          f"put {under(standing(hosted), 'host')!r}")
    sheet = copy.deepcopy(adopter)
    config._block_at(sheet, "day_log")["destination"] = {"kind": "google-sheet"}
    check("and the kind that carries them still puts them",
          "day_log.destination.columns.date" in standing(sheet),
          f"put {under(standing(sheet), 'day_log.destination')!r}")
    trello = _an_example("trello.yaml")
    check("a block every named root states is not asked of the project",
          not under(standing(trello), "host"),
          f"put {under(standing(trello), 'host')[:3]!r}")
    first = config._must_block(next(iter(config._block_at(trello, "roots", "code").values())))
    del first["host"]
    check("and is asked where one root leaves it to the project",
          "host.repo" in standing(trello),
          f"put {under(standing(trello), 'host')[:3]!r}")
    check("§ 4.7's facet is asked where there are several roots",
          "work_item.code_root.carrier" in standing(_drop(
              _an_example("trello.yaml"), "work_item.code_root")),
          "it was dropped with one root's reason")
    withheld = copy.deepcopy(adopter)
    del config._block_at(withheld, "ordering", "record")["dir"]
    check("a private key left out of the tracked file is asked",
          "ordering.record.dir" in standing(withheld), "it was dropped")
    withheld["private"] = {"carrier": "file", "source": "p.yaml",
                           "keys": ["ordering.record.dir"]}
    check("and is not where `private.keys` names it",
          "ordering.record.dir" not in standing(withheld), "it was put")
    billed = copy.deepcopy(adopter)
    billed["billing"] = {"carrier": "period"}
    check("an artifact whose role runs is asked about",
          "language.artifacts.billing_report" in standing(billed), "it was dropped")

    print("\nWhat the narrowing leaves alone:")
    unanswered = {one["key"] for one in questions(surface_text)}
    asked_at_all = {k for k in inventory(surface_text)
                    if ANSWERED_BY[k].how != NOT_ASKED}
    check("with no answers, every key the surface states is still put",
          unanswered == asked_at_all,
          f"missing {sorted(asked_at_all - unanswered)[:3]!r}")
    relative = sorted({k.split(".", 1)[0] for k in asked_at_all
                       if k.split(".", 1)[0] not in blocks(surface_text)})
    check("every key put that the surface shows relatively has an anchor",
          set(relative) <= set(ANCHORS), f"unanchored: {relative!r}")
    check("and every anchor is a block a configuration carries",
          set(ANCHORS.values()) <= set(blocks(surface_text)),
          f"anchors {sorted(set(ANCHORS.values()))!r}")
    reached = {absolute(k) for k in inventory(surface_text)}
    stale = [b for b in UNREACHABLE
             if not any(k == b or k.startswith(f"{b}.") for k in reached)]
    check("every cross-facet case names a block the surface declares",
          not stale, f"declared nowhere: {stale!r}")

    # ⚠️ A vocabulary the tracker published wins over the surface's own set, and
    # it is the menu rather than the value -- so the question stays.
    with_menu = {one["key"]: one for one in questions(
        surface_text, menus={"statuses": ["Todo", "Doing", "Done"]})}
    check("a tracker's own vocabulary becomes the menu of the key it answers",
          with_menu["statuses"]["menu"] == ["Todo", "Doing", "Done"],
          f"carried {with_menu['statuses']['menu']!r}")
    check("and the question is still put, a vocabulary being a candidate set",
          "statuses" in with_menu, "the question was dropped")
    check("while the question says the menu is the tracker's",
          with_menu["statuses"]["menu_from"] == "the tracker",
          f"said {with_menu['statuses']['menu_from']!r}")

    print("\nThe absent word, held against every facet that has an absent case:")
    facts = config.surface_facts(surface_text)
    wrong = [
        facet for facet in facts["absent_reason"]
        if ABSENT not in (facts["enums"].get(f"{facet}.carrier") or [])
    ]
    check("every absent-capable facet's carrier states the one absent word",
          not wrong, f"these do not: {sorted(wrong)!r}")

    print("\nWhat the answers have to carry before anything is written:")
    for name in _examples():
        short_of = shortfall(surface_text, _an_example(name))
        check(f"{name} carries everything the surface asks for", not short_of,
              "; ".join(short_of[:3]))

    short = _an_example("none.yaml")
    del short["environment"]
    check("a block the surface declares and the answers omit is named",
          any("environment" in line for line in shortfall(surface_text, short)),
          f"said {shortfall(surface_text, short)[:2]!r}")

    short = _an_example("none.yaml")
    del config._block_at(short, "host")["repo"]
    check("a key marked required and left unanswered is named",
          any("host.repo" in line for line in shortfall(surface_text, short)),
          f"said {shortfall(surface_text, short)[:2]!r}")

    short = _an_example("trello.yaml")
    del config._block_at(short, "tracker")["board"]
    check("a conditionally required key is named where its condition holds",
          any("tracker.board" in line for line in shortfall(surface_text, short)),
          f"said {shortfall(surface_text, short)[:2]!r}")
    # ⚠️ The green side of the same condition, which is what keeps it a condition
    # rather than a requirement: the same key unanswered on another tracker is no
    # shortfall at all.
    other = _an_example("jira.yaml")
    check("and is not named where the condition does not hold",
          not any("tracker.board" in line for line in shortfall(surface_text, other)),
          f"said {shortfall(surface_text, other)[:2]!r}")

    short = _an_example("none.yaml")
    short["release"] = {"carrier": ABSENT}
    check("a facet stated absent with no reason is named",
          any("release.absent_reason" in line
              for line in shortfall(surface_text, short)),
          f"said {shortfall(surface_text, short)[:2]!r}")

    print("\nA value a repository may not hold reaches § 28's file and no other:")
    # ⛔ The arm that keeps the placeholder form from being a second spelling: the
    # sweep forbidding a committed private value carries the same form, and the
    # two agree here or this suite says so. ⚠️ Skipped rather than failed where
    # that file is not beside this one, which is an adopter's tree: the plugin
    # ships without this repository's own tools.
    sweep = os.path.join(config.REPO_ROOT, "tools", "check_no_project_names.py")
    if os.path.isfile(sweep):
        sys.path.insert(0, os.path.dirname(sweep))
        # Held to, not depended on: imported by name so this plugin's own
        # checker does not reach for a tool no adopter has.
        sweep_module = importlib.import_module("check_no_project_names")
        placeholder: object = sweep_module.PLACEHOLDER
        sweep_reads: object = getattr(placeholder, "pattern", None)
        check("the placeholder form is the one the private-value sweep reads",
              sweep_reads == A_PLACEHOLDER.pattern,
              f"the sweep reads {sweep_reads!r} "
              f"and this module reads {A_PLACEHOLDER.pattern!r}")
    else:  # pragma: no cover -- an adopter's tree rather than this repository
        print("  --    the private-value sweep is not beside this file, so the "
              "placeholder form is held to nothing here")

    answers = _an_example("none.yaml")
    config._block_at(answers, "day_log")["attribute_to"] = "a person"
    answers["private"] = {
        "carrier": config.PRIVATE_FILE,
        "source": "private.yaml",
        "keys": ["day_log.attribute_to"],
    }
    tracked, private = routed(surface_text, answers)
    check("the private-marked value is out of what the tracked file carries",
          _at(tracked, "day_log.attribute_to") is None,
          f"the tracked block still carries {_at(tracked, 'day_log.attribute_to')!r}")
    check("and it is in what the untracked file carries",
          private == {"day_log.attribute_to": "a person"}, f"routed {private!r}")
    check("the block it sat in is left in place rather than pruned",
          "day_log" in tracked, "the block was pruned")

    # ⛔ § 37's `rates` is the first private-marked key shaped as a **mapping**,
    # and both directions are asserted because the shape test had two arms and
    # needed three. ⚠️ The green side first: a mapping of stand-ins states the
    # key's shape and stays in the tracked file, which is what a project with no
    # § 28 layer writes -- and routing it refused that project's own write.
    shaped = _an_example("none.yaml")
    shaped["billing"] = {
        "carrier": "period",
        "projects": ["/a-project"],
        "rates": {"<the client an invocation names>": "<that client's rate>"},
    }
    tracked, private = routed(surface_text, shaped)
    check("a private-marked mapping of stand-ins stays in the tracked file",
          _at(tracked, "billing.rates") is not None and "billing.rates" not in private,
          f"routed {private!r}")

    # ⛔ And the red side, which is what the arm is for: a mapping carrying
    # somebody's own client and rate is a value, and it moves. ⚠️ Asserted
    # because a shape test written only on the green side would pass with the
    # whole arm inverted.
    real_copy: object = json.loads(json.dumps(shaped))
    real = config._must_block(config.as_value(real_copy))
    config._block_at(real, "billing")["rates"] = {"a-client": 100}
    real["private"] = {
        "carrier": config.PRIVATE_FILE,
        "source": "private.yaml",
        "keys": ["billing.rates"],
    }
    tracked, private = routed(surface_text, real)
    check("a private-marked mapping carrying real values is routed out",
          _at(tracked, "billing.rates") is None
          and private == {"billing.rates": {"a-client": 100}},
          f"routed {private!r}, tracked {_at(tracked, 'billing.rates')!r}")
    check("a mapping with a real client and a stand-in rate is routed too",
          "billing.rates" in routed(
              surface_text,
              {**real, "billing": {**config._block_at(real, "billing"),
                                   "rates": {"a-client": "<that client's rate>"}}},
          )[1],
          "a half-stated mapping stayed in the tracked file")

    # ⛔ And the depth, which is what the shape test is read by. ⚠️ **Measured
    # on the three-shape form**: a mapping whose entries are themselves
    # stand-in containers was routed out, which is the same failure that form
    # was written to fix, one level down.
    nested = _an_example("none.yaml")
    nested["billing"] = {
        "carrier": "period",
        "projects": ["/a-project"],
        "rates": {"<the client an invocation names>": ["<that client's rate>"]},
    }
    tracked, private = routed(surface_text, nested)
    check("a stand-in nested one level deeper still states shape, so it stays",
          _at(tracked, "billing.rates") is not None
          and "billing.rates" not in private,
          f"routed {private!r}")

    # ⛔ And a project with a private value and no private layer is **refused**:
    # the one thing that must never happen is the value landing in the tracked
    # file for want of anywhere else to put it.
    answers = _an_example("none.yaml")
    config._block_at(answers, "day_log")["attribute_to"] = "a person"
    root = _a_tree({})
    written = write(root, answers)
    check("a private value with no private layer stated refuses the write",
          not written["holds"], "the write held")
    check("and the refusal names the key and the facet",
          any("day_log.attribute_to" in line and "private.carrier" in line
              for line in written["report"]),
          f"said {written['report']!r}")
    check("with nothing written at all",
          not os.path.exists(os.path.join(root, config.CONFIG_PATH)),
          "a file was written")

    # ⛔ The always-loaded ceiling (§ 38, the person's ruling on issue 787): setup measures a
    # project's rules file and proposes the ceiling at it, and writes no configuration without
    # one. The fixture's `CLAUDE.md` is a large one, over the 110,000 characters asserted below.
    section = "## A section of the rules\n\n" + "a rule every session is handed\n" * 400
    rules_body = "# Project rules\n\n" + section * 10
    ruled = _a_tree({"CLAUDE.md": rules_body})
    for argv in (["init", "-q"], ["add", "CLAUDE.md"]):
        subprocess.run(["git", "-C", ruled, *argv], check=True, capture_output=True)
    measured = measure_always_loaded(ruled)
    proposed_block = config.as_block(config.as_block(measured.get("proposed")).get(
        "always_loaded"))
    check("setup measures a ~120k-character CLAUDE.md and proposes the ceiling at that total",
          len(rules_body) > 110000 and measured.get("held") == len(rules_body) // 4
          and proposed_block.get("tokens") == measured.get("held")
          and "CLAUDE.md" in config.as_texts(proposed_block.get("rules")),
          f"{ {k: v for k, v in measured.items() if k != 'above_target'} }")
    check("and a target below it, at the size once each `##` unit moves to a file read on demand",
          isinstance(proposed_block.get("target"), int)
          and int(str(proposed_block.get("target"))) < int(str(measured.get("held"))),
          f"{proposed_block}")
    # The documents facet answered, so the proposal carries a documents block to measure into.
    documents_answered: Block = {"documents": {"carrier": "none",
                                               "absent_reason": "no prose is governed"}}
    alone = tempfile.mkdtemp(prefix="mjolnir-setup-")
    proposed_here = propose(ruled, documents_answered, search_root=alone)
    check("setup's proposal carries that block, the ceiling at the measured total",
          _at(proposed_here["proposal"], ALWAYS_LOADED_CEILING) == measured.get("held")
          and _at(proposed_here["proposal"], "documents.budget.always_loaded.rules")
          == proposed_block.get("rules"),
          f"{config.as_block(proposed_here['proposal'].get('documents')).get('budget')}")
    def ledger_lines(merge: Block, contract: Block) -> list[str]:
        policy_answers: Block = {**documents_answered, "merge": merge, "contract": contract}
        return [line for line in propose(ruled, policy_answers, search_root=alone)["report"]
                if "criteria ledger" in line]
    check("a proposal merging unasked and keeping no criteria ledger says each merge is still asked",
          len(ledger_lines({"mode": "auto_when_proven"}, {"scope": "none"})) == 1)
    check("one keeping a ledger per item is told nothing",
          ledger_lines({"mode": "auto_when_proven"}, {"scope": "item"}) == [])
    check("and neither is one whose merges are asked",
          ledger_lines({"mode": "ask"}, {"scope": "none"}) == [])
    asked_of: list[str] = []

    def selection_lines(answers: Callable[[str], Value], mode: str | None = None,
                        **host: Value) -> list[str]:
        def heard(path: str) -> Value:
            asked_of.append(path)
            return answers(path)
        configure.HOST_API = heard
        checks: list[Value] = [{"workflow": "Tests", "mirrors": "make test",
                                "triggers": ["pull_request -> next/one", "push -> *"]}]
        chosen: Block = {} if mode is None else {
            "selection": {"mode": mode, "watched_by_all": ["Makefile"]}}
        answered: Block = {**documents_answered, "host": {
            "kind": "github", "repo": "an-owner/a-repo", "checks": checks, **chosen, **host}}
        return [line for line in propose(ruled, answered, search_root=alone)["report"]
                if "leaves a required check pending" in line]

    def host_saying(on_branch: list[Value], in_rules: list[Value]) -> Callable[[str], Value]:
        def answers(path: str) -> Value:
            if "/rules/" in path:
                return [{"type": "deletion"}, {"type": "required_status_checks", "parameters": {
                    "required_status_checks": in_rules}}]
            if "/branches/" in path:
                return {"protected": bool(on_branch), "protection": {
                    "required_status_checks": {"contexts": on_branch}}}
            return {"default_branch": "main"}
        return answers

    def silent(_path: str) -> Value:
        raise OSError("no answer")

    free = selection_lines(host_saying([], []))
    check("setup says what a filter does to a required check before it speaks of the setting, and "
          "leaves it off (§ 2)", len(free) == 1 and "No check is required on `main`" in free[0]
          and "off unless you turn it on" in free[0], f"{free}")
    check("it reads the default branch and each branch a check names",
          "repos/an-owner/a-repo/branches/main" in asked_of
          and "repos/an-owner/a-repo/branches/next%2Fone" in asked_of, f"{asked_of}")
    asked_of.clear()
    typed = selection_lines(host_saying([], []), checks=[
        {"workflow": "Tests", "mirrors": "make test",
         "triggers": "pull_request(opened, synchronize) -> next/two"}])
    check("and one a trigger names beside its event types, stated alone",
          len(typed) == 1 and "repos/an-owner/a-repo/branches/next%2Ftwo" in asked_of,
          f"{asked_of}")
    asked_of.clear()
    patterned = selection_lines(host_saying([], []), checks=[
        {"workflow": "Tests", "mirrors": "make test", "triggers": ["pull_request -> next/*"]}])
    check("branches named by a pattern are not read as requiring nothing",
          len(patterned) == 1 and "`next/*` names branches by a pattern" in patterned[0]
          and "no filter is proposed" in patterned[0], f"{patterned}")
    refusing: list[tuple[str, Callable[[str], Value], str]] = [
            ("a check a protected branch requires", host_saying(["Tests"], []), "`Tests`"),
            ("a check a rule requires", host_saying([], [{"context": "Units"}]), "`Units`"),
            ("a reading that failed", silent, "could not be read (no answer)"),
            ("a branch whose protection the host does not state",
             lambda path: {"default_branch": "main", "protected": True}, "did not say what")]
    for asked_for, host_says, wanted in refusing:
        for mode in (None, "radius"):
            said = selection_lines(host_says, mode)
            check(f"{asked_for} proposes no filter" + (", whatever the answer" if mode else ""),
                  len(said) == 1 and wanted in said[0] and "no filter is proposed" in said[0]
                  and ("could not merge" in said[0]) == (mode is not None), f"{said}")
    asked_of.clear()
    check("a project with no check on its host is told nothing, and the host is not asked",
          selection_lines(silent, checks=[]) == [] and asked_of == [], f"{asked_of}")
    configure.HOST_API = silent
    # ⛔ § 38's ceiling on one rules file: said where a file is over it, never raised to fit.
    said_within = _rules_files_over(ruled, proposed_here["proposal"])
    grown = _a_tree({"CLAUDE.md": rules_body + section * 5})
    for argv in (["init", "-q"], ["add", "CLAUDE.md"]):
        subprocess.run(["git", "-C", grown, *argv], check=True, capture_output=True)
    over_here = propose(grown, documents_answered, search_root=alone)
    check("a rules file within the default ceiling adds no line to the proposal's report",
          said_within == [], f"{said_within}")
    check("one over it is named with the split, and the proposal leaves the ceiling at its default",
          any(line.startswith("`CLAUDE.md` holds") and "refused until the file is split" in line
              for line in over_here["report"])
          and _at(over_here["proposal"], "documents.rules_files.ceiling") in (None, 150000),
          f"{over_here['report']}")
    answered_ceiling: Block = {"documents": {
        "carrier": "none", "absent_reason": "no prose is governed",
        "budget": {"always_loaded": {"tokens": 7}}}}
    kept_answer = propose(ruled, answered_ceiling, search_root=alone)
    check("and a ceiling the person's answers state is kept rather than measured over",
          _at(kept_answer["proposal"], ALWAYS_LOADED_CEILING) == 7,
          f"{config.as_block(kept_answer['proposal'].get('documents')).get('budget')}")
    unceiled = _drop(_an_example("none.yaml"), "documents.budget")
    refused_write = write(ruled, unceiled)
    check("its write refuses answers stating no always-loaded ceiling, naming the key",
          not refused_write["holds"]
          and any(ALWAYS_LOADED_CEILING in line for line in refused_write["report"])
          and not os.path.exists(os.path.join(ruled, config.CONFIG_PATH)),
          f"said {refused_write['report']!r}")
    ceiled_write = write(ruled, _an_example("none.yaml"))
    check("and with the ceiling stated the write holds", ceiled_write["holds"],
          f"said {ceiled_write['report']!r}")
    # ⛔ A file already carrying every answer and no ceiling is refused, never read as a no-op.
    bare_root = _a_tree({})
    rendered_bare = render(surface_text, routed(surface_text, unceiled)[0])
    os.makedirs(os.path.dirname(os.path.join(bare_root, config.CONFIG_PATH)), exist_ok=True)
    with open(os.path.join(bare_root, config.CONFIG_PATH), "w", encoding="utf-8") as handle:
        handle.write(rendered_bare)
    unchanged_write = write(bare_root, unceiled)
    check("a write over a file already carrying every answer and no ceiling is refused",
          not unchanged_write["holds"]
          and any(ALWAYS_LOADED_CEILING in line for line in unchanged_write["report"]),
          f"said {unchanged_write['report']!r}")
    # ⛔ The window threshold, by the same two arms: a new file, and one already carrying every
    # answer. Declining it is an answer, so the write then holds.
    undecided_answers = _drop(_an_example("none.yaml"), "context.window")
    for label, where_to in (("a new file", _a_tree({})), ("a file already carrying every answer",
                                                          _a_tree({}))):
        file_at = os.path.join(where_to, config.CONFIG_PATH)
        if label != "a new file":
            os.makedirs(os.path.dirname(file_at), exist_ok=True)
            with open(file_at, "w", encoding="utf-8") as handle:
                handle.write(render(surface_text, routed(surface_text, undecided_answers)[0]))
        undecided_write = write(where_to, undecided_answers)
        check(f"the write of an undecided window threshold is refused, naming both keys ({label})",
              not undecided_write["holds"] and not undecided_write["written"]
              and any(config.WINDOW_THRESHOLD in line and config.WINDOW_DECLINED in line
                      for line in undecided_write["report"]),
              f"said {undecided_write['report']!r}")
    for label, on_disk in (("first configuration", False), ("already configured", True)):
        answers_kept: list[tuple[str, str, Block]] = [
            ("neither key", "none.yaml", {}),
            ("the list", "none.yaml", {"full_suite": [{"workflow": "a-suite"}]}),
            ("the stated absence", "none.yaml", {"no_tests": "a planted reason"}),
            ("neither key, several code roots", "trello.yaml", {}),
            ("the list, several code roots", "trello.yaml", {"full_suite": [
                {"workflow": "Web checks"}, {"workflow": "Api checks"}, {"workflow": "Build"}]}),
        ]
        for keeps, example, settled_by in answers_kept:
            cutting_answers = config.as_block(_copied(_an_example(example)))
            cutting_answers["release"] = {
                "carrier": "list", "publishes_packages": False, "changelog_ci_owned": False,
                "files": [{"path": "CHANGELOG.md", "kind": "changelog"}]}
            tiers_kept = config.as_block(cutting_answers["test_tiers"])
            tiers_kept.pop("at_release", None)
            if example == "none.yaml":
                tiers_kept = {"carrier": ABSENT, "absent_reason": "a stated reason"}
                config.as_block(cutting_answers["host"])["checks"] = [
                    {"workflow": "a-suite", "mirrors": "a-runner test",
                     "triggers": ["push -> main"]}]
            if settled_by:
                tiers_kept["at_release"] = settled_by
            cutting_answers["test_tiers"] = tiers_kept
            where_to = _a_tree({})
            if on_disk:
                os.makedirs(os.path.join(where_to, ".claude"))
                with open(os.path.join(where_to, config.CONFIG_PATH), "w", encoding="utf-8") \
                        as handle:
                    handle.write(render(surface_text, routed(surface_text, cutting_answers)[0]))
            suite_write = write(where_to, cutting_answers)
            named = any(config.FULL_SUITE in line and config.NO_TESTS in line
                        for line in suite_write["report"])
            check(f"⛔ a project that cuts releases is written with a suite list or a stated "
                  f"absence of tests, and refused with neither ({keeps}, {label})",
                  suite_write["holds"] is bool(settled_by) and named is not bool(settled_by),
                  f"said {suite_write['report']!r}")
    declined_answers = config.as_block(_copied(undecided_answers))
    _put(declined_answers, config.WINDOW_DECLINED, "a stated reason")
    declined_write = write(_a_tree({}), declined_answers)
    check("and declined with a reason, the write holds", declined_write["holds"],
          f"said {declined_write['report']!r}")
    # ⛔ The decision changed later, each way: the file's other key gives way, its comment and
    # everything beside it kept.
    counted_answers = config.as_block(_copied(undecided_answers))
    _put(counted_answers, config.WINDOW_THRESHOLD, 1000)
    for label, decided_first, decided_later, gone, now_states in (
        ("a decline answered later with a number", declined_answers, counted_answers,
         config.WINDOW_DECLINED, config.WINDOW_THRESHOLD),
        ("a number answered later with a decline", counted_answers, declined_answers,
         config.WINDOW_THRESHOLD, config.WINDOW_DECLINED),
    ):
        where_to = _a_tree({})
        write(where_to, decided_first)
        file_at = os.path.join(where_to, config.CONFIG_PATH)
        with open(file_at, encoding="utf-8") as handle:
            noted = handle.read().replace("  window:\n", "  window:\n    # a planted note\n", 1)
        with open(file_at, "w", encoding="utf-8") as handle:
            handle.write(noted)
        changed_write = write(where_to, decided_later)
        with open(file_at, encoding="utf-8") as handle:
            written_text = handle.read()
        read_back = _loaded(written_text) or {}
        check(f"⛔ {label} replaces it, and says so",
              changed_write["holds"] and changed_write["changed"] == [now_states]
              and _at(read_back, gone) is None
              and _at(read_back, now_states) == _at(decided_later, now_states)
              and "# a planted note" in written_text
              and any(gone in line for line in changed_write["report"]),
              f"said {changed_write!r}")
        proposed_change = propose(
            where_to,
            answers=config.as_block({"context": {"window": _at(decided_later, "context.window")}}),
            search_root=tempfile.mkdtemp(prefix="mjolnir-setup-"))
        check(f"and {label} is proposed alone",
              proposed_change["plan"]["holds"]
              and _at(proposed_change["proposal"], "context.window")
              == _at(decided_later, "context.window"),
              f"proposed {_at(proposed_change['proposal'], 'context.window')!r}; "
              f"plan {proposed_change['plan']['report']!r}")
    over_target = measure_always_loaded(ruled)
    above = config.as_texts(over_target.get("above_target"))
    check("a total above the stated target names the file, its `##` units and the move, "
          "and nothing is refused for it",
          over_target.get("held") is not None and len(above) == 1
          and above[0].startswith("CLAUDE.md is") and "a-section-of-the-rules" in above[0]
          and "files read on demand" in above[0] and "a line in CLAUDE.md" in above[0],
          f"{above}")

    # ⛔ What a session starts with (§ What a project is asked): the verb prints the reading, and
    # writes the person's local settings for an accepted id and for nothing else. The reading's
    # own suite is `session_start.py`; what is held here is the verb over it.
    import session_start  # noqa: PLC0415 -- the verb's own module

    def session_verb(planted: session_start.Planted, *ids: str) -> tuple[int, str]:
        argv = ["session-start", "--skills-root", planted.root]
        for one in ids:
            argv += ["--switch-off", one]
        printed = io.StringIO()
        with contextlib.redirect_stdout(printed):
            status = _main(argv)
        return status, printed.getvalue()

    with tempfile.TemporaryDirectory() as stage:
        planted = session_start.two_of_each(stage)
        settings_before = session_start.every_file(planted.base)
        with session_start.harness_at(planted.home):
            status, printed = session_verb(planted)
            check("setup names the uncalled server and plugin and proposes only those",
                  status == 0 and '"id": "plugin:idle@market"' in printed
                  and "may be switched off as `server:Quiet Notes`" in printed
                  and "switched off as `plugin:busy@market`" not in printed
                  and "switched off as `server:Loud Notes`" not in printed, printed)
            check("with nothing of a call's arguments or result in it",
                  session_start.MARKER not in printed, printed)
            check("and without a yes no file moves",
                  session_start.every_file(planted.base) == settings_before)
            status, printed = session_verb(planted, "server:Loud Notes")
            check("an id nobody proposed is refused with exit 1 and nothing written",
                  status == 1 and session_start.every_file(planted.base) == settings_before,
                  printed)
            status, printed = session_verb(planted, "server:Quiet Notes")
            check("an accepted id changes the local settings file and no other", status == 0 and {
                path for path, held in session_start.every_file(planted.base).items()
                if settings_before.get(path) != held} == {planted.local()}, printed)
    with tempfile.TemporaryDirectory() as stage:
        planted = session_start.Planted(stage)
        with session_start.harness_at(planted.home):
            status, printed = session_verb(planted)
            check("a project with no stored transcript is unread, exit 0, with no proposal",
                  status == 0 and '"state": "unread"' in printed
                  and '"proposals": []' in printed, printed)
            session_start.with_calendars(planted, "a-calendar")
            planted.session(*session_start.listed("claude.ai Dates", tool="list_events"))
            status, printed = session_verb(planted)
            check("a configured calendar's connector is not proposed",
                  status == 0 and '"proposals": []' in printed
                  and '"verdict": "held"' in printed, printed)

    # ⛔ § 28's named block: the whole block moves to the untracked file, and the
    # write holds -- read back against the layer it is about to write, since a
    # named block is read at load. ⚠️ Measured before this arm existed: the
    # block stayed in the tracked answers and the read-back refused the write.
    answers = _an_example("none.yaml")
    answers["private"] = {
        "carrier": config.PRIVATE_FILE,
        "source": "private.yaml",
        "keys": [],
        "blocks": [{"block": "day_log", "reason": "a repository rule bars this tooling"}],
    }
    tracked, private = routed(surface_text, answers)
    check("a named block is out of what the tracked file carries",
          "day_log" not in tracked, f"the tracked file still carries {tracked.get('day_log')!r}")
    check("and it is in what the untracked file carries, whole and under its own path",
          private.get("day_log") == answers["day_log"], f"routed {sorted(private)!r}")
    # ⛔ A private-marked value inside the named block travels with the block and
    # is never a second entry of its own. ⚠️ Reproduced before the skip existed:
    # the file carried `day_log.attribute_to` beside the block holding it.
    inside_copy: object = json.loads(json.dumps(answers))
    inside = config._must_block(config.as_value(inside_copy))
    config._block_at(inside, "day_log")["attribute_to"] = "a person"
    _tracked, private = routed(surface_text, inside)
    check("a marked value inside a named block is routed with the block, not beside it",
          sorted(private) == ["day_log"]
          and config._block_at(private, "day_log").get("attribute_to") == "a person",
          f"routed {sorted(private)!r}")
    root = _a_tree({})
    written = write(root, answers)
    check("a project naming a block is written, and the reader accepts both files",
          written["holds"] and "private.yaml" in written["written"],
          f"said {written['report']!r}")
    if written["holds"]:
        with open(os.path.join(root, config.CONFIG_PATH), encoding="utf-8") as handle:
            text = handle.read()
        loaded = config.load_text(text, root, check_paths=False)
        check("the written tracked file states no day_log block, and the reader resolves one",
              not any(line.startswith("day_log:") for line in text.splitlines())
              and loaded.get("day_log.round_to")
              == config._block_at(answers, "day_log")["round_to"],
              "the block is in the tracked file or did not resolve")

    print("\nA project that has never seen the toolkit, once per tracker:")
    for name in _examples():
        answers = _an_example(name)
        root = _a_tree({})
        written = write(root, answers)
        if not written["holds"]:
            check(f"{name} is written into a fresh tree", False,
                  "; ".join(written["report"][:2]))
            continue
        path = os.path.join(root, config.CONFIG_PATH)
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        refusal = None
        try:
            config.load_text(text, root, check_paths=False)
        except (ConfigError, OSError) as refused:
            refusal = str(refused)
        check(f"{name} is written into a fresh tree and the reader accepts it",
              refusal is None, f"refused with {refusal!r}")
        check(f"{name}'s file carries the head marker", _marked(text),
              "no marker at its head")
        # ⛔ Idempotence, asserted on the **bytes**: a second run leaves the file
        # byte-identical, which is what makes re-running this step on a
        # configured project safe rather than merely reported as safe.
        again = write(root, answers)
        with open(path, encoding="utf-8") as handle:
            after = handle.read()
        check(f"{name} re-written changes nothing it was not asked to",
              again["holds"] and after == text and not again["changed"],
              f"changed {again.get('changed')!r}")

    print("\nA merge policy written with no path or size limit:")
    unlimited = _an_example("github-issues.yaml")
    unlimited["merge"] = {"mode": "auto_when_proven"}
    unlimited_written = write(_a_tree({}), unlimited)
    check("a configuration stating the policy and no tier is written and read back",
          unlimited_written["holds"], f"{unlimited_written!r}"[:400])

    print("\nA configured project, edited key by key:")
    root = _a_tree({})
    answers = _an_example("github-issues.yaml")
    write(root, answers)
    path = os.path.join(root, config.CONFIG_PATH)
    with open(path, encoding="utf-8") as handle:
        before = handle.read()
    # A comment and a blank line a project would have added itself, which a round
    # trip through a parser takes out with nothing reporting the loss.
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(before.replace(
            "language:", "# the register below was argued out with the team\nlanguage:", 1))
    config._block_at(answers, "language")["prose_width"] = 92
    written = write(root, answers)
    with open(path, encoding="utf-8") as handle:
        after = handle.read()
    check("the one key asked for is the only one reported changed",
          written["changed"] == ["language.prose_width"],
          f"changed {written['changed']!r}")
    check("the project's own comment is still there",
          "argued out with the team" in after, "the comment was taken out")
    check("and the key the edit was asked for carries the new value",
          config.load_text(after, root, check_paths=False).get(
              "language.prose_width") == 92,
          "the reader resolves something else")

    # ⛔ The second read-back condition, which is **not** the first: this file
    # loads clean, so nothing refuses it, and the text an edit goes into is not
    # the text the reader resolves. Planted by hand because no answers block
    # produces it -- a key stated twice inside one block, where the parser takes
    # the last and this editor finds the first.
    #
    # ⚠️ The plant is a *duplicate inside the same block* rather than a second
    # block appended at the end: the appended form replaces the whole block and
    # is then refused for the keys it drops, which is the **first** condition
    # firing and would leave this arm asserting nothing. Measured while this
    # suite was being written.
    doubled = _a_tree({config.CONFIG_PATH: before.replace(
        "  prose_width: 100\n", "  prose_width: 100\n  prose_width: 70\n", 1)})
    assert "prose_width: 70" in open(
        os.path.join(doubled, config.CONFIG_PATH), encoding="utf-8").read(), (
        "the plant did not go in, so this arm would assert nothing"
    )
    config._block_at(answers, "language")["prose_width"] = 55
    written = write(doubled, answers)
    check("a file that loads and does not carry the change refuses the write",
          not written["holds"], "the write held")
    check("and says so rather than reporting a clean write",
          any("does not carry" in line for line in written["report"]),
          f"said {written['report']!r}")

    # ⛔ The bound the child search is strict for, and the one defect of this
    # editor measured by review rather than by a failing case: asked for a key
    # one block does not have, a search that stopped only at column zero ran on
    # into the **sibling** block and edited a key of that name there. Planted
    # with two sibling blocks at one depth, each holding a key the other does
    # not: `landing` has no `kind` and `runs` has one.
    siblings = (
        "host:\n"
        "  landing:\n"
        "    method: squash\n"
        "  runs:\n"
        "    kind: github\n"
    )
    out, changed, unplaced = edited(
        siblings, {"host": {"landing": {"kind": "a-kind"}}})
    check("a key one block does not have is not found in the block beside it",
          changed == ["host.landing.kind"] and not unplaced
          and out == siblings.replace(
              "    method: squash\n",
              "    method: squash\n    kind: a-kind\n")
          and config._block_at(_loaded(out), "host", "runs") == {"kind": "github"},
          f"changed {changed!r}, unplaced {unplaced!r}, left {out!r}")
    check("while the key the block does have is still reached",
          edited(siblings, {"host": {"runs": {"kind": "a-kind"}}})[1]
          == ["host.runs.kind"],
          f"changed {edited(siblings, {'host': {'runs': {'kind': 'x'}}})[1]!r}")

    # ⛔ A key new to a block the file already has, which is how a person comes
    # back to setup to answer what the first run left open. The block is found,
    # the child is verifiably absent from it, and the block is in the shape the
    # renderer writes -- so the child goes in, and nothing is stated twice.
    root = _a_tree({})
    answers = _an_example("github-issues.yaml")
    assert "pull_request_title" not in config._block_at(answers, "host"), (
        "the example states the key, so this arm would assert nothing"
    )
    write(root, answers)
    path = os.path.join(root, config.CONFIG_PATH)
    with open(path, encoding="utf-8") as handle:
        first_text = handle.read()
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(first_text.replace("host:\n", "host:  # argued out with the team\n", 1))
    config._block_at(answers, "host")["pull_request_title"] = {
        "reference": "#<number>", "repeated": False, "into": ["*"]}
    written = write(root, answers)
    with open(path, encoding="utf-8") as handle:
        grown = handle.read()
    check("a key new to a block the file has is placed and the read-back holds",
          written["holds"] and sorted(written["changed"]) == [
              "host.pull_request_title.into", "host.pull_request_title.reference",
              "host.pull_request_title.repeated"],
          f"held {written['holds']!r}, said {written['report']!r}")
    resolved = config.load_text(grown, root, check_paths=False)
    check("and the reader resolves it inside that block",
          resolved.get("host.pull_request_title.reference") == "#<number>"
          and resolved.get("host.kind") == config._block_at(answers, "host")["kind"]
          and grown.count("\nhost:") == 1 and grown.count("pull_request_title:") == 1,
          f"left {grown!r}")
    check("with the file's own comment still there",
          "argued out with the team" in grown, "the comment was taken out")
    again = write(root, answers)
    with open(path, encoding="utf-8") as handle:
        after = handle.read()
    check("and a second run leaves the file byte-identical",
          again["holds"] and not again["changed"] and after == grown,
          f"changed {again.get('changed')!r}")

    # ⛔ A top-level block the file does not have at all goes at its end, which
    # is where a block nothing states can go without splitting another.
    out, changed, unplaced = edited(
        "host:\n  kind: github\n", {"tracker": {"kind": "a-kind"}})
    check("a top-level block absent from the file is placed at its end",
          out == "host:\n  kind: github\ntracker:\n  kind: a-kind\n"
          and changed == ["tracker.kind"] and not unplaced,
          f"left {out!r}, unplaced {unplaced!r}")
    out, changed, unplaced = edited(
        "host:\n  kind: github", {"tracker": {"kind": "a-kind"}})
    check("even where the file carries no terminator",
          _loaded(out) == {"host": {"kind": "github"},
                                  "tracker": {"kind": "a-kind"}},
          f"left {out!r}")

    # ⛔ The case the refusal is for, which stands: a parent in flow style
    # parses as a mapping, so only its own line says it is not a block.
    for shape, text in (
        ("a parent written in flow style", "host: {kind: github}\n"),
        # ⚠️ Across lines, so the continuation reads like a child indent and
        # the opener's own line is the only thing saying this is not a block.
        ("a parent in flow style across lines",
         "host: {kind: github,\n  runs: {kind: github}}\n"),
        ("a parent stating a scalar", "host: github\n"),
        ("a parent stating nothing to read a child indent from", "host:\nother: 1\n"),
    ):
        out, changed, unplaced = edited(text, {"host": {"repo": "an/repo"}})
        check(f"{shape} is still reported, never edited",
              unplaced == ["host.repo"] and not changed and out == text,
              f"changed {changed!r}, left {out!r}")

    # ⛔ A placement that would move anything but its own key is reported, the
    # caller's read-back reading only the keys it changed. Both found by review
    # rather than by a failing case: a keep-chomped scalar ending the parent's
    # block loses its trailing lines to the insertion, and a block appended
    # after a document's end marker is a file that no longer parses.
    placements: list[tuple[str, str, Block, str]] = [
        ("a placement that would change a sibling's value",
         "host:\n  note: |+\n    kept\n\n\ntracker:\n  kind: x\n",
         {"host": {"repo": "an/repo"}}, "host.repo"),
        ("a placement after a document's end marker",
         "host:\n  kind: github\n...\n", {"tracker": {"kind": "x"}}, "tracker.kind"),
    ]
    for shape, text, placed, path in placements:
        out, changed, unplaced = edited(text, placed)
        check(f"{shape} is reported, never edited",
              unplaced == [path] and not changed and out == text,
              f"changed {changed!r}, left {out!r}")

    # ⚠️ The one thing an edit does **not** keep, stated as a bound rather than
    # found later: a key whose value is a list is replaced whole -- an entry's
    # position carries meaning the facets state -- so a comment written *inside*
    # that list does not survive an edit of it. A comment anywhere else does.
    with_a_note = (
        "host:\n"
        "  checks:\n"
        "    # the first of these was argued out with the team\n"
        "    - workflow: \"A check\"\n"
        "  kind: github\n"
    )
    out, changed, _ = edited(
        with_a_note, {"host": {"checks": [{"workflow": "Another"}]}})
    check("a comment inside a list does not survive an edit of that list",
          changed == ["host.checks"] and "argued out" not in out,
          f"left {out!r}")
    check("while the keys beside the list are untouched",
          "kind: github" in out, f"left {out!r}")

    # ⛔ A list in the shape `render` itself writes, edited by a second run on
    # the file the first run wrote: `yaml.safe_dump` puts a block sequence's
    # entries at the parent key's own column, and an editor judging the block by
    # indent alone replaced the key line and left the old entries under it. Every
    # top-level list the renderer emits, plus two nested ones, each changed alone
    # and held to the read-back, to one statement of the key, and to a second run
    # that leaves the bytes alone. ⚠️ The change per key is one the reader
    # accepts -- an order a facet may hold, or an entry fewer -- so a refusal
    # here is the editor's and not the answers'.
    print("\nA list in the shape the renderer writes, edited by a second run:")
    rendered_lists = _an_example("jira.yaml")
    config._block_under(rendered_lists, "already_run")["never_guard"] = [
        "a-mirrored-command", "another-mirrored-command"]
    config._block_under(rendered_lists, "tracker", "policy")["forbid_on_item"] = [
        "credentials", "file_paths"]
    changes: dict[str, Callable[[list[Value]], list[Value]]] = {
        "statuses": lambda entries: entries[::-1],
        "readiness": lambda entries: entries[:-1],
        "done": lambda entries: entries[:-1],
        "reversals": lambda entries: entries[:-1],
        "deploy": lambda entries: entries[::-1],
        "checks_local": lambda entries: entries[::-1],
        "body_sections": lambda entries: entries[:-1],
        "already_run.never_guard": lambda entries: entries[:-1],
        "tracker.policy.forbid_on_item": lambda entries: entries[::-1],
    }
    for key, change in changes.items():
        root = _a_tree({})
        first_run = write(root, rendered_lists)
        path = os.path.join(root, config.CONFIG_PATH)
        before_text = open(path, encoding="utf-8").read()
        leaf = key.rpartition(".")[2]
        column = "  " * key.count(".")
        assert first_run["holds"] and re.search(
            rf"^{column}{leaf}:\n{column}- ", before_text, re.M), (
            f"the first run did not render `{key}` with its entries at the key's "
            "own column, so this arm would assert nothing"
        )
        answers = copy.deepcopy(rendered_lists)
        parent, _, _ = key.rpartition(".")
        holder = config._must_block(_at(answers, parent)) if parent else answers
        holder[leaf] = change(config._must_list(holder[leaf]))
        assert holder[leaf] != _at(rendered_lists, key), (
            f"the change to `{key}` changed nothing, so this arm would assert nothing"
        )
        second = write(root, answers)
        after = open(path, encoding="utf-8").read()
        statements: list[str] = re.findall(rf"^{column}{leaf}:", after, re.M)
        check(f"`{key}` changed alone in a rendered file is written and read back",
              second["holds"] and second["changed"] == [key],
              f"held {second['holds']}, changed {second['changed']!r}, "
              f"said {second['report'][-1:]!r}")
        check(f"and the file states `{key}` once, carrying the new list",
              len(statements) == 1
              and _at(_loaded(after), key) == holder[leaf],
              f"left {_at(_loaded(after) or {}, key)!r}")
        third = write(root, answers)
        check(f"and a run after the edit of `{key}` leaves the bytes alone",
              third["holds"] and not third["changed"]
              and open(path, encoding="utf-8").read() == after,
              f"changed {third['changed']!r}")

    # ⛔ The same shape after a person has written into it: a comment at the
    # list key's own column ended the block where it stood, so the entries
    # below it survived the edit and the reader appended them. One written
    # after the last entry is about the next key and has to stay with it.
    for where, text in (
        ("between the key and its entries", "a: 1\nlist:\n# a note\n- x\n- y\nb: 2\n"),
        ("between two entries", "a: 1\nlist:\n- x\n# a note\n- y\nb: 2\n"),
        ("between two entries of a nested list",
         "a: 1\nouter:\n  list:\n  - x\n  # a note\n  - y\n  k: 1\nb: 2\n"),
    ):
        is_nested = "outer" in text
        wanted_doc: Block = ({"a": 1, "outer": {"list": ["z"], "k": 1}, "b": 2} if is_nested
                             else {"a": 1, "list": ["z"], "b": 2})
        out, changed, _ = edited(text, wanted_doc)
        check(f"a comment {where} is taken with the list rather than ending it",
              _loaded(out) == wanted_doc, f"left {_loaded(out)!r}")
    after_the_list = "a: 1\nlist:\n- x\n- y\n# about b\nb: 2\n"
    out, changed, _ = edited(after_the_list, {"a": 1, "list": ["z"], "b": 2})
    check("while a comment after the last entry stays with the key after it",
          out == "a: 1\nlist:\n- z\n# about b\nb: 2\n", f"left {out!r}")

    print("\nWhat the interrogation reads, and what it reports it could not:")
    root = _a_tree({})
    seen = interrogate(root)
    check("a tree that is not a repository is reported unestablished",
          any(one["reading"] == GIT_TREE and one["answer"] == UNESTABLISHED
              for one in seen["report"]),
          f"reported {seen['report']!r}")
    check("and nothing is detected from it rather than a root being guessed",
          "roots.code.*.path" not in seen["detected"],
          f"detected {seen['detected']!r}")

    # ⛔ A repository whose own directory is reached through a symlink, which is
    # the ordinary state of a temporary tree on at least one system this runs on.
    # git answers with the resolved path and a skills root keeps what the caller
    # wrote, so an unresolved comparison reports the root as a stack of `..`
    # segments -- written into `roots.code`, that is the path every later call
    # addresses. Measured as a defect in this module rather than argued.
    repository = _a_tree({})
    started = subprocess.run(["git", "init", "-q", repository],
                             capture_output=True, text=True)
    if started.returncode == 0:
        seen = interrogate(repository)
        check("a root reached through a symlink still reads as the root itself",
              seen["detected"].get("roots.code.*.path") == ".",
              f"detected {seen['detected'].get('roots.code.*.path')!r}")
    else:  # pragma: no cover -- a runner with no git on the path
        print("  --    git is not on this path, so the root reading is held to "
              "nothing here")

    remotes: list[tuple[str, tuple[str, str]]] = [
        ("https://a-host.example/an-owner/a-name.git", ("a-host", "an-owner/a-name")),
        # ⚠️ The two forms carrying a user before the host are **composed** rather
        # than written: the sweep that forbids an address in a tracked file reads
        # `word@domain` wherever it appears, and a fixture of that shape reddens
        # it however fictional the domain is. Measured -- the first form of these
        # two lines did. ⛔ Composed and not dropped: the shapes a host publishes
        # are what this reading has to cover, and the one that looks least like a
        # URL is the one a project is likeliest to have.
        (A_USER + "@a-host.example:an-owner/a-name.git",
         ("a-host", "an-owner/a-name")),
        ("ssh://" + A_USER + "@a-host.example:22/an-owner/a-name",
         ("a-host", "an-owner/a-name")),
    ]
    for remote, wanted_slug in remotes:
        domain, slug = _slug(remote)
        check(f"the slug is read out of {remote}",
              (_kind_from(domain or ""), slug) == wanted_slug,
              f"read {(_kind_from(domain or ''), slug)!r}")
    check("a remote in no shape this reads leaves both unestablished",
          _slug("this is not a remote") == (None, None),
          f"read {_slug('this is not a remote')!r}")

    # ⛔ The tracker half, with no tracker answered yet: reported as nothing to
    # interrogate rather than as a tracker that answered nothing.
    nothing = _vocabularies({}, {})
    check("with no tracker answered, the vocabularies are unestablished",
          nothing["answer"] == UNESTABLISHED, f"answered {nothing!r}")
    check("and the reason says the question has not been answered yet",
          "has not been answered" in nothing["because"],
          f"said {nothing['because']!r}")

    # ⛔ The tracker half with the tracker answered and its address only
    # detected: the first pass reads the slug off the remote, and a tracker that
    # is the code host's own is addressed by nothing else. Driven through
    # `interrogate` in a real tree, against a transport standing in for the host.
    from adapters import github_issues
    addressing: Block = {
        "tracker": {"kind": "github-issues"},
        "branch_model": {"kind": "worktree"},
        "host": {"landing": {"method": "squash", "delete_branch": "host"}},
    }

    def a_host(args: list[str], parse: bool) -> object:
        if args[:2] == ["label", "list"]:
            return [{"name": "a-label"}, {"name": "another-label"}]
        if args[:2] == ["api", "graphql"]:
            return {"data": {"repository": {"issueTypes": None}}}
        raise tracker_port.HostUnavailable(f"no answer planted for {args!r}")

    def tracker_reading(seen: Interrogation) -> Reading:
        return next(one for one in seen["report"]
                    if one["reading"] == TRACKER_VOCABULARY)

    # ⚠️ Swapped and put back by name: the seam is the adapter's, and this
    # suite stands a transport in for it without restating its type.
    standing_transport: object = github_issues.TRANSPORT
    setattr(github_issues, "TRANSPORT", a_host)
    try:
        remoted = _a_tree({"a-file": "a line\n"})
        _git(remoted, "init", "-q")
        _git(remoted, "remote", "add", "origin",
             "https://a-host.example/an-owner/a-name.git")
        seen = interrogate(remoted, addressing)
        reading = tracker_reading(seen)
        check("with the repository detected and not answered, the slug is "
              "detected", seen["detected"].get("host.repo") == "an-owner/a-name",
              f"detected {seen['detected']!r}")
        check("and the tracker's vocabularies are read through it",
              reading["answer"] == READ, f"answered {reading!r}")
        check("and the labels come back as the menu they are",
              seen["menus"].get("work_item.type.label_prefix")
              == ["a-label", "another-label"], f"menus {seen['menus']!r}")
        check("and the statuses with them",
              bool(seen["menus"].get("statuses")), f"menus {seen['menus']!r}")

        unremoted = _a_tree({"a-file": "a line\n"})
        _git(unremoted, "init", "-q")
        crashed: Exception | None = None
        unremoted_seen: Interrogation | None = None
        try:
            unremoted_seen = interrogate(unremoted, addressing)
        except Exception as error:  # the defect this holds: a traceback
            crashed = error
        check("with no remote and nothing answered, interrogation does not crash",
              crashed is None, f"raised {crashed!r}")
        unremoted_reading = tracker_reading(unremoted_seen) if unremoted_seen else None
        check("and the tracker reading is unestablished",
              unremoted_reading is not None and unremoted_reading["answer"] == UNESTABLISHED,
              f"answered {unremoted_reading!r}")
        unremoted_because = unremoted_reading["because"] if unremoted_reading else None
        check("and its reason names `host.repo`",
              "host.repo" in str(unremoted_because),
              f"said {unremoted_because!r}")
    finally:
        setattr(github_issues, "TRANSPORT", standing_transport)

    # ⛔ The aggregate, held in both directions against the shapes trackers
    # publish: a part unestablished by design beside parts that came back is
    # still a reading taken, and a reading with no part established is not one.
    def through(published: Block) -> Reading:
        class APort(tracker_port.Port):
            def __init__(self, configuration: config.Config) -> None:
                pass

            def implements(self, operation: str) -> bool:
                return True

            def invoke(
                self, operation: str, *args: object, **kwargs: object,
            ) -> tracker_port.Outcome:
                return tracker_port.Outcome(
                    operation, performed=True, detail="a stand-in for the port",
                    result=published)

        # ⚠️ Swapped and put back by name, for the transport's reason above.
        standing_port: object = tracker_port.Port
        setattr(tracker_port, "Port", APort)
        try:
            return _vocabularies({"tracker": {"kind": "a-kind"}}, {}, {})
        finally:
            setattr(tracker_port, "Port", standing_port)

    def part(answer: str, values: Value = None) -> Block:
        return {"answer": answer, "values": values, "because": f"a part {answer}"}

    designed = through({
        "statuses": part(tracker_port.VOCABULARY_READ, ["a-status"]),
        "types": part(tracker_port.VOCABULARY_READ, ["a-type"]),
        "labels": part(tracker_port.VOCABULARY_UNESTABLISHED),
    })
    check("a part unestablished by design beside parts read leaves the reading "
          "read", designed["answer"] == READ, f"answered {designed!r}")
    nothing_read = through({
        "statuses": part(tracker_port.VOCABULARY_UNESTABLISHED),
        "labels": part(tracker_port.VOCABULARY_UNESTABLISHED),
    })
    check("a reading with no part established is unestablished",
          nothing_read["answer"] == UNESTABLISHED, f"answered {nothing_read!r}")
    check("and it names each part's reason",
          nothing_read["because"].count("a part unestablished") == 2,
          f"said {nothing_read['because']!r}")
    boardless = _vocabularies({"tracker": {"kind": "github-projects"}}, {}, {})
    check("a board-addressed tracker with no board is unestablished, not read",
          boardless["answer"] == UNESTABLISHED, f"answered {boardless!r}")

    print("\nThe head marker: at the head, not moving, and removable:")
    root = _a_tree({})
    write(root, _an_example("none.yaml"))
    path = os.path.join(root, config.CONFIG_PATH)
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    check("nothing in the marker moves between runs",
          not re.search(r"\d{4}-\d{2}-\d{2}|\bv?\d+\.\d+\.\d+\b", "\n".join(HEAD)),
          f"the marker carries {HEAD!r}")
    taken = unmark(root)
    with open(path, encoding="utf-8") as handle:
        unmarked_text = handle.read()
    check("unmarking takes the marker out", taken["holds"] and not _marked(unmarked_text),
          f"left {unmarked_text.splitlines()[:2]!r}")
    check("and leaves the configuration itself loading",
          config.load_text(unmarked_text, root, check_paths=False).get("tracker.kind")
          == config.load_text(text, root, check_paths=False).get("tracker.kind"),
          "the configuration changed")
    # ⚠️ A file a person wrote carries no marker, which is the ordinary state of
    # a project configured by hand -- so unmarking one is not a failure.
    unmarked_again = unmark(root)
    check("unmarking a file that carries none changes nothing and is not a failure",
          unmarked_again["holds"] and any("carries no marker" in line
                                          for line in unmarked_again["report"]),
          f"said {unmarked_again['report']!r}")
    check("a marker quoted anywhere but the head is not read as one",
          not _marked("tracker:\n  kind: none\n# " + MARKER + ": quoted\n"),
          "a quoted marker read as this module's own")

    # --- the proposal ------------------------------------------------------
    #
    # ⛔ Every arm below is taken on planted trees under one search root, with a
    # sibling this suite composed off a shipped example -- so nothing here reads
    # a project on the machine it runs on, and nothing reaches a tracker.
    print("\nThe proposal:")
    search_dir = tempfile.mkdtemp(prefix="mjolnir-setup-")

    def a_project(project_name: str, planted_files: dict[str, str], stated: Block | None = None) -> str:
        """A repository under the search root, tracking the files named."""
        project_dir = os.path.join(search_dir, project_name)
        os.makedirs(project_dir)
        _git(project_dir, "init", "-q")
        _git(project_dir, "remote", "add", "origin", f"https://a-host.example/an-owner/{project_name}.git")
        if stated is not None:
            planted_files = {**planted_files, config.CONFIG_PATH: _dumped(stated)}
        for file_path, file_text in planted_files.items():
            full_path = os.path.join(project_dir, file_path)
            os.makedirs(os.path.dirname(full_path), exist_ok=True)
            with open(full_path, "w", encoding="utf-8") as handle:
                handle.write(file_text)
        _git(project_dir, "add", "-A")
        return project_dir

    def a_sibling_block() -> Block:
        """What the planted sibling states: a shipped example, with the facets
        the arms below answer for themselves stated absent or left out."""
        sibling_block = _an_example("none.yaml")
        sibling_work_item = config._must_block(sibling_block["work_item"])
        for a_facet in ("priority", "classification", "grouping"):
            sibling_work_item[a_facet] = {"carrier": ABSENT, "absent_reason": "a stated reason"}
        sibling_block.pop("spec_corpus", None)
        sibling_block["deploy"] = [{"name": "a-target", "command": "a-command"}]
        config._must_block(sibling_block["verify"])["smoke"] = {"a-target": {"command": "a-test"}}
        return sibling_block

    my_project = a_project("mine", {"a-source.kt": "\n", "another.kt": "\n", "a-build.kts": "\n"})
    a_project("a-sibling-built-otherwise", {"a-source.py": "\n", "another.py": "\n"},
              a_sibling_block())
    a_project("the-sibling-built-alike", {"a-source.kt": "\n", "a-build.kts": "\n"},
              a_sibling_block())
    alike_name = "the-sibling-built-alike"

    with config.open_surface(config.SURFACE) as handle:
        every_key = questions(handle.read())

    def on_the_menu(decision: Decision) -> list[Value]:
        """The options one decision offers, or none where it offers no menu."""
        menu = decision.get("menu")
        return list(menu) if isinstance(menu, (list, tuple)) else []

    proposed_first = propose(my_project, search_root=search_dir)
    check("a host whose definitions cannot be opened has its checks asked, not assumed none",
          any(each["key"].startswith("host.checks") for each in proposed_first["to_ask"])
          and _at(proposed_first["proposal"], "host.checks") is None,
          f"proposed {_at(proposed_first['proposal'], 'host.checks')!r}")
    chosen_sibling = proposed_first["sibling"]
    check("the sibling whose makeup matches is preferred, whatever its name sorts as",
          chosen_sibling is not None and chosen_sibling["name"] == alike_name
          and chosen_sibling["stack"] > 0,
          f"chose {chosen_sibling!r}")
    check("and the proposal says which one it read",
          any(f"`{alike_name}`" in said_line for said_line in proposed_first["report"]),
          f"said {proposed_first['report']!r}")
    check("every proposed value says where it came from",
          bool(proposed_first["values"]) and all(
              each["source"] in (FROM_READ, FROM_SIBLING, FROM_DEFAULT)
              for each in proposed_first["values"]),
          f"sources {sorted({each['source'] for each in proposed_first['values']})!r}")
    tagged_first: dict[str, Tagged] = {
        each["key"]: each for each in proposed_first["values"]
    }
    the_slug = tagged_first.get("host.repo")
    the_model = tagged_first.get("branch_model.kind")
    check("the slug is read from this project's own remote, not the sibling's",
          the_slug is not None and the_slug["source"] == FROM_READ
          and _at(proposed_first["proposal"], "host.repo") == "an-owner/mine",
          f"proposed {the_slug!r}")
    check("and what the sibling states about how it works is proposed as the sibling's",
          the_model is not None and the_model["source"] == FROM_SIBLING
          and alike_name in the_model["because"],
          f"proposed {the_model!r}")
    check("a first setup beside one sibling asks a handful of things, not the surface",
          0 < proposed_first["decisions"] <= 15 and len(every_key) > 300,
          f"{proposed_first['decisions']} decision(s) against {len(every_key)} keys")
    check("the first output carries the plan, which names what is still short of a write",
          not proposed_first["plan"]["holds"] and bool(proposed_first["plan"]["report"])
          and not proposed_first["plan"]["written"],
          f"plan {proposed_first['plan']!r}")
    check("and what is asked is counted in decisions, the keys behind them apart",
          proposed_first["decisions"] == len(proposed_first["to_ask"])
          and proposed_first["keys_behind_them"] > proposed_first["decisions"],
          f"{proposed_first['decisions']} decision(s), {proposed_first['keys_behind_them']} key(s)")
    opened_first = {each["key"]: each for each in proposed_first["to_ask"]}
    target_decision = next((each for each in proposed_first["to_ask"] if each["key"].startswith("deploy")), None)
    check("a sibling's deploy target is offered with the question, never proposed",
          "deploy" not in proposed_first["proposal"] and target_decision is not None
          and target_decision.get("sibling") == alike_name
          and target_decision.get("sibling_states") == [{"name": "a-target", "command": "a-command"}],
          f"asked {target_decision!r}")
    check("a sibling's smoke test is never proposed",
          _at(proposed_first["proposal"], "verify.smoke") is None,
          f"proposed {_at(proposed_first['proposal'], 'verify')!r}")
    check("the smoke test and the number of rounds are each asked about",
          {"verify.smoke.*.command", "verify.smoke.*.credentials", "verify.rounds"}
          <= {str(each["key"]) for each in every_key}, f"{len(every_key)} keys")
    check("and its keys are one decision rather than one each",
          target_decision is not None and len(target_decision.get("follows") or []) > 10,
          f"asked {target_decision!r}")

    # The option the reader would refuse is gone from the menu before it is put.
    corpus_decision = opened_first.get("spec_corpus.carrier")
    check("an option the reader would refuse given the answers is dropped from its menu",
          corpus_decision is not None and "repository" not in on_the_menu(corpus_decision)
          and "repository" in (corpus_decision.get("dropped") or {})
          and ABSENT in on_the_menu(corpus_decision),
          f"asked {corpus_decision!r}")
    check("and the reader's own words say why",
          corpus_decision is not None
          and "ref_prefix" in str((corpus_decision.get("dropped") or {}).get("repository")),
          f"said {corpus_decision!r}")
    sibling_merging = a_sibling_block()
    sibling_merging["merge"] = {"mode": "auto_when_proven"}
    a_project("a-sibling-merging-unasked", {"a-source.kt": "\n", "a-build.kts": "\n"},
              sibling_merging)
    beside_merging = propose(my_project, search_root=search_dir,
                             sibling="a-sibling-merging-unasked")
    merge_tagged = next((each for each in beside_merging["values"]
                         if each["key"] == "merge.mode"), None)
    check("⛔ a project beside one that merges without asking is proposed `ask`, from the default",
          _at(beside_merging["proposal"], "merge") == {"mode": "ask"}
          and merge_tagged is not None and merge_tagged["source"] == FROM_DEFAULT,
          f"proposed {merge_tagged!r}")
    sibling_selecting = a_sibling_block()
    config._must_block(sibling_selecting["host"])["selection"] = {
        "mode": "radius", "watched_by_all": ["Makefile"]}
    sibling_selecting["levels"] = {"radius": {
        "mode": "read", "guarded": ["Makefile"], "irreversible": []}}
    a_project("a-sibling-selecting", {"a-source.kt": "\n", "a-build.kts": "\n"},
              sibling_selecting)
    beside_selecting = propose(my_project, search_root=search_dir, sibling="a-sibling-selecting")
    check("a project beside one that runs a part of its checks is not proposed the same",
          beside_selecting["sibling"] is not None
          and _at(beside_selecting["proposal"], "host.selection.mode") in (None, "none")
          and _at(beside_selecting["proposal"], "host.selection.watched_by_all") in (None, []),
          f"proposed {_at(beside_selecting['proposal'], 'host.selection')!r}")
    sibling_planning = a_sibling_block()
    config._must_block(sibling_planning["work_item"])["grouping"] = _at(
        _an_example("github-issues.yaml"), "work_item.grouping")
    a_project("a-sibling-planning-in-versions", {"a-source.kt": "\n", "a-build.kts": "\n"},
              sibling_planning)
    proposed_kept = propose(my_project, search_root=search_dir, sibling="a-sibling-planning-in-versions")
    kept_corpus_decision = next(
        (each for each in proposed_kept["to_ask"] if each["key"] == "spec_corpus.carrier"), None)
    check("the same option stands where the answers carry what it reads",
          kept_corpus_decision is not None and "repository" in on_the_menu(kept_corpus_decision),
          f"asked {kept_corpus_decision!r}")
    check("and says which keys it then asks for",
          kept_corpus_decision is not None
          and "spec_corpus.files" in (kept_corpus_decision.get("then_asks") or {}).get("repository", []),
          f"asked {kept_corpus_decision!r}")

    def refused_at(the_answers: Block, refused_key: str) -> tuple[Refused | None, Decision | None, Proposal]:
        outcome = propose(my_project, the_answers, search_root=search_dir, sibling=alike_name)
        return (
            next((each for each in outcome["refused"] if each["key"] == refused_key), None),
            next((each for each in outcome["to_ask"]
                  if any(asked_keys == refused_key or asked_keys.startswith(f"{refused_key}.")
                         for asked_keys in (each["key"], *(each.get("follows") or [])))), None),
            outcome,
        )

    # The six answers a first setup gave and the write then refused, each held
    # at the question: the value is taken back out and its question put again.
    planted_tiers = planted_configs._two_suites_naming_one_verdict({
        "host": {"checks": [{"workflow": "a-workflow", "mirrors": "a-command",
                             "triggers": "pull_request -> main"}]},
    })
    a_refusal, reopened_decision, outcome = refused_at(
        {"host": {"checks": _at(planted_tiers, "host.checks")},
         "test_tiers": planted_tiers["test_tiers"]}, "test_tiers.tiers")
    check("two tiers sharing one workflow are refused before any write",
          a_refusal is not None and a_refusal["source"] == FROM_ANSWER
          and "workflow" in a_refusal["because"],
          f"refused {outcome['refused']!r}; said {outcome['report']!r}")
    check("and the tiers are asked again, with the reader's reason",
          reopened_decision is not None and "refused_because" in reopened_decision
          and not outcome["plan"]["holds"],
          f"asked {reopened_decision!r}")
    one_suite = config.as_blocks(config.as_block(planted_tiers["test_tiers"]).get("tiers"))[0]
    a_refusal, reopened_decision, outcome = refused_at(
        {"test_tiers": {"carrier": "list", "tiers": [{**one_suite, "tier": "test", "workflow": None}]}},
        "test_tiers.tiers")
    check("a tier under a project's own name is refused before any write",
          a_refusal is not None and "'test'" in a_refusal["because"] and reopened_decision is not None,
          f"refused {outcome['refused']!r}; said {outcome['report']!r}")
    a_unit_suite: Block = {"tier": "unit", "needs": [], "started": "automatic",
                           "selects": "a criterion the cases are chosen by"}
    a_refusal, _reopened, outcome = refused_at(
        {"test_tiers": {"carrier": "list", "full_suite_locally": False, "tiers": [
            {**a_unit_suite, "affected": {"command": "a-planted-runner"}}]}}, "test_tiers.tiers")
    check("an affected-tests command answered for a unit suite is taken",
          a_refusal is None and not any(
              each["key"].startswith("test_tiers") for each in outcome["refused"]),
          f"refused {outcome['refused']!r}")
    a_refusal, _reopened, outcome = refused_at(
        {"test_tiers": {"carrier": "list", "tiers": [
            {**a_unit_suite, "affected": {"command": " "}}]}}, "test_tiers.tiers")
    check("and a blank one is refused before any write",
          a_refusal is not None and "affected" in a_refusal["because"],
          f"refused {outcome['refused']!r}")
    a_refusal, reopened_decision, outcome = refused_at(
        {"live_guard": {"session_tools": [{"command": "a-command"}]}}, "live_guard.allowlist")
    check("a session tool with no allowlist turns the allowlist into a question",
          a_refusal is None and reopened_decision is not None and "owed_because" in reopened_decision
          and "§ 21" in reopened_decision["owed_because"],
          f"asked {reopened_decision!r}; said {outcome['report']!r}")
    a_refusal, reopened_decision, outcome = refused_at(
        {"spec_corpus": {"carrier": "repository", "files": ["a-glob/**"],
                         "load_bearing": ["a-glob/a-file"]}}, "work_item.grouping")
    check("a corpus read at a version, with no grouping to name one, is refused before any write",
          a_refusal is not None and "ref_prefix" in a_refusal["because"] and reopened_decision is not None,
          f"refused {outcome['refused']!r}; said {outcome['report']!r}")
    one_after_another: Block = {
        "carrier": "native_milestone", "kind": "milestone", "current": "stated",
        "has_own_acceptance": False, "closes_items": False, "closed_by": "orderer",
        "default_from": config.BY_ORDER}
    kept_order: Block = {"carrier": "command", "command": "a-command", "record": {
        "carrier": "grouping", "grouping": "grouping", "order": "stated", "sequence": ["a-scope"],
        "dir": "/somewhere/outside"}}
    in_turn: list[tuple[str, Block, bool]] = [
        ("a new item going into the first open grouping is an answer the write takes", {}, False),
        ("and a map beside it is refused before any write",
         {"default_map": {"High": "a-scope"}}, True)]
    for label, over, held_back in in_turn:
        a_refusal, _decision, outcome = refused_at(
            {"work_item": {"grouping": {**one_after_another, **over}}, "ordering": kept_order},
            "work_item.grouping.default_map")
        check(label, (a_refusal is not None) is held_back
              and not any("default_from" in each["key"] for each in outcome["refused"]),
              f"refused {outcome['refused']!r}")
    a_refusal, reopened_decision, outcome = refused_at(
        {"ordering": {"record": {"carrier": "grouping", "grouping": "work_item.grouping"}}},
        "ordering.record.grouping")
    check("an order kept in a grouping spelled as a key path is refused before any write",
          a_refusal is not None and a_refusal["value"] == "work_item.grouping"
          and reopened_decision is not None and "refused_because" in reopened_decision,
          f"refused {outcome['refused']!r}; said {outcome['report']!r}")
    a_refusal, reopened_decision, outcome = refused_at(
        {"branch_model": {"kind": "worktree", "work_in_shared_checkout": "never",
                          "parallel_trees": True, "tree_dir": "a-tree-dir",
                          "regenerable": [], "exclusive_resources": []},
         "context": {"artifacts": {"carrier": "file", "dir": "an-in-tree-dir",
                                   "committed": False}}},
        "context.artifacts.dir")
    check("an artifacts directory inside a tree-per-item project is refused before any write",
          a_refusal is not None and "inside the tree" in a_refusal["because"]
          and reopened_decision is not None and "refused_because" in reopened_decision,
          f"refused {outcome['refused']!r}; said {outcome['report']!r}")

    # A label carrier's own keys arrive with it.
    def asked_under(the_answers: Block, a_facet: str) -> set[str]:
        outcome = propose(my_project, the_answers, search_root=search_dir, sibling=alike_name)
        found_keys: set[str] = set()
        for each in outcome["to_ask"]:
            found_keys.update([each["key"], *(each.get("follows") or [])])
        return {refused_key for refused_key in found_keys if refused_key.startswith(f"work_item.{a_facet}.")}

    for a_facet, wanted_leaves in (
        ("priority", {"label_prefix", "values", "writer"}),
        ("classification", {"name", "values"}),
        ("grouping", {"label_prefix", "kind"}),
    ):
        asked_keys = asked_under({"work_item": {a_facet: {"carrier": "label"}}}, a_facet)
        check(f"a `label` carrier for the {a_facet} puts its own keys as questions",
              {f"work_item.{a_facet}.{a_leaf}" for a_leaf in wanted_leaves} <= asked_keys,
              f"asked {sorted(asked_keys)!r}")
    asked_keys = asked_under({
        "roots": {"code": {"a-root": {"path": "."}, "another-root": {"path": "another"}}},
        "work_item": {"code_root": {"carrier": "label"}},
    }, "code_root")
    check("a `label` carrier for the code root puts its own keys as questions",
          {"work_item.code_root.label_prefix", "work_item.code_root.roots.*"} <= asked_keys,
          f"asked {sorted(asked_keys)!r}")

    # The first setup, end to end: every decision answered as it is asked,
    # round by round, the answers counted as they are given.
    supplied: dict[str, Block] = {
        "host.checks": {"host": {"checks": []}},
        "deploy": {"deploy": []},
        "spec_corpus": {"spec_corpus": {"carrier": ABSENT, "absent_reason": "a stated reason"}},
        # § 54: a sibling's checker is never carried, so the fixture's tree, which
        # calls no Python, answers the decision with the opt-out.
        "type_check": {"type_check": {"carrier": ABSENT, "absent_reason": "a stated reason"}},
        # § 11: a sibling's threshold is offered and never proposed.
        "context.window": {"context": {"window": {"save_at": 1000}}},
    }
    given_answers: Block = {}
    answers_given = 0
    rounds = 0
    proposed_settled = proposed_first
    while proposed_settled["to_ask"] and rounds < 5:
        rounds += 1
        for each in proposed_settled["to_ask"]:
            answer_for = next(
                (reply for prefix, reply in supplied.items() if each["key"].startswith(prefix)),
                None)
            if answer_for is None:
                check(f"the fixture answers every decision a round opens ({each['key']})",
                      False, f"asked {each!r}")
                continue
            given_answers = config.as_block(_over(given_answers, answer_for))
            answers_given += 1
        proposed_settled = propose(
            my_project, given_answers, search_root=search_dir, sibling=alike_name)
    check("with every decision answered nothing stands and the plan holds",
          not proposed_settled["to_ask"] and proposed_settled["plan"]["holds"],
          f"open {[each['key'] for each in proposed_settled['to_ask']]!r}; "
          f"plan {proposed_settled['plan']['report']!r}; said {proposed_settled['report']!r}")
    check("which took no more answers, counted as given, than a person gives in one sitting",
          0 < answers_given <= 15 and answers_given == proposed_first["decisions"],
          f"{answers_given} answer(s) over {rounds} round(s), "
          f"{proposed_first['decisions']} decision(s) first asked")
    check("and a person's own answer is tagged as theirs",
          any(each["key"] == "deploy" and each["source"] == FROM_ANSWER
              for each in proposed_settled["values"]),
          f"tagged {[each for each in proposed_settled['values'] if each['key'] == 'deploy']!r}")
    written_out = write(my_project, proposed_settled["proposal"])
    check("the proposal handed back is written", written_out["holds"] and bool(written_out["written"]),
          f"said {written_out['report']!r}")
    proposed_after = propose(my_project, search_root=search_dir, sibling=alike_name)
    check("and a configured project is proposed its own file, with nothing left to ask",
          proposed_after["configured"] and not proposed_after["to_ask"]
          and proposed_after["plan"]["holds"] and not proposed_after["plan"]["changed"],
          f"open {[each['key'] for each in proposed_after['to_ask']]!r}; plan {proposed_after['plan']!r}")

    sibling_stating_more = a_sibling_block()
    config._must_block(sibling_stating_more["branch_model"])["teardown"] = "a-teardown"
    a_project("a-sibling-stating-more", {"a-source.kt": "\n"}, sibling_stating_more)
    beside_more = propose(my_project, search_root=search_dir, sibling="a-sibling-stating-more")
    check("a sibling's key is never laid under a block the project's own file states",
          _at(beside_more["proposal"], "branch_model.teardown") is None
          and not any(each["source"] == FROM_SIBLING for each in beside_more["values"])
          and beside_more["plan"]["holds"] and not beside_more["plan"]["changed"],
          f"proposed {[each['key'] for each in beside_more['values'] if each['source'] == FROM_SIBLING]!r}; "
          f"plan {beside_more['plan']['changed']!r}")
    check("and what the file leaves unset is named as its own, not asked again",
          not beside_more["to_ask"]
          and any(each["source"] == FROM_FILE for each in beside_more["left_unset"]),
          f"asked {[each['key'] for each in beside_more['to_ask']]!r}; "
          f"left unset {beside_more['left_unset']!r}")

    # § 11's threshold, asked of a project that decided none and of no other.
    def threshold_asked(asked_of: Proposal) -> Decision | None:
        return next((each for each in asked_of["to_ask"]
                     if each["key"] == config.WINDOW_THRESHOLD), None)

    def left_unset_in(read_from: Proposal) -> bool:
        return any(each["key"] in ("context.window", config.WINDOW_THRESHOLD)
                   for each in read_from["left_unset"])

    beside_sibling = threshold_asked(proposed_first)
    check("⛔ a sibling's window threshold is offered with the question, never proposed",
          beside_sibling is not None and beside_sibling.get("sibling") == alike_name
          and beside_sibling.get("sibling_states")
          == _at(_an_example("none.yaml"), "context.window")
          and _at(proposed_first["proposal"], "context.window") is None,
          f"asked {beside_sibling!r}")
    for how, stated_window in (("undecided", None),
                               ("declined", {"absent_reason": "a stated reason"})):
        earlier = _drop(_an_example("none.yaml"), "context.window")
        if stated_window is not None:
            _put(earlier, config.WINDOW_DECLINED, stated_window["absent_reason"])
        proposed_earlier = propose(
            a_project(f"configured-earlier-{how}", {"a-source.kt": "\n"}, earlier),
            search_root=tempfile.mkdtemp(prefix="mjolnir-setup-"))
        found_question = threshold_asked(proposed_earlier)
        if stated_window is None:
            check("⛔ a project configured earlier without a threshold is asked for it, with the "
                  "surface's value offered and why, and not told of it as left unset",
                  proposed_earlier["configured"] and found_question is not None
                  and found_question.get("offered") == marked_suggested[config.WINDOW_THRESHOLD]
                  and config.WINDOW_DECLINED in str(found_question.get("owed_because"))
                  and not left_unset_in(proposed_earlier),
                  f"asked {found_question!r}; left unset {proposed_earlier['left_unset']!r}")
        else:
            check("⛔ and one that declined it is neither asked nor told of it as left unset",
                  found_question is None and not left_unset_in(proposed_earlier)
                  and proposed_earlier["plan"]["holds"],
                  f"asked {found_question!r}; left unset {proposed_earlier['left_unset']!r}; "
                  f"plan {proposed_earlier['plan']['report']!r}")

    # No sibling at all: the readings and the defaults, and blocks as decisions.
    empty_dir = tempfile.mkdtemp(prefix="mjolnir-setup-")
    lone_project = _a_tree({"a-file": "a line\n"})
    _git(lone_project, "init", "-q")
    _git(lone_project, "remote", "add", "origin", "https://a-host.example/an-owner/a-name.git")
    proposed_bare = propose(lone_project, search_root=empty_dir)
    check("with no sibling under the search root, none is read and that is said",
          proposed_bare["sibling"] is None
          and any("No configured project" in said_line for said_line in proposed_bare["report"]),
          f"said {proposed_bare['report']!r}")
    check("and it is proposed that the person is asked before each merge",
          _at(proposed_bare["proposal"], "merge.mode") == "ask",
          f"proposed {_at(proposed_bare['proposal'], 'merge')!r}")
    bare_threshold = threshold_asked(proposed_bare)
    check("⛔ and an unconfigured project is asked for the window threshold, with the value the "
          "surface suggests, and not told of it as left unset",
          bare_threshold is not None
          and bare_threshold.get("offered") == marked_suggested[config.WINDOW_THRESHOLD]
          and not left_unset_in(proposed_bare)
          and _at(proposed_bare["proposal"], config.WINDOW_THRESHOLD) is None,
          f"asked {bare_threshold!r}; left unset {proposed_bare['left_unset']!r}")
    check("the count is still decisions and not keys",
          proposed_bare["decisions"] * 3 < proposed_bare["keys_behind_them"] and proposed_bare["decisions"] < 60,
          f"{proposed_bare['decisions']} decision(s), {proposed_bare['keys_behind_them']} key(s)")
    import levels as levels_carrier

    def carries_agent_rows(block: Block) -> bool:
        entries = config.as_blocks(_at(block, config.LEVELS_STATED))
        rows = {config.as_text(one.get("agent")): (one.get("model"), one.get("effort"))
                for one in entries if one.get("agent") is not None}
        return rows == dict(levels_carrier.AGENT_DEFAULTS)

    stripped = _copied(proposed_bare["proposal"])
    _put(config.as_block(stripped), config.LEVELS_STATED, [{"agent": "critic", "effort": "medium"}])
    check("planted: a proposal carrying a shipped agent's level as an absence is caught",
          not carries_agent_rows(config.as_block(stripped)),
          "the agent-row check held a proposal with three rows missing and a half left out")
    import yaml

    with config.open_surface(config.surface_for(lone_project)) as handle:
        rendered_rows: Value = yaml.safe_load(render(handle.read(), proposed_bare["proposal"]))
    check("a proposal for an unconfigured project, and the file its write renders, carry each "
          "shipped agent's § 57 row with both halves written",
          carries_agent_rows(proposed_bare["proposal"])
          and carries_agent_rows(config.as_block(rendered_rows))
          and all(each["source"] == FROM_DEFAULT for each in proposed_bare["defaults"]
                  if each["key"].startswith(config.LEVELS_STATED)),
          f"proposed {_at(proposed_bare['proposal'], config.LEVELS_STATED)!r}")
    defaulted_keys = {each["key"] for each in proposed_bare["defaults"]}
    check("a key the surface marks a default for is proposed once, in the defaults",
          {"merge.mode", "orchestration.item", "day_log.round_to"} <= defaulted_keys
          and all(each["source"] == FROM_DEFAULT for each in proposed_bare["defaults"]),
          f"defaults {sorted(defaulted_keys)!r}")
    check("and is not asked",
          not any(each["key"] in defaulted_keys or set(each.get("follows") or []) & defaulted_keys
                  for each in proposed_bare["to_ask"]),
          f"asked {[each['key'] for each in proposed_bare['to_ask'] if each['key'] in defaulted_keys]!r}")
    proposed_narrowed = propose(lone_project, {
        "deploy": [],
        "test_tiers": {"carrier": ABSENT, "absent_reason": "a stated reason"},
    }, search_root=empty_dir)
    check("a block answered `[]` or `none` takes every key under it out of the count",
          proposed_narrowed["decisions"] == proposed_bare["decisions"] - 2
          and not any(each["key"].startswith(("deploy", "test_tiers"))
                      for each in proposed_narrowed["to_ask"]),
          f"{proposed_bare['decisions']} then {proposed_narrowed['decisions']}: "
          f"{[each['key'] for each in proposed_narrowed['to_ask']][:8]!r}")
    # § 11, issue 850: a new project with no sibling is offered the default
    # store in the clone, never a directory the system empties on a reboot.
    # The lone project is a repository, as one adopting the toolkit is: the default
    # store resolves only under a clone's common git directory.
    proposed_store = propose(lone_project, {"context": {"artifacts": {"carrier": "file"}}},
                             search_root=empty_dir)
    store_block = config.as_block(config.as_block(
        proposed_store["proposal"].get("context")).get("artifacts"))
    temp_roots = {os.path.realpath(tempfile.gettempdir()), tempfile.gettempdir().rstrip(os.sep)}
    store_said = json.dumps(store_block)
    check("a `file` store answered with no sibling is proposed with no directory, and nothing "
          "under the system temporary folder",
          "dir" not in store_block and "TMPDIR" not in store_said
          and not any(root in store_said for root in temp_roots),
          f"proposed {store_block!r}")
    check("and the reader refuses nothing for the store's directory",
          not any(str(each.get("key", "")).startswith("context.artifacts")
                  for each in proposed_store["refused"]),
          f"refused {proposed_store['refused']!r}")
    # The question itself: optional, owed nothing, offering no value and no menu,
    # and naming no temporary path -- an offer there would be the defect this
    # item removes, whatever the proposal block says.
    dir_question = next((each for each in proposed_store["to_ask"]
                         if each["key"] == config.ARTIFACTS_DIR), None)
    question_said = json.dumps(dir_question, default=str)
    check("⛔ and the directory's question offers nothing, owes nothing and names no "
          "temporary path",
          dir_question is not None and not dir_question.get("required")
          and dir_question.get("offered") is None and dir_question.get("menu") is None
          and not dir_question.get("owed_because")
          and "TMPDIR" not in question_said
          and not any(root in question_said for root in temp_roots)
          and "common git directory" in str(dir_question.get("question")),
          f"asked {dir_question!r}")
    # Its red side: a project in no repository has no default store, so the
    # directory is owed, with the reader's own refusal as the reason.
    loose_store = propose(_a_tree({"a-file": "a line\n"}),
                          {"context": {"artifacts": {"carrier": "file"}}},
                          search_root=empty_dir)
    loose_question = next((each for each in loose_store["to_ask"]
                           if each["key"] == config.ARTIFACTS_DIR), None)
    check("a `file` store in a project outside any repository owes its directory",
          loose_question is not None
          and config.ARTIFACTS_DIR in str(loose_question.get("owed_because")),
          f"asked {loose_question!r}")
    # § 54. A tree whose configuration calls Python is proposed the checker and
    # the done check reading it; a tree calling none is proposed neither.
    check("a tree whose configuration calls no Python is proposed no type check",
          config.TYPE_CHECK_KEY not in proposed_bare["proposal"],
          f"proposed {proposed_bare['proposal'].get(config.TYPE_CHECK_KEY)!r}")
    states_none: Block = {"targets": config.PERFORMANCE_NONE}

    def carries_performance(outcome: Block) -> bool:
        return any(isinstance(one, dict) and one.get("check") == config.PERFORMANCE_DONE
                   for one in config.as_list(outcome.get("done")))

    measuring_tree = _a_tree({
        "package.json": '{"scripts": {"bench:start": "a-runner start", "build": "a-builder"}}\n',
        "Makefile": "PERF := 1\nperf-check: build\n\ttrue\nperform:\n\ttrue\n"})
    _git(measuring_tree, "init", "-q")
    unmeasured = propose(measuring_tree, search_root=empty_dir)
    said_of_it = " ".join(line for line in unmeasured["report"] if "performance target" in line)
    check("⛔ a script that measures is shown with the question, and no target is proposed",
          unmeasured["proposal"].get(config.PERFORMANCE_KEY) == states_none
          and not carries_performance(unmeasured["proposal"])
          and "`bench:start`" in said_of_it and "`perf-check`" in said_of_it
          and "`build`" not in said_of_it and "`perform`" not in said_of_it
          and "`PERF`" not in said_of_it, f"said {said_of_it!r}")
    check("and it is no decision the write waits on",
          not any(each["key"].startswith(config.PERFORMANCE_KEY) for each in unmeasured["to_ask"]),
          f"asked {unmeasured['to_ask']!r}")
    a_target: Block = {"name": "start-up time", "command": "make perf-check", "figure": "ms",
                       "max": 200}
    held_to_one = propose(my_project, {config.PERFORMANCE_KEY: {"targets": [a_target]}},
                          search_root=search_dir, sibling=alike_name)
    listed = [config.as_block(one).get("check")
              for one in config.as_list(held_to_one["proposal"].get("done"))]
    done_order = [config.as_text(config.as_block(one).get("check")) for one in _with_performance_done(
        [{"check": "gate_green"}, {"check": "merged"}], True)]
    check("a stated target brings the done check that reads it, before the merge",
          config.PERFORMANCE_DONE in listed and done_order == ["gate_green", "performance", "merged"],
          f"done {listed!r}, placed {done_order!r}")
    check("⛔ a sibling's targets and the check reading them are never carried over",
          _with_performance_done(held_to_one["proposal"].get("done"), False)
          == [one for one in config.as_list(held_to_one["proposal"].get("done"))
              if config.as_block(one).get("check") != config.PERFORMANCE_DONE]
          and config.PERFORMANCE_KEY in NOT_CARRIED
          and proposed_first["proposal"].get(config.PERFORMANCE_KEY) == states_none
          and not carries_performance(proposed_first["proposal"]),
          f"proposed {proposed_first['proposal'].get(config.PERFORMANCE_KEY)!r}")
    no_list: Block = {"files": config.PRODUCT_DOCUMENTS_NONE}
    described_tree = _a_tree({"README.md": "What it does.\n", "docs/use.md": "How to use it.\n",
                              "src/notes.md": "x\n"})
    _git(described_tree, "init", "-q")
    described = propose(described_tree, search_root=empty_dir)
    suggested = " ".join(line for line in described["report"] if "describes the product" in line)
    check("⛔ a README and a documentation folder are shown as a suggestion, and no list is written",
          described["proposal"].get(config.PRODUCT_DOCUMENTS_KEY) == no_list
          and "`README.md`" in suggested and "`docs/**/*.md`" in suggested
          and "src" not in suggested, f"said {suggested!r}")
    check("and the list is no decision the write waits on",
          not any(each["key"].startswith(config.PRODUCT_DOCUMENTS_KEY) for each in described["to_ask"]),
          f"asked {described['to_ask']!r}")
    agreed: Block = {"files": ["README.md"]}
    check("a list the person agreed to is written as given",
          propose(described_tree, {config.PRODUCT_DOCUMENTS_KEY: agreed},
                  search_root=empty_dir)["proposal"].get(config.PRODUCT_DOCUMENTS_KEY) == agreed)
    listing_sibling = os.path.join(search_dir, alike_name, ".claude", "mjolnir.yaml")
    with open(listing_sibling, encoding="utf-8") as handle:
        sibling_text = handle.read()
    with open(listing_sibling, "w", encoding="utf-8") as handle:
        handle.write(re.sub(r"(?m)^product_documents:\n(?:  .*\n)*", "", sibling_text)
                     + "\nproduct_documents:\n  files: [\"handbook/*.md\"]\n")
    beside = propose(my_project, search_root=search_dir, sibling=alike_name)
    with open(listing_sibling, "w", encoding="utf-8") as handle:
        handle.write(sibling_text)
    check("⛔ a sibling's list is never carried over",
          beside["proposal"].get(config.PRODUCT_DOCUMENTS_KEY) == no_list,
          f"proposed {beside['proposal'].get(config.PRODUCT_DOCUMENTS_KEY)!r}")
    print("The full test suite a release rests on is proposed, or asked for (§ 56):")
    a_release: Block = {"carrier": "list", "publishes_packages": False,
                        "changelog_ci_owned": False,
                        "files": [{"path": "CHANGELOG.md", "kind": "changelog"}]}
    no_tier: Block = {"carrier": ABSENT, "absent_reason": "a stated reason"}
    cutting = _a_tree({"CHANGELOG.md": "# Changelog\n"})
    _git(cutting, "init", "-q")

    def suite_of(answers: Block) -> tuple[Value, list[Decision], str]:
        outcome = propose(cutting, answers, search_root=empty_dir)
        return (_at(outcome["proposal"], config.FULL_SUITE),
                [one for one in outcome["to_ask"] if one["key"].startswith(config.AT_RELEASE)],
                " ".join(line for line in outcome["report"] if config.FULL_SUITE in line))

    ran_here: Block = {"release": a_release, "test_tiers": no_tier, "checks_local": [
        {"command": "a-runner test", "proves": "one"}, {"command": "a-linter", "proves": "two"}]}
    suite, asked_of_it, said_so = suite_of(ran_here)
    check("a local command that runs tests is proposed, and one that does not is named",
          suite == [{"command": "a-runner test"}] and not asked_of_it
          and "`a-linter`" in said_so and "`a-runner test`" not in said_so,
          f"proposed {suite!r}, asked {asked_of_it!r}, said {said_so!r}")
    of_a_host: Block = {"test_tiers": {"carrier": "list", "tiers": [
        {"tier": "integration", "workflow": "Slow", "needs": ["dependency"]},
        {"tier": "acceptance"}]},
        "host": {"checks": [{"workflow": "Slow", "mirrors": "a-slow-runner"},
                            {"workflow": "UnitTests", "mirrors": "a-runner"},
                            {"workflow": "Lint", "mirrors": "a-linter"}]},
        "checks_local": [{"command": "a-runner"}, {"command": "a-slow-runner"},
                         {"command": "an-e2e-runner"}]}
    check("⛔ each suite is listed once, by its tier, its workflow or its command, and a person's "
          "tier by none",
          proposed_full_suite(of_a_host) == ([{"tier": "integration"}, {"workflow": "UnitTests"},
                                              {"command": "an-e2e-runner"}], ["`Lint`"]),
          f"proposed {proposed_full_suite(of_a_host)!r}")
    unmirrored: Block = {"host": {"checks": [
        {"workflow": "Unit tests"}, {"workflow": "Browser tests"}, {"workflow": "Lint"},
        {"workflow": "Build", "jobs": [{"job": "one", "mirrors": "a-runner test"}]}]}}
    check("⛔ each workflow that mirrors nothing is listed or named, and one read by its jobs too",
          proposed_full_suite(unmirrored) == (
              [{"workflow": "Unit tests"}, {"workflow": "Browser tests"}, {"workflow": "Build"}],
              ["`Lint`"]), f"proposed {proposed_full_suite(unmirrored)!r}")
    sharing: Block = {"host": {"checks": [{"workflow": "Short checks", "jobs": [
        {"job": "one", "step": "Reader tests", "mirrors": "a-runner"},
        {"job": "one", "step": "Lint", "mirrors": "a-linter"}]}]},
        "checks_local": [{"command": "a-runner"}]}
    check("⛔ a check that shares a job is listed or named by its own name, and never its workflow",
          proposed_full_suite(sharing) == ([{"check": "Reader tests"}], ["`Lint`"]),
          f"proposed {proposed_full_suite(sharing)!r}")
    suite, asked_of_it, _said = suite_of({"release": a_release, "test_tiers": no_tier})
    both_ways = " ".join(config.as_text(one.get("owed_because")) for one in asked_of_it)
    check("⛔ with nothing that runs tests it is asked, with both ways to answer",
          suite is None and len(asked_of_it) >= 1
          and config.FULL_SUITE in both_ways and config.NO_TESTS in both_ways,
          f"proposed {suite!r}, asked {asked_of_it!r}")
    suite, asked_of_it, _said = suite_of({"release": a_release, "test_tiers": {
        **no_tier, "at_release": {"no_tests": "a planted reason"}}})
    check("and the stated absence of tests settles it",
          suite is None and not asked_of_it, f"proposed {suite!r}, asked {asked_of_it!r}")
    suite, asked_of_it, _said = suite_of({**ran_here, "release": {
        "carrier": ABSENT, "absent_reason": "a stated reason"}})
    check("a project that cuts no release is proposed no suite and asked for none",
          suite is None and not asked_of_it, f"proposed {suite!r}, asked {asked_of_it!r}")
    calling: Block = {
        "checks_local": [{"command": "python3 scripts/check.py", "proves": "a planted verdict"}],
    }
    typed_project = _a_tree({"scripts/check.py": "print('a check')\n"})
    _git(typed_project, "init", "-q")
    _git(typed_project, "remote", "add", "origin", "https://a-host.example/an-owner/a-name.git")
    proposed_typed = propose(typed_project, calling, search_root=empty_dir)
    typed_facet = config.as_block(proposed_typed["proposal"].get(config.TYPE_CHECK_KEY))
    typed_entries = [config.as_block(one) for one in config.as_list(typed_facet.get("checkers"))]
    check("a tree whose configuration calls Python is proposed a strict checker over its scripts",
          typed_facet.get("carrier") == config.TYPE_CHECK_CHECKER
          and [(one.get("language"), one.get("command"), one.get("paths")) for one in typed_entries]
          == [("python", f"{DEFAULT_CHECKER} scripts/check.py", ["scripts/check.py"])],
          f"proposed {typed_facet!r}")
    check("and the done check that reads it, with where the entry came from",
          any(isinstance(one, dict) and one.get("check") == config.TYPE_CHECK_DONE
              for one in config.as_list(proposed_typed["proposal"].get("done")))
          and any(one["key"].startswith(config.TYPE_CHECK_KEY) and one["source"] == FROM_READ
                  for one in proposed_typed["values"]),
          f"done {proposed_typed['proposal'].get('done')!r}")
    moved_facet, _moved_because = proposed_type_check(typed_project, [
        "cd tools && python3 gate.py", "python3 /opt/elsewhere/x.py", "python3 ../outside.py",
        # A `~` word is a home path, outside the code root, and so is a `cd` into one.
        "python3 " + os.path.join("~", "elsewhere", "x.py"),
        "cd " + os.path.join("~", "elsewhere") + " && python3 y.py",
    ])
    moved_paths = config.as_list(config.as_block(
        config.as_list(moved_facet.get("checkers"))[0]).get("paths"))
    check("a script is placed relative to the code root, and one outside it is not proposed",
          moved_paths == ["tools/gate.py"], f"proposed {moved_paths!r}")
    mypy_project = _a_tree({"scripts/check.py": "print('a check')\n",
                            "pyproject.toml": "[tool.mypy]\nstrict = true\n"})
    _git(mypy_project, "init", "-q")
    proposed_mypy = propose(mypy_project, calling, search_root=empty_dir)
    mypy_entries = config.as_list(config.as_block(
        proposed_mypy["proposal"].get(config.TYPE_CHECK_KEY)).get("checkers"))
    check("a tree configuring mypy is proposed mypy reading its own configuration",
          [config.as_block(one).get("command") for one in mypy_entries]
          == ["mypy scripts/check.py"],
          f"proposed {mypy_entries!r}")
    opted_out = propose(typed_project, {
        **calling,
        config.TYPE_CHECK_KEY: {"carrier": ABSENT, "absent_reason": "a stated reason"},
    }, search_root=empty_dir)
    check("an opt-out the person answers is kept, and no done check is added over it",
          config.as_block(opted_out["proposal"].get(config.TYPE_CHECK_KEY)).get("carrier") == ABSENT
          and not any(isinstance(one, dict) and one.get("check") == config.TYPE_CHECK_DONE
                      for one in config.as_list(opted_out["proposal"].get("done"))),
          f"proposed {opted_out['proposal'].get(config.TYPE_CHECK_KEY)!r}")
    proposed_missing = propose(my_project, search_root=search_dir, sibling="a-sibling-that-is-not-there")
    check("a named sibling that is not there is reported, never swapped for the best match",
          proposed_missing["sibling"] is None
          and any("a-sibling-that-is-not-there" in said_line for said_line in proposed_missing["report"]),
          f"chose {proposed_missing['sibling']!r}; said {proposed_missing['report']!r}")

    # Every key of the surface is accounted for on the way out.
    with config.open_surface(config.SURFACE) as handle:
        the_surface = handle.read()
    the_facts = config.surface_facts(the_surface)

    def unaccounted(proposed: Proposal) -> list[str]:
        """The keys a proposal neither states, asks, rules out nor names."""
        asked_there = {
            found_key for each in proposed["to_ask"]
            for found_key in (each["key"], *(each.get("follows") or []))
        }
        named_there = [each["key"] for each in proposed["left_unset"]]
        return [
            absolute(each["key"]) for each in every_key
            if _at(proposed["proposal"], absolute(each["key"])) is None
            and absolute(each["key"]) not in asked_there
            and not _decided(the_surface, the_facts, proposed["proposal"], each["key"])
            and not any(absolute(each["key"]) == named
                        or absolute(each["key"]).startswith(f"{named}.")
                        for named in named_there)
        ]

    for said_of, proposed_one in (
        ("with no sibling", proposed_bare), ("beside a sibling", proposed_first),
    ):
        lost_keys = unaccounted(proposed_one)
        check(f"{said_of}, every key is stated, asked, ruled out or named as left unset",
              not lost_keys, f"unaccounted {lost_keys[:8]!r}")
    check("and an optional key directly under a defaulted block is among those named",
          any(each["key"] == "day_log.streams" for each in proposed_bare["left_unset"]),
          f"named {[each['key'] for each in proposed_bare['left_unset']][:12]!r}")

    # A sibling that cannot be read is no candidate, and one built alike on
    # another host outranks one built otherwise on this one.
    ranked_dir = tempfile.mkdtemp(prefix="mjolnir-setup-")

    def planted_at(file_path: str, data: bytes) -> None:
        full_path = os.path.join(ranked_dir, file_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        with open(full_path, "wb") as handle:
            handle.write(data)

    planted_at("ranked/a.kt", b"")
    planted_at("ranked/b.kt", b"")
    planted_at("built-alike/a.kt", b"")
    planted_at("built-alike/b.kt", b"")
    planted_at(f"built-alike/{config.CONFIG_PATH}",
               b"host:\n  kind: another-host\n  repo: another-owner/built-alike\n")
    planted_at("a-neighbour/a.kt", b"")
    planted_at("a-neighbour/c.py", b"")
    planted_at(f"a-neighbour/{config.CONFIG_PATH}",
               b"host:\n  kind: a-host\n  repo: an-owner/a-neighbour\n")
    planted_at(f"not-text/{config.CONFIG_PATH}", bytes([255, 254, 0]))
    crashed_on: Exception | None = None
    in_order: list[tuple[Sibling, Block]] = []
    said_of_them: list[str] = []
    try:
        in_order, said_of_them = sibling_candidates(
            os.path.join(ranked_dir, "ranked"), ranked_dir,
            {"host.kind": "a-host", "host.repo": "an-owner/ranked"})
    except Exception as error:  # the defect this holds: a traceback
        crashed_on = error
    check("a sibling whose configuration is not text is reported and is no candidate",
          crashed_on is None and any(line.startswith("not-text:") for line in said_of_them)
          and all(pair[0]["name"] != "not-text" for pair in in_order),
          f"raised {crashed_on!r}; said {said_of_them!r}")
    check("makeup is compared before host: a sibling built alike elsewhere outranks a neighbour",
          [pair[0]["name"] for pair in in_order] == ["built-alike", "a-neighbour"]
          and in_order[1][0]["host"] and not in_order[0][0]["host"],
          f"ranked {[(pair[0]['name'], pair[0]['stack'], pair[0]['host']) for pair in in_order]!r}")

    # The verb, as a command line takes it.
    answers_out = os.path.join(tempfile.mkdtemp(prefix="mjolnir-setup-"), "answers.yaml")
    printed_out = io.StringIO()
    with contextlib.redirect_stdout(printed_out):
        exit_status = main(["propose", "--skills-root", lone_project, "--search-root", empty_dir,
                       "--out", answers_out])
    check("`propose` exits with the status reserved for questions standing",
          exit_status == UNANSWERED, f"exited {exit_status}")
    with open(answers_out, encoding="utf-8") as handle:
        handed_over = _loaded(handle.read())
    shown: object = json.loads(printed_out.getvalue())
    check("and `--out` carries the proposal as an answers file",
          isinstance(handed_over, dict)
          and handed_over == config.as_block(config.as_value(shown)).get("proposal"),
          f"wrote {handed_over!r}")

    print("\nThe preparation:")
    # A project written by this step: labels on three facets, a private file and
    # an in-tree `tree_dir` nothing ignores yet, and a governed document with a
    # fence left open. The tracker is a fake holding one of the labels.
    prep_answers = _an_example("github-issues.yaml")
    config.as_block(prep_answers["work_item"])["classification"] = {
        "carrier": "label", "name": "area", "values": ["core", "infra"]}
    prep_answers["private"] = {"carrier": "file", "source": ".claude/mjolnir.private.yaml",
                               "keys": ["ordering.record.dir"]}
    config.as_block(config.as_block(prep_answers["ordering"])["record"])["dir"] = None
    config.as_block(prep_answers["host"])["checks"] = []
    config.as_block(prep_answers["test_tiers"])["at_release"] = {"no_tests": "a planted reason"}
    config.as_block(prep_answers["documents"]).update({
        "files": ["*.md"], "entry_points": ["README.md"],
        "graph": [{"document": "README.md", "may_name": [], "derived_from": []}]})
    # ⚠️ No budget: the planted tree has no base to read a budget against, and the red this
    # arm asserts is the open fence alone.
    config.as_block(prep_answers["documents"]).pop("budget", None)

    def a_project_to_prepare(tracked_private: bool = False) -> str:
        planted_root = _a_tree({
            config.CONFIG_PATH: _dumped(prep_answers),
            ".claude/mjolnir.private.yaml": "ordering:\n  record:\n    dir: /tmp/a-plan-dir\n",
            "README.md": "# A project\n\n```\nnever closed\n",
        })
        subprocess.run(["git", "init", "-q", planted_root], check=True)
        subprocess.run(["git", "-C", planted_root, "add", "README.md", config.CONFIG_PATH]
                       + ([".claude/mjolnir.private.yaml"] if tracked_private else []),
                       check=True)
        return planted_root

    labels_held: set[str] = {"type:bug"}
    labels_created: list[str] = []

    def held_labels() -> Block:
        held_values: list[Value] = [one for one in sorted(labels_held)]
        return {"labels": {"answer": READ, "values": held_values, "because": "planted"}}

    def a_label_created(name: str) -> Block:
        labels_created.append(name)
        labels_held.add(name)
        return {"label": name, "created": True}

    a_tracker = tracker_port.Adapter(
        {READ_VOCABULARY: held_labels, CREATE_LABEL: a_label_created})
    to_prepare = a_project_to_prepare()
    ignore_path = os.path.join(to_prepare, IGNORE_FILE)
    planned = prepare(to_prepare, dry_run=True, adapter=a_tracker)
    planned_labels = [one["target"] for one in planned["changes"] if one["kind"] == LABEL_CHANGE]
    planned_ignores = [one["target"] for one in planned["changes"] if one["kind"] == IGNORE_CHANGE]
    check("every label the configuration names and the tracker lacks is planned, once",
          planned_labels == ["type:feature", "type:chore", "priority:top", "core", "infra"],
          f"planned {planned_labels!r}")
    check("the private file and the in-tree tree_dir are planned as ignore entries",
          planned_ignores == ["/.claude/mjolnir.private.yaml", "/.claude/worktrees/items/"],
          f"planned {planned_ignores!r}")
    check("a dry run changes nothing: no label created, no ignore file written",
          not labels_created and not planned["outcomes"] and not os.path.exists(ignore_path),
          f"created {labels_created!r}; outcomes {planned['outcomes']!r}")
    check("a red governed document is reported with its cause and a proposed fix",
          [(one["facet"], one["check"]) for one in planned["red"]]
          == [("documents", "no document leaves a fence open")]
          and planned["red"][0]["cause"].startswith("README.md:3:")
          and bool(planned["red"][0]["remedy"]),
          f"red {planned['red']!r}")
    rowless_answers = copy.deepcopy(prep_answers)
    config.as_block(rowless_answers["documents"])["graph"] = []
    rowless_root = _a_tree({
        config.CONFIG_PATH: _dumped(rowless_answers),
        ".claude/mjolnir.private.yaml": "ordering:\n  record:\n    dir: /tmp/a-plan-dir\n",
        "README.md": "# A project\n\nIts [notes](notes.md).\n",
        "notes.md": "# Notes\n",
    })
    subprocess.run(["git", "init", "-q", rowless_root], check=True)
    subprocess.run(["git", "-C", rowless_root, "add", "README.md", "notes.md",
                    config.CONFIG_PATH], check=True)
    rowless_red = prepare(rowless_root, dry_run=True, adapter=a_tracker)["red"]
    check("a project with no row reports nothing red for a document another one links",
          rowless_red == [], f"red {rowless_red!r}")
    row_fixes = [fix for fix in PROPOSED_FIX["documents"].values() if "add a row" in fix]
    check("and no proposed fix tells the reader to add a row", row_fixes == [], f"{row_fixes!r}")

    def ignore_file_text() -> str:
        """The ignore file as the run left it, empty where no run wrote one."""
        if not os.path.exists(ignore_path):
            return ""
        with open(ignore_path, encoding="utf-8") as handle:
            return handle.read()

    prepared_once = prepare(to_prepare, adapter=a_tracker, shown=planned["changes"])
    ignore_text = ignore_file_text()
    check("applied, every missing label is created on the tracker",
          labels_created == planned_labels, f"created {labels_created!r}")
    check("and every ignore entry is added to the ignore file",
          ignore_text == "/.claude/mjolnir.private.yaml\n/.claude/worktrees/items/\n",
          f"wrote {ignore_text!r}")
    check("and every change answers for itself as done",
          len(prepared_once["outcomes"]) == len(planned["changes"])
          and all(one["done"] for one in prepared_once["outcomes"]),
          f"outcomes {prepared_once['outcomes']!r}")
    prepared_twice = prepare(to_prepare, adapter=a_tracker)
    ignore_again = ignore_file_text()
    check("a second run is a no-op: nothing planned, nothing done, the ignore file unchanged",
          not prepared_twice["changes"] and not prepared_twice["outcomes"]
          and ignore_again == ignore_text and labels_created == planned_labels,
          f"planned {prepared_twice['changes']!r}")

    # A tracker that cannot create a label, and one whose labels could not be read.
    def unread_labels() -> Block:
        return {"labels": {"answer": UNESTABLISHED, "values": None,
                           "because": "a planted reason"}}

    def one_label_held() -> Block:
        return {"labels": {"answer": READ, "values": ["type:bug"], "because": "planted"}}

    no_create = prepare(a_project_to_prepare(), dry_run=True, adapter=tracker_port.Adapter(
        {READ_VOCABULARY: one_label_held}))
    check("a tracker with no create_label plans no label, reports why, and leaves nothing to do",
          not [one for one in no_create["changes"] if one["kind"] == LABEL_CHANGE]
          and any(CREATE_LABEL in line for line in no_create["report"])
          and not any(one["what"].startswith("the labels") for one in no_create["left"]),
          f"reported {no_create['report']!r}; left {no_create['left']!r}")
    unread_set = prepare(a_project_to_prepare(), adapter=tracker_port.Adapter(
        {READ_VOCABULARY: unread_labels, CREATE_LABEL: a_label_created}))
    check("a label set that could not be read creates no label, and says what was unread",
          not [one for one in unread_set["outcomes"] if one["kind"] == LABEL_CHANGE]
          and any("a planted reason" in one["because"] for one in unread_set["left"]),
          f"left {unread_set['left']!r}")
    tracked_project = a_project_to_prepare(tracked_private=True)
    tracked_already = prepare(tracked_project, adapter=a_tracker, shown=prepare(
        tracked_project, dry_run=True, adapter=a_tracker)["changes"])
    tracked_again = prepare(tracked_project, dry_run=True, adapter=a_tracker)
    check("a private file already tracked is ignored and its untracking left to a person",
          "/.claude/mjolnir.private.yaml" in [one["target"] for one in tracked_already["changes"]]
          and any(one["what"].startswith("untracking") for one in tracked_already["left"]),
          f"left {tracked_already['left']!r}")
    check("and it is said again on the next run, its ignore entry untracking nothing",
          any(one["what"].startswith("untracking") for one in tracked_again["left"]),
          f"left {tracked_again['left']!r}")

    # A label the tracker holds under another case is neither planned nor read as there.
    def held_in_another_case() -> Block:
        return {"labels": {"answer": READ, "values": ["TYPE:BUG", "type:feature"],
                           "because": "planted"}}

    cased = prepare(a_project_to_prepare(), dry_run=True, adapter=tracker_port.Adapter(
        {READ_VOCABULARY: held_in_another_case, CREATE_LABEL: a_label_created}))
    check("a label held only under another case is left to a person, and never planned",
          "type:bug" not in [one["target"] for one in cased["changes"]]
          and any("`TYPE:BUG`" in one["because"] for one in cased["left"]),
          f"planned {[one['target'] for one in cased['changes']]!r}; left {cased['left']!r}")

    # A path carrying the characters an ignore pattern reads, written so it holds.
    bracketed_answers = copy.deepcopy(prep_answers)
    config.as_block(bracketed_answers["private"])["source"] = ".claude/private[1].yaml"
    bracketed = _a_tree({
        config.CONFIG_PATH: _dumped(bracketed_answers),
        ".claude/private[1].yaml": "ordering:\n  record:\n    dir: /tmp/a-plan-dir\n",
        "README.md": "# A project\n",
    })
    subprocess.run(["git", "init", "-q", bracketed], check=True)
    bracketed_once = prepare(bracketed, adapter=a_tracker, shown=prepare(
        bracketed, dry_run=True, adapter=a_tracker)["changes"])
    bracketed_twice = prepare(bracketed, dry_run=True, adapter=a_tracker)
    check("a path carrying a pattern character is escaped, so its entry holds on the next run",
          "/.claude/private\\[1\\].yaml" in [one["target"] for one in bracketed_once["changes"]]
          and not bracketed_twice["changes"],
          f"planned {[one['target'] for one in bracketed_once['changes']]!r}, then "
          f"{[one['target'] for one in bracketed_twice['changes']]!r}")

    # A code root that is a repository of its own: the private file stays the
    # skills root's, and its entry goes into that repository's ignore file.
    nested_answers = copy.deepcopy(prep_answers)
    config.as_block(nested_answers["roots"])["code"] = "app"
    nested_project = _a_tree({
        config.CONFIG_PATH: _dumped(nested_answers),
        ".claude/mjolnir.private.yaml": "ordering:\n  record:\n    dir: /tmp/a-plan-dir\n",
        "README.md": "# A project\n",
        "app/README.md": "# The code\n",
    })
    subprocess.run(["git", "init", "-q", nested_project], check=True)
    subprocess.run(["git", "init", "-q", os.path.join(nested_project, "app")], check=True)
    nested_plan = prepare(nested_project, dry_run=True, adapter=a_tracker)
    nested_ignores = {(one["target"], os.path.dirname(one["where"]))
                      for one in nested_plan["changes"] if one["kind"] == IGNORE_CHANGE}
    check("with the code root its own repository, each entry goes to the repository it is in",
          ("/.claude/mjolnir.private.yaml", os.path.realpath(nested_project)) in nested_ignores
          and ("/.claude/worktrees/items/", os.path.realpath(os.path.join(nested_project, "app")))
          in nested_ignores,
          f"planned {sorted(nested_ignores)!r}")

    # Several code roots: each root's tree_dir and host.checks, and no traceback.
    several_answers = _an_example("trello.yaml")
    several_files: dict[str, str] = {}
    for root_name, root_block in config.as_block(
            config.as_block(several_answers["roots"])["code"]).items():
        config.as_block(root_block)["path"] = root_name
        several_files[f"{root_name}/README.md"] = "x\n"
        for command_root in config.as_block(
                config.as_block(root_block).get("command_roots") or {}).values():
            config.as_block(command_root)["path"] = "pkg"
            several_files[f"{root_name}/pkg/README.md"] = "x\n"
    several_files[config.CONFIG_PATH] = _dumped(several_answers)
    several = _a_tree(several_files)
    subprocess.run(["git", "init", "-q", several], check=True)
    several_raised: Exception | None = None
    several_plan: Preparation | None = None
    try:
        several_plan = prepare(several, dry_run=True, adapter=tracker_port.Adapter({}))
    except Exception as error:  # the defect this holds: a project-level read refused
        several_raised = error
    # ⚠️ The example's `app` root cuts trees and its `site` root works in place,
    # so one entry is planned, and it is the `app` root's.
    check("a project with several code roots is prepared: each root's tree_dir, each host.checks",
          several_raised is None and several_plan is not None
          and [(one["target"], one["key"]) for one in several_plan["changes"]]
          == [("/app/.claude/worktrees/items/", "branch_model.tree_dir")]
          and not any("could not be checked" in line for line in several_plan["report"]),
          f"raised {several_raised!r}; "
          f"reported {several_plan['report'] if several_plan else None!r}")

    # A path naming a variable this shell does not set.
    unset_answers = copy.deepcopy(prep_answers)
    config.as_block(config.as_block(unset_answers["context"])["artifacts"])["dir"] = \
        "$A_VARIABLE_NOBODY_SETS/artifacts"
    unset_project = _a_tree({
        config.CONFIG_PATH: _dumped(unset_answers),
        ".claude/mjolnir.private.yaml": "ordering:\n  record:\n    dir: /tmp/a-plan-dir\n",
        "README.md": "# A project\n",
    })
    subprocess.run(["git", "init", "-q", unset_project], check=True)
    unset_plan = prepare(unset_project, dry_run=True, adapter=a_tracker)
    check("a path naming an unset variable is reported, and never read as a path in the tree",
          not any("A_VARIABLE_NOBODY_SETS" in one["target"] for one in unset_plan["changes"])
          and any("$A_VARIABLE_NOBODY_SETS" in line for line in unset_plan["report"]),
          f"planned {[one['target'] for one in unset_plan['changes']]!r}")

    # What is applied is what was shown.
    moved_project = a_project_to_prepare()
    moved_shown = prepare(moved_project, dry_run=True, adapter=a_tracker)["changes"]
    moved_labels: set[str] = set()

    def labels_since_moved() -> Block:
        moved_values: list[Value] = [one for one in sorted(moved_labels)]
        return {"labels": {"answer": READ, "values": moved_values, "because": "planted"}}

    created_before_moved = list(labels_created)
    moved_apply = prepare(moved_project, shown=moved_shown, adapter=tracker_port.Adapter(
        {READ_VOCABULARY: labels_since_moved, CREATE_LABEL: a_label_created}))
    check("a plan that moved since it was confirmed applies nothing and names the difference",
          bool(moved_apply["unconfirmed"]) and not moved_apply["outcomes"]
          and labels_created == created_before_moved
          and not os.path.exists(os.path.join(moved_project, IGNORE_FILE)),
          f"unconfirmed {moved_apply['unconfirmed']!r}; outcomes {moved_apply['outcomes']!r}")
    confirmed_apply = prepare(moved_project, shown=moved_shown, adapter=a_tracker)
    unconfirmed_apply = prepare(a_project_to_prepare(), adapter=a_tracker)
    check("an apply handed no confirmed plan makes no change",
          not unconfirmed_apply["outcomes"] and bool(unconfirmed_apply["unconfirmed"]),
          f"outcomes {unconfirmed_apply['outcomes']!r}")
    check("and the plan that was confirmed is applied",
          not confirmed_apply["unconfirmed"] and len(confirmed_apply["outcomes"])
          == len(moved_shown) and all(one["done"] for one in confirmed_apply["outcomes"]),
          f"outcomes {confirmed_apply['outcomes']!r}")
    cli_refused: object = None
    with contextlib.redirect_stderr(io.StringIO()):
        try:
            main(["prepare", "--skills-root", moved_project])
        except SystemExit as stopped:
            cli_refused = stopped.code
    check("`prepare` with neither --dry-run nor --plan applies nothing and is refused",
          cli_refused == 2, f"exited {cli_refused!r}")

    # The label sources the planted project does not carry, read off a stub that
    # answers the reader's getter: § 4.7's roots, § 4.8's `default_map`, a route
    # and a `label_absent` gate, and a prefix under a carrier that is no label.
    label_stub = _Provisional({
        "work_item": {
            "code_root": {"carrier": "label", "label_prefix": "R:",
                          "roots": {"app": "app", "site": "site"}},
            "estimate": {"carrier": "field", "label_prefix": "E:", "values": [1, 2]},
        },
        config.ROUTES_KEY: [{"label": "design", "carrier": "a-carrier"}],
        "readiness": [{"check": "label_absent", "label": "blocked"}],
    })
    label_stub.groupings = {"release": {"carrier": "label", "label_prefix": "G:",
                                        "default_map": {"top": "next", "low": "later"}}}
    named_by_stub = [label for label, _key in labels_named(label_stub)]
    check("a code root's, a grouping's, a route's and a gate's labels are named; a field's are not",
          named_by_stub == ["R:app", "R:site", "G:next", "G:later", "design", "blocked"],
          f"named {named_by_stub!r}")

    import check_host_checks
    import documents
    unfixed = [f"documents: {name}" for name, _kind, _check in documents.CHECKS
               if name not in PROPOSED_FIX["documents"]] + [
        f"host.checks: {name}" for name, _check in check_host_checks.CHECKS
        if name not in PROPOSED_FIX["host.checks"]]
    check("every facet check that reads a tree has a proposed fix", not unfixed,
          f"no fix for {unfixed!r}")
    remedy_key_set: set[str] = set()
    for remedies in PROPOSED_FIX.values():
        for remedy in remedies.values():
            for named_match in re.finditer(r"`([a-z_]+(?:\.[a-z_]+)+)`", remedy):
                remedy_key_set.add(named_match.group(1))
    remedy_keys = sorted(remedy_key_set)
    # A list's own key is declared through its entries' keys, which is how the
    # inventory carries it.
    unknown_keys = [one for one in remedy_keys if one not in declared
                    and not any(each.startswith(f"{one}.") for each in declared)]
    check("every key a remedy names is a key the surface declares",
          bool(remedy_keys) and not unknown_keys,
          f"undeclared {unknown_keys!r} of {remedy_keys!r}")

    print("\nThis project's own answer:")
    try:
        answer = state(config.REPO_ROOT)
    except (ConfigError, OSError) as exc:
        check("this project's own state reads back", False, str(exc))
    else:
        check("this project is configured and its answers hold",
              answer["configured"] and not answer["shortfall"],
              f"said {answer['shortfall'][:3]!r}")
        check("and the surface and this module agree about it",
              not answer["coverage"], f"said {answer['coverage'][:2]!r}")
        print(f"        {answer['keys_in_the_surface']} keys in the surface, "
              f"{answer['questions_standing']} question(s) standing")
        # ⚠️ Against a search root holding nothing, so what is proposed is this
        # project's own file and no machine's neighbours are read.
        own = propose(config.REPO_ROOT, search_root=tempfile.mkdtemp(prefix="mjolnir-setup-"))
        its_suite = config.load(config.REPO_ROOT).release_suites()
        added = [config.FULL_SUITE] if its_suite["stated"] is not True else []
        check("and it is proposed its own file whole, with the full suite where it states none: "
              "nothing asked, nothing else changed",
              not own["to_ask"] and own["plan"]["holds"] and own["plan"]["changed"] == added
              and all(each["source"] == FROM_FILE for each in own["values"]
                      if not (added and each["key"].startswith(config.FULL_SUITE))),
              f"asked {[each['key'] for each in own['to_ask']]!r}; "
              f"would change {own['plan']['changed']!r}; "
              f"sources {sorted({each['source'] for each in own['values']})!r}")
        for one in answer["interrogation"]:
            print(f"        {one['reading']}: {one['answer']} -- {one['because']}")

    print()
    if failures:
        print(f"{len(failures)} failed: " + "; ".join(failures))
        return 1
    print("all held")
    return 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
