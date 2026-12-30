from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Callable, Iterable, Iterator, Protocol, Sequence, TYPE_CHECKING, TypedDict

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from _key_inventory import (  # noqa: E402
    GROUPING_KEY as GROUPING_KEY, ONE_GROUPING as ONE_GROUPING, _get as _get,
    _SHAPES, _groupings as _groupings, _loaded, declared_shapes,
)
from _values import (  # noqa: E402
    Block as Block, ConfigError as ConfigError, Facts as Facts, Value as Value, _at, _block_at,
    _block_under, _list_at, _load_yaml as _load_yaml, _must_block, _must_list, _must_text,
    as_block as as_block, as_blocks as as_blocks, as_list as as_list, as_text as as_text,
    as_texts as as_texts, as_value as as_value,
)
import config  # noqa: E402
from _planted_configs import (  # noqa: E402
    Mutation, _Absent, _DROP, _Dropped, _a_collection_example, _a_command_root_root,
    _a_deploy_target, _a_one_root_collection_with_command_roots,
    _a_single_form_with_command_roots, _a_suite, _a_valid_example, _a_verify_of,
    _a_workflow_the_base_states, _establishing, _example_at, _examples, _judging_one_target,
    _present, _stated, _two_suites_naming_one_verdict, _with_try_it,
)
from config import (  # noqa: E402
    ABSENT_FACET_CARRIERS, ABSENT_REASON_CLAUSE, ADDENDUM, ADMITTED, ADVANCE_DEFAULT_HOLDS,
    ADVANCE_OUTCOMES, ADVANCE_RELEASES, ADVANCE_REQUIRES, ADVANCE_UNREPORTED, AFTER_VERIFIED,
    ANY_REF, ARTIFACTS_DIR, ASK, ASSERTS_ITSELF, ASSIGNEE_CHECK, BLOCKERS_CHECK, BORDERLINE_ASKS,
    BOUND_ANSWERERS, BRANCH_RULES_PATH, BUILT_CHECK_KEY, BUILT_CHECK_POINTS_PATH, BY_ORDER,
    BY_POSITION, BY_VALUE, CARRIER_DIR, CHAT_BLOCK, CHAT_KIND_PATH, CHAT_STREAM, CLASSIFICATION_KEY,
    CLEARS_AT_KEY, CLOSE_OUT_ROLE, CODE_ROOT_RUNS_NOTHING, COMMAND_PLACEHOLDER, COMMAND_ROOTS,
    COMMAND_ROOT_KEYS, COMMAND_ROOT_REF, COMMITTED_ROLE, COMMIT_RULE_FLAG, COMMIT_THIRD,
    CONFIG_PATH, Config, DECLARED, DEFAULT_BY_KEY, DEFAULT_FROM_KEY, DEFAULT_MAP_KEY,
    DEPLOY_CODE_ROOT, DESTINATION_KIND_PATH, EXAMPLES, EXCLUDES, EXCLUDING, EXEMPT,
    EXEMPT_CLASSES_PATH, EXEMPT_DESTINATION_PATH, EXEMPT_KINDS_PATH, FACETS_ARGUMENT,
    FIELD_PRESENT_CHECK, FIGURES, FIGURE_BOUNDS, FILE_DESTINATION, FIT_CHECK_CORPUS,
    FIT_CHECK_KEY, FIT_CHECK_RUNS, FIT_CHECK_SOURCES, GROUPING_ENTRY_KEY, GROUPING_REF_CHECK,
    HARNESS_CONFIG_DIR, HARNESS_DIR, HARNESS_STORE, HOOK_SETTINGS, INERT_CITATION,
    IN_GROUPING_CHECK, ITEM_AUDIENCE, KEPT_LOCAL, LAST_POSITION, LEFT_OUT,
    LEVELS_COMPOSING_EFFORT, LEVELS_COMPOSING_MODEL, LEVELS_KEY, LEVELS_STATED, LEVEL_FIXED,
    LEVEL_PART, LIVE_DATA_GROUPED, LOCAL_AFFECTED, LOCAL_BEFORE_PUSH, LOCAL_ENVIRONMENT,
    LOCAL_NOT_COVERED, LOCAL_NO_WAY, LOCAL_WHOLE_SETTING, LOCAL_WHOLE_UNSTATED, LOOP_EXEMPT_KEY,
    MARK_CHECK, MEMORY_KEY, MEMORY_THIRD, NOT_IMPLEMENTED, NOT_IMPLEMENTED_KEYS,
    NOT_IMPLEMENTED_REASON, NOT_LOCALLY, NOT_REQUESTED, NO_CHAT, NO_DESTINATION, ONE_ROOT,
    OPEN_QUESTIONS_KEY, ORDER_BETWEEN, ORDER_SEQUENCE, OUTLIVING_DIRECTORIES, OUT_DIR_KEY,
    OUT_DIR_PATH, PEOPLE_KEY, PERFORMANCE_BLOCK, PERFORMANCE_DONE, PERFORMANCE_KEY,
    PERFORMANCE_NONE, PERFORMANCE_TARGETS, PERSON_JUDGED_TIER, PERSON_KIND, PLACEHOLDER,
    PLUGIN_IN_REPO, PLUGIN_ROOT, PORT_CLAUSE, PRACTICES_KEY, PRACTICES_LOOKUP, PRACTICES_RECORD,
    PRACTICES_SOURCES, PRIVATE_BLOCKS_PATH, PRIVATE_FILE, PRIVATE_KEY, PRIVATE_KEYS_PATH,
    PRIVATE_NONE, PRIVATE_SOURCE_PATH, PROCEDURE_CLAUSE, PRODUCT_DOCUMENTS_FILES,
    PRODUCT_DOCUMENTS_KEY, PRODUCT_DOCUMENTS_NONE, PROJECT_DIR_VARIABLE, QA_BATCH_ALONE_LABELS,
    QA_BATCH_ALONE_LINES, QA_BATCH_ASKED, QA_BATCH_BOUND_ITEMS, QA_BATCH_BOUND_LINES,
    QA_BATCH_KEY, QA_BATCH_SINCE, RADIUS_GUARDED, RADIUS_IRREVERSIBLE, RADIUS_KEY, RADIUS_LARGE,
    RADIUS_MODE, RADIUS_READ, RADIUS_SMALL, RADIUS_UNCOUNTED, REF_ABSENT_DEFAULT, REF_ABSENT_KEY,
    REF_ABSENT_REFUSE, RELEASE_ANNOUNCE, RELEASE_END_TO_END, RELEASE_WORKFLOW, REPO_ROOT,
    REQUIRED_CLAUSE, REQUIRED_WHEN_CLAUSE, RETIRED, RETIRED_CLAUSE, ROUTES_KEY, ROUTE_PLACES,
    RULES_FILES_CEILING, RULES_FILES_KEY, RULES_FILES_ON_DEMAND, RUN_CHECKS_LOCALLY,
    SAVE_STORE_DEFAULT, SESSION_ROLE, SHEET_DESTINATION, SHEET_KEYS, SHEET_PATH, SHIPPED_SKILLS,
    SKILLS_DIRECTORY, SKILL_FILE, SKILL_REFERENCES, SPEC_CORPUS_CARRIER, SPEC_CORPUS_GROUPING,
    SPEC_CORPUS_KEY, SPEC_CORPUS_REPOSITORY, STATUSES_BY_TYPE, STEP, STEP_DONE, STEP_NOT_RUN,
    STEP_OUTCOMES, STEP_UNREPORTED, STOPPED, STOP_LIMIT, STREAMS_PATH, SURFACE, THROUGH_THE_LOOP,
    TIER_OBLIGATIONS, TOOLKIT_DIRECTORY, TRY_IT_ADDRESSES, TRY_IT_KEY, TRY_IT_SERVICES,
    TRY_IT_STEPS, TRY_IT_TARGET, TYPE_CHECK_BASELINE, TYPE_CHECK_CARRIER, TYPE_CHECK_CHECKERS,
    TYPE_CHECK_DONE, TYPE_CHECK_KEY, UNRULED, VERSION_CAPTURE, WAIT_HOLDS_LEAST,
    WAIT_HOLDS_LEAST_ASKING_ROOM, WHILE_WORKING, WINDOW_DECLINED, WINDOW_THRESHOLD,
    YIELDS_EXHAUSTED, YIELDS_KEY, _absent_as, _dump_yaml, _has, _members, _mirrored_commands,
    _parse_readings, _parse_steps, _read_private_file, _resolve, _set_path, _stated_tier_names,
    _states, _untracked_source, _validate_background, _validate_choices,
    _validate_live_data_step, _validate_release, _validate_tree, _with_private_blocks,
    _workflows_anywhere, artifact_store, classification_for, command_roots, common_directory,
    configured, declined_by, defined_runs, derived_by_the_harness, facets_named, facts_for,
    history_direction, hook_root, host_local_environment, host_run_checks_locally, host_runner,
    host_selection, load, load_text, main, mirrored_runs, offered_directory, open_surface, python_commands,
    read_surface, retired_keys, role_declaration, role_text, run_record_store,
    runs_nothing_at_the_code_root, said_anew, said_once, said_while, save_store, selection_stop,
    surface_facts,
    surface_for, surface_keys, surface_parts, unscoped_reader_openings, vocabulary, why_refused,
)

# ⛔ The keys the surface is expected to mark, and the facets it is expected to
# mark absent-capable -- written out here, in the test, on purpose. This is a
# second statement of the same fact, in the one place where a second statement
# is what makes the first one hold: the reader derives both sets from the
# surface, so a test that derived its assertions from the surface too would
# assert whatever the surface happened to say and pass. That is precisely how
# the retired `REQUIRED` table's assertions behaved -- generated from the table,
# so deleting an entry deleted the enforcement and its only assertion together,
# silently green. Here, a marker dropped from the surface fails the comparison
# below, and a marker added fails it until somebody writes the key down here.
MARKED_REQUIRED = [
    "already_run.never_guard",
    "billing.carrier",
    "body_sections",
    "branch_model.exclusive_resources",
    "branch_model.kind",
    "branch_model.parallel_trees",
    "carriers",
    "checks_local",
    "commit.staging",
    "commit.trailer",
    "context.artifacts.carrier",
    "context_guard.never_bound",
    "context_guard.unbounded",
    "day_log.evidence.chat.kind",
    "deploy",
    "documents.carrier",
    "done",
    "e2e_register.carrier",
    "environment.inherits",
    "executed.carrier",
    "host.checks",
    "host.kind",
    "host.landing.delete_branch",
    "host.landing.method",
    "host.repo",
    "host.runs.kind",
    "language.repo",
    "language.work_item",
    "live_guard.session_tools",
    "loop_exempt.classes",
    "memory.carrier",
    "ordering.carrier",
    "ordering.record.carrier",
    "people.carrier",
    f"{PRIVATE_KEY}.carrier",
    "readiness",
    "release.carrier",
    "reversals",
    "roots.code",
    "session",
    SPEC_CORPUS_CARRIER,
    "spend_guard.deny",
    "statuses",
    "test_tiers.carrier",
    "tracker.kind",
    "verify.carrier",
    "work_item.due_date.carrier",
    "work_item.estimate.carrier",
    "work_item.priority.carrier",
    "work_item.template.carrier",
    "work_item.type.carrier",
]

# The blocks § 1 shows a named root carrying, stated here for the reason the list
# above is: the reader derives them from the entry the surface shows, so an
# assertion that derived them too would assert whatever the surface happened to
# say. ⛔ `path` is not among them -- it is the entry's own key rather than a
# block of the project's that the entry narrows. ⚠️ What this comparison catches
# is the surface's entry losing a block, which empties the derivation; what it
# cannot catch is the derivation replaced by a literal of these same contents,
# and what catches *that* is the arm asserting the shipped collection is refused
# once the derived set is emptied.
PER_ROOT_BLOCKS = ["branch_model", "code_root_runs_nothing", "command_roots", "host"]

# The conditional requirements, stated here for the reason the list above is:
# derived assertions would assert whatever the surface happened to say. Each entry
# is (the key, the key its requiredness turns on, the value that turns it on).
#
# ⚠️ These name tracker kinds, where the fixtures below deliberately do not. The
# two are different things: which example a plant is broken against must not
# depend on a kind this code picked, while *what the surface marks* cannot be
# stated without the values it marks it under -- the surface names every kind, and
# an inventory that would not would be an inventory of nothing.
# A key the surface declares **relatively**, with the value to condition on — the
# case the suffix-tolerant comparison in `surface_facts` exists for, stated here so
# the assertion does not derive its own fixture from the surface. The surface shows
# this key in a fence opening at `type_branch_prefix:`, so the walk yields two
# segments where § 1 tells a marker to write three.
RELATIVELY_DECLARED = ("work_item.type_branch_prefix.bug", "bugfix")

MARKED_REQUIRED_WHEN = [
    # § 46's two, each naming what the non-default arm of its key reads.
    ("contract.grouping", "contract.scope", "grouping"),
    ("goal.metric", "goal.source", "metric"),
    (RADIUS_GUARDED, RADIUS_MODE, RADIUS_READ),
    (RADIUS_IRREVERSIBLE, RADIUS_MODE, RADIUS_READ),
    # § 58's one: landings are counted from a start only where a batch is asked about.
    ("qa_batch.since", "qa_batch.asked", "on_close"),
    # § 37's two, each meaningless where the project bills nobody. ⚠️ `rates` is
    # also `# private`, which is the pairing `day_log.evidence.chat.path` below
    # already demonstrates: the condition fires, and what satisfies it is § 28's
    # list rather than a value in the tracked file.
    ("billing.projects", "billing.carrier", "period"),
    ("billing.rates", "billing.carrier", "period"),
    # § 38's five, each meaningless where the project governs no document. ⚠️ Two
    # of them are marked while `[]` is a legitimate value: the marker answers
    # *must this key be written* and the empty list is the project's statement
    # that it forbids and quotes nothing, which is the division § 1 draws between
    # a marker's question and a shape rule's.
    ("documents.entry_points", "documents.carrier", "list"),
    ("documents.files", "documents.carrier", "list"),
    ("documents.forbidden", "documents.carrier", "list"),
    ("documents.graph", "documents.carrier", "list"),
    ("documents.quoted", "documents.carrier", "list"),
    # § 10's one, meaningless under the mode that creates no tree: with nothing
    # ever pruned there is no removal for an ignored path to be lost to. ⚠️ Its
    # sibling `tree_dir` is **not** here, carrying the same condition in prose
    # and a rule of its own -- that refusal names what the role was left unable
    # to do, which a marker's message cannot say.
    ("branch_model.regenerable", "branch_model.kind", "worktree"),
    # § 4.4's one: the heading § 3's `append` writes its dated section under,
    # meaningless where a confirmed duplicate is rewritten instead.
    ("work_item.template.sections.addendum", "tracker.duplicate", "append"),
    # § 9's one: the archive's address, needed by the kind that reads an archive
    # and meaningless under the kind that says there is no chat evidence at all.
    ("day_log.evidence.chat.path", CHAT_KIND_PATH, "telegram_export"),
    # § 15's five, each meaningless where the facet is absent and each needed by
    # one of the two comparisons: the first three by the register-against-suite
    # one, the last two by the change-against-both one.
    ("e2e_register.exemptions", "e2e_register.carrier", "file"),
    ("e2e_register.heading", "e2e_register.carrier", "file"),
    ("e2e_register.judged", "e2e_register.carrier", "file"),
    ("e2e_register.register", "e2e_register.carrier", "file"),
    ("e2e_register.suite", "e2e_register.carrier", "file"),
    # § 16's two, each the command one half of the arithmetic is read from and each
    # meaningless where the facet is absent. ⛔ `min` is **not** here: a floor left
    # unset is the weaker configuration the section states, where the counts are
    # reported and nothing is judged, so marking it required would refuse that.
    ("executed.declares", "executed.carrier", "command"),
    ("executed.reports", "executed.carrier", "command"),
    # § 25's four, each meaningless under a carrier that cannot read it -- and
    # each *refused* there rather than merely unmarked, which is a rule of the
    # reader beside the marker rather than a second spelling of it. ⚠️
    # `write_from` is two entries for one key, which is what the marker's own
    # keying is for: it is needed under either carrier that writes and read by
    # nothing under the one that does not.
    ("memory.index", "memory.carrier", "path"),
    ("memory.store", "memory.carrier", "path"),
    ("memory.write_from", "memory.carrier", "derived"),
    ("memory.write_from", "memory.carrier", "path"),
    # § 40's three. ⚠️ `dir` is two entries for one key, which is what the
    # marker's own keying is for: the baseline needs a place to stand under
    # either carrier that keeps a record, which is `memory.write_from`'s shape
    # above. ⚠️ And it is also `# private`, the pairing
    # `day_log.evidence.chat.path` already demonstrates: the condition fires, and
    # what satisfies it is § 28's list rather than a value in the tracked file.
    ("ordering.record.dir", "ordering.record.carrier", "document"),
    ("ordering.record.dir", "ordering.record.carrier", "grouping"),
    ("ordering.record.document", "ordering.record.carrier", "document"),
    ("ordering.record.grouping", "ordering.record.carrier", "grouping"),
    ("ordering.record.sequence", "ordering.record.order", "stated"),
    # § 27's two, each meaningless where the project keeps no map: the pointer
    # the lookup opens, and where on an item a person is read from. ⚠️ That
    # axis's own discriminators -- `field` and `label_prefix` -- are **not**
    # here, and are rules of the reader instead, for § 4.6's reason on the same
    # pair of keys: the marker's arms oblige an example to meet each condition,
    # and the two readings those keys belong to are the ones no example ships
    # under (§ 27).
    ("people.key", "people.carrier", "file"),
    ("people.source", "people.carrier", "file"),
    # § 34's three, each meaningless where no file carries a version and each
    # read by the role under the carrier that does: the ordered list, and the two
    # switches that decide what the role *does* rather than what it reads. ⚠️
    # `absent_reason` is not here, carrying the opposite condition, which the
    # absent-capable marker on the carrier already states.
    ("release.changelog_ci_owned", "release.carrier", "list"),
    ("release.files", "release.carrier", "list"),
    ("release.publishes_packages", "release.carrier", "list"),
    # § 28's two, and they are halves of one statement rather than two keys that
    # happen to share a condition: a pointer with no list is an overlay free to
    # supply anything, and a list with no pointer is a set of keys nothing
    # answers. ⚠️ The reader refuses each of those arms on its own as well, since
    # a key written empty satisfies a presence test.
    (PRIVATE_KEYS_PATH, f"{PRIVATE_KEY}.carrier", PRIVATE_FILE),
    (PRIVATE_SOURCE_PATH, f"{PRIVATE_KEY}.carrier", PRIVATE_FILE),
    # § 39's two glob lists, each meaningless where the project keeps no corpus
    # in this repository. ⚠️ `grouping` is **not** here, and the reason is § 1's
    # own: what its requiredness turns on is how many groupings a project
    # carries, which no condition on a key's value can reach — so it is a rule
    # of the reader beside the markers rather than a second spelling of one.
    # ⛔ `files` is marked while `load_bearing` carries a legitimate `[]`, which
    # is § 38's division between a marker's question and a shape rule's: both
    # must be written, and only one of them may be written empty.
    (f"{SPEC_CORPUS_KEY}.files", SPEC_CORPUS_CARRIER, SPEC_CORPUS_REPOSITORY),
    (f"{SPEC_CORPUS_KEY}.load_bearing", SPEC_CORPUS_CARRIER, SPEC_CORPUS_REPOSITORY),
    # § 31's one: the list of suites, needed by the carrier that states one and
    # meaningless where the project says no suite of its own can fail to run.
    # ⛔ `absent_reason` is **not** here, the absent-capable class below carrying
    # it for every facet that has one; and no per-entry key is here either,
    # because a member of a list sits at no path a marker can reach -- which is
    # § 17's note on `command`, and the reason § 31's entry rules are the
    # reader's own below rather than a second spelling of a marker.
    ("test_tiers.tiers", "test_tiers.carrier", "list"),
    ("tracker.board", "tracker.kind", "trello"),
    ("tracker.project.number", "tracker.kind", "github-projects"),
    ("tracker.project.owner", "tracker.kind", "github-projects"),
    ("tracker.project_key", "tracker.kind", "jira"),
    # ⚠️ Two entries for one kind, which is the first block where that happens:
    # § 3 states that an address and the project within it are different halves
    # and that neither is derivable from the other, so a configuration carrying
    # one of them is as unaddressable as one carrying neither.
    ("tracker.site", "tracker.kind", "jira"),
    # § 41's four, each meaningless where nothing is judged on a target: the
    # per-target command a commit is read with, the two halves of the comparison's
    # baseline, and the widths a handover may name. ⚠️ `breakpoints` is marked
    # while `[]` is a legitimate value, which is § 38's pairing on the same
    # question -- the marker answers *must this key be written* and the empty list
    # is the project's statement that no width may be named.
    ("verify.baseline.harness", "verify.carrier", "list"),
    ("verify.baseline.ref", "verify.carrier", "list"),
    ("verify.breakpoints", "verify.carrier", "list"),
    ("verify.identity", "verify.carrier", "list"),
]

# The keys the surface marks procedure, stated here for the reason the lists
# above are: an assertion derived from the surface would assert whatever the
# surface happened to say. ⛔ This one carries the whole weight of the class,
# since the reader keeps no list of its own to compare against -- drop the clause
# from the surface and this is what reddens.
MARKED_PROCEDURE = [
    # § Whether a project can adopt's. ⛔ The marked key whose subject is the three
    # acts of adoption rather than anything a project's loop does: a project
    # writing this would be configuring how its own adoption is measured, which is
    # a project turning off the facts it answers worst -- the same shape as `setup`
    # below and the same reason, one act over.
    "adoption",
    "audit_trail",
    # § 27's. ⛔ The one marked key whose rule is about how a *value* is reached
    # rather than about a rail being switched off: a project writing this would
    # be configuring a role to be resolved by asking who is running, which is
    # the resolution § 27 forbids and the only one available to a gate with no
    # map to look in.
    "current_user",
    "fail_open",
    # § 31's. ⛔ The one marked key that reads like a *value*, a need beside the
    # others: a host may supply a tier's dependency or the run may stand its own
    # up, so the same tier is host-runnable in one project and conditional in
    # another. A project writing it would be configuring the binary
    # `stood_up_by` replaced.
    "host_runnable",
    "install",
    # § 30's two, and ⛔ the one marked class where the *rule* is wider than the
    # markers: these are the two spellings a project would reach for to key the
    # exemption on the diff, and a third nobody thought of would get past them.
    # What holds the rule is that nothing on that route is handed a count at all
    # -- `exempt_for` takes the changed paths and a kind -- so these refuse the
    # habit and the signature refuses the axis.
    "lines_changed",
    "max_lines",
    "readings",
    # § What a project already holds's. ⛔ The marked key whose rule is about what
    # an adopting project already had before this surface reached it: a pointer
    # at its own store of rulings, which is the shape a reader meeting that
    # section reaches for first and the one § 27 makes look admissible. What
    # refuses it is that a pointer carries values a role reads, and a ruling is
    # not a value -- so a project writing this would be configuring the
    # procedure to be read out of a file nobody shares.
    "rulings",
    # § What a project is asked's. ⛔ The marked key whose rule is about the step
    # that writes a configuration rather than about one a configuration carries:
    # a project writing this would be configuring its own interrogation, which is
    # a project turning off the questions it is worst at answering -- and the one
    # asking would have no way to tell which were skipped.
    "setup",
    # § 36's. ⛔ The one marked key with no subject at all: nothing but the
    # loop's roles is carried here, so a project writing this would be
    # configuring a skill that does not exist -- and the two shapes it would be
    # written in are each refused by the rule rather than by the key. A utility
    # with no per-project fact in it has nothing to state; one with a host, a
    # port or a target in it holds the class the boundary routes through the
    # project's own script. ⚠️ So this refuses the habit of reaching for a key,
    # which is the one thing a reader meeting § 36 is most likely to try.
    "shipped_skill",
    "waive_review",
]

# The ports the surface declares, as `(the kind's path, the directory its
# implementations live in)` -- stated here for the reason the sets above are, and
# carrying the same whole weight `MARKED_PROCEDURE` does: this reader keeps no
# list of ports of its own, so dropping the clause from the surface is what this
# reddens on. ⛔ The **section** each is read under is deliberately not here: it is
# a heading, so stating it would make renumbering a section a change to this file
# -- which is the one thing the marker was chosen over a section number to avoid.
MARKED_PORTS = [
    ("day_log.destination.kind", "destinations"),
    ("host.runs.kind", "runs"),
    ("tracker.kind", "adapters"),
]

# The entry the plants below are written against, ⛔ selected by its path and
# never by its position. Indexing this list made the destination-specific
# assertions -- the two kind words, which are § 26's and no other port's -- say
# whatever the first-listed port happened to be, so a third port prepended here
# would have sent them at somebody else's enum and reddened for a reason with
# nothing to do with the change that added it.
PLANTED_PORT = next(
    (entry for entry in MARKED_PORTS if entry[0] == DESTINATION_KIND_PATH),
    MARKED_PORTS[0],
)

# The list keys whose membership a rule in this reader reads off the surface, and
# the members each shows. Stated here for the reason the sets above are, and
# ⛔ scoped to the paths a rule reads: the surface shows other lists to
# illustrate a project's own values, and holding those would be an inventory of
# the fence instead of one of what is enforced.
SHOWN_LISTS = {
    # § 30's closed set of change kinds, read by the rule that refuses a class
    # naming anything outside it. ⚠️ The sibling `paths` list the same fence shows
    # is deliberately absent: those are a project's own globs illustrated, not a
    # vocabulary, and holding them would be an inventory of the fence.
    EXEMPT_KINDS_PATH: [
        "documentation",
        "comment",
        "ignore_file",
        "factual_correction",
        "tooling",
    ],
    "session.parts": ["tracker", "memory", "commit"],
    # § 42's points, read by the rule refusing a point no role's file carries.
    BUILT_CHECK_POINTS_PATH: ["file", "start", "implement"],
    STREAMS_PATH: ["sessions", "commits", CHAT_STREAM, "meetings", "host_activity"],
}

# The keys the surface marks `# private`, stated here for the reason the sets
# above are -- and carrying the whole weight of the class, since this reader
# keeps no list of eligible paths of its own: drop a mark from the surface and
# this is what reddens, where the only other symptom would be a project's own
# list quietly becoming unwritable. ⚠️ Which keys the class does not reach, and
# why, is § 28's; what this list is for is that the surface and this suite agree
# about the set.
# The blocks the surface marks `# private_block`: the day log's facet, the carrier
# mapping its role and its artifact's language -- the three places that tooling is
# stated. Held against the surface by the comparison that holds `MARKED_PRIVATE`.
MARKED_PRIVATE_BLOCKS = ["day_log", "carriers.day_log", "language.artifacts.day_log"]

# The keys the surface marks `# unread`: § 46's, each acted on at its default and
# at no other value. ⛔ Held against the surface by the comparison that holds the
# lists above, so a role that starts reading a key and removes the mark is a
# change to this list too -- and a mark dropped without a reader is one that
# reddens here rather than leaving a stated value silently doing nothing.
MARKED_UNREAD = [
    "goal.on_spent",
]

# The keys the surface marks `# suggested`: optional, offered with a value, and asked of a project
# because its absence leaves something unread that nobody would notice. Held by the same comparison.
MARKED_SUGGESTED = [WINDOW_THRESHOLD, RADIUS_MODE]

MARKED_PRIVATE = [
    "day_log.attribute_to",
    # § 26's, and the one marked key that is a **store's address**. ⚠️ It is why
    # the argument beside `billing.rates` below is stated the way it is rather
    # than as *no key of that port is marked*: the destination port marks the
    # identifier of the store and nothing else, so hours, a rate and a client's
    # identity still reach no key of it.
    SHEET_PATH,
    "day_log.evidence.calendars",
    f"{CHAT_BLOCK}.exclude",
    f"{CHAT_BLOCK}.mixed",
    f"{CHAT_BLOCK}.path",
    f"{CHAT_BLOCK}.patterns",
    # ⛔ **Out of order deliberately, and the position is load-bearing.** The
    # layer's own suite below plants a *string* into `MARKED_PRIVATE[0]` and
    # `[1]`, so the first two entries have to be keys a string is a legitimate
    # value for. § 37 states this one as a **mapping** from a client to a rate,
    # and the reader refuses a string there -- which would have turned every
    # plant in that suite red while reporting a rate's shape.
    #
    # § 37's, and the one marked key that is money. ⚠️ Its eligibility is argued
    # from this list's own bound: § 26 rules that hours, rates and a client's
    # identity reach no destination key, which holds with that port's one mark in
    # place because the mark is on a *store's identifier* -- so a rate becoming
    # statable at all is still this entry and nothing else.
    "billing.rates",
    # § 40's, and the mark § 28 predicted rather than one argued from scratch:
    # that section states that a store whose address a project may not name is a
    # mark the surface has to add, and an ordering document outlives the work and
    # sits in no tree -- so its directory is a path on whoever's machine keeps it.
    "ordering.record.dir",
]

MARKED_ABSENT_CAPABLE = [
    "billing",
    "context.artifacts",
    "documents",
    "e2e_register",
    "executed",
    "memory",
    "ordering",
    "ordering.record",
    "people",
    PRIVATE_KEY,
    "release",
    SPEC_CORPUS_KEY,
    "test_tiers",
    TYPE_CHECK_KEY,
    "verify",
    CLASSIFICATION_KEY,
    "work_item.code_root",
    "work_item.due_date",
    "work_item.estimate",
    "work_item.grouping",
    "work_item.priority",
    "work_item.template",
    "work_item.type",
]


def _surface_without(marker: re.Pattern[str]) -> str:
    """The surface with one marker stripped from every line that carries it.

    Used to plant the absence of a marker class. Stripping the clause rather
    than editing a copy by hand keeps the plant honest: what is removed is
    exactly what the reader looks for, so a reader that stopped looking would
    pass the plant.
    """
    with open_surface(SURFACE) as handle:
        out = []
        for line in handle.read().splitlines():
            body, hash_, comment = line.partition("#")
            if hash_:
                kept = [c.strip() for c in comment.split(";") if not marker.match(c.strip())]
                line = f"{body}# {'; '.join(kept)}" if kept else body.rstrip()
            out.append(line)
    return "\n".join(out)


def _surface_without_procedure() -> str:
    """The surface with every `# procedure:` clause removed.

    The plant that tells a reader of the surface from a reader of itself, for a
    class where that is the whole mechanism: nothing in this module lists the
    procedure-only keys, so stripping the clauses must make the refusal
    disappear. A reader that had quietly grown a list of its own would go on
    refusing with the surface silent.
    """
    with open_surface(SURFACE) as handle:
        return "\n".join(
            line
            for line in handle.read().splitlines()
            if not PROCEDURE_CLAUSE.match(line.strip())
        )


def _surface_without_retirements() -> str:
    """The surface with every `# retired:` clause removed.

    The counterpart of `_surface_without` for a marker written as a line of its
    own rather than as a clause of a key's trailing comment, and planted for the
    same reason: `retired_keys` replaced by a constant passes every assertion
    that only compares it against this reader's own list, which is the shape
    `MARKED_REQUIRED`'s comment names one marker class over.
    """
    with open_surface(SURFACE) as handle:
        return "\n".join(
            line
            for line in handle.read().splitlines()
            if not RETIRED_CLAUSE.match(line.strip())
        )


def _text_at(value: Value, *path: str | int) -> str:
    """The string `_at` reads down `path`."""
    return _must_text(_at(value, *path))


def _texts_at(value: Value, *path: str | int) -> list[str]:
    """The list of strings `_at` reads down `path`; any other member is a TypeError."""
    return [_must_text(member) for member in _list_at(value, *path)]


def _list_under(node: Block, key: str) -> list[Value]:
    """The list at `key` in `node`, created where absent; any other value is a TypeError."""
    return _must_list(node.setdefault(key, []))


def self_test() -> int:
    failures = 0

    def check(label: str, condition: bool, detail: str = "") -> None:
        nonlocal failures
        if condition:
            print(f"  ok    {label}")
        else:
            failures += 1
            print(f"  FAIL  {label}{': ' + detail if detail else ''}")

    # A read the fixture's own shape guarantees: any other shape is a TypeError, never a default.
    def must_texts(value: Value) -> list[str]:
        return [_must_text(item) for item in _must_list(value)]

    def must_blocks(value: Value) -> list[Block]:
        return [_must_block(item) for item in _must_list(value)]

    def got_block(data: Value, path: str) -> Block:
        return _must_block(_get(data, path))

    def got_list(data: Value, path: str) -> list[Value]:
        return _must_list(_get(data, path))

    def replace_all(items: list[Value], kept: Iterable[Value]) -> list[Value]:
        items[:] = kept
        return items

    def must_number(value: Value) -> float:
        if isinstance(value, (int, float)):
            return value
        raise TypeError(f"expected a number, got {type(value).__name__}")


    paths = _examples()
    check("the examples directory holds configurations", bool(paths))

    for method in ("squash", "rebase"):
        history_said = history_direction(method)
        onto = str(history_said["onto_a_held_branch"])
        check(f"under `{method}` the reader says no merge commit reaches a held branch",
              history_said["host_merge_commit_admitted"] is False
              and "no merge commit by any route" in onto, repr(history_said))
    history_said = history_direction("merge_commit")
    check("under `merge_commit` the reader says the host's own merge commit is admitted, "
          "and nothing beside it",
          history_said["host_merge_commit_admitted"] is True
          and "no other merge commit" in str(history_said["onto_a_held_branch"]),
          repr(history_said))
    with open_surface(SURFACE) as handle:
        shipped_surface = handle.read()
    landing_facts = surface_facts(shipped_surface)
    grown_surface = shipped_surface + (
        "\n```yaml\na_planted_key: [one, two]   # default\n```\n")
    grown_facts = surface_facts(grown_surface)
    check("a surface whose text changed is read again, and the one before it as before",
          grown_facts["defaults"].get("a_planted_key") == ["one", "two"]
          and "a_planted_key" not in surface_facts(shipped_surface)["defaults"]
          and surface_facts(shipped_surface) == landing_facts,
          repr(grown_facts["defaults"].get("a_planted_key")))
    whole_facts = copy.deepcopy(grown_facts)
    _must_list(grown_facts["defaults"]["a_planted_key"]).append("three")
    for grown_lists in (grown_facts["enums"], grown_facts["lists"]):
        for members in grown_lists.values():
            members.append("a planted member")
        grown_lists["a_planted_key"] = []
    grown_facts["declared"].clear()
    grown_facts["per_root"].append("a_planted_key")
    grown_facts["ports"].clear()
    read_again = surface_facts(grown_surface)
    check("and what one caller does to the facts it was given reaches no other caller",
          grown_facts != whole_facts and read_again == whole_facts,
          repr([part for part, held in read_again.items() if held != whole_facts.get(part)]))
    parsed_example = _must_block(_example_at(paths[0]))
    whole_example = copy.deepcopy(parsed_example)
    for nested in parsed_example.values():
        if isinstance(nested, (dict, list)):
            nested.clear()
    check("and an example one case changed, at any depth, is whole for the next",
          parsed_example != whole_example and _example_at(paths[0]) == whole_example)
    for method in ("rebase", "merge_commit"):
        landing_example = _example_meeting("host.landing.method", method)
        check(f"an example states `host.landing.method: {method}`", landing_example is not None)
        if landing_example is not None:
            history_printed = _resolve(copy.deepcopy(landing_example), EXAMPLES,
                                       landing_facts, False).to_dict()
            check(f"and the reader prints `history` for it as `{method}` states it",
                  history_printed.get("history") == history_direction(method),
                  repr(history_printed.get("history")))
    check("and every method says an item branch takes its base by a merge, never a force push",
          all("never a rebase" in str(history_direction(m)["into_an_item_branch"])
              for m in ("squash", "rebase", "merge_commit")))

    import tempfile  # noqa: PLC0415 -- one of the arms that needs a directory

    # --- § 11's store, as a run's records resolve it (issue 485) ---------------
    class _View:
        def __init__(self, code_root: str) -> None:
            self.code_root = code_root

    class _Stating:
        def __init__(self, stated: Value, skills_root: str, roots: list[str]) -> None:
            self._stated = stated
            self.skills_root = skills_root
            self.code_root = roots[0]
            self.views = {f"r{at}": _View(root) for at, root in enumerate(roots)}

        def get(self, path: str, default: Value = None) -> Value:
            return self._stated if path == ARTIFACTS_DIR else default

    with tempfile.TemporaryDirectory() as scratch:
        home = os.path.join(scratch, "home")
        repo = os.path.join(scratch, "repo")
        other = os.path.join(scratch, "other-repo")
        for made in (home, repo, other):
            os.makedirs(made)
        os.symlink(repo, os.path.join(scratch, "into-repo"))

        def store_for(stated: Value, skills_root: str = repo,
                     roots: tuple[str, ...] = (repo,)) -> str | ConfigError:
            try:
                return run_record_store(_Stating(stated, skills_root, list(roots)))
            except ConfigError as refused:
                return refused

        held_env = {name: os.environ.get(name) for name in ("HOME", "MJOLNIR_485_UNSET")}
        os.environ["HOME"] = home
        os.environ.pop("MJOLNIR_485_UNSET", None)
        try:
            check("an absent store resolves to the system temporary directory",
                  store_for(None) == tempfile.gettempdir() and store_for("  ")
                  == tempfile.gettempdir())
            # ⛔ The defect itself: a `~` left literal became a directory named `~` inside the
            # code root.
            got = store_for(os.path.join("~", "a-store", "artifacts"))
            check("a `~` store is expanded into the home directory, never left literal",
                  got == os.path.join(home, "a-store", "artifacts"), repr(got))
            os.environ["MJOLNIR_485_HOME"] = home
            got = store_for("$MJOLNIR_485_HOME/a-store")
            check("a set variable is expanded", got == os.path.join(home, "a-store"), repr(got))
            os.environ.pop("MJOLNIR_485_HOME")
            got = store_for("$MJOLNIR_485_UNSET/a-store")
            check("an unset variable is refused, naming it",
                  isinstance(got, ConfigError) and "MJOLNIR_485_UNSET" in str(got), repr(got))
            # ⛔ § 11's legal committed in-tree store: run records never land in the tree, and
            # the project is not refused a deploy for the shape its plans are kept in.
            got = store_for(os.path.join(".claude", "artifacts"))
            check("a relative store inside the code root sends the records to the temporary "
                  "directory, never into the tree", got == tempfile.gettempdir(), repr(got))
            got = store_for(os.path.join(other, "a-store"), roots=(repo, other))
            check("so does a store inside any code root of several",
                  got == tempfile.gettempdir(), repr(got))
            got = store_for(os.path.join(scratch, "into-repo", "a-store"))
            check("and a store reaching a code root through a link",
                  got == tempfile.gettempdir(), repr(got))
            got = store_for("../outside", skills_root=os.path.join(scratch, "skills"))
            check("a relative store outside every code root resolves against the skills root",
                  got == os.path.join(scratch, "outside"), repr(got))
            got = store_for(12)
            check("a store that is not a string is refused", isinstance(got, ConfigError),
                  repr(got))
        finally:
            for name, value in held_env.items():
                if value is None:
                    os.environ.pop(name, None)
                else:
                    os.environ[name] = value

    # --- § 11's save store, with and without a stated directory (issue 850) ------
    import subprocess  # noqa: PLC0415 -- a scratch clone with a linked tree

    class _Saving(_Stating):
        def __init__(self, stated: Value, skills_root: str, carrier: str = "file",
                     code_root: str | None = None) -> None:
            super().__init__(stated, skills_root, [code_root or skills_root])
            self._carrier = carrier

        def get(self, path: str, default: Value = None) -> Value:
            if path == "context.artifacts.carrier":
                return self._carrier
            return super().get(path, default)

    with tempfile.TemporaryDirectory() as scratch:
        clone_root = os.path.join(scratch, "clone")
        linked = os.path.join(scratch, "linked")
        loose_dir = os.path.join(scratch, "loose_dir")
        os.makedirs(clone_root)
        os.makedirs(loose_dir)
        for git_call in (
            ["init", "-q"],
            ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty",
             "-m", "root"],
            ["worktree", "add", "-q", linked],
        ):
            subprocess.run(["git", "-C", clone_root, *git_call], capture_output=True, check=True)
        common = os.path.join(os.path.realpath(clone_root), ".git")
        from_main = save_store(_Saving(None, clone_root))
        from_linked = save_store(_Saving(None, linked))
        check("an absent store resolves under the clone's common git directory",
              from_main == os.path.join(common, SAVE_STORE_DEFAULT), repr(from_main))
        check("and every tree of the clone resolves the same store", from_linked == from_main,
              f"{from_linked!r} beside {from_main!r}")
        check("a blank store reads as absent",
              save_store(_Saving("  ", linked)) == from_main)
        stated = os.path.join(scratch, "stated-store")
        check("a bound that has run out answers None, and no bound answers the directory",
              common_directory(clone_root, 0) is None and common_directory(clone_root) == common)
        check("a stated store keeps governing", save_store(_Saving(stated, linked)) == stated)
        check("no store is carried where the carrier is not `file`",
              save_store(_Saving(None, clone_root, carrier="none")) is None)
        try:
            outside: str | ConfigError | None = save_store(_Saving(None, loose_dir))
        except ConfigError as no_repository:
            outside = no_repository
        check("a skills root in no repository falls back to the code root's clone",
              save_store(_Saving(None, loose_dir, code_root=linked)) == from_main)
        check("an absent store outside every repository is refused, naming the key",
              isinstance(outside, ConfigError) and ARTIFACTS_DIR in str(outside), repr(outside))
        check("a run's records with no stated store still go to the system temporary directory",
              run_record_store(_Saving(None, clone_root)) == tempfile.gettempdir())

    # --- § 40's directories that outlive a checkout ---------------------------
    standing = os.environ.pop(HARNESS_CONFIG_DIR, None)
    try:
        for stated, is_derived in (
            ("/h/an-account/.claude/projects/-h-an-account-a-checkout", True),
            ("/u/another/.claude/projects/-u-another-x/memory", True),
            (os.path.join("~", HARNESS_DIR, HARNESS_STORE, "-a-checkout", ""), True),
            ("/a/./.claude/x/../projects/C--a-checkout", True),
            ("/h/an-account/.claude/projects", False),
            ("/a-checkout/.claude/projects/a-name", False),
            ("/h/an-account/.claude/plans/-a", False),
            (offered_directory("memory.store", "an-owner/a-name"), False),
        ):
            check(f"{stated!r} {'is' if is_derived else 'is not'} a harness-derived directory",
                  derived_by_the_harness(stated) is is_derived)
        with tempfile.TemporaryDirectory() as under:
            inside = os.path.join(under, "moved", HARNESS_STORE, "any-name")
            os.makedirs(inside)
            link = os.path.join(under, "a-link")
            os.symlink(inside, link)
            check("a relocated harness root is not recognised where nothing states it",
                  not derived_by_the_harness(inside))
            os.environ[HARNESS_CONFIG_DIR] = os.path.join(under, "moved")
            check("and is where the environment does, through a link as well",
                  derived_by_the_harness(inside) and derived_by_the_harness(link))
            check("a sibling whose name opens the same way is not inside it",
                  not derived_by_the_harness(
                      os.path.join(under, "moved", HARNESS_STORE + "-other", "x")))
            del os.environ[HARNESS_CONFIG_DIR]
    finally:
        os.environ.pop(HARNESS_CONFIG_DIR, None)
        if standing is not None:
            os.environ[HARNESS_CONFIG_DIR] = standing
    a_stale = "/h/an-account/.claude/projects/-h-an-account-a-checkout"
    for key, carrier, words in OUTLIVING_DIRECTORIES:
        for word in words:
            found = _example_meeting(carrier, word)
            check(f"an example states `{carrier}: {word}`", found is not None)
            if found is None:
                continue
            for value, is_reported in ((a_stale, True), ("/srv/a-place", False)):
                with open_surface(SURFACE) as handle:
                    facts = surface_facts(handle.read())
                held_config = _resolve(copy.deepcopy(found), EXAMPLES, facts, False)
                # Listed against a layer that is not there, then not listed at all.
                held_config.data["private"] = {"carrier": "file", "source": "no-such-layer.yaml",
                                        "keys": [key]}
                held_config._private_listed, held_config._private_read = [key], None
                check(f"`{key}` under `{word}` whose private layer is absent is reported unread",
                      "could not be read" in held_config.harness_derived_directories().get(key, ""))
                held_config.data["private"] = {"carrier": "none", "absent_reason": "a fixture"}
                held_config._private_listed = []
                node = held_config.data
                *parents, leaf = key.split(".")
                for part in parents:
                    node = _must_block(node.setdefault(part, {}))
                node[leaf] = value
                said = held_config.harness_derived_directories().get(key)
                check(
                    f"`{key}` under `{word}` {'is' if is_reported else 'is not'} reported",
                    (said is not None and bool(said) and key in said and "goes stale" in said
                     and offered_directory(key, None) in said and a_stale not in said)
                    if is_reported else said is None,
                    f"said {said!r}",
                )
                check(f"and the reader's report {'carries' if is_reported else 'omits'} it",
                      any("per-project store" in one and key in one
                          for one in must_texts(held_config.to_dict()["unavailable"]))
                      is is_reported)

    # ⛔ What a guard's answer carries about a configuration that did not
    # resolve (§ 19), asserted here rather than left to the four callers.
    with tempfile.TemporaryDirectory() as directory:
        stated = os.path.join(directory, CONFIG_PATH)
        os.makedirs(os.path.dirname(stated))
        with open(paths[0], encoding="utf-8") as handle:
            shipped = handle.read()

        # ⛔ The shape the facet was measured on: a whole configuration missing
        # one newly required key. The assertion is the key's own name, because
        # naming it is the entire difference between an answer and a notice --
        # and the required-key wording carries the words `required` and `§` with
        # the name stripped out, so matching on those asserts nothing. Measured:
        # a stop with the key cut off passed four checks written that way.
        dropped, skipping = [], False
        for line in shipped.splitlines(True):
            if line.startswith("people:"):
                skipping = True
                continue
            if skipping and (not line.strip() or line.startswith((" ", "#"))):
                continue
            skipping = False
            dropped.append(line)
        with open(stated, "w", encoding="utf-8") as handle:
            handle.write("".join(dropped))
        check("a configuration missing one required key is explained by that key's name",
              why_refused(directory).startswith("people.carrier"),
              why_refused(directory)[:160])

        # ⚠️ A second stop, holding that the answer is the reader's first
        # refusal rather than a diagnosis of the file: the fault planted here is
        # `roots`, and the answer names a required key nobody wrote.
        with open(stated, "w", encoding="utf-8") as handle:
            handle.write("roots: [this is not a mapping]\n")
        stub_answer = why_refused(directory)
        check("a stub answers with whichever stop the walk reached first, not the fault planted",
              stub_answer.startswith("already_run.never_guard") and "roots" not in stub_answer,
              stub_answer[:160])

        # ⛔ The arm from under the reader, which nothing reached before: a
        # surface that is not there raises `OSError` rather than `ConfigError`,
        # and the class name is what tells the two apart in an answer.
        def _plant(surface: str, plugin: str) -> None:
            config.SURFACE, config.PLUGIN_IN_REPO = surface, plugin

        surface_kept, kept = SURFACE, PLUGIN_IN_REPO
        try:
            _plant(os.path.join(directory, "no-such-surface.md"),
                   os.path.join("no", "such", "plugin"))
            check("a failure from under the reader is explained, named by its class",
                  why_refused(directory).startswith("FileNotFoundError:"),
                  why_refused(directory)[:120])
        finally:
            _plant(surface_kept, kept)

        # ⛔ The cut, planted at a value long enough to reach it. A refusal
        # interpolates the project's own stated value, which is the arm that
        # makes the bound reachable at all -- the authored prose of a
        # required-key stop never comes close, and measuring that arm alone is
        # how a first pass concluded no bound was needed.
        scalar = "x" * (STOP_LIMIT * 20)
        with open(stated, "w", encoding="utf-8") as handle:
            handle.write(shipped.replace("  reread: refuse", f"  reread: {scalar}"))
        cut = why_refused(directory)
        check("a stop carrying the project's own long value is cut, and says it was",
              len(cut) <= STOP_LIMIT + 6 and cut.endswith("[…]") and scalar not in cut,
              f"{len(cut)} chars")
        check("and the cut keeps the key, which is at the head of every stop",
              cut.startswith("context_guard.reread"), cut[:80])

        # ⛔ The green side asserted, and not left to the reddening arms above: a
        # function answering with a stop for every root would pass all of them,
        # and every guard would then append one in a project that resolves.
        with open(stated, "w", encoding="utf-8") as handle:
            handle.write(shipped)
        check("while a configuration that resolves is explained by nothing at all",
              why_refused(directory) == "", repr(why_refused(directory))[:160])
        # ⚠️ And a root that states no configuration is not a refusal either:
        # the question presupposes a stated configuration, so a project that
        # never adopted the toolkit answers with nothing rather than a fault.
        check("and a root that states none answers with nothing rather than a fault",
              why_refused(os.path.join(directory, "states-nothing")) == "",
              repr(why_refused(os.path.join(directory, "states-nothing")))[:160])

    # ⛔ How often that answer is sent, and that it is one answer for the four
    # arms rather than one each (§ 19 -> How often). Asserted here because the
    # sentence and the cadence are this module's; what each guard's own suite
    # asserts is that its arm sends whatever this answers and composes none of
    # it, which is the half a suite inside one guard can reach.
    with tempfile.TemporaryDirectory() as directory:
        held = os.environ.get("CLAUDE_PLUGIN_DATA")
        try:
            os.environ["CLAUDE_PLUGIN_DATA"] = os.path.join(directory, "a-plugin-store")

            # ⛔ The citation held to the surface, so a reworded heading reddens
            # here rather than shipping a message that cites a section nobody
            # can resolve. ⛔ Against the heading's **text**, which the citation
            # carries verbatim -- never against an anchor derived here: four
            # carriers already derive that, and a fifth derivation is the
            # restated-fact class this change is otherwise about. The anchor half
            # is each carrier's own `ARM_ANCHORS` check.
            cited_heading = INERT_CITATION.split("→")[-1].strip()
            with open_surface(surface_for(".")) as handle:
                surface_text = handle.read()
            check("the answer cites a heading the surface still carries",
                  f"\n### {cited_heading}\n" in surface_text,
                  f"no `### {cited_heading}` on the surface")

            check("a fact is said to a session once and not twice",
                  said_once("a-session", "a-fact") and not said_once("a-session", "a-fact"))
            check("a different fact in the same session is said",
                  said_once("a-session", "another-fact"))
            check("the same fact in another session is said",
                  said_once("another-session", "a-fact"))
            check("an event naming no session is never silenced",
                  all(said_once("", "a-fact") for _ in range(3)))
            check("and neither is one whose session is blank rather than absent",
                  all(said_once("   ", "a-fact") for _ in range(3)))

            # ⛔ A store that cannot be written to speaks rather than falling
            # silent, which is the direction every unestablished fact in this
            # facet takes. ⛔ **Both shapes, because they raise different
            # errors and only one of them is the error that means *said*:** a
            # store under a *file*, which cannot be created at all, and the
            # store's own path taken by a file, whose `FileExistsError` one arm
            # over both calls read as the claim already standing. ⚠️ The second
            # is the plant for a defect this review reproduced.
            blocked = os.path.join(directory, "not-a-directory")
            with open(blocked, "w", encoding="utf-8") as handle:
                handle.write("")
            os.environ["CLAUDE_PLUGIN_DATA"] = os.path.join(blocked, "a-store")
            check("a store that cannot be created is spoken past, never obeyed",
                  all(said_once("a-session", "a-fact") for _ in range(3)))
            taken = os.path.join(directory, "a-store-whose-path-is-a-file")
            os.makedirs(taken)
            with open(os.path.join(taken, "said"), "w", encoding="utf-8") as handle:
                handle.write("")
            os.environ["CLAUDE_PLUGIN_DATA"] = taken
            check("and a store whose own path is a file is spoken past too",
                  all(said_once("a-session", "a-fact") for _ in range(3)))
            os.environ["CLAUDE_PLUGIN_DATA"] = os.path.join(directory, "a-plugin-store")

            # § 18's cadence: what was said last about one subject, per session.
            check("an answer is said the first time and not again while it stands",
                  said_anew("a-session", "a-subject", "an-answer")
                  and not said_anew("a-session", "a-subject", "an-answer")
                  and not said_anew("a-session", "a-subject", "an-answer"))
            check("a changed answer about the same subject is said",
                  said_anew("a-session", "a-subject", "another-answer"))
            check("and the first answer coming back is said again, not remembered as said",
                  said_anew("a-session", "a-subject", "an-answer"))
            check("the same answer about another subject is said",
                  said_anew("a-session", "another-subject", "an-answer"))
            check("and the same answer in another session is said",
                  said_anew("another-session", "a-subject", "an-answer"))
            check("neither of which unsaid the first session's own",
                  not said_anew("a-session", "a-subject", "an-answer"))
            check("an event naming no session is never silenced about a subject",
                  all(said_anew("", "a-subject", "an-answer") for _ in range(3)))
            os.environ["CLAUDE_PLUGIN_DATA"] = os.path.join(blocked, "a-store")
            check("a last-said store that cannot be created is spoken past",
                  all(said_anew("a-session", "a-subject", "an-answer") for _ in range(3)))
            os.environ["CLAUDE_PLUGIN_DATA"] = taken
            with open(os.path.join(taken, "said-last"), "w", encoding="utf-8") as handle:
                handle.write("")
            check("and so is one whose own path is a file",
                  all(said_anew("a-session", "a-subject", "an-answer") for _ in range(3)))
            os.environ["CLAUDE_PLUGIN_DATA"] = os.path.join(directory, "a-plugin-store")

            # § 11's cadence for a stop: once each time a condition comes to hold.
            check("a condition is said when it comes to hold and not again while it holds",
                  said_while("a-session", "a-condition", True)
                  and not said_while("a-session", "a-condition", True))
            check("a call where it does not hold is never said",
                  not said_while("a-session", "a-condition", False))
            check("and clears it, so the condition holding again is said again",
                  said_while("a-session", "a-condition", True))
            check("the same condition in another session is said",
                  said_while("another-session", "a-condition", True))
            check("an event naming no session is never silenced where it holds",
                  all(said_while("", "a-condition", True) for _ in range(3))
                  and not said_while("", "a-condition", False))
            os.environ["CLAUDE_PLUGIN_DATA"] = os.path.join(blocked, "a-store")
            check("a store that cannot be created is spoken past where the condition holds",
                  all(said_while("a-session", "a-condition", True) for _ in range(3)))
            os.environ["CLAUDE_PLUGIN_DATA"] = taken
            with open(os.path.join(taken, "said-while"), "w", encoding="utf-8") as handle:
                handle.write("")
            check("and so is one whose own path is a file",
                  all(said_while("a-session", "a-condition", True) for _ in range(3)))
            os.environ["CLAUDE_PLUGIN_DATA"] = os.path.join(directory, "a-plugin-store")

            # ⛔ The four arms driven in one session, which is the claim no
            # suite inside one of them can make: four answers to one call were
            # the defect, and each of those suites would stay green with the
            # three beside it still speaking.
            import context as bounded  # noqa: PLC0415
            import enforce as record  # noqa: PLC0415 -- the same
            import live as reaches  # noqa: PLC0415 -- the same
            import spend as spends  # noqa: PLC0415 -- the same

            broken_root = os.path.join(directory, "states-nonsense")
            os.makedirs(os.path.join(broken_root, os.path.dirname(CONFIG_PATH)), exist_ok=True)
            with open(os.path.join(broken_root, CONFIG_PATH), "w", encoding="utf-8") as handle:
                handle.write("roots: [this is not a mapping]\n")
            one_call: Block = {
                "tool_name": "Bash",
                "cwd": broken_root,
                "session_id": "a-session-of-four-guards",
                "tool_input": {"command": "a-command-nothing-states"},
            }
            spoke = [
                name
                for name, answered in (
                    ("spend", spends.guard_answer(dict(one_call))),
                    ("live", reaches.guard_answer(dict(one_call))),
                    ("enforce", record.guard_answer(dict(one_call))),
                    ("context", bounded.guard_answer(dict(one_call))),
                    ("context result", bounded.result_answer(
                        dict(one_call, hook_event_name="PostToolUse",
                             tool_response={"type": "text", "text": "a-result"}))),
                )
                if answered.get("systemMessage")
            ]
            check("the four arms and the result arm answer one call with one message",
                  len(spoke) == 1, f"spoke: {spoke}")
            check("and the one that spoke carried the reader's own stop, whole",
                  why_refused(broken_root) in str(
                      spends.guard_answer(dict(one_call, session_id="a-fresh-session"))
                      .get("systemMessage", "")),
                  why_refused(broken_root)[:90])

            # ⛔ The same four arms from a subdirectory of that project, which is
            # where a session stands after one `cd` (§ 7 -> A hook in a project
            # that states no configuration). Resolved from `cwd` alone, every arm
            # answers nothing there, the merge guard included. Each call names a
            # session of its own, so the once-a-session claim above cannot be what
            # silences one.
            below = os.path.join(broken_root, "a-subdirectory", "deeper")
            os.makedirs(below)
            held_project = os.environ.get(PROJECT_DIR_VARIABLE)
            try:
                os.environ[PROJECT_DIR_VARIABLE] = broken_root

                def _arms(where: str, tag: str) -> list[str]:
                    call = dict(one_call, cwd=where)
                    return [
                        name
                        for name, answered in (
                            ("spend", spends.guard_answer(dict(call, session_id=f"{tag}-s"))),
                            ("live", reaches.guard_answer(dict(call, session_id=f"{tag}-l"))),
                            ("enforce", record.guard_answer(dict(call, session_id=f"{tag}-e"))),
                            ("context", bounded.guard_answer(dict(call, session_id=f"{tag}-c"))),
                        )
                        if answered.get("systemMessage")
                    ]

                spoke_below = _arms(below, "below")
                check("every arm answers a subdirectory of the project as it answers its root",
                      sorted(spoke_below) == ["context", "enforce", "live", "spend"],
                      f"spoke: {spoke_below}")
                merged = record.guard_answer(dict(
                    one_call, cwd=below, session_id="below-merge",
                    tool_input={"command": "gh pr merge 999999 --squash"}))
                check("and a merge typed there is refused, as it is at the root",
                      as_block(merged.get("hookSpecificOutput")).get("permissionDecision")

                      == "deny", repr(merged)[:160])

                # The bound: a project directory that does not contain the event's
                # directory reaches nothing, so a directory outside every project
                # the session was opened on still gets no answer.
                os.environ[PROJECT_DIR_VARIABLE] = os.path.join(directory, "elsewhere")
                check("a project directory that does not contain the event answers nothing",
                      _arms(below, "outside") == [], f"spoke: {_arms(below, 'outside-again')}")
                os.environ.pop(PROJECT_DIR_VARIABLE, None)
                check("and with no project directory stated the event's own is the only one read",
                      _arms(below, "unstated") == [], f"spoke: {_arms(below, 'unstated-again')}")
            finally:
                if held_project is None:
                    os.environ.pop(PROJECT_DIR_VARIABLE, None)
                else:
                    os.environ[PROJECT_DIR_VARIABLE] = held_project
        finally:
            if held is None:
                os.environ.pop("CLAUDE_PLUGIN_DATA", None)
            else:
                os.environ["CLAUDE_PLUGIN_DATA"] = held

    # ⛔ Which directory a hook resolves under (§ 7), held as a function of the
    # two directories alone. Every case states the project directory through
    # the parameter, so the variable of whatever session runs this is not read.
    with tempfile.TemporaryDirectory() as directory:
        def _states(where: str) -> str:
            os.makedirs(os.path.join(where, os.path.dirname(CONFIG_PATH)), exist_ok=True)
            with open(os.path.join(where, CONFIG_PATH), "w", encoding="utf-8") as handle:
                handle.write("")
            return where

        project = _states(os.path.realpath(os.path.join(directory, "a-project")))
        sub = os.path.join(project, "a-package", "src")
        os.makedirs(sub)
        tree = _states(os.path.join(project, ".claude", "worktrees", "items", "1-a-tree"))
        tree_sub = os.path.join(tree, "a-package")
        os.makedirs(tree_sub)
        # A parent that states one too, which every bounded case below must
        # never reach.
        _states(os.path.realpath(directory))
        bare = os.path.join(directory, "states-nothing", "below")
        os.makedirs(bare)

        check("a directory that states one is its own root, whatever the project directory",
              hook_root(tree, project) == tree and hook_root(project, None) == project)
        check("a subdirectory of the project resolves to the project",
              hook_root(sub, project) == project, hook_root(sub, project))
        check("a subdirectory of a tree inside it resolves to the tree, the nearest one",
              hook_root(tree_sub, project) == tree, hook_root(tree_sub, project))
        check("never above the project directory, where a parent states one too",
              hook_root(os.path.join(directory, "states-nothing"), project)
              == os.path.join(directory, "states-nothing"))
        check("a project directory that states none reaches no parent that does",
              hook_root(bare, os.path.join(directory, "states-nothing")) == bare,
              hook_root(bare, os.path.join(directory, "states-nothing")))
        check("with no project directory stated, the event's directory is answered unchanged",
              hook_root(sub, "") == sub)
        check("and the event naming none is the working directory, as before",
              hook_root(None, "") == ".")

    loaded: dict[str, Config] = {}
    for path in paths:
        name = os.path.basename(path)
        try:
            with open(path, encoding="utf-8") as handle:
                loaded[name] = load_text(handle.read(), EXAMPLES)
            print(f"  ok    {name} loads")
        except ConfigError as error:
            failures += 1
            print(f"  FAIL  {name} does not load: {error}")

    # A deliberately absent facet loads silently; an unset one does not.
    silent = [
        name
        for name, own_config in loaded.items()
        if own_config.get("work_item.estimate.carrier") == "none"
    ]
    check("a deliberately absent facet loads silently", bool(silent))

    # --- § 7: the report scoped to the facets a role reads (issue 790) ---------
    # Every `unavailable` entry quotes a facet's key, or scoping could not place it:
    # a planted entry quoting none is caught, then every example is held to it.
    scope_example = loaded.get("none.yaml") or next(iter(loaded.values()))
    scope_declared = set(scope_example.declared_facets())
    check("an `unavailable` entry quoting no facet's key is caught as unplaced",
          not facets_named("Nothing is stated here.") & scope_declared
          and facets_named("No runner (`host.runner` is absent).") & scope_declared
          == {"host"})
    unplaced = [
        f"{name}: {entry}"
        for name, example in loaded.items()
        for entry in _must_list(example.to_dict()["unavailable"])
        if not facets_named(str(entry)) & set(example.declared_facets())
    ]
    check("every example's `unavailable` entry quotes the key of a facet it is about",
          not unplaced, "; ".join(unplaced))
    check("list-entry keys the surface carries are not offered as facets",
          not {"check", "role", "writer", "yields"} & scope_declared,
          repr(sorted(scope_declared)))
    check("the facets are the surface's, whatever one project's file writes or leaves out",
          all(set(example.declared_facets()) == scope_declared for example in loaded.values())
          and "carrier_routes" in scope_declared)
    try:
        scope_example.scoped(["tracker", "no_such_facet"])
        check("a facet the surface does not declare is refused", False, "no refusal")
    except ConfigError as error:
        check("a facet the surface does not declare is refused, naming it",
              "`no_such_facet`" in str(error) and "`tracker`" not in str(error),
              str(error))
    tracker_only = scope_example.scoped(["tracker"])
    tracker_unavailable = [str(e) for e in _must_list(tracker_only["unavailable"])]
    check("a scoped report carries the facet asked for, and no other",
          list(_must_block(tracker_only["config"])) == ["tracker"]
          and tracker_only["facets"] == ["tracker"], repr(tracker_only["config"]))
    check("a facet not asked for is named under `not_requested`, never left to read "
          "as absent",
          "work_item" in _must_list(tracker_only[NOT_REQUESTED])
          and "tracker" not in _must_list(tracker_only[NOT_REQUESTED]))
    check("and no `unavailable` entry about only an unrequested facet is kept",
          all(not facets_named(e) & scope_declared
              or "tracker" in facets_named(e) for e in tracker_unavailable),
          repr(tracker_unavailable))
    check("`groupings` and `history` ride with the facets they are read from",
          "groupings" not in tracker_only and "history" not in tracker_only
          and {"groupings", "history"}
          <= set(scope_example.scoped(["work_item", "host"])))
    whole_unavailable = _must_list(scope_example.to_dict()["unavailable"])
    every_facet = scope_example.scoped(sorted(scope_declared))
    check("asking for every facet keeps every `unavailable` entry",
          every_facet["unavailable"] == whole_unavailable
          and every_facet[NOT_REQUESTED] == [])
    with tempfile.TemporaryDirectory() as scope_dir:
        os.makedirs(os.path.join(scope_dir, ".claude"))
        with open(os.path.join(EXAMPLES, "none.yaml"), encoding="utf-8") as handle:
            scope_text = handle.read()
        scope_file = os.path.join(scope_dir, ".claude", "mjolnir.yaml")

        def scoped_exit(text: str) -> int:
            with open(scope_file, "w", encoding="utf-8") as handle:
                handle.write(text)
            with contextlib.redirect_stdout(io.StringIO()), \
                    contextlib.redirect_stderr(io.StringIO()):
                return main(["--skills-root", scope_dir, "--no-check-paths",
                             FACETS_ARGUMENT, "tracker"])

        check("the example the refusal is planted in reads `critics: 1`",
              "\ncritics: 1\n" in scope_text)
        check("a configuration the reader accepts is printed scoped",
              scoped_exit(scope_text) == 0)
        check("a configuration refused for a facet outside the scope is refused under it",
              scoped_exit(scope_text.replace("\ncritics: 1\n", "\ncritics: many\n")) == 1)
        with open(scope_file, "w", encoding="utf-8") as handle:
            handle.write(scope_text + "zzz_undeclared: 1\n")
        try:
            load(scope_dir, check_paths=False).scoped(["zzz_undeclared"])
            check("a top-level key the file carries and the surface does not declare is "
                  "refused as a facet", False, "no refusal")
        except ConfigError as error:
            check("a top-level key the file carries and the surface does not declare is "
                  "refused as a facet", "`zzz_undeclared`" in str(error), str(error))
        with open(scope_file, "w", encoding="utf-8") as handle:
            handle.write("\n".join(line for line in scope_text.splitlines()
                                   if not line.startswith("carrier_routes:")) + "\n")
        check("a declared facet the file leaves out can still be asked for",
              load(scope_dir, check_paths=False).scoped(["carrier_routes"])["facets"]
              == ["carrier_routes"])
    with tempfile.TemporaryDirectory() as sweep_root:
        planted_skill = os.path.join(sweep_root, "skills", "a-role", SKILL_FILE)
        os.makedirs(os.path.dirname(planted_skill))
        with open(planted_skill, "w", encoding="utf-8") as handle:
            handle.write('```bash\npython3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py"\n```\n')
        check("a planted skill opening on the bare reader is found",
              unscoped_reader_openings(sweep_root) == [
                  os.path.join("skills", "a-role", SKILL_FILE) + ":2"],
              repr(unscoped_reader_openings(sweep_root)))
        planted_reference = os.path.join(sweep_root, "skills", "a-role", "references", "r.md")
        os.makedirs(os.path.dirname(planted_reference))
        for planted in (
            'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --skills-root . --no-check-paths\n',
            'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --root-for "<the item>"\n',
            "python3 ${CLAUDE_PLUGIN_ROOT}/scripts/config.py --root web\n",
            'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" \\\n  --root-for "<the item>"\n',
        ):
            with open(planted_skill, "w", encoding="utf-8") as handle:
                handle.write("# a role\n")
            with open(planted_reference, "w", encoding="utf-8") as handle:
                handle.write(planted)
            check(f"a reference printing the whole report is found: {planted.strip()!r}",
                  unscoped_reader_openings(sweep_root) == [
                      os.path.join("skills", "a-role", "references", "r.md") + ":1"],
                  repr(unscoped_reader_openings(sweep_root)))
        for planted in (
            'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --facets tracker\n',
            'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" \\\n  --root-for "<x>" --facets roots\n',
            'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/config.py" --commitment\n',
        ):
            with open(planted_reference, "w", encoding="utf-8") as handle:
                handle.write(planted)
            check(f"and a call naming its facets or asking a question is not: {planted.strip()!r}",
                  unscoped_reader_openings(sweep_root) == [])
    check("no shipped skill opens on the bare reader",
          unscoped_reader_openings(PLUGIN_ROOT) == [],
          "; ".join(unscoped_reader_openings(PLUGIN_ROOT)))

    # § 23's report arms, each held by the example that takes it: one example
    # runs the commit third alone and one maps no bookkeeping role at all. ⛔ The
    # last assertion is what keeps this honest -- an arm no example reaches is an
    # arm nothing asserts can speak, which is how the § 19 arm one facet over got
    # to be deletable with every assertion green.
    subset_names, unmapped_names = [], []
    for name, example in loaded.items():
        session_parts = _must_list(_absent_as(example.get("session.parts"), []))
        lines = example.unavailable()
        every = example.facts.get("lists", {}).get("session.parts", [])
        if not session_parts:
            unmapped_names.append(name)
            check(
                f"{name} says no bookkeeping role runs there",
                any("session.parts: []" in line for line in lines),
                f"reported {lines!r}",
            )
        elif len(session_parts) < len(every):
            subset_names.append(name)
            check(
                f"{name} names the thirds of that role it does not run",
                all(
                    any(third in line for line in lines)
                    for third in every
                    if third not in session_parts
                ),
                f"reported {lines!r}",
            )
    # § 32's report, held the same way and for the reason this block exists: an
    # arm no example reaches is an arm nothing asserts can speak. ⛔ Both
    # directions, because the complement is what makes the report mean anything
    # -- a project that rules an edge must *not* be told it rules none, which is
    # the one way this branch can be wrong while still printing.
    # ⚠️ Named apart from `silent` above, which this function rebinds twice
    # already for two other facets: a third meaning for one name in one function
    # is a trap for whichever edit reads the wrong one.
    rules_an_edge, rules_none = [], []
    for name, example in sorted(loaded.items()):
        lines = example.unavailable()
        says_none = any("No reverse edge is ruled" in line for line in lines)
        if _absent_as(example.get("reversals"), []):
            rules_an_edge.append(name)
            check(
                f"{name} rules a reverse edge and is not reported as ruling none",
                not says_none,
                f"reported {lines!r}",
            )
            # ⛔ And every edge the procedure may not write is named, which the
            # per-status loop cannot answer: a reverse writer may differ from
            # the target status's, so an edge reported only by that loop is one
            # a role reads as writable in both directions. ⚠️ Held per entry
            # rather than per example, since one project may rule several.
            for entry in must_blocks(_absent_as(example.get("reversals"), [])):
                if entry.get("writer") == "procedure":
                    continue
                check(
                    f"{name} names the step back to `{entry.get('to_role')}` "
                    "as one the procedure may not write",
                    any(
                        str(entry.get("trigger")) in line
                        and str(entry.get("writer")) in line
                        for line in lines
                    ),
                    f"reported {lines!r}",
                )
        else:
            rules_none.append(name)
            check(
                f"{name} says it rules no reverse edge",
                says_none,
                f"reported {lines!r}",
            )
    check(
        "an example reaches each of § 32's two arms",
        bool(rules_an_edge) and bool(rules_none),
        f"ruling an edge {rules_an_edge!r}, ruling none {rules_none!r}",
    )
    check(
        "an example reaches each of those two arms",
        bool(subset_names) and bool(unmapped_names),
        f"a subset in {subset_names!r}, none mapped in {unmapped_names!r}",
    )

    # The surface's key-clause marked sets, against the test's own statement of
    # them. ⚠️ The retirement class is held separately, below: it is marked by a
    # line rather than by a key's clause, and its two statements are the reader's
    # `RETIRED` and the surface's clauses rather than a list written here.
    # Both directions, and the difference is named rather than reported as a
    # count: a marker added to the surface and a marker dropped from it are
    # different problems with different fixes.
    with open_surface(SURFACE) as handle:
        surface = surface_facts(handle.read())
    for label, marked_set, stated_marks in (
        ("required", set(surface["required"]), set(MARKED_REQUIRED)),
        (
            "conditionally required",
            set(surface["required_when"]),
            set(MARKED_REQUIRED_WHEN),
        ),
        ("absent-capable", set(surface["absent_reason"]), set(MARKED_ABSENT_CAPABLE)),
        # ⛔ § 28's class, and the one comparison that is also the statement of
        # what the class does not reach: a mark added to a `carrier` or a `kind`
        # is refused by the reader, so what this catches is a mark added to some
        # other rule-shaped key -- and a mark dropped, which would leave a
        # project's own list refusing a key it legitimately resolves privately.
        ("private", set(surface["private"]), set(MARKED_PRIVATE)),
        # ⛔ And § 28's block mark, for the reason the row above holds: a block
        # mark added to a loop facet is the one edit that moves a rule out of
        # review, and this is what reddens on it.
        ("private block", set(surface["private_blocks"]), set(MARKED_PRIVATE_BLOCKS)),
        ("unread", set(surface["unread"]), set(MARKED_UNREAD)),
        ("suggested", set(surface["suggested"]), set(MARKED_SUGGESTED)),
        ("procedure-only", set(surface["procedure"]), set(MARKED_PROCEDURE)),
        # ⛔ The kind and its directory together, which is what the clause states:
        # comparing the kinds alone would leave the directory -- the half a
        # contract resolves an implementation through -- asserted by nothing.
        (
            "port",
            {(path, package) for path, (_section, package) in surface["ports"].items()},
            set(MARKED_PORTS),
        ),
    ):
        check(
            f"the surface marks exactly the {label} keys this test states",
            marked_set == stated_marks,
            f"the surface marks {sorted(marked_set - stated_marks)} that this test does not, "
            f"and this test states {sorted(stated_marks - marked_set)} that the surface does not",
        )

    # The list vocabularies a rule reads off the surface, held to a statement
    # written here for the reason the marked sets above are: the reader derives
    # them from the surface, so an assertion that derived them too would assert
    # whatever the surface happened to show and pass. ⛔ Only the paths a rule
    # actually reads — a list the surface shows to illustrate a project's own
    # values is not a vocabulary, and asserting those would be an inventory of
    # the fence rather than of what is enforced.
    for path, shown_list in sorted(SHOWN_LISTS.items()):
        check(
            f"the surface shows `{path}` as exactly the list this test states",
            surface["lists"].get(path) == shown_list,
            f"the surface shows {surface['lists'].get(path)!r}",
        )

    for facet in MARKED_ABSENT_CAPABLE:
        broken = _example_without(f"{facet}.absent_reason", loaded)
        check(
            f"an unset `{facet}` is refused, with the key named",
            broken == f"{facet}.absent_reason",
            f"reported {broken!r}",
        )

    for path in MARKED_REQUIRED:
        broken = _example_missing(path, loaded)
        check(f"a config missing `{path}` is refused, with the key named",
              broken == path, f"reported {broken!r}")

    # § 3's per-kind blocks, each broken against an example that meets its own
    # condition. ⛔ The example is found by the condition rather than named, so
    # a kind whose block nothing illustrates fails here instead of being tested
    # against whichever file this code happened to pick. That an example carries
    # every key its own kind requires is asserted by the loads above: a key
    # deleted from one leaves the reader refusing it, and the file stops loading.
    for path, on, value in MARKED_REQUIRED_WHEN:
        data = _example_meeting(on, value)
        check(
            f"an example states `{on}: {value}`, so its block is exercised",
            data is not None,
        )
        if data is None:
            continue
        broken = _refused(_without(data, path))
        check(
            f"a `{on}: {value}` config missing `{path}` is refused, with the key named",
            broken == path,
            f"reported {broken!r}",
        )
        empty = _refused(_with(_must_block(_example_meeting(on, value)), path, None))

        check(
            f"a `{on}: {value}` config whose `{path}` is empty is refused the same way",
            empty == path,
            f"reported {empty!r}",
        )

    # The two ways a condition can be written so that it never fires, each
    # planted on the surface itself. A requirement nobody can meet reads exactly
    # like one somebody does, and the keys it guards go unenforced in silence.
    for on, value in sorted({(o, v) for _, o, v in MARKED_REQUIRED_WHEN}):
        guarded = sorted(p for p, o, v in MARKED_REQUIRED_WHEN if (o, v) == (on, value))
        for label, planted in (
            ("a key the surface declares nowhere", f"required_when: {on}_no_such = {value}"),
            ("a value outside that key's own set", f"required_when: {on} = no-such-value"),
        ):
            with open_surface(SURFACE) as handle:
                text = handle.read().replace(f"required_when: {on} = {value}", planted)
            try:
                surface_facts(text)
                reported: str | list[str] | Block | Config | None = None
            except ConfigError as error:
                reported = error.key
            check(
                f"a condition on {label} is refused, naming the key it guards",
                reported in guarded,
                f"reported {reported!r}",
            )

        # ⛔ And the direction that guard must never fail in. A mistyped clause is
        # a round trip; a legitimate marker refused at load time is every role in
        # the project stopping on a configuration that is correct. Both plants
        # below ride the same marker line, replaced rather than appended, so a
        # reworded surface takes the plant with it instead of leaving it green.
        for label, planted, expected in (
            (
                "a clause that means to be the marker and does not parse",
                f'required_when: {on} = "{value}"',
                "refused",
            ),
            (
                # Written out rather than derived: the surface declares this key
                # inside a fence that opens at an indent, so the absolute spelling
                # § 1 mandates is longer than the path the walk yields. If the
                # surface stops declaring it, this assertion fails and says so.
                "a condition naming a relatively-declared key the absolute way",
                f"required_when: {RELATIVELY_DECLARED[0]} = {RELATIVELY_DECLARED[1]}",
                "accepted",
            ),
        ):
            with open_surface(SURFACE) as handle:
                text = handle.read().replace(f"required_when: {on} = {value}", planted)
            try:
                surface_facts(text)
                got = "accepted"
            except ConfigError:
                got = "refused"
            check(f"{label} is {expected}", got == expected, f"was {got}")

    # The marker itself, planted away in each direction. ⛔ A surface that
    # states no requiredness must redden rather than accept anything: without
    # this, dropping every `# required` would leave the reader applying no
    # requiredness rule at all and every example still loading clean.
    for label, marker in (
        ("requiredness", REQUIRED_CLAUSE),
        ("conditional requiredness", REQUIRED_WHEN_CLAUSE),
        ("absent-capable facets", ABSENT_REASON_CLAUSE),
    ):
        try:
            surface_facts(_surface_without(marker))
            dropped_refusal = None
        except ConfigError as error:
            dropped_refusal = str(error)
        check(
            f"a surface stating no {label} is refused rather than read as none",
            dropped_refusal is not None and "markers were dropped" in dropped_refusal,
            f"reported {dropped_refusal!r}",
        )

    # And the marker put somewhere it is read nowhere. A plant for this branch
    # because the branch exists to make a silently-ignored marker impossible,
    # which is only true while something asserts it is not ignored.
    with open_surface(SURFACE) as handle:
        misplaced = handle.read().replace(
            "  kind: github                               # required",
            "  kind: github                               # required; absent_reason",
            1,
        )
    try:
        surface_facts(misplaced)
        where = None
    except ConfigError as error:
        where = error.key
    check(
        "`# absent_reason` away from a `carrier` is refused, with the key named",
        where == "host.kind",
        f"reported {where!r}",
    )

    trackerless = [c for c in loaded.values() if not c.has_tracker]
    check("the trackerless example loads", bool(trackerless))
    if trackerless:
        reported = trackerless[0].unavailable()
        check(
            "the trackerless example reports what it could not do",
            any("tracker" in line for line in reported),
            f"reported {reported!r}",
        )

    # § 2's runner statement, both arms held against the examples rather than
    # against a fixture. ⛔ The green side of the walk, which the plants above
    # cannot show: every refusal in `host_runner` is asserted there, and an arm
    # widened until it rejected a legitimate block would pass every one of them
    # while making the facet unusable. ⚠️ Found by the condition and never
    # named, for the reason § 3's per-kind blocks are: a shape no example
    # carries has to fail here rather than be tested against whichever file this
    # code happened to pick.
    stating = [c for c in loaded.values() if c.runner() is not None]
    check(
        "an example states a `host.runner`, so the block is exercised",
        bool(stating),
        "no example states where its jobs run, so every refusal in the walk is "
        "asserted and nothing asserts the walk accepts a block somebody wrote",
    )
    if stating:
        runner_read = _must_block(stating[0].runner())
        check(
            "and it reads back the label, the capacity and the budget",
            bool(runner_read["label"] and must_number(runner_read["concurrent_jobs"]) >= 1
                 and must_number(runner_read["budget_minutes"]) >= 1),
            f"read {runner_read!r}",
        )
        check(
            "and a single-runner account makes the budget a queue budget",
            runner_read["budget_is_a_queue_budget"] == (runner_read["concurrent_jobs"] == 1),
            "the pair § 2 says gives the budget its meaning was not derived from it",
        )
    # ⛔ Both forms of `supersedes` read back, written whole rather than borrowed:
    # an arm widened until it refused the mapping would pass every refusal plant
    # above while leaving § 2's per-pull-request group unstatable.
    per_pull_request = _must_block(
        host_runner(_a_runner_of(supersedes={"per": "pull_request"})({}))
    )
    check(
        "a supersession group per pull request reads back as that mapping",
        per_pull_request["supersedes"] == {"per": "pull_request"},
        f"read {per_pull_request['supersedes']!r}",
    )
    literal_group = _must_block(host_runner(_a_runner_of(supersedes=" a-group ")({})))
    check(
        "and a named supersession group still reads back as its name",
        literal_group["supersedes"] == "a-group",
        f"read {literal_group['supersedes']!r}",
    )
    check("the local pass is on where a project states nothing",
          host_run_checks_locally({}) and host_run_checks_locally({"host": {}}))
    check("and off where it states false",
          not host_run_checks_locally({"host": {"run_checks_locally": False}}))
    check("a preparation command reads back trimmed, and unstated is none",
          host_local_environment({"host": {"local_environment": " a-command "}}) == "a-command"
          and host_local_environment({"host": {}}) is None)
    left_out = mirrored_runs({"host": {"checks": [
        {"workflow": "A run", "mirrors": "one", NOT_LOCALLY: "it reads the open change"},
        {"workflow": "B run", "jobs": [
            {"job": "a", "mirrors": "two", NOT_LOCALLY: "it needs a service"},
            {"job": "b", "mirrors": "three"}]}]}})
    check("a reason sits on the record of its own command alone",
          [record[NOT_LOCALLY] for record in left_out]
          == ["it reads the open change", "it needs a service", None],
          f"read {[record[NOT_LOCALLY] for record in left_out]!r}")
    _what_a_check_watches(check)
    grouped = mirrored_runs({"host": {"checks": [
        {"workflow": "A run", "mirrors": "one"},
        {"workflow": "A group", "jobs": [
            {"job": "a", STEP: "First check", "mirrors": "two"},
            {"job": "a", STEP: "Second check", "mirrors": "three"},
            {"job": "a", STEP: "Third check", "mirrors": "four"}]},
        {"workflow": "By jobs", "jobs": [{"job": "b", "mirrors": "five"}]}]}})
    check("each record names its check: its step where it states one, else its workflow",
          [(record[STEP], record["check"]) for record in grouped]
          == [(None, "A run"), ("First check", "First check"), ("Second check", "Second check"),
              ("Third check", "Third check"), (None, "By jobs")],
          f"read {[(record[STEP], record['check']) for record in grouped]!r}")
    check("and what answers for a grouped command is named by the check and its workflow",
          "`Second check`" in as_text(grouped[2]["mirrored_by"])
          and "`A group`" in as_text(grouped[2]["mirrored_by"]),
          repr(grouped[2]["mirrored_by"]))
    runnerless = [c for c in loaded.values() if c.runner() is None]
    check(
        "an example states none, so the absent case is exercised too",
        bool(runnerless),
        "every example states where its jobs run, so the legitimate absence -- "
        "the host kind's own default answering -- is asserted nowhere",
    )
    if runnerless:
        reported = runnerless[0].unavailable()
        check(
            "and the absence is reported rather than passed over",
            any("`host.runner` is absent" in line for line in reported),
            f"reported {reported!r}",
        )
        # ⛔ The direction that matters: § 2 keeps the per-kind default off this
        # surface, so a report naming one would be the reader inventing the fact
        # the facet exists to have stated -- and every workflow file would then
        # be held to a label nobody chose.
        check(
            "and names no default label of its own",
            not any("ubuntu" in line.lower() for line in reported),
            f"reported {reported!r}",
        )

    # § 2's title form, both arms held against the examples for the reason the
    # runner's are: the plants above assert every refusal in the walk, and an arm
    # widened until it rejected a form somebody wrote would pass all twelve of
    # them while making the facet unusable.
    titled = [c for c in loaded.values() if c.pull_request_title() is not None]
    check(
        "an example states a `host.pull_request_title`, so the block is exercised",
        bool(titled),
        "no example states what a title opens with, so every refusal in the walk "
        "is asserted and nothing asserts the walk accepts a form somebody wrote",
    )
    if titled:
        title_read = _must_block(titled[0].pull_request_title())
        check(
            "and it reads back the reference, the repetition and the base refs",
            PLACEHOLDER in _must_text(title_read["reference"])
            and isinstance(title_read["repeated"], bool)
            and bool(title_read["into"]),
            f"read {title_read!r}",
        )
    untitled = [c for c in loaded.values() if c.pull_request_title() is None]
    check(
        "an example states none, so the absent case is exercised too",
        bool(untitled),
        "every example states a title form, so the legitimate absence -- a title "
        "that opens with no reference -- is asserted nowhere",
    )
    if untitled:
        reported = untitled[0].unavailable()
        check(
            "and the absence is reported rather than passed over",
            any("`host.pull_request_title` is absent" in line for line in reported),
            f"reported {reported!r}",
        )
        # ⛔ The direction that matters: the absence of a rule is not a rule
        # permitting anything, and a report saying otherwise would hand a role a
        # statement the project never wrote.
        check(
            "and the absence is not reported as a title rule of its own",
            not any("allowed" in line.lower() for line in reported),
            f"reported {reported!r}",
        )

    missing_root = _refuses_missing_code_root()
    check(
        "a `code` root that does not exist stops rather than proceeding",
        missing_root == "roots.code",
        f"reported {missing_root!r}",
    )

    # § 1's named roots, held against the collection this repository ships.
    print("\n§ 1's named roots, and the one answer a project-level read does not have:")
    check(
        "the surface shows exactly the blocks a named root carries that this test states",
        set(surface["per_root"]) == set(PER_ROOT_BLOCKS),
        f"the surface shows {sorted(set(surface['per_root']) - set(PER_ROOT_BLOCKS))} "
        f"that this test does not, and this test states "
        f"{sorted(set(PER_ROOT_BLOCKS) - set(surface['per_root']))} that the surface does not",
    )
    keys = _collection_keys()
    check(
        "an example carries named roots, so the shape an adopter copies is the one held",
        len(keys) > 1,
        f"the examples carry {keys!r}",
    )
    if len(keys) > 1:
        first, second = keys[0], keys[1]
        with open(_examples()[0], encoding="utf-8") as handle:
            single = load_text(handle.read(), EXAMPLES)
        several = _resolve(_must_block(_a_collection_example()), EXAMPLES, surface, False)

        # ⛔ The direction that matters, and the reason this facet is not simply
        # a block a role loops over: a project-level read of a fact stated per
        # root has no answer, and the first root's answer is available and
        # wrong. A role is handed the stop instead.
        for path in ("roots.code", "host.repo", "host.checks"):
            refused_key = None
            try:
                several.get(path)
            except ConfigError as error:
                refused_key = error.key
            check(
                f"a project-level read of `{path}` is refused where a root states it",
                refused_key == path,
                f"reported {refused_key!r}",
            )
            check(
                "and the refusal names the roots that carry it, not a count alone",
                all(repr(k) in str(_project_read(several, path)) for k in keys),
                str(_project_read(several, path)),
            )
        # ⚠️ And the complement, which is what keeps the refusal from being a
        # project with two roots having no readable configuration at all: a fact
        # no root states for itself is one answer and is answered.
        shared = several.get("host.kind")
        check(
            "a fact no root states for itself is still answered at the project level",
            shared is not None,
            f"reported {shared!r}",
        )
        check(
            "the mirrored-command view is refused for the same reason the key is",
            _project_read(several, "mirrors") is not None,
            "mirrors() answered across two repositories' disjoint check sets",
        )
        # Each root's own answers, which is what the refusal sends a role to.
        per_root_repo = {k: several.root(k).get("host.repo") for k in keys}
        check(
            "each root answers with its own slug",
            len(set(per_root_repo.values())) == len(keys)
            and all(per_root_repo.values()),
            str(per_root_repo),
        )
        differ = {k: several.root(k).get("branch_model.kind") for k in keys}
        check(
            "and with its own branch model, which is the axis the measurement forced",
            len(set(differ.values())) > 1,
            str(differ),
        )
        inherited = {k: several.root(k).get("host.landing.method") for k in keys}
        check(
            "a key an entry does not state is read from the project's own block",
            len(set(inherited.values())) == 1 and all(inherited.values()),
            str(inherited),
        )
        reported = several.to_dict()
        check(
            "the resolution reports every root with the repository it addresses",
            set(_must_block(reported["code_roots"])) == set(keys)
            and all(_must_block(r)["repo"] for r in _must_block(reported["code_roots"]).values()),
            str(reported["code_roots"]),
        )
        check(
            "and reports no single `code_root`, which would be a silent pick",
            "code_root" not in reported,
            str(sorted(reported)),
        )
        named_report = several.root(keys[0]).to_dict()
        check(
            "a root resolved by name reports itself as the one root there is",
            bool(named_report.get("code_root"))
            and set(_must_block(named_report["code_roots"])) == {keys[0]},
            str(sorted(named_report)),
        )
        absent = None
        try:
            several.root("a-root-no-project-carries")
        except ConfigError as error:
            absent = str(error)
        check(
            "a root this project does not carry stops, naming the ones it does",
            absent is not None and all(repr(k) in absent for k in keys),
            str(absent),
        )

        # ⛔ The single form, asserted rather than assumed: it is not merely
        # validated the same way, it reads the same dict, which is what makes
        # *a project with one code repository is unchanged* a property.
        check(
            "the single form's one root reads the project's own dict",
            single.only_root.data is single.data and single.per_root("host.repo") == [],
            f"{single.root_keys!r}, crossing {single.per_root('host.repo')!r}",
        )
        check(
            "and is reported under the key § 1 gives it",
            single.root_keys == [ONE_ROOT],
            str(single.root_keys),
        )

        roots_plants: list[tuple[str, Callable[[Block], object], str]] = [
            ("a block of named roots with nothing in it",
             lambda roots: roots.clear(), "roots.code"),
            ("a named root that is not a block",
             lambda roots: roots.__setitem__(first, "a-path"), f"roots.code.{first}"),
            ("a named root stating no path",
             lambda roots: _must_block(roots[first]).pop("path"), f"roots.code.{first}.path"),
            ("a named root carrying a block the surface does not show",
             lambda roots: _must_block(roots[first]).__setitem__("deploy", {}),
             f"roots.code.{first}.deploy"),
            ("two roots resolving to one slug",
             lambda roots: _must_block(_must_block(roots[second])["host"]).__setitem__(
                 "repo", _must_block(_must_block(roots[first])["host"])["repo"]),
             f"roots.code.{second}.host.repo"),
            ("two roots naming one path",
             lambda roots: _must_block(roots[second]).__setitem__(
                 "path", _must_block(roots[first])["path"]),
             f"roots.code.{second}.path"),
            ("a root whose own block drops a required key",
             lambda roots: _must_block(_must_block(roots[first])["host"]).pop("repo"),
             f"roots.code.{first}.host.repo"),
        ]
        for label, mutate, expected in roots_plants:

            broken = _collection_broken(mutate)
            check(
                f"{label} is refused, with the root's own key named",
                broken == expected,
                f"reported {broken!r}, expected {expected!r}",
            )
        # ⛔ And the per-root blocks are read off the surface rather than listed
        # in this module: with the derivation emptied, the first block the
        # shipped collection's own entry states is refused as one a named root
        # does not carry. ⚠️ What this arm does not catch is the derivation
        # replaced by a literal of the same contents -- the set comparison above
        # is that direction, reddening the moment the surface's entry stops
        # showing a block.
        #
        # ⚠️ The expected key is **derived from the entry** rather than named: a
        # literal here would have to be re-chosen every time the example states
        # another block, and the refusal reports whichever is alphabetically
        # first among the keys it cannot place. Measured: written as `host`, this
        # arm reddened the moment the example carried § 1's command roots, which
        # sort ahead of it.
        blind = surface.copy()
        blind["per_root"] = []
        unplaceable = sorted(
            set(_must_block(_get(_a_collection_example(), f"roots.code.{first}"))) - {"path"}
        )
        unread = _refused(_must_block(_a_collection_example()), facts=blind)
        check(
            "the blocks a named root carries are read from the surface, not from here",
            unread == f"roots.code.{first}.{unplaceable[0]}",
            f"reported {unread!r}, expected "
            f"{f'roots.code.{first}.{unplaceable[0]}'!r}",
        )

    # § 1's command roots -- the directory a command runs in, which is not the
    # repository it is in. ⛔ Against the shipped collection for the reason the
    # arms above are, and ⛔ **outside the `len(keys) > 1` block on purpose**:
    # the single-form arms below hold the absence that keeps today's meaning,
    # and those have to run whether or not any example ships a collection.
    print("\n§ 1's command roots, and the two senses of root they keep apart:")
    # ⛔ The reader's own key tuple against the surface's entry, read off the
    # fence here rather than trusted: `COMMAND_ROOT_KEYS` is a second statement
    # of what § 1 shows a command root carrying, and without this arm the two
    # drift in silence -- a key the surface gained would be refused as unknown,
    # and one it dropped would go on being accepted. ⚠️ Derived from `declared`,
    # which is every path the fences state, so the fence moving is what reddens.
    shown = {
        parts[5]
        for path in surface["declared"]
        if len(parts := path.split(".")) == 6
        and parts[:2] == ["roots", "code"]
        and parts[3] == COMMAND_ROOTS
    }
    check(
        "the surface shows exactly the keys a command root carries that this reader reads",
        shown == set(COMMAND_ROOT_KEYS),
        f"the surface shows {sorted(shown - set(COMMAND_ROOT_KEYS))} that the reader "
        f"does not, and the reader reads {sorted(set(COMMAND_ROOT_KEYS) - shown)} that "
        "the surface does not show",
    )
    declaring, plain = _a_command_root_root(), _a_plain_code_root()
    check(
        "an example declares command roots on one code root and none on another",
        bool(declaring) and bool(plain),
        f"declaring {declaring!r}, plain {plain!r}",
    )
    # ⛔ The green side of the absence, held on every shipped example rather than
    # argued for: the facet is optional, so a project that writes none of it
    # reads exactly as it did before the key existed.
    for path in _examples():
        with open(path, encoding="utf-8") as handle:
            each = load_text(handle.read(), EXAMPLES)
        if each.root_keys != [ONE_ROOT]:
            continue
        unrooted = each.only_root.command("a-command")
        check(
            f"{os.path.basename(path)} declares no command root, so a command is "
            "unchanged and runs at the code root",
            each.only_root.command_roots() == {}
            and unrooted["command"] == "a-command"
            and unrooted[COMMAND_ROOT_REF] is None
            and unrooted["runs_at"] == each.only_root.code_root,
            f"resolved {unrooted!r}",
        )

    if declaring and plain:
        several = _resolve(_must_block(_a_collection_example()), EXAMPLES, surface, False)
        declared = several.root(declaring)
        # ⛔ The two ways a root is stated, asserted separately: one is a
        # directory this reader can test and the other is a form reaching
        # something no checkout holds, and the second is the arm the measurement
        # forced. ⚠️ `reachable` is three-valued -- the form's answer is
        # unestablished and never `false`, which is what stops a role reading an
        # absent container as an absent root.
        named_by_path = [
            name for name, root in declared.command_roots().items() if root.get("path")
        ]
        by_form = [
            name
            for name, root in declared.command_roots().items()
            if root.get("invoke") and not root.get("path")
        ]
        check(
            "the declaring root states one command root as a path and one as a form",
            len(named_by_path) == 1 and len(by_form) == 1,
            f"by path {named_by_path!r}, by form {by_form!r}",
        )
        if named_by_path and by_form:
            path_root = declared.command_root(named_by_path[0])
            check(
                "a root stated as a path resolves under its own code root",
                _must_text(path_root["runs_at"]).startswith(declared.code_root)
                and path_root["runs_at"] != declared.code_root
                and path_root["reachable"] is False,
                f"resolved {path_root!r}",
            )
            form = declared.command_root(by_form[0])
            check(
                "a root reached through a form resolves with no path, and is "
                "reported unestablished rather than absent",
                form["path"] is None and form["reachable"] is None,
                f"resolved {form!r}",
            )
            # ⛔ The join itself: the command goes where the form puts it, and
            # the command as written stays readable beside it. A consumer given
            # only one of the two either fails to recognise a shell call or
            # reports a command the project never wrote.
            through = declared.command("a-command", by_form[0])
            check(
                "a command resolved through a form is the form with the command in it",
                through["command"]
                == _must_text(declared.command_roots()[by_form[0]]["invoke"]).replace(
                    COMMAND_PLACEHOLDER, "a-command"
                )
                and "a-command" in _must_text(through["command"]),
                f"resolved {through!r}",
            )
        # ⛔ The stop a code root that runs nothing gives, which is the whole of
        # what that flag buys: the permissive reading runs the command where the
        # project has said it cannot work, and reports the failure as the
        # change's.
        runs_nothing = runs_nothing_at_the_code_root(declared.data)
        stopped = None
        try:
            declared.command("a-command")
        except ConfigError as error:
            stopped = str(error)
        check(
            "the declaring root states that nothing runs at its code root",
            runs_nothing,
            f"reported {runs_nothing!r}",
        )
        check(
            "so a command naming no root is a stop there, with the roots it may name",
            stopped is not None
            and all(repr(n) in stopped for n in declared.command_roots()),
            f"reported {stopped!r}",
        )
        # ⛔ And the stop is at the **resolution** rather than at the load, which
        # is § 1's own split and is asserted rather than described: applied at
        # the load it would refuse every project this facet is written for the
        # moment the install step runs, the body-section gate's entry mirroring
        # a command of the toolkit's that runs at the code root and names no
        # package root. ⚠️ The entry is planted rather than imported from the
        # installer, so this arm asserts the *shape* and not that module.
        installed = _must_block(_a_collection_example())
        _must_list(_get(installed, f"roots.code.{declaring}.host.checks")).append({
            "workflow": "A gate this toolkit installs",
            "mirrors": "a-command-of-the-toolkit-s-own",
            "triggers": "pull_request -> *",
        })
        broken = _refused(installed)
        check(
            "a gate whose command runs at the code root and names no root still loads",
            broken is None,
            f"refused {broken!r}, which makes this facet and the install step "
            "mutually exclusive on every project it was written for",
        )
        # ⚠️ And the complement, on the root beside it: a code root that does run
        # commands answers a command naming no root with the code root, which is
        # the absence keeping its meaning inside a project that uses the facet
        # elsewhere.
        beside = several.root(plain).command("a-command")
        check(
            "while the root declaring none answers with its own code root",
            beside[COMMAND_ROOT_REF] is None
            and beside["command"] == "a-command"
            and beside["runs_at"] == several.root(plain).code_root,
            f"resolved {beside!r}",
        )
        # ⛔ § 1's own case: one command name present in two roots. The pair is
        # the key, so the two are two records and two answers -- keyed on the
        # text alone, the second entry is dropped and every consumer answers for
        # whichever root was written first.
        shared_text = [
            record
            for record in declared.mirrors()
            if [r["normalised"] for r in declared.mirrors()].count(record["normalised"])
            > 1
        ]
        check(
            "the declaring root mirrors one command text in two command roots",
            len(shared_text) == 2
            and len({r[COMMAND_ROOT_REF] for r in shared_text}) == 2,
            f"found {[(r[COMMAND_ROOT_REF], r['normalised']) for r in declared.mirrors()]!r}",
        )
        if len(shared_text) == 2:
            keyed = _mirrored_commands(declared.data)

            def mirror_key(record: Block) -> tuple[str | None, str]:
                ref = record[COMMAND_ROOT_REF]
                if ref is None or isinstance(ref, str):
                    return ref, _must_text(record["normalised"])
                raise TypeError(f"expected a root name, got {type(ref).__name__}")

            check(
                "and each is answered about by its own root, not by whichever "
                "entry came first",
                all(
                    keyed.get(mirror_key(r))
                    == r["mirrored_by"]
                    for r in shared_text
                )
                and len({keyed[mirror_key(r)] for r in shared_text})
                == 2,
                f"keyed {keyed!r}",
            )
            check(
                "and the two run different commands, the form being applied to one of them",
                len({r["runs"] for r in shared_text}) == 2,
                f"runs {sorted(_must_text(r['runs']) for r in shared_text)!r}",
            )

        # ⛔ One plant per refusal this facet carries, the block's and the
        # reference's alike: a branch with no plant is a branch nothing asserts
        # can fail.
        root_name = next(iter(_must_block(_get(_a_collection_example(), f"roots.code.{declaring}.{COMMAND_ROOTS}"))))
        command_root_plants: list[tuple[str, Callable[[Block], object], str]] = [
            ("a command-root block written blank",
             lambda entry: entry.__setitem__(COMMAND_ROOTS, {}),
             f"roots.code.{declaring}.{COMMAND_ROOTS}"),
            ("a command root that is not a block",
             lambda entry: _block_at(entry, COMMAND_ROOTS).__setitem__(root_name, "a-directory"),
             f"roots.code.{declaring}.{COMMAND_ROOTS}.{root_name}"),
            ("a command root stating neither a path nor a form",
             lambda entry: _block_at(entry, COMMAND_ROOTS).__setitem__(root_name, {}),
             f"roots.code.{declaring}.{COMMAND_ROOTS}.{root_name}"),
            ("a command root carrying a key the surface does not show",
             lambda entry: _block_at(entry, COMMAND_ROOTS, root_name).__setitem__("shell", "sh"),
             f"roots.code.{declaring}.{COMMAND_ROOTS}.{root_name}.shell"),
            ("a command root's path written blank",
             lambda entry: _block_at(entry, COMMAND_ROOTS, root_name).__setitem__("path", ""),
             f"roots.code.{declaring}.{COMMAND_ROOTS}.{root_name}.path"),
            ("a form with nowhere to put the command",
             lambda entry: _block_at(entry, COMMAND_ROOTS, root_name).__setitem__(
                 "invoke", "a-wrapper"),
             f"roots.code.{declaring}.{COMMAND_ROOTS}.{root_name}.invoke"),
            ("a form that would run the command twice",
             lambda entry: _block_at(entry, COMMAND_ROOTS, root_name).__setitem__(
                 "invoke", f"a-wrapper {COMMAND_PLACEHOLDER} {COMMAND_PLACEHOLDER}"),
             f"roots.code.{declaring}.{COMMAND_ROOTS}.{root_name}.invoke"),
            ("a code root that runs nothing said as something other than a boolean",
             lambda entry: entry.__setitem__(CODE_ROOT_RUNS_NOTHING, "yes"),
             f"roots.code.{declaring}.{CODE_ROOT_RUNS_NOTHING}"),
            ("a mirrored command naming a root nothing declares",
             lambda entry: _block_at(entry, "host", "checks", 0).__setitem__(
                 COMMAND_ROOT_REF, "a-root-no-project-declares"),
             f"host.checks[0].{COMMAND_ROOT_REF}"),
            ("a reference written blank",
             lambda entry: _block_at(entry, "host", "checks", 0).__setitem__(
                 COMMAND_ROOT_REF, ""),
             f"host.checks[0].{COMMAND_ROOT_REF}"),
            ("a reference on an entry whose commands are its jobs",
             lambda entry: (
                 _block_at(entry, "host", "checks", 0).update(
                     jobs=[{"job": "a-job", "mirrors": "a-command",
                            COMMAND_ROOT_REF: root_name}],
                     mirrors=None,
                 ),
                 _block_at(entry, "host", "checks", 0).pop("mirrors"),
             ),
             f"host.checks[0].{COMMAND_ROOT_REF}"),
        ]
        for label, mutate, expected in command_root_plants:
            broken = _command_root_broken(mutate)
            check(
                f"{label} is refused, with the key named",
                broken == expected,
                f"reported {broken!r}, expected {expected!r}",
            )
        # ⛔ The two rules no view can see. The first: a command-root name is the
        # project's rather than a code root's, because § 17's list is written
        # beside no root at all.
        clashing = _must_block(_a_collection_example())
        _must_block(_get(clashing, f"roots.code.{plain}"))[COMMAND_ROOTS] = {
            root_name: {"path": "a-package-root"}
        }
        broken = _refused(clashing)
        check(
            "two code roots declaring one command-root name are refused, with "
            "both roots reachable from the refusal",
            broken == f"roots.code.{plain}.{COMMAND_ROOTS}.{root_name}",
            f"reported {broken!r}",
        )
        # ⛔ And the second: the block above several code roots. ⚠️ Asserted
        # because the permissive reading is not merely wrong but *reports*
        # wrongly -- inherited, both roots declare every name and the rule above
        # fires naming a key neither entry carries.
        above = _must_block(_a_collection_example())
        above[COMMAND_ROOTS] = {"a-root-above-the-project": {"path": "a-tree"}}
        broken = _refused(above)
        check(
            "a command-root block stated above several code roots is refused at "
            "its own key",
            broken == COMMAND_ROOTS,
            f"reported {broken!r}",
        )
        # ⚠️ And the flag is **not** refused there, a boolean above several roots
        # being one answer they may share -- which is the green side that keeps
        # the rule above from reading as *no per-root key may sit at the top*.
        shared = _must_block(_a_collection_example())
        shared[CODE_ROOT_RUNS_NOTHING] = True
        broken = _refused(shared)
        check(
            "while the flag stated above several code roots is one answer they share",
            broken is None,
            f"refused {broken!r}",
        )
        # ⛔ And § 17's own reference, resolved across every root: a local check
        # legitimately names a sibling root's command root, so the arm that
        # refuses an unknown name is the project's and not a view's.
        local_plants: list[tuple[str, Block, str]] = [
            ("a local verdict naming a root no code root declares",
             {"command": "a-command", "proves": "a planted claim",
              COMMAND_ROOT_REF: "a-root-no-project-declares"},
             f"checks_local[0].{COMMAND_ROOT_REF}"),
            ("a local verdict naming no root where a code root runs nothing",
             {"command": "a-command", "proves": "a planted claim"},
             f"checks_local[0].{COMMAND_ROOT_REF}"),
        ]
        for label, entry, expected in local_plants:
            local = _must_block(_a_collection_example())
            local["checks_local"] = [entry]
            broken = _refused(local)
            check(
                f"{label} is refused, with the key named",
                broken == expected,
                f"reported {broken!r}, expected {expected!r}",
            )
        # ⚠️ The green side of the level rule, which its plant cannot assert: a
        # `jobs` member stating its own root resolves, and that is the shape the
        # second form exists for -- one workflow whose jobs each run somewhere
        # else. ⛔ Asserted on the **resolution** and not on the load, a plant
        # that only loaded leaving the join unexercised.
        by_job = _must_block(_a_collection_example())
        entry = _must_block(_must_list(_get(by_job, f"roots.code.{declaring}.host.checks"))[0])
        mirrored_command = entry.pop("mirrors")
        entry.pop(COMMAND_ROOT_REF)
        entry["jobs"] = [
            {"job": "a-planted-job", "mirrors": mirrored_command,
             COMMAND_ROOT_REF: by_form[0] if by_form else root_name},
        ]
        broken = _refused(by_job)
        job_mirrors = (
            _resolve(by_job, EXAMPLES, surface, False).root(declaring).mirrors()
            if broken is None
            else []
        )
        check(
            "a job of a workflow states its own command root, and the command "
            "resolves through it",
            broken is None
            and len(job_mirrors) == 2
            and any(
                r["job"] == "a-planted-job"
                and r[COMMAND_ROOT_REF] == (by_form[0] if by_form else root_name)
                and r["runs"] != r["command"]
                for r in job_mirrors
            ),
            f"refused {broken!r}, resolved "
            f"{[(r['job'], r[COMMAND_ROOT_REF], r['runs']) for r in job_mirrors]!r}",
        )
        # ⚠️ And the green side of that pair, which the two plants cannot
        # assert: a local verdict naming a root some code root declares loads.
        named_local = _must_block(_a_collection_example())
        named_local["checks_local"] = [
            {"command": "a-command", "proves": "a planted claim",
             COMMAND_ROOT_REF: root_name}
        ]
        broken = _refused(named_local)
        check(
            "while a local verdict naming a declared root loads",
            broken is None,
            f"refused {broken!r}",
        )

    # The single form's own spelling of the block, which the shipped collection
    # cannot carry: the per-root block at the top level, where a single-root
    # project writes `host` and `branch_model`.
    single_form = _a_single_form_with_command_roots()
    broken = _refused(single_form)
    check(
        "a project with one code root carries command roots at the top level",
        broken is None,
        f"refused {broken!r}",
    )
    if broken is None:
        single_root = _resolve(single_form, EXAMPLES, surface, False).only_root
        single_named = next(iter(single_root.command_roots()))
        check(
            "and resolves a command through one of them",
            single_root.command("a-command", single_named)[COMMAND_ROOT_REF] == single_named,
            f"resolved {single_root.command('a-command', single_named)!r}",
        )
        check(
            "while a command naming none still runs at its code root, the "
            "project having stated nothing about that root",
            single_root.command("a-command")["runs_at"] == single_root.code_root,
            f"resolved {single_root.command('a-command')!r}",
        )
        # ⛔ The block at the top level is read, so the report of keys the
        # surface declares nowhere does not name it: the two answers are one
        # statement of whether the single form carries it.
        stray = configure_undeclared(single_form, surface)
        check(
            "and the report of undeclared keys does not name the block it read",
            stray == [],
            f"reported {stray!r}",
        )

    # § 1's collection of **one** root, which is the only form stating a root's
    # command roots under its own entry. ⛔ Every project-level read answers as
    # that root, because there is no second root a read could mean: refused, it
    # turned a consumer written against the single form -- the guard, the drift
    # check -- off on a configuration the reader had accepted.
    one_root = _a_one_root_collection_with_command_roots()
    broken = _refused(one_root)
    check(
        "a collection of one root stating command roots in its entry loads",
        broken is None,
        f"refused {broken!r}",
    )
    if broken is None:
        one_project = _resolve(one_root, EXAMPLES, surface, False)
        its_root = one_project.only_root
        one_named = next(iter(its_root.command_roots()))
        as_root_reads: dict[str, bool | str] = {}
        root_asks: list[tuple[str, Callable[[Config], object]]] = [
            ("code_root", lambda c: c.code_root),
            ("command_roots", lambda c: c.command_roots()),
            ("mirrors", lambda c: [m.get(COMMAND_ROOT_REF) for m in c.mirrors()]),
            ("command", lambda c: c.command("a-command", one_named)["runs_at"]),
            ("host.checks", lambda c: c.get("host.checks")),
        ]
        for label, ask in root_asks:
            try:
                as_root_reads[label] = ask(one_project) == ask(its_root)
            except ConfigError as error:
                as_root_reads[label] = f"refused: {error}"
        check(
            "and every project-level read answers as its one root",
            all(answer is True for answer in as_root_reads.values()),
            str(as_root_reads),
        )
        check(
            "and a call standing anywhere addresses that root",
            one_project.standing_in(os.sep).root_key == its_root.root_key,
            "it stopped or named another root",
        )
        stray = configure_undeclared(one_root, surface)
        check(
            "and the report of undeclared keys names none of its entry's blocks",
            stray == [],
            f"reported {stray!r}",
        )

    # And several roots answer by where the call stands, never by the first.
    if len(keys) > 1:
        several = _resolve(_must_block(_a_collection_example()), EXAMPLES, surface, False)
        last = several.root(keys[-1])

        check(
            "a collection of several roots resolves a call standing inside one to that root",
            several.standing_in(os.path.join(last.code_root, "a-subdirectory")).root_key
            == keys[-1],
            "it resolved another root or stopped",
        )
        try:
            several.standing_in(os.sep)
            stopped = None
        except ConfigError as error:
            stopped = error.key
        check(
            "and a call standing in none of them is a stop naming the roots",
            stopped == "roots.code",
            f"stopped on {stopped!r}",
        )

    # ⛔ A command root stated as a path is held to existing, which the plants
    # above cannot reach: every example's code root is a placeholder, so under
    # `check_paths` the code root's own refusal fires first and a plant there
    # would assert that arm instead of this one. ⚠️ Both directions, in a
    # directory of this run's own: absent is a stop naming the root, and present
    # loads -- a one-armed assertion here would pass against a reader that
    # refused every command root there is.
    for exists in (False, True):
        with tempfile.TemporaryDirectory() as root:
            data = _a_single_form_with_command_roots()
            _must_block(data["roots"])["code"] = "."
            planted_name = next(iter(_must_block(data[COMMAND_ROOTS])))
            data[COMMAND_ROOTS] = {planted_name: {"path": "a-package-root"}}
            if exists:
                os.makedirs(os.path.join(root, "a-package-root"))
            broken = None
            try:
                _resolve(data, root, surface, True)
            except ConfigError as error:
                broken = error.key
            check(
                "a command root stated as a path that is not there is a stop "
                "naming the root"
                if not exists
                else "and the same configuration loads once the directory is there",
                broken == (None if exists else f"{COMMAND_ROOTS}.{planted_name}.path"),
                f"reported {broken!r}",
            )

    if len(keys) > 1:
        # § 4.7. ⛔ Against the **shipped** collection for the reason the arms
        # above are: what an adopter copies is what is held, and a hand-built
        # facet here would be a shape this repository ships nowhere. Its own
        # `roots.code` is the single form, so every arm below is reached through
        # the one example that carries two.
        print("\n§ 4.7, which of several code roots a work item belongs to:")
        code_root_facet = as_block(_get(_a_collection_example(), "work_item.code_root"))
        prefix = code_root_facet.get("label_prefix") or ""
        mapping = as_block(code_root_facet.get("roots"))
        check(
            "the collection example carries the facet, every root mapped",
            bool(code_root_facet.get("carrier")) and set(mapping) == set(keys),
            f"carrier {code_root_facet.get('carrier')!r} mapping {sorted(mapping)!r}",
        )
        # ⛔ The resolution itself, per root: the value the item carries resolves
        # to that root's own view and never to the first of them. ⚠️ Asserted on
        # the slug rather than on the object, because a view answering for the
        # wrong root would otherwise read as a pass.
        #
        # ⚠️ The refusal is caught rather than allowed to raise. Reviewed on this
        # change: a plant that turns the match into a *stop* -- deleting the
        # label arm is one -- raised through this arm and aborted the suite,
        # since `self_test` is called outside the caller's own handler. The
        # sibling arm below had the same hole as an unbound name.
        resolved_repos: dict[str, Value] = {}
        for key, mapped_value in mapping.items():
            try:
                resolved_repos[key] = several.root_for(
                    [f"{prefix}{mapped_value}"]).get("host.repo")
            except ConfigError as error:
                resolved_repos[key] = f"stopped: {error}"
        check(
            "an item's own value resolves to that root and no other",
            resolved_repos == {k: several.root(k).get("host.repo") for k in mapping},
            str(resolved_repos),
        )
        # ⚠️ The three readings are asserted on the lead clause each one carries,
        # because the remedies differ: a value to add, a value to correct, and a
        # value to remove. Reviewed on this change, where one message told the
        # second case to add what it already had.
        for label, values, wanted in (
            ("an item carrying nothing at all", [],
             "is not stated on this item at all"),
            ("an item carrying nothing the facet maps", ["a label no root answers to"],
             "names no root this project carries"),
            ("an item naming two roots", [f"{prefix}{mapping[k]}" for k in keys],
             "belongs to one repository"),
        ):
            stopped = None
            try:
                several.root_for(values)
            except ConfigError as error:
                stopped = str(error)
            check(
                f"{label} stops rather than resolving",
                stopped is not None and wanted in stopped,
                str(stopped),
            )
        # ⛔ And the stop names the roots or the values rather than a count: the
        # remedy is stating one of them on the item.
        #
        # ⚠️ Bound before the `try` and not only inside it. Reviewed on this
        # change: with the resolution planted away to one that *answers*, this
        # arm raised `NameError` instead of reporting -- aborting the suite over
        # every assertion after it, which is every § 4.7 plant below. A traceback
        # where a verdict belongs, in exactly the run the plants exist for. ⚠️ The
        # arm three above had the mirror of it for a plant that *stops*, and the
        # pair is the reason both now catch rather than one.
        named_in_stop = False
        try:
            several.root_for(["a label no root answers to"])
        except ConfigError as error:
            named_in_stop = all(repr(v) in str(error) for v in mapping.values())
        check(
            "the stop names what the carrier holds for each root",
            named_in_stop,
            "the refusal named no mapped value",
        )

        facet_plants: list[tuple[str, Callable[[Block], object], str]] = [
            ("several roots with the facet absent",
             lambda data: got_block(data, "work_item").pop("code_root"),
             "work_item.code_root.carrier"),
            ("a label-carried root with no prefix to tell the axis by",
             lambda data: got_block(data, "work_item.code_root").pop("label_prefix"),
             "work_item.code_root.label_prefix"),
            ("a field-carried root with no field named",
             lambda data: got_block(data, "work_item.code_root").update(carrier="field"),
             "work_item.code_root.field"),
            ("a mapping that is not a block",
             lambda data: got_block(data, "work_item.code_root").update(roots="app"),
             "work_item.code_root.roots"),
            ("a root the mapping leaves out",
             lambda data: got_block(data, "work_item.code_root.roots").pop(second),
             f"work_item.code_root.roots.{second}"),
            ("a mapping entry naming a root the project does not carry",
             lambda data: got_block(data, "work_item.code_root.roots").__setitem__(
                 "a-root-no-project-carries", "x"),
             "work_item.code_root.roots.a-root-no-project-carries"),
            ("a mapped value naming nothing",
             lambda data: got_block(data, "work_item.code_root.roots").__setitem__(second, "  "),
             f"work_item.code_root.roots.{second}"),
            ("two roots answering to one value",
             lambda data: got_block(data, "work_item.code_root.roots").__setitem__(
                 second, got_block(data, "work_item.code_root.roots")[first]),
             f"work_item.code_root.roots.{second}"),
            ("a carried facet the gate does not check",
             lambda data: data.__setitem__("readiness", [
                 entry for entry in must_blocks(data["readiness"])
                 if entry.get("check") != "code_root_stated"
             ]),
             "readiness"),
            ("the facet absent and the check configured anyway",
             lambda data: got_block(data, "work_item.code_root").update(
                 carrier="none", absent_reason="the tracker cannot hold it"),
             "work_item.code_root.carrier"),
        ]
        for label, mutate, expected in facet_plants:
            data = _must_block(_a_collection_example())
            mutate(data)
            broken = _refused(data)
            check(
                f"{label} is refused, with the key named",
                broken == expected,
                f"reported {broken!r}, expected {expected!r}",
            )

        # ⛔ The two carriers the shipped collection cannot also carry, each
        # matched its own way and each with the finding that forced the rule.
        # ⚠️ Reviewed on this change: both of these branches had no arm at all,
        # and both carried a defect -- which is why the fixture is built here
        # rather than the coverage being left to whichever carrier an example
        # happens to ship.
        print("\n§ 4.7's other two carriers, and the matching each states:")
        for label, data, values, wanted in (
            ("a title opening with a mapped value as a whole word",
             _a_collection_carrying("title_prefix", {first: "app", second: "site"}),
             ["app: add a button"], f"root {first}"),
            ("a title merely *beginning* with one, which is not a match",
             _a_collection_carrying("title_prefix", {first: "app", second: "site"}),
             ["appendix: rework the appendix"], "stop work_item.code_root"),
            ("a title handed over word-split, which is one value split on the way in",
             _a_collection_carrying("title_prefix", {first: "app", second: "site"}),
             "Fix the app header".split(), "stop work_item.code_root"),
            ("a value that opens another as a whole word, refused at the configuration",
             _a_collection_carrying("title_prefix", {first: "app", second: "app site"}),
             ["app site: a page"], f"refused work_item.code_root.roots.{second}"),
            ("a value that opens another only mid-word, which stays two roots",
             _a_collection_carrying("title_prefix", {first: "app", second: "app-site"}),
             ["app-site: a page"], f"root {second}"),
            ("a field's value, matched whole",
             _a_collection_carrying("field", {first: "APP", second: "SITE"}, field="Repo"),
             ["SITE"], f"root {second}"),
            ("a field's value naming no root",
             _a_collection_carrying("field", {first: "APP", second: "SITE"}, field="Repo"),
             ["OTHER"], "stop work_item.code_root"),
        ):
            answered = _resolved_or_refused(data, values)
            check(
                f"{label} answers `{wanted}`",
                answered == wanted,
                f"answered {answered!r}",
            )
        # ⛔ And a root resolved by name may not answer for an item: it has been
        # narrowed already, so the question has been answered by whoever narrowed
        # it. ⚠️ Told apart from a single-root project by the view's own key, both
        # carrying one root -- which is the confusion the arm reproduced.
        narrowed = None
        try:
            several.root(first).root_for([f"{prefix}{mapping[second]}"])
        except ConfigError as error:
            narrowed = str(error)
        check(
            "a root resolved by name refuses to answer which root an item names",
            narrowed is not None and first in narrowed,
            str(narrowed),
        )
        # ⚠️ And the absent case's own `absent_reason` rule, on the configuration
        # where `carrier: none` is *legal*. The generic arm for every
        # absent-capable facet builds its fixture on a single-root example, which
        # § 4.7 refuses outright -- so without this one, nothing asserts the rule
        # on the shape that can actually carry it.
        several_none = _must_block(_a_collection_example())
        got_block(several_none, "work_item.code_root").clear()
        got_block(several_none, "work_item.code_root")["carrier"] = "none"
        several_none["readiness"] = [
            entry for entry in must_blocks(several_none["readiness"])
            if entry.get("check") != "code_root_stated"
        ]
        reasonless = _refused(several_none)
        check(
            "several roots, `carrier: none` and no reason is refused, with the key named",
            reasonless == "work_item.code_root.absent_reason",
            f"reported {reasonless!r}",
        )

        # ⚠️ The green side of the absent case, verified by disabling the arm
        # above rather than asserted around it: a tracker that cannot hold the
        # fact is a configuration, so `carrier: none` **with** the check dropped
        # loads -- and then the resolution stops, quoting the project's own
        # reason, instead of answering with the first root.
        absent_facet = _must_block(_a_collection_example())
        got_block(absent_facet, "work_item.code_root").clear()
        got_block(absent_facet, "work_item.code_root").update(
            carrier="none", absent_reason="the board has nowhere to put it"
        )
        absent_facet["readiness"] = [
            entry for entry in must_blocks(absent_facet["readiness"])

            if entry.get("check") != "code_root_stated"
        ]
        loaded_absent = _refused(absent_facet)
        check(
            "a tracker that cannot hold the fact is a configuration, not a refusal",
            loaded_absent is None,
            f"refused on {loaded_absent!r}",
        )
        if loaded_absent is None:
            absent_config = _resolve(absent_facet, EXAMPLES, surface, False)
            check(
                "and it is reported as an absence rather than left to be discovered",
                any("code_root" in line for line in absent_config.unavailable()),
                str(absent_config.unavailable()),
            )
            no_answer = None
            try:
                absent_config.root_for(["anything at all"])
            except ConfigError as error:
                no_answer = str(error)
            check(
                "and the resolution stops with the project's reason, not the first root",
                no_answer is not None and "nowhere to put it" in no_answer,
                str(no_answer),
            )

        # ⛔ The single form, which is the other half of § 4.7's condition: a
        # project with one repository is never asked for the fact, so stating it
        # is refused rather than read by nothing -- and so is the check.
        single_plants: list[tuple[str, Callable[[Block], object], str]] = [
            ("the facet stated where there is one root",
             lambda data: _place(data, "work_item.code_root.carrier", "label"),
             "work_item.code_root"),
            ("the check configured where there is one root",
             lambda data: _must_list(data["readiness"]).append(
                 {"check": "code_root_stated", "stop": "No repository stated."}),
             "readiness"),
        ]
        for label, mutate, expected in single_plants:
            data = _a_valid_example()
            mutate(data)
            broken = _refused(data)
            check(
                f"{label} is refused, with the key named",
                broken == expected,
                f"reported {broken!r}, expected {expected!r}",
            )
        check(
            "and a single-root project that states neither is unchanged",
            _refused(_a_valid_example()) is None,
            f"refused on {_refused(_a_valid_example())!r}",
        )

    # § 4.8. ⛔ Against the **shipped** files for the reason the § 4.7 arms above
    # are: what an adopter copies is what is held, and a hand-built facet here
    # would be a shape this repository ships nowhere. Both forms are shipped, so
    # both are found by shape rather than named.
    print("\n§ 4.8, what a set of items is planned into:")
    several_groupings = _a_grouping_collection()
    one_grouping = _a_carried_grouping()
    check(
        "an example ships each of the facet's two forms",
        bool(several_groupings) and bool(one_grouping),
        f"a collection {bool(several_groupings)}, a carried single form {bool(one_grouping)}",
    )
    if several_groupings and one_grouping:
        # ⛔ The order the configuration states and not a sorted one: a refusal
        # over two entries names whichever the walk meets second, so a fixture
        # that sorted them would expect the wrong key the day somebody renames a
        # grouping in the example. Measured on exactly that rename.
        named = list(as_block(_get(several_groupings, GROUPING_KEY)))
        # ⛔ The resolution itself, both forms: the single form answers under the
        # key the path's own last segment gives it, and the collection answers
        # per name and refuses to pick. ⚠️ Asserted on the name rather than on
        # the block, because a lookup answering with the wrong grouping's block
        # would otherwise read as a pass.
        for label, data, asked, wanted in (
            ("the single form resolves under the facet's own key",
             one_grouping, None, f"grouping {ONE_GROUPING}"),
            ("and refuses a name, the configuration already stating the key",
             one_grouping, named[0], f"stop {GROUPING_KEY}"),
            ("the collection resolves each grouping by name",
             several_groupings, named[0], f"grouping {named[0]}"),
            ("and the other one, rather than whichever is written first",
             several_groupings, named[-1], f"grouping {named[-1]}"),
            ("a name the collection does not carry stops",
             several_groupings, "a grouping no project carries", f"stop {GROUPING_KEY}"),
            ("and asking for one of several without naming it stops",
             several_groupings, None, f"stop {GROUPING_KEY}"),
        ):
            answered = _grouping_or_refused(data, asked)
            check(f"{label} — `{wanted}`", answered == wanted, f"answered {answered!r}")
        # ⚠️ Two names and not *two*: the collection may hold more, and a
        # message or an assertion saying two would be wrong on a project this
        # reader accepts.
        check(
            "the collection's stop names the groupings there are",
            bool(named) and all(
                repr(k) in str(_grouping_stop(several_groupings)) for k in named
            ),
            str(_grouping_stop(several_groupings)),
        )

        grouping_plants: list[tuple[str, Callable[[Block], object], str]] = [
            ("a grouping that is not a block",
             lambda data: got_block(data, GROUPING_KEY).__setitem__(named[0], "an iteration"),
             f"{GROUPING_KEY}.{named[0]}"),
            ("a key beside the ones the surface shows",
             lambda data: got_block(data, f"{GROUPING_KEY}.{named[0]}").__setitem__(
                 "a-key-no-grouping-carries", "x"),
             f"{GROUPING_KEY}.{named[0]}.a-key-no-grouping-carries"),
            ("a named grouping with no carrier",
             lambda data: got_block(data, f"{GROUPING_KEY}.{named[0]}").pop("carrier"),
             f"{GROUPING_KEY}.{named[0]}.carrier"),
            ("a carried grouping that says nothing about what it is",
             lambda data: got_block(data, f"{GROUPING_KEY}.{named[0]}").pop("kind"),
             f"{GROUPING_KEY}.{named[0]}.kind"),
            ("a carried grouping that says nothing about how the current one is found",
             lambda data: got_block(data, f"{GROUPING_KEY}.{named[0]}").pop("current"),
             f"{GROUPING_KEY}.{named[0]}.current"),
            ("a field-carried grouping with no field named",
             lambda data: got_block(data, f"{GROUPING_KEY}.{named[0]}").pop("field"),
             f"{GROUPING_KEY}.{named[0]}.field"),
            ("a label-carried grouping with no prefix to tell the axis by",
             lambda data: got_block(data, f"{GROUPING_KEY}.{named[0]}").update(carrier="label"),
             f"{GROUPING_KEY}.{named[0]}.label_prefix"),
            ("a flag that merely reads as truthy",
             lambda data: got_block(data, f"{GROUPING_KEY}.{named[0]}").update(
                 closes_items="yes"),
             f"{GROUPING_KEY}.{named[0]}.closes_items"),
            ("a grouping with no stated closer",
             lambda data: got_block(data, f"{GROUPING_KEY}.{named[0]}").pop("closed_by"),
             f"{GROUPING_KEY}.{named[0]}.closed_by"),
            ("a closer outside § 4.2's writers",
             lambda data: got_block(data, f"{GROUPING_KEY}.{named[0]}").update(
                 closed_by="whoever happens to be about"),
             f"{GROUPING_KEY}.{named[0]}.closed_by"),
            # ⛔ The three vocabularies a *named* grouping is held to, each
            # planted with a value outside its alternation rather than with the
            # key popped. ⚠️ Popping reaches the absent arm above and leaves the
            # out-of-vocabulary refusal unexecuted, which is what these were
            # measured doing: the suite was green with each of them never run.
            ("a per-grouping carrier outside the surface's alternation",
             lambda data: got_block(data, f"{GROUPING_KEY}.{named[0]}").update(
                 carrier="a carrier no tracker has"),
             f"{GROUPING_KEY}.{named[0]}.carrier"),
            ("a grouping that is a kind the surface does not publish",
             lambda data: got_block(data, f"{GROUPING_KEY}.{named[0]}").update(
                 kind="quarter"),
             f"{GROUPING_KEY}.{named[0]}.kind"),
            ("a current-grouping reading outside its alternation",
             lambda data: got_block(data, f"{GROUPING_KEY}.{named[0]}").update(
                 current="guessed"),
             f"{GROUPING_KEY}.{named[0]}.current"),
            # ⛔ A named grouping with `carrier: none` and no reason. The single
            # form is held to this and the collection was not, which is the
            # whole failure § 4.8 says the absent case is written down for.
            ("a named grouping absent with no reason given",
             lambda data: got_block(data, GROUPING_KEY).__setitem__(
                 named[0], {"carrier": "none"}),
             f"{GROUPING_KEY}.{named[0]}.absent_reason"),
        ]
        for label, mutate, expected in grouping_plants:
            data = _must_block(_a_grouping_collection())
            mutate(data)
            # ⛔ § 51's half, for `_unkeep_record`'s reason: a contract kept for a grouping the
            # plant just made absent is refused by its own rule, which is not what these assert.
            _unscope_contract(data)
            broken = _refused(data)
            check(
                f"{label} is refused, with the key named",
                broken == expected,
                f"reported {broken!r}, expected {expected!r}",
            )

        # ⛔ The green side of the two readings the refusals above do **not**
        # cover, asserted rather than assumed. ⚠️ An exemption nothing can fail
        # is one nobody checked, which is the rule the writer argument below is
        # already written to.
        loading_plants: list[tuple[str, Callable[[Block], object]]] = [
            # § 4.8's own argument for `kind` being a value: a project with two
            # versions is the case the shape exists to hold.
            ("two groupings of one kind load",
             lambda data: got_block(data, f"{GROUPING_KEY}.{named[-1]}").__setitem__(
                 "kind", _get(data, f"{GROUPING_KEY}.{named[0]}.kind"))),
            # A named grouping may be absent, with its reason stated, beside a
            # sibling the project does plan in. ⚠️ The gate entries naming it go
            # with it: a check naming a grouping the facet no longer carries is
            # refused by its own rule below, which is correct and is not what
            # this arm is asserting.
            ("one named grouping absent with a reason loads",
             lambda data: (
                 got_block(data, GROUPING_KEY).update({
                     named[0]:
                     {"carrier": "none", "absent_reason": "this half is not planned."}}),
                 replace_all(
                     got_list(data, "readiness"),
                     [entry for entry in must_blocks(_get(data, "readiness"))
                      if entry.get(GROUPING_ENTRY_KEY) != named[0]]),
                 # ⚠️ And § 40's record with them, pointed at the sibling the
                 # project does still plan in: an order kept in the grouping that
                 # just went absent is refused by that section's own rule, which
                 # is correct and is not what this arm is asserting.
                 _unkeep_record(data, in_grouping=named[-1]),
                 _unscope_contract(data),
             )),
        ]
        for label, mutate in loading_plants:
            data = _must_block(_a_grouping_collection())
            mutate(data)
            broken = _refused(data)
            check(f"{label}", broken is None, f"refused {broken!r}")

        # --- § 40's record, read against this facet and against `carriers` ----
        #
        # ⛔ Planted here rather than beside `validate`'s own fixtures, because
        # the rule is read where the facet is resolved: under the collection form
        # the names it may hold sit one level deeper than any absolute path
        # `validate` reaches, which is that function's own division.
        for label, record_name in (
            ("a grouping the facet does not carry at all", "a grouping nobody plans in"),
            ("no grouping at all", None),
        ):
            data = _must_block(_a_grouping_collection())
            got_block(data, "ordering.record")[GROUPING_ENTRY_KEY] = record_name
            broken = _refused(data)
            check(
                f"an order kept in {label} is refused, with the key named",
                broken == "ordering.record.grouping",
                f"reported {broken!r}",
            )
        # ⛔ And the green side, which is what keeps the refusal above from
        # holding every configuration: the shipped collection states this record
        # and loads, so the plants are about the name rather than about the key
        # existing.
        check(
            "the shipped collection's own record names a grouping it carries, and loads",
            _refused(_must_block(_a_grouping_collection())) is None,
            f"refused {_refused(_must_block(_a_grouping_collection()))!r}",
        )
        # ⛔ § 40's order between groupings: read under a grouping record alone,
        # and a sequence is distinct, non-empty values that `order: stated` reads.
        # ⚠️ Each plant starts from the shipped collection, which states both keys
        # and loads -- the green side asserted just above.
        order_leaf = ORDER_BETWEEN.rpartition(".")[2]
        sequence_leaf = ORDER_SEQUENCE.rpartition(".")[2]
        order_plants: list[tuple[str, str, Value, str]] = [
            ("a value named twice in the sequence", sequence_leaf, ["a", "a"],
             f"{ORDER_SEQUENCE}[1]"),
            ("an empty value in the sequence", sequence_leaf, [" "], f"{ORDER_SEQUENCE}[0]"),
            ("a sequence that is not a list", sequence_leaf, "a", ORDER_SEQUENCE),
            ("a sequence beside `order: tracker`, which reads none", order_leaf, "tracker",
             ORDER_SEQUENCE),
            # `None` is the key taken out rather than a value written.
            ("`order: stated` with no sequence", sequence_leaf, None, ORDER_SEQUENCE),
        ]
        for order_label, order_key, order_value, order_refusal in order_plants:
            data = _must_block(_a_grouping_collection())
            if order_value is None:
                got_block(data, "ordering.record").pop(order_key, None)
            else:
                got_block(data, "ordering.record")[order_key] = order_value
            broken = _refused(data)
            check(f"{order_label} is refused, with the key named", broken == order_refusal,
                  f"reported {broken!r}")
        documented = _must_block(_a_grouping_collection())
        got_block(documented, "ordering.record").update(
            {"carrier": "document", "document": "the-order.md"})
        documented_record = got_block(documented, "ordering.record")
        documented_record.pop(sequence_leaf, None)
        documented_record.pop(GROUPING_ENTRY_KEY, None)
        # `tracker` and not the shipped `stated`, which would be refused for the
        # sequence it then lacks before this rule is reached.
        documented_record[order_leaf] = "tracker"
        broken = _refused(documented)
        check(
            "an order between groupings under a document record is refused, with the key named",
            broken == ORDER_BETWEEN,
            f"reported {broken!r}",
        )
        # ⛔ § 25's carrier-against-the-third shape, one facet over: a role whose
        # whole subject is the record, mapped against a project stating there is
        # none, is a role that will compose one. ⚠️ Both directions, the second
        # being the one that must **not** be refused — a record kept by hand with
        # no role mapped is § The loop's absent-leg case, and a rule written
        # symmetrically would refuse it.
        mapped = _must_block(_a_grouping_collection())
        _unkeep_record(mapped)
        _must_block(_absent_as(_get(mapped, "carriers"), {}))[CLOSE_OUT_ROLE] = "skill"
        broken = _refused(mapped)
        check(
            "a closing-out role mapped against a record that is absent is refused, "
            "with the key named",
            broken == "ordering.record.carrier",
            f"reported {broken!r}",
        )
        unmapped = _must_block(_a_grouping_collection())
        _unkeep_record(unmapped)
        _must_block(_absent_as(_get(unmapped, "carriers"), {})).pop(CLOSE_OUT_ROLE, None)
        check(
            "and a record kept by hand with no role mapped is a configuration, not "
            "a refusal",
            _refused(unmapped) is None,
            f"refused {_refused(unmapped)!r}",
        )
        # ⛔ And that absence is **reported** rather than left to be discovered,
        # which is the half a load-time rule cannot cover: a project keeping no
        # record and a project nobody asked read identically otherwise, and the
        # project's own reason is the only thing that tells them apart.
        with open_surface(SURFACE) as handle:
            shape = surface_facts(handle.read())
        told = _resolve(unmapped, EXAMPLES, shape, False).unavailable()
        check(
            "a record that is kept nowhere is named in the report, with the "
            "project's own reason",
            any("ordering record" in line and "no longer planned" in line
                for line in told),
            str([line for line in told if "ordering" in line]),
        )

        # ⛔ § 5's "named where several, omitted where one" rule, on the **single**
        # form — the half no shipped file reaches. ⚠️ The collection's half is
        # planted above; the single form's two arms were measured never executed,
        # because the only example configuring these checks is the collection and
        # the only shipped single form configures neither.
        def _with_grouping_gate(entry: Block) -> Block:
            data = _must_block(_a_carried_grouping())
            gate = _must_list(_get(data, "readiness"))
            gate.append({"check": IN_GROUPING_CHECK, **entry, "stop": "…"})
            return data

        named_under_one = _with_grouping_gate({GROUPING_ENTRY_KEY: ONE_GROUPING})
        broken = _refused(named_under_one)
        check(
            "a gate naming a grouping where the project writes one block is "
            "refused, with the entry named",
            broken == f"readiness[{len(got_list(named_under_one, 'readiness')) - 1}]",
            f"reported {broken!r}",
        )
        check(
            "a gate omitting the grouping where the project writes one block loads",
            _refused(_with_grouping_gate({})) is None,
            f"refused {_refused(_with_grouping_gate({}))!r}",
        )

        # ⛔ § 4.2's writer argument across the two levels it now spans, which no
        # example reaches: a close that also closes the items writes the terminal
        # status, and the surface carries one writer for it. ⚠️ The fixture is
        # built by making the two **disagree**, and the green side is asserted
        # below by making them agree — an exemption nothing can fail is one
        # nobody checked.
        disagreeing = _must_block(_a_grouping_collection())
        entry = got_block(disagreeing, f"{GROUPING_KEY}.{named[0]}")
        entry["closes_items"] = True
        entry["closed_by"] = "orderer"
        terminal = next(
            status for status in must_blocks(_get(disagreeing, "statuses"))
            if status.get("role") == "terminal"
        )
        terminal["writer"] = "automation"
        broken = _refused(disagreeing)
        check(
            "a close that closes its items while another actor writes the terminal "
            "status is refused, with the key named",
            broken == f"{GROUPING_KEY}.{named[0]}.closes_items",
            f"reported {broken!r}",
        )
        # § 4.2's classed form on that status: two writers are never one closer,
        # even where the closer is among them.
        terminal.pop("writer")
        terminal["writers"] = [
            {"writer": "orderer", "paths": ["ci/*"]},
            {"writer": "deploy", "rest": True},
        ]
        broken = _refused(disagreeing)
        check(
            "and so is one whose closer holds one class of the terminal status",
            broken == f"{GROUPING_KEY}.{named[0]}.closes_items",
            f"reported {broken!r}",
        )
        # The green side of the form itself, which no shipped example writes: on a
        # project with no closing grouping the same status loads.
        got_block(disagreeing, f"{GROUPING_KEY}.{named[0]}")["closes_items"] = False
        check(
            "and the classed status loads where no close writes it",
            _refused(disagreeing) is None,
            f"refused on {_refused(disagreeing)!r}",
        )
        agreeing = _must_block(_a_grouping_collection())
        got_block(agreeing, f"{GROUPING_KEY}.{named[0]}").update(
            closes_items=True, closed_by="orderer")
        next(
            status for status in must_blocks(_get(agreeing, "statuses"))
            if status.get("role") == "terminal"
        )["writer"] = "orderer"
        check(
            "and the same pair agreeing is a configuration rather than a refusal",
            _refused(agreeing) is None,
            f"refused on {_refused(agreeing)!r}",
        )
        # ⚠️ And the rule's own precondition: a project mapping no terminal role
        # is § 4.2's legitimate subset, so there is no status for the close to
        # write and nothing to disagree with. Asserted because without it the
        # rule above would be refusing a configuration that is correct.
        subset = _must_block(_a_grouping_collection())
        got_block(subset, f"{GROUPING_KEY}.{named[0]}").update(
            closes_items=True, closed_by="orderer")
        subset["statuses"] = [
            status for status in must_blocks(_get(subset, "statuses"))
            if status.get("role") != "terminal"
        ]
        # ⛔ And the targets that advance to it go with it, because § 33 refuses
        # an advance to a role no status maps -- so a fixture that dropped the
        # status alone would be refused by *that* rule and would assert nothing
        # about this one. ⚠️ The dependency is between two rules rather than
        # inside either, which is why it is said here and not at either.
        subset["deploy"] = [
            entry for entry in must_blocks(_absent_as(subset.get("deploy"), []))
            if entry.get("advances") != "terminal"
        ]
        # ⛔ And a tier refused on one of the dropped targets goes with them, for
        # the same reason and one rule further out: § 31 resolves `refused_on`
        # against § 33's own names, so a fixture that removed a target and left
        # the reference is refused by *that* rule and asserts nothing about this
        # one. ⚠️ Derived from what the filter above left rather than named, so
        # an example that moves which target a tier refuses is still held.
        _keep_refusals_in(subset)
        check(
            "a project mapping no terminal role has nothing for that rule to compare",
            _refused(subset) is None,
            f"refused on {_refused(subset)!r}",
        )

        # ⛔ The gate's own entries, and the collision § 4.8 exists to delete.
        # ⚠️ Each is planted on the shipped file that configures these checks, so
        # the arms run against the entries an adopter copies.
        def _gate(data: Block, mutate: Callable[[list[Value]], object]) -> Block:
            mutate(_must_list(data["readiness"]))
            return data

        gate_plants: list[tuple[str, Callable[[list[Value]], object], str]] = [
            ("a check naming a grouping the facet does not carry",
             lambda gate: _must_block(gate[0]).update(grouping="a grouping no project carries"),
             "readiness[0]"),
            ("a check naming none where the project carries several",
             lambda gate: _must_block(gate[0]).pop(GROUPING_ENTRY_KEY),
             "readiness[0]"),
            ("`field_present` naming the field a grouping is held in",
             lambda gate: gate.append({
                 "check": FIELD_PRESENT_CHECK,
                 "field": _get(
                     _a_grouping_collection(), f"{GROUPING_KEY}.{named[0]}.field"),
                 "stop": "The field is empty.",
             }),
             f"readiness[{len(got_list(_a_grouping_collection(), 'readiness'))}].field"),
        ]
        for label, gate_plant, expected in gate_plants:
            broken = _refused(_gate(_must_block(_a_grouping_collection()), gate_plant))
            check(
                f"{label} is refused, with the key named",
                broken == expected,
                f"reported {broken!r}, expected {expected!r}",
            )

        # ⛔ `grouping_ref_exists` with no prefix to compose a ref from, and the
        # green side beside it: the shipped file carries the prefix, so the plant
        # is its removal and the arm reddens on the removal alone.
        no_prefix = _must_block(_a_grouping_collection())
        reffed = next(
            entry[GROUPING_ENTRY_KEY]
            for entry in must_blocks(_get(no_prefix, "readiness"))
            if entry.get("check") == GROUPING_REF_CHECK
        )
        got_block(no_prefix, f"{GROUPING_KEY}.{reffed}").pop("ref_prefix")
        broken = _refused(no_prefix)
        check(
            "a ref check on a grouping that names no prefix is refused, with the key named",
            broken == f"{GROUPING_KEY}.{reffed}.ref_prefix",
            f"reported {broken!r}",
        )

        # ⛔ § 4.8's `ref_absent`: refused without a prefix, refused as `default`
        # where the gate checks the ref, and read as `refuse` where unset.
        falling = _must_block(_a_grouping_collection())
        got_block(falling, f"{GROUPING_KEY}.{reffed}")[REF_ABSENT_KEY] = REF_ABSENT_DEFAULT
        broken = _refused(falling)
        check(
            "⛔ `ref_absent: default` on a grouping the ref check names is refused",
            broken == f"{GROUPING_KEY}.{reffed}.{REF_ABSENT_KEY}",
            f"reported {broken!r}",
        )
        unprefixed = _must_block(_a_grouping_collection())
        entry_of = got_block(unprefixed, f"{GROUPING_KEY}.{reffed}")
        entry_of.pop("ref_prefix")
        entry_of[REF_ABSENT_KEY] = REF_ABSENT_REFUSE
        unprefixed["readiness"] = [
            e for e in must_blocks(_get(unprefixed, "readiness"))
            if e.get("check") != GROUPING_REF_CHECK
        ]
        broken = _refused(unprefixed)
        check(
            "⛔ `ref_absent` on a grouping stating no `ref_prefix` is refused, its path named",
            broken == f"{GROUPING_KEY}.{reffed}.{REF_ABSENT_KEY}",
            f"reported {broken!r}",
        )
        misspelt = _must_block(_a_grouping_collection())
        got_block(misspelt, f"{GROUPING_KEY}.{reffed}")[REF_ABSENT_KEY] = "fallback"
        broken = _refused(misspelt)
        check(
            "a `ref_absent` outside refuse | default is refused",
            broken == f"{GROUPING_KEY}.{reffed}.{REF_ABSENT_KEY}",
            f"reported {broken!r}",
        )

        # ⛔ And the two directions of the absent case. The check configured with
        # the facet absent is refused **quoting the project's own reason**, which
        # is § 4.6's direction; the facet carried with no check is a
        # configuration, which is where this facet differs from § 4.7's.
        absent_grouping = _must_block(_a_grouping_collection())
        _must_block(absent_grouping["work_item"])["grouping"] = {
            "carrier": "none",
            "absent_reason": "the tracker has nowhere to put it",
        }
        _unscope_contract(absent_grouping)
        stopped = None
        try:
            with open_surface(SURFACE) as handle:
                _resolve(absent_grouping, EXAMPLES, surface_facts(handle.read()), False)
        except ConfigError as error:
            stopped = str(error)
        check(
            "the gate's check with the facet absent is refused, quoting the project's reason",
            stopped is not None and "nowhere to put it" in stopped,
            str(stopped),
        )
        gateless = _must_block(_a_grouping_collection())
        gateless["readiness"] = [
            entry for entry in must_blocks(_get(gateless, "readiness"))
            if entry.get("check") not in (IN_GROUPING_CHECK, GROUPING_REF_CHECK)
        ]
        check(
            "a carried facet the gate does not read is a configuration, not a refusal",
            _refused(gateless) is None,
            f"refused on {_refused(gateless)!r}",
        )
        # ⚠️ The green side of the absent case, verified by disabling the arm
        # above rather than asserted around it: with both checks dropped as well,
        # `carrier: none` loads, is reported as an absence, and the lookup stops
        # with the project's own reason instead of answering with a grouping.
        stated_absent = _must_block(_a_grouping_collection())
        _must_block(stated_absent["work_item"])["grouping"] = {
            "carrier": "none",
            "absent_reason": "the tracker has nowhere to put it",
        }
        stated_absent["readiness"] = [
            entry for entry in must_blocks(_get(stated_absent, "readiness"))
            if entry.get("check") not in (
                IN_GROUPING_CHECK, GROUPING_REF_CHECK)
        ]
        # ⛔ § 33's half of the same absence, and it is the facet working rather
        # than this fixture working around it: a target scoped to a grouping on a
        # project that plans in none has no set to publish, so the shipped file's
        # targets write `none` here exactly as its gate drops the checks above.
        _unscope_targets(stated_absent)
        # ⛔ § 40's half of the same absence, for `_unscope_targets`' reason: an
        # order kept in a grouping the project no longer plans in is refused.
        _unkeep_record(stated_absent)
        # ⛔ § 51's half, for `_unkeep_record`'s reason: a contract kept for a grouping the
        # project no longer plans in is refused.
        _unscope_contract(stated_absent)
        loaded_absent = _refused(stated_absent)
        check(
            "a project that plans in no grouping is a configuration, not a refusal",
            loaded_absent is None,
            f"refused on {loaded_absent!r}",
        )
        if loaded_absent is None:
            with open_surface(SURFACE) as handle:
                shape = surface_facts(handle.read())
            reported = _resolve(stated_absent, EXAMPLES, shape, False)
            check(
                "and it is reported as an absence rather than left to be discovered",
                any("grouping" in line for line in reported.unavailable()),
                str(reported.unavailable()),
            )
            no_answer = None
            try:
                reported.grouping()
            except ConfigError as error:
                no_answer = str(error)
            check(
                "and the lookup stops with that reason rather than answering",
                no_answer is not None and "nowhere to put it" in no_answer,
                str(no_answer),
            )
        # ⛔ The same absence in the **collection** form, which the arm above does
        # not reach: `unavailable()`'s facet loop compares the one absolute path
        # `work_item.grouping.carrier`, and the collection form's distinguishing
        # feature is not having it. ⚠️ Measured reporting nothing at all for a
        # collection whose every entry was absent — the facet gone from the
        # report while the configuration stated it, which is the reading a
        # stated absence exists to be told apart from.
        all_absent = _must_block(_a_grouping_collection())
        absent_names = list(as_block(_get(all_absent, GROUPING_KEY)))
        for name in absent_names:
            got_block(all_absent, GROUPING_KEY)[name] = {
                "carrier": "none",
                "absent_reason": f"nothing is planned into {name} here.",
            }
        got_list(all_absent, "readiness")[:] = [
            entry for entry in must_blocks(_get(all_absent, "readiness"))
            if entry.get("check") not in (IN_GROUPING_CHECK, GROUPING_REF_CHECK)
        ]
        _unscope_targets(all_absent)
        _unkeep_record(all_absent)
        _unscope_contract(all_absent)
        refused_all_absent = _refused(all_absent)
        check(
            "a collection whose every grouping is absent is a configuration, not a refusal",
            refused_all_absent is None,
            f"refused on {refused_all_absent!r}",
        )
        if refused_all_absent is None:
            with open_surface(SURFACE) as handle:
                shape = surface_facts(handle.read())
            told = _resolve(all_absent, EXAMPLES, shape, False).unavailable()
            check(
                "and every absent grouping is named in the report, not left as silence",
                all(any(repr(name) in line for line in told) for name in absent_names),
                str([line for line in told if "grouping" in line]),
            )
        # ⛔ The facet unset at all, which is the misconfiguration the absent case
        # exists to be told apart from -- refused naming the carrier, since that
        # is the key an adopter writes.
        unset = _a_valid_example()
        got_block(unset, "work_item").pop("grouping", None)
        broken = _refused(unset)
        check(
            "an unset facet is refused, with the key named",
            broken == f"{GROUPING_KEY}.carrier",
            f"reported {broken!r}",
        )
        # ⚠️ And the keys a grouping may carry are read from the surface rather
        # than from here: emptied, the shipped collection is refused on its own
        # first key instead of being accepted whatever it says. ⛔ The direction
        # that matters is this one -- a derivation replaced by a literal of the
        # same contents is caught by the comparison in `MARKED_ABSENT_CAPABLE`'s
        # sibling arms, and an emptied derivation reads as permissive otherwise.
        blind = surface.copy()
        blind["declared"] = {
            path for path in surface["declared"]
            if not path.startswith(f"{GROUPING_KEY}.")
        }
        unread = _refused(_must_block(_a_grouping_collection()), facts=blind)
        check(
            "the keys a grouping carries are read from the surface, not from here",
            unread is not None and unread.startswith(f"{GROUPING_KEY}.{named[0]}."),
            f"reported {unread!r}",
        )

    print("\n§ 27, who holds a role -- looked up, and never asked of the shell:")
    class _LookupExtra(TypedDict, total=False):
        key: str
        field: str
        label_prefix: str
        carrier: str

    lookups: list[tuple[str, str, Value, _LookupExtra, str]] = [
        ("an entry that is the identity itself",
         PLANTED_ROLE, {PLANTED_ROLE: PLANTED_IDENTITY}, {},
         f"identity {PLANTED_IDENTITY}"),
        ("an entry that is a block, read under `key`",
         PLANTED_ROLE,
         {PLANTED_ROLE: {"handle": PLANTED_IDENTITY, "field": "another one entirely"}},
         {},
         f"identity {PLANTED_IDENTITY}"),
        # ⛔ The two readings no example ships under, which is why they are
        # exercised here: § 27 names the reader's own suite as what holds them,
        # so an arm missing here leaves a reading nothing reaches at all.
        ("the field reading, whose entry is the value expected in that field",
         PLANTED_ROLE,
         {PLANTED_ROLE: {"field": PLANTED_IDENTITY, "handle": "another one entirely"}},
         {"key": "field", "field": "Owner"},
         f"identity {PLANTED_IDENTITY}"),
        ("the label reading, whose entry is the value behind the axis's prefix",
         PLANTED_ROLE, {PLANTED_ROLE: PLANTED_IDENTITY},
         {"key": "label", "label_prefix": "W:"},
         f"identity {PLANTED_IDENTITY}"),
        # ⛔ And the four refusals, each of which is a place a lookup could have
        # answered with whoever is running instead. ⚠️ The key named is the one a
        # person can act on: the facet for an absence, the pointer for a map
        # that did not open or did not parse, and `key` for an entry carrying
        # nothing of the kind the comparison needs.
        ("a role the map does not name",
         "a role nobody holds", {PLANTED_ROLE: PLANTED_IDENTITY}, {},
         "stop people.source"),
        ("an entry carrying nothing under `key`",
         PLANTED_ROLE, {PLANTED_ROLE: {"field": PLANTED_IDENTITY}}, {},
         "stop people.key"),
        # ⛔ Both collection shapes, because they reach the stop by different
        # routes -- one is the entry itself, the other sits under `key` -- and
        # the reading that answers for either of them answers with its own repr.
        # ⚠️ Found by probing this change rather than by reading it: a role two
        # people hold answered `['one', 'another']`, which is a plausible
        # identity and a wrong verdict rather than a refusal.
        ("an entry that is a list of identities",
         PLANTED_ROLE, {PLANTED_ROLE: [PLANTED_IDENTITY, "another one entirely"]}, {},
         "stop people.source"),
        ("an entry whose `key` holds a block rather than an identity",
         PLANTED_ROLE, {PLANTED_ROLE: {"handle": {"login": PLANTED_IDENTITY}}}, {},
         "stop people.source"),
        ("a map that read as prose rather than as a mapping",
         PLANTED_ROLE, "a document with a table in it", {},
         "stop people.source"),
        ("a project that carries no map at all",
         PLANTED_ROLE, {PLANTED_ROLE: PLANTED_IDENTITY}, {"carrier": "none"},
         "stop people.carrier"),
    ]
    for label, role, people_map, extra, wanted in lookups:
        answered = _looked_up(role, people_map, **extra)

        check(
            f"{label} answers `{wanted}`",
            answered == wanted,
            f"answered {answered!r}",
        )
    # ⛔ The pointer that does not resolve, which is its own arm because the
    # map is **absent** rather than malformed: § 19's absent-against-unreadable
    # split, and the direction that costs is a missing file read as a map with
    # nobody in it.
    missing = _looked_up(PLANTED_ROLE, {PLANTED_ROLE: PLANTED_IDENTITY}, written=False)
    check(
        "a pointer that does not open is a stop naming the pointer",
        missing == "stop people.source",
        f"answered {missing!r}",
    )
    # ⛔ The one assertion the arms above cannot make between them: that the
    # answer is the map's and not the running user's. A lookup that fell back
    # would answer *something* for a role the map does not name, and the arm
    # for that case reads `stop` -- but a lookup that preferred the shell would
    # also pass it, having found an entry. So the map is written with an
    # identity and the environment with a different one, and the answer has to
    # be the map's.
    shell = dict(os.environ)
    try:
        for name in ("USER", "LOGNAME", "GITHUB_ACTOR"):
            os.environ[name] = "whoever-is-running-this"
        answered_role = _looked_up(PLANTED_ROLE, {PLANTED_ROLE: PLANTED_IDENTITY})
    finally:
        os.environ.clear()
        os.environ.update(shell)
    check(
        "the identity is the map's, with the shell naming somebody else",
        answered_role == f"identity {PLANTED_IDENTITY}",
        f"answered {answered_role!r}",
    )

    # § 7's routes. ⛔ Every arm reads the whole answer: the failure this facet
    # exists against is a route that quietly lands on the loop's own leg, which
    # is an ordinary-looking answer rather than an error.
    check(
        "every kind § 7 allows a route but the person has a place its carrier is read at",
        sorted(vocabulary(facts, f"{ROUTES_KEY}.kind", "a routed carrier's kind"))
        == sorted([*ROUTE_PLACES, PERSON_KIND]),
        f"the surface allows {vocabulary(facts, f'{ROUTES_KEY}.kind', 'kind')!r}",
    )
    # ⛔ The person's route, read whole: an answer of `loop` here is the planted
    # violation the route exists against -- an item the person writes by hand
    # handed to the implementing leg -- and it reddens this arm.
    by_hand: Block = {"label": PLANTED_ROUTE_LABEL, "kind": PERSON_KIND}
    person_cases: list[tuple[str, list[Value], str]] = [
        ("an item a label routes to the person is the person's, never the loop's",
         [by_hand], f"{PERSON_KIND} None None"),
        ("a route to the person beside a carrier's route for the same item is a stop",
         [by_hand, {"label": "another label", "carrier": "another", "kind": "skill"}],
         f"stop {ROUTES_KEY}"),
    ]
    for label, routes, wanted in person_cases:
        answered = _routed(routes, [PLANTED_ROUTE_LABEL, "another label"], written=False)
        check(label, answered == wanted, f"answered {answered!r}")
    design: Block = {"label": PLANTED_ROUTE_LABEL, "carrier": PLANTED_CARRIER, "kind": "skill"}
    route_cases: list[tuple[str, list[Value], list[str | _Held], bool, str]] = [
        ("an item no route matches enters the loop's own leg",
         [design], ["another label"], True, "loop"),
        ("an item a label routes is handed to that carrier",
         [design], [PLANTED_ROUTE_LABEL, "another label"], True,
         f"skill {PLANTED_CARRIER} True"),
        ("a command carrier is read where a command sits",
         [{**design, "kind": "command"}], [PLANTED_ROUTE_LABEL], True,
         f"command {PLANTED_CARRIER} True"),
        ("a routed carrier that is not there is a stop naming it",
         [design], [PLANTED_ROUTE_LABEL], False, f"stop {ROUTES_KEY}[0].carrier"),
        ("a namespaced carrier is unestablished rather than present",
         [{**design, "carrier": f"a-plugin:{PLANTED_CARRIER}"}], [PLANTED_ROUTE_LABEL],
         False, f"skill a-plugin:{PLANTED_CARRIER} unestablished"),
        ("two routes naming different carriers are a stop",
         [design, {"label": "another label", "carrier": "another", "kind": "skill"}],
         [PLANTED_ROUTE_LABEL, "another label"], True, f"stop {ROUTES_KEY}"),
        ("a type routes an item carrying it under its label prefix",
         [{"type": PLANTED_ROUTE_TYPE, "carrier": PLANTED_CARRIER, "kind": "skill"}],
         # the item's type label, under whatever prefix the example states
         [TYPE_LABEL_HELD], True,
         f"skill {PLANTED_CARRIER} True"),
        ("a bare type word is not the prefixed label a type is carried as",
         [{"type": PLANTED_ROUTE_TYPE, "carrier": PLANTED_CARRIER, "kind": "skill"}],
         [PLANTED_ROUTE_TYPE], True, "loop"),
        ("a null label beside a type routes on the type and never on its text",
         [{"label": None, "type": PLANTED_ROUTE_TYPE, "carrier": PLANTED_CARRIER,
           "kind": "skill"}], ["None"], True, "loop"),
    ]
    for label, routes, route_values, written, wanted in route_cases:
        answered = _routed(routes, route_values, written=written)
        check(label, answered == wanted, f"answered {answered!r}")
    braced = _routed([design], [PLANTED_ROUTE_LABEL], root_name="a{root}")
    check("a skills root spelling a brace still resolves its carrier",
          braced == f"skill {PLANTED_CARRIER} True", f"answered {braced!r}")

    # § 28's layer. ⛔ The answering arm first, and it reads the value: every
    # refusal below is sound only if the facet resolves at all, and a reader that
    # resolved nothing would pass each of them while leaving a project unable to
    # measure a day.
    class _PrivateExtra(TypedDict, total=False):
        read: str
        written: bool
        valued: Block

    one = MARKED_PRIVATE[0]
    private_cases: list[tuple[str, list[str], Value, _PrivateExtra, str]] = [
        ("a listed key answered by the layer", [one], {one: PLANTED_PRIVATE_VALUE}, {},
         f"value {PLANTED_PRIVATE_VALUE!r}"),
        # ⛔ Several keys at once, read one at a time, and ⛔ **each given a value
        # of its own**: the file is opened once and held, so this is the arm that
        # catches a read answering from whatever was asked for first. ⚠️ Written
        # with one value for both at first, where it caught nothing -- an answer
        # for the wrong key was byte-identical to an answer for the right one,
        # and returning `self.private_keys[0]`'s value for every key survived
        # the whole suite.
        ("a second listed key answered with its own value from the same file",
         MARKED_PRIVATE[:2],
         {path: f"{PLANTED_PRIVATE_VALUE}-{index}"
          for index, path in enumerate(MARKED_PRIVATE[:2])},
         {"read": MARKED_PRIVATE[1]}, f"value {PLANTED_PRIVATE_VALUE + '-1'!r}"),
        # ⛔ And the refusals, each a place the read could have answered with
        # nothing instead. ⚠️ The key named is the one a person can act on: the
        # pointer where the file is the problem, the list where the statement in
        # the tracked file is, and the colliding key itself.
        ("a layer that does not open", [one], {one: PLANTED_PRIVATE_VALUE},
         {"written": False}, f"stop {PRIVATE_SOURCE_PATH}"),
        ("a layer that read as prose rather than as a mapping", [one],
         "a document with a table in it", {}, f"stop {PRIVATE_SOURCE_PATH}"),
        ("a layer omitting a key the list says it supplies", [one],
         {"a.path.this.surface.declares.nowhere": PLANTED_PRIVATE_VALUE}, {},
         f"stop {PRIVATE_SOURCE_PATH}"),
        ("a layer carrying a key the list does not name", [one],
         {one: PLANTED_PRIVATE_VALUE, MARKED_PRIVATE[1]: PLANTED_PRIVATE_VALUE}, {},
         f"stop {PRIVATE_KEYS_PATH}"),
        ("a listed key the surface marks nowhere", ["host.repo"],
         {"host.repo": PLANTED_PRIVATE_VALUE}, {}, f"stop {PRIVATE_KEYS_PATH}"),
        ("a listed key named twice", [one, one], {one: PLANTED_PRIVATE_VALUE}, {},
         f"stop {PRIVATE_KEYS_PATH}"),
        ("a listed key carrying a value in the tracked file as well", [one],
         {one: PLANTED_PRIVATE_VALUE}, {"valued": {one: "a value left in review"}},
         f"stop {one}"),
        # ⛔ The two shapes § 28 forbids the layer itself, each refused by the
        # missing-key arm rather than by a reader that merges trees: a layer
        # written as blocks states none of the paths the list names, and a
        # prefix of one states a different key.
        ("a layer written as nested blocks rather than dotted paths", [one],
         {one.split(".")[0]: {one.split(".", 1)[1]: PLANTED_PRIVATE_VALUE}}, {},
         f"stop {PRIVATE_SOURCE_PATH}"),
        ("a layer carrying a prefix of a listed key", [one],
         {one.rpartition(".")[0]: {}}, {}, f"stop {PRIVATE_SOURCE_PATH}"),
        # ⛔ The arm the first review of this facet produced: carrying a listed
        # key is not answering it, so a layer holding one with nothing under it
        # is refused rather than resolved to that nothing. ⚠️ Both shapes of
        # nothing, because the gate that was missing asked about presence and
        # either would have passed it -- and `day_log.attribute_to` answered
        # null is every committer read as the log's owner.
        ("a listed key the layer carries with null under it", [one], {one: None}, {},
         f"stop {PRIVATE_SOURCE_PATH}"),
        ("a listed key the layer carries as an empty list", [one], {one: []}, {},
         f"stop {PRIVATE_SOURCE_PATH}"),
        ("a layer that read as an empty mapping", [one], {}, {},
         f"stop {PRIVATE_SOURCE_PATH}"),
    ]
    for label, listed, layer_values, private_extra, wanted in private_cases:
        answered = _resolved_privately(listed, layer_values, **private_extra)

        check(f"{label} answers `{wanted}`", answered == wanted, f"answered {answered!r}")

    # ⛔ A read of a block holding a listed key, which is the one shape `get`'s
    # own interception cannot answer: the tracked file's block comes back with
    # every listed key under it empty, and nothing says so. ⚠️ Reproduced on the
    # shipped example before the refusal existed -- `day_log.evidence` answered
    # six keys resolved to nothing.
    block = MARKED_PRIVATE[0].rpartition(".")[0]
    blocked = _resolved_privately(
        [MARKED_PRIVATE[0]], {MARKED_PRIVATE[0]: PLANTED_PRIVATE_VALUE},
        read=block,
    )
    check(
        f"a read of `{block}`, which holds a listed key, is refused naming the block",
        blocked == f"stop {block}",
        f"answered {blocked!r}",
    )

    # ⛔ And what the report says about a project carrying the layer: the key
    # named where it sits, no value anywhere, and the pointer stated once. ⚠️ The
    # second statement is what this arm is for -- a summary beside the
    # configuration carried the reader's spelling of each path while the block
    # carried the project's.
    reported = _reported_privately([MARKED_PRIVATE[0]])
    for label, holds in (
        ("names the listed key where it sits", reported["marked"]),
        ("puts no value in the report", not reported["valued"]),
        ("states the pointer once, in the project's own block", reported["once"]),
    ):
        check(f"a report of a project carrying the layer {label}", bool(holds), f"{reported!r}")

    # § 28's named blocks. ⛔ The answering arms first and each reads a value the
    # layer alone holds, for the reason the key arms above do: every refusal
    # below is sound only if a project moving a facet out still runs its role.
    def row(path: str, reason: str = "a repository rule bars this tooling") -> Block:
        return {"block": path, "reason": reason}

    day = _must_block(_a_valid_example()["day_log"])
    planted_day = {**copy.deepcopy(day), "round_to": 0.25}
    no_start = {k: v for k, v in copy.deepcopy(day).items() if k != "day_start"}
    bad_ties = {**copy.deepcopy(day), "round_ties": "sideways"}
    three = [row("day_log"), row("carriers.day_log"), row("language.artifacts.day_log")]
    block_cases: list[tuple[str, Callable[[], object], str]] = [
        ("the day log's facet named as a block, answered from the layer",
         lambda: _moved_blocks([row("day_log")], values={"day_log": planted_day},
                               read="day_log.round_to"), "value 0.25"),
        ("all three marked blocks named, the carrier answered from the layer",
         lambda: _moved_blocks(three, read="carriers.day_log"), "value 'skill'"),
        ("all three marked blocks named, the artifact's language answered from the layer",
         lambda: _moved_blocks(three, read="language.artifacts.day_log.register"),
         "value 'technical'"),
        # ⛔ One resolver: a block in the layer is held to the same rules as the
        # same block in the tracked file -- its defaults land, its alternations
        # refuse.
        ("a named block's marked default, applied to the layer's block",
         lambda: _moved_blocks([row("day_log")], values={"day_log": no_start},
                               read="day_log.day_start"), "value '05:00'"),
        ("a named block holding a value outside its alternation",
         lambda: _moved_blocks([row("day_log")], values={"day_log": bad_ties}),
         "stop day_log.round_ties"),
        # ⛔ The bound, in both directions: a block the surface does not mark, and
        # a block left in the tracked file as well.
        ("a block the surface marks nowhere",
         lambda: _moved_blocks([row("statuses")]), f"stop {PRIVATE_BLOCKS_PATH}[0].block"),
        ("a block stated in the tracked file as well",
         lambda: _moved_blocks([row("day_log")], keep=("day_log",)), "stop day_log"),
        ("a row with no reason",
         lambda: _moved_blocks([row("day_log", reason="  ")]),
         f"stop {PRIVATE_BLOCKS_PATH}[0].reason"),
        ("a row carrying a key beside `block` and `reason`",
         lambda: _moved_blocks([{**row("day_log"), "until": "later"}]),
         f"stop {PRIVATE_BLOCKS_PATH}[0]"),
        ("one block named twice",
         lambda: _moved_blocks([row("day_log"), row("day_log")]),
         f"stop {PRIVATE_BLOCKS_PATH}[1].block"),
        ("a listed key inside a named block",
         lambda: _moved_blocks([row("day_log")], keys=["day_log.attribute_to"]),
         f"stop {PRIVATE_BLOCKS_PATH}[0].block"),
        ("blocks named under a stated absence",
         lambda: _moved_blocks([row("day_log")], carrier=PRIVATE_NONE),
         f"stop {PRIVATE_BLOCKS_PATH}"),
        # ⛔ And the layer, each place it could have answered with nothing.
        ("a layer that does not open, with a block named",
         lambda: _moved_blocks([row("day_log")], written=False), f"stop {PRIVATE_SOURCE_PATH}"),
        ("a layer carrying no entry for a named block",
         lambda: _moved_blocks([row("day_log")], values={"carriers.day_log": "skill"}),
         f"stop {PRIVATE_SOURCE_PATH}"),
        ("a layer carrying a named block with nothing under it",
         lambda: _moved_blocks([row("day_log")], values={"day_log": None}),
         f"stop {PRIVATE_SOURCE_PATH}"),
        # ⚠️ A listed key beside a named block, read lazily from the same file:
        # the block's entry is the one unlisted key that file may carry.
        ("a listed key read from a file that also carries a named block",
         lambda: _moved_blocks(
             [row("day_log")], keys=["ordering.record.dir"],
             values={"day_log": day, "ordering.record.dir": PLANTED_PRIVATE_VALUE},
             read="ordering.record.dir"),
         f"value {PLANTED_PRIVATE_VALUE!r}"),
    ]
    for label, call, wanted in block_cases:
        block_answer = call()
        check(f"{label} answers `{wanted}`", block_answer == wanted,
              f"answered {block_answer!r}")

    moved_report = _moved_blocks([row("day_log")], values={"day_log": planted_day}, report=True)
    rendered = json.dumps(moved_report)
    check(
        "a report of a project naming a block shows the block as the marker and no value",
        isinstance(moved_report, dict)
        and as_block(moved_report["config"]).get("day_log") == f"<private: {PRIVATE_SOURCE_PATH}>"
        and "0.25" not in rendered,
        f"{rendered[:300]!r}",
    )

    # ⛔ The two halves of the statement, each refused on its own: a key written
    # empty satisfies the conditional marker's presence test, so neither arm is
    # the marker's and both are the reader's.
    private_blocks: list[tuple[str, Block, str]] = [
        ("a pointer with no list", {"carrier": PRIVATE_FILE, "source": PLANTED_PRIVATE_FILE},
         PRIVATE_KEYS_PATH),
        # ⛔ The list written **empty**, which is a different arm from the list
        # absent and from the list null: those two are refused by the conditional
        # marker's presence test, and this one is the reader's own. ⚠️ Measured
        # missing: dropping `or not listed` from the rule left the whole suite
        # green with a pointer supplying nothing.
        ("a list written as an empty list",
         {"carrier": PRIVATE_FILE, "source": PLANTED_PRIVATE_FILE, "keys": []},
         PRIVATE_KEYS_PATH),
        ("a list with no pointer",
         {"carrier": PRIVATE_FILE, "source": "   ", "keys": [MARKED_PRIVATE[0]]},
         PRIVATE_SOURCE_PATH),
        ("a list carried beside a stated absence",
         {"carrier": PRIVATE_NONE, "absent_reason": "nothing here is private",
          "keys": [MARKED_PRIVATE[0]]},
         PRIVATE_KEYS_PATH),
    ]
    for label, stated_private, at in private_blocks:
        data = _a_valid_example()
        _with(data, MARKED_PRIVATE[0], None)
        data[PRIVATE_KEY] = stated_private
        reported = _refused(data)
        check(
            f"{label} is refused, naming `{at}`",
            reported == at,
            f"reported {reported!r}",
        )

    # ⛔ A conditionally required key resolved privately, which is the one arm
    # that proves the list is read *before* requiredness: § 9's archive address
    # is required under the kind that reads an archive, and a project moving it
    # out writes it nowhere the tracked file can be refused for.
    archived = _example_meeting(CHAT_KIND_PATH, "telegram_export")
    check(
        "an example reads an archive, so the conditional key is exercised",
        archived is not None,
    )
    if archived is not None:
        address = f"{CHAT_BLOCK}.path"
        _without(archived, address)
        archived[PRIVATE_KEY] = {
            "carrier": PRIVATE_FILE,
            "source": PLANTED_PRIVATE_FILE,
            "keys": [address],
        }
        reported = _refused(archived)
        check(
            "a conditionally required key named in the list is not refused as missing",
            reported is None,
            f"reported {reported!r}",
        )

    # ⛔ The marker refused where it would mark a rule rather than a value, which
    # is the arm that keeps § 28's list from being the route by which a carrier,
    # a kind or the facet's own pointer leaves review. ⚠️ Planted as a fence
    # appended to the real surface rather than as an edit to a line of it: the
    # refusal has to fire on the mark and not on a surface that lost a marker
    # class, and a synthesised surface of its own would be refused for the
    # second reason while looking like the first.
    for label, fence, key in (
        ("a carrier", "a_facet:\n  carrier: a-kind | none  # private", "a_facet.carrier"),
        ("a kind", "a_facet:\n  kind: a-kind | none  # private", "a_facet.kind"),
        (
            "this facet's own pointer",
            f'{PRIVATE_KEY}:\n  source: "a-path"  # private',
            PRIVATE_SOURCE_PATH,
        ),
    ):
        with open_surface(SURFACE) as handle:
            marked = f"{handle.read()}\n```yaml\n{fence}\n```\n"
        try:
            surface_facts(marked)
            reported = None
        except ConfigError as error:
            reported = error.key
        check(
            f"`# private` on {label} is refused, naming `{key}`",
            reported == key,
            f"reported {reported!r}",
        )
    # ⛔ The block mark refused on the same three, for the same reason: a block
    # is how a whole facet leaves review, so a carrier, a kind or § 28's own
    # block carrying one is the route the mark was bounded against.
    for label, fence, key in (
        ("a carrier", "a_facet:\n  carrier: a-kind | none  # private_block", "a_facet.carrier"),
        ("a kind", "a_facet:\n  kind: a-kind | none  # private_block", "a_facet.kind"),
        ("this facet's own block", f"{PRIVATE_KEY}:  # private_block\n  carrier: file",
         PRIVATE_KEY),
    ):
        with open_surface(SURFACE) as handle:
            marked = f"{handle.read()}\n```yaml\n{fence}\n```\n"
        try:
            surface_facts(marked)
            reported = None
        except ConfigError as error:
            reported = error.key
        check(
            f"`# private_block` on {label} is refused, naming `{key}`",
            reported == key,
            f"reported {reported!r}",
        )

    print("\n§ 6, what a commit may contain on a given branch:")
    docs_only: Block = {"branches": ["release/*"], "paths": ["docs/*", "*.md"]}
    stops: list[Value] = [{**docs_only, "otherwise": "stop"}]
    drops: list[Value] = [{**docs_only, "otherwise": "leave_out"}]
    mixed = ["docs/notes.md", "app/main.py"]
    for label, paths, branch, rules, rule_wanted in (
        ("a project stating no rule", mixed, "release/1.2", None,
         (UNRULED, mixed, [])),
        ("a branch no rule matches", mixed, "feature/7-x", stops,
         (UNRULED, mixed, [])),
        ("a commit wholly admitted on a ruled branch", ["docs/notes.md", "README.md"],
         "release/1.2", stops, (ADMITTED, ["docs/notes.md", "README.md"], [])),
        ("a refused path under `stop`", mixed, "release/1.2", stops,
         (STOPPED, [], ["app/main.py"])),
        ("a refused path under `leave_out`", mixed, "release/1.2", drops,
         (LEFT_OUT, ["docs/notes.md"], ["app/main.py"])),
        ("a `leave_out` that admits nothing", ["app/main.py"], "release/1.2", drops,
         (LEFT_OUT, [], ["app/main.py"])),
        # ⛔ Every matching rule applies, so a second rule can only narrow: the
        # README is admitted by the first and refused by the second.
        ("two rules matching one branch", ["docs/notes.md", "README.md"], "release/1.2",
         drops + [{"branches": ["release/1.*"], "paths": ["docs/*"],
                   "otherwise": "leave_out"}],
         (LEFT_OUT, ["docs/notes.md"], ["README.md"])),
        ("a `stop` among matching rules wins over a `leave_out`", mixed, "release/1.2",
         drops + [{"branches": ["*"], "paths": ["docs/*"], "otherwise": "stop"}],
         (STOPPED, [], ["app/main.py"])),
        ("a refused path named twice is named once", mixed + ["app/main.py"],
         "release/1.2", drops, (LEFT_OUT, ["docs/notes.md"], ["app/main.py"])),
    ):
        answer = _rule_on(paths, branch, rules)
        rule_got = (answer["verdict"], answer["commit"], answer["left_out"])
        check(f"{label} answers `{rule_wanted[0]}`", rule_got == rule_wanted,
              f"answered {rule_got!r}")
    # The answer read whole: the first commit, whether it is pushed, the commit
    # after it that never is, what was left out, and the change's own push.
    keeps: list[Value] = [{**docs_only, "otherwise": "commit_local"}]
    never: list[Value] = [{"branches": ["main"], "push": "never"}]
    for label, paths, branch, rules, ahead, push_wanted in (
        ("a document and a code file under `commit_local`", mixed, "release/1.2",
         keeps, [], (KEPT_LOCAL, ["docs/notes.md"], True, ["app/main.py"], [], True)),
        ("only code under `commit_local`", ["app/main.py"], "release/1.2", keeps, [],
         (KEPT_LOCAL, ["app/main.py"], False, [], [], True)),
        ("only documents under `commit_local`", ["docs/notes.md"], "release/1.2",
         keeps, [], (ADMITTED, ["docs/notes.md"], True, [], [], True)),
        # ⛔ A push publishes the branch's history, so a document pushed over an
        # earlier kept commit would publish the code in it.
        ("a document over a kept commit", ["docs/notes.md"], "release/1.2", keeps,
         ["app/main.py"], (ADMITTED, ["docs/notes.md"], False, [], [], True)),
        ("both kinds over a kept commit", mixed, "release/1.2", keeps,
         ["app/main.py"], (KEPT_LOCAL, mixed, False, [], [], True)),
        ("a document over an unpushed document", ["README.md"], "release/1.2", keeps,
         ["docs/notes.md"], (ADMITTED, ["README.md"], True, [], [], True)),
        ("a rule naming no paths under `push: never`", mixed, "main", never, None,
         (ADMITTED, mixed, False, [], [], False)),
        ("`push: never` beside a `leave_out`", mixed, "main",
         never + [{"branches": ["main"], "paths": ["docs/*"], "otherwise": "leave_out"}],
         None, (LEFT_OUT, ["docs/notes.md"], False, [], ["app/main.py"], False)),
        ("`push: never` beside a `commit_local`", mixed, "main",
         never + [{"branches": ["main"], "paths": ["docs/*"],
                   "otherwise": "commit_local"}],
         [], (KEPT_LOCAL, mixed, False, [], [], False)),
        ("a path refused by a `leave_out` and a `commit_local`", mixed, "release/1.2",
         keeps + drops, [], (LEFT_OUT, ["docs/notes.md"], True, [], ["app/main.py"],
                             True)),
        ("a stop over a kept path", mixed, "release/1.2", keeps + stops, [],
         (STOPPED, [], False, [], ["app/main.py"], False)),
        ("an unruled branch", mixed, "feature/7-x", keeps, None,
         (UNRULED, mixed, True, [], [], True)),
    ):
        answer = _rule_on(paths, branch, rules, ahead)
        push_got = (answer["verdict"], answer["commit"], answer["push"], answer["local"],
               answer["left_out"], answer["push_for_review"])
        check(f"{label} answers {push_wanted!r}", push_got == push_wanted,
              f"answered {push_got!r}")

    split = _rule_on(mixed, "release/1.2", keeps, [])
    check("and the split names the commit that is never pushed",
          "never pushed" in as_text(split["why"]) and "app/main.py" in as_text(split["why"]),
          as_text(split["why"]))
    held_push = _rule_on(["docs/notes.md"], "release/1.2", keeps, ["app/main.py"])
    check("and a push held by an unpushed commit says why",
          "would publish it" in as_text(held_push["why"]), as_text(held_push["why"]))
    try:
        _rule_on(mixed, "release/1.2", keeps)
        reported = None
    except ConfigError as error:
        reported = error.key
    check("a `commit_local` branch asked with no `--ahead` stops rather than pushing",
          reported == BRANCH_RULES_PATH, f"reported {reported!r}")
    left = _rule_on(["app/main.py"], "release/1.2", drops)
    check("and the reason says nothing is left to commit",
          "no commit is made" in as_text(left["why"]), as_text(left["why"]))
    check("an unruled answer says so rather than admitting",
          "as it does today" in as_text(_rule_on(mixed, "main", stops)["why"]))
    for label, paths, branch in (
        ("a decision handed no staged path", [], "release/1.2"),
        ("a decision handed no branch", mixed, "  "),
        ("a decision handed an absolute path", ["/etc/x.md"], "release/1.2"),
    ):
        try:
            _rule_on(paths, branch, stops)
            reported = None
        except ConfigError as error:
            reported = error.key
        check(f"{label} stops, naming `{BRANCH_RULES_PATH}`",
              reported == BRANCH_RULES_PATH, f"reported {reported!r}")
    # ⛔ Every committing role asks before its commit, read off the carriers the
    # skills declare against the roles § 6's block gives a staging entry to.
    with open_surface(SURFACE) as handle:
        committing = sorted({
            path.split(".")[2] for path in surface_facts(handle.read())["declared"]
            if path.startswith("commit.staging.")
        })
    asking = {}
    for name in sorted(os.listdir(SHIPPED_SKILLS)):
        if not os.path.isfile(os.path.join(SHIPPED_SKILLS, name, SKILL_FILE)):
            continue
        role_key = role_declaration(os.path.join(SHIPPED_SKILLS, name))
        if role_key:
            asking[role_key] = role_text(os.path.join(SHIPPED_SKILLS, name))
    check("the surface names some committing role, so what follows asserts something",
          bool(committing))
    for role in committing:
        check(f"the `{role}` carrier hands `--ahead` with its commit's question",
              "--ahead <" in asking.get(role, ""))
        check(f"the `{role}` carrier asks `{COMMIT_RULE_FLAG}` before its commit",
              COMMIT_RULE_FLAG in asking.get(role, ""),
              "no skill declares that carrier" if role not in asking else "")
    # ⛔ A role's text is its skill file and its references, one level down and no further,
    # planted rather than read off a shipped role so the arms hold whatever the roles carry.
    with tempfile.TemporaryDirectory() as planted_role:
        nested = os.path.join(planted_role, SKILL_REFERENCES, SKILL_REFERENCES)
        os.makedirs(nested)
        probed = f"--ahead <the paths> {COMMIT_RULE_FLAG}"
        declaring = "```yaml\n# carrier: planted\n```\n"
        with open(os.path.join(planted_role, SKILL_FILE), "w", encoding="utf-8") as handle:
            handle.write(declaring)
        with open(os.path.join(planted_role, SKILL_REFERENCES, "moved.md"), "w",
                  encoding="utf-8") as handle:
            handle.write(probed + "\n")
        with open(os.path.join(nested, "below.md"), "w", encoding="utf-8") as handle:
            handle.write("a phrase one level too deep\n")
        check("a probed phrase moved into a reference is still the role's",
              probed in role_text(planted_role))
        check("and the role's declaration is still read off its skill file",
              role_declaration(planted_role) == "planted")
        with open(os.path.join(planted_role, SKILL_REFERENCES, "declares.md"), "w",
                  encoding="utf-8") as handle:
            handle.write("```yaml\n# carrier: quoted\n```\n")
        with open(os.path.join(planted_role, SKILL_FILE), "w", encoding="utf-8") as handle:
            handle.write("A skill file declaring nothing.\n")
        check("a declaration only a reference carries declares nothing",
              role_declaration(planted_role) is None)
        with open(os.path.join(planted_role, SKILL_FILE), "w", encoding="utf-8") as handle:
            handle.write("# carrier: planted\n")
        check("a heading of a declaration's shape, outside a yaml fence, declares nothing",
              role_declaration(planted_role) is None)
        with open(os.path.join(planted_role, SKILL_FILE), "w", encoding="utf-8") as handle:
            handle.write(declaring)
        check("a file under a reference directory's own subdirectory is not the role's",
              "one level too deep" not in role_text(planted_role))
        with open(os.path.join(planted_role, SKILL_REFERENCES, "moved.md"), "w",
                  encoding="utf-8") as handle:
            handle.write("\n")
        check("and the phrase deleted from both is gone from the role",
              probed not in role_text(planted_role))
        os.remove(os.path.join(planted_role, SKILL_FILE))
        try:
            role_text(planted_role)
            refused = False
        except OSError:
            refused = True
        check("a directory with no skill file is no role, and says so", refused)

    print("\n§ 30, which changes never go through the loop -- and never by size:")
    # ⛔ One fixture shape per arm rather than the mixed list throughout, and that
    # is not tidiness: with a kinds-only class in the fixture, every change whose
    # kind nobody has stated answers `ask` -- correctly, since that class could
    # cover it -- so the arms that are about the path rule would never have
    # reached it. Measured: four of them asserted the wrong verdict and the
    # mixed case is asserted on its own below.
    by_path: _ExemptKeys = {"classes": [PLANTED_CLASSES[0]]}
    by_kind: _ExemptKeys = {"classes": [PLANTED_CLASSES[1]]}
    by_both: _ExemptKeys = {"classes": [PLANTED_CLASSES[2]]}
    verdict_cases: list[tuple[str, list[object], str | None, _ExemptKeys, str]] = [
        ("a change wholly inside a paths-only class",
         ["docs/one.md", "README.md"], None, by_path,
         f"{EXEMPT} {EXEMPT_BY_PATH}"),
        # ⛔ § 30's `every` rule and the case the facet exists against: a
        # documentation edit carrying one line of code reads as documentation to
        # every rule that asks *does this touch the docs*.
        ("a change touching an exempt path and a non-exempt one",
         ["docs/one.md", NON_EXEMPT_PATH], None, by_path,
         f"{THROUGH_THE_LOOP} outside {NON_EXEMPT_PATH}"),
        ("a change wholly outside every class",
         [NON_EXEMPT_PATH], None, by_path,
         f"{THROUGH_THE_LOOP} outside {NON_EXEMPT_PATH}"),
        # ⛔ A paths-only class reaches neither `borderline` arm, which § 30
        # states: the verdict is the same under either value.
        ("the same paths-only class under `session`",
         ["docs/one.md"], None, {"classes": [PLANTED_CLASSES[0]], "borderline": "session"},
         f"{EXEMPT} {EXEMPT_BY_PATH}"),
        # The `kinds` half, in both directions over one class. ⚠️ The path here is
        # the non-exempt one on purpose: a kinds-only class states no glob, so
        # the path is not what decides it.
        ("a change whose kind the class covers",
         [NON_EXEMPT_PATH], "tooling", by_kind,
         f"{EXEMPT} {EXEMPT_BY_KIND}"),
        # ⛔ And no `outside` on this one: the kind is what excluded the change,
        # and a class stating no glob leaves a path outside nothing.
        ("a change whose kind the class does not cover",
         [NON_EXEMPT_PATH], "documentation", by_kind,
         THROUGH_THE_LOOP),
        # ⛔ The conjunction, which is the ruling this facet carries: a class
        # stating both facets is narrower than either alone, so a path inside it
        # with a kind outside it is not exempt and a kind inside it with a path
        # outside it is not either.
        ("a change inside a conjunction class on both facets",
         ["tools/measure.py"], "tooling", by_both,
         f"{EXEMPT} {EXEMPT_BY_BOTH}"),
        ("a change inside its paths with a kind the class excludes",
         ["tools/measure.py"], "documentation", by_both,
         THROUGH_THE_LOOP),
        ("a change of its kind with a path the class excludes",
         [NON_EXEMPT_PATH], "tooling", by_both,
         f"{THROUGH_THE_LOOP} outside {NON_EXEMPT_PATH}"),
        # The third verdict, in both directions over `borderline`. ⚠️ The paths
        # have settled their half here: what is missing is the kind, which is
        # exactly the state the facet decides who answers.
        ("a class whose kinds the paths do not settle, under `ask`",
         ["tools/measure.py"], None, by_both,
         f"{ASK} {EXEMPT_BY_BOTH} of the person"),
        ("the same change under `borderline: session`",
         ["tools/measure.py"], None,
         {"classes": [PLANTED_CLASSES[2]], "borderline": "session"},
         f"{ASK} {EXEMPT_BY_BOTH} of the session"),
        # ⛔ The mixed project, which is the arm the single-shape fixtures above
        # cannot state: a plain code change under a project that carries a
        # kinds-only class is **unanswered** rather than through the loop, that
        # class being free to cover it. ⚠️ The permissive reading is not the
        # danger here -- the safe-looking one is, and it silently drops the
        # exemption the project configured.
        ("a change under a project carrying a kinds-only class beside a path one",
         [NON_EXEMPT_PATH], None, {},
         f"{ASK} {EXEMPT_BY_KIND} of the person outside {NON_EXEMPT_PATH}"),
        ("a project stating no class at all",
         ["docs/one.md"], None, {"classes": []},
         THROUGH_THE_LOOP),
        # ⛔ One path named twice is one file, and the first form of this measured
        # a set's size against the list's -- so a duplicate read as a path missing
        # and turned an exemption into a question put to a person. Found by review.
        ("a change naming one exempt path twice",
         ["docs/one.md", "docs/one.md"], None, by_path,
         f"{EXEMPT} {EXEMPT_BY_PATH}"),
        ("and the duplicate is not reported back as two paths",
         ["docs/one.md", NON_EXEMPT_PATH, NON_EXEMPT_PATH], None, by_path,
         f"{THROUGH_THE_LOOP} outside {NON_EXEMPT_PATH}"),
        # ⛔ The stop, which is the one answer an empty list may not get: a
        # class's `paths` are matched against every changed path and meet that
        # vacuously when there is nothing to match.
        ("a decision handed no changed path",
         [], None, by_path, f"stop {EXEMPT_CLASSES_PATH}"),
        # ⛔ Refused rather than filtered down to the well-formed members, which
        # answers about a different change than the caller described -- and
        # answers `exempt`. Found by review on this change.
        ("a decision handed a blank among real paths",
         ["docs/one.md", "   "], None, by_path, f"stop {EXEMPT_CLASSES_PATH}"),
        ("a decision handed something that is not a path at all",
         ["docs/one.md", 17], None, by_path, f"stop {EXEMPT_CLASSES_PATH}"),
        # ⛔ § 30 states the glob is matched against the repository-relative path,
        # and this is where that precondition is performed. Found by review: under
        # the shipped `*.md` glob an absolute path outside the repository, and one
        # climbing out of it, each answered `exempt`.
        ("a decision handed an absolute path",
         ["/elsewhere/notes.md"], None, by_path, f"stop {EXEMPT_CLASSES_PATH}"),
        ("a decision handed a path climbing out of the tree",
         ["../outside/thing.md"], None, by_path, f"stop {EXEMPT_CLASSES_PATH}"),
        ("a decision handed a path that steps out of the class it is written under",
         ["docs/../app/main.py"], None, by_path, f"stop {EXEMPT_CLASSES_PATH}"),
        # ⛔ And the kind held to the published set at decision time, which is a
        # different act from holding a configuration's kinds: a misspelling
        # answered `through_the_loop`, which is safe, silent, and drops the
        # exemption the project configured. Found by review.
        ("a decision handed a kind the surface does not publish",
         ["docs/one.md"], "behavioural", by_kind, f"stop {EXEMPT_KINDS_PATH}"),
        # § 30's destination, carried on the verdict rather than looked up again
        # by the role that commits -- and in both directions, or an arm that
        # always reported one would pass while reporting the wrong thing.
        ("an exempt change where the project names a branch",
         ["docs/one.md"], None,
         {"classes": [PLANTED_CLASSES[0]], "destination": "release/current"},
         f"{EXEMPT} {EXEMPT_BY_PATH} onto release/current"),
        ("an exempt change where the project leaves it null",
         ["docs/one.md"], None, by_path,
         f"{EXEMPT} {EXEMPT_BY_PATH}"),
    ]
    for label, changed, kind, verdict_extra, wanted in verdict_cases:
        answered = _verdict_on(changed, kind, **verdict_extra)

        check(
            f"{label} answers `{wanted}`",
            answered == wanted,
            f"answered {answered!r}",
        )
    # ⛔ Covered between two classes and inside neither, which is its own reason
    # and was reported as neither: `outside` came back empty and `why` blamed the
    # kind, which had decided nothing. Found by review, and firing for the first
    # configuration anybody writes past one class.
    split_classes: list[Value] = [
        {"name": EXEMPT_BY_PATH, "paths": ["docs/*"]},
        {"name": "tooling paths", "paths": ["tools/*"]},
    ]
    between = _answer_on(["docs/one.md", "tools/measure.py"], classes=split_classes)
    check(
        "a change covered between two classes and inside neither is not exempt",
        between["verdict"] == THROUGH_THE_LOOP and not between["outside"],
        f"answered {between['verdict']!r} outside {between['outside']!r}",
    )
    check(
        "and the reason names the split rather than a facet that decided nothing",
        "no single class covers every changed path" in _text_at(between, "why"),
        f"the reason given was {between['why']!r}",
    )
    # ⛔ The other side of that reason, found by the **second** review of this
    # change and absent from the arms the first one left: the split was read off
    # the union of the classes, so a class covering every changed path while its
    # `kinds` excluded the change was reported as a split too -- naming the paths,
    # which were not the reason. ⚠️ Reproduced against a shipped example before
    # the fixture below, `github-projects.yaml`'s `prose` class answering a
    # `tooling` change to `docs/guide.md` that way.
    for label, paths in (
        ("one class covering every changed path", ["tools/measure.py"]),
        ("the same over two paths inside that one class",
         ["tools/a.py", "tools/b.py"]),
    ):
        excluded = _answer_on(paths, "documentation", **by_both)
        check(
            f"with {label}, the kind that excluded the change is the reason",
            excluded["verdict"] == THROUGH_THE_LOOP
            and "no class covers a change of kind 'documentation'" in _text_at(excluded, "why"),
            f"answered {excluded['verdict']!r} because {excluded['why']!r}",
        )
    # ⚠️ And the arm that keeps the fix from being a deletion: the split reason
    # still has to fire for the shape it was written for, which the two arms
    # above and this one only hold together -- a condition narrowed to nothing
    # would pass both of those while saying the split never happens.
    check(
        "and a genuine split is still reported as one, with the fix in place",
        "no single class covers every changed path" in _text_at(between, "why"),
        f"the reason given was {between['why']!r}",
    )
    # ⛔ `outside` cleared on an exemption, which needed a class list mixing the
    # two shapes to reach at all: exempt by a kinds-only class while a sibling
    # class states paths the change falls outside. Found by review as a path
    # nothing asserted, and the comment beside it argues the case in detail.
    residue = _answer_on([NON_EXEMPT_PATH], "tooling")
    check(
        "an exemption carries no residue, with a sibling class stating paths",
        residue["verdict"] == EXEMPT and residue["outside"] == [],
        f"answered {residue['verdict']!r} outside {residue['outside']!r}",
    )
    # ⛔ The destination on an `ask`, which is trello's own shape -- a kinds-only
    # class, a stated branch and `borderline: session` -- and which no arm reached:
    # the field was replaceable by `None` with the suite green. Found by review.
    pending = _answer_on(
        ["tools/measure.py"], classes=by_kind.get("classes"),
        borderline="session", destination="release/current",
    )
    check(
        "an unanswered class carries the branch an exemption would be committed to",
        pending["verdict"] == ASK and pending["destination"] == "release/current",
        f"answered {pending['verdict']!r} onto {pending['destination']!r}",
    )
    # ⛔ The three fields the rendering above does not read, each of which was
    # replaceable by a constant with the whole suite green. ⚠️ `why` is held on the
    # wording its own comments argue for, because two of those comments record a
    # previous wording that was wrong about which test had run.
    for label, exempt_answer, wanted in (
        ("an exemption says the change is wholly inside the class",
         _answer_on(["docs/one.md"], **by_path), "wholly inside"),
        ("an empty class list says every change goes through the loop",
         _answer_on(["docs/one.md"], classes=[]), "goes through the loop"),
        ("a path outside every class is named as the reason",
         _answer_on([NON_EXEMPT_PATH], **by_path), "outside every class"),
        ("an unanswered kind says the paths exclude the class rather than fit it",
         _answer_on(["tools/measure.py"], **by_both), "exclude none of"),
    ):
        check(
            label,
            wanted in _text_at(exempt_answer, "why"),
            f"the reason given was {exempt_answer['why']!r}",
        )
    carried_change = _answer_on(["docs/one.md", NON_EXEMPT_PATH], "documentation", **by_path)
    check(
        "the answer carries back the change it was asked about, paths and kind",
        carried_change["paths"] == ["docs/one.md", NON_EXEMPT_PATH]
        and carried_change["kind"] == "documentation",
        f"carried {carried_change['paths']!r} and {carried_change['kind']!r}",
    )
    # ⛔ The size axis, asserted on behaviour rather than on the two refused
    # spellings. The procedure markers above hold `max_lines` and
    # `lines_changed`, and a third spelling nobody thought of would get past
    # them -- so what holds § 30's rule is that the same class answers the same
    # way for a one-file change and for a two-hundred-file one. ⚠️ The failure
    # of the other axis is a release whose unticketed tooling work is *larger*
    # than the ticketed product changes beside it.
    one = _verdict_on(["docs/one.md"], **by_path)
    many = _verdict_on(
        [f"docs/page-{index}.md" for index in range(200)], **by_path
    )
    check(
        "a two-hundred-file change inside a class answers as a one-file one does",
        one == many == f"{EXEMPT} {EXEMPT_BY_PATH}",
        f"one answered {one!r} and many answered {many!r}",
    )
    # ⛔ And the inverse, so the arm above cannot pass by answering `exempt` to
    # everything: one path outside the class is enough at either size.
    big_but_outside = _verdict_on(
        [f"docs/page-{index}.md" for index in range(200)] + [NON_EXEMPT_PATH],
        **by_path,
    )
    check(
        "and one non-exempt path among two hundred exempt ones is still not exempt",
        big_but_outside == f"{THROUGH_THE_LOOP} outside {NON_EXEMPT_PATH}",
        f"answered {big_but_outside!r}",
    )
    # ⛔ The invocation itself, which is the one route both new role files
    # instruct a session to take and which **nothing reached**: the dispatch and
    # the no-path refusal were each deletable with the whole suite green. Found by
    # review. ⚠️ Asserted through `main` rather than through the accessor, because
    # what the role files name is the command line.
    for label, argv, wanted_run in (
        ("the invocation prints a verdict for the paths it was handed",
         ["--skills-root", REPO_ROOT, "--no-check-paths", "--exempt-for", "docs/a.md"],
         (0, THROUGH_THE_LOOP)),
        ("a kind with no path to hold it against is refused, not answered",
         ["--skills-root", REPO_ROOT, "--no-check-paths", "--of-kind", "tooling"],
         (1, "")),
    ):
        buffer, failed = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(failed):
            code = main(argv)
        printed = buffer.getvalue()
        check(
            label,
            code == wanted_run[0] and wanted_run[1] in printed,
            f"exited {code} having printed {printed[:120]!r} "
            f"and {failed.getvalue()[:120]!r}",
        )

    # ⛔ The glob rule § 30 states, asserted because `fnmatch` is what performs
    # it: `*` crosses a directory separator here, so a class written `docs/*`
    # covers that subtree whole. A reader that used a path match instead would
    # send every nested file through the loop while this facet reported it exempt
    # -- green on the shallow fixtures above and wrong on any real tree.
    nested = _verdict_on(["docs/deep/under/here.md"], **by_path)
    check(
        "a glob crosses a directory separator, so a nested path is inside the class",
        nested == f"{EXEMPT} {EXEMPT_BY_PATH}",
        f"answered {nested!r}",
    )
    # § 1's two halves, in both directions. A retired key must be refused where a
    # project still writes it, *and* must be gone from the surface -- a key this
    # reader refuses while the surface still asks for it would make every
    # configuration that follows the surface unreadable.
    with open_surface(SURFACE) as handle:
        surface_text = handle.read()
    surface_declared = surface_keys(surface_text)

    # ⛔ The set, not only each entry. Deleting an entry from `RETIRED` used to
    # delete the refusal and the assertion that holds it in one edit, silently
    # green -- so the surface's own statements are what this reader is measured
    # against, in both directions.
    stated_retired = retired_keys(surface_text)
    performed = {path for path, _ in RETIRED}
    check(
        "every retirement the surface states is one this reader refuses",
        stated_retired <= performed,
        f"the surface retires {sorted(stated_retired - performed)}, which this reader accepts",
    )
    check(
        "this reader refuses no key the surface does not state as retired",
        performed <= stated_retired,
        f"it refuses {sorted(performed - stated_retired)}, stated nowhere on the surface",
    )
    # ⛔ And the derivation itself is planted, because the two arms above compare
    # it only against this reader's own list: `retired_keys` replaced by the
    # constant `{"roots.skills", "version"}` left both of them green. Stripping
    # the clauses from the surface is what tells a reader of the surface from a
    # reader of itself.
    stripped = retired_keys(_surface_without_retirements())
    check(
        "those arms are reading the surface, not a copy of their own answer",
        not performed <= stripped,
        "every `# retired:` clause was stripped and the reader's list was still "
        f"satisfied by {sorted(stripped)}, so nothing there reads the surface",
    )

    for path, _ in RETIRED:
        check(
            f"the surface declares no `{path}`",
            path not in surface_declared,
            "the surface still states it, and this reader refuses it",
        )
        # ⛔ Planted through `_place`, which descends into a list where the path
        # crosses one: `done.run` is a key of a list member and nothing can write
        # it at the dotted path itself. The expectation is the path the
        # configuration then carries -- `done[0].run` -- because a refusal that
        # named the surface's spelling would send a reader to a key their file
        # does not contain.
        data = _a_valid_example()
        at = _place(data, path, ".")
        refused_at = _refused(data)
        check(
            f"a configuration still declaring `{path}` is refused, with the key named",
            refused_at == at,
            f"reported {refused_at!r}, expected {at!r}",
        )

    # The procedure-only class, which has no path to be looked up at: what is
    # asserted is that the *name* is refused wherever a configuration puts it,
    # and that the name comes from the surface rather than from this module.
    for name in MARKED_PROCEDURE:
        check(
            f"the surface declares no key named `{name}`",
            all(part != name for path in surface_declared for part in path.split(".")),
            "the surface declares it, and this reader refuses it",
        )
        top = _refused(_a_valid_example_with(name, "off"))
        check(
            f"a configuration declaring `{name}` is refused, with the key named",
            top == name,
            f"reported {top!r}",
        )
        # Nested under a facet, which is where a project reaching for a switch
        # would sooner put it than at the top of the file.
        nested_at = _refused(_a_valid_example_with(f"language.{name}", "off"))
        check(
            f"a `{name}` nested under a facet is refused, with its path named",
            nested_at == f"language.{name}",
            f"reported {nested_at!r}",
        )

    stripped_procedure = surface_facts(_surface_without_procedure())["procedure"]
    check(
        "the procedure arm reads the surface, not a list of this reader's own",
        not stripped_procedure,
        f"the clauses were stripped and the reader still derived {sorted(stripped_procedure)}",
    )
    # ⛔ And the mechanism broken from the other end: with the clause gone the
    # same configuration must **load**. An arm that only asserts the refusal
    # happens passes just as well for a reader that refuses the key on its own
    # authority, which is the shape this class exists not to have.
    if MARKED_PROCEDURE:
        released = _refused(
            _a_valid_example_with(MARKED_PROCEDURE[0], "off"),
            facts=surface_facts(_surface_without_procedure()),
        )
        check(
            "with the clause stripped that same configuration loads",
            released is None,
            f"it was still refused on {released!r}",
        )

        # ⛔ The guard planted in five spellings and not one. A single plant —
        # the colon dropped — left the whole first alternative of the first
        # draft's grammar asserted by nothing, and two spellings slipped
        # between the pair: a space before the colon, which the clause rejected
        # and the guard exempted, and a capitalised keyword, which neither read.
        # Both shipped a marker that states a rule nothing performs, green.
        # ⚠️ `marked` is the expectation and not a verdict shape: one of these
        # must **parse**, which is the direction a guard widened to everything
        # fails in.
        procedure_marker = f"# procedure: {MARKED_PROCEDURE[0]}"
        with open_surface(SURFACE) as handle:
            surface_text = handle.read()
        for label, planted, outcome in (
            ("the colon dropped", f"# procedure {MARKED_PROCEDURE[0]}", "refused"),
            ("a capitalised keyword", f"# Procedure: {MARKED_PROCEDURE[0]}", "refused"),
            ("a dotted path where a bare key belongs",
             f"# procedure: tracker.{MARKED_PROCEDURE[0]}", "refused"),
            ("two keys in one clause",
             f"# procedure: {MARKED_PROCEDURE[0]} history", "refused"),
            ("a space before the colon", f"# procedure : {MARKED_PROCEDURE[0]}", "parsed"),
        ):
            try:
                derived_facts = surface_facts(surface_text.replace(procedure_marker, planted, 1))
                got = "parsed" if MARKED_PROCEDURE[0] in derived_facts["procedure"] else "dropped"
            except ConfigError as error:
                got = "refused" if "procedure marker" in str(error) else f"refused: {error}"
            check(f"{label} is {outcome}", got == outcome, f"was {got}")

        # The same marker written where every marker that hangs on a key is
        # written, which the own-line scan cannot see.
        hung = surface_text.replace(
            "  kind: github                               # required",
            "  kind: github                               # required; procedure: audit_trail",
            1,
        )
        try:
            surface_facts(hung)
            where = None
        except ConfigError as error:
            where = error.key
        check(
            "the procedure marker hung on a key line is refused, with the key named",
            where == "host.kind",
            f"reported {where!r}",
        )

        # ⛔ The green side of the guard, which a grammar reading every line
        # would fail: the clause is read inside a fence and nowhere else, so the
        # same text in the prose beside a block is prose. Without this arm, a
        # guard widened to the whole document reads every sentence of this
        # surface about procedure as a mistyped marker.
        outside = surface_text.replace(
            "## 1. Roots", f"# procedure: planted_outside_a_fence\n\n## 1. Roots", 1
        )
        try:
            loose = surface_facts(outside)["procedure"]
            loose_reported: list[str] | str = sorted(loose)
        except ConfigError as error:
            loose_reported = f"refused: {error}"
        check(
            "the same clause in the prose beside a block is read by nothing",
            loose_reported == sorted(MARKED_PROCEDURE),
            f"derived {loose_reported!r}",
        )

    # § 26's marker, planted the way the four classes above are. ⛔ Each of these
    # is a shape that leaves the surface reading as declaring a port while this
    # reader declares none -- and a surface stating two operation lists with one
    # port declared has one table read for both, which is the refusal § 26 says
    # the parameter exists to keep.
    with open_surface(SURFACE) as handle:
        surface_text = handle.read()

    # The whole class stripped. ⛔ The clause is removed by the reader's own
    # grammar rather than by editing a copy, so a reader that stopped looking
    # would pass this.
    stripped_surface = _surface_without(PORT_CLAUSE)
    check(
        "stripping the port marker really changes the surface",
        stripped_surface != surface_text,
        "the strip was a no-op, so the plant below asserts nothing",
    )
    # ⚠️ The refusal is asserted by its key **and** by naming this class. Every
    # marker class refuses on the same key -- the surface itself -- so the key
    # alone would stay green on a surface whose *defaults* had gone missing
    # instead, which is a different plant with a different fix.
    said_text: str | None
    try:
        surface_facts(stripped_surface)
        refused_key, said_text = None, ""
    except ConfigError as error:
        refused_key, said_text = error.key, str(error)
    check(
        "a surface declaring no port is refused, naming the surface and the class",
        refused_key == os.path.relpath(SURFACE, PLUGIN_ROOT) and "no port" in said_text,
        f"reported {refused_key!r}: {said_text}",
    )

    # The marker where it is not read: a key that is not a `kind`. ⛔ Refused with
    # the key named rather than dropped, the discipline `# absent_reason` has off a
    # `carrier` -- a port is addressed by the kind a project states, so a marker
    # anywhere else declares a port nothing resolves.
    off_a_kind = (
        '  repo: "OWNER/NAME"       # stated, never inherited from the working '
        "directory; required"
    )
    elsewhere = surface_text.replace(
        off_a_kind, f"{off_a_kind}; port: {PLANTED_PORT[1]}", 1
    )
    check(
        "that plant really changed the surface",
        elsewhere != surface_text,
        "the line the plant keys on was reworded, so this asserts nothing",
    )
    try:
        surface_facts(elsewhere)
        refused_key = None
    except ConfigError as error:
        refused_key = error.key
    check(
        "the port marker off a `kind` is refused, naming the key",
        refused_key == "host.repo",
        f"reported {refused_key!r}",
    )

    # ⛔ Four spellings and not one, for the reason the procedure marker above is
    # planted in five: a guard asserted by a single near miss leaves most of its
    # grammar held by nothing. ⚠️ One of them must **parse**, which is the
    # direction a guard widened to everything fails in.
    port_marker = f"port: {PLANTED_PORT[1]}"
    for label, planted, outcome in (
        ("the colon dropped", f"port {PLANTED_PORT[1]}", "dropped"),
        ("a capitalised keyword", f"Port: {PLANTED_PORT[1]}", "dropped"),
        ("a quoted directory", f'port: "{PLANTED_PORT[1]}"', "refused"),
        ("two directories in one clause",
         f"port: {PLANTED_PORT[1]} and more", "refused"),
        ("a space before the colon", f"port : {PLANTED_PORT[1]}", "parsed"),
    ):
        try:
            derived_facts = surface_facts(surface_text.replace(port_marker, planted, 1))
            got = "parsed" if PLANTED_PORT[0] in derived_facts["ports"] else "dropped"
        except ConfigError as error:
            got = "refused" if "port marker" in str(error) else f"refused: {error}"
        check(f"a port marker with {label} is {outcome}", got == outcome, f"was {got}")

    # ⚠️ The two spellings above that come back `dropped` rather than `refused`
    # are the limit this guard has, stated rather than discovered: the near miss
    # demands the colon, so a clause that lost it is prose, and the keyword is
    # matched case-sensitively like every other clause here. What catches both is
    # the inventory comparison above -- the port leaves the derived set and the
    # sets stop matching -- which is why that comparison is not derived.
    for word in (NO_DESTINATION, FILE_DESTINATION, SHEET_DESTINATION):
        port_kinds = surface["enums"].get(PLANTED_PORT[0]) or []
        check(
            f"the surface still states `{word}` among this port's own kinds",
            word in port_kinds,
            f"states {port_kinds!r}",
        )

    # A root with no configuration stops, and names the root it looked in --
    # which is the one case § 1 can make a stop rather than a statement.
    stopped, named_root = _refuses_a_root_with_no_config()
    check(
        "a root with no configuration stops, naming the file",
        stopped == CONFIG_PATH,
        f"reported {stopped!r}",
    )
    check(
        "that refusal names the absolute root it looked in",
        named_root,
        "the message did not carry the root",
    )

    # ⛔ And the question a hook carrier asks instead of taking that stop, which
    # every one of them reads from here: the same root, answered without a
    # parser and without raising. ⚠️ Asserted in both directions, because a
    # predicate stuck on one answer silences every carrier in every project or
    # in none of them, and neither failure is visible from one side alone. The
    # stated side is planted rather than read off this tree: the plugin may be
    # installed beside a project that configures nothing.
    check(
        "a root with no configuration states none",
        not configured(EXAMPLES),
        f"{EXAMPLES} was read as stating one",
    )
    import tempfile

    with tempfile.TemporaryDirectory() as planted:
        stated_file = os.path.join(planted, CONFIG_PATH)
        os.makedirs(os.path.dirname(stated_file), exist_ok=True)
        with open(stated_file, "w", encoding="utf-8") as handle:
            handle.write('roots:\n  code: "."\n')
        check(
            "and a root that carries that file states one",
            configured(planted),
            f"{planted} was read as stating none",
        )
        # ⛔ Found at the whole of the path this module resolves and not by the
        # file's name, which is what keeps the predicate and the load one
        # statement: a carrier answering yes to a path `load` does not open
        # would hold a project to a file nothing ever reads.
        stray_dir = os.path.join(planted, "elsewhere")
        os.makedirs(stray_dir, exist_ok=True)
        with open(os.path.join(stray_dir, os.path.basename(CONFIG_PATH)), "w",
                  encoding="utf-8") as handle:
            handle.write('roots:\n  code: "."\n')
        check(
            "while a file of that name somewhere else is not a configuration",
            not configured(stray_dir),
            f"{stray_dir} was read as stating one",
        )

    # Every marked default is applied. Nothing used to assert this: emptying
    # `_set_default` left the whole suite green, because every example spells
    # its defaults out and so exercises the one path the defaults do not take.
    with open_surface(SURFACE) as handle:
        marked_defaults = surface_facts(handle.read())["defaults"]
    check("the surface marks defaults for this reader to apply", bool(marked_defaults))
    for path, marked_value in sorted(marked_defaults.items()):
        default_got = _default_applied(path)
        check(
            f"the marked default for `{path}` is applied when the key is absent",
            default_got == marked_value,
            f"got {default_got!r}, surface marks {marked_value!r}",
        )

    # The sentinels this reader spells out, held to the surface so that renaming
    # one there reddens the build rather than silently disabling the report it
    # drives. `none` and `never` are members of sets the surface states; which
    # member means "absent" is the part an alternation cannot say.
    for member, path in (
        ("none", "tracker.kind"),
        ("never", "writer"),
        # § 13's two. `local` is the check a `run` hangs off and `procedure` is
        # the answerer it is bound to, so a rename in the surface would leave
        # both rules reading a member that no longer exists -- and the examples
        # alone would not say so, since a rule that matches nothing refuses
        # nothing.
        ("procedure", "done.answered_by"),
        ("human", "done.answered_by"),
    ) + tuple((check, "done.check") for check in sorted(BOUND_ANSWERERS)):
        states = facts_for(path)
        check(
            f"the surface still states `{member}` in its `{path}` set",
            member in states,
            f"states {states!r}",
        )

    # § 2's second form on the green side, which the plants below cannot assert:
    # every one of them reddens, and a form that only ever reddens is a form no
    # project can write. ⛔ The discrimination is the assertion and not the load:
    # four commands behind one workflow name resolving to one answer is exactly
    # what the one-command entry did, and it loaded clean the whole time.
    four = _a_valid_example()
    _block_at(four, "host")["checks"] = [_four_jobs_behind_one_workflow()]
    refused_at = _refused(four)
    check(
        "a workflow whose four jobs mirror four commands loads",
        refused_at is None,
        f"refused {refused_at!r}",
    )
    mirrored = _mirrored_commands(four)
    # ⚠️ The key is § 1's pair, and `None` is the root an entry stating no
    # `command_root` resolves to -- which is every entry of every example, the
    # facet being absent where commands run at the code root.
    answers = [
        mirrored.get((None, f"the-{ordinal}-command"))
        for ordinal in ("first", "second", "third", "fourth")
    ]
    check(
        "and each of the four is answered about by its own job, not by the workflow "
        "they share",
        all(answers) and len(set(answers)) == 4,
        f"resolved {answers!r}",
    )

    # § 2's `triggers` on the green side, which the plants below cannot assert
    # either and which no configuration in this tree is in: every example states
    # a trigger, so the absence is a shape no load here would otherwise meet. ⛔
    # And it has to stay loadable, the key being marked neither required nor
    # defaulted -- a reader that refused it would refuse an adopter's first
    # entry, written before anybody told them the key exists. ⚠️ Verified by
    # making the key required and watching both of these redden.
    #
    # ⚠️ Placed ahead of the two raw walks below rather than beside the record
    # read it belongs with, because those call the walk outside `_refused`: a
    # key that became mandatory would stop the suite there with a traceback, and
    # an assertion that never runs is one nobody can read a verdict from.
    silent_trigger = _a_valid_example()
    _block_at(silent_trigger, "host")["checks"] = [
        {"workflow": "A planted workflow", "mirrors": "a-mirrored-command"}
    ]
    refused_at = _refused(silent_trigger)
    check(
        "an entry stating no `triggers` loads",
        refused_at is None,
        f"refused {refused_at!r}",
    )
    carried_triggers = (
        mirrored_runs(silent_trigger)[0]["triggers"] if refused_at is None else refused_at
    )
    check(
        "and the record it yields carries the absence rather than a default",
        refused_at is None and carried_triggers is None,
        f"carried {carried_triggers!r}, so a consumer would match a change against a "
        "pattern no project wrote",
    )

    # ⚠️ The green side of § 2's second sense, which the refusals above cannot
    # assert: a filter in the excluding sense loads at **both** levels, and the
    # record carries the sense rather than the shape. ⛔ Asserted on the record
    # and not on the load alone: a walk that dropped the sense would load every
    # one of these and hand both consumers a filter in the wrong direction.
    excluding = _a_valid_example()
    _block_at(excluding, "host")["checks"] = [{
        "workflow": "A planted workflow",
        "triggers": "pull_request -> *",
        "paths": {EXCLUDING: ["a-tree/**"]},
        "jobs": [
            {"job": "a-planted-job", "mirrors": "a-mirrored-command",
             "paths": {EXCLUDING: ["a-tree/one/**"]}},
            {"job": "a-watching-job", "mirrors": "another-mirrored-command",
             "paths": ["a-tree/two/**"]},
        ],
    }]
    refused_at = _refused(excluding)
    walked = mirrored_runs(excluding) if refused_at is None else []
    check(
        "a path filter in the excluding sense loads at either level",
        refused_at is None and len(walked) == 2,
        f"refused {refused_at!r}",
    )
    check(
        "and each record carries the sense its own level states",
        refused_at is None
        and walked[0]["paths"] == {
            "workflow": {EXCLUDING: True, "globs": ["a-tree/**"]},
            "job": {EXCLUDING: True, "globs": ["a-tree/one/**"]},
        }
        and _at(walked[1], "paths", "job") == {
            EXCLUDING: False, "globs": ["a-tree/two/**"],
        },
        f"carried {[record['paths'] for record in walked]!r}, and a consumer "
        "handed the wrong sense answers out of scope for every change the run "
        "covers and covered for every change it skips",
    )

    # ⛔ What the plants over a filter **mapping** cannot assert, and the reason
    # `_refusal_said` exists: a mapping is refused at `host.checks[0].paths` by
    # the sense's own rule *and* by the shape rule it replaced -- the list rule
    # refuses anything that is not a list, at the same key -- so the key those
    # plants compare is no evidence about which of the two fired. ⚠️ Measured by
    # review: with the mapping arm removed, four of the nine printed the same
    # green. What tells them apart is the refusal naming the offending key,
    # which only the sense's rule can do.
    filter_cases: tuple[tuple[str, Block, str], ...] = (
        ("a key § 2 does not state", {"ignoring": ["a-tree/**"]}, "'ignoring'"),
        ("the sense beside a second key",
         {EXCLUDING: ["a-tree/**"], "watching": ["a-tree/**"]}, "'watching'"),
        ("no key at all", {}, "no key at all"),
    )
    for label, written_filter, named_key in filter_cases:
        said_text = _refusal_said(_a_path_filter_of(dict(written_filter))(_a_valid_example()))
        check(
            f"a filter mapping carrying {label} is refused by the sense's own rule",
            named_key in said_text and EXCLUDING in said_text,
            f"refused with {said_text!r}, which names neither the key it found nor "
            f"the sense -- so the shape rule beside it would satisfy the plant",
        )
    # ⛔ And the one difference between the two keys, which is the message and
    # not the rule: `paths` may be omitted and the level then bounds nothing,
    # while `excluding` inside a stated mapping may not. ⚠️ Measured by review as
    # a refusal telling its reader to do what the next rule refuses.
    inner = _refusal_said(_a_path_filter_of({EXCLUDING: []})(_a_valid_example()))
    outer = _refusal_said(_a_path_filter_of([])(_a_valid_example()))
    check(
        "the inner key's refusal does not offer the omission the outer one allows",
        "or the key omitted" in outer and "or the key omitted" not in inner
        and "carrying no key" in inner,
        f"the two senses were refused with one message -- inner {inner!r}",
    )
    # ⚠️ And the keys that are not mistyped at all, which the three above cannot
    # reach: the sense's key written one level too high, where a reader that took
    # only the keys it knows reported **no filter** and discarded what the
    # project wrote.
    for label, at, planting in (
        ("on an entry", f"host.checks[0].{EXCLUDING}",
         _a_path_filter_of(None, instead={EXCLUDING: ["a-tree/**"]})),
        ("on a job", f"host.checks[0].jobs[0].{EXCLUDING}",
         _a_job_list_of([{"job": "a-job", "mirrors": "a-mirrored-command",
                          EXCLUDING: ["a-tree/**"]}])),
    ):
        refused_at = _refused(planting(_a_valid_example()))
        check(
            f"the sense's key written {label} rather than inside `paths` is refused",
            refused_at == at,
            f"refused {refused_at!r}, expected {at!r} -- written there it is a key "
            f"no consumer reads, so the level reports no filter and the run "
            f"reads as covering every change",
        )

    # The collision the key exists for, still impossible from inside an entry:
    # two workflows naming one job, each mirroring a different command. ⛔ A
    # reader that keyed anything on the job name would answer both with one
    # entry, which is the build refused on the strength of a title check.
    shared = _a_valid_example()
    _block_at(shared, "host")["checks"] = [
        {"workflow": "A first planted workflow",
         "jobs": [{"job": "a-shared-name", "mirrors": "the-first-command"}]},
        {"workflow": "A second planted workflow",
         "jobs": [{"job": "a-shared-name", "mirrors": "the-second-command"}]},
    ]
    across = _mirrored_commands(shared)
    check(
        "two workflows naming one job keep their own answers",
        len(across) == 2
        and across.get((None, "the-first-command"))
        != across.get((None, "the-second-command")),
        f"resolved {across!r}",
    )

    # § 2's key uniqueness on the green side, which its two plants below cannot
    # assert: a facet whose names are distinct loads. ⛔ And the second arm is the
    # scope's own green side rather than a restatement of the first -- a refusal
    # that folded case would redden *here* while both plants stayed red, which is
    # the one way this rule can be wrong with nothing saying so. ⚠️ Two workflow
    # names differing only in case are two definitions a repository may really
    # both carry, and the check holding the facet to those definitions matches
    # them character for character.
    distinct = _a_valid_example()
    _block_at(distinct, "host")["checks"] = [
        {"workflow": "A first planted workflow", "mirrors": "the-first-command"},
        {"workflow": "A second planted workflow", "mirrors": "the-second-command"},
    ]
    refused_at = _refused(distinct)
    check(
        "two entries keyed on different workflow names load",
        refused_at is None,
        f"refused {refused_at!r}",
    )
    cased = _a_valid_example()
    _block_at(cased, "host")["checks"] = [
        {"workflow": "A planted workflow", "mirrors": "the-first-command"},
        {"workflow": "a PLANTED workflow", "mirrors": "the-second-command"},
    ]
    refused_at = _refused(cased)
    check(
        "and two whose names differ only in case load, the host telling them apart",
        refused_at is None,
        f"refused {refused_at!r}",
    )

    # ⛔ And the refusal **names** the repeated name, which the plants below
    # cannot see: they assert the key a refusal is raised on, and a message with
    # the name taken out of it carries that key unchanged. ⚠️ Measured by taking
    # it out: this suite stayed green and only the installer's own arm reddened,
    # which left § 2's rule asserted in another module's suite -- a guarantee of
    # the reader's held by a file that could stop asking for it without this one
    # noticing. ⛔ Read off the plant rather than spelled here, so the two cannot
    # drift into asserting a name no plant writes.
    repeated = _two_entries_keyed_on_one_workflow(_a_valid_example())
    repeated_name = _text_at(repeated, "host", "checks", 1, "workflow")
    try:
        defined_runs(repeated)
        said_text = None
    except ConfigError as error:
        said_text = str(error)
    check(
        "and the refusal names the repeated workflow name, and where it was first stated",
        said_text is not None and repeated_name in said_text and "host.checks[0]" in said_text,
        f"said {said_text!r}",
    )

    # And the form a project whose workflow runs exactly one check writes, which
    # is what it wrote before this form existed: answered about by the workflow.
    one_check = _mirrored_commands(
        {"host": {"checks": [{"workflow": "Planted", "mirrors": "a-mirrored-command"}]}}
    )
    check(
        "a workflow running one check is still answered about by its own name",
        "Planted" in (one_check.get((None, "a-mirrored-command")) or ""),
        f"resolved {one_check!r}",
    )

    # One planted violation per refusal branch that does real work, which is the
    # standard tools/check_single_source.py sets and this suite did not meet: it
    # covered three of sixteen, so most of `validate` could not fail.
    for label, key, planting in _planted_violations():
        refused_at = _refused(planting(_a_valid_example()))
        check(f"{label} is refused, with the key named", refused_at == key,
              f"reported {refused_at!r}")
    # And § 53 from the green side, so each try-it plant above refuses the one
    # thing it breaks rather than a target that never loaded.
    green_refused = _refused(_with_try_it()(_a_valid_example()))
    check("a not-live command target serving human_verification loads",
          green_refused is None, f"refused {green_refused!r}")
    # A target serves the review's plan as well as the check (#760), so one stated beside
    # no `human_verification` entry loads too.
    green_refused = _refused(_with_try_it(human=False)(_a_valid_example()))
    check("⛔ a target serving only the review, beside no human_verification check, loads",
          green_refused is None, f"refused {green_refused!r}")
    # And the tree's addresses from the green side (#802): services named alone beside the
    # command, and a standing step naming a service's address by the placeholder.
    green_refused = _refused(_with_try_it(try_it_over={
        "addresses": "make addresses", "services": [{"name": "api"}],
        "steps": [{"name": "health", "kind": "read", "command": "curl {address:api}/health",
                   "expected": "200"}]})(_a_valid_example()))
    check("⛔ a target whose addresses a command reads per tree loads, its services named alone",
          green_refused is None, f"refused {green_refused!r}")
    # And § 5's `clears_at` from the green side (#748): a bar every list maps loads.
    stated_bar = copy.deepcopy(_a_valid_example())
    stated_bar["readiness"] = [{"check": BLOCKERS_CHECK, CLEARS_AT_KEY: "terminal",
                                "stop": "…"}]
    green_refused = _refused(stated_bar)
    check("a blocker bar every status list maps loads", green_refused is None,
          f"refused {green_refused!r}")
    # And § 57's part from the green side (#796), so the part arms above refuse what they name
    # rather than every part: implement's edits stated beside a level for the whole role loads.
    stated_part = copy.deepcopy(_a_valid_example())
    stated_part[LEVELS_KEY] = {"stated": [
        {"role": "implement", "effort": "high"},
        {"role": "implement", LEVEL_PART: "edits", "model": "sonnet", "effort": "medium"},
    ]}
    green_refused = _refused(stated_part)
    check("implement's edits stated beside the whole role loads", green_refused is None,
          f"refused {green_refused!r}")
    # And § 8's item triple from the green side: exempting a declared section
    # loads, and so does a triple exempting nothing.
    for label, planting in (
        ("an item triple exempting a declared plan loads", _with_item_audience()),
        ("an item triple exempting nothing loads", _with_item_audience(exempt=None)),
    ):
        green_refused = _refused(planting(_a_valid_example()))
        check(label, green_refused is None, f"refused {green_refused!r}")
    # And § 3's move fields from the green side, so the arms above refuse what
    # they name rather than every entry.
    green_refused = _refused(_with_move_fields(
        _a_valid_example(), [{"field": "a", "value": "b"}, {"field": "c", "value": ["d"]}]
    ))
    check("a move stating two fields for one status loads", green_refused is None,
          f"refused {green_refused!r}")
    # And § 7's routes from the green side, so each arm above refuses what it
    # names rather than every route.
    green_refused = _refused(_with_typed_routes(_a_valid_example(), [
        {"label": "a", "carrier": "c", "kind": "skill"},
        {"type": PLANTED_ROUTE_TYPE, "carrier": "c", "kind": "command"},
        {"label": "b", "kind": PERSON_KIND},
    ]))
    check("a route on a label, one on a type and one to the person load together",
          green_refused is None, f"refused {green_refused!r}")
    # ⛔ And a project stating no route at all loads as it did before the key
    # existed, which is § 7's absent reading rather than a refusal.
    unstated = _a_valid_example()
    unstated.pop(ROUTES_KEY, None)
    green_refused = _refused(unstated)
    check("a configuration stating no routes at all loads", green_refused is None,
          f"refused {green_refused!r}")
    # § 4.9 from the green side, and the verdict the filing role reads twice.
    classified = at_path(_a_valid_example(), CLASSIFICATION_KEY, _a_classification())
    green_refused = _refused(classified)
    check("a classification set on labels loads", green_refused is None,
          f"refused {green_refused!r}")
    green_refused = _refused(at_path(_a_valid_example(), CLASSIFICATION_KEY,
                              {"carrier": "none", "absent_reason": "labels classify nothing"}))
    check("a classification stated as none with its reason loads", green_refused is None,
          f"refused {green_refused!r}")
    routed = at_path(
        _with_typed_routes(_a_valid_example(),
                           [{"label": "design", "carrier": "c", "kind": "skill"}]),
        CLASSIFICATION_KEY, _a_classification(at_most=1),
    )
    green_refused = _refused(routed)
    check("a classification beside a route and a type label loads", green_refused is None,
          f"refused {green_refused!r}")
    for wanted, labels, problems in [
        ("holds", ["backend"], 0),
        ("holds", ["frontend", "design",
                   f"{_get(routed, 'work_item.type.label_prefix')}{PLANTED_ROUTE_TYPE}"], 0),
        ("refused", [], 1),
        ("refused", ["backend", "frontend"], 1),
        ("refused", ["backend", "wontfix"], 1),
        ("refused", ["good first issue"], 2),
    ]:
        answer = classification_for(routed, labels)
        check(f"§ 4.9 reads {labels!r} as {wanted} with {problems} problem(s)",
              answer["verdict"] == wanted and len(_list_at(answer, "problems")) == problems,
              f"answered {answer!r}")
    answer = classification_for(routed, ["frontend", "design"])
    check("§ 4.9 names the key that accounts for a label outside its set",
          answer["accounted_elsewhere"] == {"design": f"{ROUTES_KEY}[0]"},
          f"answered {answer!r}")
    bare_type: Block = {"work_item": {
        "type": {"carrier": "label", "values": ["bug", "feature"]},
        "classification": _a_classification(),
    }}
    answer = classification_for(bare_type, ["bug", "backend"])
    check("§ 4.9 reads a type carried on bare labels as the type's, not a stray",
          answer["verdict"] == "holds"
          and answer["accounted_elsewhere"] == {"bug": "work_item.type.values"},
          f"answered {answer!r}")
    answer = classification_for(routed, ["backend", "wontfix"])
    check("§ 4.9 names the stray label in its refusal",
          any("'wontfix'" in _text_at(problem) for problem in _list_at(answer, "problems")),
          f"answered {answer!r}")
    unclassified = _a_valid_example()
    as_block(unclassified.get("work_item", {})).pop("classification", None)
    answer = classification_for(unclassified, ["good first issue"])
    check("a project stating no classification holds nothing and says so",
          answer["verdict"] == "unstated" and _refused(unclassified) is None,
          f"answered {answer!r}")
    answer = classification_for(at_path(_a_valid_example(), CLASSIFICATION_KEY,
                                        {"carrier": "none", "absent_reason": "r"}), [])
    check("a classification stated as none holds nothing and quotes its reason",
          answer["verdict"] == "none" and answer["absent_reason"] == "r",
          f"answered {answer!r}")

    # § 4.8's stated default from the green side: it loads, the map answers with
    # the rule named, a value given wins, and what the map does not cover is
    # asked for -- never the map's other value, never a blank written as one.
    with open_surface(SURFACE) as handle:
        default_facts = surface_facts(handle.read())
    defaulted = _resolve(_a_stated_default(_a_valid_example()), EXAMPLES, default_facts, False)
    for label, kwargs, source, value in (
        ("a mapped tier fills the grouping", {"from_value": "High"}, "map", "a-scope"),
        ("a grouping given on the request wins over the map",
         {"from_value": "High", "given": "another-scope"}, "given", "another-scope"),
        ("a tier the map does not cover is asked for", {"from_value": "Low"}, "ask", None),
        ("an item carrying no tier is asked for", {"from_value": None}, "ask", None),
    ):
        answer = defaulted.grouping_default(**kwargs)
        check(f"{label}", (answer["source"], answer["value"]) == (source, value),
              f"answered {answer!r}")
    mapped_default = defaulted.grouping_default(from_value="Highest")
    check("a mapped value names the rule it came from",
          mapped_default.get("rule") == {"from": "priority", "value": "Highest",
                                         "entry": f"{GROUPING_KEY}.{DEFAULT_MAP_KEY}"}
          and "a-hotfix-scope" in _text_at(mapped_default, "report"),
          f"answered {mapped_default!r}")
    said_of_a_typo = _refusal_said(_a_stated_default(_a_valid_example(), default_from="ordre"))
    check("a default read from no facet is refused naming `order` among what it takes",
          f"`{BY_ORDER}`" in said_of_a_typo, said_of_a_typo)
    published = default_facts["enums"].get(f"{GROUPING_KEY}.{DEFAULT_FROM_KEY}")
    check("⛔ the surface publishes `order` and every facet that lists its values as what a "
          "grouping default is read from",
          published == [*config._mappable_facets(default_facts), BY_ORDER],
          f"published {published!r}")
    no_default = _a_stated_default(_a_valid_example(), default_from=_ABSENT,
                                   default_map=_ABSENT)
    asked_default = _resolve(no_default, EXAMPLES, default_facts, False).grouping_default(
        from_value="High")
    check("a stated grouping with no default is asked_default for, as before",
          (asked_default["source"], asked_default["value"]) == ("ask", None),
          f"answered {asked_default!r}")
    # § 4.8's positional map: the reader hands the position on with no value,
    # since it holds no tracker to count in; a given value still wins.
    positional = _resolve(
        _a_stated_default(_a_valid_example(), default_by=BY_POSITION,
                          default_map={"Highest": "first", "High": LAST_POSITION}),
        EXAMPLES, default_facts, False,
    )
    counted = positional.grouping_default(from_value="High")
    check("a positional map answers its position and no value",
          (counted["source"], counted["value"], counted.get("position"))
          == (BY_POSITION, None, LAST_POSITION)
          and as_block(counted.get("rule", {})).get("value") == "High",
          f"answered {counted!r}")
    given = positional.grouping_default(from_value="High", given="a-scope")
    check("a grouping given wins over a positional map too",
          (given["source"], given["value"]) == ("given", "a-scope"), f"answered {given!r}")
    named_default = _resolve(
        _a_stated_default(_a_valid_example(), default_by=BY_VALUE), EXAMPLES,
        default_facts, False,
    ).grouping_default(from_value="High")
    by_order = _resolve(_an_order_default(_a_valid_example()), EXAMPLES, default_facts, False)
    in_order = by_order.grouping_default()
    check("a default by order answers its source and no value, naming what reads it",
          (in_order["source"], in_order["value"]) == (BY_ORDER, None)
          and "--default-of" in _text_at(in_order, "report"), f"answered {in_order!r}")
    in_order = by_order.grouping_default(given="another-scope")
    check("a grouping given on the request wins over a default by order",
          (in_order["source"], in_order["value"]) == ("given", "another-scope"), f"answered {in_order!r}")
    check("a map stated as names reads as one with no `default_by`",
          (named_default["source"], named_default["value"]) == ("map", "a-scope"),
          f"answered {named_default!r}")

    # § 4.2 → A commitment written apart from the move, read through the one
    # answer the gating role acts on.
    estimate_facet: Block = {"carrier": "label", "label_prefix": "E:"}
    due_facet: Block = {"carrier": "native"}

    def gate(answer: Block) -> dict[str, Value]:
        values = [_block_at(v) for v in _list_at(answer, "values")]
        return {_text_at(v, "value"): v.get("gate_writes") for v in values if v["carried"]}

    unwritten = _commitment_of("orderer", estimate=estimate_facet, due_date=due_facet)
    check(
        "a commitment stating no writer under a person's move is written by nobody here",
        gate(unwritten) == {"estimate": False, "due_date": False}
        and _at(unwritten, "move", "gate_moves") is False,
        f"answered {unwritten!r}",
    )
    split_commitment = _commitment_of(
        "orderer", estimate={**estimate_facet, "writer": "procedure"},
        due_date={**due_facet, "writer": "procedure"},
    )
    check(
        "a commitment written by the procedure is written while a person makes the move",
        gate(split_commitment) == {"estimate": True, "due_date": True}
        and _at(split_commitment, "move", "gate_moves") is False,
        f"answered {split_commitment!r}",
    )
    check(
        "the move still to be made is reported with its writer named",
        any(
            "<committed>" in text and "`orderer`" in text
            for text in (_text_at(line) for line in _list_at(split_commitment, "report"))
        ),
        f"reported {split_commitment['report']!r}",
    )
    never_written = _commitment_of("never", estimate=estimate_facet, due_date=due_facet)
    check(
        "a credential that may write nothing gets nothing written",
        gate(never_written) == {"estimate": False, "due_date": False}
        and _at(never_written, "move", "gate_moves") is False,
        f"answered {never_written!r}",
    )
    committed_whole = _commitment_of("procedure", estimate=estimate_facet, due_date=due_facet)
    check(
        "a procedure-written status commits the values and makes the move",
        gate(committed_whole) == {"estimate": True, "due_date": True}
        and _at(committed_whole, "move", "gate_moves") is True
        and not committed_whole["report"],
        f"answered {committed_whole!r}",
    )
    waits = _commitment_of(
        "procedure", estimate={**estimate_facet, "writer": "orderer"}, due_date=due_facet
    )
    check(
        "a procedure move waits for a value somebody else writes",
        gate(waits) == {"estimate": False, "due_date": True}
        and _at(waits, "move", "gate_moves") is False
        and _at(waits, "move", "waits_for") == ["estimate"],
        f"answered {waits!r}",
    )
    none = _commitment_of(None)
    check(
        "a project mapping no ready status commits nothing",
        none["status"] is None and not none["values"] and none["move"] is None,
        f"answered {none!r}",
    )

    # ⛔ § 38's scope keys from the green side: an entry stating both loads, and
    # one stating neither loads too -- the scope keys being the only keys of an
    # entry this reader holds as optional, which a refusal of either would undo.
    for label, entry in (
        ("a forbidding entry stating what it covers and what it exempts",
         _a_forbidden_name(covers=["*.md"], exempt=[_an_exemption()])),
        ("a forbidding entry stating no scope at all", _a_forbidden_name()),
    ):
        scoped = _a_valid_example()
        scoped["documents"] = _a_documents_of(forbidden=[entry])
        refused_at = _refused(scoped)
        check(f"{label} loads", refused_at is None, f"refused {refused_at!r}")

    # ⛔ § 39's `while_working` from the green side, and what the reader hands a
    # caller for it: the filing role first and always, the working roles after
    # it, and the narrowing as written -- or `None` where none is stated, which
    # is not the same as a narrowing to nothing.
    with open_surface(SURFACE) as handle:
        corpus_facts = surface_facts(handle.read())
    corpus_cases: tuple[tuple[str, Value | _Absent, list[str], list[str] | None], ...] = (
        ("a corpus with no working roles is read at filing alone", _ABSENT,
         ["file"], None),
        ("a corpus both working roles read, narrowed",
         {"roles": ["start", "implement"], "files": ["spec/requirements/**/*.md"]},
         ["file", "start", "implement"], ["spec/requirements/**/*.md"]),
        ("a corpus the implementing role reads unnarrowed", {"roles": ["implement"]},
         ["file", "implement"], None),
    )
    for label, while_working, readers, narrowed_to in corpus_cases:
        corpus = _a_valid_example()
        corpus[SPEC_CORPUS_KEY] = _a_spec_corpus_of(while_working=while_working)
        try:
            corpus_read: Block | None = _resolve(
                corpus, EXAMPLES, corpus_facts, False
            ).spec_corpus
        except ConfigError as error:
            corpus_read = {"refused": error.key}
        check(
            f"{label}, and the reader says so",
            _block_at(corpus_read).get("readers") == readers
            and _block_at(corpus_read).get("narrowed_to") == narrowed_to,
            f"answered {corpus_read!r}",
        )

    # ⛔ And the surface that has lost the scope keys from its entry fence: this
    # reader names them optional, so a fence without them is refused rather than
    # left to make every other key read as the whole of an entry.
    with open_surface(SURFACE) as handle:
        surface_text = handle.read()
    unscoped_surface = re.sub(
        r"\n    covers: .*\n    exempt: .*\n      glob: .*\n      reason: .*\n", "\n",
        surface_text, count=1,
    )
    lost = _a_valid_example()
    lost["documents"] = _a_documents_of(forbidden=[_a_forbidden_name()])
    refused_at = _refused(lost, facts=surface_facts(unscoped_surface))
    check(
        "a surface whose forbidding entry has lost its scope keys is refused",
        unscoped_surface != surface_text and refused_at == "documents.forbidden",
        f"stripped {unscoped_surface != surface_text}, refused {refused_at!r}",
    )

    # ⛔ § 38's `box_diagrams`, the green side of the arms planted above: the
    # block stated with an exemption loads, and so does a facet stating no block
    # at all -- which is every configuration written before the key, and which
    # § 38 makes the one absence in this facet that is not refused.
    for label, diagrams in (
        ("a diagram block held, with an exemption", _a_box_diagrams(
            exempt=[_a_diagram_exemption()])),
        ("a diagram block stated as not held", _a_box_diagrams(held=False)),
        ("no diagram block at all", _ABSENT),
    ):
        diagram_tree = _a_valid_example()
        diagram_tree["documents"] = _a_documents_of(box_diagrams=diagrams)
        refused_at = _refused(diagram_tree)
        check(f"{label} loads", refused_at is None, f"refused {refused_at!r}")

    second_row = _a_document_row(document="b-document.md", derived_from=["a-document.md"])
    for label, governed_facet in (
        ("a graph carrying no row", _a_documents_of(graph=[])),
        ("a graph row leaving out the derivation record",
         _a_documents_of(graph=[_a_document_row(derived_from=_ABSENT)])),
        ("an enforced edge to a governed document with no row",
         _a_documents_of(graph=[_a_document_row(may_name=["b-document.md"])])),
        ("a derivation from a governed document with no row",
         _a_documents_of(graph=[_a_document_row(derived_from=["b-document.md"])])),
        ("a sentence quoted against a governed document with no row",
         _a_documents_of(graph=[], quoted=[{"sentence": "a claim",
                                            "document": "b-document.md"}])),
        ("a diagram exemption in a governed document with no row",
         _a_documents_of(graph=[], box_diagrams=_a_box_diagrams(
             exempt=[_a_diagram_exemption(document="b-document.md")]))),
        ("a full set of rows", _a_documents_of(
            graph=[_a_document_row(may_name=["b-document.md"]), second_row])),
        ("a full set of rows all stating null", _a_documents_of(
            graph=[_a_document_row(may_name=None),
                   _a_document_row(document="b-document.md", may_name=None)])),
        ("an edge to a document that has a row and matches no glob", _a_documents_of(
            graph=[_a_document_row(may_name=["docs/b-document.md"]),
                   _a_document_row(document="docs/b-document.md")])),
    ):
        graph_tree = _a_valid_example()
        graph_tree["documents"] = governed_facet
        refused_at = _refused(graph_tree)
        check(f"{label} loads", refused_at is None, f"refused {refused_at!r}")

    # ⛔ § 11's store, the green side of the committed arm: a `file` carrier with
    # no directory and `committed: false` loads, its store the default (issue 850).
    store_tree = _a_valid_example()
    store_artifacts = _block_under(_block_under(store_tree, "context"), "artifacts")
    store_artifacts.update({"carrier": "file", "committed": False})
    store_artifacts.pop("dir", None)
    refused_at = _refused(store_tree)
    check("a `file` store stating no directory loads", refused_at is None,
          f"refused {refused_at!r}")
    # ⛔ Its red side: the same configuration whose skills root is in no repository loads, and
    # reports the store as unresolved -- a null path with the reason -- never a path invented.
    with tempfile.TemporaryDirectory() as loose_root:
        with open_surface(SURFACE) as handle:
            store_facts = surface_facts(handle.read())
        loose_report = _resolve(store_tree, loose_root, store_facts, False).to_dict()
    loose_store = as_block(loose_report.get("artifact_store"))
    check("a `file` store stating no directory, outside any repository, reports a null path "
          "and why",
          "path" in loose_store and loose_store["path"] is None
          and any("No save store resolves" in str(each)
                  for each in _must_list(loose_report.get("unavailable"))),
          f"{loose_store!r}")

    # ⛔ § 38's `budget`, the green side of its arms: stated whole it loads, and
    # so does a facet stating none -- which then refuses no size (§ 38).
    for label, budget in (
        ("a budget with a class, an entry and an always-loaded total", _a_budget()),
        ("a budget with no always-loaded total", _a_budget(always_loaded=_ABSENT)),
        ("a budget holding the always-loaded total alone",
         _a_budget(classes=_ABSENT, baseline=_ABSENT)),
        ("no budget at all", _ABSENT),
    ):
        budget_tree = _a_valid_example()
        budget_tree["documents"] = _a_documents_of(budget=budget)
        refused_at = _refused(budget_tree)
        check(f"{label} loads", refused_at is None, f"refused {refused_at!r}")
    # And under `carrier: none`, a budget holding the always-loaded total alone (§ 38).
    ungoverned_tree = _a_valid_example()
    ungoverned_tree["documents"] = {
        "carrier": "none", "absent_reason": "nothing is governed",
        "budget": {"chars_per_token": 4, "always_loaded": {
            "frontmatter": [], "rules": ["CLAUDE.md"], "commands": [], "tokens": 50}}}
    refused_at = _refused(ungoverned_tree)
    check("a budget holding only the always-loaded total under `carrier: none` loads",
          refused_at is None, f"refused {refused_at!r}")

    # ⛔ § 38's `copied_words`, the green side: the smallest length loads, and so
    # does a facet leaving the key out, which turns the copy report off.
    for label, length in (("a copy length of two words", 2), ("no copy length at all", _ABSENT)):
        copy_tree = _a_valid_example()
        copy_tree["documents"] = _a_documents_of(copied_words=length)
        refused_at = _refused(copy_tree)
        check(f"{label} loads", refused_at is None, f"refused {refused_at!r}")

    # ⛔ § 37 against § 28's list, both directions. ⚠️ The list is how a project
    # states a key without writing it, and this facet read that rule in one
    # direction only -- so the arm below is the green side and the one under it
    # is the refusal the first form of the complement arm missed.
    migrating = _a_valid_example()
    migrating["billing"] = _a_billing_of(rates={})
    migrating["private"] = {
        "carrier": PRIVATE_FILE,
        "source": "private.yaml",
        "keys": ["billing.rates"],
    }
    refused_at = _refused(migrating)
    check(
        "the empty mapping a migration leaves behind is read as that where "
        "§ 28's list answers the key",
        refused_at is None,
        f"refused {refused_at!r}",
    )

    dead = _a_valid_example()
    dead["billing"] = {"carrier": "none", "absent_reason": "nobody is billed"}
    dead["private"] = {
        "carrier": PRIVATE_FILE,
        "source": "private.yaml",
        "keys": ["billing.rates"],
    }
    refused_at = _refused(dead)
    check(
        "a rate left in § 28's list beside a carrier that reads none is refused",
        refused_at == "billing.rates",
        f"reported {refused_at!r}",
    )

    # ⛔ § 37's three arms whose key a sibling arm also reports, asserted on what
    # the refusal **said**. ⚠️ Each was measured passing with the clause it names
    # deleted, which is a plant that cannot fail.
    def _billing(**facet: Value) -> Block:
        tree = _a_valid_example()
        tree["billing"] = _a_billing_of(**facet)
        return tree

    said_text = _said(_billing(projects=["   "]))
    check("a root written blank is refused as blank rather than as relative",
          "blank" in said_text or "written as a path" in said_text,
          f"said {said_text!r}")

    said_text = _said(_billing(projects=["../a-sibling"]))
    check("and a relative root is refused as relative",
          "relative" in said_text, f"said {said_text!r}")

    said_text = _said(_billing(projects=["/a-project", "/a-project/"]))
    check("a duplicate root names both written forms, not the key they collided on",
          "'/a-project'" in said_text and "'/a-project/'" in said_text,
          f"said {said_text!r}")

    # ⛔ And the one refusal on this facet that may not render what it refuses.
    # ⚠️ Both shapes are ones that **do** refuse, since an arm that accepts
    # would make this assertion pass by saying nothing at all.
    for label, billed in (
        ("a rate written where a mapping belongs",
         _billing(rates="acme-industries-250-an-hour")),
        ("an entry whose rate is a container",
         _billing(rates={"acme-industries": ["250-an-hour"]})),
        ("terms whose key is misspelt with the client's own word",
         _billing(rates={"acme-industries": {"rate": 50, "250-an-hour": 1}})),
    ):
        said_text = _said(billed)
        check(f"{label} is refused at all", said_text.startswith("billing.rates"),
              f"said {said_text!r}")
        check(f"and {label} is refused without quoting the rate or the client",
              "250-an-hour" not in said_text and "acme-industries" not in said_text,
              f"said {said_text!r}")

    # ⛔ The green side of § 37's terms: a rate alone and a rate with both values beside it are
    # each accepted, so the arms above refuse a shape and never the terms themselves.
    green_terms: tuple[tuple[str, Block], ...] = (
        ("a client's terms stating a rate alone", {"rate": 50}),
        ("a client's terms stating a conversion and a line format",
         {"rate": 50, "conversion": 0.8, "line_format": "{n}\t\t{summary}\t\t\t{rate}\t{hours}"}),
    )
    for label, terms in green_terms:
        said = _said(_billing(rates={"a-client": terms}))
        check(f"{label} is accepted", not said, f"said {said!r}")

    # ⛔ § 37's two spellings a lexical comparison cannot reach, planted against
    # real directories because that is the only thing that distinguishes them.
    # ⚠️ **Not plantable in the list above**, whose trees are pure data: a
    # symlink and a case-insensitive filesystem are facts about a disk, and the
    # arm they hold is the one whose permissive reading bills a project twice.
    with tempfile.TemporaryDirectory() as billing_root:
        real = os.path.join(billing_root, "a-project")
        other = os.path.join(billing_root, "a-second-project")
        link = os.path.join(billing_root, "a-link")
        os.mkdir(real)
        os.mkdir(other)
        os.symlink(real, link)

        # ⚠️ The tree is built here rather than through the list's own `at`
        # helper, which is local to `_planted_violations` and is a different
        # name in this scope.
        def _roots(*entries: str) -> Block:
            tree = _a_valid_example()
            tree["billing"] = _a_billing_of(projects=list(entries))
            return tree

        refused_at = _refused(_roots(real, link))
        check("a root and a symlink to it are one root, and the second is refused",
              refused_at == "billing.projects[1]", f"reported {refused_at!r}")

        # ⚠️ Asserted against what the filesystem says rather than against the
        # platform: the same two spellings are one directory where case is
        # folded and two where it is not, so the wanted answer is whichever
        # `samefile` gives. ⛔ Both sides are an assertion -- a reader that
        # case-folded unconditionally would redden the second.
        shouted = os.path.join(billing_root, "A-PROJECT")
        folded = os.path.exists(shouted) and os.path.samefile(real, shouted)
        refused_at = _refused(_roots(real, shouted))
        check(
            "the same root in another case is refused exactly where this "
            "filesystem calls the two one directory",
            (refused_at == "billing.projects[1]") if folded else (refused_at is None),
            f"reported {refused_at!r} with samefile {folded!r}",
        )

        # ⛔ The green side, and the reason the identity above is not simply
        # *refuse more*: two roots that are two projects stay two roots. Verified
        # by inverting it -- keyed on the parent directory, this reddens.
        refused_at = _refused(_roots(real, other))
        check("two roots that are two projects are accepted",
              refused_at is None, f"refused {refused_at!r}")

        # ⚠️ And a root that is not there at all still answers lexically, which
        # is what keeps this arm out of `check_paths`' question: the pair below
        # resolves nowhere and is still one root.
        refused_at = _refused(_roots("/a-project-that-is-not-there",
                                 "//a-project-that-is-not-there"))
        check("two spellings of one absent root are still one root",
              refused_at == "billing.projects[1]", f"reported {refused_at!r}")

    # ⛔ The green side of the plants above, which §§ 15 and 16 make the
    # whole of the rule rather than an exception to it: the rule is about what an
    # entry's command answers about, so the same script under its asserting flag
    # answers about the carrier and is permitted beside the absence. ⚠️ Planted
    # beside the arm further down that loads this repository's own configuration
    # rather than left to it: that file carries both entries, so it reddens on a
    # rule widened to the entry -- but it reddens on *any* refusal of that file,
    # and these arms are what name which half was wrong.
    for facet, script in sorted(ABSENT_FACET_CARRIERS.items()):
        for label, command in (
            ("alone", f"python3 a-root/{CARRIER_DIR}/{script} {ASSERTS_ITSELF}"),
            ("beside other arguments",
             f"python3 a-root/{CARRIER_DIR}/{script} --skills-root . "
             f"{ASSERTS_ITSELF}"),
        ):
            stood = _refused(
                _an_absence_mirroring(facet, command)(_a_valid_example())
            )
            check(
                f"{facet}: the carrier asserting itself, with the flag {label}, "
                "loads beside the absence",
                stood is None,
                f"refused {stood!r}, which makes the stated absence and the "
                "assertion of the carrier mutually exclusive",
            )
    # ⚠️ The complements, each keeping the rule from being read as a rule about
    # the entry rather than about its command, and each annotated with what it
    # holds. ⛔ The sibling carrier is green because this map does not name it and
    # for no other reason -- the rule never asks whether that one's facet is
    # carried, which is what the first form of this comment claimed and is not
    # what the rule reads. ⛔ The rest are the direction a load-time refusal is
    # expensive in, measured by review: held on the file name alone, an adopter's
    # own `tools/executed.py` was refused and every role in that project stopped,
    # on a message saying the command answers about a subject it has nothing to do
    # with.
    for label, command in (
        ("a sibling carrier this map does not name",
         f"python3 a-root/{CARRIER_DIR}/boundary.py"),
        ("a project's own script that merely shares the carrier's file name",
         f"python3 tools/{ABSENT_FACET_CARRIERS['executed']} --json"),
        # ⛔ The path anchor itself, which nothing else here holds: with the match
        # reduced to a bare suffix test these two are refused, and a project is
        # stopped at load over a file name that merely ends in the carrier's.
        ("a file name that merely ends in the carrier's",
         f"python3 a-root/{CARRIER_DIR}/my_{ABSENT_FACET_CARRIERS['executed']}"),
        ("a file name prefixed into the carrier's",
         f"python3 a-root/{CARRIER_DIR}/not_{ABSENT_FACET_CARRIERS['executed']}"),
        # ⛔ The flag in the spelling the carriers' own parser accepts and this
        # reader once refused: a prefix of it, measured by review as running the
        # assertion suite.
        ("the asserting flag written as a prefix the carrier's parser accepts",
         f"python3 a-root/{CARRIER_DIR}/{ABSENT_FACET_CARRIERS['executed']} "
         "--self"),
    ):
        beside_refused = _refused(
            _an_absence_mirroring("executed", command)(_a_valid_example())
        )
        check(
            f"{label} is an ordinary entry beside the absence",
            beside_refused is None,
            f"refused {beside_refused!r}, which reads the rule as being about the entry "
            "rather than about what its command runs",
        )

    # ⛔ The rule's own precondition, which nothing else here reaches: it applies
    # under a **stated absence** and not to a project that carries the facet --
    # and § 15 says the verdict for a carried facet is produced by exactly this
    # carrier run as a host check. Measured by review: with the carrier test
    # deleted the whole suite stayed green, while every project registering the
    # check § 15 tells it to register became unable to load.
    for facet, carrier_kind in (("e2e_register", "file"), ("executed", "command")):
        bearing = _example_meeting(f"{facet}.carrier", carrier_kind)
        if bearing is None:
            check(
                f"{facet}: an example carries the facet, so this arm has a subject",
                False,
                f"no example states `{facet}.carrier: {carrier_kind}`, so the "
                "precondition below is asserted by nothing",
            )
            continue
        _list_at(_get(bearing, "host.checks")).append({
            "workflow": "A planted entry",
            "mirrors": f"python3 a-root/{CARRIER_DIR}/"
                       f"{ABSENT_FACET_CARRIERS[facet]}",
            "triggers": "pull_request -> *",
        })
        carried_refused = _refused(bearing)
        check(
            f"{facet}: a project carrying the facet registers its plain carrier "
            "and loads",
            carried_refused is None,
            f"refused {carried_refused!r}, which refuses the entry § 15 states the verdict "
            "is produced by",
        )

    # ⛔ And the pair of spellings read **together**: a command root whose form
    # supplies the flag asserts the carrier in the command that runs while the
    # command as written does not, and § 1 makes those two different strings.
    # Measured by review -- refused on the written spelling, which is the
    # permitted pairing stopped at load.
    wrapping = _a_valid_example()
    _with(
        wrapping,
        f"{COMMAND_ROOTS}.a-root",
        {"path": "a-root", "invoke": f"python3 {COMMAND_PLACEHOLDER} {ASSERTS_ITSELF}"},
    )
    _list_at(_get(wrapping, "host.checks")).append({
        "workflow": "A planted entry",
        "mirrors": f"{CARRIER_DIR}/{ABSENT_FACET_CARRIERS['executed']}",
        COMMAND_ROOT_REF: "a-root",
        "triggers": "pull_request -> *",
    })
    formed = _refused(wrapping)
    check(
        "a root whose form supplies the asserting flag loads beside the absence",
        formed is None,
        f"refused {formed!r}, reading the command as written while the command "
        "that runs asserts the carrier",
    )
    # ⛔ And the one thing none of the arms above can assert: that the map names
    # files that are **there**. Every plant composes its command from the map, so
    # a script renamed with the map left behind keeps all of them green while
    # `_carrier_calls` matches nothing and the rule holds nothing -- reproduced by
    # pointing the map at a name no file carries, which left this suite exiting 0
    # with the whole `executed` half of the rule off. ⚠️ Beside the reader rather
    # than under a configured root: these are the carriers shipped with this
    # surface, and where they sit is this repository's own layout.
    for facet, script in sorted(ABSENT_FACET_CARRIERS.items()):
        beside_reader = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), script
        )
        check(
            f"{facet}: the carrier the rule matches on is a file beside this reader",
            os.path.isfile(beside_reader),
            f"{script!r} is not there, so the rule matches no command and every "
            "plant for it passes on a name nothing runs",
        )

    # ⛔ And what the planted key cannot assert: § 15 states that the refusal
    # names the facet **and** the entry, and both plants refuse on `host.checks`,
    # so the key they compare would be identical with the facet left out of the
    # message entirely.
    for facet, script in sorted(ABSENT_FACET_CARRIERS.items()):
        said_text = _refusal_said(
            _an_absence_mirroring(facet, f"python3 a-root/{CARRIER_DIR}/{script}")(
                _a_valid_example()
            )
        )
        check(
            f"{facet}: and the refusal names the facet, the entry and what it matched",
            f"`{facet}.carrier`" in said_text
            and "A planted entry" in said_text
            and script in said_text,
            f"said {said_text!r}",
        )

    # ⛔ A shape rule answers what a value has to *be* and never whether it is
    # written. Requiredness is the surface's marker, checked in `validate` above,
    # and a rule that refuses absence as well states one fact twice -- with the
    # second statement outliving the first the day the resolved surface stops
    # marking the key. ⚠️ Not a theoretical pairing: § 20's rule refused an absent
    # `body_sections` on the strength of its type, so a tree whose surface
    # predated the key could not read its own configuration even once
    # `surface_for` had handed it the right surface. Found by this arm.
    #
    # The assertion is over the marked set rather than a list written here, so a
    # key that grows a shape rule is covered the day the surface marks it. ⚠️ What
    # it holds is that the refusal does not name *that* key, and not that the
    # configuration loads: a rule reading two keys against each other may
    # legitimately refuse on the other one, which is a different statement.
    #
    # ⚠️ **And that is also the limit, stated rather than discovered.** A rule
    # refusing under a *child* of the marked key walks through this arm, the two
    # paths being different strings -- so `session` marked and `session.parts`
    # refused reads as compliant here. Both of this surface's block-valued
    # required keys are in that position, and what covers them is `_absent_as` at
    # each rule rather than this assertion. Measured by review on the change that
    # added the second of them; widening the arm to descendants is a change to
    # every key's assertion and is not this one's to make.
    with open_surface(SURFACE) as handle:
        marked_facts = surface_facts(handle.read())
    for path in sorted(marked_facts["required"]):
        unmarked = marked_facts.copy()
        unmarked["required"] = {
            key: section
            for key, section in marked_facts["required"].items()
            if key != path
        }
        refused_at = _refused(_without(_a_valid_example(), path), facts=unmarked)
        check(
            f"no shape rule answers whether `{path}` is written",
            refused_at != path,
            f"refused on {refused_at!r} with the surface no longer marking it",
        )

    # § 1's surface resolution, both answers and then the one it exists for.
    import tempfile  # noqa: PLC0415 -- the only arm that needs a directory

    with tempfile.TemporaryDirectory() as root:
        consumer = os.path.join(root, "consumer")
        os.makedirs(os.path.join(consumer, ".claude"))
        check(
            "a skills root carrying no surface is held to the installed one",
            surface_for(consumer) == SURFACE,
            f"resolved {surface_for(consumer)!r}",
        )

        # A project that ships this surface rather than only consuming it. The
        # layout is `PLUGIN_IN_REPO`, derived from where this file sits, so the
        # fixture is built the way an adopter's tree would be rather than from a
        # path spelled here.
        shipper = os.path.join(root, "shipper")
        shipped = os.path.join(shipper, PLUGIN_IN_REPO, "config")
        os.makedirs(shipped)
        os.makedirs(os.path.join(shipper, ".claude"))
        own_surface = os.path.join(shipped, "schema.md")
        with open_surface(SURFACE) as handle:
            installed_text = handle.read()
        struck, landed = _surface_without_marker(installed_text, "host.kind")
        check(
            "the planted surface really drops the marker it names",
            landed and "host.kind" not in surface_facts(struck)["required"],
            "the strike was a no-op, so the arm below would pass on nothing",
        )
        with open(own_surface, "w", encoding="utf-8") as handle:
            handle.write(struck)
        check(
            "a skills root that ships a surface is held to its own copy",
            surface_for(shipper) == own_surface,
            f"resolved {surface_for(shipper)!r}",
        )

        # The measured failure, as an assertion: a configuration missing a key
        # the *installed* surface marks required, in a tree whose own surface
        # does not mark it. This is what every work tree cut before a newly
        # marked key looked like, and it held every guard that reads a
        # configuration to nothing in a project that had configured them.
        stated = os.path.join(shipper, CONFIG_PATH)
        with open(stated, "w", encoding="utf-8") as handle:
            handle.write(_dump_yaml(_without(_a_valid_example(), "host.kind")))
        load_refused: str | None
        try:
            load(shipper, check_paths=False)
            load_refused = None
        except ConfigError as error:
            load_refused = error.key
        check(
            "a tree is held to the surface it ships, not the installed one",
            load_refused is None,
            f"refused on {load_refused!r}",
        )

        # The same copy shipped as this surface is laid out: an index naming no rule, and the
        # text in parts beside it. The index is still what resolves, and the parts are what is
        # read -- an index read alone states no key, and every one would read as unstated.
        title, body = struck.split("\n", 1)
        second_at = body.index("\n## ", body.index("\n## ") + 1)
        split_dir = os.path.splitext(own_surface)[0]
        os.makedirs(split_dir)
        for name, text in (("00-first.md", body[:second_at + 1]),
                           ("01-rest.md", body[second_at + 1:])):
            with open(os.path.join(split_dir, name), "w", encoding="utf-8") as handle:
                handle.write(text)
        with open(own_surface, "w", encoding="utf-8") as handle:
            handle.write(f"{title}\n\n- [first](schema/00-first.md)\n- [rest](schema/01-rest.md)\n")
        with open(os.path.join(split_dir, "00-first.md"), "r+", encoding="utf-8") as handle:
            first = handle.read()
            handle.seek(0)
            handle.write(f"{title}\n{first}")
        check(
            "a skills root that ships a split surface resolves to its index",
            surface_for(shipper) == own_surface,
            f"resolved {surface_for(shipper)!r}",
        )
        check(
            "a split surface is read from its parts",
            surface_parts(own_surface) == [os.path.join(split_dir, "00-first.md"),
                                           os.path.join(split_dir, "01-rest.md")]
            and surface_facts(read_surface(own_surface))["required"]
            == surface_facts(struck)["required"],
            f"parts {surface_parts(own_surface)!r}",
        )
        try:
            load(shipper, check_paths=False)
            load_refused = None
        except ConfigError as error:
            load_refused = error.key
        check(
            "a tree is held to the split surface it ships, not the installed one",
            load_refused is None,
            f"refused on {load_refused!r}",
        )
        for name in os.listdir(split_dir):
            os.remove(os.path.join(split_dir, name))
        os.rmdir(split_dir)

        # And the must-stay-red side, which is what makes the arm above a
        # measurement rather than a configuration that happens to load: the same
        # file, with the shipped surface taken away, is refused naming the key.
        os.remove(own_surface)
        try:
            load(shipper, check_paths=False)
            load_refused = None
        except ConfigError as error:
            load_refused = error.key
        check(
            "and to the installed surface where it ships none",
            load_refused == "host.kind",
            f"refused on {load_refused!r}",
        )

    # The two refusals that happen before there is a configuration to validate.
    for label, text in (
        ("a configuration that is not valid YAML", "host:\n  kind: github\n   repo: x\n"),
        ("a configuration that is not a block of keys", "- just\n- a list\n"),
    ):
        try:
            load_text(text, EXAMPLES)
            load_refused = None
        except ConfigError as error:
            load_refused = error.key
        check(f"{label} is refused, naming the file", load_refused == CONFIG_PATH,
              f"reported {load_refused!r}")

    # The repository this plugin sits in, when it has a configuration of its
    # own. Without this the one config the project actually runs on is held by
    # nothing: corrupting it left both gates green while the reader refused it.
    own = os.path.join(REPO_ROOT, CONFIG_PATH)
    if os.path.exists(own):
        try:
            own_config = load(REPO_ROOT)
            print(f"  ok    this repository's own {CONFIG_PATH} loads")
            unavailable_lines = own_config.unavailable()
            check(
                "it reports every absence that stops a role, naming the key",
                all(
                    any(key in line for line in unavailable_lines)
                    for key in _load_bearing_absences(own_config)
                ),
                f"reported {unavailable_lines!r}",
            )
            # ⛔ And every facet whose carrier this configuration states as
            # `none` is named in that report. Derived from the surface's own
            # `# absent_reason` marker rather than listed, so a facet that grows
            # an absent case is covered here the moment it is declared -- and
            # the arm that reports it is held by something. Found by review on
            # this change: the facet's own branch could be deleted whole and
            # every assertion in this file still passed, which is the shape the
            # retired required-key table is remembered for.
            for facet in sorted(own_config.facts.get("absent_reason", {})):
                if own_config.get(f"{facet}.carrier") != "none":
                    continue
                # ⚠️ The facet's own name rather than its dotted path, because
                # that is what the report names: `unavailable()` writes "No
                # due_date is carried" for a § 4 facet and the dotted key for
                # one that has a key of its own. Asserting the path would have
                # been an assertion about this test's spelling.
                facet_name = facet.rpartition(".")[2]
                check(
                    f"and names `{facet_name}` among them, its carrier being none",
                    any(facet_name in line for line in unavailable_lines),
                    f"reported {unavailable_lines!r}",
                )
            # ⛔ The absences that are a stated *empty list* rather than a
            # carrier, each held the same way and for the same reason: this
            # repository writes every one of them, so each branch runs in this
            # suite and nothing read its output. Found by review on the § 19
            # change, where that facet's report line could be deleted whole with
            # every assertion here still green.
            for path, prose_line in (
                ("host.checks", "the host runs no checks"),
                ("checks_local", "no local check is stated"),
                ("spend_guard.deny", "no command is denied as a spend"),
                # ⚠️ Two of these were **wrong** while nothing read the column:
                # the report says "on another machine" and "produces output
                # nothing bounds", and the strings here paraphrased both. Found
                # by making the match read them.
                ("live_guard.session_tools", "no command opens a session on another machine"),
                ("context_guard.unbounded", "no command produces output nothing bounds"),
                ("context_guard.result_limit_chars", "no result is replaced"),
                (EXEMPT_CLASSES_PATH, "no change is exempt from the loop"),
                ("deploy", "no deploy target is stated"),
            ):
                if own_config.get(path):
                    continue
                # ⛔ The match is the **path and the prose together**, and the
                # second half is what makes it an assertion. The prose column sat
                # here unread while the arm matched the path alone, so an entry
                # whose key is a substring of any other line passed with its own
                # branch deleted -- measured on this change, where `deploy`
                # matched the word *deployed* inside a neighbouring facet's
                # reason and the plant stayed green. ⚠️ Compared case-blind,
                # because every one of these lines opens a sentence.
                lowered = [line.lower() for line in unavailable_lines]
                check(
                    f"and names `{path}` among them, the project stating it empty",
                    any(path in line for line in unavailable_lines)
                    and any(prose_line.lower() in line for line in lowered),
                    f"reported {unavailable_lines!r}",
                )
            # § 25's arms, which only a project running the memory third reaches
            # -- this one does, so they are held here rather than over the
            # examples. ⛔ Asserted on what each arm names and not on a count:
            # this project takes the `derived` carrier, so both the unclosed
            # halves and the refusal from a tree have to be in the report, and a
            # suite counting lines would pass with either of them deleted.
            if MEMORY_THIRD in as_list(own_config.get("session.parts")):
                for memory_key, memory_stated in (
                    ("memory.carrier", own_config.get("memory.carrier") == "derived"),
                    (
                        "memory.write_from",
                        own_config.get("memory.write_from") == "main_tree",
                    ),
                ):
                    if not memory_stated:
                        continue
                    check(
                        f"and names `{memory_key}` among them, this project stating it",
                        any(memory_key in line for line in unavailable_lines),
                        f"reported {unavailable_lines!r}",
                    )
            # § 30's two arms, in both directions apiece. ⛔ The negative is what
            # makes the positive above worth asserting -- a branch that printed
            # its line for every project would satisfy a one-directional check
            # while saying nothing -- and the second arm is one **no shipped
            # configuration reaches**: every example that carries a destination
            # also carries a class, so the line about the destination deciding
            # nothing has to be planted or it is a branch nothing can fail.
            exempting = _refused_or_reported(
                _an_exempt_class_of({"name": "prose", "paths": ["docs/*"]})(
                    _a_valid_example()
                )
            )
            check(
                "and a project that does exempt a class is not told that",
                not any(
                    "No change is exempt from the loop" in line for line in exempting
                ),
                f"reported {exempting!r}",
            )
            idle = _refused_or_reported(
                _with(
                    _an_exempt_class_of()(_a_valid_example()),
                    EXEMPT_DESTINATION_PATH,
                    "release/current",
                )
            )
            check(
                "a destination with no class to route is reported as deciding nothing",
                any(EXEMPT_DESTINATION_PATH in line for line in idle),
                f"reported {idle!r}",
            )
            check(
                "and a project whose classes route something is not told that",
                not any(EXEMPT_DESTINATION_PATH in line for line in exempting),
                f"reported {exempting!r}",
            )
            # ⛔ The § 25 arm no shipped configuration reaches, asserted in both
            # directions over one key. Every example running the memory third
            # cuts a tree per item, so the line about `write_from` deciding
            # nothing would otherwise be a branch nothing can fail -- and the
            # negative is asserted with it, or the arm would pass by printing
            # that line always.
            inert = _refused_or_reported(_an_in_place_memory_project())
            check(
                "a project that cuts no tree is told `write_from` decides nothing",
                any("decides nothing" in line for line in inert),
                f"reported {inert!r}",
            )
            check(
                "and a project that cuts one is not told that",
                not any("decides nothing" in line for line in unavailable_lines),
                f"reported {unavailable_lines!r}",
            )
            # ⛔ The accepted side of § 10's `room` keys: a least `wait_holds_for` that
            # rose for every resource would refuse a project stating no `room`.
            for label, states_room in (
                ("a resource stating `room`, its grace, its limit and the least line it admits",
                 _a_resource_of(room="a-command", room_grace=60, room_timeout=8, wait_up_to=60,
                                wait_holds_for=WAIT_HOLDS_LEAST_ASKING_ROOM)),
                ("a resource stating no `room` and the shorter line that leaves it",
                 _a_resource_of(wait_up_to=60, wait_holds_for=WAIT_HOLDS_LEAST)),
            ):
                came_back = _refused_or_reported(states_room(_a_valid_example()))
                check(f"{label} is accepted",
                      not any(line.startswith("refused ") for line in came_back),
                      f"reported {came_back!r}")
            # ⛔ § 26's two arms, which **no shipped configuration reaches** --
            # every example states the file kind and a directory for it -- and
            # which nothing held: both `out.append` blocks could be deleted whole
            # and every assertion in this file stayed green. Asserted in both
            # directions over one key apiece, for the reason the arm above is: a
            # branch that always printed its line would pass a one-directional
            # check.
            valid = _a_valid_example()
            no_store = _refused_or_reported(
                _with(copy.deepcopy(valid), "day_log.destination.kind", NO_DESTINATION)
            )
            check(
                "a project whose destination kind is `none` is told it has nowhere to record",
                any("nowhere to record it" in line for line in no_store),
                f"reported {no_store!r}",
            )
            check(
                "and a project that states a store is not told that",
                not any("nowhere to record it" in line for line in unavailable_lines),
                f"reported {unavailable_lines!r}",
            )
            unaddressed = copy.deepcopy(valid)
            _block_at(unaddressed, "day_log", "destination").pop(OUT_DIR_KEY, None)
            missing_dir = _refused_or_reported(unaddressed)
            check(
                "a project on the file kind with no directory is told the key is unset",
                any(f"`{OUT_DIR_PATH}` is not set" in line for line in missing_dir),
                f"reported {missing_dir!r}",
            )
            check(
                "and a project that states one is not told that",
                not any(f"`{OUT_DIR_PATH}` is not set" in line for line in unavailable_lines),
                f"reported {unavailable_lines!r}",
            )
            # ⛔ And the same absence as a **load-bearing** one, which is a second
            # list with a second condition -- the carrier as well as the kind --
            # so it is asserted in both directions of that condition too.
            absences = _load_bearing_absences(
                _resolve(unaddressed, EXAMPLES, surface, False)
            )
            check(
                "and it is named as a load-bearing absence, the carrier being mapped",
                OUT_DIR_PATH in absences,
                f"named {absences!r}",
            )
            # ⛔ § 9's chat arm, in both directions over one key, for the reason
            # § 26's two above are: a branch that printed its line for every
            # project would satisfy a one-directional check while saying nothing.
            # ⚠️ This repository states `none`, so the positive side is the live
            # report rather than a fixture, and the negative is taken from
            # whichever example states a kind that reads an archive.
            check(
                "a project with no chat evidence is told the stream is absent",
                any(f"`{CHAT_STREAM}` stream is absent" in line for line in unavailable_lines),
                f"reported {unavailable_lines!r}",
            )
            with_chat = _example_meeting(
                CHAT_KIND_PATH, _a_chat_kind_that_reads_an_archive()
            )
            check(
                "an example states a chat kind that reads an archive",
                with_chat is not None,
            )
            if with_chat is not None:
                chatty = _refused_or_reported(with_chat)
                check(
                    "and a project that carries chat evidence is not told that",
                    not any(
                        f"`{CHAT_STREAM}` stream is absent" in line for line in chatty
                    ),
                    f"reported {chatty!r}",
                )
            carrierless = copy.deepcopy(unaddressed)
            as_block(carrierless.get("carriers", {})).pop("day_log", None)
            check(
                "while a project that maps no day-log carrier is not missing a store",
                OUT_DIR_PATH
                not in _load_bearing_absences(
                    _resolve(carrierless, EXAMPLES, surface, False)
                ),
                "an absent store was named for a project that runs the role never",
            )
            # The resolved identity, which is the only guard § 1 has against a
            # role run from a sibling project: the reader says which root it
            # resolved and which file it read, both absolute, for the role to
            # name before it acts.
            resolved_identity = own_config.to_dict()
            check(
                "a resolution reports the skills root it resolved, absolutely",
                resolved_identity.get("skills_root") == os.path.abspath(REPO_ROOT),
                f"reported {resolved_identity.get('skills_root')!r}",
            )
            check(
                "a resolution reports the configuration file it read, absolutely",
                resolved_identity.get("config_path") == os.path.abspath(own),
                f"reported {resolved_identity.get('config_path')!r}",
            )
            # And which surface ruled, now that two copies can answer. ⚠️ This
            # root is the primary checkout the plugin is installed from, so the
            # two answers coincide here -- what the assertion holds is that the
            # resolution states one at all, the arms above holding that it
            # resolves the right one where they differ.
            check(
                "a resolution reports the surface it was held to, absolutely",
                resolved_identity.get("surface_path") == os.path.abspath(surface_for(REPO_ROOT)),
                f"reported {resolved_identity.get('surface_path')!r}",
            )
        except ConfigError as error:
            failures += 1
            print(f"  FAIL  this repository's own {CONFIG_PATH}: {error}")

    print("\n§ 33, the deploy targets -- and the green side every plant above reddens:")
    # ⛔ The plants are all red by construction, so none of them says a correct
    # target loads -- and the arm that matters most here is the one no refusal
    # can reach: `not_live: false`. A reader that refused it, or read the key for
    # presence, would redden nothing in the list above while making every live
    # target in every adopter's file unconfigurable.
    for label, target_keys in (
        ("a live target states its liveness as `false` and loads",
         {"not_live": False}),
        ("a target the session is the only user of loads", {"not_live": True}),
        # ⚠️ Not a second spelling of the arm above it: the fixture's own
        # defaults are a `command` target with nothing optional, and this one is
        # the shape that carries the most -- a dispatch with a ref and inputs.
        # Written as `{}` first, which asserted exactly what the previous arm did.
        ("a dispatch carrying a ref and the inputs it always sends loads",
         {"invoke": "dispatch", "command": _ABSENT, "ref": "a-ref",
          "workflow": _a_workflow_the_example_states(),
          "inputs": {"an-input": "a-value"}}),
        ("a target handed to a person names a workflow, a ref and no command",
         {"invoke": "by_hand", "command": _ABSENT, "ref": "a-ref",
          "workflow": _a_workflow_the_example_states()}),
        ("a target with a precondition the invocation does not check loads",
         {"requires": ["a credential this repository may not hold"]}),
        # ⛔ The publishing half's green side, which the plants below cannot
        # reach either. ⚠️ `publishes: false` is this facet's `not_live: false`:
        # read for truth it is the whole point of the key, and read for presence
        # the key written `false` would publish a grouping nobody asked to.
        ("a target scoped to the grouping its project plans in, publishing it, loads",
         {"grouping": _a_grouping_the_example_plans_in(), "publishes": True}),
        ("and the same target not publishing it loads too",
         {"grouping": _a_grouping_the_example_plans_in(), "publishes": False}),
        # ⛔ A precondition over the batch's own candidates, which is the arm
        # that holds `requires_role` independent of `grouping`: the shape is a
        # release refused while an item has not reached a lower environment's
        # role, on a project planning in no grouping at all.
        ("a precondition read over the batch's candidates, with no grouping named, loads",
         {"requires_role": _a_role_some_status_maps(), "batch": "a-batch-command"}),
        # ⛔ And the other arm of the same key, which is the shape this facet's
        # first acceptance condition is written about: a precondition read over a
        # **grouping's** items, with no `batch` on the target at all. ⚠️ Asserted
        # because nothing else here reaches it — the arm above carries a batch and
        # the two arms above that carry no precondition, so the combination the
        # rule exists for was the one configuration no plant and no example held.
        ("a precondition read over a grouping's items, with no batch, loads",
         {"grouping": _a_grouping_the_example_plans_in(),
          "requires_role": _a_role_some_status_maps()}),
        # ⛔ And the whole publishing half at once, which is what an adopter
        # writes on a release target: a grouping, a bar over it, an advance, a
        # batch to make it over, and the mark.
        ("a target carrying the publishing half whole loads",
         {"grouping": _a_grouping_the_example_plans_in(),
          "requires_role": _a_role_some_status_maps(),
          "publishes": True,
          "advances": _a_role_some_status_maps(),
          "batch": "a-batch-command"}),
        # ⛔ § 33's `excludes`, the shape the item names: a bar over a grouping
        # leaving the release's own tracking items out by label and by type.
        ("a precondition leaving the release's own items out by label and type loads",
         {"grouping": _a_grouping_the_example_plans_in(),
          "requires_role": _a_role_some_status_maps(),
          EXCLUDES: {"labels": ["release"], "types": ["Chore"]}}),
    ):
        deploying = _a_valid_example()
        deploying["deploy"] = [_a_deploy_target(**target_keys)]
        refusal = _refused(deploying)
        check(label, refusal is None, f"refused on {refusal!r}")

    _advance_requires_suite(check, surface)
    _after_verified_suite(check, surface)
    _grouping_value_suite(check, surface)
    _not_implemented_suite(check, surface)

    _undeclared_suite(check)
    _parser_suite(check)
    _unread_suite(check)
    _suggested_suite(check)
    _rules_files_suite(check)
    _untracked_in_tree_suite(check)
    _open_questions_suite(check)
    _type_check_suite(check)
    _performance_suite(check)
    _product_documents_suite(check)

    print("\n§ 33's choices, resolved for one run:")

    def choosing(*handed: str, **overrides: Value | _Absent) -> Block | str:
        deploying = _a_valid_example()
        deploying["deploy"] = [_a_deploy_target(**overrides)]
        with open_surface(SURFACE) as handle:
            facts = surface_facts(handle.read())
        try:
            return _resolve(deploying, EXAMPLES, facts, False).deploy_target(
                _text_at(deploying, "deploy", 0, "name"), list(handed)
            )
        except ConfigError as error:
            return error.key

    placed: Block = {
        "command": "ship {choose:scope} --only={choose:parts} '{choose:scope}'",
        "choices": [
            _a_choice(),
            _a_choice(name="parts", values=["one", "two", "three"],
                      default=["three", "one"], joined_by=",", warnings=_ABSENT),
        ],
    }
    for label, handed, wanted in (
        ("a run that chooses nothing takes every default, in the declared order", (),
         "ship some --only=one,three 'some'"),
        ("a chosen value is put everywhere the command places it", ("scope=all",),
         "ship all --only=one,three 'all'"),
        ("several values are joined in the declared order",
         ("parts=three", "parts=two"), "ship some --only=two,three 'some'"),
    ):
        picked = choosing(*handed, **placed)
        check(label, isinstance(picked, dict) and picked["command"] == wanted,
              f"answered {picked!r}")
    picked = choosing("scope=all", **placed)
    check(
        "the answer carries each value, whether it was chosen, and its warning alone",
        isinstance(picked, dict) and picked["choices"] == [
            {"name": "scope", "value": "all", "chosen": True, "warnings": ["slow"]},
            {"name": "parts", "value": "one,three", "chosen": False, "warnings": []},
        ],
        f"answered {picked!r}",
    )
    picked = choosing(**placed)
    check(
        "and a value nothing was declared about carries no warning",
        isinstance(picked, dict) and not _at(picked, "choices", 0, "warnings"),
        f"answered {picked!r}",
    )
    warned: Block = {**placed, "choices": [_a_choice(default="all"), _at(placed, "choices", 1)]}
    picked = choosing(**warned)
    check(
        "a default a warning is declared for carries it",
        isinstance(picked, dict) and _at(picked, "choices", 0, "warnings") == ["slow"],
        f"answered {picked!r}",
    )
    for label, handed, key in (
        ("a value outside the declaration", ("scope=most",), "deploy.choices.scope"),
        ("a value that would run a second command", ("scope=all; rm",),
         "deploy.choices.scope"),
        ("an empty value", ("scope=",), "deploy.choices.scope"),
        ("a choice the target does not declare", ("other=all",), "deploy.choices"),
        ("a choice with no value", ("scope",), "deploy.choices"),
        ("two values for a choice that takes one", ("scope=all", "scope=some"),
         "deploy.choices.scope"),
        ("one value handed over twice", ("parts=one", "parts=one"),
         "deploy.choices.parts"),
    ):
        picked = choosing(*handed, **placed)
        check(f"{label} is a stop", picked == key, f"answered {picked!r}")
    dispatched: dict[str, Value | _Absent] = {
        "invoke": "dispatch", "command": _ABSENT, "ref": "a-ref",
        "workflow": _a_workflow_the_example_states(),
    }
    for reached in ("dispatch", "by_hand"):
        picked = choosing("scope=all of it", **_overrides({
            **dispatched, "invoke": reached, "inputs": {"always": "sent"},
            "choices": [_a_choice(values=["some", "all of it"], warnings=_ABSENT)],
        }))
        check(
            f"a {reached} carries the chosen input beside the ones it always sends",
            isinstance(picked, dict)
            and picked["inputs"] == {"always": "sent", "scope": "all of it"}
            and picked["workflow"] == dispatched["workflow"] and picked["ref"] == "a-ref",
            f"answered {picked!r}",
        )
        check(
            f"and the answer says it is reached by {reached}",
            isinstance(picked, dict) and picked["reached_by"] == reached, f"answered {picked!r}",
        )
    picked = choosing("side=" + _the_sides()[1], "scope=all", **_overrides({
        **dispatched, "inputs": {"always": "sent"},
        "choices": [_a_choice(), _a_side_choice()],
        "live_data_step": _a_live_data_step(order="{choose:side}"),
    }))
    check(
        "a choice a live data step's side places is sent to the host as no input (§ 35)",
        isinstance(picked, dict) and picked["inputs"] == {"always": "sent", "scope": "all"},
        f"answered {picked!r}",
    )

    def stepping(*handed: str, **overrides: Value | _Absent) -> Value:
        deploying = _a_valid_example()
        deploying["deploy"] = [_a_deploy_target(**overrides)]
        with open_surface(SURFACE) as handle:
            facts = surface_facts(handle.read())
        try:
            read = _resolve(deploying, EXAMPLES, facts, False).live_data_step(
                _text_at(deploying, "deploy", 0, "name"), list(handed)
            )
        except ConfigError as error:
            return error.key
        return _at(read, "steps", 0)

    before, after = _the_sides()
    sided: Block = {
        "choices": [_a_side_choice()],
        "live_data_step": _a_live_data_step(
            order="{choose:side}", sides={"backup": before}),
    }
    for label, handed, side, chosen in (
        ("a step read with no choice takes the choice's default side", (), before, False),
        ("and read with the other side chosen, takes it", ("side=" + after,), after, True),
    ):
        step_read = stepping(*handed, **sided)
        check(
            label,
            isinstance(step_read, dict) and step_read["order"] == side
            and step_read["sides"] == {"backup": before, "preview": None,
                                 "rehearse": None, "apply": side}
            and step_read["side_chosen"] == [{
                "name": "side", "value": side, "chosen": chosen,
                "warnings": ["the new code serves first"] if side == after else [],
                "places": ["order"],
            }],
            f"answered {step_read!r}",
        )
    step_read = stepping("side=whenever", **sided)
    check(
        "a side the choice does not allow is refused by § 33's own resolution",
        step_read == "deploy.choices.side", f"answered {step_read!r}",
    )
    step_read = stepping(**{"live_data_step": _a_live_data_step(order=after)})
    check(
        "a step stating a fixed order is read exactly as stated, with no chosen side",
        isinstance(step_read, dict) and step_read["order"] == after
        and step_read["side_chosen"] == [],
        f"answered {step_read!r}",
    )

    picked = choosing(**placed)
    check(
        "and a command's answer says the same beside its root's own form",
        isinstance(picked, dict) and picked["reached_by"] == "command", f"answered {picked!r}",
    )
    # A project that states no choice keeps every command it had, the placement's
    # own spelling included.
    picked = choosing(command="ship {choose:scope}")
    check(
        "a target declaring no choice has its command run as written",
        isinstance(picked, dict) and picked["command"] == "ship {choose:scope}"
        and picked["choices"] == [],
        f"answered {picked!r}",
    )
    picked = choosing("scope=all", command="ship it")
    check("and is handed no choice", picked == "deploy.choices", f"answered {picked!r}")
    collected = _a_collection_example()
    if collected is not None and _a_target_stating(COMMAND_ROOT_REF) >= 0:
        stating_entry = _block_at(_get(collected, "deploy"), _a_target_stating(COMMAND_ROOT_REF))
        stating_entry["command"] = "ship {choose:scope}"
        stating_entry["choices"] = [_a_choice()]
        with open_surface(SURFACE) as handle:
            collected_config = _resolve(collected, EXAMPLES, surface_facts(handle.read()), False)
        resolved_target = collected_config.deploy_target(_text_at(stating_entry, "name"))
        direct = collected_config.root(_text_at(stating_entry, DEPLOY_CODE_ROOT)).command(
            "ship some", _text_at(stating_entry, COMMAND_ROOT_REF)
        )
        check(
            "the command is resolved in the repository and the root the target names",
            {key: resolved_target.get(key) for key in direct} == direct
            and resolved_target[DEPLOY_CODE_ROOT] == stating_entry[DEPLOY_CODE_ROOT],
            f"answered {resolved_target!r}, where the root answers {direct!r}",
        )
    print("\n§ 33's batch command, as each purpose runs it:")

    def batching(*handed: str, commit: str | None = None, **overrides: Value | _Absent) -> Block | str:
        deploying = _a_valid_example()
        deploying["deploy"] = [_a_deploy_target(**overrides)]
        with open_surface(SURFACE) as handle:
            facts = surface_facts(handle.read())
        try:
            return _resolve(deploying, EXAMPLES, facts, False).deploy_batch(
                _text_at(deploying, "deploy", 0, "name"), list(handed), commit
            )
        except ConfigError as error:
            return error.key

    role = _a_role_some_status_maps()
    sha = "0123abc"
    whole: Block = {
        "command": "ship {choose:scope}", "choices": [_a_choice()],
        "batch": "carried {deploy:target} {deploy:commit} {deploy:purpose} {choose:scope}",
    }
    for label, purpose_keys, wanted_purposes in (
        ("a target that moves nothing and holds no bar runs it once, to report",
         {}, ["report"]),
        ("a target that advances runs it for the advance",
         {"advances": role}, ["advance"]),
        ("a bar over no grouping runs it for the precondition too",
         {"advances": role, "requires_role": role}, ["advance", "precondition"]),
        ("a bar alone runs it for the precondition alone",
         {"requires_role": role}, ["precondition"]),
        ("a bar over a grouping is that grouping's to answer, not the batch's",
         {"advances": role, "requires_role": role,
          "grouping": _a_grouping_the_example_plans_in()}, ["advance"]),
    ):
        batched = batching("scope=all", commit=sha, **whole, **purpose_keys)
        check(
            label,
            isinstance(batched, dict)
            and [_at(one, "purpose") for one in _list_at(batched, "purposes")]
            == wanted_purposes,
            f"answered {batched!r}",
        )
    batched = batching("scope=all", commit=sha, **whole, advances=role)
    check(
        "the target, the commit, the purpose and the run's own choice reach the command",
        isinstance(batched, dict)
        and _at(batched, "purposes", 0, "command") == f"carried a-target {sha} advance all",
        f"answered {batched!r}",
    )
    batched = batching(commit=sha, **whole, advances=role)
    check(
        "a choice the run left out reaches the batch as its default",
        isinstance(batched, dict) and _text_at(batched, "purposes", 0, "command").endswith(" some"),
        f"answered {batched!r}",
    )
    batched = batching(batch="carried", advances=role)
    check(
        "a batch placing nothing is run as written, with no commit asked for",
        isinstance(batched, dict) and _at(batched, "purposes", 0, "command") == "carried",
        f"answered {batched!r}",
    )
    batched = batching()
    check(
        "a target with no batch has no purpose to run",
        isinstance(batched, dict) and batched["batch"] is None and batched["purposes"] == [],
        f"answered {batched!r}",
    )
    for label, commit, key in (
        ("a placed commit nobody handed over", None, "deploy.batch"),
        ("a commit that is not an object name", "main; rm", "deploy.batch"),
        ("a commit too short to name one object", "abc", "deploy.batch"),
    ):
        batched = batching(commit=commit, **whole)
        check(f"{label} is a stop", batched == key, f"answered {batched!r}")
    batched = batching("scope=most", commit=sha, **whole)
    check(
        "a choice the target does not allow is refused for the batch as for the go",
        batched == "deploy.choices.scope", f"answered {batched!r}",
    )
    for reached in ("dispatch", "by_hand"):
        batched = batching(commit=sha, **_overrides({
            "invoke": reached, "command": _ABSENT, "ref": "a-ref",
            "workflow": _a_workflow_the_example_states(),
            "choices": [_a_choice()], "batch": "carried {choose:scope}",
        }))
        check(
            f"a {reached} target's batch runs at its code root with its choice placed",
            isinstance(batched, dict) and _at(batched, "purposes", 0, "command") == "carried some",
            f"answered {batched!r}",
        )

    said_text = ""
    try:
        _validate_choices("deploy[0]", {"choices": [_a_choice()]}, _no_facts())
    except ConfigError as refused:
        said_text = refused.key
    check(
        "a surface that has lost a choice's keys is refused, with the key named",
        said_text == "deploy[0].choices", f"reported {said_text!r}",
    )

    print("\n§ 33's tree conditions, the green side:")
    conditions: list[Value] = [
        _a_tree_condition(),
        _a_tree_condition(condition="on_branch", branch="main", holds="both"),
        _a_tree_condition(condition="at_remote_tip", holds="advance"),
        _a_tree_condition(condition="primary_checkout"),
        _a_tree_condition(condition="at_commit", holds="advance"),
    ]
    deploying = _a_valid_example()
    deploying["deploy"] = [_a_deploy_target(tree=conditions)]
    refusal = _refused(deploying)
    check(
        "a target stating every condition, each holding one of the three, loads",
        refusal is None, f"refused on {refusal!r}",
    )
    picked = choosing(tree=conditions)
    check(
        "and the resolved target carries its conditions as stated",
        isinstance(picked, dict) and picked["tree"] == conditions, f"answered {picked!r}",
    )
    picked = choosing()
    check(
        "a target stating no condition answers an empty list rather than omitting it",
        isinstance(picked, dict) and picked["tree"] == [], f"answered {picked!r}",
    )
    said_text = ""
    try:
        _validate_tree(
            "deploy[0]", {"invoke": "command", "tree": [_a_tree_condition()]},
            _no_facts(),
        )
    except ConfigError as refused:
        said_text = refused.key
    check(
        "a surface that has lost a tree condition's keys is refused, with the key named",
        said_text == "deploy[0].tree", f"reported {said_text!r}",
    )

    print("\n§ 33's background run, the green side:")
    deploying = _a_valid_example()
    deploying["deploy"] = [_a_deploy_target(background={"log": "deploy.log"})]
    refusal = _refused(deploying)
    check("a command target stating a background run and its log loads",
          refusal is None, f"refused on {refusal!r}")
    picked = choosing(background={"log": "deploy.log"})
    check(
        "and the resolved target carries the block as stated",
        isinstance(picked, dict) and picked["background"] == {"log": "deploy.log"},
        f"answered {picked!r}",
    )
    picked = choosing()
    check(
        "a target stating none resolves with no background run, invoked as before",
        isinstance(picked, dict) and picked["background"] is None, f"answered {picked!r}",
    )
    said_text = ""
    try:
        _validate_background(
            "deploy[0]", {"invoke": "command", "background": {"log": "deploy.log"}},
            _no_facts(),
        )
    except ConfigError as refused:
        said_text = refused.key
    check(
        "a surface that has lost the background keys is refused where one is stated",
        said_text == "deploy[0].background", f"reported {said_text!r}",
    )
    said_text = None
    try:
        _validate_background("deploy[0]", {"invoke": "command"}, _no_facts())
    except ConfigError as refused:
        said_text = refused.key
    check(
        "and a target stating none still reads against a surface without the fence",
        said_text is None, f"refused on {said_text!r}",
    )

    # ⛔ The one arm the plant list above cannot hold, and it is held on the
    # refusal's **text** rather than on its key. Two rules refuse
    # `deploy[].command_root` — this facet's *the shape never reads it* and
    # § 1's *no root declares it* — so the key says nothing about which fired,
    # and with this facet's rule disabled the key-only plant stayed green.
    beside_a_dispatch = _a_valid_example()
    beside_a_dispatch["deploy"] = [
        _a_deploy_target(
            invoke="dispatch", command=_ABSENT, ref="a-ref",
            workflow=_a_workflow_the_example_states(), command_root="a-root",
        )
    ]
    said_text = _refusal_said(beside_a_dispatch)
    check(
        "a command root beside a dispatch is refused for the shape, not for the root",
        "never reads it" in said_text and "no code root declares" not in said_text,
        f"said {said_text!r}",
    )

    # ⛔ And the facet is **read back**, not merely validated: a role reads a
    # target out of the resolved configuration, so a key the reader accepts and
    # no reader renders is a key nothing holds. ⚠️ The example is found by the
    # facet rather than named, which is every fixture here's rule.
    deploying_example = next(
        (
            data for data in (
                _load_yaml(open(path, encoding="utf-8").read(), CONFIG_PATH)
                for path in _examples()
            )
            if isinstance(data, dict) and _absent_as(_get(data, "deploy"), [])
        ),
        None,
    )
    check(
        "an example carries the facet, so the arms below have a subject",
        deploying_example is not None,
        "no example states a deploy target",
    )
    if deploying_example is not None:
        with open_surface(SURFACE) as handle:
            resolved_config = _resolve(
                deploying_example, EXAMPLES, surface_facts(handle.read()), False
            )
        targets = resolved_config.get("deploy")
        check(
            "the resolved configuration carries the targets the file states",
            isinstance(targets, list)
            and len(targets) == len(_list_at(_get(deploying_example, "deploy"))),
            f"carries {targets!r}",
        )
        check(
            "and each target's own keys come back with it",
            not targets or (isinstance(targets, list) and all(
                isinstance(entry, dict) and {"name", "not_live", "invoke"} <= set(entry)
                for entry in targets
            )),
            f"carries {targets!r}",
        )

    print("\n§ 33's `code_root`, which only a project with two repositories can state:")
    # ⛔ Every arm here is on the **shipped collection** rather than on a block
    # built in this module, for `_command_root_broken`'s reason one facet over:
    # what an adopter copies is what is held, and these rules all turn on two
    # roots declaring different things -- a hand-built pair would be a shape this
    # repository ships nowhere. ⚠️ Which target carries which key is found by
    # shape, so an example that reorders its list is still held.
    collection = _a_collection_example()
    dispatching = _a_target_stating("workflow")
    commanding = _a_target_stating(COMMAND_ROOT_REF)
    declaring, plain = _a_command_root_root(), _a_plain_code_root()
    check(
        "the collection example states targets of both shapes, so these arms have a subject",
        collection is not None and dispatching >= 0 and commanding >= 0
        and bool(declaring) and bool(plain),
        f"dispatching {dispatching}, commanding {commanding}, "
        f"roots {declaring!r} and {plain!r}",
    )
    if collection is not None and dispatching >= 0 and commanding >= 0:
        for label, index, planted_keys, wanted in (
            # ⛔ The requiredness, in the direction only a collection reaches: a
            # target saying nothing about its repository, where there are two.
            ("a target naming no repository, where the project has two",
             dispatching, {DEPLOY_CODE_ROOT: _DROP},
             f"deploy[{dispatching}].{DEPLOY_CODE_ROOT}"),
            ("a repository name no root carries",
             dispatching, {DEPLOY_CODE_ROOT: "a-root-nothing-names"},
             f"deploy[{dispatching}].{DEPLOY_CODE_ROOT}"),
            # ⛔ The union closed, which is the arm this key was added for: the
            # workflow is one the **sibling** root's checks carry, so the entry
            # is correct against the project and wrong against its own act.
            # ⚠️ Planted by moving the root rather than the workflow, so the
            # name is one some root really states -- a made-up name would redden
            # on the no-root-states-it arm and assert nothing about the union.
            ("a target naming the sibling repository's workflow",
             dispatching, {DEPLOY_CODE_ROOT: plain},
             f"deploy[{dispatching}].workflow"),
            ("a target naming the sibling repository's command root",
             commanding, {DEPLOY_CODE_ROOT: plain},
             f"deploy[{commanding}].{COMMAND_ROOT_REF}"),
            # ⛔ And § 1's flag reaching a target, which nothing could answer
            # while the repository went unstated.
            ("a command target with no root, under a repository that runs none",
             commanding, {COMMAND_ROOT_REF: _DROP},
             f"deploy[{commanding}].{COMMAND_ROOT_REF}"),
        ):
            root_refusal = _deploy_root_broken(index, **planted_keys)
            check(f"{label} is refused", root_refusal == wanted, f"refused on {root_refusal!r}")
        # ⛔ The green side, and it is not the unedited example: moving a target
        # to the sibling repository **and** its workflow with it has to load, or
        # the rule above would be refusing the repository rather than the
        # disagreement between the two keys.
        moved = _block_at(_a_collection_example())
        moved_entry = _block_at(_get(moved, "deploy"), dispatching)
        moved_entry[DEPLOY_CODE_ROOT] = plain
        moved_entry["workflow"] = _a_workflow_the_root_states(moved, plain)
        _keep_refusals_in(moved)
        refusal = _refused(moved)
        check(
            "a target moved to the other repository, with that repository's own workflow, loads",
            refusal is None,
            f"refused on {refusal!r}",
        )

    print("\n§ 35, the live data step -- the green side, and the surface arm no plant reaches:")
    # ⛔ The plants are all red by construction, so none of them says a correct
    # step loads -- and the arms that matter most here are the three no refusal
    # can reach: a target that omits the block entirely, which must stay a
    # deploy exactly as § 33 leaves it; and the two false-refusal bounds on the
    # answer rule, each a legitimate command that a slightly wider rule would
    # refuse.
    for label, step_keys in (
        ("a target that writes no live data omits the block and loads",
         {"live_data_step": _ABSENT}),
        ("a step with no rehearsal loads, that being the key § 35 lets a block omit",
         {"live_data_step": _a_live_data_step()}),
        ("and the same step with a rehearsal stated loads",
         {"live_data_step": _a_live_data_step(rehearse="a-dry-run")}),
        # ⛔ The preview in both of the shapes § 35 states for where it lands, and
        # beside no rehearsal -- the target the key was written for.
        ("a step with a preview printing its writes and no rehearsal loads",
         {"live_data_step": _a_live_data_step(preview={"run": "a-listing-of-writes"})}),
        ("a step with a preview written to a stated path loads",
         {"live_data_step": _a_live_data_step(
             preview={"run": "a-listing-of-writes", "at": "pending.txt"})}),
        ("a preview after the invocation, ahead of the rehearsal and the write, loads",
         {"live_data_step": _a_live_data_step(
             preview={"run": "a-listing-of-writes"}, rehearse="a-dry-run",
             order=_the_sides()[0],
             sides={"preview": _the_sides()[1], "rehearse": _the_sides()[1],
                    "apply": _the_sides()[1]})}),
        # ⚠️ Both members of each alternation, written out rather than sampled:
        # the fixture carries the surface's *first* member, so an arm that
        # exercised only the fixture would say nothing about the second -- and the
        # second of `apply_by` is the one that runs the irreversible command.
        ("a step whose write the procedure performs loads",
         {"live_data_step": _a_live_data_step(apply_by="procedure")}),
        ("a step whose write a person performs loads",
         {"live_data_step": _a_live_data_step(apply_by="person")}),
        ("a step that runs before the invocation loads",
         {"live_data_step": _a_live_data_step(order="before_invoke")}),
        ("a step that runs after the invocation loads",
         {"live_data_step": _a_live_data_step(order="after_invoke")}),
        # ⛔ § 35's stated absence of a dump, on a live target and on one that is
        # not: the reason licenses it, never the target's liveness.
        ("a step that says why it takes no backup loads",
         {"live_data_step": _a_live_data_step(
             backup={"absent_reason": "the staging store is rebuilt nightly"})}),
        ("a step taking no backup loads on a target that is not live",
         {"not_live": True, "live_data_step": _a_live_data_step(
             backup={"absent_reason": "the staging store is rebuilt nightly"})}),
        ("a step taking no backup, with its other phases placed, loads",
         {"live_data_step": _a_live_data_step(
             backup={"absent_reason": "the staging store is rebuilt nightly"},
             rehearse="a-dry-run",
             sides={"rehearse": _the_sides()[0], "apply": _the_sides()[1]})}),
        # ⛔ A backup the step does not take has no side of its own: were it
        # placed where `order` says, an order after the invocation would put it
        # behind a rehearsal placed before, and refuse a step that is sound.
        ("a step taking no backup, its rehearsal before an order after, loads",
         {"live_data_step": _a_live_data_step(
             backup={"absent_reason": "the staging store is rebuilt nightly"},
             rehearse="a-dry-run", order=_the_sides()[1],
             sides={"rehearse": _the_sides()[0]})}),
        # ⛔ The first false-refusal bound: a write that takes its statements on
        # standard input redirects a **file** into the command. A rule refusing
        # every redirect would refuse it, which is the direction this bound
        # exists to hold.
        ("an apply that redirects its payload in from a file loads",
         {"live_data_step": _a_live_data_step(apply="a-write < a-statement-file")}),
        # ⛔ The second bound: a pipe whose left-hand side is work rather than an
        # answer. An apply may reach its store through a chain, and a rule that
        # matched any `|` would refuse it.
        ("an apply that pipes real work into the write loads",
         {"live_data_step": _a_live_data_step(apply="a-reader a-file | a-write")}),
        # ⚠️ And a flag that suppresses a prompt, which § 35 states outright is
        # not matched: one project's *assume yes* is another's ordinary argument,
        # and a reader guessing at that would refuse configurations it cannot read.
        ("an apply carrying a flag that suppresses a prompt loads",
         {"live_data_step": _a_live_data_step(apply="a-write --assume-yes")}),
        # ⛔ The two shapes § 35's several-steps subsection exists for: a dump
        # before the deploy and the write after it, and several writes on one
        # target falling on both sides.
        ("a backup before the invocation and the write after it loads",
         {"live_data_step": _a_live_data_step(
             rehearse="a-dry-run", order=_the_sides()[0],
             sides={"rehearse": _the_sides()[1], "apply": _the_sides()[1]})}),
        ("several named steps on one target, on both sides, load",
         {"live_data_step": [
             _a_listed_step("before", order=_the_sides()[0]),
             _a_listed_step("after", order=_the_sides()[1]),
             _a_listed_step("split", order=_the_sides()[0],
                            sides={"apply": _the_sides()[1]}),
         ]}),
        # ⚠️ And a side that repeats what `order` already says, which is not a
        # placement out of order and must not read as one.
        ("a side naming the side order already states loads",
         {"live_data_step": _a_live_data_step(
             order=_the_sides()[0], sides={"apply": _the_sides()[0]})}),
        # ⛔ A side chosen for one run, from a § 33 choice the target declares --
        # placed in `order`, and in one phase's side with the dump fixed before.
        # The command places no choice: the step's side is what the choice reaches.
        ("a step whose order is a choice between both sides loads",
         {"choices": [_a_side_choice()],
          "live_data_step": _a_live_data_step(order="{choose:side}")}),
        ("a step whose write's side is a choice, its dump fixed before, loads",
         {"choices": [_a_side_choice()],
          "live_data_step": _a_live_data_step(
              rehearse="a-dry-run", order=_the_sides()[0],
              sides={"rehearse": "{choose:side}", "apply": "{choose:side}"})}),
        ("a chosen side on a dispatching target loads",
         {"invoke": "dispatch", "command": _ABSENT, "ref": "a-ref",
          "workflow": _a_workflow_the_example_states(),
          "choices": [_a_side_choice()],
          "live_data_step": _a_live_data_step(order="{choose:side}")}),
        ("a choice the command places and a step's side places too loads",
         {"command": "a-command --when={choose:side}", "choices": [_a_side_choice()],
          "live_data_step": _a_live_data_step(order="{choose:side}")}),
    ):
        deploying = _a_valid_example()
        deploying["deploy"] = [_a_deploy_target(**step_keys)]
        refusal = _refused(deploying)
        check(label, refusal is None, f"refused on {refusal!r}")

    # ⛔ The one arm the plant list cannot reach, the surface's own entry fence
    # being what it is about rather than a configuration: with no key declared
    # under `deploy.live_data_step` a block could be held to nothing, and a reader
    # that read that as permitting anything would accept every malformed block
    # above. ⚠️ Planted on the derived set rather than on the surface's text,
    # which is where § 34's sibling arm plants its own.
    with open_surface(SURFACE) as handle:
        stepless = surface_facts(handle.read())
    stepless["declared"] = {
        path for path in stepless["declared"]
        if not path.startswith("deploy.live_data_step.")
    }
    refusal = None
    try:
        _validate_live_data_step(
            "deploy[0]", {"live_data_step": _a_live_data_step()}, stepless
        )
    except ConfigError as refused:
        refusal = refused.key
    check(
        "a surface that has lost § 35's entry fence is refused, with the key named",
        refusal == "deploy[0].live_data_step",
        f"reported {refusal!r}",
    )

    # ⛔ And the block is **read back**, not merely validated: the deploying role
    # reads the step out of the resolved configuration, so a key the reader
    # accepts and no reader renders is a key nothing holds. ⚠️ The example is
    # found by the facet rather than named, which is every fixture here's rule.
    stepping_example = next(
        (
            data for data in (
                _load_yaml(open(path, encoding="utf-8").read(), CONFIG_PATH)
                for path in _examples()
            )
            if isinstance(data, dict) and any(
                isinstance(entry, dict) and "live_data_step" in entry
                for entry in as_list(_absent_as(_get(data, "deploy"), []))
            )
        ),
        None,
    )
    check(
        "an example carries the facet, so the arms below have a subject",
        stepping_example is not None,
        "no example states a live data step",
    )
    if stepping_example is not None:
        with open_surface(SURFACE) as handle:
            resolved_config = _resolve(
                stepping_example, EXAMPLES, surface_facts(handle.read()), False
            )
        stepped = [
            entry for entry in as_list(resolved_config.get("deploy"))
            if isinstance(entry, dict) and "live_data_step" in entry
        ]
        check(
            "the resolved configuration carries the step the file states",
            len(stepped) == len([
                entry for entry in _list_at(_get(stepping_example, "deploy"))
                if isinstance(entry, dict) and "live_data_step" in entry
            ]),
            f"carries {stepped!r}",
        )
        check(
            "and the step's own keys come back with it, the backup's two among them",
            all(
                {"backup", "apply", "apply_by", "order", "record"}
                <= set(_block_at(entry, "live_data_step"))
                and {"run", "verify"} <= set(_block_at(entry, "live_data_step", "backup"))
                for entry in stepped
            ),
            f"carries {stepped!r}",
        )
        # ⛔ The liveness pairing § 35 reads the `record` command from, asserted on
        # the shipped example rather than on a fixture: a step configured on a
        # target the project states is not live would make the forbidding gate read
        # a store the session can rebuild, which is the one reading that section
        # rules out by name.
        check(
            "and the example states the step on a live target, which is what the gate reads",
            all(entry.get("not_live") is False for entry in stepped),
            f"carries {[entry.get('not_live') for entry in stepped]!r}",
        )

    print("\n§ 34, the files that carry a version -- the green side, and the one surface arm:")
    # ⛔ The plants are all red by construction, so none of them says a correct
    # file list loads -- and the arms that matter most here are the two no
    # refusal can reach: a file marked `optional` and missing, which the facet
    # exists for, and a changelog entry beside a project that writes its own.
    for label, release_keys in (
        ("a file the project does not have in every checkout loads",
         {"files": [_a_release_file(optional=True)]}),
        ("and the same file with the flag written `false` loads",
         {"files": [_a_release_file(optional=False)]}),
        # ⚠️ Not a spelling of the fixture's own default: `optional` omitted is
        # the strict reading § 34 states in prose, and it has to load rather
        # than be refused for saying nothing.
        ("a file saying nothing about being optional loads",
         {"files": [_a_release_file()]}),
        ("a changelog beside a project that writes its own loads",
         {"files": [_a_release_file(kind="changelog", pattern=_ABSENT,
                                   replace=_ABSENT)]}),
        ("a project whose changelog CI owns, stating no changelog entry, loads",
         {"changelog_ci_owned": True}),
        ("a project that publishes packages loads", {"publishes_packages": True}),
        ("a project whose cut is followed by a development version loads",
         {"development": {"suffix": "-dev", "next": "minor"}}),
        ("and one whose next version is always handed in loads",
         {"development": {"suffix": "-SNAPSHOT", "next": "given"}}),
        ("a release announced with every part loads", {"announce": _an_announcement()}),
        ("one with the page alone loads",
         {"announce": _an_announcement(readme=_ABSENT, images=_ABSENT)}),
        ("one beside a changelog in its files loads, stating none of its own",
         {"announce": _an_announcement(changelog=_ABSENT),
          "files": [_a_release_file(kind="changelog", pattern=_ABSENT, replace=_ABSENT)]}),
        # ⚠️ The ordered list with every shape in it at once, which is the
        # configuration § 34's own fence shows and the one an adopter copies.
        ("the three-file list the surface shows loads",
         {"files": [
             _a_release_file(),
             _a_release_file(path="a-changelog", kind="changelog",
                             pattern=_ABSENT, replace=_ABSENT),
             _a_release_file(path="a-readme", optional=True),
         ]}),
    ):
        deploying = _a_valid_example()
        deploying["release"] = _a_release_of(**release_keys)
        refusal = _refused(deploying)
        check(label, refusal is None, f"refused on {refusal!r}")

    # ⛔ The one arm the plant list cannot reach, the surface's entry fence being
    # what it is about rather than a configuration: with no key declared under
    # `release.files` an entry could be held to nothing, and a reader that read
    # that as permitting anything would accept every malformed entry above.
    # ⚠️ Planted on the derived set rather than on the surface's text, which is
    # where `_code_roots`' sibling arm plants its own.
    with open_surface(SURFACE) as handle:
        fileless = surface_facts(handle.read())
    fileless["declared"] = {
        path for path in fileless["declared"] if not path.startswith("release.files.")
    }
    refusal = None
    try:
        _validate_release({"release": _a_release_of()}, fileless)
    except ConfigError as refused:
        refusal = refused.key
    check(
        "a surface that has lost § 34's entry fence is refused, with the key named",
        refusal == "release.files",
        f"reported {refusal!r}",
    )

    # ⛔ And the facet is **read back**, not merely validated: the role reads its
    # file list out of the resolved configuration, so a key the reader accepts
    # and no reader renders is a key nothing holds. ⚠️ The example is found by
    # the facet rather than named, which is every fixture here's rule.
    releasing_example = next(
        (
            data for data in (
                _load_yaml(open(path, encoding="utf-8").read(), CONFIG_PATH)
                for path in _examples()
            )
            if isinstance(data, dict) and _get(data, "release.carrier") == "list"
        ),
        None,
    )
    check(
        "an example carries the facet, so the arms below have a subject",
        releasing_example is not None,
        "no example states a file that carries a version",
    )
    if releasing_example is not None:
        with open_surface(SURFACE) as handle:
            resolved_config = _resolve(
                releasing_example, EXAMPLES, surface_facts(handle.read()), False
            )
        files = resolved_config.get("release.files")
        check(
            "the resolved configuration carries the files the file states, in order",
            isinstance(files, list)
            and [_block_at(entry).get("path") for entry in files]
            == [
                _block_at(entry).get("path")
                for entry in _list_at(_get(releasing_example, "release.files"))
            ],
            f"carries {files!r}",
        )
        check(
            "and each file's own keys come back with it",
            not files or (isinstance(files, list) and all(
                isinstance(entry, dict) and {"path", "kind"} <= set(entry)
                for entry in files
            )),
            f"carries {files!r}",
        )
        # ⚠️ The post-cut step reads back as stated, and as `None` where it is
        # not -- the absent reading § 34 gives it, a cut writing nothing after it.
        released_facet = resolved_config.release()
        check(
            "and the development step reads back as stated, or as none where unstated",
            released_facet is not None
            and (released_facet.get("development") is None)
            == (_get(releasing_example, "release.development") is None),
            f"read {released_facet!r}",
        )
        check(
            "and the announcement reads back as stated, or as none where unstated",
            released_facet is not None
            and released_facet.get("announce") == _get(releasing_example, RELEASE_ANNOUNCE),
            f"read {released_facet!r}",
        )
        with open_surface(SURFACE) as handle:
            announced_facts = surface_facts(handle.read())
        unannounced = _resolve(_without(releasing_example, RELEASE_ANNOUNCE), EXAMPLES,
                               announced_facts, False).release()
        check("⛔ and a release stating none reads it as none", unannounced is not None
              and unannounced.get("announce") is None, f"read {unannounced!r}")
        # ⛔ The capture this module performs, held to the surface's own example
        # pattern rather than to the constant alone: `VERSION_CAPTURE` is the one
        # name here with nothing on the surface to be read off, so what ties the
        # two together is this arm.
        with open_surface(SURFACE) as handle:
            surface_shown = handle.read()
        check(
            "the surface's own example pattern carries the capture this reader requires",
            f"(?P<{VERSION_CAPTURE}>" in surface_shown,
            f"the surface shows no `(?P<{VERSION_CAPTURE}>` capture",
        )

    print("\n§ 41, what a deployed item is judged against -- both sides of it:")
    # ⛔ The plants first, each one key of the fixture at a time, and each aimed at
    # a judgement that would otherwise read as taken: an environment this project
    # does not have, a device class standing in for a width, and a judgement with
    # no target under it at all.
    for label, judging_data, outcome in (
        (
            "a target name no `deploy` entry carries is refused, naming the key",
            _judging_one_target(identity={"not-a-target": "a-command"}),
            "verify.identity.not-a-target",
        ),
        (
            "an empty `identity` mapping is refused rather than read as none",
            _judging_one_target(identity={}),
            "verify.identity",
        ),
        (
            "a command stated as nothing is refused",
            _judging_one_target(identity={as_text(_a_deploy_target()["name"]): "  "}),
            f"verify.identity.{_a_deploy_target()['name']}",
        ),
        (
            "a baseline missing the ref the comparison calls before is refused",
            _judging_one_target(baseline={"harness": "/a/durable/path"}),
            "verify.baseline.ref",
        ),
        (
            "a baseline missing the path both sides are built under is refused",
            _judging_one_target(baseline={"ref": "a-ref"}),
            "verify.baseline.harness",
        ),
        (
            "a breakpoint written as a name is refused, the value being a width",
            _judging_one_target(breakpoints=["a-device-class"]),
            "verify.breakpoints[0]",
        ),
        # ⛔ A boolean is an integer in this language, so this plant is the one
        # that certifies the type arm reads more than `isinstance(int)`: `true`
        # accepted there is the width 1, and a handover would offer it.
        (
            "a breakpoint written `true` is refused rather than read as the width 1",
            _judging_one_target(breakpoints=[True]),
            "verify.breakpoints[0]",
        ),
        (
            "a width that is not positive is refused",
            _judging_one_target(breakpoints=[0]),
            "verify.breakpoints[0]",
        ),
        (
            "one width named twice is refused, naming the entry that already has it",
            _judging_one_target(breakpoints=[640, 640]),
            "verify.breakpoints[1]",
        ),
        (
            "a list carrier on a project stating no target is refused on the carrier",
            {**_a_valid_example(), "deploy": [], "verify": _a_verify_of()},
            "verify.carrier",
        ),
    ):
        refusal = _refused(judging_data)
        check(label, refusal == outcome, f"reported {refusal!r}")

    # § 41's `browser`: how a screenshot reading reaches a judged target. ⛔ The
    # credential plants are assembled from pieces at run time, for the boundary
    # carrier's reason: a literal of the shape in this file is the leak itself.
    judged_name = as_text(_a_deploy_target()["name"])
    token_shape = "gh" + "p_" + "Q7" * 18
    assigned_shape = "pass" + "word=" + "k3Rf9wQz" + "Lm2xVb7T"

    def with_browser(entry: Value, **data_overrides: Value) -> Block:
        planted = _judging_one_target(browser={judged_name: entry})
        planted.update(data_overrides)
        return planted

    def an_instrument(**overrides: Value | _Absent) -> Block:
        entry: dict[str, Value | _Absent] = {
            "launch": "a-browser-command",
            "origin": "https://a-frontend.invalid",
            "allowed": "an-allowed-origins-command",
        }
        entry.update(overrides)
        return _stated(entry)

    credential_plants: list[tuple[str, Block, str]] = [
        (
            f"an origin carrying {what} is refused",
            with_browser(an_instrument(origin=origin)),
            f"verify.browser.{judged_name}.origin",
        )
        for what, origin in (
            ("a credential in its userinfo", "https://gate:" + "Zq8vLm2x" + "@a-frontend.invalid"),
            ("a query", "https://a-frontend.invalid?a=b"),
            ("a fragment", "https://a-frontend.invalid#a"),
        )
    ] + [
        (
            f"a literal gate value in the launch command's {what} is refused",
            with_browser(an_instrument(launch="a-browser-command " + written)),
            f"verify.browser.{judged_name}",
        )
        for what, written in (
            ("header", "--header X-Staging-Gate:" + "Zq8vLm2x" + "Kp4wRt7y"),
            ("basic-auth flag", "-u gate:" + "Zq8vLm2x"),
            ("URL", "https://gate:" + "Zq8vLm2x" + "@a-frontend.invalid/"),
        )
    ]
    for credential_label, credential_data, credential_outcome in credential_plants:
        refusal = _refused(credential_data)
        check(credential_label, refusal == credential_outcome, f"reported {refusal!r}")
    referenced = with_browser(an_instrument(
        launch='a-browser-command --header "X-Staging-Gate: $A_GATE_CREDENTIAL"',
        gate={"credential": "A_GATE_CREDENTIAL"}))
    _block_under(referenced, "environment")["inherits"] = [
        *as_list(_get(referenced, "environment.inherits")), "A_GATE_CREDENTIAL"]
    check("a header whose value is the gate variable's `$` reference loads",
          _refused(referenced) is None, f"refused on {_refused(referenced)!r}")
    browser_beside_none: Block = {**_a_valid_example(), "verify": {
        "carrier": "none", "absent_reason": "a reason",
        "browser": {judged_name: an_instrument()}}}
    browser_plants: list[tuple[str, Block, str]] = [
        (
            "an instrument for a target `identity` does not judge on is refused",
            _judging_one_target(browser={"not-a-target": an_instrument()}),
            "verify.browser.not-a-target",
        ),
        (
            "an instrument stating no launch command is refused",
            with_browser(an_instrument(launch=_ABSENT)),
            f"verify.browser.{judged_name}.launch",
        ),
        (
            "an instrument stating no allowed-origins command is refused",
            with_browser(an_instrument(allowed=_ABSENT)),
            f"verify.browser.{judged_name}.allowed",
        ),
        (
            "an origin carrying a path is refused, an origin being a scheme and a host",
            with_browser(an_instrument(origin="https://a-frontend.invalid/a-page")),
            f"verify.browser.{judged_name}.origin",
        ),
        (
            "a key no instrument has is refused, naming it",
            with_browser(an_instrument(headers="a-header")),
            f"verify.browser.{judged_name}.headers",
        ),
        (
            "a literal token planted in the launch command is refused",
            with_browser(an_instrument(launch=f"a-browser-command --header {token_shape}")),
            f"verify.browser.{judged_name}",
        ),
        (
            "a literal value assigned to a credential's name is refused",
            with_browser(an_instrument(launch=f"a-browser-command {assigned_shape}")),
            f"verify.browser.{judged_name}",
        ),
        (
            "a gate whose credential is a value rather than a variable name is refused",
            with_browser(an_instrument(gate={"credential": "user:" + "k3Rf9wQz"})),
            f"verify.browser.{judged_name}.gate.credential",
        ),
        (
            "a token's shape written where the variable's name goes is refused",
            with_browser(an_instrument(gate={"credential": token_shape})),
            f"verify.browser.{judged_name}",
        ),
        (
            "an instrument stated beside an absent carrier is refused, naming it",
            browser_beside_none,
            "verify.browser",
        ),
        (
            "a gate stating anything beside the credential's name is refused",
            with_browser(an_instrument(gate={"credential": "A_GATE_CREDENTIAL",
                                             "user": "a-user"})),
            f"verify.browser.{judged_name}.gate",
        ),
        (
            "a gate naming a variable `environment.inherits` does not list is refused",
            with_browser(an_instrument(gate={"credential": "A_GATE_CREDENTIAL"}),
                         environment={"inherits": ["ANOTHER_VARIABLE"]}),
            f"verify.browser.{judged_name}.gate.credential",
        ),
    ]
    for browser_label, browser_data, browser_outcome in browser_plants:
        refusal = _refused(browser_data)
        check(browser_label, refusal == browser_outcome, f"reported {refusal!r}")
    browser_loads: list[tuple[str, Block]] = [
        ("an instrument with no gate loads", with_browser(an_instrument())),
        ("an instrument naming its gate's credential variable loads",
         with_browser(an_instrument(gate={"credential": "A_GATE_CREDENTIAL"}),
                      environment={"inherits": ["A_GATE_CREDENTIAL"]})),
        ("a project stating no instrument at all loads", _judging_one_target()),
    ]
    for browser_label, browser_data in browser_loads:
        refusal = _refused(browser_data)
        check(browser_label, refusal is None, f"refused on {refusal!r}")

    print("\n§ 31, how a suite's needs are established -- both sides of it:")
    # ⛔ Built on § 41's own fixture, because the deploy need is established
    # through `verify.identity`: a plant over a project judging nothing would be
    # refused on the identity arm whatever key it was aimed at.
    judged_target = as_text(_a_deploy_target()["name"])
    clean = _establishing()
    check(
        "a suite establishing its deploy through identity and its credential by a preflight loads",
        _refused(clean) is None,
        f"reported {_refused(clean)!r}",
    )
    for label, establishing_data, outcome in (
        (
            "an `establish` written with nothing under it is refused",
            _establishing(establish={}),
            "test_tiers.tiers[0].establish",
        ),
        (
            "a way to establish a need the suite does not state is refused",
            _establishing(establish={"money": "true"}),
            "test_tiers.tiers[0].establish.money",
        ),
        (
            "a preflight written as nothing is refused",
            _establishing(establish={"credential": "  "}),
            "test_tiers.tiers[0].establish.credential",
        ),
        (
            "a deploy established against a target nothing deploys to is refused",
            _establishing(establish={"deploy": "a-target-nothing-deploys-to"}),
            "test_tiers.tiers[0].establish.deploy",
        ),
        (
            "a deploy established against a target no identity command reads is refused",
            _establishing(establish={"deploy": "another-target"}, second_target=True),
            "test_tiers.tiers[0].establish.deploy",
        ),
        (
            "a deploy established on a target the same suite is refused on is refused",
            _establishing(refused_on=[judged_target]),
            "test_tiers.tiers[0].establish.deploy",
        ),
    ):
        refusal = _refused(establishing_data)
        check(label, refusal == outcome, f"reported {refusal!r}")
    # ⚠️ The reading, which is what `needs.py` reads: every need comes back with
    # its way, and the need with none comes back `null` rather than missing.
    try:
        read_establish = _resolve(
            _establishing(establish={"deploy": judged_target}), EXAMPLES, facts, False
        ).tier("end_to_end")
        ways = as_block(as_blocks(read_establish["suites"])[0]["establish"])
    except ConfigError as broken:
        ways = {}
        read_establish = {"report": [str(broken)]}
    check(
        "the tier reading renders each need's way, and `null` for a need with none",
        ways == {"deploy": judged_target, "credential": None},
        f"read {ways!r}",
    )
    check(
        "and its report names the need with no way as unestablished",
        any("'credential'" in str(line) and "unestablished" in str(line)
            for line in as_list(read_establish["report"])),
        f"reported {read_establish['report']!r}",
    )

    for label, mutation in (
        ("a unit suite stating an affected-tests command loads",
         _a_unit_suite(affected={"command": "a-planted-runner --affected"})),
        ("an integration suite stating one loads",
         _a_test_tiers_block(affected={"command": "a-planted-runner --affected"})),
        ("an affected-tests command extending the mirrored one with a flag loads",
         _with_a_mirrored_suite(
             _a_unit_suite(affected={"command": "a-planted-runner whole --affected"}))),
        ("an affected-tests command adding a substitution to one the host mirrors",
         _with_a_mirrored_suite(_a_unit_suite(affected={
             "command": 'a-planted-runner whole $(cat "$MJOLNIR_CHANGED_FILES")'}))),
        ("the whole-suite setting written as true loads",
         _with_full_suite(_a_unit_suite(), True)),
    ):
        refusal = _refused(mutation(_a_valid_example()))
        check(label, refusal is None, f"refused on {refusal!r}")

    def local_of(mutation: Mutation, before_push: bool = False) -> Block:
        stated = mutation(_a_valid_example())
        stated["host"] = {**_block_under(stated, "host"), "run_checks_locally": before_push}
        return _resolve(stated, EXAMPLES, facts, False).local_tests()

    def commands_of(suite: Block, key: str) -> list[str]:
        return [as_text(one["runs"]) for one in as_blocks(suite[key])]

    reaching: dict[str, Value] = {"command": "a-planted-runner --affected"}
    whole_cmd, reach_cmd = "a-planted-runner whole", "a-planted-runner --affected"
    planted_name = "A planted suite"
    for label, mutation, basis, runs, admits in (
        ("an affected command, the setting unstated: that command and nothing else",
         _with_a_mirrored_suite(_a_unit_suite(workflow=planted_name, affected=reaching)),
         LOCAL_AFFECTED, [reach_cmd], [reach_cmd]),
        ("an affected command, the setting on: the whole suite runs, and both are admitted",
         _with_a_mirrored_suite(_with_full_suite(
             _a_unit_suite(workflow=planted_name, affected=reaching), True)),
         LOCAL_WHOLE_SETTING, [whole_cmd], [whole_cmd, reach_cmd]),
        ("no affected command: the whole suite, off its workflow",
         _with_a_mirrored_suite(_a_unit_suite(workflow=planted_name)),
         LOCAL_WHOLE_UNSTATED, [whole_cmd], [whole_cmd]),
        ("neither: no way to run, and nothing admitted",
         _with_a_mirrored_suite(_a_unit_suite()), LOCAL_NO_WAY, [], []),
        ("an integration suite stating no affected command is not covered",
         _with_a_mirrored_suite(_a_test_tiers_block(workflow=planted_name)),
         LOCAL_NOT_COVERED, [], []),
        ("and the setting does not cover it either",
         _with_a_mirrored_suite(_with_full_suite(
             _a_test_tiers_block(workflow=planted_name), True)),
         LOCAL_NOT_COVERED, [], []),
    ):
        local_reading = local_of(mutation)
        suite = as_blocks(local_reading["suites"])[0]
        check(f"what a session runs locally: {label}",
              (suite["basis"], commands_of(suite, "runs"), commands_of(suite, "admits"))
              == (basis, runs, admits), f"read {suite!r}")
        if basis == LOCAL_WHOLE_UNSTATED:
            check("and the reply is told that no affected-tests command is stated",
                  "no affected-tests command is stated" in as_text(suite["says"])
                  and local_reading["full_suite_locally"] is False, repr(suite["says"]))
        if basis == LOCAL_NO_WAY:
            check("and it names the key that would give the suite a way, and is not passed",
                  suite["key"] == "test_tiers.tiers[0].affected.command"
                  and "not passed" in as_text(suite["says"]), repr(suite))
    for label, stated_affected, setting, basis, runs in (
        ("an affected command: that command alone, whatever the whole-suite setting says",
         reaching, True, LOCAL_AFFECTED, [reach_cmd]),
        ("no affected command: nothing here, that pass running the suite whole",
         None, False, LOCAL_BEFORE_PUSH, []),
    ):
        more: dict[str, Value] = {"affected": stated_affected} if stated_affected else {}
        suite = as_blocks(local_of(_with_a_mirrored_suite(_with_full_suite(
            _a_unit_suite(workflow=planted_name, **more), setting)), True)["suites"])[0]
        check(f"with the checks before a push on, {label}",
              (suite["basis"], commands_of(suite, "runs"), commands_of(suite, "admits"))
              == (basis, runs, runs), repr(suite))
    def released_by(mutation: Mutation, view: str | None = None) -> Block:
        whole = _resolve(mutation(_a_valid_example()), EXAMPLES, facts, False)
        return (whole.root(view) if view else whole).release_suites()

    def cutting(data: Block) -> Block:
        data["release"] = {"carrier": "list", "publishes_packages": False,
                           "changelog_ci_owned": False,
                           "files": [{"path": "CHANGELOG.md", "kind": "changelog"}]}
        return data

    def stating_nothing(data: Block) -> Block:
        _block_under(data, "test_tiers").pop("at_release", None)
        return cutting(data)

    refusal = _refused(stating_nothing(_a_valid_example()))
    check("a project that cuts releases and states neither its suite nor the absence of tests loads",
          refusal is None, f"refused on {refusal!r}")
    unsaid = released_by(stating_nothing)
    check("and its release reads as owed and not stated",
          (unsaid["owed"], unsaid["stated"], unsaid["suites"]) == (True, False, []), repr(unsaid))
    unsaid = released_by(_an_at_release({"smoke": "integration", "item_tests": True}))
    check("a smoke tier and item tests state neither",
          (unsaid["owed"], unsaid["stated"]) == (True, False), repr(unsaid))
    none_here = released_by(_at_release_beside_the_absence({"no_tests": "nothing here\n runs"}))
    check("the absence of tests is read with its reason",
          none_here["stated"] is True and none_here["no_tests"] == "nothing here runs"
          and none_here["suites"] == [], repr(none_here))

    def kinds(answer: Block) -> list[tuple[Value, Value, Value]]:
        return [(one["name"], one["kind"], one["smoke"]) for one in as_blocks(answer["suites"])]

    of_the_host = released_by(_with_a_mirrored_suite(_at_release_beside_the_absence(
        {"full_suite": [{"workflow": planted_name}]})))
    check("a workflow no suite states is a suite of the release",
          kinds(of_the_host) == [(planted_name, RELEASE_WORKFLOW, False)], repr(of_the_host))
    of_a_group = released_by(_with_a_shared_job(_at_release_beside_the_absence(
        {"full_suite": [{"check": "Planted two"}, {"check": "Planted one"}]})))
    check("each check of a shared job is a suite of the release, with the workflow that runs it",
          [(one["name"], one["check"], one["workflow"], one["kind"])
           for one in as_blocks(of_a_group["suites"])]
          == [("Planted two", "Planted two", "A planted group", RELEASE_WORKFLOW),
              ("Planted one", "Planted one", "A planted group", RELEASE_WORKFLOW)],
          repr(of_a_group))
    by_tier = released_by(_with_a_mirrored_suite(_an_at_release(
        {"full_suite": [{"tier": "integration"}], "smoke": "integration"},
        workflow=planted_name)))
    check("a tier lists each suite of it, and a smoke tier may be a host workflow",
          kinds(by_tier) == [(planted_name, RELEASE_WORKFLOW, True)], repr(by_tier))
    driven_whole = released_by(_an_at_release(
        {"full_suite": [{"tier": "end_to_end"}]}, tier="end_to_end", needs=["deploy"],
        stood_up_by=_DROP, starts_copy=True,
        named={"cases": "e2e/*.py", "command": "a-runner"}))
    check("an end-to-end suite is read as one, by its command for named tests",
          kinds(driven_whole) == [("a-runner", RELEASE_END_TO_END, False)], repr(driven_whole))

    def in_two_roots(data: Block) -> Block:
        data = _a_single_form_with_command_roots()
        second = next(iter(_must_block(data[COMMAND_ROOTS])))
        data["checks_local"] = [
            {"command": "a-root-command", "proves": "one", "invalidate": "a-cleaner"},
            {"command": "a-root-command", "proves": "two", COMMAND_ROOT_REF: second}]
        return _at_release_beside_the_absence(
            {"full_suite": [{"command": "a-root-command"}]})(data)

    twice = as_blocks(released_by(in_two_roots)["suites"])
    check("a command two command roots hold is a suite in each, with its own way to defeat a cache",
          len(twice) == 2 and twice[0]["name"] != twice[1]["name"]
          and twice[0]["invalidate"] == "a-cleaner" and twice[1]["invalidate"] is None
          and twice[1]["runs_in"] is not None, repr(twice))

    def of_another_root(data: Block) -> Block:
        data = _must_block(_a_collection_example())
        data["checks_local"] = [
            {"command": "a-client-suite", "proves": "planted", COMMAND_ROOT_REF: "web-client"}]
        _block_under(data, "test_tiers")["at_release"] = {
            "full_suite": [{"workflow": "Build"}, {"command": "a-client-suite"}]}
        return data

    other_root = released_by(of_another_root, "site")
    check("a local command of another code root is set aside, as a workflow of one is",
          "a-client-suite" in as_list(other_root["elsewhere"])
          and "a-client-suite" not in [one["name"] for one in as_blocks(other_root["suites"])],
          repr(other_root))

    def end_to_end_of(mutate: Mutation) -> Block:
        return _resolve(mutate(_a_valid_example()), EXAMPLES, facts, False).end_to_end()

    a_driven_suite = _a_test_tiers_block(
        tier="end_to_end", needs=["deploy"], stood_up_by=_DROP, starts_copy=True,
        named={"cases": "e2e/*.py", "command": "a-runner"})
    for label, mutation, remote in (
        ("unset reads as off", a_driven_suite, False),
        ("`false` reads as off", _with_remote_end_to_end(a_driven_suite, False), False),
        ("`true` reads as on", _with_remote_end_to_end(a_driven_suite, True), True),
    ):
        read_tier = end_to_end_of(mutation)
        check(f"remote end-to-end runs: {label}", read_tier["remote"] is remote, repr(read_tier))
    driven = end_to_end_of(a_driven_suite)
    driven_suite = as_blocks(driven["suites"])[0]
    smoked = end_to_end_of(_a_test_tiers_block(
        tier="end_to_end", needs=["deploy"], stood_up_by=_DROP,
        named={"cases": "e2e/*.py", "command": "a-runner"},
        smoke_scenarios=["e2e/a.py", "e2e/b.py::one"]))
    check("an end-to-end suite is read with its smoke set, and with an empty one where none is "
          "stated",
          as_blocks(smoked["suites"])[0]["smoke_scenarios"] == ["e2e/a.py", "e2e/b.py::one"]
          and driven_suite["smoke_scenarios"] == [], repr(smoked))
    check("an end-to-end suite is read with its command for named tests and its copy",
          driven["carried"] is True and driven_suite["starts_copy"] is True
          and as_block(driven_suite["named"]).get("command") == "a-runner", repr(driven))
    undriven = end_to_end_of(_a_unit_suite())
    check("a project with no end-to-end suite reads as carrying none",
          undriven["carried"] is False and undriven["suites"] == [], repr(undriven))
    two_rooted = _a_single_form_with_command_roots()
    second_root = next(iter(_must_block(two_rooted[COMMAND_ROOTS])))
    two_rooted["checks_local"] = [
        {"command": "a-root-command", "proves": "what one run of it establishes"},
        {"command": "a-root-command", "proves": "what one run of it establishes",
         COMMAND_ROOT_REF: second_root},
    ]
    in_two = as_blocks(_resolve(
        _a_unit_suite(command="a-root-command")(two_rooted), EXAMPLES, facts, False,
    ).local_tests()["suites"])[0]
    check("a command two package roots state names neither, so its suite has no way to run",
          in_two["basis"] == LOCAL_NO_WAY and in_two["admits"] == []
          and "not established" in as_text(in_two["says"]), repr(in_two))
    absent_locally = local_of(_an_absent_test_tiers_block())
    check("a project stating no tier has no local reading of one, said as an absence",
          absent_locally["carried"] is False and absent_locally["suites"] == []
          and "carrier: none" in as_text(absent_locally["says"]), repr(absent_locally))
    no_unit = local_of(_a_test_tiers_block())
    check("a list stating no unit suite says so",
          "No `unit` suite is stated" in as_text(no_unit["says"]), repr(no_unit["says"]))

    # ⛔ The complement, which is the arm that makes the absence a statement
    # rather than silence: a key stated beside `carrier: none` is a judgement
    # somebody configured and nothing performs.
    for key in ("identity", "baseline", "breakpoints"):
        beside_none = _a_valid_example()
        beside_none["verify"] = {
            "carrier": "none",
            "absent_reason": "a reason",
            key: _a_verify_of()[key],
        }
        refusal = _refused(beside_none)
        check(
            f"`{key}` stated beside an absent carrier is refused, naming it",
            refusal == f"verify.{key}",
            f"reported {refusal!r}",
        )

    # ⛔ And the green side, which every plant above reddens and none of them
    # asserts: the configuration the surface's own fence shows has to load.
    for label, facet_keys in (
        ("the facet the surface shows loads", {}),
        ("a project naming no width loads, `[]` being its own statement",
         {"breakpoints": []}),
        ("a project naming widths loads", {"breakpoints": [640, 1024]}),
    ):
        refusal = _refused(_judging_one_target(**facet_keys))
        check(label, refusal is None, f"refused on {refusal!r}")

    # § 41's `smoke` and `rounds`, which § 63's run reads.
    def with_smoke(entry: Value, **data_overrides: Value) -> Block:
        planted = _judging_one_target(smoke={judged_name: entry})
        planted.update(data_overrides)
        return planted

    smoke_beside_none: Block = {**_a_valid_example(), "verify": {
        "carrier": "none", "absent_reason": "a-reason",
        "smoke": {judged_name: {"command": "a-command"}}}}
    smoke_at = f"verify.smoke.{judged_name}"
    smoke_plants: list[tuple[str, Block, str | None]] = [
        ("a smoke test on a target nothing judges is refused",
         _judging_one_target(smoke={"not-a-target": {"command": "a-command"}}),
         "verify.smoke.not-a-target"),
        ("a smoke test with an empty command is refused",
         with_smoke({"command": " "}), f"{smoke_at}.command"),
        ("a key no smoke test has is refused",
         with_smoke({"command": "a-command", "tier": "unit"}), f"{smoke_at}.tier"),
        ("a credential written into the command is refused",
         with_smoke({"command": f"a-command {token_shape}"}), f"{smoke_at}.command"),
        ("a credential's value in place of its name is refused",
         with_smoke({"command": "a-command", "credentials": [token_shape]}),
         f"{smoke_at}.credentials[0]"),
        ("a variable the project does not hand a role is refused",
         with_smoke({"command": "a-command", "credentials": ["A_VARIABLE"]},
                    environment={"inherits": []}), f"{smoke_at}.credentials[0]"),
        ("a smoke test beside an absent carrier is refused", smoke_beside_none, "verify.smoke"),
        ("a round count beside an absent carrier is refused",
         {**_a_valid_example(), "verify": {
             "carrier": "none", "absent_reason": "a-reason", "rounds": 5}}, "verify.rounds"),
        ("a round count below one is refused",
         _judging_one_target(rounds=0), "verify.rounds"),
        ("a round count written `true` is refused",
         _judging_one_target(rounds=True), "verify.rounds"),
        ("a smoke test naming a stated variable loads",
         with_smoke({"command": "a-command", "credentials": ["A_VARIABLE"]},
                    environment={"inherits": ["A_VARIABLE"]}), None),
    ]
    for smoke_label, smoke_data, smoke_outcome in smoke_plants:
        refusal = _refused(smoke_data)
        check(smoke_label, refusal == smoke_outcome, f"reported {refusal!r}")
    without_either = load_text(_dump_yaml(_judging_one_target()), EXAMPLES).verify()
    check("a project stating neither has no smoke test and three rounds",
          isinstance(without_either, dict) and without_either["smoke"] == {} and without_either["rounds"] == 3,
          f"read back {without_either!r}")

    # ⚠️ A project with two targets and one entry, which is § 41's stated shape
    # for *a target no pass may be taken against*: it loads, the reader reporting
    # nothing about which targets are judged on.
    two = _a_valid_example()
    two["deploy"] = [_a_deploy_target(), _a_deploy_target(name="a-second-target")]
    two["verify"] = _a_verify_of()
    check(
        "a target with no entry loads rather than being refused",
        _refused(two) is None,
        f"refused on {_refused(two)!r}",
    )

    # ⛔ And the facet is **read back**, not merely validated: the role reads its
    # per-target command, its baseline and its widths out of the resolved
    # configuration, so a key the reader accepts and no reader renders is a key
    # nothing holds. ⚠️ The example is found by the facet rather than named.
    judging_example = next(
        (
            data for data in (
                _load_yaml(open(path, encoding="utf-8").read(), CONFIG_PATH)
                for path in _examples()
            )
            if isinstance(data, dict) and _get(data, "verify.carrier") == "list"
        ),
        None,
    )
    check(
        "an example states a judgement, so the arms below have a subject",
        judging_example is not None,
        "no example states a judgement on a deploy target",
    )
    if judging_example is not None:
        with open_surface(SURFACE) as handle:
            resolved_config = _resolve(
                judging_example, EXAMPLES, surface_facts(handle.read()), False
            )
        read_verify = resolved_config.verify()
        check(
            "the resolved configuration carries the per-target commands it states",
            isinstance(read_verify, dict)
            and read_verify["identity"] == _get(judging_example, "verify.identity"),
            f"carries {read_verify!r}",
        )
        check(
            "and every key it is keyed on is a target that example deploys to",
            set(_block_at(read_verify, "identity")) <= {
                _block_at(entry).get("name")
                for entry in as_list(_get(judging_example, "deploy"))
            },
            f"keyed on {sorted(_block_at(read_verify, 'identity'))!r}",
        )
        check(
            "and the baseline's two halves come back with it",
            {"ref", "harness"} <= set(as_block(_at(read_verify, "baseline"))),
            f"carries {_at(read_verify, 'baseline')!r}",
        )
        check(
            "and the widths come back as numbers rather than as text",
            all(isinstance(width, int) for width in _list_at(read_verify, "breakpoints")),
            f"carries {_at(read_verify, 'breakpoints')!r}",
        )
        # ⚠️ The absent arm read back off a project that states it, which is the
        # answer every role asks this facet first.
        no_judgement = next(
            (
                data for data in (
                    _load_yaml(open(path, encoding="utf-8").read(), CONFIG_PATH)
                    for path in _examples()
                )
                if isinstance(data, dict) and _get(data, "verify.carrier") == "none"
            ),
            None,
        )
        if no_judgement is not None:
            with open_surface(SURFACE) as handle:
                unjudged_config = _resolve(
                    no_judgement, EXAMPLES, surface_facts(handle.read()), False
                )
            check(
                "a project judging nothing reads back as no facet rather than empty",
                unjudged_config.verify() is None,
                f"read back {unjudged_config.verify()!r}",
            )
            check(
                "and it is reported as unavailable, carrying the project's own reason",
                any(
                    "verify.carrier: none" in entry
                    and " ".join(str(_get(no_judgement, "verify.absent_reason")).split())
                    in entry
                    for entry in unjudged_config.unavailable()
                ),
                f"reported {unjudged_config.unavailable()!r}",
            )

    print("\n§ 4.4, the sections a project declares, against a surface without the fence:")
    with open_surface(SURFACE) as handle:
        unfenced = surface_facts(handle.read())
    unfenced["declared"] = {
        path for path in unfenced["declared"] if not path.startswith(f"{DECLARED}.")
    }
    check(
        "a surface that has lost § 4.4's entry fence is refused where a section is declared",
        _refused(_a_declared_section_of()(_a_valid_example()), facts=unfenced) == DECLARED,
        "an entry was held to no key at all",
    )
    # ⛔ The direction `surface_for` exists for: a tree whose branch predates the
    # key carries a surface with no fence, and a project declaring nothing there
    # has to stay readable, or every guard reading it holds nothing.
    check(
        "and a project declaring nothing still reads against that surface",
        _refused(_a_valid_example(), facts=unfenced) is None,
        "a tree cut before the key would read as unconfigured",
    )

    print("\n§ 20, where a collected step falls and who answers it:")
    # ⛔ The arm the plant list cannot reach, the surface's own fence being what it
    # is about rather than a configuration: with no key declared under
    # `body_sections` an entry could be held to nothing, and a reader reading that
    # as permitting anything would accept every malformed entry above.
    with open_surface(SURFACE) as handle:
        sectionless = surface_facts(handle.read())
    stating_a_section = _a_body_section_of()(_a_valid_example())
    sectionless["declared"] = {
        path for path in sectionless["declared"] if not path.startswith("body_sections.")
    }
    refusal = _refused(stating_a_section, facts=sectionless)
    check(
        "a surface that has lost § 20's entry fence is refused, with the key named",
        refusal == "body_sections",
        f"reported {refusal!r}",
    )
    # ⛔ And the alternation is a second fact about the same fence, refused on its
    # own: the arm above empties the declared keys, which leaves the vocabulary
    # answerable -- so a surface keeping the fence and losing the alternation is
    # a state that arm cannot reach, and without this one a reader would hold a
    # step's placement to nothing while reporting green.
    with open_surface(SURFACE) as handle:
        wordless = surface_facts(handle.read())
    wordless["enums"] = {
        path: value for path, value in wordless["enums"].items()
        if not path.startswith("body_sections.")
    }
    refusal = _refused(stating_a_section, facts=wordless)
    check(
        "a surface that has lost § 20's alternation is refused, naming the surface",
        refusal == os.path.relpath(SURFACE, PLUGIN_ROOT),
        f"reported {refusal!r}",
    )
    # ⛔ And the facet is **read back**, not merely validated: the role collecting
    # a section reads these two keys out of the resolved configuration, so a key
    # the reader accepts and nothing hands on is a key nothing reads. ⚠️ The
    # example is found by the facet rather than named, which is every fixture
    # here's rule.
    shipped_examples = [
        _block_at(_load_yaml(open(path, encoding="utf-8").read(), CONFIG_PATH))
        for path in _examples()
    ]
    stating_example = next((each for each in shipped_examples if each.get("body_sections")), None)
    check(
        "an example states a section, so the arms below have a subject",
        stating_example is not None,
        "no example states a body section",
    )
    if stating_example is not None:
        with open_surface(SURFACE) as handle:
            resolved_config = _resolve(
                stating_example, EXAMPLES, surface_facts(handle.read()), False
            )
        entries = resolved_config.get("body_sections")
        check(
            "the resolved configuration carries where each step falls and who answers it",
            isinstance(entries, list)
            and all(
                isinstance(entry, dict) and {"when", "answered_by"} <= set(entry)
                for entry in entries
            ),
            f"carries {entries!r}",
        )
    # ⛔ Every value of `when` carried by some shipped example, which is the green
    # side of the rows § 33 reads them as: a value no example states is a row of
    # that table nothing here exercises, and the `after` row is the one whose
    # whole point is that it does *not* hold the target.
    placed_steps = {
        _block_at(entry).get("when")
        for each in shipped_examples
        for entry in as_list(each.get("body_sections"))
    }
    with open_surface(SURFACE) as handle:
        stated_places = vocabulary(
            surface_facts(handle.read()), "body_sections.when", "where a step falls"
        )
    check(
        "every place the surface states is stated by some shipped example",
        set(stated_places) <= placed_steps,
        f"no example places a step {sorted(set(stated_places) - placed_steps)}",
    )

    print("\n§ 31, what a tier needs before it can run -- and the tier that has no answer:")
    # ⛔ The reading rather than the refusals, which the plants above hold. What
    # these arms are for is the half § 31 commits the reader to that validation
    # cannot reach: a field no output renders is a field nothing asserts, so each
    # key an entry carries is read back out of the answer here. ⚠️ Measured by
    # replacing three of the renderings with constants -- `started`,
    # `selection_held_by` and `refused_on` -- which reddened these arms and the
    # report lines derived from them, and nothing else in the suite.
    absent_tier = _tier_read("integration", _an_absent_test_tiers_block())
    check(
        "a project stating the absence reports the tier as unavailable, not absent",
        absent_tier["carried"] is False and not absent_tier["suites"]
        and "**unavailable**" in " ".join(_texts_at(absent_tier, "report")),
        f"answered {absent_tier!r}",
    )
    check(
        "and it carries the project's own reason rather than a reader's gloss",
        absent_tier["absent_reason"] == "a stated reason",
        f"carried {absent_tier.get('absent_reason')!r}",
    )
    # ⛔ The second of the three answers, and the one a reader is likeliest to
    # collapse into the first: the facet is carried and states no suite of this
    # tier, which § 31 says is a suite with nothing to lack. ⚠️ Held on the
    # wording, because `stated: false` alone reads the same as the absence above.
    unstated = _tier_read("end_to_end", _a_test_tiers_block(workflow=_SAME))
    check(
        "a carried facet naming no suite of this tier says it has nothing to lack",
        unstated["carried"] is True and unstated["stated"] is False
        and "rather than an inventory" in " ".join(_texts_at(unstated, "report")),
        f"answered {unstated!r}",
    )
    # The suite read back whole, one arm per key, with the fixture stating every
    # one of them so that a key dropped from the rendering reddens here.
    full = _tier_read(
        "integration",
        _a_test_tiers_block(
            workflow=_SAME,
            stood_up_by="host",
            selection_held_by="a comparison holding the criterion to the suite",
            refused_on=[_SAME],
        ),
    )
    suite = _block_at(full, "suites", 0)
    readings: tuple[tuple[str, Value, object], ...] = (
        ("the needs it states", suite["needs"], ["dependency"]),
        ("who stands its dependency up", suite["stood_up_by"], "host"),
        ("whether it starts itself", suite["started"], "automatic"),
        ("the criterion its cases are chosen by", suite["selects"],
         "a criterion the cases are chosen by"),
        ("the comparison holding that criterion", suite["selection_held_by"],
         "a comparison holding the criterion to the suite"),
        ("that the criterion is held at all", suite["selection_held"], True),
        # ⚠️ The wanted value is the **target the fixture resolved**, derived the
        # way the workflow below it is: a literal would assert the fixture
        # rather than the rendering the moment § 33's names stopped being free.
        ("the targets it is refused on", suite["refused_on"],
         [_a_deploy_target()["name"]]),
        ("where its verdict comes from", _at(suite, "verdict", "from"), "host.checks"),
    ) + (
        ("the workflow its verdict is read out of", _at(suite, "verdict", "workflow"),
         _a_workflow_the_base_states(_a_valid_example())),
    )
    for label, reported_value, wanted_value in readings:
        check(f"a suite reports {label}", reported_value == wanted_value,
              f"reported {reported_value!r}")
    check(
        "a refused target is reported as a refusal to perform, not as a note",
        any(
            "refusal to perform rather than a note" in line
            for line in _texts_at(full, "report")
        ),
        f"reported {full['report']!r}",
    )
    # ⛔ The refusal as the reviewing role performs it, which § 31 makes that
    # role's **act** rather than a field it reads: the question is asked of the
    # reader against one target and the answer is per suite. ⚠️ Three arms and
    # not one, because the three answers are distinguishable and the reader
    # collapsing any two of them is the defect -- `null` is nobody asked,
    # `false` is asked and clear, and a name § 33 does not state is a stop. A
    # reader answering `false` to the third would run, against every target
    # there is, the one suite the project refused.
    refusing = _text_at(_a_deploy_target(), "name")
    check(
        "a suite nobody asked about a target reports no refusal, and never false",
        suite["refused"] is None and full["against_target"] is None,
        f"reported {suite['refused']!r} against {full['against_target']!r}",
    )
    refused_here = _tier_read(
        "integration",
        _a_test_tiers_block(workflow=_SAME, refused_on=[_SAME]),
        against_target=refusing,
    )
    check(
        "a suite asked about the target it is refused on comes back refused",
        _at(refused_here, "suites", 0, "refused") is True
        and refused_here["against_target"] == refusing,
        f"answered {_at(refused_here, 'suites', 0, 'refused')!r}",
    )
    check(
        "and the report says the refusal is performed before any case runs",
        any(
            "**before any case runs**" in line for line in _texts_at(refused_here, "report")
        ),
        f"reported {refused_here['report']!r}",
    )
    # ⚠️ The green side of the same scope, which is what keeps the arm above
    # from passing on a reader that answered `true` to everything.
    cleared = _tier_read(
        "integration",
        _and_a_second_deploy_target(
            _a_test_tiers_block(workflow=_SAME, refused_on=[_SAME])
        ),
        against_target="another-target",
    )
    check(
        "a suite asked about a target that does not refuse it comes back clear",
        _at(cleared, "suites", 0, "refused") is False,
        f"answered {_at(cleared, 'suites', 0, 'refused')!r}",
    )
    check(
        "and clear is reported as nothing stopping it rather than as runnable",
        any("not a precondition" in line for line in _texts_at(cleared, "report")),
        f"reported {cleared['report']!r}",
    )
    unknown: Block | str
    try:
        unknown = _tier_read(
            "integration",
            _a_test_tiers_block(workflow=_SAME, refused_on=[_SAME]),
            against_target="a-target-nothing-deploys-to",
        )
    except ConfigError as error:
        unknown = f"stop {error.key}"
    check(
        "a refusal asked about a target no deploy entry states is a stop",
        unknown == "stop deploy",
        f"answered {unknown!r}",
    )
    # ⛔ § 31 rules the refusal "held to the list and never to a root of it": a
    # tier is the project's and a target names its own repository, so a tier
    # refused on a target says nothing about which repository either is in.
    # ⚠️ The stop above reads that list through `get`, so a narrowing that
    # answered with one root's targets would turn a target the project **does**
    # state into a stop -- under a root, silently, and only for the targets
    # belonging to the other one. Found by probing the narrowed read rather than
    # by reading it; the arm is what keeps the answer.
    narrowing = _a_collection_example()
    if narrowing is None:
        failures += 1
        print("  FAIL  no example carries § 1's collection, so the per-root refusal is unasserted")
    else:
        with open_surface(SURFACE) as handle:
            narrowing_facts = surface_facts(handle.read())
        target_names = [
            _text_at(target, "name")
            for target in as_list(_absent_as(_get(narrowing, "deploy"), []))
            if isinstance(target, dict) and isinstance(target.get("name"), str)
        ]
        check(
            "the collection example states targets, so this arm has a subject",
            len(target_names) > 1,
            f"found {target_names!r}",
        )
        unseen = []
        for root in list(as_block(_get(narrowing, "roots.code"))):
            narrowed_config = _resolve(
                copy.deepcopy(narrowing), EXAMPLES, narrowing_facts, False
            ).root(root)
            for name in target_names:
                try:
                    narrowed_config.tier("integration", name)
                except ConfigError as error:
                    unseen.append((root, name, error.key))
        check(
            "every target the project states answers under every root, not just its own",
            not unseen,
            f"stopped on {unseen!r}",
        )
    # ⛔ The arm that must not weaken, asserted on the answer and not on the
    # prose: a suite stating neither source comes back with no verdict, and the
    # report says so in the words § 31 uses. A reading that defaulted it to the
    # project's only workflow would be the green this facet exists to prevent.
    silent_tier = _tier_read("integration", _a_test_tiers_block())
    check(
        "a suite naming no verdict source reports no answer, and never green",
        _at(silent_tier, "suites", 0, "verdict") is None
        and "**no answer**" in " ".join(_texts_at(silent_tier, "report")),
        f"answered {silent_tier!r}",
    )
    check(
        "and a suite nothing holds the selection of is reported unheld",
        any("**unheld**" in line for line in _texts_at(silent_tier, "report")),
        f"reported {silent_tier['report']!r}",
    )
    # ⛔ The person-judged tier, which is the finding this arm exists for: the
    # reading reported it as stating no verdict source and therefore **never
    # green**, which § 31 explicitly denies, with the correction appended after
    # the wrong sentence rather than replacing it -- and `verdict: null` left it
    # indistinguishable from an unanswered machine tier. Found by review, firing
    # on every project that states such a suite.
    judged = _tier_read(PERSON_JUDGED_TIER, _a_person_judged_suite)
    said_text = " ".join(_texts_at(judged, "report"))
    check(
        "a person-judged suite is reported as answered by a person, not as no answer",
        "answered by a person" in said_text and "**no answer**" not in said_text,
        f"reported {judged['report']!r}",
    )
    check(
        "and its verdict names § 13's record rather than coming back null",
        as_block(_at(judged, "suites", 0, "verdict")).get("from") == "done",
        f"carried {_at(judged, 'suites', 0, 'verdict')!r}",
    )
    # ⛔ The green side of the exemption that fix needed, verified by the plant
    # one line down staying red: two sourceless suites under the person-judged
    # tier load, because the remedy the collision refusal names -- state a
    # source apart -- is itself refused on that tier. An exemption with no
    # must-stay-green arm is an exemption nobody checked.
    two_judged = _refused(_two_person_judged_suites(_block_at(_a_collection_example())))
    check(
        "two person-judged suites load, the collision rule not reaching that tier",
        two_judged is None,
        f"reported {two_judged!r}",
    )
    # ⛔ The green side of the discriminator's own namespace, which is where the
    # narrowing first went wrong: the map held a tier name for one rule and a
    # criterion for the other under one key space, so a `selects` whose text is
    # a bare tier word collided with a sourceless suite of that tier. ⚠️ Both
    # orders are asserted, because which of the two false messages came back was
    # decided by the order the entries were written in.
    for label, accept_first in (
        ("a criterion spelled as a tier word, that tier's suite after it", True),
        ("and the same pair written the other way round", False),
    ):
        collide = _a_person_judged_suite(_block_at(_a_collection_example()))
        judged_suite = _block_at(collide, "test_tiers", "tiers", 0)
        # ⛔ The tier whose name is also a legal sourceless suite, derived rather
        # than spelled: the one this surface obliges to need nothing. A tier word
        # picked by position would be one whose own obligations refuse the plain
        # suite below, and the arm would redden on `needs` instead of on the
        # collision it is written for.
        needs_nothing = next(
            name for name, obliged in sorted(TIER_OBLIGATIONS.items()) if not obliged
        )
        judged_suite["selects"] = needs_nothing
        plain_suite = _a_suite(tier=needs_nothing, needs=[], stood_up_by=_DROP)
        _block_at(collide, "test_tiers")["tiers"] = (
            [judged_suite, plain_suite] if accept_first else [plain_suite, judged_suite]
        )
        collision_refused = _refused(collide)
        check(f"{label} loads", collision_refused is None, f"reported {collision_refused!r}")

    # ⚠️ The opt-in line, which is the one a reader would otherwise have to infer
    # from `started` -- and the field was replaceable by a constant without it.
    opt_in = _tier_read("end_to_end", _an_opt_in_suite_with_nothing_denied_but_denying)
    check(
        "an opt-in suite is reported as never started without being asked for",
        any("never started without being asked for" in line
            for line in _texts_at(opt_in, "report")),
        f"reported {opt_in['report']!r}",
    )
    # ⛔ And the tier word held at the point of asking, which is a different act
    # from holding a configuration's: a role asking under a project's own word
    # would otherwise get an empty answer and read it as a tier with nothing to
    # lack -- the collision § 31 names, arriving through the reading.
    try:
        _tier_read("smoke")
        said_text = None
    except ConfigError as error:
        said_text = error.key
    check(
        "a tier asked about under a word the surface does not state is refused",
        said_text == "test_tiers.tier",
        f"answered {said_text!r}",
    )
    # ⛔ § 1's collection against § 31's facet, which is where this reader had a
    # false refusal: `validate` resolves one view per root and each view carries
    # **that root's** `host` block, while this facet is the project's — so a
    # reference read out of the view refused a suite naming a sibling root's
    # workflow, for every project with several roots that stated a tier. ⚠️ Found
    # by reading the resolution rather than by a failing example, no shipped
    # example naming a workflow from a tier; and a false refusal at load time
    # stops every role on that project, which is the direction this may not fail
    # in.
    collection = _a_collection_example()
    if collection is None:
        failures += 1
        print("  FAIL  no example carries § 1's collection, so the per-root arm is unasserted")
    else:
        per_root = {
            _text_at(entry, "workflow")
            for named in as_block(_get(collection, "roots.code")).values()
            if isinstance(named, dict) and isinstance(named.get("host"), dict)
            for entry in as_list(_absent_as(as_block(named["host"]).get("checks"), []))
            if isinstance(entry, dict) and entry.get("workflow")
        }
        check(
            "the collection example states a workflow under a root, so this arm has a subject",
            bool(per_root),
            f"found {per_root!r}",
        )
        for label, name, wanted_refusal in (
            ("a suite naming a workflow one root states loads", sorted(per_root)[0], None),
            ("and one naming a workflow no root states is still refused",
             "A workflow no root mirrors", "test_tiers.tiers[0].workflow"),
        ):
            tiered_data = _a_test_tiers_block(workflow=name)(copy.deepcopy(collection))
            # ⚠️ The suite's own tier is one this example's `done:` list can
            # answer, or the person-judged arm would refuse first and neither
            # direction would be about the workflow at all.
            _block_at(tiered_data, "test_tiers", "tiers", 0)["tier"] = "integration"
            tier_refusal = _refused(tiered_data)
            check(label, tier_refusal == wanted_refusal, f"reported {tier_refusal!r}")

    # The invocation itself, which is what § 31 points the launching role at.
    buffer, failed = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(failed):
        code = main(["--skills-root", REPO_ROOT, "--no-check-paths", "--tier", "unit"])
    printed = buffer.getvalue()
    check(
        "the invocation prints the tier reading the launching role is pointed at",
        code == 0 and '"tier": "unit"' in printed,
        f"exited {code} having printed {printed[:160]!r} and {failed.getvalue()[:160]!r}",
    )
    # ⛔ The target asked about with no tier named, which is the one shape of this
    # pair that answers nothing: § 31 states the refusal per suite, so a target
    # alone is a question about which of nothing is refused. ⚠️ Held on the
    # invocation rather than on the method, the pairing being the parser's.
    buffer, failed = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(buffer), contextlib.redirect_stderr(failed):
        code = main(
            ["--skills-root", REPO_ROOT, "--no-check-paths", "--against-target", "a-target"]
        )
    check(
        "a target asked about with no tier named is a stop rather than a reading",
        code != 0 and "refused_on" in failed.getvalue(),
        f"exited {code} having printed {buffer.getvalue()[:160]!r} "
        f"and {failed.getvalue()[:160]!r}",
    )

    if failures:
        print(f"\n{failures} assertion(s) did not hold.")
    return 1 if failures else 0


def _load_bearing_absences(config: Config) -> list[str]:
    """Keys whose absence stops a role this project maps a carrier for."""
    carriers = as_block(config.get("carriers"))
    absent: list[str] = []
    # ⚠️ The day-log role has no absence of its own that stops it: its evidence
    # script is the plugin's, so there is no path a project can fail to state.
    # What stops it is § 26's, one step later -- a day can be measured against a
    # store with no address and simply not recorded.
    # § 26's, and conditioned on the **kind** as well as the carrier: the key
    # addresses a file store and nothing else, so a project on another kind is
    # not missing it. ⛔ Not a second rule about requiredness -- § 26 states the
    # key is not required, and this is the report that absence reaches a role as.
    if (
        carriers.get("day_log")
        and config.get(DESTINATION_KIND_PATH) == FILE_DESTINATION
        and config.get(OUT_DIR_PATH) is None
    ):
        absent.append(OUT_DIR_PATH)
    # ⛔ The spreadsheet kind's three, by the same rule and keyed the same way. ⚠️ A
    # key § 28's layer answers is **stated**, and is read off the list rather than
    # resolved -- the reason the report above gives, which binds here harder: this
    # runs for every carrier a project maps, so a value read here would stop a
    # reading that is about which keys are absent.
    if carriers.get("day_log") and config.get(DESTINATION_KIND_PATH) == SHEET_DESTINATION:
        listed = set(config.private_keys)
        absent.extend(
            path
            for path in SHEET_KEYS
            if path not in listed and config.get(path) is None
        )
    return absent


def _default_applied(path: str) -> Value:
    """Resolve an example with `path` removed, and return what the reader gave."""
    data = _a_valid_example()
    node, parts = data, path.split(".")
    for part in parts[:-1]:
        below = node.get(part, {})
        if not isinstance(below, dict):
            raise TypeError(f"{path}: {part} holds no block")
        node = below
    node.pop(parts[-1], None)
    with open_surface(SURFACE) as handle:
        facts = surface_facts(handle.read())
    return _resolve(data, EXAMPLES, facts, False).get(path)


def _surface_without_marker(text: str, path: str) -> tuple[str, bool]:
    """The surface with one key's `# required` marker struck, and whether it was.

    ⛔ Both halves are returned because a plant that does not land reports green.
    The strike is matched on the key's own declaration line -- the leaf, at the
    head of a line, carrying the marker -- so a rename on the surface makes the
    arm that uses this fail rather than pass on an unmodified copy.
    """
    leaf = path.rpartition(".")[2]
    out, landed = [], False
    for line in text.splitlines(keepends=True):
        if not landed and re.match(rf"^\s*{re.escape(leaf)}:", line) and "required" in line:
            line = line.replace("required", "stated by the project", 1)
            landed = True
        out.append(line)
    return "".join(out), landed


PLANTED_PLAN: Block = {"name": "plan", "heading": "Implementation plan",
                "fills": "the plan, from a scan of the code", "source": "code",
                "required": False}


def _with_item_audience(replace: Value = None, **overrides: Value) -> Mutation:
    """A mutation stating § 8's item triple, with a declared plan it may exempt.

    The triple's language is read off the example's own `language.work_item`,
    so only the plant that overrides it is about the language. `None` drops a key.
    """
    def mutate(data: Block) -> Block:
        _block_under(data, "work_item", "template")["declared"] = [
            dict(PLANTED_PLAN)]
        triple: Block = {"language": _get(data, "language.work_item"), "register": "business",
                  "audience": "whoever ordered the work", "exempt": ["plan"]}
        for key, value in overrides.items():
            if value is None:
                triple.pop(key, None)
            else:
                triple[key] = value
        _block_under(data, "language", "artifacts")["work_item"] = (
            triple if replace is None else replace)
        return data

    return mutate


OverrideCase = tuple[str, str, "dict[str, Value | _Absent]"]


def _override_case(label: str, key: str, changed: dict[str, Value | _Absent]) -> OverrideCase:
    """One case, its overrides held as keywords of any value."""
    return label, key, changed


def _override_cases(*cases: OverrideCase) -> tuple[OverrideCase, ...]:
    """The cases as given, each one's overrides held as keywords of any value."""
    return cases


def _planted_violations() -> list[tuple[str, str, Mutation]]:
    """(label, the key the refusal must name, how to break a valid example).

    One per branch of `validate` that does real work. A branch with no plant is
    a branch nothing asserts can fail.
    """

    def at(path: str, value: Value) -> Mutation:
        def mutate(data: Block) -> Block:
            node, parts = data, path.split(".")
            for part in parts[:-1]:
                below = node.setdefault(part, {})
                if not isinstance(below, dict):
                    raise TypeError(f"{path}: {part} holds no block to plant under")
                node = below
            node[parts[-1]] = value
            return data

        return mutate

    return [
        ("a value outside an alternation", "tracker.kind", at("tracker.kind", "gitlab")),
        # § 3's creation fields, one plant per arm.
        ("creation fields that are not a list", "tracker.create_fields",
         at("tracker.create_fields", "Components")),
        ("a creation field with no name", "tracker.create_fields[0]",
         at("tracker.create_fields", [{"value": ["a"]}])),
        ("a creation field stated twice", "tracker.create_fields[1]",
         at("tracker.create_fields", [{"field": "a"}, {"field": "a"}])),
        # § 3's fields a move carries, one plant per arm. ⚠️ The status each
        # names is read off the example rather than written, so the arms below
        # the one about an unknown status are reached rather than refused by it.
        ("move fields that are not a list", "tracker.transitions.fields",
         at("tracker.transitions.fields", "Resolution")),
        ("a move field with no status", "tracker.transitions.fields[0]",
         at("tracker.transitions.fields", [{"field": "a", "value": "b"}])),
        ("a move field with no field", "tracker.transitions.fields[0]",
         lambda data: _with_move_fields(data, [{"value": "b"}])),
        ("a move field to a status nothing names", "tracker.transitions.fields[0]",
         at("tracker.transitions.fields",
            [{"status": "<no status>", "field": "a", "value": "b"}])),
        ("a move field with no value", "tracker.transitions.fields[0]",
         lambda data: _with_move_fields(data, [{"field": "a"}])),
        ("a move field stated twice for one status", "tracker.transitions.fields[1]",
         lambda data: _with_move_fields(
             data, [{"field": "a", "value": "b"}, {"field": "a", "value": "c"}])),
        # § 7's routes, one plant per arm.
        ("routes that are not a list", ROUTES_KEY, at(ROUTES_KEY, "design")),
        ("a route naming neither a label nor a type", f"{ROUTES_KEY}[0]",
         lambda data: _with_typed_routes(data, [{"carrier": "c", "kind": "skill"}])),
        ("a route naming both a label and a type", f"{ROUTES_KEY}[0]",
         lambda data: _with_typed_routes(data, [{
             "label": "a", "type": PLANTED_ROUTE_TYPE, "carrier": "c", "kind": "skill",
         }])),
        ("a route on a type § 4.1 does not state", f"{ROUTES_KEY}[0]",
         lambda data: _with_typed_routes(data, [{
             "type": "a type nothing states", "carrier": "c", "kind": "skill",
         }])),
        ("a route on a type where § 4.1 carries none", f"{ROUTES_KEY}[0]",
         lambda data: {**data, ROUTES_KEY: [{
             "type": PLANTED_ROUTE_TYPE, "carrier": "c", "kind": "skill",
         }], "work_item": {**as_block(data.get("work_item", {})), "type": {
             "carrier": "none", "absent_reason": "nothing is typed here",
         }}}),
        ("a route with no carrier", f"{ROUTES_KEY}[0]",
         lambda data: _with_typed_routes(data, [{"label": "a", "kind": "skill"}])),
        ("a route to the person that also names a carrier", f"{ROUTES_KEY}[0]",
         lambda data: _with_typed_routes(data, [{
             "label": "a", "carrier": "c", "kind": PERSON_KIND,
         }])),
        ("a route to a carrier with no invocation name", f"{ROUTES_KEY}[0]",
         lambda data: _with_typed_routes(data, [{
             "label": "a", "carrier": "c", "kind": "hook",
         }])),
        ("one label routed twice", f"{ROUTES_KEY}[1]",
         lambda data: _with_typed_routes(data, [
             {"label": "a", "carrier": "c", "kind": "skill"},
             {"label": "a", "carrier": "d", "kind": "command"},
         ])),
        # § 3's non-blocking relations, one plant per arm.
        ("relations that are not a mapping", "tracker.relations",
         at("tracker.relations", ["related"])),
        ("a relation with no link type", "tracker.relations.related",
         at("tracker.relations", {"related": {"side": "outward"}})),
        ("a relation read from a side that is not one", "tracker.relations.related.side",
         at("tracker.relations", {"related": {"type": "a", "side": "upward"}})),
        ("two relations mapping one wording", "tracker.relations.also",
         at("tracker.relations", {"related": {"type": "a", "side": "inward"},
                                  "also": {"type": "a", "side": "inward"}})),
        ("an unsided relation beside a sided one on its type", "tracker.relations.also",
         at("tracker.relations", {"related": {"type": "a", "side": "outward"},
                                  "also": {"type": "a"}})),
        # § 4.2's writer per commitment value, one plant per arm.
        ("a commitment value's writer outside the set", "work_item.estimate.writer",
         _committed("orderer", estimate={"carrier": "label", "label_prefix": "E:",
                                         "writer": "somebody"})),
        ("a writer on a value carried nowhere", "work_item.due_date.writer",
         _committed("orderer", due_date={"carrier": "none", "absent_reason": "a",
                                         "writer": "procedure"})),
        ("a commitment writer where nothing maps ready", "work_item.estimate.writer",
         _committed(None, estimate={"carrier": "label", "label_prefix": "E:",
                                    "writer": "procedure"})),
        ("a procedure commitment under a never-written ready status",
         "work_item.due_date.writer",
         _committed("never", due_date={"carrier": "native", "writer": "procedure"})),
        # § 3's search coverage, one plant per arm.
        ("searched texts that are not a list", "tracker.search.texts",
         at("tracker.search.texts", "title")),
        ("searched texts stated empty", "tracker.search.texts",
         at("tracker.search.texts", [])),
        ("a searched text outside the list the surface shows", "tracker.search.texts",
         at("tracker.search.texts", ["title", "comments"])),
        ("a searched text stated twice", "tracker.search.texts",
         at("tracker.search.texts", ["body", "body"])),
        ("searched fields that are not a list of names", "tracker.search.fields",
         at("tracker.search.fields", ["Area", ""])),
        ("a searched field stated twice", "tracker.search.fields",
         at("tracker.search.fields", ["Area", "Area"])),
        # § 4.8's stated default, one plant per arm.
        ("a grouping map with no facet to read it from", f"{GROUPING_KEY}.{DEFAULT_FROM_KEY}",
         lambda data: _a_stated_default(data, default_from=_ABSENT)),
        ("a grouping default's facet with no map", f"{GROUPING_KEY}.{DEFAULT_MAP_KEY}",
         lambda data: _a_stated_default(data, default_map=_ABSENT)),
        ("a grouping default on a grouping the tracker names",
         f"{GROUPING_KEY}.{DEFAULT_FROM_KEY}",
         lambda data: _a_stated_default(data, current="discoverable")),
        ("a grouping default read from a facet that lists no values",
         f"{GROUPING_KEY}.{DEFAULT_FROM_KEY}",
         lambda data: _a_stated_default(data, default_from="code_root")),
        ("a grouping default read from a facet the project does not carry",
         f"{GROUPING_KEY}.{DEFAULT_FROM_KEY}",
         lambda data: _a_stated_default(data, priority={"carrier": "none",
                                                        "absent_reason": "unranked"})),
        ("a grouping map keyed by a value the facet does not list",
         f"{GROUPING_KEY}.{DEFAULT_MAP_KEY}",
         lambda data: _a_stated_default(data, default_map={"Low": "a-scope"})),
        ("a grouping map naming a blank grouping", f"{GROUPING_KEY}.{DEFAULT_MAP_KEY}",
         lambda data: _a_stated_default(data, default_map={"High": "  "})),
        ("a grouping map with no entries", f"{GROUPING_KEY}.{DEFAULT_MAP_KEY}",
         lambda data: _a_stated_default(data, default_map={})),
        ("a grouping map read as neither names nor positions",
         f"{GROUPING_KEY}.{DEFAULT_BY_KEY}",
         lambda data: _a_stated_default(data, default_by="ordinal")),
        ("a grouping map's reading stated with no map", f"{GROUPING_KEY}.{DEFAULT_BY_KEY}",
         lambda data: _a_stated_default(data, default_from=_ABSENT, default_map=_ABSENT,
                                        default_by=BY_POSITION)),
        ("a positional grouping map naming a grouping rather than a position",
         f"{GROUPING_KEY}.{DEFAULT_MAP_KEY}",
         lambda data: _a_stated_default(data, default_by=BY_POSITION,
                                        default_map={"High": "a-scope"})),
        ("a default by order beside a map", f"{GROUPING_KEY}.{DEFAULT_MAP_KEY}",
         lambda data: _an_order_default(data, default_map={"High": "a-scope"})),
        ("a default by order beside a map's reading", f"{GROUPING_KEY}.{DEFAULT_BY_KEY}",
         lambda data: _an_order_default(data, default_by=BY_POSITION)),
        ("a default by order where the tracker marks the current grouping",
         f"{GROUPING_KEY}.{DEFAULT_FROM_KEY}",
         lambda data: _an_order_default(data, current="discoverable")),
        ("a default by order with no order stated", f"{GROUPING_KEY}.{DEFAULT_FROM_KEY}",
         lambda data: _an_order_default(data, order="none")),
        ("a default by order where the order of work is kept in no grouping",
         f"{GROUPING_KEY}.{DEFAULT_FROM_KEY}",
         lambda data: _an_order_default(data, record={"carrier": "none",
                                                      "absent_reason": "no order is kept"})),
        ("a default by order on a grouping the order is not kept in",
         f"{GROUPING_KEY}.one-scope.{DEFAULT_FROM_KEY}", _an_order_on_the_other_grouping),
        ("a carrier outside its alternation", "work_item.type.carrier",
         at("work_item.type.carrier", "telepathy")),
        # § 6's per-role block, one plant per arm. ⛔ The scalar arm is the
        # withdrawn tolerance: a configuration written the way the first form of
        # that ruling told projects to write it has to stop loading, or the two
        # shapes coexist and one role goes on being wrong.
        ("a staging mode stated once for the whole project", "commit.staging",
         at("commit.staging", "sometimes")),
        # § 6's branch rules, one plant per refusal.
        ("branch rules written as one value", BRANCH_RULES_PATH,
         at(BRANCH_RULES_PATH, "release/*")),
        ("a branch rule that is not a block", f"{BRANCH_RULES_PATH}[0]",
         at(BRANCH_RULES_PATH, ["release/*"])),
        ("a branch rule with a key it does not have", f"{BRANCH_RULES_PATH}[0].otherwize",
         at(BRANCH_RULES_PATH, [{"branches": ["r/*"], "paths": ["docs/*"],
                                 "otherwise": "stop", "otherwize": "stop"}])),
        ("a branch rule naming no branch", f"{BRANCH_RULES_PATH}[0].branches",
         at(BRANCH_RULES_PATH, [{"branches": [], "paths": ["docs/*"],
                                 "otherwise": "stop"}])),
        ("a branch rule with a blank branch glob", f"{BRANCH_RULES_PATH}[0].branches[0]",
         at(BRANCH_RULES_PATH, [{"branches": [" "], "paths": ["docs/*"],
                                 "otherwise": "stop"}])),
        ("a branch rule admitting no path", f"{BRANCH_RULES_PATH}[0].paths",
         at(BRANCH_RULES_PATH, [{"branches": ["r/*"], "paths": [],
                                 "otherwise": "stop"}])),
        ("a branch rule admitting every path", f"{BRANCH_RULES_PATH}[0].paths[0]",
         at(BRANCH_RULES_PATH, [{"branches": ["r/*"], "paths": ["*"],
                                 "otherwise": "stop"}])),
        ("a branch rule with a crossing glob", f"{BRANCH_RULES_PATH}[0].paths[0]",
         at(BRANCH_RULES_PATH, [{"branches": ["r/*"], "paths": ["docs/**"],
                                 "otherwise": "stop"}])),
        ("a branch rule stating no `otherwise`", f"{BRANCH_RULES_PATH}[0].otherwise",
         at(BRANCH_RULES_PATH, [{"branches": ["r/*"], "paths": ["docs/*"]}])),
        ("a branch rule whose `otherwise` is not one", f"{BRANCH_RULES_PATH}[0].otherwise",
         at(BRANCH_RULES_PATH, [{"branches": ["r/*"], "paths": ["docs/*"],
                                 "otherwise": "warn"}])),
        ("a branch rule whose `push` is not one", f"{BRANCH_RULES_PATH}[0].push",
         at(BRANCH_RULES_PATH, [{"branches": ["r/*"], "paths": ["docs/*"],
                                 "otherwise": "stop", "push": "later"}])),
        ("a branch rule naming no paths that does push", f"{BRANCH_RULES_PATH}[0].paths",
         at(BRANCH_RULES_PATH, [{"branches": ["r/*"], "otherwise": "stop"}])),
        ("a `push: never` rule with an `otherwise` and no paths",
         f"{BRANCH_RULES_PATH}[0].otherwise",
         at(BRANCH_RULES_PATH, [{"branches": ["main"], "push": "never",
                                 "otherwise": "stop"}])),
        ("`commit_local` on a `push: never` rule", f"{BRANCH_RULES_PATH}[0].otherwise",
         at(BRANCH_RULES_PATH, [{"branches": ["main"], "paths": ["docs/*"],
                                 "push": "never", "otherwise": "commit_local"}])),
        # ⚠️ The out-of-alternation case is the generic enum rule's and is
        # planted there; what this arm answers is the *empty* value, which that
        # rule reads as absent and skips.
        ("a staging mode written empty", "commit.staging.finish",
         at("commit.staging.finish", None)),
        ("a staging entry for a role that does not commit", "commit.staging.day_log",
         at("commit.staging.day_log", "all")),
        # ⛔ Planted by unmapping a role the surface *does* state commits, not by
        # inventing one: a role outside that set is refused by the arm above, so
        # a plant written that way asserts the wrong arm and leaves this one
        # unasserted. Measured on this change, by review.
        ("a staging entry for a role `carriers` does not map", "commit.staging.review",
         lambda data: _without(data, "carriers.review")),
        ("a staging mode outside its alternation, held by the alternation rule",
         "commit.staging.finish", at("commit.staging.finish", "sometimes")),
        ("a staging entry keyed by something that is not a role", "commit.staging",
         _a_staging_entry_keyed_by_a_number),
        ("a staging entry for a commit the bookkeeping role never makes",
         "commit.staging.session",
         at("session.parts", ["tracker"])),
        ("a committing role mapped with no staging stated", "commit.staging.finish",
         lambda data: _without(data, "commit.staging.finish")),
        # § 23's thirds, one plant per arm.
        ("a parts list that is not a list", "session.parts",
         at("session.parts", "commit")),
        ("a third outside the vocabulary", "session.parts",
         at("session.parts", ["tracker", "telepathy"])),
        ("a third stated twice", "session.parts",
         at("session.parts", ["commit", "commit"])),
        ("a bookkeeping role mapped to run no third", "session.parts",
         at("session.parts", [])),
        # ⚠️ Its staging entry goes with the carrier, or § 6's unmapped-role arm
        # above refuses first and this arm is asserted by nothing.
        ("thirds stated while no bookkeeping role is mapped", "session.parts",
         lambda data: _without(
             _without(data, "carriers.session"), "commit.staging.session"
         )),
        # § 25's block, one plant per arm, and ⛔ both directions of the agreement
        # rather than one: a store configured for a third nothing runs and a third
        # running with `none` fail in opposite directions, and the first of them
        # reads from the configuration like a store being kept current.
        #
        # ⚠️ The commit third stays in this list, or § 6's own arm above refuses
        # first and this plant is asserted by nothing.
        ("a memory store stated for a third nothing runs", f"{MEMORY_KEY}.carrier",
         at("session.parts", ["tracker", "commit"])),
        ("the memory third running with no store carried", f"{MEMORY_KEY}.carrier",
         lambda data: at(f"{MEMORY_KEY}.absent_reason", "a planted reason")(
             at(f"{MEMORY_KEY}.carrier", "none")(
                 _without(_without(data, f"{MEMORY_KEY}.store"),
                          f"{MEMORY_KEY}.index")
             )
         )),
        # ⛔ The pinned keys under the carrier that resolves nothing inside the
        # store, one plant each: the second is reached only with the first key
        # gone, the loop refusing on whichever it meets first.
        ("a store pinned beside the carrier that composes no path",
         f"{MEMORY_KEY}.store", at(f"{MEMORY_KEY}.carrier", "derived")),
        ("an index named beside the carrier that composes no path",
         f"{MEMORY_KEY}.index",
         lambda data: at(f"{MEMORY_KEY}.carrier", "derived")(
             _without(data, f"{MEMORY_KEY}.store")
         )),
        # ⛔ The pairing of two individually legal values that is the hazard
        # written as a permission, which no single-key rule reaches.
        ("a derived store a save may write from any tree",
         f"{MEMORY_KEY}.write_from",
         lambda data: at(f"{MEMORY_KEY}.write_from", "any_tree")(
             at(f"{MEMORY_KEY}.carrier", "derived")(
                 _without(_without(data, f"{MEMORY_KEY}.store"),
                          f"{MEMORY_KEY}.index")
             )
         )),
        # ⛔ The other entry of the refused-keys table, and the key that is unique
        # to it: a project that keeps no memory stating which tree may write it
        # has written a policy for a third that does not run.
        ("a tree stated beside the carrier that writes nothing",
         f"{MEMORY_KEY}.write_from",
         lambda data: at(f"{MEMORY_KEY}.absent_reason", "a planted reason")(
             at(f"{MEMORY_KEY}.carrier", "none")(
                 at("session.parts", ["tracker", "commit"])(
                     _without(_without(data, f"{MEMORY_KEY}.store"),
                              f"{MEMORY_KEY}.index")
                 )
             )
         )),
        # ⛔ Both ways an index reaches outside the store it is supposed to sit in.
        ("an index climbing out of the store", f"{MEMORY_KEY}.index",
         at(f"{MEMORY_KEY}.index", "../elsewhere/index.md")),
        ("an index named absolutely", f"{MEMORY_KEY}.index",
         at(f"{MEMORY_KEY}.index", "/somewhere/else/index.md")),
        ("a memory carrier outside its alternation", f"{MEMORY_KEY}.carrier",
         at(f"{MEMORY_KEY}.carrier", "telepathy")),
        ("a write-from outside its alternation", f"{MEMORY_KEY}.write_from",
         at(f"{MEMORY_KEY}.write_from", "whichever_tree")),
        ("a unit outside its alternation", "work_item.estimate.unit",
         at("work_item.estimate.unit", "furlongs")),
        ("a rounding tie outside its alternation", "day_log.round_ties",
         at("day_log.round_ties", "sideways")),
        ("a sections mode outside its alternation", "day_log.sections",
         at("day_log.sections", "everything")),
        # § 9's streams and the chat source, one plant per arm. ⚠️ The example
        # these break is whichever `_a_valid_example` picks, and the two chat
        # halves below therefore set the kind rather than reading whatever that
        # file happened to state -- `_a_chat_kind_that_reads_an_archive` takes it
        # off the surface's own alternation, so neither plant names a vendor.
        ("a stream list that is not a list", STREAMS_PATH,
         at(STREAMS_PATH, "sessions")),
        # ⛔ The retired stream name itself, which is the arm no `# retired:`
        # clause can carry: a member is not a key, so this is the only thing in
        # the reader refusing it. ⚠️ And the one plant here whose value is a
        # literal rather than read off the surface -- the surface has stopped
        # stating the name, so there is nowhere left to read it from, which is
        # the same reason `RETIRED`'s own entries are spelled out.
        ("a stream the surface has stopped stating", STREAMS_PATH,
         at(STREAMS_PATH, ["sessions", "telegram"])),
        ("a stream outside the surface's list at all", STREAMS_PATH,
         at(STREAMS_PATH, ["sessions", "telepathy"])),
        ("a stream stated twice", STREAMS_PATH,
         at(STREAMS_PATH, ["sessions", "sessions"])),
        # ⛔ Both directions of the agreement, each planted on the half the other
        # cannot reach: a chat stream whose source says there is none, and a
        # source no stream opens.
        ("the chat stream listed with no source to read", CHAT_KIND_PATH,
         _a_chat_stream_with_no_source),
        ("a chat source no stream opens", STREAMS_PATH, _a_chat_source_no_stream_reads),
        ("a chat kind outside its alternation", CHAT_KIND_PATH,
         at(CHAT_KIND_PATH, "smoke_signals")),
        ("a required key present but empty", "host.repo", at("host.repo", None)),
        ("an inherited set that is not a list", "environment.inherits",
         at("environment.inherits", "GH_TOKEN")),
        # ⚠️ The stand-in is worded so the boundary carrier's own outward check
        # reads it as a placeholder rather than as a value: a plant that reddens
        # the scan § 6 runs over a diff is a plant to be waved through
        # on every commit. What this asserts is the name *shape*, and any string
        # carrying an `=` fails that whatever follows it.
        ("an inherited entry that is not a variable name", "environment.inherits[0]",
         at("environment.inherits", ["GH_TOKEN=value-goes-here"])),
        ("an inherited entry that is not a string at all", "environment.inherits[0]",
         at("environment.inherits", [1])),
        ("a statuses list that is not a list", "statuses", at("statuses", "open")),
        # § 4.2's workflow per item type, one plant per arm of `_held_to_statuses_by_type`.
        ("a workflow per type that is not a mapping", f"work_item.type.{STATUSES_BY_TYPE}",
         at(f"work_item.type.{STATUSES_BY_TYPE}", ["bug"])),
        ("a workflow keyed by a type the project does not list",
         f"work_item.type.{STATUSES_BY_TYPE}.no-such-type",
         at(f"work_item.type.{STATUSES_BY_TYPE}", {"no-such-type": []})),
        ("a type's workflow that is not a list", f"work_item.type.{STATUSES_BY_TYPE}.bug",
         at(f"work_item.type.{STATUSES_BY_TYPE}", {"bug": "open"})),
        ("a type's status with no name", f"work_item.type.{STATUSES_BY_TYPE}.bug[0].name",
         at(f"work_item.type.{STATUSES_BY_TYPE}",
            {"bug": [{"role": "initial", "writer": "procedure"}]})),
        ("a type's workflow mapping one role twice", f"work_item.type.{STATUSES_BY_TYPE}.bug",
         at(f"work_item.type.{STATUSES_BY_TYPE}", {"bug": [
             {"name": "a", "role": "initial", "writer": "procedure"},
             {"name": "b", "role": "initial", "writer": "procedure"}]})),
        ("a workflow per type beside a type carried by nothing",
         f"work_item.type.{STATUSES_BY_TYPE}",
         at("work_item.type", {"carrier": "none", "absent_reason": "planted",
                               STATUSES_BY_TYPE: {"bug": []}})),
        ("a type's `ready` status written `never` beside a commitment the procedure writes",
         "work_item.due_date.writer",
         lambda data: at(f"work_item.type.{STATUSES_BY_TYPE}", {"bug": [
             {"name": "held", "role": COMMITTED_ROLE, "writer": "never"}]})(
             _committed("procedure", due_date={"carrier": "native", "writer": "procedure"})(data))),
        ("a transition field for a status no list of statuses names",
         "tracker.transitions.fields[0]",
         lambda data: at("tracker.transitions.fields",
                         [{"status": "no-such-status", "field": "a", "value": "b"}])(
             at(f"work_item.type.{STATUSES_BY_TYPE}", {"bug": [
                 {"name": "triaged", "role": "in_flight", "writer": "procedure"}]})(data))),
        ("a status entry that is not a block", "statuses[0]", at("statuses", ["open"])),
        ("a status with no name", "statuses[0].name",
         at("statuses", [{"role": "initial", "writer": "procedure"}])),
        ("a status role outside the vocabulary", "statuses[0].role",
         at("statuses", [{"name": "x", "role": "sideways", "writer": "procedure"}])),
        ("a status writer outside the vocabulary", "statuses[0].writer",
         at("statuses", [{"name": "x", "role": "initial", "writer": "the cat"}])),
        # § 4.2's classed form, one plant per refusal.
        ("a status stating both forms of its writer", "statuses[0].writers",
         at("statuses", [{"name": "x", "role": "initial", "writer": "deploy",
                          "writers": [dict(w) for w in TWO_WRITERS]}])),
        ("a classed status naming one writer alone", "statuses[0].writers",
         _classed(TWO_WRITERS[0])),
        ("a classed writer that is not a block", "statuses[0].writers[1]",
         _classed(TWO_WRITERS[0], "deploy")),
        ("a classed writer carrying a key nothing reads",
         "statuses[0].writers[1].kinds",
         _classed(TWO_WRITERS[0], {"writer": "deploy", "paths": ["app/*"],
                                   "kinds": ["tooling"]})),
        ("a classed writer outside the vocabulary", "statuses[0].writers[1].writer",
         _classed(TWO_WRITERS[0], {"writer": "the cat", "rest": True})),
        ("a class written by nobody", "statuses[0].writers[1].writer",
         _classed(TWO_WRITERS[0], {"writer": "never", "rest": True})),
        ("one writer with two classes", "statuses[0].writers[1].writer",
         _classed(TWO_WRITERS[0], {"writer": "procedure", "rest": True})),
        ("a classed writer stating no class", "statuses[0].writers[1]",
         _classed(TWO_WRITERS[0], {"writer": "deploy"})),
        ("a classed writer stating paths and the remainder", "statuses[0].writers[1]",
         _classed(TWO_WRITERS[0],
                  {"writer": "deploy", "paths": ["app/*"], "rest": True})),
        ("a remainder that is not `true`", "statuses[0].writers[1].rest",
         _classed(TWO_WRITERS[0], {"writer": "deploy", "rest": "yes"})),
        ("two remainders", "statuses[0].writers[1].rest",
         _classed({"writer": "procedure", "rest": True},
                  {"writer": "deploy", "rest": True})),
        ("a classed writer stating the remainder and the empty change",
         "statuses[0].writers[1]",
         _classed(TWO_WRITERS[0], {"writer": "deploy", "rest": True, "empty": True})),
        ("an empty-change class that is not `true`", "statuses[0].writers[1].empty",
         _classed(TWO_WRITERS[0], {"writer": "deploy", "empty": "yes"})),
        ("an empty-change class held by a writer that acts on a change",
         "statuses[0].writers[1].writer",
         _classed(TWO_WRITERS[0], {"writer": "deploy", "empty": True})),
        ("two empty-change classes", "statuses[0].writers[1].empty",
         _classed({"writer": "procedure", "empty": True},
                  {"writer": "deploy", "empty": True})),
        ("a class with no glob", "statuses[0].writers[1].paths",
         _classed(TWO_WRITERS[0], {"writer": "deploy", "paths": []})),
        ("a class whose glob matches everything", "statuses[0].writers[1].paths[0]",
         _classed(TWO_WRITERS[0], {"writer": "deploy", "paths": ["*"]})),
        ("two classes stating one glob", "statuses[0].writers[1].paths[0]",
         _classed(TWO_WRITERS[0], {"writer": "deploy", "paths": ["ci/*"]})),
        # § 32's shape, and then the one refusal that is about `reversals` and
        # `statuses` **agreeing** rather than about either on its own -- the
        # target-no-status-maps case, last of the three `to_role` plants.
        #
        # ⛔ **Its target is derived and not a literal, and the literal was the
        # quiet pass.** The role has to be one the surface states *and* this
        # example maps no status to: written as `deployed`, the plant was one
        # rename away from being refused by the **vocabulary** branch under the
        # identical key, which reads green while asserting nothing about the
        # agreement branch. ⚠️ The arm that reports a project coming to map it is
        # the complement and is honest either way -- `broken` becomes `None` and
        # the case reddens -- so only the vocabulary route needed closing.
        ("a reversals list that is not a list", "reversals",
         at("reversals", "backwards")),
        ("a reversal entry that is not a block", "reversals[0]",
         at("reversals", ["back"])),
        ("a reversal with no trigger", "reversals[0].trigger",
         at("reversals", [{"to_role": "initial", "writer": "automation"}])),
        ("a reversal trigger outside the vocabulary", "reversals[0].trigger",
         at("reversals", [{"trigger": "a hunch", "to_role": "initial",
                           "writer": "automation"}])),
        ("one trigger ruled twice", "reversals[1].trigger",
         at("reversals", [{"trigger": "merged_under_a_later_role",
                           "to_role": "initial", "writer": "automation"},
                          {"trigger": "merged_under_a_later_role",
                           "to_role": "initial", "writer": "procedure"}])),
        ("a reversal with no target role", "reversals[0].to_role",
         at("reversals", [{"trigger": "merged_under_a_later_role",
                           "writer": "automation"}])),
        ("a reversal target outside the vocabulary", "reversals[0].to_role",
         at("reversals", [{"trigger": "merged_under_a_later_role",
                           "to_role": "sideways", "writer": "automation"}])),
        ("a reversal target no status maps", "reversals[0].to_role",
         at("reversals", [{"trigger": "merged_under_a_later_role",
                           "to_role": _a_role_no_status_maps(),
                           "writer": "automation"}])),
        ("a reversal with no writer", "reversals[0].writer",
         at("reversals", [{"trigger": "merged_under_a_later_role",
                           "to_role": "initial"}])),
        ("a reversal writer outside the vocabulary", "reversals[0].writer",
         at("reversals", [{"trigger": "merged_under_a_later_role",
                           "to_role": "initial", "writer": "the cat"}])),
        # § 33's shape, one plant per arm — and the two that are about **two**
        # keys rather than one are the last of the `advances` group: an advance
        # to a role no status maps, which is § 32's agreement plant one facet
        # over and built the same derived way, and an advance with no batch to
        # make it over.
        ("a deploy list that is not a list", "deploy", at("deploy", "everywhere")),
        ("a deploy target that is not a block", "deploy[0]", at("deploy", ["staging"])),
        ("a key § 33 declares on no target", "deploy[0].host",
         at("deploy", [_a_deploy_target(host="a machine this surface may not hold")])),
        ("a target with no name", "deploy[0].name",
         at("deploy", [_a_deploy_target(name=_ABSENT)])),
        ("a target name written blank", "deploy[0].name",
         at("deploy", [_a_deploy_target(name="   ")])),
        ("one name on two targets", "deploy[1].name",
         at("deploy", [_a_deploy_target(), _a_deploy_target()])),
        # ⛔ Both ways the liveness key fails to say anything, which is the pair
        # § 1's identical rule for `code_root_runs_nothing` names: the key left
        # out, and the key written as a word a truthy read would accept. ⚠️ The
        # second is the one that ships a live target as not live.
        ("a target saying nothing about being live", "deploy[0].not_live",
         at("deploy", [_a_deploy_target(not_live=_ABSENT)])),
        ("liveness written as a word rather than a boolean", "deploy[0].not_live",
         at("deploy", [_a_deploy_target(not_live="yes")])),
        ("a target with no invocation shape", "deploy[0].invoke",
         at("deploy", [_a_deploy_target(invoke=_ABSENT)])),
        ("an invocation shape outside its alternation", "deploy[0].invoke",
         at("deploy", [_a_deploy_target(invoke="telepathy")])),
        ("a command target with no command", "deploy[0].command",
         at("deploy", [_a_deploy_target(command=_ABSENT)])),
        ("a command written blank", "deploy[0].command",
         at("deploy", [_a_deploy_target(command="   ")])),
        # ⛔ Both directions of every per-shape key: one the shape needs and the
        # entry leaves out, one the entry states and the shape never reads. The
        # second direction is the one a reader is tempted to tolerate, and
        # tolerating it leaves a ref beside a command that takes none — a fact
        # written where a reader expects it to be read.
        ("a dispatching target with no workflow", "deploy[0].workflow",
         at("deploy", [_a_deploy_target(invoke="dispatch", command=_ABSENT,
                                        ref="a-ref")])),
        ("a dispatching target with no ref", "deploy[0].ref",
         at("deploy", [_a_deploy_target(invoke="dispatch", command=_ABSENT,
                                        workflow="a-workflow")])),
        ("a command stated beside a shape that runs none", "deploy[0].command",
         at("deploy", [_a_deploy_target(invoke="by_hand", workflow="a-workflow",
                                        ref="a-ref")])),
        ("a ref stated beside a command", "deploy[0].ref",
         at("deploy", [_a_deploy_target(ref="a-ref")])),
        ("inputs stated beside a command", "deploy[0].inputs",
         at("deploy", [_a_deploy_target(inputs={"a": "b"})])),
        # ⚠️ **`command_root` beside a dispatch is not planted here**, and the
        # reason is measured rather than an omission: two rules refuse on that
        # key — this facet's shape rule and § 1's does-any-root-declare-it rule —
        # and the base example declares no command root, so a plant naming one
        # would be refused by § 1's whichever this facet did. ⛔ With
        # `_validate_deploy` disabled it stayed **green** on exactly that
        # substitution. What holds it instead is the arm in the § 33 section
        # below, which reads the refusal's own text.
        # ⚠️ The arm below it *is* planted here, and is § 1's rule rather than
        # this facet's: a root nothing declares, on the shape that reads the key.
        # ⚠️ The workflow arm is planted on a name no entry of `host.checks`
        # carries rather than on a blank one: a blank is refused by the shape
        # rule above it under the same key, which reads green while asserting
        # nothing about the agreement with § 2's own list.
        ("a workflow no host check names", "deploy[0].workflow",
         at("deploy", [_a_deploy_target(invoke="dispatch", command=_ABSENT,
                                        workflow="a workflow nothing states",
                                        ref="a-ref")])),
        ("a command root no code root declares", "deploy[0].command_root",
         at("deploy", [_a_deploy_target(command_root="a root nothing declares")])),
        # ⛔ The other direction of § 33's own `code_root`, and the one a
        # single-root example can reach: a project with one repository has one
        # answer, so the key written there is a fact nothing reads. ⚠️ The
        # collection's side of the same rule -- required where there are two --
        # is in the § 33 `code_root` section below, no view and no single-root
        # fixture being able to state two roots at all.
        ("a repository named on a target where the project has one",
         "deploy[0].code_root",
         at("deploy", [_a_deploy_target(code_root="code")])),
        ("inputs that are not a mapping", "deploy[0].inputs",
         at("deploy", [_a_deploy_target(
             invoke="dispatch", command=_ABSENT, ref="a-ref",
             workflow=_a_workflow_the_example_states(), inputs=["a"])])),
        ("an inputs mapping carrying nothing", "deploy[0].inputs",
         at("deploy", [_a_deploy_target(
             invoke="dispatch", command=_ABSENT, ref="a-ref",
             workflow=_a_workflow_the_example_states(), inputs={})])),
        # § 33's choices, one plant per arm. The last group is about the command's
        # text, where the two directions of the agreement are separate plants.
        *(
            (label, f"deploy[0].{key}", at("deploy", [_a_deploy_target(**_overrides({
                "command": "ship {choose:scope}", "choices": [_a_choice(**changed)],
            }))]))
            for label, key, changed in _override_cases(
                ("a choice with a key § 33 does not declare", "choices[0].allow", {"allow": 1}),
                ("a choice with no name", "choices[0].name", {"name": _ABSENT}),
                ("a choice name no placement could carry", "choices[0].name", {"name": "a b"}),
                ("a choice with no values", "choices[0].values", {"values": _ABSENT}),
                ("choice values that are not a list", "choices[0].values", {"values": "all"}),
                ("a choice with no value in it", "choices[0].values", {"values": []}),
                ("a choice value that is not a string", "choices[0].values[1]",
                 {"values": ["some", True]}),
                ("a choice value over two lines", "choices[0].values[1]",
                 {"values": ["some", "a\nb"]}),
                ("a choice value stated twice", "choices[0].values[1]",
                 {"values": ["some", "some"]}),
                *(
                    _override_case(f"a command's choice value a shell reads as more: {value!r}",
                                   "choices[0].values[1]", {"values": ["some", value]})
                    for value in (
                        "two words", "a;b", "$(a)", "`a`", "$A", "a|b", "a&b", "a>b",
                        "it's", 'a"b', "a*", "a?", "[a]", "{a,b}", "a\\b", "~a", "#a",
                        "!a", "-rf", "=a", "\u0430",
                    )
                ),
                ("a choice with no default", "choices[0].default", {"default": _ABSENT}),
                ("a default outside the values", "choices[0].default", {"default": "most"}),
                ("a list default on a choice of one", "choices[0].default",
                 {"default": ["some"]}),
                ("one default on a choice of several", "choices[0].default",
                 {"joined_by": ","}),
                ("an empty default on a choice of several", "choices[0].default",
                 {"joined_by": ",", "default": []}),
                ("a default naming one value twice", "choices[0].default",
                 {"joined_by": ",", "default": ["some", "some"]}),
                ("an empty join", "choices[0].joined_by", {"joined_by": ""}),
                ("a join a shell reads as more", "choices[0].joined_by", {"joined_by": " "}),
                ("a join a value carries", "choices[0].joined_by", {"joined_by": "l"}),
                ("warnings that are not a mapping", "choices[0].warnings",
                 {"warnings": ["slow"]}),
                ("an empty warnings mapping", "choices[0].warnings", {"warnings": {}}),
                ("a warning about a value the choice does not carry",
                 "choices[0].warnings", {"warnings": {"most": "slow"}}),
                ("a warning stating nothing", "choices[0].warnings",
                 {"warnings": {"all": " "}}),
            )
        ),
        # § 33's tree conditions, one plant per arm.
        *(
            (label, f"deploy[0].{key}", at("deploy", [_a_deploy_target(**changed)]))
            for label, key, changed in _override_cases(
                ("tree conditions that are not a list", "tree",
                 {"tree": {"condition": "clean"}}),
                ("a tree list carrying nothing", "tree", {"tree": []}),
                ("a tree condition that is not a block", "tree[0]", {"tree": ["clean"]}),
                ("a tree condition with a key § 33 does not declare", "tree[0].when",
                 {"tree": [_a_tree_condition(when="always")]}),
                ("a tree condition outside the vocabulary", "tree[0].condition",
                 {"tree": [_a_tree_condition(condition="tidy")]}),
                ("a tree condition with no condition", "tree[0].condition",
                 {"tree": [_a_tree_condition(condition=_ABSENT)]}),
                ("a tree condition stated twice", "tree[1].condition",
                 {"tree": [_a_tree_condition(), _a_tree_condition(holds="advance")]}),
                ("a tree condition holding something outside the vocabulary",
                 "tree[0].holds", {"tree": [_a_tree_condition(holds="release")]}),
                ("a tree condition holding nothing stated", "tree[0].holds",
                 {"tree": [_a_tree_condition(holds=_ABSENT)]}),
                ("a branch condition naming no branch", "tree[0].branch",
                 {"tree": [_a_tree_condition(condition="on_branch")]}),
                ("a branch condition naming an empty branch", "tree[0].branch",
                 {"tree": [_a_tree_condition(condition="on_branch", branch=" ")]}),
                ("a branch beside a condition that never reads it", "tree[0].branch",
                 {"tree": [_a_tree_condition(branch="main")]}),
                *(
                    _override_case(
                        f"a tree on a {shape} target, which runs from no local tree", "tree",
                        {"invoke": shape, "command": _ABSENT, "ref": "a-ref",
                         "workflow": _a_workflow_the_example_states(),
                         "tree": [_a_tree_condition()]})
                    for shape in ("dispatch", "by_hand")
                ),
            )
        ),
        # § 33's background run, one plant per arm.
        *(
            (label, f"deploy[0].{key}", at("deploy", [_a_deploy_target(**changed)]))
            for label, key, changed in _override_cases(
                ("a background run that is not a block", "background",
                 {"background": "deploy.log"}),
                ("a background run stating no log", "background.log", {"background": {}}),
                ("a background run whose log is empty", "background.log",
                 {"background": {"log": " "}}),
                ("a background run whose log is not a string", "background.log",
                 {"background": {"log": ["deploy.log"]}}),
                ("a background run with a key § 33 does not declare", "background.follow",
                 {"background": {"log": "deploy.log", "follow": "tail -f deploy.log"}}),
                *(
                    _override_case(
                        f"a background run on a {shape} target, which runs no local command",
                        "background",
                        {"invoke": shape, "command": _ABSENT, "ref": "a-ref",
                         "workflow": _a_workflow_the_example_states(),
                         "background": {"log": "deploy.log"}})
                    for shape in ("dispatch", "by_hand")
                ),
            )
        ),
        ("choices that are not a list", "deploy[0].choices",
         at("deploy", [_a_deploy_target(choices={"scope": "all"})])),
        ("a choices list carrying nothing", "deploy[0].choices",
         at("deploy", [_a_deploy_target(choices=[])])),
        ("a choice that is not a block", "deploy[0].choices[0]",
         at("deploy", [_a_deploy_target(choices=["scope"])])),
        ("one choice name twice", "deploy[0].choices[1].name",
         at("deploy", [_a_deploy_target(command="ship {choose:scope}",
                                        choices=[_a_choice(), _a_choice()])])),
        ("a choice of an input the target always sends", "deploy[0].choices[0].name",
         at("deploy", [_a_deploy_target(
             invoke="dispatch", command=_ABSENT, ref="a-ref",
             workflow=_a_workflow_the_example_states(),
             inputs={"scope": "some"}, choices=[_a_choice()])])),
        ("a choice the command never places", "deploy[0].command",
         at("deploy", [_a_deploy_target(command="ship it", choices=[_a_choice()])])),
        ("a placement no choice declares", "deploy[0].command",
         at("deploy", [_a_deploy_target(command="ship {choose:scope} {choose:other}",
                                        choices=[_a_choice()])])),
        ("a batch placement no choice declares", "deploy[0].batch",
         at("deploy", [_a_deploy_target(command="ship {choose:scope}",
                                        choices=[_a_choice()],
                                        batch="list {choose:other}")])),
        ("a batch placing a choice on a target declaring none", "deploy[0].batch",
         at("deploy", [_a_deploy_target(batch="list {choose:scope}")])),
        ("a batch placement § 33 does not state", "deploy[0].batch",
         at("deploy", [_a_deploy_target(batch="list {deploy:branch}")])),
        ("a batch placing a target name a shell reads as more", "deploy[0].batch",
         at("deploy", [_a_deploy_target(name="a target",
                                        batch="list {deploy:target}")])),
        ("a dispatch's choice value a shell reads as more, where its batch places it",
         "deploy[0].choices[0].values[1]",
         at("deploy", [_a_deploy_target(
             invoke="dispatch", command=_ABSENT, ref="a-ref",
             workflow=_a_workflow_the_example_states(), batch="list {choose:scope}",
             choices=[_a_choice(values=["some", "all of it"])])])),
        ("a dispatch's join a shell reads as more, where its batch places it",
         "deploy[0].choices[0].joined_by",
         at("deploy", [_a_deploy_target(
             invoke="dispatch", command=_ABSENT, ref="a-ref",
             workflow=_a_workflow_the_example_states(), batch="list {choose:scope}",
             choices=[_a_choice(joined_by=" ", default=["some"])])])),
        ("a choice placed inside a nested command", "deploy[0].live_data_step.apply",
         at("deploy", [_a_deploy_target(
             command="ship {choose:scope}", choices=[_a_choice()],
             live_data_step=_a_live_data_step(apply="write {choose:scope}"))])),
        ("a choice placed in a dispatch's ref", "deploy[0].ref",
         at("deploy", [_a_deploy_target(
             invoke="dispatch", command=_ABSENT, ref="{choose:scope}",
             workflow=_a_workflow_the_example_states(), choices=[_a_choice()])])),
        ("a requires list that is not a list", "deploy[0].requires",
         at("deploy", [_a_deploy_target(requires="a credential")])),
        ("a precondition written blank", "deploy[0].requires[0]",
         at("deploy", [_a_deploy_target(requires=["   "])])),
        ("a target with no advance stated", "deploy[0].advances",
         at("deploy", [_a_deploy_target(advances=_ABSENT)])),
        ("an advance outside the vocabulary", "deploy[0].advances",
         at("deploy", [_a_deploy_target(advances="sideways", batch="a-command")])),
        ("an advance no status maps", "deploy[0].advances",
         at("deploy", [_a_deploy_target(advances=_a_role_no_status_maps(),
                                        batch="a-command")])),
        ("an advance with no batch to make it over", "deploy[0].batch",
         at("deploy", [_a_deploy_target(advances=_a_role_some_status_maps())])),
        ("a batch written blank", "deploy[0].batch",
         at("deploy", [_a_deploy_target(batch="   ")])),
        # ⛔ § 33's publishing half, every arm of it. ⚠️ Each plant leaves one key
        # out or writes one wrong value and nothing else, so a refusal arriving
        # under another key is this list saying the plant missed rather than the
        # rule holding.
        ("a target saying nothing about the grouping it publishes", "deploy[0].grouping",
         at("deploy", [_a_deploy_target(grouping=_ABSENT)])),
        ("a grouping written as something that is not a name", "deploy[0].grouping",
         at("deploy", [_a_deploy_target(grouping=["a-grouping"])])),
        ("a grouping written blank", "deploy[0].grouping",
         at("deploy", [_a_deploy_target(grouping="   ")])),
        # ⛔ The single form named by anything but what it resolves to, which is
        # § 4.8's own refusal for a gate check one facet over.
        ("a grouping no name of the facet's answers to", "deploy[0].grouping",
         at("deploy", [_a_deploy_target(grouping="a grouping nothing plans in")])),
        ("a target saying nothing about a precondition", "deploy[0].requires_role",
         at("deploy", [_a_deploy_target(requires_role=_ABSENT)])),
        ("a precondition outside the role vocabulary", "deploy[0].requires_role",
         at("deploy", [_a_deploy_target(requires_role="sideways",
                                        batch="a-command")])),
        ("a precondition naming a role no status maps", "deploy[0].requires_role",
         at("deploy", [_a_deploy_target(requires_role=_a_role_no_status_maps(),
                                        batch="a-command")])),
        # ⛔ The set the bar is read over has to exist: no grouping named and no
        # batch stated is a precondition over nothing.
        ("a precondition with neither a grouping nor a batch to read it over",
         "deploy[0].requires_role",
         at("deploy", [_a_deploy_target(requires_role=_a_role_some_status_maps())])),
        ("a target saying nothing about whether it publishes", "deploy[0].publishes",
         at("deploy", [_a_deploy_target(publishes=_ABSENT)])),
        ("publishing written as a word rather than a boolean", "deploy[0].publishes",
         at("deploy", [_a_deploy_target(publishes="yes")])),
        ("a target that publishes while naming no grouping", "deploy[0].publishes",
         at("deploy", [_a_deploy_target(publishes=True)])),
        # ⛔ § 33's `excludes`, every arm the reader refuses.
        ("an exclusion that is not a block", f"deploy[0].{EXCLUDES}",
         at("deploy", [_a_deploy_target(
             requires_role=_a_role_some_status_maps(), batch="a-command",
             **_overrides({EXCLUDES: ["release"]}))])),
        ("an exclusion by title, which is prose", f"deploy[0].{EXCLUDES}.titles",
         at("deploy", [_a_deploy_target(
             requires_role=_a_role_some_status_maps(), batch="a-command",
             **_overrides({EXCLUDES: {"titles": ["Release"]}}))])),
        ("an exclusion naming an empty list", f"deploy[0].{EXCLUDES}.labels",
         at("deploy", [_a_deploy_target(
             requires_role=_a_role_some_status_maps(), batch="a-command",
             **_overrides({EXCLUDES: {"labels": []}}))])),
        ("an exclusion on a target reading no set", f"deploy[0].{EXCLUDES}",
         at("deploy", [_a_deploy_target(**_overrides({EXCLUDES: {"labels": ["release"]}}))])),
        ("an exclusion by type where no item carries one", f"deploy[0].{EXCLUDES}.types",
         lambda data: at("work_item.type", {"carrier": "none", "absent_reason": "planted"})(
             at("deploy", [_a_deploy_target(
                 requires_role=_a_role_some_status_maps(), batch="a-command",
                 **_overrides({EXCLUDES: {"types": ["Chore"]}}))])(data))),
        # ⛔ § 33's `advance_requires`, every arm. ⚠️ The base example states no
        # tier, so the tier plant is the `carrier: none` arm: a project with no
        # tier has none for a check to name.
        ("checks an advance rests on, beside a target that advances nothing",
         f"deploy[0].{ADVANCE_REQUIRES}",
         at("deploy", [_a_deploy_target(advance_requires=[{"reading": "a reading"}])])),
        ("checks an advance rests on written as something that is not a list",
         f"deploy[0].{ADVANCE_REQUIRES}",
         at("deploy", [_an_advancing_target(advance_requires="a tier")])),
        ("an advance resting on an empty list of checks",
         f"deploy[0].{ADVANCE_REQUIRES}",
         at("deploy", [_an_advancing_target(advance_requires=[])])),
        ("a check that is not a mapping", f"deploy[0].{ADVANCE_REQUIRES}[0]",
         at("deploy", [_an_advancing_target(advance_requires=["a tier"])])),
        ("a check carrying a key § 33 does not declare",
         f"deploy[0].{ADVANCE_REQUIRES}[0].suite",
         at("deploy", [_an_advancing_target(advance_requires=[{"suite": "a suite"}])])),
        ("a check naming itself as a tier and a reading at once",
         f"deploy[0].{ADVANCE_REQUIRES}[0]",
         at("deploy", [_an_advancing_target(
             advance_requires=[{"tier": "a tier", "reading": "a reading"}])])),
        ("a check naming itself by neither key", f"deploy[0].{ADVANCE_REQUIRES}[0]",
         at("deploy", [_an_advancing_target(advance_requires=[{}])])),
        ("a reading written blank", f"deploy[0].{ADVANCE_REQUIRES}[0].reading",
         at("deploy", [_an_advancing_target(advance_requires=[{"reading": "   "}])])),
        ("a tier no `test_tiers` states", f"deploy[0].{ADVANCE_REQUIRES}[0].tier",
         at("deploy", [_an_advancing_target(advance_requires=[{"tier": "a tier"}])])),
        ("one name carried by two checks", f"deploy[0].{ADVANCE_REQUIRES}[1].reading",
         at("deploy", [_an_advancing_target(
             advance_requires=[{"reading": "a reading"}, {"reading": "a reading"}])])),
        # ⛔ § 33's `after_verified`, every arm. ⚠️ Each plant breaks one key of a
        # step that `_a_step_after` builds whole, so a refusal under another key
        # is the plant missing rather than the rule holding.
        ("steps after a verification on a target reached by hand",
         f"deploy[0].{AFTER_VERIFIED}",
         at("deploy", [_a_deploy_target(
             invoke="by_hand", command=_ABSENT, ref="a-ref",
             workflow=_a_workflow_the_example_states(),
             after_verified=[_a_step_after()])])),
        ("steps after a verification written as something that is not a list",
         f"deploy[0].{AFTER_VERIFIED}",
         at("deploy", [_a_deploy_target(after_verified=_a_step_after())])),
        ("an empty list of steps after a verification", f"deploy[0].{AFTER_VERIFIED}",
         at("deploy", [_a_deploy_target(after_verified=[])])),
        ("a step that is not a mapping", f"deploy[0].{AFTER_VERIFIED}[0]",
         at("deploy", [_a_deploy_target(after_verified=["git tag"])])),
        ("a step carrying a key § 33 does not declare",
         f"deploy[0].{AFTER_VERIFIED}[0].when",
         at("deploy", [_a_deploy_target(after_verified=[_a_step_after(when="after")])])),
        ("a step with no name", f"deploy[0].{AFTER_VERIFIED}[0].name",
         at("deploy", [_a_deploy_target(after_verified=[_a_step_after(name=_ABSENT)])])),
        ("a step named with a space", f"deploy[0].{AFTER_VERIFIED}[0].name",
         at("deploy", [_a_deploy_target(after_verified=[_a_step_after(name="a tag")])])),
        ("one name carried by two steps", f"deploy[0].{AFTER_VERIFIED}[1].name",
         at("deploy", [_a_deploy_target(
             after_verified=[_a_step_after(), _a_step_after()])])),
        ("a step with no command", f"deploy[0].{AFTER_VERIFIED}[0].command",
         at("deploy", [_a_deploy_target(after_verified=[_a_step_after(command=_ABSENT)])])),
        ("a step's command on two lines", f"deploy[0].{AFTER_VERIFIED}[0].command",
         at("deploy", [_a_deploy_target(
             after_verified=[_a_step_after(command="git tag v1\ngit push")])])),
        ("a step naming no performer", f"deploy[0].{AFTER_VERIFIED}[0].performed_by",
         at("deploy", [_a_deploy_target(
             after_verified=[_a_step_after(performed_by=_ABSENT)])])),
        ("a step's performer outside the vocabulary",
         f"deploy[0].{AFTER_VERIFIED}[0].performed_by",
         at("deploy", [_a_deploy_target(
             after_verified=[_a_step_after(performed_by="anybody")])])),
        ("a step placing the batch's purpose", f"deploy[0].{AFTER_VERIFIED}[0].command",
         at("deploy", [_a_deploy_target(
             after_verified=[_a_step_after(command="tag {deploy:purpose}")])])),
        ("a step placing a target name a shell reads as more",
         f"deploy[0].{AFTER_VERIFIED}[0].command",
         at("deploy", [_a_deploy_target(name="a target",
                                        after_verified=[_a_step_after()])])),
        ("a step placing a choice the target does not declare",
         f"deploy[0].{AFTER_VERIFIED}[0].command",
         at("deploy", [_a_deploy_target(
             after_verified=[_a_step_after(command="tag {choose:scope}")])])),
        ("a dispatch's choice value a shell reads as more, where a step places it",
         "deploy[0].choices[0].values[1]",
         at("deploy", [_a_deploy_target(
             invoke="dispatch", command=_ABSENT, ref="a-ref",
             workflow=_a_workflow_the_example_states(),
             choices=[_a_choice(values=["some", "all of it"])],
             after_verified=[_a_step_after(command="tag {choose:scope}")])])),
        # ⛔ § 33's `figures`, every arm, each on a target that loads without it.
        ("figures written as something that is not a list", f"deploy[0].{FIGURES}",
         at("deploy", [_an_advancing_target(figures="cases")])),
        ("figures stated as an empty list", f"deploy[0].{FIGURES}",
         at("deploy", [_an_advancing_target(figures=[])])),
        ("a check's figures that are not a mapping", f"deploy[0].{FIGURES}[0]",
         at("deploy", [_an_advancing_target(figures=["cases"])])),
        ("a check's figures carrying a key § 33 does not declare",
         f"deploy[0].{FIGURES}[0].from",
         at("deploy", [_an_advancing_target(figures=[_a_figures_block(**{"from": "x"})])])),
        ("a check's figures naming no check", f"deploy[0].{FIGURES}[0].check",
         at("deploy", [_an_advancing_target(figures=[_a_figures_block(check=_ABSENT)])])),
        ("a check's figures with no command to read them", f"deploy[0].{FIGURES}[0].reads",
         at("deploy", [_an_advancing_target(figures=[_a_figures_block(reads="  ")])])),
        ("one check given two commands", f"deploy[0].{FIGURES}[1].check",
         at("deploy", [_an_advancing_target(
             figures=[_a_figures_block(), _a_figures_block()])])),
        ("a check's figures expecting no figure", f"deploy[0].{FIGURES}[0].names",
         at("deploy", [_an_advancing_target(figures=[_a_figures_block(names=[])])])),
        ("a figure named in more than one word", f"deploy[0].{FIGURES}[0].names[0]",
         at("deploy", [_an_advancing_target(
             figures=[_a_figures_block(names=["case count"])])])),
        ("one figure expected twice", f"deploy[0].{FIGURES}[0].names",
         at("deploy", [_an_advancing_target(
             figures=[_a_figures_block(names=["cases", "cases"])])])),
        ("a bound beside a target that advances nothing",
         f"deploy[0].{FIGURES}[0].{FIGURE_BOUNDS}",
         at("deploy", [_a_deploy_target(
             figures=[_a_figures_block(bounds=[{"figure": "cases", "min": 1}])])])),
        ("bounds stated as an empty list", f"deploy[0].{FIGURES}[0].{FIGURE_BOUNDS}",
         at("deploy", [_an_advancing_target(figures=[_a_figures_block(bounds=[])])])),
        ("a bound that is not a mapping", f"deploy[0].{FIGURES}[0].{FIGURE_BOUNDS}[0]",
         at("deploy", [_an_advancing_target(figures=[_a_figures_block(bounds=["cases"])])])),
        ("a bound carrying a key § 33 does not declare",
         f"deploy[0].{FIGURES}[0].{FIGURE_BOUNDS}[0].floor",
         at("deploy", [_an_advancing_target(figures=[_a_figures_block(
             bounds=[{"figure": "cases", "floor": 1}])])])),
        ("a bound on a figure `names` does not carry",
         f"deploy[0].{FIGURES}[0].{FIGURE_BOUNDS}[0].figure",
         at("deploy", [_an_advancing_target(figures=[_a_figures_block(
             bounds=[{"figure": "score", "min": 1}])])])),
        ("one figure bounded twice", f"deploy[0].{FIGURES}[0].{FIGURE_BOUNDS}[1].figure",
         at("deploy", [_an_advancing_target(figures=[_a_figures_block(
             bounds=[{"figure": "cases", "min": 1}, {"figure": "cases", "max": 9}])])])),
        ("a bound stating neither a min nor a max",
         f"deploy[0].{FIGURES}[0].{FIGURE_BOUNDS}[0]",
         at("deploy", [_an_advancing_target(figures=[_a_figures_block(
             bounds=[{"figure": "cases"}])])])),
        ("a bound written as a word", f"deploy[0].{FIGURES}[0].{FIGURE_BOUNDS}[0].min",
         at("deploy", [_an_advancing_target(figures=[_a_figures_block(
             bounds=[{"figure": "cases", "min": "ten"}])])])),
        ("a bound written as a boolean", f"deploy[0].{FIGURES}[0].{FIGURE_BOUNDS}[0].max",
         at("deploy", [_an_advancing_target(figures=[_a_figures_block(
             bounds=[{"figure": "cases", "max": True}])])])),
        ("a bound whose min is above its max", f"deploy[0].{FIGURES}[0].{FIGURE_BOUNDS}[0]",
         at("deploy", [_an_advancing_target(figures=[_a_figures_block(
             bounds=[{"figure": "cases", "min": 9, "max": 1}])])])),
        # § 35's block, one plant per arm, every one of them on a target this list
        # has already shown loads — so a refusal here is the block's and never the
        # target's. ⚠️ The block's own absence is **not** planted: § 35 makes an
        # omitted block a deploy exactly as § 33 leaves it, and the green side
        # below is where that is asserted.
        ("a live data step that is not a block", "deploy[0].live_data_step",
         at("deploy", [_a_deploy_target(live_data_step="a dump and a write")])),
        ("a key § 35 declares on no step", "deploy[0].live_data_step.store",
         at("deploy", [_a_deploy_target(
             live_data_step=_a_live_data_step(store="a connection this surface may not hold"))])),
        # ⛔ One plant per required key, which is § 35's list and not a sample of
        # it: a step missing any one of them is a step whose ordering nothing can
        # perform, and the key the refusal names is the only thing that tells an
        # adopter which.
        ("a step with no backup", "deploy[0].live_data_step.backup",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(backup=_ABSENT))])),
        ("a step with nothing to apply", "deploy[0].live_data_step.apply",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(apply=_ABSENT))])),
        ("a step saying nothing about who performs the write",
         "deploy[0].live_data_step.apply_by",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(apply_by=_ABSENT))])),
        ("a step saying nothing about which side of the invocation it falls on",
         "deploy[0].live_data_step.order",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(order=_ABSENT))])),
        ("a step saying nothing about what the store already holds",
         "deploy[0].live_data_step.record",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(record=_ABSENT))])),
        ("a backup that is not a block", "deploy[0].live_data_step.backup",
         at("deploy", [_a_deploy_target(
             live_data_step=_a_live_data_step(backup="a-dump"))])),
        ("a key § 35 declares on no backup", "deploy[0].live_data_step.backup.retain",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             backup={"run": "a-dump", "verify": "a-read-back", "retain": "a week"}))])),
        # ⛔ Both halves of the backup, which is the pair § 35 makes two keys for:
        # a dump that failed still leaves a file, so the dump alone says nothing.
        ("a backup with no dump to take", "deploy[0].live_data_step.backup.run",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             backup={"verify": "a-read-back"}))])),
        ("a backup nothing reads back", "deploy[0].live_data_step.backup.verify",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             backup={"run": "a-dump"}))])),
        ("a dump command written blank", "deploy[0].live_data_step.backup.run",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             backup={"run": "   ", "verify": "a-read-back"}))])),
        ("a verification written blank", "deploy[0].live_data_step.backup.verify",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             backup={"run": "a-dump", "verify": "   "}))])),
        ("an apply written blank", "deploy[0].live_data_step.apply",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(apply="   "))])),
        ("a rehearsal written blank", "deploy[0].live_data_step.rehearse",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(rehearse="   "))])),
        # ⛔ The preview's own shape: a mapping, its keys, a `run` and an `at` that
        # each name something (§ 35).
        ("a preview stated as a bare command", "deploy[0].live_data_step.preview",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             preview="a-listing-of-writes"))])),
        ("a key § 35 declares on no preview", "deploy[0].live_data_step.preview.format",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             preview={"run": "a-listing-of-writes", "format": "json"}))])),
        ("a preview with no command to run", "deploy[0].live_data_step.preview.run",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             preview={"at": "pending.txt"}))])),
        ("a preview command written blank", "deploy[0].live_data_step.preview.run",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             preview={"run": "   "}))])),
        ("a preview path written blank", "deploy[0].live_data_step.preview.at",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             preview={"run": "a-listing-of-writes", "at": "  "}))])),
        ("nothing pending stated both ways",
         "deploy[0].live_data_step.preview.nothing_pending_run",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             preview={"run": "a-listing-of-writes", "nothing_pending_exit": 3,
                      "nothing_pending_run": "a-pending-check"}))])),
        ("nothing pending stated as the exit status of a listing",
         "deploy[0].live_data_step.preview.nothing_pending_exit",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             preview={"run": "a-listing-of-writes", "nothing_pending_exit": 0}))])),
        ("nothing pending stated as the status of a program that failed",
         "deploy[0].live_data_step.preview.nothing_pending_exit",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             preview={"run": "a-listing-of-writes", "nothing_pending_exit": 1}))])),
        ("nothing pending stated as the status of a command not found",
         "deploy[0].live_data_step.preview.nothing_pending_exit",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             preview={"run": "a-listing-of-writes", "nothing_pending_exit": 127}))])),
        ("nothing pending stated as a word rather than a status",
         "deploy[0].live_data_step.preview.nothing_pending_exit",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             preview={"run": "a-listing-of-writes", "nothing_pending_exit": "none pending"}))])),
        ("a nothing-pending command written blank",
         "deploy[0].live_data_step.preview.nothing_pending_run",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             preview={"run": "a-listing-of-writes", "nothing_pending_run": "  "}))])),
        ("a record command written blank", "deploy[0].live_data_step.record",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(record="   "))])),
        ("who performs the write, outside its alternation",
         "deploy[0].live_data_step.apply_by",
         at("deploy", [_a_deploy_target(
             live_data_step=_a_live_data_step(apply_by="whoever-is-around"))])),
        ("an order outside its alternation", "deploy[0].live_data_step.order",
         at("deploy", [_a_deploy_target(
             live_data_step=_a_live_data_step(order="whenever"))])),
        # ⛔ A side chosen for one run, each way it can name less than a side.
        ("an order placing a choice the target does not declare",
         "deploy[0].live_data_step.order",
         at("deploy", [_a_deploy_target(
             live_data_step=_a_live_data_step(order="{choose:side}"))])),
        ("an order placing a choice whose values are not sides",
         "deploy[0].live_data_step.order",
         at("deploy", [_a_deploy_target(
             choices=[_a_choice()],
             live_data_step=_a_live_data_step(order="{choose:scope}"))])),
        ("an order placing a choice a run may give several values",
         "deploy[0].live_data_step.order",
         at("deploy", [_a_deploy_target(
             choices=[_a_side_choice(default=[_the_sides()[0]], joined_by=",")],
             live_data_step=_a_live_data_step(order="{choose:side}"))])),
        ("an order stating both a fixed side and a choice",
         "deploy[0].live_data_step.order",
         at("deploy", [_a_deploy_target(
             choices=[_a_side_choice()],
             live_data_step=_a_live_data_step(
                 order=_the_sides()[0] + "{choose:side}"))])),
        ("a phase's side stating both a fixed side and a choice",
         "deploy[0].live_data_step.sides.apply",
         at("deploy", [_a_deploy_target(
             choices=[_a_side_choice()],
             live_data_step=_a_live_data_step(
                 sides={"apply": "{choose:side} " + _the_sides()[1]}))])),
        # ⛔ Held under every value the choice allows, not the default alone: the
        # default here places the write after its dump, the other value ahead.
        ("a chosen order putting the write before a dump fixed after it",
         "deploy[0].live_data_step.sides.apply",
         at("deploy", [_a_deploy_target(
             choices=[_a_side_choice(default=_the_sides()[1])],
             live_data_step=_a_live_data_step(
                 order=_the_sides()[1], sides={"apply": "{choose:side}"}))])),
        ("a choice placed in a step's own command rather than its side",
         "deploy[0].live_data_step.apply",
         at("deploy", [_a_deploy_target(
             choices=[_a_side_choice()],
             live_data_step=_a_live_data_step(
                 order="{choose:side}", apply="a-write --{choose:side}"))])),
        # ⛔ The three shapes an answer is fed by, each planted alone, and the
        # false-refusal bound beside them in the green side below. ⚠️ The pipe is
        # planted on both of the commands this rule reaches, since a rule written
        # for one of them would leave the dry variant able to clear its own prompt
        # — and a cleared rehearsal is a rehearsal whose reading was never owed.
        ("an apply that pipes itself an answer", "deploy[0].live_data_step.apply",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             apply="echo y | a-write"))])),
        ("an apply that answers itself with a here-string",
         "deploy[0].live_data_step.apply",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             apply="a-write <<< y"))])),
        ("a rehearsal that pipes itself an answer", "deploy[0].live_data_step.rehearse",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             rehearse="yes | a-dry-run"))])),
        ("an answer fed by a printing command behind an assignment",
         "deploy[0].live_data_step.apply",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             apply="STORE=a-url printf 'y\\n' | a-write"))])),
        # ⛔ Several steps, and the side each phase falls on. Every placement plant
        # is one a deploy could not perform -- a write or a rehearsal ahead of the
        # evidence it follows -- and each is refused at the load with the phase
        # named, which is the whole of § 35's rule for it.
        ("a write placed before the backup it follows", "deploy[0].live_data_step.sides.apply",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             order=_the_sides()[1], sides={"apply": _the_sides()[0]}))])),
        ("a write placed before the rehearsal it follows",
         "deploy[0].live_data_step.sides.apply",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             rehearse="a-dry-run",
             sides={"rehearse": _the_sides()[1], "apply": _the_sides()[0]}))])),
        ("a rehearsal placed before the backup it follows",
         "deploy[0].live_data_step.sides.rehearse",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             rehearse="a-dry-run",
             sides={"backup": _the_sides()[1], "rehearse": _the_sides()[0],
                    "apply": _the_sides()[1]}))])),
        ("an absent backup stated beside its dump",
         "deploy[0].live_data_step.backup.absent_reason",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             backup={"run": "a-dump", "absent_reason": "no store worth keeping"}))])),
        ("an absent backup stated beside its reading-back",
         "deploy[0].live_data_step.backup.absent_reason",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             backup={"verify": "a-read-back", "absent_reason": "no store worth keeping"}))])),
        ("an absent backup whose reason is blank",
         "deploy[0].live_data_step.backup.absent_reason",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             backup={"absent_reason": "   "}))])),
        ("an absent backup whose reason is not a sentence",
         "deploy[0].live_data_step.backup.absent_reason",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             backup={"absent_reason": True}))])),
        ("a backup stated as an empty block",
         "deploy[0].live_data_step.backup.run",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             backup={}))])),
        ("a side for a backup the step says it does not take",
         "deploy[0].live_data_step.sides.backup",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             backup={"absent_reason": "no store worth keeping"},
             sides={"backup": _the_sides()[0]}))])),
        ("a side for a rehearsal the step does not state",
         "deploy[0].live_data_step.sides.rehearse",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             sides={"rehearse": _the_sides()[0]}))])),
        ("a side for a preview the step does not state",
         "deploy[0].live_data_step.sides.preview",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             sides={"preview": _the_sides()[0]}))])),
        ("a preview placed before the backup it follows",
         "deploy[0].live_data_step.sides.preview",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             preview={"run": "a-listing-of-writes"}, order=_the_sides()[1],
             sides={"preview": _the_sides()[0]}))])),
        ("a write placed before the preview it follows",
         "deploy[0].live_data_step.sides.apply",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             preview={"run": "a-listing-of-writes"},
             sides={"preview": _the_sides()[1], "apply": _the_sides()[0]}))])),
        ("a side for a phase § 35 does not declare",
         "deploy[0].live_data_step.sides.record",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             sides={"record": _the_sides()[0]}))])),
        ("a side outside its alternation", "deploy[0].live_data_step.sides.apply",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             sides={"apply": "whenever"}))])),
        ("sides that are not a mapping", "deploy[0].live_data_step.sides",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             sides=_the_sides()[1]))])),
        ("a name on a target's only step", "deploy[0].live_data_step.name",
         at("deploy", [_a_deploy_target(live_data_step=_a_live_data_step(
             name="the-only-one"))])),
        ("an empty list of steps", "deploy[0].live_data_step",
         at("deploy", [_a_deploy_target(live_data_step=[])])),
        ("a step of a list that is not a block", "deploy[0].live_data_step[1]",
         at("deploy", [_a_deploy_target(live_data_step=[
             _a_listed_step("first"), "a write"])])),
        ("a step of a list carrying no name", "deploy[0].live_data_step[1].name",
         at("deploy", [_a_deploy_target(live_data_step=[
             _a_listed_step("first"), _a_live_data_step()])])),
        ("two steps of one target sharing a name", "deploy[0].live_data_step[1].name",
         at("deploy", [_a_deploy_target(live_data_step=[
             _a_listed_step("twice"), _a_listed_step("twice")])])),
        # ⚠️ And a listed step is held to every rule a single one is: the plant is
        # one step down the list, so a reader that validated only the first would
        # pass it.
        ("a later step of a list placing its write before its backup",
         "deploy[0].live_data_step[1].sides.apply",
         at("deploy", [_a_deploy_target(live_data_step=[
             _a_listed_step("first"),
             _a_listed_step("second", order=_the_sides()[1],
                            sides={"apply": _the_sides()[0]})])])),
        ("a later step of a list with nothing to apply",
         "deploy[0].live_data_step[1].apply",
         at("deploy", [_a_deploy_target(live_data_step=[
             _a_listed_step("first"), _a_listed_step("second", apply=_ABSENT)])])),
        # § 34's shape, one plant per arm. ⛔ Every one of them replaces the whole
        # facet rather than editing the base example's, which is this list's rule
        # for `_a_deploy_target` read one facet over: a plant that broke one key
        # of a shipped file would stop asserting the moment that file's list grew
        # a second entry, and the half of it that is a *plant* would be invisible.
        #
        # ⛔ The first is the arm the carrier's own alternation cannot reach: a
        # project that states it cuts no release and then states the list anyway.
        # The marker makes the list required under `list` and says nothing about
        # the other direction, which would leave a release configured and nothing
        # performing it.
        ("a file list stated beside a carrier that reads none", "release.files",
         at("release", {"carrier": "none", "absent_reason": "nothing is versioned",
                        "files": [_a_release_file()]})),
        ("a file list that is not a list", "release.files",
         at("release", _a_release_of(files="a-build-file"))),
        # ⚠️ The empty list is its own arm and not a spelling of the one above:
        # § 34 makes `carrier: none` the way a project says no file carries a
        # version, so `[]` is a project that cuts releases and has not found its
        # files -- which must not read as the stated absence.
        ("a file list carrying no file", "release.files",
         at("release", _a_release_of(files=[]))),
        ("a file entry that is not a block", "release.files[0]",
         at("release", _a_release_of(files=["a-build-file"]))),
        ("a key § 34 declares on no file", "release.files[0].encoding",
         at("release", _a_release_of(
             files=[_a_release_file(encoding="a fact about the file nothing reads")]))),
        ("a file with no path", "release.files[0].path",
         at("release", _a_release_of(files=[_a_release_file(path=_ABSENT)]))),
        ("a path written blank", "release.files[0].path",
         at("release", _a_release_of(files=[_a_release_file(path="   ")]))),
        # ⛔ Two entries over one file, which is the arm about the list rather
        # than about an entry: the second edit reads the first one's output
        # instead of the file the project described.
        ("one path edited twice", "release.files[1].path",
         at("release", _a_release_of(
             files=[_a_release_file(), _a_release_file()]))),
        ("a file with no kind of edit", "release.files[0].kind",
         at("release", _a_release_of(files=[_a_release_file(kind=_ABSENT)]))),
        ("a kind outside its alternation", "release.files[0].kind",
         at("release", _a_release_of(files=[_a_release_file(kind="rewrite")]))),
        # ⛔ Both directions of every per-kind key, which is § 33's rule for the
        # same shape: one the kind needs and the entry leaves out, one the entry
        # states and the kind never reads. ⚠️ The second is the one a reader is
        # tempted to tolerate, and tolerating it leaves a `pattern` beside a
        # changelog -- a fact written exactly where somebody expects it read.
        ("a regex file with no pattern", "release.files[0].pattern",
         at("release", _a_release_of(files=[_a_release_file(pattern=_ABSENT)]))),
        ("a regex file with no replacement", "release.files[0].replace",
         at("release", _a_release_of(files=[_a_release_file(replace=_ABSENT)]))),
        ("a pattern stated beside a changelog", "release.files[0].pattern",
         at("release", _a_release_of(files=[_a_release_file(
             kind="changelog", replace=_ABSENT)]))),
        ("a replacement stated beside a changelog", "release.files[0].replace",
         at("release", _a_release_of(files=[_a_release_file(
             kind="changelog", pattern=_ABSENT)]))),
        ("a pattern written blank", "release.files[0].pattern",
         at("release", _a_release_of(files=[_a_release_file(pattern="   ")]))),
        ("a replacement written blank", "release.files[0].replace",
         at("release", _a_release_of(files=[_a_release_file(replace="   ")]))),
        # ⛔ Compiled at the load, so an expression no engine can parse is refused
        # where it is written rather than at the first file of a release that has
        # already spent a version.
        ("a pattern no engine can compile", "release.files[0].pattern",
         at("release", _a_release_of(files=[_a_release_file(pattern="v(")]))),
        # ⛔ And the capture, which is the only thing the role learns about a
        # project's scheme. ⚠️ Planted on a pattern that **matches** the version
        # without capturing it: a pattern matching nothing at all is a stop the
        # carrier takes against the file, which says nothing about this arm.
        ("a pattern matching the version without capturing it",
         "release.files[0].pattern",
         at("release", _a_release_of(files=[_a_release_file(pattern=r"v\d+")]))),
        # ⛔ The pair § 34 refuses at the load: a project asking for the changelog
        # to be written and declaring that it may not be.
        ("a changelog entry beside a changelog CI owns", "release.files[0].kind",
         at("release", _a_release_of(
             changelog_ci_owned=True,
             files=[_a_release_file(kind="changelog", pattern=_ABSENT,
                                    replace=_ABSENT)]))),
        # ⛔ Read for neither truth nor presence, which is § 1's rule for
        # `code_root_runs_nothing` arriving at the three booleans this facet has.
        # ⚠️ Each is planted as a word a truthy read would accept, that being the
        # reading which fails silently.
        ("a file's optionality written as a word rather than a boolean",
         "release.files[0].optional",
         at("release", _a_release_of(files=[_a_release_file(optional="yes")]))),
        ("publishing written as a word rather than a boolean",
         "release.publishes_packages",
         at("release", _a_release_of(publishes_packages="yes"))),
        ("the changelog's ownership written as a word rather than a boolean",
         "release.changelog_ci_owned",
         at("release", _a_release_of(changelog_ci_owned="yes"))),
        # § 34's `development`, the one key under `release` a project may leave
        # unstated. ⛔ Every arm is a block somebody **did** state: a post-cut
        # step turned on and read by nothing is the failure, while the block left
        # out is admitted on the green side.
        ("a development step stated beside a carrier that reads none",
         "release.development",
         at("release", {"carrier": "none", "absent_reason": "nothing is versioned",
                        "development": {"suffix": "-dev", "next": "minor"}})),
        ("a development step that is not a block", "release.development",
         at("release", _a_release_of(development="-dev"))),
        ("a key § 34 declares on no development step",
         "release.development.prefix",
         at("release", _a_release_of(
             development={"suffix": "-dev", "next": "minor", "prefix": "v"}))),
        ("a development step with no suffix", "release.development.suffix",
         at("release", _a_release_of(development={"next": "minor"}))),
        ("a development step not saying where the next version comes from",
         "release.development.next",
         at("release", _a_release_of(development={"suffix": "-dev"}))),
        # ⚠️ The blank suffix is its own arm: a development version carrying no
        # suffix reads as the release it follows, which is the defect the step
        # exists to remove.
        ("a development suffix written blank", "release.development.suffix",
         at("release", _a_release_of(development={"suffix": "  ", "next": "minor"}))),
        ("an announcement beside a carrier that reads none", "release.announce",
         at("release", {"carrier": "none", "absent_reason": "nothing is versioned",
                        "announce": _an_announcement()})),
        *((f"an announcement {said}", f"release.announce{key}",
           at("release", _a_release_of(announce=stated))) for said, key, stated in (
            ("that is not a block", "", "yes"),
            ("with no part", "", _an_announcement(readme=_ABSENT, images=_ABSENT, page=_ABSENT)),
            ("whose one part is turned off", "",
             _an_announcement(readme=_ABSENT, images=_ABSENT, page=False)),
            ("with a key § 34 does not declare", ".video", _an_announcement(video="a-file")),
            ("with an image key § 34 does not declare", ".images.format",
             _an_announcement(images={"command": "a", "dir": "b", "format": "png"})),
            ("with no tag", ".tag", _an_announcement(tag=_ABSENT)),
            ("whose tag carries no version", ".tag", _an_announcement(tag="latest")),
            ("whose tag carries it twice", ".tag", _an_announcement(tag="{version}-{version}")),
            ("whose tag carries a blank", ".tag", _an_announcement(tag="v {version}")),
            ("whose page is a word", ".page", _an_announcement(page="yes")),
            ("whose images are not a block", ".images", _an_announcement(images="a-command")),
            ("whose images are shown nowhere", ".images",
             _an_announcement(readme=_ABSENT, page=_ABSENT)),
            ("whose images have no command", ".images.command",
             _an_announcement(images={"dir": "b"})),
            ("whose images have no directory", ".images.dir",
             _an_announcement(images={"command": "a"})),
            ("whose images leave the tree", ".images.dir",
             _an_announcement(images={"command": "a", "dir": "../b"})),
            ("whose readme is an absolute path", ".readme", _an_announcement(readme="/a-readme")),
            ("with no changelog to read", ".changelog", _an_announcement(changelog=_ABSENT)),
        )),
        ("an announcement naming a changelog beside the one in its files",
         "release.announce.changelog",
         at("release", _a_release_of(announce=_an_announcement(), files=[_a_release_file(
             kind="changelog", pattern=_ABSENT, replace=_ABSENT)]))),
        ("a next-version rule outside its alternation", "release.development.next",
         at("release", _a_release_of(development={"suffix": "-dev", "next": "auto"}))),
        # § 37, and the arms no marker reaches. ⛔ Every one of them fails in the
        # same direction if it is not held: a root that is dropped, read twice or
        # resolved against the wrong directory changes what somebody is billed,
        # and nothing downstream of this reader can see which of those happened.
        #
        # ⚠️ The complement first, which is § 34's own arm one facet over: a key
        # stated beside a carrier that reads none is a period somebody
        # configured and nothing assembles.
        ("a root list stated beside a carrier that reads none", "billing.projects",
         at("billing", {"carrier": "none", "absent_reason": "nobody is billed",
                        "projects": ["/a-project"]})),
        ("a rate stated beside a carrier that reads none", "billing.rates",
         at("billing", {"carrier": "none", "absent_reason": "nobody is billed",
                        "rates": {"a-client": 1}})),
        ("a root list that is not a list", "billing.projects",
         at("billing", _a_billing_of(projects="/a-project"))),

        # § 57. Each arm no marker reaches, and the one the marker does.
        ("a composing effort outside the alternation", LEVELS_COMPOSING_EFFORT,
         at(LEVELS_KEY, {"composing": {"effort": "highest"}})),
        ("a composing model that is empty", LEVELS_COMPOSING_MODEL,
         at(LEVELS_KEY, {"composing": {"model": ""}})),
        ("a stated level that is not a list", LEVELS_STATED,
         at(LEVELS_KEY, {"stated": {"role": "file", "effort": "high"}})),
        ("a stated level naming neither a role nor an agent", f"{LEVELS_STATED}[0]",
         at(LEVELS_KEY, {"stated": [{"effort": "high"}]})),
        ("a stated level naming a role and an agent", f"{LEVELS_STATED}[0]",
         at(LEVELS_KEY, {"stated": [{"role": "file", "agent": "critic", "effort": "high"}]})),
        ("a stated level for an agent the toolkit does not ship", f"{LEVELS_STATED}[0].agent",
         at(LEVELS_KEY, {"stated": [{"agent": "an-agent-nobody-ships", "effort": "high"}]})),
        ("a stated level stating neither half", f"{LEVELS_STATED}[0]",
         at(LEVELS_KEY, {"stated": [{"role": "file"}]})),
        ("a stated effort outside the alternation", f"{LEVELS_STATED}[0].effort",
         at(LEVELS_KEY, {"stated": [{"role": "file", "effort": "highest"}]})),
        ("a stated model that is empty", f"{LEVELS_STATED}[0].model",
         at(LEVELS_KEY, {"stated": [{"role": "file", "model": " "}]})),
        ("a composing effort written with no value", LEVELS_COMPOSING_EFFORT,
         at(LEVELS_KEY, {"composing": {"effort": None}})),
        ("a composing model written with no value", LEVELS_COMPOSING_MODEL,
         at(LEVELS_KEY, {"composing": {"model": None}})),
        ("a stated level for a role by its skill's name and not its key",
         f"{LEVELS_STATED}[0].role",
         at(LEVELS_KEY, {"stated": [{"role": "file-work-item", "effort": "low"}]})),
        ("a role stated at two levels", f"{LEVELS_STATED}[1]",
         at(LEVELS_KEY, {"stated": [{"role": "file", "effort": "high"},
                                    {"role": "file", "effort": "low"}]})),
        ("a radius mode outside the alternation", RADIUS_MODE,
         at(RADIUS_KEY, _a_radius_of(mode="auto"))),
        ("a radius read with no guarded list", RADIUS_GUARDED,
         at(RADIUS_KEY, _a_radius_of(guarded=_ABSENT))),
        ("a radius read with no list of what cannot be taken back", RADIUS_IRREVERSIBLE,
         at(RADIUS_KEY, _a_radius_of(irreversible=_ABSENT))),
        ("a guarded glob that is not text", RADIUS_GUARDED,
         at(RADIUS_KEY, _a_radius_of(guarded=[7]))),
        ("a guarded glob written alone", RADIUS_GUARDED,
         at(RADIUS_KEY, _a_radius_of(guarded="src/**"))),
        ("an uncounted glob written blank", RADIUS_UNCOUNTED,
         at(RADIUS_KEY, _a_radius_of(uncounted=[" "]))),
        ("a threshold that is no whole number", RADIUS_LARGE,
         at(RADIUS_KEY, _a_radius_of(dependents={"small": 1, "large": "many"}))),
        ("a threshold written as a boolean", RADIUS_SMALL,
         at(RADIUS_KEY, _a_radius_of(dependents={"small": True, "large": 9}))),
        ("a small threshold at the large one", RADIUS_SMALL,
         at(RADIUS_KEY, _a_radius_of(dependents={"small": 9, "large": 9}))),
        ("a radius mode stated and declined", declined_by(RADIUS_MODE),
         at(RADIUS_KEY, _a_radius_of(absent_reason="nobody asked for it"))),
        ("a radius declined with a blank reason", declined_by(RADIUS_MODE),
         at(RADIUS_KEY, {"absent_reason": " "})),
        ("a fixed level that is no boolean", f"{LEVELS_STATED}[0].{LEVEL_FIXED}",
         at(LEVELS_KEY, {"stated": [{"agent": "critic", "effort": "high", "fixed": "yes"}]})),
        ("a fixed level on an agent no radius moves", f"{LEVELS_STATED}[0].{LEVEL_FIXED}",
         at(LEVELS_KEY, {"stated": [{"agent": "researcher", "effort": "high", "fixed": True}]})),
        ("a part implement does not have", f"{LEVELS_STATED}[0].{LEVEL_PART}",
         at(LEVELS_KEY, {"stated": [{"role": "implement", "part": "design",
                                     "model": "sonnet"}]})),
        ("a part stated on a role other than implement", f"{LEVELS_STATED}[0].{LEVEL_PART}",
         at(LEVELS_KEY, {"stated": [{"role": "review", "part": "edits", "model": "sonnet"}]})),
        ("a part stated on an agent", f"{LEVELS_STATED}[0].{LEVEL_PART}",
         at(LEVELS_KEY, {"stated": [{"agent": "critic", "part": "edits", "model": "sonnet"}]})),
        ("implement's edits stated twice", f"{LEVELS_STATED}[2]",
         at(LEVELS_KEY, {"stated": [{"role": "implement", "part": "edits", "model": "sonnet"},
                                    {"role": "implement", "effort": "high"},
                                    {"role": "implement", "part": "edits",
                                     "effort": "low"}]})),
        # ⚠️ The empty list is its own arm and not a spelling of the one above,
        # which is § 34's reason for the same pair: `carrier: none` is how § 37
        # says nobody is billed, so `[]` is a project that bills somebody from no
        # project at all and must not read as the stated absence.
        ("a root list naming no project", "billing.projects",
         at("billing", _a_billing_of(projects=[]))),
        ("a root that is not a path", "billing.projects[0]",
         at("billing", _a_billing_of(projects=[{"root": "/a-project"}]))),
        ("a root written blank", "billing.projects[0]",
         at("billing", _a_billing_of(projects=["   "]))),
        # ⛔ The arm § 37 states in prose because no marker can: a relative root
        # resolves against whatever directory the role stands in, and under § 10
        # that is a different tree per item -- so one configuration would
        # assemble a period from a different set of projects per call.
        ("a root written relatively", "billing.projects[0]",
         at("billing", _a_billing_of(projects=["../a-sibling-project"]))),
        ("a root the list already names", "billing.projects[1]",
         at("billing", _a_billing_of(projects=["/a-project", "/a-project"]))),
        # ⛔ One plant per spelling, because the first form of the arm compared
        # the strings and all four of these were measured **accepted** -- the
        # same project read twice and billed twice. ⚠️ A single plant would
        # assert the comparison is normalised at all and not that it reaches the
        # shapes a person actually writes.
        ("a root the list already names, under a trailing separator",
         "billing.projects[1]",
         at("billing", _a_billing_of(projects=["/a-project", "/a-project/"]))),
        ("a root the list already names, under a doubled separator",
         "billing.projects[1]",
         at("billing", _a_billing_of(projects=["/a-project", "/a-project//"]))),
        ("a root the list already names, under a dot segment",
         "billing.projects[1]",
         at("billing", _a_billing_of(projects=["/a-project", "/a-project/."]))),
        ("a root the list already names, under a parent segment resolving back",
         "billing.projects[1]",
         at("billing",
            _a_billing_of(projects=["/a-project", "/a-project/sub/.."]))),
        # ⚠️ POSIX reserves exactly two leading separators and `normpath` is
        # required to preserve them, so this spelling survived the fix the four
        # above were written for and was measured **accepted**. Three or more
        # were already collapsed, which is why this is one plant and not two.
        ("a root the list already names, under a leading double separator",
         "billing.projects[1]",
         at("billing", _a_billing_of(projects=["/a-project", "//a-project"]))),
        ("a rate that is not a mapping of client to rate", "billing.rates",
         at("billing", _a_billing_of(rates="an-hourly-rate"))),
        ("a rate mapping naming no client", "billing.rates",
         at("billing", _a_billing_of(rates={}))),
        # ⛔ Both halves of an entry, each its own arm. ⚠️ Every one of these was
        # measured **accepted** while the sibling root list refused a non-string,
        # a blank, a relative path and a duplicate -- so the key whose permissive
        # reading is money was the loose one.
        ("a rate mapping naming a client that is not a word", "billing.rates",
         at("billing", _a_billing_of(rates={"   ": 100}))),
        ("a rate written null for one client", "billing.rates",
         at("billing", _a_billing_of(rates={"a-client": None}))),
        ("a rate written blank for one client", "billing.rates",
         at("billing", _a_billing_of(rates={"a-client": "  "}))),
        ("a rate written as a container for one client", "billing.rates",
         at("billing", _a_billing_of(rates={"a-client": [1]}))),
        ("a rate written as a mapping for one client", "billing.rates",
         at("billing", _a_billing_of(rates={"a-client": {"per-hour": 1}}))),
        # § 37's terms, each arm its own: a client's terms carry a rate, and the two values
        # beside it are read by a carrier that multiplies and renders with them.
        ("a client's terms carrying no rate", "billing.rates",
         at("billing", _a_billing_of(rates={"a-client": {"conversion": 0.8}}))),
        ("a client's terms whose rate is itself refused", "billing.rates",
         at("billing", _a_billing_of(rates={"a-client": {"rate": 0}}))),
        ("a client's conversion written at zero", "billing.rates",
         at("billing", _a_billing_of(rates={"a-client": {"rate": 50, "conversion": 0}}))),
        ("a client's conversion written as a word", "billing.rates",
         at("billing", _a_billing_of(rates={"a-client": {"rate": 50,
                                                         "conversion": "four-fifths"}}))),
        ("a client's conversion that is not finite", "billing.rates",
         at("billing", _a_billing_of(rates={"a-client": {"rate": 50,
                                                         "conversion": float("inf")}}))),
        ("a client's conversion that is not a number at all", "billing.rates",
         at("billing", _a_billing_of(rates={"a-client": {"rate": 50,
                                                         "conversion": float("nan")}}))),
        ("a rate that is not finite", "billing.rates",
         at("billing", _a_billing_of(rates={"a-client": float("inf")}))),
        ("a client's conversion written as a flag", "billing.rates",
         at("billing", _a_billing_of(rates={"a-client": {"rate": 50, "conversion": True}}))),
        ("a client's line format placing a field no line carries", "billing.rates",
         at("billing", _a_billing_of(rates={"a-client": {"rate": 50,
                                                         "line_format": "{n}\t{price}"}}))),
        ("a client's line format with a stray brace", "billing.rates",
         at("billing", _a_billing_of(rates={"a-client": {"rate": 50,
                                                         "line_format": "{n\t{hours}"}}))),
        ("a client's line format written blank", "billing.rates",
         at("billing", _a_billing_of(rates={"a-client": {"rate": 50, "line_format": " "}}))),
        ("a rate written at zero", "billing.rates",
         at("billing", _a_billing_of(rates={"a-client": 0}))),
        ("a rate written below zero", "billing.rates",
         at("billing", _a_billing_of(rates={"a-client": -50}))),
        # ⚠️ A boolean is its own arm because `bool` is an `int` here, so a
        # `true` would otherwise reach the sign test and pass it.
        ("a rate written as a flag", "billing.rates",
         at("billing", _a_billing_of(rates={"a-client": True}))),
        # § 38, and the arms no marker reaches. ⛔ Every one fails in the same
        # direction if it is not held: a row nobody can read is a document held
        # to nothing while the run holding it stays green, and the governed-set
        # rule one level down would then report that document as undeclared.
        #
        # ⚠️ The complement first, which is § 34's and § 37's own arm one facet
        # over: a key stated beside a carrier that reads none is a set of
        # documents somebody governed and nothing holds.
        ("a graph stated beside a carrier that reads none", "documents.graph",
         at("documents", {"carrier": "none", "absent_reason": "nothing is governed",
                          "graph": [_a_document_row()]})),
        ("a glob list stated beside a carrier that reads none", "documents.files",
         at("documents", {"carrier": "none", "absent_reason": "nothing is governed",
                          "files": ["*.md"]})),
        ("a glob list that is not a list", "documents.files",
         at("documents", _a_documents_of(files="*.md"))),
        # ⚠️ The empty list is its own arm and not a spelling of the one above,
        # which is § 34's reason for the same pair: `carrier: none` is how § 38
        # says nothing is governed, so `[]` is a project that governs documents
        # and matched none of them -- a check that never fires while reading as
        # one that does.
        ("a glob list matching nothing by construction", "documents.files",
         at("documents", _a_documents_of(files=[]))),
        ("a glob that is not a path", "documents.files[0]",
         at("documents", _a_documents_of(files=[{"glob": "*.md"}]))),
        ("a glob written blank", "documents.files[0]",
         at("documents", _a_documents_of(files=["   "]))),
        # ⛔ Absolute paths are their own arm in both lists: one names a place on
        # one machine, so the same configuration governs a different set per
        # checkout -- § 37's relative-root arm inverted, and failing the same way.
        ("a glob written absolutely", "documents.files[0]",
         at("documents", _a_documents_of(files=["/a-document.md"]))),
        ("an entry-point list carrying no document", "documents.entry_points",
         at("documents", _a_documents_of(entry_points=[]))),
        ("an entry point written absolutely", "documents.entry_points[0]",
         at("documents", _a_documents_of(entry_points=["/a-document.md"]))),
        ("a graph that is not a list", "documents.graph",
         at("documents", _a_documents_of(graph={"document": "a-document.md"}))),
        ("a graph row that is not a block", "documents.graph[0]",
         at("documents", _a_documents_of(graph=["a-document.md"]))),
        ("a key § 38 declares on no graph row", "documents.graph[0].audience",
         at("documents", _a_documents_of(
             graph=[_a_document_row(audience="a fact nothing reads")]))),
        ("a graph row naming no document", "documents.graph[0].document",
         at("documents", _a_documents_of(graph=[_a_document_row(document=_ABSENT)]))),
        ("a document written blank", "documents.graph[0].document",
         at("documents", _a_documents_of(graph=[_a_document_row(document="  ")]))),
        # ⚠️ Surrounding whitespace is its own arm: the value is a non-empty
        # string, so every other test passes it, and it then matches no file and
        # is reported as a document that is not there.
        ("a document carrying surrounding whitespace", "documents.graph[0].document",
         at("documents", _a_documents_of(
             graph=[_a_document_row(document=" a-document.md")]))),
        ("a document written absolutely", "documents.graph[0].document",
         at("documents", _a_documents_of(
             graph=[_a_document_row(document="/a-document.md")]))),
        # ⛔ Two rows over one document, which is the arm about the row set rather
        # than about a row: which row is enforced is then decided by their order.
        ("one document given two rows", "documents.graph[1].document",
         at("documents", _a_documents_of(
             graph=[_a_document_row(), _a_document_row()]))),
        # ⛔ An omitted edge list and an empty one are **two arms**, and the
        # omission is the one that reads like the other: `[]` is a document that
        # may name nothing at all, which is the check with teeth, so an omission
        # permitted here would turn that check off while reading as it.
        ("a graph row omitting the enforced edge", "documents.graph[0].may_name",
         at("documents", _a_documents_of(graph=[_a_document_row(may_name=_ABSENT)]))),
        # ⛔ `null` is admitted on the enforced edge and refused on the
        # derivation record, which a row with nothing to record leaves out.
        ("a derivation record written null", "documents.graph[0].derived_from",
         at("documents", _a_documents_of(graph=[_a_document_row(derived_from=None)]))),
        # § 38's spelling, both ways it can be unusable. ⚠️ The second is the one
        # that would otherwise match nothing in silence, which reads as every
        # edge to that document having been dropped.
        ("a spelling written blank", "documents.graph[0].named_as",
         at("documents", _a_documents_of(graph=[_a_document_row(named_as="   ")]))),
        ("a spelling that is not a usable expression", "documents.graph[0].named_as",
         at("documents", _a_documents_of(graph=[_a_document_row(named_as="a(role")]))),
        ("an enforced edge list that is not a list", "documents.graph[0].may_name",
         at("documents",
            _a_documents_of(graph=[_a_document_row(may_name="b-document.md")]))),
        ("an edge written blank", "documents.graph[0].may_name[0]",
         at("documents", _a_documents_of(graph=[_a_document_row(may_name=["  "])]))),
        # ⛔ A document as an edge to itself, in both lists: under `derived_from`
        # it is a one-node cycle the walk would otherwise have to find, and under
        # `may_name` it is a rule every document satisfies by carrying its own
        # name.
        ("a document named as its own enforced edge", "documents.graph[0].may_name[0]",
         at("documents", _a_documents_of(
             graph=[_a_document_row(may_name=["a-document.md"])]))),
        ("a document derived from itself", "documents.graph[0].derived_from[0]",
         at("documents", _a_documents_of(
             graph=[_a_document_row(derived_from=["a-document.md"])]))),
        ("one edge stated twice", "documents.graph[0].may_name[1]",
         at("documents", _a_documents_of(graph=[
             _a_document_row(may_name=["b-document.md", "b-document.md"]),
             _a_document_row(document="b-document.md")]))),
        # ⛔ An edge out of the governed set, in both lists: it reads as covered,
        # and the file it points at is one no check here reads.
        ("an enforced edge to a document that is not governed",
         "documents.graph[0].may_name[0]",
         at("documents", _a_documents_of(
             graph=[_a_document_row(may_name=["docs/b-document.md"])]))),
        ("a derivation from a document that is not governed",
         "documents.graph[0].derived_from[0]",
         at("documents", _a_documents_of(
             graph=[_a_document_row(derived_from=["docs/b-document.md"])]))),
        ("a derivation record that runs in a circle", "documents.graph",
         at("documents", _a_documents_of(graph=[
             _a_document_row(derived_from=["b-document.md"]),
             _a_document_row(document="b-document.md",
                             derived_from=["a-document.md"])]))),
        ("a forbidding list that is not a list", "documents.forbidden",
         at("documents", _a_documents_of(forbidden="ALegacyName"))),
        ("a forbidding entry that is not a block", "documents.forbidden[0]",
         at("documents", _a_documents_of(forbidden=["ALegacyName"]))),
        ("a key § 38 declares on no forbidding entry", "documents.forbidden[0].since",
         at("documents", _a_documents_of(
             forbidden=[_a_forbidden_name(since="a fact nothing reads")]))),
        ("a forbidden pattern with no pattern", "documents.forbidden[0].pattern",
         at("documents",
            _a_documents_of(forbidden=[_a_forbidden_name(pattern=_ABSENT)]))),
        # ⛔ Both of the prose keys, each its own arm. ⚠️ `stable_because` is the
        # one a reader is tempted to tolerate, and tolerating it leaves a
        # forbidding check nobody can tell a false refusal from: § 38 makes the
        # kind sound exactly where the forbidden thing is stable, and the entry
        # is where that is stated.
        ("a forbidden pattern with no reason", "documents.forbidden[0].reason",
         at("documents",
            _a_documents_of(forbidden=[_a_forbidden_name(reason=_ABSENT)]))),
        ("a forbidden pattern with nothing stabilising it",
         "documents.forbidden[0].stable_because",
         at("documents",
            _a_documents_of(forbidden=[_a_forbidden_name(stable_because=_ABSENT)]))),
        ("a forbidden pattern whose reason is blank", "documents.forbidden[0].reason",
         at("documents",
            _a_documents_of(forbidden=[_a_forbidden_name(reason="   ")]))),
        # ⛔ The scope keys, which are the only keys of an entry that are omitted
        # rather than stated: every arm below is one a project reaches by a
        # different mistake, and each would otherwise leave an entry holding
        # nothing while reading as holding something.
        ("a covers written as one bare glob", "documents.forbidden[0].covers",
         at("documents", _a_documents_of(
             forbidden=[_a_forbidden_name(covers="docs/*.md")]))),
        ("a covers carrying no glob", "documents.forbidden[0].covers",
         at("documents", _a_documents_of(forbidden=[_a_forbidden_name(covers=[])]))),
        ("a covers glob written blank", "documents.forbidden[0].covers[0]",
         at("documents", _a_documents_of(forbidden=[_a_forbidden_name(covers=["  "])]))),
        ("an exempt that is not a list", "documents.forbidden[0].exempt",
         at("documents", _a_documents_of(
             forbidden=[_a_forbidden_name(exempt=_an_exemption())]))),
        ("an exempt carrying no exemption", "documents.forbidden[0].exempt",
         at("documents", _a_documents_of(forbidden=[_a_forbidden_name(exempt=[])]))),
        ("an exemption written as a bare glob", "documents.forbidden[0].exempt[0]",
         at("documents", _a_documents_of(
             forbidden=[_a_forbidden_name(exempt=["a-document.md"])]))),
        ("an exemption with no glob", "documents.forbidden[0].exempt[0].glob",
         at("documents", _a_documents_of(
             forbidden=[_a_forbidden_name(exempt=[_an_exemption(glob=_ABSENT)])]))),
        ("an exemption with no reason", "documents.forbidden[0].exempt[0].reason",
         at("documents", _a_documents_of(
             forbidden=[_a_forbidden_name(exempt=[_an_exemption(reason=_ABSENT)])]))),
        ("an exemption whose reason is blank", "documents.forbidden[0].exempt[0].reason",
         at("documents", _a_documents_of(
             forbidden=[_a_forbidden_name(exempt=[_an_exemption(reason=" ")])]))),
        ("a key § 38 declares on no exemption", "documents.forbidden[0].exempt[0].until",
         at("documents", _a_documents_of(
             forbidden=[_a_forbidden_name(exempt=[_an_exemption(until="later")])]))),
        ("a quoted list that is not a list", "documents.quoted",
         at("documents", _a_documents_of(quoted="a sentence"))),
        # ⛔ The optional key's three arms. Omitting it is accepted and held by
        # every configuration that does not write it; stated, it is a glob list.
        ("an exempt-target list stated beside a carrier that reads none",
         "documents.exempt_targets",
         at("documents", {"carrier": "none", "absent_reason": "nothing is governed",
                          "exempt_targets": ["build/**"]})),
        ("an exempt-target list that is not a list", "documents.exempt_targets",
         at("documents", _a_documents_of(exempt_targets="build/**"))),
        ("an exempt target written blank", "documents.exempt_targets[0]",
         at("documents", _a_documents_of(exempt_targets=["  "]))),
        # § 38's `copied_words`, which may be left out and is held once stated.
        ("a copy length stated beside a carrier that reads none",
         "documents.copied_words",
         at("documents", {"carrier": "none", "absent_reason": "nothing is governed",
                          "copied_words": 12})),
        ("a copy length written as text", "documents.copied_words",
         at("documents", _a_documents_of(copied_words="12"))),
        # ⚠️ A bool is an int to Python, so `true` would read as a length of 1.
        ("a copy length written as a boolean", "documents.copied_words",
         at("documents", _a_documents_of(copied_words=True))),
        ("a copy length of one word", "documents.copied_words",
         at("documents", _a_documents_of(copied_words=1))),
        ("a quoted entry with no sentence", "documents.quoted[0].sentence",
         at("documents",
            _a_documents_of(quoted=[{"document": "a-document.md"}]))),
        # ⛔ The quoted entry's own governed-set arm: a sentence quoted against a
        # document outside the governed set is a check over a file nothing else
        # here reads, which is the kind's failure mode plus an unheld subject.
        ("a sentence quoted against a document that is not governed",
         "documents.quoted[0].document",
         at("documents", _a_documents_of(
             quoted=[{"sentence": "a claim", "document": "docs/b-document.md"}]))),
        # § 38's `box_diagrams`, the one key under `documents` a project may leave
        # unstated. ⛔ Every arm below is a block somebody **did** state: a
        # diagram rule turned on and read by nothing is the failure, while the
        # block left out is admitted and asserted below the list.
        ("a diagram block stated beside a carrier that reads none",
         "documents.box_diagrams",
         at("documents", {"carrier": "none", "absent_reason": "nothing is governed",
                          "box_diagrams": _a_box_diagrams()})),
        ("a diagram block that is not a block", "documents.box_diagrams",
         at("documents", _a_documents_of(box_diagrams=True))),
        ("a key § 38 declares on no diagram block", "documents.box_diagrams.width",
         at("documents", _a_documents_of(box_diagrams=_a_box_diagrams(width=2)))),
        ("a diagram block not saying whether it is held",
         "documents.box_diagrams.held",
         at("documents", _a_documents_of(box_diagrams=_a_box_diagrams(held=_ABSENT)))),
        # ⚠️ A string is its own arm: `"false"` is truthy, so a reader that
        # coerced it would turn the check on for a project that wrote it off.
        ("a diagram block held as a string", "documents.box_diagrams.held",
         at("documents", _a_documents_of(box_diagrams=_a_box_diagrams(held="false")))),
        ("a diagram block omitting its exemptions", "documents.box_diagrams.exempt",
         at("documents", _a_documents_of(box_diagrams=_a_box_diagrams(exempt=_ABSENT)))),
        ("an exemption list that is not a list", "documents.box_diagrams.exempt",
         at("documents", _a_documents_of(box_diagrams=_a_box_diagrams(exempt="all")))),
        ("an exemption that is not a block", "documents.box_diagrams.exempt[0]",
         at("documents", _a_documents_of(
             box_diagrams=_a_box_diagrams(exempt=["a-document.md"])))),
        ("a key § 38 declares on no exemption",
         "documents.box_diagrams.exempt[0].line",
         at("documents", _a_documents_of(
             box_diagrams=_a_box_diagrams(exempt=[_a_diagram_exemption(line=12)])))),
        ("an exemption with no reason", "documents.box_diagrams.exempt[0].reason",
         at("documents", _a_documents_of(
             box_diagrams=_a_box_diagrams(exempt=[_a_diagram_exemption(reason=_ABSENT)])))),
        ("an exemption whose block is blank", "documents.box_diagrams.exempt[0].block",
         at("documents", _a_documents_of(
             box_diagrams=_a_box_diagrams(exempt=[_a_diagram_exemption(block="  ")])))),
        ("an exemption in a document that is not governed",
         "documents.box_diagrams.exempt[0].document",
         at("documents", _a_documents_of(box_diagrams=_a_box_diagrams(
             exempt=[_a_diagram_exemption(document="docs/b-document.md")])))),
        ("an exemption whose block is not a usable expression",
         "documents.box_diagrams.exempt[0].block",
         at("documents", _a_documents_of(
             box_diagrams=_a_box_diagrams(exempt=[_a_diagram_exemption(block="(ab")])))),
        # § 38's `budget`, a key under `documents` a project may leave unstated.
        # ⛔ Every arm below is a budget somebody **did** state: a size written
        # and read by nothing is the failure, while the block left out is
        # admitted above.
        # ⚠️ Under `none` the budget itself is read, holding the always-loaded total alone, so
        # what is refused there is the class and the baseline a governed set would need.
        ("a budget class stated beside a carrier that reads none", "documents.budget.classes",
         at("documents", {"carrier": "none", "absent_reason": "nothing is governed",
                          "budget": _a_budget()})),
        ("a budget that is not a block", "documents.budget",
         at("documents", _a_documents_of(budget=[]))),
        ("a key the surface declares on no budget", "documents.budget.ceiling",
         at("documents", _a_documents_of(budget=_a_budget(ceiling=9)))),
        ("a budget with no estimate", "documents.budget.chars_per_token",
         at("documents", _a_documents_of(budget=_a_budget(chars_per_token=_ABSENT)))),
        # ⚠️ A boolean is its own arm: Python counts `true` a number, and a
        # reader that took it would estimate a token as one character.
        ("an estimate written as a boolean", "documents.budget.chars_per_token",
         at("documents", _a_documents_of(budget=_a_budget(chars_per_token=True)))),
        ("a budget naming no class", "documents.budget.classes",
         at("documents", _a_documents_of(budget=_a_budget(classes=[])))),
        ("a budget stating no class and no always-loaded total",
         "documents.budget.always_loaded",
         at("documents", _a_documents_of(budget=_a_budget(
             classes=_ABSENT, baseline=_ABSENT, always_loaded=_ABSENT)))),
        ("a class stating no target", "documents.budget.classes[0]",
         at("documents", _a_documents_of(budget=_a_budget(classes=[_a_budget_class(
             unit_lines=_ABSENT, unit_tokens=_ABSENT)])))),
        ("a class's target written as text", "documents.budget.classes[0].unit_lines",
         at("documents", _a_documents_of(budget=_a_budget(classes=[_a_budget_class(
             unit_lines="200")])))),
        ("two classes of one name", "documents.budget.classes[1].name",
         at("documents", _a_documents_of(budget=_a_budget(classes=[
             _a_budget_class(), _a_budget_class(files=["docs/*.md"])])))),
        ("a key the surface declares on no class", "documents.budget.classes[0].ratio",
         at("documents", _a_documents_of(budget=_a_budget(classes=[_a_budget_class(
             ratio=2)])))),
        ("a baseline that is not a list", "documents.budget.baseline",
         at("documents", _a_documents_of(budget=_a_budget(baseline={})))),
        ("an entry with one ceiling", "documents.budget.baseline[0].tokens",
         at("documents", _a_documents_of(budget=_a_budget(baseline=[
             {"file": "a-document.md", "lines": 9}])))),
        ("an entry naming its unit with the `#`", "documents.budget.baseline[0].unit",
         at("documents", _a_documents_of(budget=_a_budget(baseline=[
             {"file": "a-document.md", "unit": "#a-section", "lines": 9, "tokens": 9}])))),
        ("an entry naming an absolute file", "documents.budget.baseline[0].file",
         at("documents", _a_documents_of(budget=_a_budget(baseline=[
             {"file": "/a-document.md", "lines": 9, "tokens": 9}])))),
        ("two entries for one size", "documents.budget.baseline[1]",
         at("documents", _a_documents_of(budget=_a_budget(baseline=[
             {"file": "a-document.md", "lines": 9, "tokens": 9},
             {"file": "a-document.md", "lines": 8, "tokens": 8}])))),
        ("an always-loaded total with no ceiling", "documents.budget.always_loaded.tokens",
         at("documents", _a_documents_of(budget=_a_budget(always_loaded={
             "frontmatter": ["a-document.md"], "rules": [], "commands": []})))),
        ("an always-loaded total over nothing", "documents.budget.always_loaded",
         at("documents", _a_documents_of(budget=_a_budget(always_loaded={
             "frontmatter": [], "rules": [], "commands": [], "tokens": 9})))),
        ("an always-loaded total with no rules key", "documents.budget.always_loaded.rules",
         at("documents", _a_documents_of(budget=_a_budget(always_loaded={
             "frontmatter": ["a-document.md"], "commands": [], "tokens": 9})))),
        ("an always-loaded rules glob that is absolute",
         "documents.budget.always_loaded.rules[0]",
         at("documents", _a_documents_of(budget=_a_budget(always_loaded={
             "frontmatter": [], "rules": ["/CLAUDE.md"], "commands": [], "tokens": 9})))),
        ("an always-loaded command with no command",
         "documents.budget.always_loaded.commands[0].command",
         at("documents", _a_documents_of(budget=_a_budget(always_loaded={
             "frontmatter": [], "rules": [], "commands": [{"input": "{}"}], "tokens": 9})))),
        ("a baseline under a carrier governing no document", "documents.budget.baseline",
         at("documents", {"carrier": "none", "absent_reason": "nothing is governed",
                          "budget": _a_budget(classes=_ABSENT)})),
        ("a budget under none holding no always-loaded total",
         "documents.budget.always_loaded",
         at("documents", {"carrier": "none", "absent_reason": "nothing is governed",
                          "budget": {"chars_per_token": 4}})),
        # § 38's `rules_files`, held under either carrier: a start is refused on the ceiling.
        *((f"a rules file's {name} that is {what}", f"{RULES_FILES_KEY}.{name}",
           at("documents", {"carrier": "none", "absent_reason": "nothing is governed",
                            "rules_files": {name: value}}))
          for name in ("ceiling", "on_demand")
          for what, value in (("zero", 0), ("negative", -1), ("a boolean", True),
                              ("text", "150000"), ("a fraction", 1.5), ("blank", None))),
        ("a key the surface declares on no rules files", f"{RULES_FILES_KEY}.total",
         at("documents", _a_documents_of(rules_files={"total": 9}))),
        ("rules files that are not a block", RULES_FILES_KEY,
         at("documents", _a_documents_of(rules_files=[]))),
        # § 39, and every arm no marker reaches. ⛔ They fail in one direction:
        # a corpus read at the wrong ref, or at no ref, is a confident wrong
        # answer in the step whose whole value is confidence, and nothing
        # downstream of this reader can see which ref was opened.
        #
        # ⚠️ The complement first, which is § 38's own arm one section over: a
        # glob stated beside a carrier that reads none is a corpus somebody
        # configured and nothing opens.
        # § 42. A point outside the list the surface shows would be a step no
        # role's file carries, so a project would read it as configured and no
        # role would ever run it; a point twice is the same set written larger;
        # and a mapping iterates as its keys, so `{start: true}` would pass the
        # point check while meaning something no reader states.
        ("a built-check point no role carries", BUILT_CHECK_POINTS_PATH,
         at(BUILT_CHECK_POINTS_PATH, ["start", "deploy"])),
        ("a built-check point named twice", BUILT_CHECK_POINTS_PATH,
         at(BUILT_CHECK_POINTS_PATH, ["file", "file"])),
        ("a built-check point list that is a mapping", BUILT_CHECK_POINTS_PATH,
         at(BUILT_CHECK_POINTS_PATH, {"start": True})),
        ("a built-check finding outcome outside the alternation",
         f"{BUILT_CHECK_KEY}.on_finding",
         at(f"{BUILT_CHECK_KEY}.on_finding", "close")),
        # § 52. A step that runs reading nothing would judge the design unread;
        # a corpus read where none is kept is a source nothing opens; and a
        # source that is not a glob is a path no reader can match.
        ("a fit step that runs with nothing to read", FIT_CHECK_RUNS,
         at(FIT_CHECK_KEY, {"runs": "at_filing", "sources": [], "corpus": "skip"})),
        ("a fit step reading a corpus the project does not keep", FIT_CHECK_CORPUS,
         lambda data: at(SPEC_CORPUS_KEY, {"carrier": "none",
                                           "absent_reason": "no corpus here"})(
             at(FIT_CHECK_KEY, {"runs": "at_filing", "sources": [],
                                "corpus": "read"})(data))),
        ("fit-step sources that are not a list", FIT_CHECK_SOURCES,
         at(FIT_CHECK_KEY, {"runs": "at_filing", "sources": "docs/*.md"})),
        ("a fit-step source that is not a path", f"{FIT_CHECK_SOURCES}[0]",
         at(FIT_CHECK_KEY, {"runs": "never", "sources": [{"glob": "docs/*.md"}]})),
        ("a fit-step run value outside the alternation", FIT_CHECK_RUNS,
         at(FIT_CHECK_RUNS, "always")),
        # § 59. Sources that are not globs match no reader, a record outside the
        # tree is a file no change carries, and a lookup outside its two values
        # is a query nobody ruled on.
        ("practice sources that are not a list", PRACTICES_SOURCES,
         at(PRACTICES_KEY, {"sources": "docs/*.md"})),
        ("a practice source that is not a path", f"{PRACTICES_SOURCES}[0]",
         at(PRACTICES_KEY, {"sources": [{"glob": "docs/*.md"}]})),
        ("a practice source that leaves the tree", f"{PRACTICES_SOURCES}[0]",
         at(PRACTICES_KEY, {"sources": ["../*.md"]})),
        ("a practices record that leaves the tree", PRACTICES_RECORD,
         at(PRACTICES_KEY, {"record": "../practices.md"})),
        ("a practices record that is no path", PRACTICES_RECORD,
         at(PRACTICES_KEY, {"record": ["docs/practices.md"]})),
        ("a practice lookup outside the alternation", PRACTICES_LOOKUP,
         at(PRACTICES_LOOKUP, "always")),
        ("a product documents facet that is no block", PRODUCT_DOCUMENTS_KEY,
         at(PRODUCT_DOCUMENTS_KEY, "README.md")),
        ("product documents that are an empty list", PRODUCT_DOCUMENTS_FILES,
         at(PRODUCT_DOCUMENTS_KEY, {"files": []})),
        ("product documents that are not a list", PRODUCT_DOCUMENTS_FILES,
         at(PRODUCT_DOCUMENTS_KEY, {"files": "README.md"})),
        ("a product document that is no path", f"{PRODUCT_DOCUMENTS_FILES}[0]",
         at(PRODUCT_DOCUMENTS_KEY, {"files": [{"glob": "README.md"}]})),
        ("a product document at an absolute path", f"{PRODUCT_DOCUMENTS_FILES}[0]",
         at(PRODUCT_DOCUMENTS_KEY, {"files": ["/README.md"]})),
        ("a product document that leaves the tree", f"{PRODUCT_DOCUMENTS_FILES}[1]",
         at(PRODUCT_DOCUMENTS_KEY, {"files": ["README.md", "docs/../../*.md"]})),
        # § 53. Each plant starts from a target that loads (asserted from the
        # green side in the suite) and breaks one thing about it.
        ("a try-it target that is live", TRY_IT_TARGET,
         _with_try_it(target_over={"not_live": False})),
        ("a try-it target reached by a dispatch", TRY_IT_TARGET,
         _with_try_it(target_over={"invoke": "dispatch", "command": None,
                                   "workflow": "Deploy", "ref": "main"})),
        ("a try-it target no deploy entry carries", TRY_IT_TARGET,
         _with_try_it(try_it_over={"target": "elsewhere"})),
        ("a try-it target the release cannot see is up", TRY_IT_TARGET,
         _with_try_it(resource_up=False)),
        ("a try-it target the release cannot stop", TRY_IT_TARGET,
         _with_try_it(teardown=False)),
        ("a try-it target run in the background", TRY_IT_TARGET,
         _with_try_it(target_over={"background": {"log": "up.log"}})),
        ("a try-it target held to the primary checkout", TRY_IT_TARGET,
         _with_try_it(target_over={"tree": [{"condition": "primary_checkout",
                                             "holds": "deploy"}]})),
        ("a try-it target with no service named", TRY_IT_SERVICES,
         _with_try_it(try_it_over={"services": []})),
        ("a try-it service with no address", f"{TRY_IT_SERVICES}[0].address",
         _with_try_it(try_it_over={"services": [{"name": "api"}]})),
        ("a try-it step of a kind outside the alternation", f"{TRY_IT_STEPS}[0].kind",
         _with_try_it(try_it_over={"steps": [{"name": "a", "kind": "look", "command": "c",
                                              "expected": "e"}]})),
        ("a try-it step named twice", f"{TRY_IT_STEPS}[1].name",
         _with_try_it(try_it_over={"steps": [
             {"name": "a", "kind": "read", "command": "c", "expected": "e"},
             {"name": "a", "kind": "write", "command": "d", "expected": "f"}]})),
        ("a try-it key stated beside no target", TRY_IT_SERVICES,
         at(TRY_IT_KEY, {"target": "none",
                         "services": [{"name": "api", "address": "http://localhost"}]})),
        ("a try-it addresses command stated beside no target", TRY_IT_ADDRESSES,
         at(TRY_IT_KEY, {"target": "none", "addresses": "make addresses"})),
        ("a try-it addresses command that is empty text", TRY_IT_ADDRESSES,
         _with_try_it(try_it_over={"addresses": " ", "services": [{"name": "api"}]})),
        ("a try-it address stated beside the addresses command",
         f"{TRY_IT_SERVICES}[0].address",
         _with_try_it(try_it_over={"addresses": "make addresses"})),
        ("a try-it step naming the address of a service nobody states",
         f"{TRY_IT_STEPS}[0].command",
         _with_try_it(try_it_over={"steps": [
             {"name": "health", "kind": "read", "command": "curl {address:web}/health",
              "expected": "200"}]})),

        # § 54. Each arm no marker reaches. ⚠️ The base example states a checker
        # and the `done:` check reading it, so each plant breaks one half.
        ("a type-check carrier outside the alternation", TYPE_CHECK_CARRIER,
         at(TYPE_CHECK_CARRIER, "linter")),
        ("a type-check block naming no carrier", TYPE_CHECK_CARRIER,
         at(TYPE_CHECK_KEY, {"checkers": [{"language": "python", "command": "mypy x",
                                           "paths": ["x"]}]})),
        ("a checker carrier with no entry", TYPE_CHECK_CHECKERS,
         at(TYPE_CHECK_CHECKERS, [])),
        ("a checker entry with no command", f"{TYPE_CHECK_CHECKERS}[0].command",
         at(TYPE_CHECK_CHECKERS, [{"language": "python", "paths": ["x"]}])),
        ("a checker entry with no language", f"{TYPE_CHECK_CHECKERS}[0].language",
         at(TYPE_CHECK_CHECKERS, [{"command": "mypy x", "paths": ["x"]}])),
        ("a checker entry covering no path", f"{TYPE_CHECK_CHECKERS}[0].paths",
         at(TYPE_CHECK_CHECKERS, [{"language": "python", "command": "mypy x",
                                   "paths": []}])),
        ("a language with two checkers", f"{TYPE_CHECK_CHECKERS}[1].language",
         at(TYPE_CHECK_CHECKERS, [
             {"language": "python", "command": "mypy x", "paths": ["x"]},
             {"language": "python", "command": "pyright x", "paths": ["x"]},
         ])),
        ("checkers stated beside the type-check opt-out", TYPE_CHECK_CHECKERS,
         at(TYPE_CHECK_KEY, {"carrier": "none", "absent_reason": "a reason",
                             "checkers": [{"language": "python", "command": "mypy x",
                                           "paths": ["x"]}]})),
        ("a baseline stated beside the type-check opt-out", TYPE_CHECK_BASELINE,
         at(TYPE_CHECK_KEY, {"carrier": "none", "absent_reason": "a reason",
                             "baseline": ["scripts/a.py"]})),
        ("an empty baseline, which is removed rather than kept", TYPE_CHECK_BASELINE,
         at(TYPE_CHECK_BASELINE, [])),
        ("a baseline that is not a list", TYPE_CHECK_BASELINE,
         at(TYPE_CHECK_BASELINE, "scripts/a.py")),
        ("a baseline naming one file twice", f"{TYPE_CHECK_BASELINE}[1]",
         at(TYPE_CHECK_BASELINE, ["scripts/a.py", "./scripts/a.py"])),
        ("a baseline entry that is absolute", f"{TYPE_CHECK_BASELINE}[0]",
         at(TYPE_CHECK_BASELINE, ["/scripts/a.py"])),
        ("a baseline entry that is blank", f"{TYPE_CHECK_BASELINE}[0]",
         at(TYPE_CHECK_BASELINE, [" "])),
        ("a baseline beside a checker a host run mirrors, whose exit stays red",
         TYPE_CHECK_BASELINE,
         lambda data: _with(data, "host.checks", [
             *as_list(_get(data, "host.checks")),
             {"workflow": "A planted type gate",
              "mirrors": as_text(as_blocks(_get(data, TYPE_CHECK_CHECKERS))[0].get("command")),
              "triggers": ["pull_request -> *"]},
         ])),
        ("a checker no done check reads", "done",
         lambda data: _with(data, "done", [
             entry for entry in as_list(data.get("done"))
             if not (isinstance(entry, dict) and entry.get("check") == TYPE_CHECK_DONE)
         ])),
        ("a done type check beside the type-check opt-out", "done",
         at(TYPE_CHECK_KEY, {"carrier": "none", "absent_reason": "a reason"})),
        ("a done type check beside no type-check facet", "done",
         lambda data: _without_facet(data, TYPE_CHECK_KEY)),
        ("a done type check handed to a person", "done[1].answered_by",
         lambda data: _with(data, "done", [
             {**entry, "answered_by": "human"}
             if isinstance(entry, dict) and entry.get("check") == TYPE_CHECK_DONE
             else entry
             for entry in as_list(data.get("done"))
         ])),
        ("performance targets that are an empty list", PERFORMANCE_TARGETS,
         _with_performance(targets=[])),
        ("a performance facet that is no block", PERFORMANCE_KEY,
         at(PERFORMANCE_KEY, "fast")),
        ("a performance target with no limit", f"{PERFORMANCE_TARGETS}[0]",
         _with_performance(max=_ABSENT)),
        ("a performance target whose min is above its max", f"{PERFORMANCE_TARGETS}[0]",
         _with_performance(min=300)),
        ("a performance limit written as a word", f"{PERFORMANCE_TARGETS}[0].max",
         _with_performance(max="200ms")),
        ("a performance limit written as a boolean", f"{PERFORMANCE_TARGETS}[0].max",
         _with_performance(max=True)),
        ("a performance limit that is no number", f"{PERFORMANCE_TARGETS}[0].max",
         _with_performance(max=float("nan"))),
        ("a performance target with no command", f"{PERFORMANCE_TARGETS}[0].command",
         _with_performance(command=_ABSENT)),
        ("a performance target with no name", f"{PERFORMANCE_TARGETS}[0].name",
         _with_performance(name=" ")),
        ("a performance figure of two words", f"{PERFORMANCE_TARGETS}[0].figure",
         _with_performance(figure="start up")),
        ("a performance target carrying an undeclared key", f"{PERFORMANCE_TARGETS}[0].unit",
         _with_performance(unit="ms")),
        ("a performance target concerning no path", f"{PERFORMANCE_TARGETS}[0].paths",
         _with_performance(paths=[])),
        ("a missed target doing what the surface does not state",
         f"{PERFORMANCE_TARGETS}[0].on_miss", _with_performance(on_miss="warn")),
        ("a performance target given no time", f"{PERFORMANCE_TARGETS}[0].timeout_minutes",
         _with_performance(timeout_minutes=0)),
        ("two performance targets of one name", f"{PERFORMANCE_TARGETS}[1].name",
         _with_performance(targets=[_a_performance_target(), _a_performance_target()])),
        ("a performance target against an environment nobody states",
         f"{PERFORMANCE_TARGETS}[0].against", _with_performance(against="elsewhere")),
        ("a performance target against a live environment", f"{PERFORMANCE_TARGETS}[0].against",
         _with_performance(deploy=_a_deploy_target(not_live=False), against="a-target")),
        ("a performance target against one whose commit nothing reads",
         f"{PERFORMANCE_TARGETS}[0].against",
         _with_performance(deploy=_a_deploy_target(), against="a-target")),
        ("a performance target measured by a workflow and against an environment",
         f"{PERFORMANCE_TARGETS}[0].against",
         _with_performance(against="a-target", workflow="Checks")),
        ("a performance target measured by a workflow the host does not state",
         f"{PERFORMANCE_TARGETS}[0].workflow", _with_performance(workflow="No such run")),
        ("a performance target measured by a workflow several checks share",
         f"{PERFORMANCE_TARGETS}[0].workflow",
         _with_a_shared_job(_with_performance(workflow="A planted group"))),
        ("a performance command a host run mirrors, with no workflow named",
         f"{PERFORMANCE_TARGETS}[0].workflow", _with_performance(mirrored=True)),
        ("a performance target naming a root where there is one",
         f"{PERFORMANCE_TARGETS}[0].code_root", _with_performance(code_root="app")),
        ("performance targets no done check reads", "done", _with_performance(reads=False)),
        ("a done performance check with no target behind it", "done",
         _with_performance(targets=_ABSENT)),
        ("a done performance check beside a stated absence of targets", "done",
         _with_performance(targets=PERFORMANCE_NONE)),
        ("a done performance check handed to a person", "done[0].answered_by",
         _with_performance(answered_by="human")),
        # § 58. Each plant states one thing the batch QA facet refuses.
        ("a batch QA asked for while nothing closes a batch", QA_BATCH_ASKED,
         at(QA_BATCH_KEY, {"asked": "on_close", "since": "v1"})),
        ("a batch QA asked for with no start to count landings from", QA_BATCH_SINCE,
         at(QA_BATCH_KEY, {"asked": "on_close", "bound": {"items": 3}})),
        ("a batch QA asking value outside the alternation", QA_BATCH_ASKED,
         at(QA_BATCH_ASKED, "always")),
        ("a batch bound of no items", QA_BATCH_BOUND_ITEMS,
         at(QA_BATCH_KEY, {"asked": "never", "bound": {"items": 0}})),
        ("a batch bound that is a boolean", QA_BATCH_BOUND_LINES,
         at(QA_BATCH_KEY, {"asked": "never", "bound": {"changed_lines": True}})),
        ("a size closing a batch alone that is no number", QA_BATCH_ALONE_LINES,
         at(QA_BATCH_KEY, {"asked": "never", "closes_alone": {"changed_lines": "large"}})),
        ("labels closing a batch alone that are not a list of names", QA_BATCH_ALONE_LABELS,
         at(QA_BATCH_KEY, {"asked": "never", "closes_alone": {"labels": "feature"}})),
        ("a glob list stated beside a corpus carrier that reads none",
         f"{SPEC_CORPUS_KEY}.files",
         at(SPEC_CORPUS_KEY, {"carrier": "none", "absent_reason": "no corpus here",
                              "files": ["spec/**/*.md"]})),
        ("a load-bearing list stated beside a corpus carrier that reads none",
         f"{SPEC_CORPUS_KEY}.load_bearing",
         at(SPEC_CORPUS_KEY, {"carrier": "none", "absent_reason": "no corpus here",
                              "load_bearing": ["spec/**/*.md"]})),
        ("a grouping named beside a corpus carrier that reads none",
         SPEC_CORPUS_GROUPING,
         at(SPEC_CORPUS_KEY, {"carrier": "none", "absent_reason": "no corpus here",
                              GROUPING_ENTRY_KEY: "a-scope"})),
        ("a corpus glob list that is not a list", f"{SPEC_CORPUS_KEY}.files",
         at(SPEC_CORPUS_KEY, _a_spec_corpus_of(files="spec/**/*.md"))),
        # ⚠️ The empty list is its own arm and not a spelling of the complement
        # above, which is § 38's reason for the same pair: `carrier: none` is how
        # § 39 says there is no corpus, so `[]` is a project that keeps one and
        # named no part of it -- a read that opens nothing and then reports no
        # contradiction.
        ("a corpus matching nothing by construction", f"{SPEC_CORPUS_KEY}.files",
         at(SPEC_CORPUS_KEY, _a_spec_corpus_of(files=[]))),
        ("a corpus glob that is not a path", f"{SPEC_CORPUS_KEY}.files[0]",
         at(SPEC_CORPUS_KEY, _a_spec_corpus_of(files=[{"glob": "spec/**/*.md"}]))),
        ("a corpus glob written blank", f"{SPEC_CORPUS_KEY}.files[0]",
         at(SPEC_CORPUS_KEY, _a_spec_corpus_of(files=["   "]))),
        # ⛔ Absolute for § 38's measured reason one section over: a path naming a
        # place on one machine governs a different set per checkout, and under
        # § 10's tree per item that is a different set per *item*.
        ("a corpus glob written absolutely", f"{SPEC_CORPUS_KEY}.files[0]",
         at(SPEC_CORPUS_KEY, _a_spec_corpus_of(files=["/spec/a-document.md"]))),
        ("a load-bearing list that is not a list", f"{SPEC_CORPUS_KEY}.load_bearing",
         at(SPEC_CORPUS_KEY, _a_spec_corpus_of(load_bearing="spec/**/*.md"))),
        ("a load-bearing glob written absolutely",
         f"{SPEC_CORPUS_KEY}.load_bearing[0]",
         at(SPEC_CORPUS_KEY,
            _a_spec_corpus_of(load_bearing=["/spec/requirements.md"]))),
        # ⛔ `while_working`: every shape that reads as a role or a narrowing
        # while being neither (§ 39).
        ("the working roles stated beside a corpus carrier that reads none",
         f"{SPEC_CORPUS_KEY}.{WHILE_WORKING}",
         at(SPEC_CORPUS_KEY, {"carrier": "none", "absent_reason": "no corpus here",
                              WHILE_WORKING: {"roles": ["start"]}})),
        ("the working roles written as one string", f"{SPEC_CORPUS_KEY}.{WHILE_WORKING}",
         at(SPEC_CORPUS_KEY, _a_spec_corpus_of(while_working="start"))),
        ("a working-roles block naming no role",
         f"{SPEC_CORPUS_KEY}.{WHILE_WORKING}.roles",
         at(SPEC_CORPUS_KEY, _a_spec_corpus_of(while_working={"roles": []}))),
        ("a working-roles block naming the filing role, which changes nothing",
         f"{SPEC_CORPUS_KEY}.{WHILE_WORKING}.roles[0]",
         at(SPEC_CORPUS_KEY, _a_spec_corpus_of(while_working={"roles": ["file"]}))),
        ("a working-roles block naming a role that does not read the corpus",
         f"{SPEC_CORPUS_KEY}.{WHILE_WORKING}.roles[1]",
         at(SPEC_CORPUS_KEY,
            _a_spec_corpus_of(while_working={"roles": ["start", "review"]}))),
        ("a working-roles block naming one role twice",
         f"{SPEC_CORPUS_KEY}.{WHILE_WORKING}.roles",
         at(SPEC_CORPUS_KEY,
            _a_spec_corpus_of(while_working={"roles": ["start", "start"]}))),
        ("a working-roles block carrying a key it does not have",
         f"{SPEC_CORPUS_KEY}.{WHILE_WORKING}.load_bearing",
         at(SPEC_CORPUS_KEY, _a_spec_corpus_of(
             while_working={"roles": ["start"], "load_bearing": ["spec/**/*.md"]}))),
        ("a narrowing to nothing", f"{SPEC_CORPUS_KEY}.{WHILE_WORKING}.files",
         at(SPEC_CORPUS_KEY, _a_spec_corpus_of(
             while_working={"roles": ["implement"], "files": []}))),
        ("a narrowing glob written absolutely",
         f"{SPEC_CORPUS_KEY}.{WHILE_WORKING}.files[0]",
         at(SPEC_CORPUS_KEY, _a_spec_corpus_of(
             while_working={"roles": ["implement"], "files": ["/spec/one.md"]}))),
        # ⛔ The grouping arms, which are the ones about *which ref* rather than
        # about a key being present. ⚠️ The first names § 4.8's own carrier and
        # not this facet's key, which is § 5's rule for the same pair: the remedy
        # is a decision about what the project plans in.
        ("a corpus carried while the project plans in no grouping",
         f"{GROUPING_KEY}.carrier",
         at(GROUPING_KEY, {"carrier": "none", "absent_reason": "a flat backlog"})),
        ("a corpus carried on a grouping no ref is named after",
         f"{GROUPING_KEY}.ref_prefix",
         lambda data: _without(data, f"{GROUPING_KEY}.ref_prefix")),
        ("a grouping named while the facet is written as one block",
         SPEC_CORPUS_GROUPING,
         at(SPEC_CORPUS_KEY, _a_spec_corpus_of(grouping="a-scope"))),
        # ⛔ And the collection form's two, which is where the permissive reading
        # is worst: a facet handed no name among several would read the corpus at
        # whichever grouping was written first, and § 4.8 states that a
        # grouping's wrong value is the one that is invisible on the item itself.
        ("no grouping named while the project carries several",
         SPEC_CORPUS_GROUPING,
         lambda data: _two_groupings(data)),
        ("a grouping named that the project does not carry", SPEC_CORPUS_GROUPING,
         lambda data: at(SPEC_CORPUS_KEY, _a_spec_corpus_of(
             grouping="a-scope-nobody-carries"))(_two_groupings(data))),
        ("a readiness list that is not a list", "readiness", at("readiness", "all")),
        ("a readiness entry that is not a block", "readiness[0]", at("readiness", ["x"])),
        ("a readiness entry with no check", "readiness[0].check",
         at("readiness", [{"stop": "…"}])),
        ("a check outside the library", "readiness[0].check",
         at("readiness", [{"check": "vibes", "stop": "…"}])),
        ("an on_fail outside its alternation", "readiness[0].on_fail",
         at("readiness", [{"check": "state_is", "on_fail": "shout", "stop": "…"}])),
        ("a yields outside its alternation", f"readiness[0].{YIELDS_KEY}",
         at("readiness", [{"check": MARK_CHECK, "label": "x", YIELDS_KEY: "sometimes",
                           "stop": "…"}])),
        ("a yields on a check that names no label", f"readiness[0].{YIELDS_KEY}",
         at("readiness", [{"check": "state_is", YIELDS_KEY: YIELDS_EXHAUSTED, "stop": "…"}])),
        # § 5's `clears_at`, one plant per arm of `_held_to_a_blocker_bar` and
        # `_one_blocker_bar` (#748).
        ("a blocker bar on a check that reads no blocker", f"readiness[0].{CLEARS_AT_KEY}",
         at("readiness", [{"check": "state_is", "roles": ["initial"],
                           CLEARS_AT_KEY: "terminal", "stop": "…"}])),
        ("a blocker bar outside the role vocabulary", f"readiness[0].{CLEARS_AT_KEY}",
         at("readiness", [{"check": BLOCKERS_CHECK, CLEARS_AT_KEY: "sideways",
                           "stop": "…"}])),
        ("a blocker bar no status maps", f"readiness[0].{CLEARS_AT_KEY}",
         at("readiness", [{"check": BLOCKERS_CHECK, CLEARS_AT_KEY: "code_landed",
                           "stop": "…"}])),
        ("a blocker bar one type's workflow does not map", f"readiness[0].{CLEARS_AT_KEY}",
         lambda data: at("readiness", [{"check": BLOCKERS_CHECK, CLEARS_AT_KEY: "initial",
                                        "stop": "…"}])(
             at(f"work_item.type.{STATUSES_BY_TYPE}", {"bug": [
                 {"name": "closed", "role": "terminal", "writer": "automation"}]})(data))),
        ("two blocker entries stating different bars", "readiness",
         at("readiness", [{"check": BLOCKERS_CHECK, "stop": "…"},
                          {"check": BLOCKERS_CHECK, CLEARS_AT_KEY: "initial", "stop": "…"}])),
        ("a yielding label naming no grouping while the project carries several",
         "readiness[0]",
         lambda data: at("readiness", [{"check": MARK_CHECK, "label": "x",
                                        YIELDS_KEY: YIELDS_EXHAUSTED, "stop": "…"}])(
             _two_groupings(data))),
        ("a done list that is not a list", "done", at("done", "green")),
        ("a done entry that is not a block", "done[0]", at("done", ["merged"])),
        ("a done entry with no check", "done[0].check",
         at("done", [{"answered_by": "procedure", "stop": "…"}])),
        ("a done check outside the library", "done[0].check",
         at("done", [{"check": "vibes", "answered_by": "procedure", "stop": "…"}])),
        ("a done check with no answerer", "done[0].answered_by",
         at("done", [{"check": "merged", "stop": "…"}])),
        ("an answerer outside its alternation", "done[0].answered_by",
         at("done", [{"check": "merged", "answered_by": "the cat", "stop": "…"}])),
        ("a done check with no stop message", "done[0].stop",
         at("done", [{"check": "merged", "answered_by": "procedure"}])),
        ("a machine-answerable check handed to a person", "done[0].answered_by",
         at("done", [{"check": "local", "answered_by": "human", "stop": "…"}])),
        ("a person's check answered by the procedure", "done[0].answered_by",
         at("done", [{"check": "human_verification", "answered_by": "procedure",
                      "stop": "…"}])),
        ("a machine reading handed to a person", "done[0].answered_by",
         at("done", [{"check": "gate_green", "answered_by": "human", "stop": "…"}])),
        ("the merge itself handed to a person", "done[0].answered_by",
         at("done", [{"check": "merged", "answered_by": "human", "stop": "…"}])),
        # The retired key is planted by the arm that reads `RETIRED`, which places
        # it on the first entry; what is planted here is the shape that arm cannot
        # reach — the key written with nothing after it. ⛔ Presence and never
        # truthiness, which is the reader's rule for every key whose absence is
        # itself an answer: a blank `run:` is the same text as one somebody meant
        # to fill in, and a retirement read on the value would let it through.
        ("a retired command written with nothing after it", "done[0].run",
         at("done", [{"check": "merged", "run": None, "answered_by": "procedure",
                      "stop": "…"}])),
        # § 2's runner statement. ⚠️ Every one of these fails in the permissive
        # direction: each leaves a reader reporting a runner as configured while
        # the fact a generated job needs is one the project never stated.
        ("a runner block that is not a block", "host.runner",
         at("host.runner", "a-runner-label")),
        ("a runner stating no label", "host.runner.label", _a_runner_of(label=None)),
        ("a runner label that is not a label at all", "host.runner.label",
         _a_runner_of(label=["a-runner-label"])),
        ("a runner label written blank", "host.runner.label", _a_runner_of(label="   ")),
        ("a runner stating no capacity", "host.runner.concurrent_jobs",
         _a_runner_of(concurrent_jobs=None)),
        ("a capacity of zero, which runs nothing", "host.runner.concurrent_jobs",
         _a_runner_of(concurrent_jobs=0)),
        ("a capacity written as a flag, which reads as a single runner",
         "host.runner.concurrent_jobs", _a_runner_of(concurrent_jobs=True)),
        ("a runner stating no budget", "host.runner.budget_minutes",
         _a_runner_of(budget_minutes=None)),
        ("a budget of zero, which cancels before the job starts",
         "host.runner.budget_minutes", _a_runner_of(budget_minutes=0)),
        ("a budget that is not a whole number of minutes", "host.runner.budget_minutes",
         _a_runner_of(budget_minutes=1.5)),
        ("a supersession group written blank, which reads as the absence",
         "host.runner.supersedes", _a_runner_of(supersedes="   ")),
        ("a supersession group that is no group at all", "host.runner.supersedes",
         _a_runner_of(supersedes=7)),
        ("a supersession mapping stating no `per`", "host.runner.supersedes",
         _a_runner_of(supersedes={"by": "pull_request"})),
        ("a supersession mapping with a key beside `per`", "host.runner.supersedes",
         _a_runner_of(supersedes={"per": "pull_request", "group": "a-group"})),
        ("a supersession mapping per something no form states",
         "host.runner.supersedes", _a_runner_of(supersedes={"per": "branch"})),
        ("a supersession mapping whose `per` is written blank", "host.runner.supersedes",
         _a_runner_of(supersedes={"per": None})),
        ("a local pass switched by a word", RUN_CHECKS_LOCALLY,
         at(RUN_CHECKS_LOCALLY, "no")),
        ("a local pass written with nothing after it", RUN_CHECKS_LOCALLY,
         at(RUN_CHECKS_LOCALLY, None)),
        ("a preparation command written blank", LOCAL_ENVIRONMENT,
         at(LOCAL_ENVIRONMENT, "  ")),
        ("a preparation command that is a list", LOCAL_ENVIRONMENT,
         at(LOCAL_ENVIRONMENT, ["a-command"])),
        ("a check left out of the local pass with no reason", f"host.checks[0].{NOT_LOCALLY}",
         at("host.checks", [{"workflow": "A run", "mirrors": "a-command", NOT_LOCALLY: ""}])),
        ("a job left out of the local pass with no reason",
         f"host.checks[0].jobs[0].{NOT_LOCALLY}",
         at("host.checks", [{"workflow": "A run", "jobs": [
             {"job": "one", "mirrors": "a-command", NOT_LOCALLY: None}]}])),
        ("one reason over every job of a workflow", f"host.checks[0].{NOT_LOCALLY}",
         at("host.checks", [{"workflow": "A run", NOT_LOCALLY: "a reason", "jobs": [
             {"job": "one", "mirrors": "a-command"}]}])),
        # § 2's title form. ⚠️ The first three fail in the direction that reads as
        # a stated form and renders or matches nothing; the `repeated` and `into`
        # plants are the permissive ones — each leaves a reader reporting a form
        # as configured while the gate written from it refuses titles the
        # finishing role legitimately writes, or fires on no pull request at all.
        ("a title form that is not a block", "host.pull_request_title",
         at("host.pull_request_title", "a-reference-form")),
        ("a title form stating no reference", "host.pull_request_title.reference",
         _a_title_form_of(reference=None)),
        ("a reference written blank", "host.pull_request_title.reference",
         _a_title_form_of(reference="   ")),
        ("a reference that is no reference at all", "host.pull_request_title.reference",
         _a_title_form_of(reference=["[A-KEY-<number>]"])),
        ("a reference with no place for the identifier",
         "host.pull_request_title.reference", _a_title_form_of(reference="[A-KEY]")),
        ("a reference with two places for one identifier",
         "host.pull_request_title.reference",
         _a_title_form_of(reference=f"[A-KEY-{PLACEHOLDER}/{PLACEHOLDER}]")),
        ("a title form stating nothing about repetition",
         "host.pull_request_title.repeated", _a_title_form_of(repeated=None)),
        ("repetition written as a word, which reads as true whatever it says",
         "host.pull_request_title.repeated", _a_title_form_of(repeated="no")),
        ("a title form stating no base refs", "host.pull_request_title.into",
         _a_title_form_of(into=None)),
        ("base refs written as one string rather than a list",
         "host.pull_request_title.into", _a_title_form_of(into=ANY_REF)),
        ("an empty base-ref list, which fires on no pull request",
         "host.pull_request_title.into", _a_title_form_of(into=[])),
        ("a base ref written blank, which matches nothing",
         "host.pull_request_title.into[0]", _a_title_form_of(into=["   "])),
        ("landing bases written as one string rather than a list", "host.landing.bases",
         at("host.landing.bases", "release/*")),
        ("a landing base written blank, which matches nothing", "host.landing.bases[0]",
         at("host.landing.bases", ["  "])),
        # § 4.9's facet, one plant per refusal it makes at load.
        ("a classification written with no carrier", f"{CLASSIFICATION_KEY}.carrier",
         at(CLASSIFICATION_KEY, _a_classification(carrier=None))),
        ("a classification set written as one string", f"{CLASSIFICATION_KEY}.values",
         at(CLASSIFICATION_KEY, _a_classification(values="backend"))),
        ("a classification label written blank", f"{CLASSIFICATION_KEY}.values[1]",
         at(CLASSIFICATION_KEY, _a_classification(values=["backend", " "]))),
        ("a classification label written twice", f"{CLASSIFICATION_KEY}.values",
         at(CLASSIFICATION_KEY, _a_classification(values=["backend", "backend"]))),
        ("a classification carried on labels with no name", f"{CLASSIFICATION_KEY}.name",
         at(CLASSIFICATION_KEY, _a_classification(name=None))),
        ("a classification bound written as a yes", f"{CLASSIFICATION_KEY}.at_most",
         at(CLASSIFICATION_KEY, _a_classification(at_most=True))),
        ("a classification upper bound below the lower one", f"{CLASSIFICATION_KEY}.at_most",
         at(CLASSIFICATION_KEY, _a_classification(at_least=2, at_most=1))),
        ("a classification needing more labels than its set holds",
         f"{CLASSIFICATION_KEY}.at_least",
         at(CLASSIFICATION_KEY, _a_classification(at_least=3))),
        ("a classification label a route already reads as its own",
         f"{CLASSIFICATION_KEY}.values[0]",
         lambda data: at(CLASSIFICATION_KEY, _a_classification())(_with_typed_routes(
             data, [{"label": "backend", "carrier": "c", "kind": "skill"}]))),
        ("a classification stated as none with no reason",
         f"{CLASSIFICATION_KEY}.absent_reason",
         at(CLASSIFICATION_KEY, {"carrier": "none"})),
        # § 10's entries. ⚠️ The `claimed_by` and `cap` plants are the two whose
        # refusal direction is the permissive one: each of them leaves a reader
        # reporting the resource as configured while no call ever claims it.
        ("an exclusive set that is not a list", "branch_model.exclusive_resources",
         at("branch_model.exclusive_resources", "the-local-stack")),
        ("an exclusive entry that is not a block", "branch_model.exclusive_resources[0]",
         at("branch_model.exclusive_resources", ["the-local-stack"])),
        ("an exclusive entry naming nothing", "branch_model.exclusive_resources[0].name",
         _a_resource_of(name=None)),
        ("an exclusive entry stating no cap", "branch_model.exclusive_resources[0].cap",
         _a_resource_of(cap=None)),
        ("a cap of zero, which nothing may ever hold",
         "branch_model.exclusive_resources[0].cap", _a_resource_of(cap=0)),
        ("a cap written as a flag, which reads as one",
         "branch_model.exclusive_resources[0].cap", _a_resource_of(cap=True)),
        ("a cap that is not a whole number", "branch_model.exclusive_resources[0].cap",
         _a_resource_of(cap=1.5)),
        ("an exclusive entry stating no subject",
         "branch_model.exclusive_resources[0].subject", _a_resource_of(subject=None)),
        ("a subject outside its alternation", "branch_model.exclusive_resources[0].subject",
         _a_resource_of(subject="session")),
        ("an exclusive entry stating what claims it nowhere",
         "branch_model.exclusive_resources[0].claimed_by", _a_resource_of(claimed_by=None)),
        ("a claim pattern that does not compile, so no call ever claims it",
         "branch_model.exclusive_resources[0].claimed_by",
         _a_resource_of(claimed_by="a-command-that-claims-it(")),
        ("a list of claiming commands naming none",
         "branch_model.exclusive_resources[0].claimed_by", _a_resource_of(claimed_by=[])),
        ("claiming commands written as a block",
         "branch_model.exclusive_resources[0].claimed_by",
         _a_resource_of(claimed_by={"command": "a-command"})),
        ("a claiming command written as a bare string",
         "branch_model.exclusive_resources[0].claimed_by[0]",
         _a_resource_of(claimed_by=["a-command"])),
        ("a claiming command naming no command",
         "branch_model.exclusive_resources[0].claimed_by[0].command",
         _a_resource_of(claimed_by=[{"args_match": "a-pattern"}])),
        ("a claiming command carrying its arguments, which stands in no position",
         "branch_model.exclusive_resources[0].claimed_by[0].command",
         _a_resource_of(claimed_by=[{"command": "a-command build"}])),
        ("a claiming command with a misspelled key, which would claim every call of it",
         "branch_model.exclusive_resources[0].claimed_by[0]",
         _a_resource_of(claimed_by=[{"command": "a-command", "arg_match": "build"}])),
        ("a claiming command's pattern written blank",
         "branch_model.exclusive_resources[0].claimed_by[0].args_match",
         _a_resource_of(claimed_by=[{"command": "a-command", "args_match": " "}])),
        ("a claiming command's pattern that does not compile",
         "branch_model.exclusive_resources[0].claimed_by[0].args_match",
         _a_resource_of(claimed_by=[{"command": "a-command", "args_match": "build("}])),
        ("forms that never claim, not a list",
         "branch_model.exclusive_resources[0].never_claims",
         _a_resource_of(claimed_by=[{"command": "a-command"}], never_claims="--status")),
        ("a form that never claims naming no command",
         "branch_model.exclusive_resources[0].never_claims[0].command",
         _a_resource_of(claimed_by=[{"command": "a-command"}],
                        never_claims=[{"args_match": "--status"}])),
        ("forms that never claim beside one pattern",
         "branch_model.exclusive_resources[0].never_claims",
         _a_resource_of(never_claims=[{"command": "a-command"}])),
        ("an exclusive entry stating no lifetime", "branch_model.exclusive_resources[0].ttl",
         _a_resource_of(ttl=None)),
        ("a lifetime of zero, which expires before the call it covers starts",
         "branch_model.exclusive_resources[0].ttl", _a_resource_of(ttl=0)),
        ("a wait of no seconds", "branch_model.exclusive_resources[0].wait_up_to",
         _a_resource_of(wait_up_to=0)),
        ("a wait written as a flag, which reads as one second",
         "branch_model.exclusive_resources[0].wait_up_to", _a_resource_of(wait_up_to=True)),
        ("a wait with no bound", "branch_model.exclusive_resources[0].wait_up_to",
         _a_resource_of(wait_up_to="wait")),
        ("a line kept for a resource nothing waits on",
         "branch_model.exclusive_resources[0].wait_holds_for",
         _a_resource_of(wait_holds_for=30)),
        ("a place in line given up between two of its waiter's readings",
         "branch_model.exclusive_resources[0].wait_holds_for",
         _a_resource_of(wait_up_to=60, wait_holds_for=WAIT_HOLDS_LEAST - 1)),
        ("a place in line outliving the lease it stands for",
         "branch_model.exclusive_resources[0].wait_holds_for",
         _a_resource_of(wait_up_to=60, wait_holds_for=100000)),
        ("a place in line held for a flag's worth of seconds",
         "branch_model.exclusive_resources[0].wait_holds_for",
         _a_resource_of(wait_up_to=60, wait_holds_for=True)),
        ("an end of background work outside its alternation",
         "branch_model.exclusive_resources[0].background_end",
         _a_resource_of(background_end="whenever")),
        ("a background probe nothing would read",
         "branch_model.exclusive_resources[0].background_probe",
         _a_resource_of(background_end="process", background_probe="a-command")),
        ("a background grace nothing would read",
         "branch_model.exclusive_resources[0].background_grace",
         _a_resource_of(background_grace=5)),
        ("an end by probe naming no probe",
         "branch_model.exclusive_resources[0].background_probe",
         _a_resource_of(background_end="probe", background_grace=5)),
        ("an end by a probe written blank",
         "branch_model.exclusive_resources[0].background_probe",
         _a_resource_of(background_end="probe", background_probe=" ", background_grace=5)),
        ("an end by probe with no grace",
         "branch_model.exclusive_resources[0].background_grace",
         _a_resource_of(background_end="probe", background_probe="a-command")),
        ("a background grace past the lease's own lifetime",
         "branch_model.exclusive_resources[0].background_grace",
         _a_resource_of(background_end="probe", background_probe="a-command",
                        background_grace=601)),
        ("a background grace written as a flag",
         "branch_model.exclusive_resources[0].background_grace",
         _a_resource_of(background_end="probe", background_probe="a-command",
                        background_grace=True)),
        ("a grace of zero", "branch_model.exclusive_resources[0].grace",
         _a_resource_of(grace=0)),
        ("a grace written as a flag", "branch_model.exclusive_resources[0].grace",
         _a_resource_of(grace=True)),
        ("a grace past the lease's own lifetime", "branch_model.exclusive_resources[0].grace",
         _a_resource_of(grace=601)),
        ("a grace with no probe to qualify", "branch_model.exclusive_resources[0].grace",
         _a_resource_of(grace=60, probe=None)),
        ("a probe limit the guard's own budget cannot hold",
         "branch_model.exclusive_resources[0].probe_timeout", _a_resource_of(probe_timeout=9)),
        ("a probe limit that is not a number",
         "branch_model.exclusive_resources[0].probe_timeout", _a_resource_of(probe_timeout="5s")),
        ("a probe limit with no probe to limit",
         "branch_model.exclusive_resources[0].probe_timeout",
         _a_resource_of(probe_timeout=5, probe=None)),
        ("a probe output form nothing reads",
         "branch_model.exclusive_resources[0].probe_prints", _a_resource_of(probe_prints="names")),
        ("a probe output form with no probe to print it",
         "branch_model.exclusive_resources[0].probe_prints",
         _a_resource_of(probe_prints="holders", probe=None)),
        ("standing holders marked on a probe that names none",
         "branch_model.exclusive_resources[0].standing",
         _a_resource_of(standing=["a-stack"])),
        ("standing holders written as one pattern rather than a list",
         "branch_model.exclusive_resources[0].standing",
         _a_resource_of(probe_prints="holders", standing="a-stack")),
        ("a standing mark that does not compile",
         "branch_model.exclusive_resources[0].standing[0]",
         _a_resource_of(probe_prints="holders", standing=["a-stack("])),
        ("a standing mark written blank, which marks nothing",
         "branch_model.exclusive_resources[0].standing[0]",
         _a_resource_of(probe_prints="holders", standing=[""])),
        ("a shared name written with a capital, which another project would miss",
         "branch_model.exclusive_resources[0].shared_as",
         _a_resource_of(shared_as="Docker", probe_reaches="machine")),
        ("a shared name written blank", "branch_model.exclusive_resources[0].shared_as",
         _a_resource_of(shared_as="", probe_reaches="machine")),
        ("a shared name that is no name", "branch_model.exclusive_resources[0].shared_as",
         _a_resource_of(shared_as=True, probe_reaches="machine")),
        ("two entries of one project sharing one name",
         "branch_model.exclusive_resources[1].shared_as", _two_sharing_one_name),
        ("a shared wait that keeps no line",
         "branch_model.exclusive_resources[0].wait_holds_for",
         _a_resource_of(shared_as="docker", probe_reaches="machine", wait_up_to=60)),
        ("a shared probe not saying whose holders it counts",
         "branch_model.exclusive_resources[0].probe_reaches",
         _a_resource_of(shared_as="docker")),
        ("a probe's reach outside its alternation",
         "branch_model.exclusive_resources[0].probe_reaches",
         _a_resource_of(shared_as="docker", probe_reaches="everything")),
        ("a probe's reach on a resource nobody shares",
         "branch_model.exclusive_resources[0].probe_reaches",
         _a_resource_of(probe_reaches="project")),
        ("a probe's reach with no probe",
         "branch_model.exclusive_resources[0].probe_reaches",
         _a_resource_of(shared_as="docker", probe=None, probe_reaches="project")),
        ("a probe written blank, which reads as a command and prints no count",
         "branch_model.exclusive_resources[0].probe", _a_resource_of(probe="   ")),
        ("a probe that is no command at all", "branch_model.exclusive_resources[0].probe",
         _a_resource_of(probe=["a-command-that-counts-them"])),
        ("a room command written blank, which reads as a command and answers nothing",
         "branch_model.exclusive_resources[0].room", _a_resource_of(room="  ", room_grace=60)),
        ("a room command that is no command at all", "branch_model.exclusive_resources[0].room",
         _a_resource_of(room=["a-command"], room_grace=60)),
        ("a room command with no grace, so two calls are admitted on one answer",
         "branch_model.exclusive_resources[0].room_grace", _a_resource_of(room="a-command")),
        ("a room grace of zero", "branch_model.exclusive_resources[0].room_grace",
         _a_resource_of(room="a-command", room_grace=0)),
        ("a room grace written as a flag", "branch_model.exclusive_resources[0].room_grace",
         _a_resource_of(room="a-command", room_grace=True)),
        ("a room grace past the lease's own lifetime",
         "branch_model.exclusive_resources[0].room_grace",
         _a_resource_of(room="a-command", room_grace=601)),
        ("a room grace with no room command to qualify",
         "branch_model.exclusive_resources[0].room_grace", _a_resource_of(room_grace=60)),
        ("a room limit with no room command to limit",
         "branch_model.exclusive_resources[0].room_timeout", _a_resource_of(room_timeout=5)),
        ("a room limit the guard's own budget cannot hold",
         "branch_model.exclusive_resources[0].room_timeout",
         _a_resource_of(room="a-command", room_grace=60, room_timeout=9)),
        ("a room limit that is not a number",
         "branch_model.exclusive_resources[0].room_timeout",
         _a_resource_of(room="a-command", room_grace=60, room_timeout="5s")),
        ("a place in line given up while its waiter asks about room",
         "branch_model.exclusive_resources[0].wait_holds_for",
         _a_resource_of(room="a-command", room_grace=60, wait_up_to=60,
                        wait_holds_for=WAIT_HOLDS_LEAST_ASKING_ROOM - 1)),
        ("a teardown written blank, which exits zero having taken nothing down",
         "branch_model.teardown", at("branch_model.teardown", "   ")),
        ("a teardown that is no command at all", "branch_model.teardown",
         at("branch_model.teardown", ["a-command"])),
        ("a resource check written blank, which reads every resource as down",
         "branch_model.resource_up", at("branch_model.resource_up", "   ")),
        ("a resource check that is no command at all", "branch_model.resource_up",
         at("branch_model.resource_up", ["a-command"])),
        ("a resource check stated where no tree is cut", "branch_model.resource_up",
         lambda _data: _with(
             _an_in_place_memory_project(), "branch_model.resource_up", "a-command")),
        ("a resource listing written blank, which reads every resource as having its tree",
         "branch_model.resources_running", at("branch_model.resources_running", "   ")),
        ("a resource listing that is no command at all", "branch_model.resources_running",
         at("branch_model.resources_running", ["a-command"])),
        ("a resource listing stated where no tree is cut", "branch_model.resources_running",
         lambda _data: _with(
             _an_in_place_memory_project(), "branch_model.resources_running", "a-command")),
        ("a stop written blank, which reads every stop as run", "branch_model.resource_stop",
         lambda data: _with(_with(data, "branch_model.resources_running", "a-listing"),
                            "branch_model.resource_stop", "   ")),
        ("a stop with no listing to name what it stops", "branch_model.resource_stop",
         at("branch_model.resource_stop", "a-command")),
        ("a leftover listing written blank, which reads every stack as leaving nothing",
         "branch_model.resource_left", at("branch_model.resource_left", "   ")),
        ("a leftover listing that is no command at all", "branch_model.resource_left",
         at("branch_model.resource_left", ["a-command"])),
        ("a leftover listing stated where no tree is cut", "branch_model.resource_left",
         lambda _data: _with(
             _an_in_place_memory_project(), "branch_model.resource_left", "a-command")),
        ("a removal written blank, which removes nothing and exits zero",
         "branch_model.resource_remove",
         lambda data: _stating_leftovers(data, resource_remove="   ")),
        ("a removal with no listing to name what it removes", "branch_model.resource_remove",
         lambda data: _stating_leftovers(data, resource_left=None, resource_kept=None)),
        ("a removal with nothing saying the stack is down", "branch_model.resource_remove",
         lambda data: _stating_leftovers(data, resource_up=None)),
        ("a kept list with no listing to read it against", "branch_model.resource_kept",
         lambda data: _stating_leftovers(data, resource_left=None, resource_remove=None)),
        ("a kept list that is not a list", "branch_model.resource_kept",
         lambda data: _stating_leftovers(data, resource_kept="a-name")),
        ("a kept entry that is not a block", "branch_model.resource_kept[0]",
         lambda data: _stating_leftovers(data, resource_kept=["a-name"])),
        ("a kept entry with a misspelt key", "branch_model.resource_kept[0].because",
         lambda data: _stating_leftovers(
             data, resource_kept=[{"matches": "a", "why": "b", "because": "c"}])),
        ("a kept entry naming nothing", "branch_model.resource_kept[0].matches",
         lambda data: _stating_leftovers(data, resource_kept=[{"matches": " ", "why": "b"}])),
        ("a kept entry giving no reason", "branch_model.resource_kept[0].why",
         lambda data: _stating_leftovers(data, resource_kept=[{"matches": "a"}])),
        ("a kept entry whose expression does not compile, which would keep nothing",
         "branch_model.resource_kept[0].matches",
         lambda data: _stating_leftovers(data, resource_kept=[{"matches": "(", "why": "b"}])),
        # ⚠️ Both of these refuse in the permissive direction, which is why each
        # has a plant of its own: a list written as one path exempts nothing and
        # an entry that names nothing exempts nothing, and in either case the
        # tree the key was written to protect is removed with the file in it.
        ("a regenerable set that is not a list", "branch_model.regenerable",
         at("branch_model.regenerable", "a-build-directory")),
        ("a regenerable entry that names no path", "branch_model.regenerable[0]",
         at("branch_model.regenerable", ["   "])),
        ("a regenerable entry that is not a path at all", "branch_model.regenerable[0]",
         at("branch_model.regenerable", [["a-build-directory"]])),
        ("a body-section list that is not a list", "body_sections",
         at("body_sections", "A section this project requires")),
        ("a body-section entry that is not a block", "body_sections[0]",
         at("body_sections", ["A section this project requires"])),
        ("a body section stating no heading", "body_sections[0].heading",
         _a_body_section_of(heading=None)),
        ("a body-section heading written blank", "body_sections[0].heading",
         _a_body_section_of(heading="   ")),
        ("a body-section heading that is no text at all", "body_sections[0].heading",
         _a_body_section_of(heading=["A section this project requires"])),
        ("a body section naming nothing that reads it", "body_sections[0].read_by",
         _a_body_section_of(read_by=None)),
        ("a body section whose reader is written blank", "body_sections[0].read_by",
         _a_body_section_of(read_by="  ")),
        ("a body section stating no answer for a change needing nothing",
         "body_sections[0].nothing_needed", _a_body_section_of(nothing_needed=None)),
        ("a nothing answer written blank, which no body can state",
         "body_sections[0].nothing_needed", _a_body_section_of(nothing_needed="  ")),
        ("two body-section entries under one heading", "body_sections[1].heading",
         _two_entries_under_one_heading),
        # ⛔ Absent and blank are two arms per key, which is the split the entry's
        # own fixture carries `_ABSENT` for: a step nobody placed is the project
        # that never looked, and one placed as nothing is a key somebody set
        # while stating nothing. Both refuse, and the first is the one § 20
        # requires the key against.
        ("a body section placing its step nowhere", "body_sections[0].when",
         _a_body_section_of(when=_ABSENT)),
        ("a step placed as nothing at all", "body_sections[0].when",
         _a_body_section_of(when=None)),
        # ⚠️ The word the item that asked for this key proposed, which is the
        # likeliest wrong value rather than an invented one: a spelling naming
        # the deploy's own script places the step against an act § 20 cannot see.
        ("a step placed outside the surface's alternation", "body_sections[0].when",
         _a_body_section_of(when="before_script")),
        ("a body section saying nobody answers its step", "body_sections[0].answered_by",
         _a_body_section_of(answered_by=_ABSENT)),
        ("an answerer written as nothing at all", "body_sections[0].answered_by",
         _a_body_section_of(answered_by=None)),
        ("an answerer outside the surface's alternation", "body_sections[0].answered_by",
         _a_body_section_of(answered_by="the deploy role")),
        # ⛔ The direction a reader is tempted to tolerate, § 33's rule for a
        # target's entry arriving here: a near-miss of `read_by` is a fact about
        # the section written exactly where somebody would expect it to be read.
        ("a body-section key § 20 declares nowhere", "body_sections[0].reads_by",
         _a_body_section_of(reads_by="whatever collects it out of the change")),
        # § 4.4's declared sections, one plant per arm.
        ("a declared-section list that is not a list", DECLARED,
         at(DECLARED, "A plan")),
        ("a declared section that is not a block", f"{DECLARED}[0]",
         at(DECLARED, ["A plan"])),
        ("a declared section stating no name", f"{DECLARED}[0].name",
         _a_declared_section_of(name=_ABSENT)),
        ("a declared section whose heading is blank", f"{DECLARED}[0].heading",
         _a_declared_section_of(heading="   ")),
        ("a declared section saying nothing of what fills it", f"{DECLARED}[0].fills",
         _a_declared_section_of(fills=_ABSENT)),
        ("a declared section stating no source", f"{DECLARED}[0].source",
         _a_declared_section_of(source=_ABSENT)),
        ("a source outside the surface's alternation", f"{DECLARED}[0].source",
         _a_declared_section_of(source="memory")),
        ("a declared section stating no requiredness", f"{DECLARED}[0].required",
         _a_declared_section_of(required=_ABSENT)),
        # ⛔ The permissive direction: a word read for its truth requires a
        # section its author wrote as optional.
        ("requiredness written as a word", f"{DECLARED}[0].required",
         _a_declared_section_of(required="no")),
        ("a declared section under a name the procedure owns", f"{DECLARED}[0].name",
         _a_declared_section_of(name="outcome")),
        ("a declared-section key § 4.4 declares nowhere", f"{DECLARED}[0].filled_by",
         _a_declared_section_of(filled_by="the filing role")),
        ("two declared sections under one name", f"{DECLARED}[1].name",
         _a_declared_section_of(second={"heading": "Another heading"})),
        ("two declared sections under one heading, cased apart", f"{DECLARED}[1].heading",
         _a_declared_section_of(second={"name": "another", "heading": "implementation PLAN"})),
        ("a declared section under a heading `sections` maps", f"{DECLARED}[0].heading",
         _a_declared_section_of(heading="What Is Wanted", mapped="What is wanted")),
        # § 3's duplicate mode and § 4.4's dated heading it writes under, one plant per arm.
        ("a duplicate mode outside the surface's alternation", "tracker.duplicate",
         at("tracker.duplicate", "merge")),
        ("an append mode stating no heading for its dated section", ADDENDUM,
         _an_append_mode(_ABSENT)),
        ("a dated-section heading with no date slot", ADDENDUM,
         _an_append_mode("Addendum")),
        ("a dated-section heading with two date slots", ADDENDUM,
         _an_append_mode("Addendum {date} ({date})")),
        ("a dated-section heading that is blank", ADDENDUM,
         _an_append_mode("   ")),
        ("a local check list that is not a list", "checks_local",
         at("checks_local", "a-local-command")),
        ("a local check entry that is not a block", "checks_local[0]",
         at("checks_local", ["a-local-command"])),
        ("a local check stating no command", "checks_local[0].command",
         _a_local_check_of(command=None)),
        ("a local check whose command is blank", "checks_local[0].command",
         _a_local_check_of(command="   ")),
        ("several commands in one local check rather than several entries",
         "checks_local[0].command", _a_local_check_of(command=["a-command"])),
        ("a local check stating nothing about what a pass proves",
         "checks_local[0].proves", _a_local_check_of(proves=None)),
        ("an invalidation written with nothing after it",
         "checks_local[0].invalidate", _a_local_check_of(invalidate=None)),
        ("an invalidation that is no command at all",
         "checks_local[0].invalidate", _a_local_check_of(invalidate=["a-command"])),
        # ⚠️ Labelled apart from § 16's two plants of the same shape, which they
        # otherwise read as a repeat of: one list is declared there and cited
        # here, and a refusal that stopped happening on one of the two would be
        # invisible in a run whose lines are identical.
        ("a local check's preconditions written as one string rather than a list",
         "checks_local[0].requires",
         _a_local_check_of(requires="a-daemon-the-command-does-not-check")),
        ("a local check's precondition entry that names nothing",
         "checks_local[0].requires[1]",
         _a_local_check_of(requires=["a-daemon-the-command-does-not-check", "  "])),
        ("a counting condition written with nothing after it",
         "checks_local[0].counts_when", _a_local_check_of(counts_when=None)),
        ("a counting condition written as an empty list",
         "checks_local[0].counts_when", _a_local_check_of(counts_when=[])),
        ("a counting condition one of whose patterns is blank",
         "checks_local[0].counts_when",
         _a_local_check_of(counts_when=["pull_request -> *", "  "])),
        ("a condition whose type clause is empty",
         "checks_local[0].counts_when",
         _a_local_check_of(counts_when="pull_request() -> *")),
        ("a condition stating a blank type, at the other end of one form",
         "checks_local[0].counts_when[1]",
         _a_local_check_of(counts_when=["push -> main",
                                        "pull_request(edited, ) -> *"])),
        ("a local check the host already runs", "checks_local[0].command",
         _collides_with_a_mirrored_command),
        # § 18. ⚠️ The requiredness of the first is the surface's marker and is
        # asserted with every other marked key; what is planted here is the shape
        # each value has to have once it is written.
        ("an exemption list that is not a list", "already_run.never_guard",
         at("already_run.never_guard", "a-mirrored-command")),
        ("an exemption naming no command", "already_run.never_guard[0]",
         at("already_run.never_guard", ["  "])),
        ("an escape written as a value rather than a name", "already_run.escape",
         at("already_run.escape", "a reason somebody typed")),
        ("an escape written blank", "already_run.escape",
         at("already_run.escape", "")),
        ("an operational probe written blank", "already_run.operational_when",
         at("already_run.operational_when", "   ")),
        ("a variable exemption written as one name rather than a list",
         "already_run.unguarded_when_set", at("already_run.unguarded_when_set", "A_VARIABLE")),
        ("a variable exemption written as an empty list",
         "already_run.unguarded_when_set", at("already_run.unguarded_when_set", [])),
        ("a variable exemption stating a value rather than a name",
         "already_run.unguarded_when_set[0]",
         at("already_run.unguarded_when_set", ["A_VARIABLE=a-value"])),
        ("a mirrored command's parts written as one string rather than a list",
         "host.checks[0].parts", _parts_planted("a-task-runner one-task")),
        ("a mirrored command's parts written as an empty list",
         "host.checks[0].parts", _parts_planted([])),
        ("a mirrored command's part that names nothing",
         "host.checks[0].parts[1]", _parts_planted(["a-task-runner one-task", "  "])),
        ("parts on an entry that mirrors no command",
         "host.checks[0].parts", _parts_planted(["a-task-runner one-task"], mirrors=False)),
        ("parts on an entry whose commands are its jobs",
         "host.checks[0].parts", _parts_beside_jobs),
        ("a job's part that names nothing",
         "host.checks[0].jobs[0].parts[0]", _a_jobs_blank_part),
        ("several commands in one `mirrors` rather than in its jobs",
         "host.checks[0].mirrors", _several_commands_in_one_mirrors),
        ("a mirrored command this reader cannot read", "host.checks[0].mirrors",
         _unreadable_mirrors),
        ("a host check list that is not a list", "host.checks",
         at("host.checks", "a-mirrored-command")),
        ("a host check entry that is not a block", "host.checks[0]",
         at("host.checks", ["a-mirrored-command"])),
        ("a collision with the command one job of a workflow mirrors",
         "checks_local[0].command", _collides_with_a_jobs_command),
        ("an entry mirroring both ways at once", "host.checks[0].jobs",
         _mirroring_both_ways),
        ("a job list that is not a list", "host.checks[0].jobs",
         _a_job_list_of("a-job")),
        ("a job list written blank", "host.checks[0].jobs", _a_job_list_of([])),
        ("a job entry that is not a block", "host.checks[0].jobs[0]",
         _a_job_list_of(["a-job"])),
        ("a job entry naming no job", "host.checks[0].jobs[0].job",
         _a_job_list_of([{"mirrors": "a-mirrored-command"}])),
        ("a job entry whose name is blank", "host.checks[0].jobs[0].job",
         _a_job_list_of([{"job": "  ", "mirrors": "a-mirrored-command"}])),
        ("a job entry mirroring nothing", "host.checks[0].jobs[0].mirrors",
         _a_job_list_of([{"job": "a-job"}])),
        ("a job's mirrored command this reader cannot read",
         "host.checks[0].jobs[0].mirrors",
         _a_job_list_of([{"job": "a-job", "mirrors": {"command": "a-command"}}])),
        ("a step written blank", f"host.checks[0].jobs[0].{STEP}",
         _a_job_list_of([{"job": "a-job", STEP: "  ", "mirrors": "a-mirrored-command"}])),
        ("a step written with nothing after it", f"host.checks[0].jobs[0].{STEP}",
         _a_job_list_of([{"job": "a-job", STEP: None, "mirrors": "a-mirrored-command"}])),
        ("a check name two steps state", f"host.checks[0].jobs[1].{STEP}",
         _a_job_list_of([
             {"job": "a-job", STEP: "One check", "mirrors": "a-mirrored-command"},
             {"job": "b-job", STEP: "One check", "mirrors": "a-second-command"}])),
        ("a check named as a workflow is", f"host.checks[0].jobs[0].{STEP}",
         at("host.checks", [
             {"workflow": "A group", "jobs": [
                 {"job": "a-job", STEP: "A run", "mirrors": "a-mirrored-command"}]},
             {"workflow": "A run", "mirrors": "a-second-command"}])),
        ("a shared job with a member that states no step", f"host.checks[0].jobs[1].{STEP}",
         _a_job_list_of([
             {"job": "a-job", STEP: "One check", "mirrors": "a-mirrored-command"},
             {"job": "a-job", "mirrors": "a-second-command"}])),
        ("a job of its own beside a shared one, stating no step", f"host.checks[0].jobs[1].{STEP}",
         _a_job_list_of([
             {"job": "a-job", STEP: "One check", "mirrors": "a-mirrored-command"},
             {"job": "b-job", "mirrors": "a-second-command"}])),
        ("a path filter beside a step", "host.checks[0].jobs[0].paths",
         _a_job_list_of([{"job": "a-job", STEP: "One check", "mirrors": "a-mirrored-command",
                          "paths": ["a-tree/**"]}])),
        ("a path filter written as one glob rather than a list",
         "host.checks[0].paths", _a_path_filter_of("a-tree/**")),
        ("a glob of a path filter written blank", "host.checks[0].paths[1]",
         _a_path_filter_of(["a-tree/**", "  "])),
        ("a path filter written as an empty list", "host.checks[0].paths",
         _a_path_filter_of([])),
        ("a path filter written with nothing after it", "host.checks[0].paths",
         _a_path_filter_of(None)),
        ("a job's path filter written as one glob", "host.checks[0].jobs[0].paths",
         _a_job_list_of([{"job": "a-job", "mirrors": "a-mirrored-command",
                          "paths": "a-tree/**"}])),
        ("a job's path filter written as an empty list",
         "host.checks[0].jobs[0].paths",
         _a_job_list_of([{"job": "a-job", "mirrors": "a-mirrored-command",
                          "paths": []}])),
        # § 2's excluding sense. ⛔ Every refusal above has its counterpart here,
        # because the two senses go through one list rule: a shape refused under
        # one key and admitted under the other would be the filter's own form
        # stated twice, which is what carrying the sense in the value's shape
        # exists to avoid.
        ("a filter mapping carrying a key § 2 does not state",
         "host.checks[0].paths", _a_path_filter_of({"ignoring": ["a-tree/**"]})),
        ("a filter mapping carrying the sense and a second key",
         "host.checks[0].paths",
         _a_path_filter_of({EXCLUDING: ["a-tree/**"], "watching": ["a-tree/**"]})),
        ("a filter mapping carrying no key at all", "host.checks[0].paths",
         _a_path_filter_of({})),
        # ⚠️ Two unknown keys of **different kinds**, which a mapping reaches
        # through YAML alone -- a bare `on:`, `yes:` or a numeral resolves to
        # something that is not a string. Measured by review as a stated refusal
        # arriving as a `TypeError` out of the loader instead.
        ("a filter mapping whose unknown keys are not all strings",
         "host.checks[0].paths",
         _a_path_filter_of(as_value({1: ["a-tree/**"], "ignoring": ["a-tree/**"]}))),
        ("an excluding filter written with nothing after it",
         "host.checks[0].paths.excluding", _a_path_filter_of({EXCLUDING: None})),
        ("an excluding filter written as an empty list",
         "host.checks[0].paths.excluding", _a_path_filter_of({EXCLUDING: []})),
        ("an excluding filter written as one glob rather than a list",
         "host.checks[0].paths.excluding",
         _a_path_filter_of({EXCLUDING: "a-tree/**"})),
        ("a glob of an excluding filter written blank",
         "host.checks[0].paths.excluding[1]",
         _a_path_filter_of({EXCLUDING: ["a-tree/**", "  "]})),
        ("a job's excluding filter written as an empty list",
         "host.checks[0].jobs[0].paths.excluding",
         _a_job_list_of([{"job": "a-job", "mirrors": "a-mirrored-command",
                          "paths": {EXCLUDING: []}}])),
        ("a job's filter mapping carrying a key § 2 does not state",
         "host.checks[0].jobs[0].paths",
         _a_job_list_of([{"job": "a-job", "mirrors": "a-mirrored-command",
                          "paths": {"ignoring": ["a-tree/**"]}}])),
        ("a trigger written with nothing after it", "host.checks[0].triggers",
         _a_trigger_of(None)),
        ("a trigger list written empty", "host.checks[0].triggers",
         _a_trigger_of([])),
        ("a trigger of a list written blank", "host.checks[0].triggers",
         _a_trigger_of(["pull_request -> main", "  "])),
        ("a type clause written empty", "host.checks[0].triggers",
         _a_trigger_of("pull_request() -> *")),
        ("a type clause written empty inside a list",
         "host.checks[0].triggers[1]",
         _a_trigger_of(["push -> main", "pull_request() -> *"])),
        ("a type written blank inside a clause", "host.checks[0].triggers",
         _a_trigger_of("pull_request(edited, ) -> *")),
        ("an entry naming no workflow", "host.checks[0].workflow",
         _an_entry_whose_workflow_is(None)),
        ("an entry whose workflow name is blank", "host.checks[0].workflow",
         _an_entry_whose_workflow_is("   ")),
        ("two entries keyed on one workflow name", "host.checks[1].workflow",
         _two_entries_keyed_on_one_workflow),
        ("one entry stated twice, verbatim", "host.checks[1].workflow",
         _one_entry_stated_twice),
        ("a mirrored command written with nothing after it",
         "host.checks[0].mirrors", _a_mirrors_of(None)),
        ("a `mirrors` written blank beside a job list", "host.checks[0].jobs",
         _mirroring_both_ways_one_blank),
        ("a carriers block that is not a block", "carriers", at("carriers", ["skill"])),
        ("a carrier outside the vocabulary", "carriers.day_log",
         at("carriers", {"day_log": "telepathy"})),
        ("a block written where keys belong", "day_log",
         at("day_log", "see tools/day_log.py")),
        ("a committed store that states no directory", "context.artifacts.committed",
         _committed_with_no_directory),
        ("a `committed` flag that is not a boolean", "context.artifacts.committed",
         at("context.artifacts.committed", "definitely not")),
        ("an in-tree store a tree's teardown would take", "context.artifacts.dir",
         _in_tree_and_uncommitted),
        ("a prose width that is not a count of columns", "language.prose_width",
         at("language.prose_width", "wide")),
        # § 8's item triple, one plant per arm.
        ("an item triple that is not a mapping", ITEM_AUDIENCE,
         _with_item_audience(replace="business")),
        ("an item triple stating a key § 8 does not", f"{ITEM_AUDIENCE}.tone",
         _with_item_audience(tone="plain")),
        ("an item triple with no register", f"{ITEM_AUDIENCE}.register",
         _with_item_audience(register=None)),
        ("an item triple with a blank audience", f"{ITEM_AUDIENCE}.audience",
         _with_item_audience(audience="  ")),
        ("an item triple in another language than the items", f"{ITEM_AUDIENCE}.language",
         _with_item_audience(language="a-language-no-item-is-written-in")),
        ("an exemption list that is not a list", f"{ITEM_AUDIENCE}.exempt",
         _with_item_audience(exempt="plan")),
        ("an exemption naming no section", f"{ITEM_AUDIENCE}.exempt[0]",
         _with_item_audience(exempt=["no-such-section"])),
        ("an exemption naming a section twice", f"{ITEM_AUDIENCE}.exempt[1]",
         _with_item_audience(exempt=["plan", "plan"])),
        ("a worktree model with nowhere to cut a tree", "branch_model.tree_dir",
         _cuts_trees_nowhere),
        # ⚠️ The block is written whole, § 40's record included: this plant is
        # about the command the carrier above it needs, and a block that dropped
        # the record would be refused for that instead -- which is the plant
        # passing on a rule it did not name.
        ("a `command` ordering with no command", "ordering.command",
         at("ordering", {
             "carrier": "command",
             "record": {"carrier": "none", "absent_reason": "planted"},
         })),
        ("a field-carried date with no field named", "work_item.due_date.field",
         at("work_item.due_date", {"carrier": "field"})),
        # § 4.6's branches. ⚠️ Each writes the facet whole rather than editing one
        # key of the fixture's own, so what the plant states is what the refusal
        # has to be about: a carrier's keys differ per carrier, and a plant that
        # left another carrier's keys standing could pass on a rule it did not name.
        ("a priority axis whose values are not a list",
         "work_item.priority.values",
         _a_priority_carried_as("label", label_prefix="P: ", values="High",
                                writer="procedure")),
        ("a priority value that names no tier",
         "work_item.priority.values[1]",
         _a_priority_carried_as("label", label_prefix="P: ", values=["High", "  "],
                                writer="procedure")),
        ("a priority axis repeating a tier, so two ranks hold one value",
         "work_item.priority.values",
         _a_priority_carried_as("label", label_prefix="P: ", values=["High", "High"],
                                writer="procedure")),
        ("a label-carried priority with no prefix to tell the axis by",
         "work_item.priority.label_prefix",
         _a_priority_carried_as("label", values=["High"], writer="procedure")),
        ("a field-carried priority with no field named",
         "work_item.priority.field",
         _a_priority_carried_as("field", values=["High"], writer="procedure")),
        ("a carried priority with nobody stated to write it",
         "work_item.priority.writer",
         _a_priority_carried_as("label", label_prefix="P: ", values=["High"])),
        ("a priority writer outside § 4.2's vocabulary",
         "work_item.priority.writer",
         _a_priority_carried_as("label", label_prefix="P: ", values=["High"],
                                writer="whoever asks")),
        ("a gate reading a queue the facet does not carry",
         "work_item.priority.carrier", _gates_on_a_queue_with_no_priority),
        # § 27's branches. ⚠️ The first two are the pair § 4.6's and § 4.7's
        # discriminators are, reaching a person rather than a tier or a
        # repository; the last three are the gate's own two rules and the
        # procedure marker, each of which is a way for a role to end up resolved
        # by asking who is running.
        ("a label-carried person with no prefix to tell the axis by",
         "people.label_prefix", _a_people_map_carried_as("label")),
        ("a field-carried person with no field named",
         "people.field", _a_people_map_carried_as("field")),
        ("a gate asking who holds a role where no map is carried",
         "people.carrier", _gates_on_a_role_with_no_map),
        # ⚠️ The index is computed from the fixture's own gate rather than
        # written, because the plant **appends**: a literal would name whichever
        # length the example happened to have, and an example that grows an entry
        # would redden this arm for a reason with nothing to do with the rule.
        ("a gate asking who holds a role and naming no role",
         f"readiness[{len(as_list(_a_valid_example().get('readiness')))}].role",
         _gates_on_a_role_it_does_not_name),
        ("a project configuring a role to be resolved by who is running",
         "people.current_user", _resolves_a_role_by_asking_who_is_running),
        # § 30's branches. ⛔ Each writes `classes` whole rather than editing the
        # fixture's own entry, for § 4.6's reason one facet over: a class's keys
        # differ per class, and a plant that left another entry standing could
        # pass on a rule it did not name. ⚠️ The entry index is `[0]` throughout
        # for the same reason -- the list is replaced, so the position is the
        # plant's own and not whatever the example happened to carry.
        ("an exempt class list written as one name rather than a list",
         "loop_exempt.classes", at("loop_exempt.classes", "documentation")),
        ("an exempt class that is not a block at all",
         "loop_exempt.classes[0]", _an_exempt_class_of(None)),
        ("an exempt class with no name for a run report to state",
         "loop_exempt.classes[0].name",
         _an_exempt_class_of({"paths": ["docs/*"]})),
        ("an exempt class whose name is blank",
         "loop_exempt.classes[0].name",
         _an_exempt_class_of({"name": "   ", "paths": ["docs/*"]})),
        ("two exempt classes under one name",
         "loop_exempt.classes[1].name",
         _an_exempt_class_of(
             {"name": "prose", "paths": ["docs/*"]},
             {"name": "prose", "kinds": ["tooling"]},
         )),
        # ⛔ The branch that switches the whole loop off while reading as a
        # narrowing: `paths` is matched against every changed path, so a class
        # stating neither facet meets that vacuously for any change at all.
        ("an exempt class stating neither facet, so every change matches it",
         "loop_exempt.classes[0]", _an_exempt_class_of({"name": "everything"})),
        ("an exempt class whose paths are not a list",
         "loop_exempt.classes[0].paths",
         _an_exempt_class_of({"name": "prose", "paths": "docs/*"})),
        ("an exempt class whose path list is empty, constraining nothing",
         "loop_exempt.classes[0].paths",
         _an_exempt_class_of({"name": "prose", "paths": []})),
        ("an exempt glob that is blank, and so matches nothing",
         "loop_exempt.classes[0].paths[1]",
         _an_exempt_class_of({"name": "prose", "paths": ["docs/*", "  "]})),
        # ⛔ § 30's own refusal rather than a tolerance: `*` already crosses a
        # directory separator here, so this form is one spelling read two ways.
        ("an exempt glob written with the crossing form the rule does not have",
         "loop_exempt.classes[0].paths[0]",
         _an_exempt_class_of({"name": "prose", "paths": ["docs/**/*.md"]})),
        ("an exempt class whose kind list is empty",
         "loop_exempt.classes[0].kinds",
         _an_exempt_class_of({"name": "prose", "kinds": []})),
        ("an exempt class naming a kind outside the published set",
         "loop_exempt.classes[0].kinds[1]",
         _an_exempt_class_of(
             {"name": "prose", "kinds": ["documentation", "behavioural"]}
         )),
        # ⛔ The glob that matches every path, which is the stating-neither-facet
        # refusal above wearing a facet. Found by review: of the three spellings
        # of *exempt everything*, two were refused and the shortest one was not --
        # while the `**` refusal's own message coaches an author toward it.
        ("an exempt glob that is a bare star, so the class exempts everything",
         "loop_exempt.classes[0].paths[0]",
         _an_exempt_class_of({"name": "everything", "paths": ["*"]})),
        ("and a bare star among real globs, which is the same class",
         "loop_exempt.classes[0].paths[1]",
         _an_exempt_class_of({"name": "prose", "paths": ["docs/*", " * "]})),
        # ⛔ A name this reader would otherwise have had to trim, which it may not:
        # the name is what a run report prints. Found by review -- the blankness
        # test strips, so two names differing only in a space passed it and
        # arrived in one report as the same word twice.
        ("an exempt class name carrying surrounding whitespace",
         "loop_exempt.classes[0].name",
         _an_exempt_class_of({"name": "prose ", "paths": ["docs/*"]})),
        # ⛔ § 30's facet against § 23's third, which is the one pair that exempts
        # a change from every role and leaves nothing to commit it. Found by
        # review, which loaded it and got an `exempt` verdict for such a change.
        ("a project exempting a class while running no commit third",
         "loop_exempt.classes", _exempts_with_nothing_to_commit),
        ("an exempt destination written empty rather than left null",
         "loop_exempt.destination", at("loop_exempt.destination", "   ")),
        # ⛔ The procedure markers, one plant each: these are the two spellings a
        # project would reach for to key the exemption on the diff, and the rule
        # that matters is in `exempt_for`'s signature rather than here -- which is
        # why the arms below assert the size axis on behaviour as well.
        ("a project keying the exemption on a line ceiling",
         "loop_exempt.max_lines", at("loop_exempt.max_lines", 10)),
        ("a project keying the exemption on how much the diff changed",
         "loop_exempt.lines_changed", at("loop_exempt.lines_changed", 10)),
        ("a judged set written as one tree rather than a list",
         "e2e_register.judged", _an_e2e_register_with(judged="a-judged-tree")),
        ("a judged entry that is not a tree at all",
         "e2e_register.judged[0]", _an_e2e_register_with(judged=[None])),
        ("a judged entry that is blank, and so matches every path",
         "e2e_register.judged[1]",
         _an_e2e_register_with(judged=["a-judged-tree", "   "])),
        ("a case glob of a shape that matches nothing",
         "e2e_register.cases", _an_e2e_register_with(cases=["*"])),
        ("a covered-trees column named by something other than one header",
         "e2e_register.covers", _an_e2e_register_with(covers=["covers"])),
        ("a declaration that is no command at all",
         "executed.declares", _an_executed_with(declares=["a-command"])),
        ("a report command written blank",
         "executed.reports", _an_executed_with(reports="   ")),
        ("a floor above the one § 16 judges, which is a coverage threshold",
         "executed.min", _an_executed_with(min=40)),
        ("a floor written as a boolean, which compares equal to the floor",
         "executed.min", _an_executed_with(min=True)),
        ("preconditions written as one string rather than a list",
         "executed.requires",
         _an_executed_with(requires="a-store-the-run-creates")),
        ("a precondition entry that names nothing",
         "executed.requires[1]",
         _an_executed_with(requires=["a-store-the-run-creates", "  "])),
        ("a floor written as something merely equal to one",
         "executed.min", _an_executed_with(min=1.0)),
        ("a floor stated beside the carrier that judges nothing",
         "executed.min", _an_absent_executed_with(min=40)),
        ("a command stated beside the carrier that runs none",
         "executed.declares", _an_absent_executed_with(declares="a-command")),
        ("a precondition stated beside the carrier that names none",
         "executed.requires", _an_absent_executed_with(requires=["a-store"])),
        # §§ 15 and 16 against § 2's list: an entry whose command answers about a
        # subject the project says it has none of. ⛔ One plant per facet rather
        # than one for the rule: both refuse on `host.checks`, so the key these
        # arms compare is no evidence about which carrier matched, and a single
        # plant would leave the other one's spelling asserted by nothing. ⚠️ What
        # the key cannot assert either is that the message names the facet and the
        # entry, which § 15 requires of the refusal -- the arm for that is in
        # `self_test` beside the permitted half. ⚠️ And the `--self-testing` plant
        # is the flag read as a substring: that word parses as no flag either
        # script has, so a loose test would exempt a command running the plain
        # check.
        # ⚠️ Each command is composed from the map rather than written out, so a
        # plant and the rule it is written for cannot name two different files:
        # spelled here as literals, a script renamed with the map left behind
        # kept every one of these green while the rule matched nothing. The arm
        # that catches the rename itself is in `self_test`.
        ("a check mirroring the register carrier beside its stated absence",
         "host.checks",
         _an_absence_mirroring(
             "e2e_register",
             f"python3 a-root/{CARRIER_DIR}/"
             f"{ABSENT_FACET_CARRIERS['e2e_register']}")),
        ("a check mirroring the count carrier beside its stated absence",
         "host.checks",
         _an_absence_mirroring(
             "executed",
             f"python3 a-root/{CARRIER_DIR}/"
             f"{ABSENT_FACET_CARRIERS['executed']}")),
        ("the asserting flag written as a prefix of another word",
         "host.checks",
         _an_absence_mirroring(
             "executed",
             f"python3 a-root/{CARRIER_DIR}/"
             f"{ABSENT_FACET_CARRIERS['executed']} "
             f"{ASSERTS_ITSELF}ing")),
        # ⛔ The two spellings that put the path inside quotation marks, each
        # measured by review as running the plain carrier and loading clean: the
        # trailing mark left no word ending in the file name, so the rule reached
        # neither. ⚠️ The second is the one § 1's `invoke` form produces, which is
        # why holding the run spelling as well as the written one is not enough on
        # its own.
        ("the carrier's path written inside quotation marks",
         "host.checks",
         _an_absence_mirroring(
             "executed",
             f'python3 "a-root/{CARRIER_DIR}/'
             f'{ABSENT_FACET_CARRIERS["executed"]}"')),
        ("the carrier run through a shell wrapping its command",
         "host.checks",
         _an_absence_mirroring(
             "executed",
             f"sh -c 'python3 a-root/{CARRIER_DIR}/"
             f"{ABSENT_FACET_CARRIERS['executed']}'")),
        # ⛔ The one spelling that cannot say which file it means, held in the
        # fail-closed direction § 2 states for these two facets: a bare file name
        # with no directory beside it.
        ("the carrier named with no directory to say which file it is",
         "host.checks",
         _an_absence_mirroring(
             "executed", f"python3 {ABSENT_FACET_CARRIERS['executed']}")),
        # ⛔ The shell punctuation that touches the path, each measured by review
        # as running the plain carrier and loading clean on a plain whitespace
        # split -- and the chain, where the flag was read out of a command that
        # was not the carrier's at all. ⚠️ Spelled apart rather than as one plant,
        # because `_segments` has to both break the string and keep each call's
        # own words together, and a single arm would leave one of the two halves
        # asserted by nothing.
        ("the carrier chained ahead of another command",
         "host.checks",
         _an_absence_mirroring(
             "executed",
             f"python3 a-root/{CARRIER_DIR}/"
             f"{ABSENT_FACET_CARRIERS['executed']}; echo done")),
        ("the carrier with its output redirected",
         "host.checks",
         _an_absence_mirroring(
             "executed",
             f"python3 a-root/{CARRIER_DIR}/"
             f"{ABSENT_FACET_CARRIERS['executed']}>out.txt")),
        ("the carrier wrapped in a subshell",
         "host.checks",
         _an_absence_mirroring(
             "executed",
             f"(python3 a-root/{CARRIER_DIR}/"
             f"{ABSENT_FACET_CARRIERS['executed']})")),
        ("the asserting flag carried by another command of a chain",
         "host.checks",
         _an_absence_mirroring(
             "executed",
             f"echo {ASSERTS_ITSELF} && python3 a-root/{CARRIER_DIR}/"
             f"{ABSENT_FACET_CARRIERS['executed']}")),
        # ⚠️ Two spellings that reach the same file without naming its path: the
        # module form, and the name cased differently on a filesystem that does
        # not distinguish it.
        ("the carrier run as a module rather than as a path",
         "host.checks",
         _an_absence_mirroring(
             "executed", f"python3 -m {ABSENT_FACET_CARRIERS['executed'][:-3]}")),
        ("the carrier's name written with a capital",
         "host.checks",
         _an_absence_mirroring(
             "executed",
             f"python3 a-root/{CARRIER_DIR}/"
             f"{ABSENT_FACET_CARRIERS['executed'].capitalize()}")),
        # § 31's entries. ⚠️ Every one of these refusals is in the permissive
        # direction, which is what makes the set worth its length: each would
        # otherwise leave a reader reporting a suite as stated while nothing
        # could read it, and a suite nothing reads is a tier that reports nothing
        # being read as green — the failure the facet exists to prevent, arriving
        # through the facet.
        ("a suite list written as one suite rather than a list",
         "test_tiers.tiers", _a_test_tiers_block(tiers="a-suite")),
        ("a carried facet with no suite under it",
         "test_tiers.tiers", _a_test_tiers_block(tiers=[])),
        ("a suite that is not a block", "test_tiers.tiers[0]",
         _a_test_tiers_block(tiers=["a-suite"])),
        # ⛔ The unknown-key arm, which has nothing on the surface to be read off:
        # a member of a list sits at no path a marker can reach (§ 17), so a key
        # nobody reads would otherwise load clean.
        ("a key beside the ones a suite carries",
         "test_tiers.tiers[0].a-key-no-suite-carries",
         _a_test_tiers_block(**{"a-key-no-suite-carries": "a value"})),
        ("a suite classified under no tier", "test_tiers.tiers[0].tier",
         _a_test_tiers_block(tier=_DROP)),
        ("a tier outside the surface's alternation", "test_tiers.tiers[0].tier",
         _a_test_tiers_block(tier="smoke")),
        ("a suite saying nothing about what it needs",
         "test_tiers.tiers[0].needs", _a_test_tiers_block(needs=_DROP)),
        ("needs written as one need rather than a list",
         "test_tiers.tiers[0].needs", _a_test_tiers_block(needs="dependency")),
        # ⛔ Planted with the retired word on purpose: it is the value the item
        # this facet ships offered, so it is the one an adopter reading that item
        # would write, and the arm that refuses it is the measurement landing.
        ("the retired binary written as a need",
         "test_tiers.tiers[0].needs[0]",
         _a_test_tiers_block(needs=["host_runnable"])),
        ("a need stated twice", "test_tiers.tiers[0].needs",
         _a_test_tiers_block(needs=["dependency", "dependency"])),
        ("a tier whose needs contradict its own name",
         "test_tiers.tiers[0].needs",
         _a_test_tiers_block(tier="end_to_end")),
        ("a suite that needs something classified under the tier that needs nothing",
         "test_tiers.tiers[0].needs", _a_test_tiers_block(tier="unit")),
        # § 31's person-judged tier, one plant per refused key. ⚠️ `started` is
        # dropped from the second and third, or the first arm of the loop refuses
        # and the other two are asserted by nothing.
        ("a person-judged suite stating how it is started",
         "test_tiers.tiers[0].started",
         _a_test_tiers_block(tier="acceptance", needs=["deploy"],
                             stood_up_by=_DROP)),
        ("a person-judged suite reading a host run for its verdict",
         "test_tiers.tiers[0].workflow",
         _a_test_tiers_block(tier="acceptance", needs=["deploy"],
                             stood_up_by=_DROP, started=_DROP, workflow=_SAME)),
        ("a person-judged suite reading a command for its verdict",
         "test_tiers.tiers[0].command",
         _a_test_tiers_block(tier="acceptance", needs=["deploy"],
                             stood_up_by=_DROP, started=_DROP,
                             command="a-command")),
        # ⛔ And the derivation's second column held to existing, which is what
        # makes it a rail rather than a sentence: the example these plants break
        # asks nobody, so a person-judged suite in it is a tier no act answers.
        ("a person-judged suite on a project whose done list asks nobody",
         "test_tiers.tiers[0].tier",
         _a_test_tiers_block(tier="acceptance", needs=["deploy"],
                             stood_up_by=_DROP, started=_DROP)),
        ("a suite with a dependency and nobody standing it up",
         "test_tiers.tiers[0].stood_up_by",
         _a_test_tiers_block(stood_up_by=_DROP)),
        ("a stander-up outside the surface's alternation",
         "test_tiers.tiers[0].stood_up_by",
         _a_test_tiers_block(stood_up_by="somebody")),
        ("a stander-up named for a dependency the suite does not need",
         "test_tiers.tiers[0].stood_up_by",
         _a_test_tiers_block(tier="end_to_end", needs=["deploy"])),
        ("a suite saying nothing about how its cases are chosen",
         "test_tiers.tiers[0].selects", _a_test_tiers_block(selects=_DROP)),
        ("a criterion written blank, which a report would print as nothing",
         "test_tiers.tiers[0].selects", _a_test_tiers_block(selects="   ")),
        ("a holder written blank, which reads as a criterion that is held",
         "test_tiers.tiers[0].selection_held_by",
         _a_test_tiers_block(selection_held_by="   ")),
        # § 56's `at_release`, each arm a release run nothing could perform.
        ("a release's runs written as no mapping",
         "test_tiers.at_release", _an_at_release("integration")),
        ("a release's runs naming a key § 56 does not state",
         "test_tiers.at_release", _an_at_release({"smoke": "integration", "every": True})),
        ("a release's item tests written as a word",
         "test_tiers.at_release.item_tests", _an_at_release({"item_tests": "yes"})),
        ("a smoke tier no suite is classified under",
         "test_tiers.at_release.smoke", _an_at_release({"smoke": "end_to_end"})),
        ("a release's item tests beside the stated absence",
         "test_tiers.at_release.item_tests",
         _at_release_beside_the_absence({"item_tests": True})),
        ("a smoke tier beside the stated absence",
         "test_tiers.at_release.smoke",
         _at_release_beside_the_absence({"no_tests": "a reason", "smoke": "unit"})),
        ("a full suite beside the statement that there are no tests",
         "test_tiers.at_release",
         _an_at_release({"full_suite": [{"tier": "integration"}], "no_tests": "a reason"})),
        ("the absence of tests with no reason",
         "test_tiers.at_release.no_tests", _at_release_beside_the_absence({"no_tests": "  "})),
        ("the absence of tests beside a suite that is one",
         "test_tiers.at_release.no_tests", _an_at_release({"no_tests": "a reason"})),
        ("an empty full suite",
         "test_tiers.at_release.full_suite", _an_at_release({"full_suite": []})),
        ("a full suite entry naming no suite",
         "test_tiers.at_release.full_suite[0]", _an_at_release({"full_suite": [{}]})),
        ("a full suite entry naming two",
         "test_tiers.at_release.full_suite[0]",
         _an_at_release({"full_suite": [{"tier": "integration", "command": "a-check"}]})),
        ("a full suite entry under a key § 56 does not state",
         "test_tiers.at_release.full_suite[0]",
         _an_at_release({"full_suite": [{"suite": "integration"}]})),
        ("a full suite entry naming a workflow no host check states",
         "test_tiers.at_release.full_suite[0].workflow",
         _at_release_beside_the_absence({"full_suite": [{"workflow": "nobody runs this"}]})),
        ("a full suite entry naming a check no step states",
         "test_tiers.at_release.full_suite[0].check",
         _with_a_shared_job(_at_release_beside_the_absence(
             {"full_suite": [{"check": "nobody runs this"}]}))),
        ("a full suite entry naming a workflow as a check",
         "test_tiers.at_release.full_suite[0].check",
         _with_a_mirrored_suite(_at_release_beside_the_absence(
             {"full_suite": [{"check": "A planted suite"}]}))),
        ("a full suite entry naming a workflow whose job several checks share",
         "test_tiers.at_release.full_suite[0].workflow",
         _with_a_shared_job(_at_release_beside_the_absence(
             {"full_suite": [{"workflow": "A planted group"}]}))),
        ("a full suite listing one check twice",
         "test_tiers.at_release.full_suite[1].check",
         _with_a_shared_job(_at_release_beside_the_absence(
             {"full_suite": [{"check": "Planted one"}, {"check": "Planted one"}]}))),
        ("a suite whose verdict is a workflow several checks share",
         "test_tiers.tiers[0].workflow",
         _with_a_shared_job(_a_unit_suite(workflow="A planted group"))),
        ("a full suite entry naming a command no local check states",
         "test_tiers.at_release.full_suite[0].command",
         _at_release_beside_the_absence({"full_suite": [{"command": "nobody-runs-this"}]})),
        ("a full suite entry naming a tier with no suite",
         "test_tiers.at_release.full_suite[0].tier",
         _at_release_beside_the_absence({"full_suite": [{"tier": "unit"}]})),
        ("a full suite entry naming the person-judged tier",
         "test_tiers.at_release.full_suite[0].tier",
         _an_at_release({"full_suite": [{"tier": PERSON_JUDGED_TIER}]})),
        ("a full suite listing one suite twice",
         "test_tiers.at_release.full_suite[1].tier",
         _an_at_release({"full_suite": [{"tier": "integration"}, {"tier": "integration"}]})),
        ("a full suite listing a tier and a suite of it",
         "test_tiers.at_release.full_suite[1].workflow",
         _with_a_mirrored_suite(_an_at_release(
             {"full_suite": [{"tier": "integration"}, {"workflow": "A planted suite"}]},
             workflow="A planted suite"))),
        ("a full suite listing one workflow twice",
         "test_tiers.at_release.full_suite[1].workflow",
         _with_a_mirrored_suite(_at_release_beside_the_absence(
             {"full_suite": [{"workflow": "A planted suite"}, {"workflow": "A planted suite"}]}))),
        ("a full suite leaving out a suite the project states",
         "test_tiers.at_release.full_suite",
         _with_a_mirrored_suite(_an_at_release(
             {"full_suite": [{"workflow": "A planted suite"}]}))),
        ("an affected-tests command that is no mapping",
         "test_tiers.tiers[0].affected", _a_unit_suite(affected="a-runner")),
        ("an affected block with no command",
         "test_tiers.tiers[0].affected.command", _a_unit_suite(affected={})),
        ("an affected-tests command written blank",
         "test_tiers.tiers[0].affected.command", _a_unit_suite(affected={"command": "  "})),
        ("an affected block carrying a key § 31 does not state",
         "test_tiers.tiers[0].affected",
         _a_unit_suite(affected={"command": "a-runner --affected", "base": "main"})),
        ("an affected-tests command in a command root nothing declares",
         "test_tiers.tiers[0].affected.command_root",
         _a_unit_suite(affected={"command": "a-runner --affected",
                                 "command_root": "a-root-nothing-declares"})),
        ("an affected-tests command on the tier that needs a deploy",
         "test_tiers.tiers[0].affected",
         _a_test_tiers_block(tier="end_to_end", needs=["deploy"], stood_up_by=_DROP,
                             affected={"command": "a-runner --affected"})),
        ("an affected-tests command on the person-judged tier",
         "test_tiers.tiers[0].affected",
         _a_test_tiers_block(tier="acceptance", needs=["deploy"], stood_up_by=_DROP,
                             started=_DROP, affected={"command": "a-runner --affected"})),
        ("an affected-tests command the host mirrors whole",
         "test_tiers.tiers[0].affected.command",
         _with_a_mirrored_suite(_a_unit_suite(affected={"command": "a-planted-runner  whole"}))),
        ("an affected-tests command the host mirrors whole, its output redirected",
         "test_tiers.tiers[0].affected.command",
         _with_a_mirrored_suite(_a_unit_suite(
             affected={"command": "A=1 a-planted-runner whole 2>&1"}))),
        ("an affected-tests command joined to one the host mirrors whole",
         "test_tiers.tiers[0].affected.command",
         _with_a_mirrored_suite(_a_unit_suite(
             affected={"command": "a-planted-runner whole && a-planted-runner --affected"}))),
        ("an affected-tests command running one the host mirrors in a substitution",
         "test_tiers.tiers[0].affected.command",
         _with_a_mirrored_suite(_a_unit_suite(
             affected={"command": "echo $(a-planted-runner whole)"}))),
        ("an affected-tests command that is a part of one the host mirrors",
         "test_tiers.tiers[0].affected.command",
         _with_a_mirrored_suite(_a_unit_suite(affected={"command": "a-planted-runner part"}),
                                parts=["a-planted-runner part"])),
        ("the whole-suite setting written as a word",
         "test_tiers.full_suite_locally",
         _with_full_suite(_a_unit_suite(), "yes")),
        ("the whole-suite setting on beside the stated absence",
         "test_tiers.full_suite_locally",
         _an_absent_test_tiers_block(full_suite_locally=True)),
        ("the setting for remote end-to-end runs written as a word",
         "test_tiers.remote_end_to_end",
         _with_remote_end_to_end(_a_unit_suite(), "yes")),
        ("remote end-to-end runs on beside the stated absence",
         "test_tiers.remote_end_to_end",
         _an_absent_test_tiers_block(remote_end_to_end=True)),
        ("a suite's word that it starts its own copy, written as a word",
         "test_tiers.tiers[0].starts_copy",
         _a_test_tiers_block(tier="end_to_end", needs=["deploy"], stood_up_by=_DROP,
                             named={"cases": "e2e/*.py", "command": "a-runner"},
                             starts_copy="yes")),
        ("a suite of another tier saying it starts its own copy",
         "test_tiers.tiers[0].starts_copy",
         _a_test_tiers_block(starts_copy=True)),
        ("a person-judged suite saying it starts its own copy",
         "test_tiers.tiers[0].starts_copy",
         _a_test_tiers_block(tier="acceptance", needs=["deploy"], stood_up_by=_DROP,
                             started=_DROP, starts_copy=True)),
        ("a suite saying its command starts the copy, with no command",
         "test_tiers.tiers[0].starts_copy",
         _a_test_tiers_block(tier="end_to_end", needs=["deploy"], stood_up_by=_DROP,
                             starts_copy=True)),
        *((f"a smoke set {label}", f"test_tiers.tiers[0].smoke_scenarios{at}",
           _a_test_tiers_block(tier="end_to_end", needs=["deploy"], stood_up_by=_DROP,
                               named={"cases": "e2e/*.py", "command": "a-runner"},
                               smoke_scenarios=as_value(stated)))
          for label, at, stated in (
              ("written as a word", "", "e2e/a.py"),
              ("naming no scenario", "", []),
              ("holding a blank entry", "[1]", ["e2e/a.py", " "]),
              ("naming one scenario twice", "[1]", ["e2e/a.py", "e2e/a.py"]),
              ("naming a path outside the repository", "[0]", ["../a.py"]),
              ("naming a file with an empty id", "[0]", ["e2e/a.py::"]),
              ("naming a file the suite does not hold", "[0]", ["other/a.py"]))),
        ("a suite of another tier with a smoke set",
         "test_tiers.tiers[0].smoke_scenarios",
         _a_test_tiers_block(smoke_scenarios=["e2e/a.py"])),
        ("a person-judged suite with a smoke set",
         "test_tiers.tiers[0].smoke_scenarios",
         _a_test_tiers_block(tier="acceptance", needs=["deploy"], stood_up_by=_DROP,
                             started=_DROP, smoke_scenarios=["e2e/a.py"])),
        # § 55's `named`, each arm a statement nothing could perform.
        ("a way of running named tests that is no mapping",
         "test_tiers.tiers[0].named",
         _a_test_tiers_block(named="pytest")),
        ("a way of running named tests with no command",
         "test_tiers.tiers[0].named.command",
         _a_test_tiers_block(named={"cases": "tests/*.py"})),
        ("a way of running named tests whose glob is blank",
         "test_tiers.tiers[0].named.cases",
         _a_test_tiers_block(named={"cases": "  ", "command": "pytest"})),
        ("a way of running named tests carrying a key § 55 does not state",
         "test_tiers.tiers[0].named",
         _a_test_tiers_block(named={"cases": "tests/*.py", "command": "pytest",
                                    "timeout": "60"})),
        ("a way of running named tests on the person-judged tier",
         "test_tiers.tiers[0].named",
         _a_test_tiers_block(tier="acceptance", needs=["deploy"], stood_up_by=_DROP,
                             started=_DROP, named={"cases": "tests/*.py",
                                                   "command": "pytest"})),
        ("refused targets written as one target rather than a list",
         "test_tiers.tiers[0].refused_on",
         _a_test_tiers_block(refused_on="a-target")),
        # ⚠️ The first member is the sentinel rather than a literal, so the plant
        # reaches **position 1**: written as a name nothing deploys to it would
        # redden at position 0 on the § 33 agreement rule below, under the same
        # key and asserting the other arm.
        ("a refused target that names nothing",
         "test_tiers.tiers[0].refused_on[1]",
         _a_test_tiers_block(refused_on=[_SAME, "  "])),
        ("a tier refused on a target nothing deploys to",
         "test_tiers.tiers[0].refused_on[0]",
         _a_test_tiers_block(refused_on=["a-target-nothing-deploys-to"])),
        ("a suite whose verdict is stated twice, one way each",
         "test_tiers.tiers[0].command",
         _a_test_tiers_block(workflow=_SAME, command="a-command")),
        ("a workflow no host check states", "test_tiers.tiers[0].workflow",
         _a_test_tiers_block(workflow="A workflow nothing mirrors")),
        ("a command no local check states", "test_tiers.tiers[0].command",
         _a_test_tiers_block(command="a-command-nothing-states")),
        ("two suites answered by one verdict", "test_tiers.tiers[1].workflow",
         _two_suites_naming_one_verdict),
        ("two suites under one tier that nothing tells apart",
         "test_tiers.tiers[1].tier", _two_suites_under_one_tier_with_no_verdict),
        ("a suite saying nothing about whether it starts itself",
         "test_tiers.tiers[0].started", _a_test_tiers_block(started=_DROP)),
        ("a start outside the surface's alternation",
         "test_tiers.tiers[0].started", _a_test_tiers_block(started="nightly")),
        # ⛔ Before the opt-in arm below, and the order is the rule: with two
        # values in the alternation, `asked` beside a workflow satisfies both
        # arms, so written the other way round this plant would redden on the
        # missing command and the workflow rule would be unreachable.
        ("an opt-in suite whose verdict is a run the host starts itself",
         "test_tiers.tiers[0].started",
         _a_test_tiers_block(started="asked", workflow=_SAME)),
        ("an opt-in suite with no command of its own to be asked about",
         "test_tiers.tiers[0].command", _a_test_tiers_block(started="asked")),
        ("an opt-in suite on a project that denies nothing",
         "test_tiers.tiers[0].started", _an_opt_in_suite_with_nothing_denied),
        ("a count configured for a tier no suite claims",
         "test_tiers.tiers", _a_count_configured_for_a_tier_the_list_denies),
        # ⛔ Keyed on `carrier` and not on `tiers`, which is the fix this plant
        # holds: a configuration stating the absence carries no `tiers` path, and
        # the arm above refuses one written there — so a refusal naming it sent
        # the reader to a key they may not write and a remedy this function
        # rejects. ⚠️ `_refused` compares the key and never checks the path
        # exists, so nothing but this expectation holds it.
        ("a count configured beside the carrier that claims no tier at all",
         "test_tiers.carrier", _a_count_configured_beside_a_stated_absence),
        # ⛔ The narrowed exemption's red side. The person-judged tier is exempt
        # from the sourceless-collision rule because the remedy that rule names
        # is refused on it — but exempting it outright let two byte-identical
        # entries load, which is the one-entry-written-twice state the rule is
        # about. Its criterion is the discriminator, so a repeat of that is
        # refused instead.
        ("two person-judged suites stating one criterion",
         "test_tiers.tiers[1].selects", _two_person_judged_suites_alike),
        ("a suite stated beside the carrier that names none",
         "test_tiers.tiers", _an_absent_test_tiers_block(tiers=[])),
        ("a type the branch-prefix map does not cover",
         "work_item.type_branch_prefix.epic", _a_type_with_no_prefix),
        ("a template keyed to a type the project cannot assign",
         "work_item.template.by_type.epic",
         at("work_item.template.by_type.epic", "epic.md")),
        # § 19's entries. ⚠️ Every one of these refusals is in the permissive
        # direction: each leaves a reader reporting the guard as configured while
        # the entry refuses no call at all.
        ("a deny list that is not a list", "spend_guard.deny",
         at("spend_guard.deny", "a-command-that-spends")),
        ("a deny entry that is not a block", "spend_guard.deny[0]",
         at("spend_guard.deny", ["a-command-that-spends"])),
        ("a deny entry naming no command", "spend_guard.deny[0].command",
         _a_denial_of(command=None)),
        ("a deny entry whose command is blank", "spend_guard.deny[0].command",
         _a_denial_of(command="   ")),
        ("several commands in one deny entry rather than several entries",
         "spend_guard.deny[0].command",
         _a_denial_of(command=["a-command-that-spends"])),
        ("a deny entry saying nothing about what the call costs",
         "spend_guard.deny[0].reason", _a_denial_of(reason=None)),
        ("a cost written blank, which a refusal would name as nothing",
         "spend_guard.deny[0].reason", _a_denial_of(reason="   ")),
        ("an argument pattern written blank, which matches every call of it",
         "spend_guard.deny[0].args_match", _a_denial_of(args_match="   ")),
        ("an argument pattern written with nothing after it",
         "spend_guard.deny[0].args_match", _a_denial_of(args_match=None)),
        ("an argument pattern that is no pattern at all",
         "spend_guard.deny[0].args_match",
         _a_denial_of(args_match=["--the-paid-tier"])),
        ("an argument pattern that does not compile, so no call ever matches it",
         "spend_guard.deny[0].args_match",
         _a_denial_of(args_match="--the-paid-tier(")),
        ("a launcher list that is not a list", "command_position.launchers",
         at("command_position", {"launchers": "a-launcher"})),
        ("a launcher that is not a block", "command_position.launchers[0]",
         at("command_position", {"launchers": ["a-launcher"]})),
        ("a launcher naming no command", "command_position.launchers[0].command",
         at("command_position", {"launchers": [{"operands": "command"}]})),
        ("a launcher listed twice", "command_position.launchers[1].command",
         at("command_position", {"launchers": [
             {"command": "a-launcher", "operands": "command"},
             {"command": "a-launcher", "operands": "string"}]})),
        ("a string flag written without its dash",
         "command_position.launchers[0].string_flags[0]",
         at("command_position", {"launchers": [
             {"command": "a-launcher", "string_flags": ["c"]}]})),
        ("a string flag list that is one string",
         "command_position.launchers[0].string_flags",
         at("command_position", {"launchers": [
             {"command": "a-launcher", "string_flags": "-c"}]})),
        ("a valued flag that is two words",
         "command_position.launchers[0].valued_flags[0]",
         at("command_position", {"launchers": [
             {"command": "a-launcher", "operands": "command",
              "valued_flags": ["-o a-value"]}]})),
        ("an operand reading the surface does not state",
         "command_position.launchers[0].operands",
         at("command_position", {"launchers": [
             {"command": "a-launcher", "operands": "script"}]})),
        ("a launcher that launches nothing", "command_position.launchers[0]",
         at("command_position", {"launchers": [{"command": "a-launcher"}]})),
        ("a resume bar written as a flag, which reads as a price",
         "spend_guard.resume_bar_usd", at("spend_guard.resume_bar_usd", True)),
        ("a resume bar that is no price at all", "spend_guard.resume_bar_usd",
         at("spend_guard.resume_bar_usd", "expensive")),
        ("a resume bar below nothing", "spend_guard.resume_bar_usd",
         at("spend_guard.resume_bar_usd", -1)),
        ("a review interval written as a flag", "context.review.every_days",
         at("context.review", {"every_days": True})),
        ("a review interval of no days", "context.review.every_days",
         at("context.review", {"every_days": 0})),
        ("a review interval in landings that is no count", "context.review.every_landings",
         at("context.review", {"every_landings": "10"})),
        ("a review declined beside its interval", "context.review.absent_reason",
         at("context.review", {"every_landings": 5, "absent_reason": "a planted reason"})),
        ("a review declined with a blank reason", "context.review.absent_reason",
         at("context.review", {"absent_reason": " "})),
        ("a window threshold written as a flag, which reads as one token",
         "context.window.save_at", at("context.window.save_at", True)),
        ("a window threshold that is no count", "context.window.save_at",
         at("context.window.save_at", "400k")),
        ("a window threshold nothing can cross", "context.window.save_at",
         at("context.window.save_at", 0)),
        ("a window threshold and its decline stated together", WINDOW_DECLINED,
         at("context.window", {"save_at": 1000, "absent_reason": "a planted reason"})),
        ("a window threshold declined with a blank reason", WINDOW_DECLINED,
         at("context.window", {"absent_reason": "   "})),
        ("a window threshold declined with no sentence", WINDOW_DECLINED,
         at("context.window", {"absent_reason": True})),
        ("an artifact age written as a flag, which reads as one minute",
         "context.artifacts.max_age_minutes", at("context.artifacts.max_age_minutes", True)),
        ("an artifact age that is no whole number of minutes",
         "context.artifacts.max_age_minutes", at("context.artifacts.max_age_minutes", 1.5)),
        ("an artifact age no artifact can be inside", "context.artifacts.max_age_minutes",
         at("context.artifacts.max_age_minutes", 0)),
        ("an artifact age stated where no store is carried", "context.artifacts.max_age_minutes",
         lambda data: at("context.artifacts", {
             "carrier": "none", "absent_reason": "a planted reason",
             "max_age_minutes": 60})(data)),
        # § 21's entries, and every one of these refusals is permissive too: each
        # leaves a reader reporting the guard as configured while the entry holds
        # no call, or leaves the names it would clear with nowhere to live.
        ("a session-tool list that is not a list", "live_guard.session_tools",
         at("live_guard.session_tools", "a-command-that-opens-a-session")),
        ("a session-tool entry that is not a block", "live_guard.session_tools[0]",
         at("live_guard.session_tools", ["a-command-that-opens-a-session"])),
        ("a session-tool entry naming no command",
         "live_guard.session_tools[0].command", _a_session_tool_of(command=None)),
        ("a session-tool entry whose command is blank",
         "live_guard.session_tools[0].command", _a_session_tool_of(command="   ")),
        ("several commands in one session-tool entry rather than several entries",
         "live_guard.session_tools[0].command",
         _a_session_tool_of(command=["a-command-that-opens-a-session"])),
        ("a flag list that is not a list",
         "live_guard.session_tools[0].valued_flags",
         _a_session_tool_of(valued_flags="-a-flag")),
        ("a valued flag written without its dash, which matches no word of a call",
         "live_guard.session_tools[0].valued_flags[0]",
         _a_session_tool_of(valued_flags=["a-flag"])),
        ("a valued flag written as two words",
         "live_guard.session_tools[0].valued_flags[0]",
         _a_session_tool_of(valued_flags=["-a-flag a-value"])),
        ("a session command stated with no file for the names that clear it",
         "live_guard.allowlist", _a_session_tool_with_no_allowlist),
        ("a list of names that is not a list", "live_guard.local_names",
         at("live_guard.local_names", "a-local-name")),
        ("a local name written blank, which matches nothing",
         "live_guard.local_names", at("live_guard.local_names", ["   "])),
        # § 22's entries, permissive in the same direction: each leaves a reader
        # reporting the guard as configured while the entry bounds no call, or
        # leaves a replaced result with nowhere for its full text to go.
        ("an unbounded-call list that is not a list", "context_guard.unbounded",
         at("context_guard.unbounded", "a-command-whose-output-nothing-bounds")),
        ("an unbounded-call entry that is not a block", "context_guard.unbounded[0]",
         at("context_guard.unbounded", ["a-command-whose-output-nothing-bounds"])),
        ("an unbounded-call entry naming no command",
         "context_guard.unbounded[0].command", _an_unbounded_call_of(command=None)),
        ("an unbounded-call entry whose command is blank",
         "context_guard.unbounded[0].command", _an_unbounded_call_of(command="   ")),
        ("several commands in one unbounded-call entry rather than several entries",
         "context_guard.unbounded[0].command",
         _an_unbounded_call_of(command=["a-command-whose-output-nothing-bounds"])),
        ("an unbounded call stating no reason a refusal could name",
         "context_guard.unbounded[0].reason", _an_unbounded_call_of(reason=None)),
        ("an unbounded call whose reason is blank",
         "context_guard.unbounded[0].reason", _an_unbounded_call_of(reason="   ")),
        ("an unbounded call offering no route past the refusal",
         "context_guard.unbounded[0].bound", _an_unbounded_call_stating()),
        ("an unbounded call stating two answers to one call",
         "context_guard.unbounded[0].bound", _an_unbounded_call_stating("bound", "instead")),
        ("a bound that adds nothing to the arguments",
         "context_guard.unbounded[0].bound", _an_unbounded_call_of(bound="   ")),
        ("a bounded form that names nothing to run",
         "context_guard.unbounded[0].instead", _a_bounded_form_that_is_blank),
        ("an unbounded call whose narrowing pattern is blank",
         "context_guard.unbounded[0].args_match", _an_unbounded_call_of(args_match="   ")),
        ("an unbounded call whose narrowing pattern does not compile",
         "context_guard.unbounded[0].args_match",
         _an_unbounded_call_of(args_match="--a-whole-log(")),
        ("a never-bound list that is not a list", "context_guard.never_bound",
         at("context_guard.never_bound", "a-command-this-guard-never-bounds")),
        ("a never-bound entry that is not a block", "context_guard.never_bound[0]",
         at("context_guard.never_bound", ["a-command-this-guard-never-bounds"])),
        ("a never-bound entry naming no command", "context_guard.never_bound[0].command",
         at("context_guard.never_bound", [{"args_match": "a-pattern"}])),
        ("a never-bound command written blank, which matches no call",
         "context_guard.never_bound[0].command",
         at("context_guard.never_bound", [{"command": "   "}])),
        ("a never-bound entry whose narrowing pattern is blank, which exempts every call "
         "of that command", "context_guard.never_bound[0].args_match",
         at("context_guard.never_bound", [{"command": "an-interpreter", "args_match": "  "}])),
        ("a never-bound entry whose narrowing pattern does not compile",
         "context_guard.never_bound[0].args_match",
         at("context_guard.never_bound",
            [{"command": "an-interpreter", "args_match": "a-script("}])),
        ("a result limit written as a flag, which reads as one character",
         "context_guard.result_limit_chars", at("context_guard.result_limit_chars", True)),
        ("a result limit that is no length at all", "context_guard.result_limit_chars",
         at("context_guard.result_limit_chars", "long")),
        ("a result limit of nothing, which would replace every result",
         "context_guard.result_limit_chars", at("context_guard.result_limit_chars", 0)),
        ("a replaced result with nowhere for its full text to go",
         "context_guard.sidecar_dir", _a_replaced_result_with_no_sidecar),
    ]


def _an_e2e_register_with(**overrides: Value) -> Mutation:
    """§ 15's facet carried in full, with one key replaced.

    Written out rather than borrowed from whichever example states the facet,
    and that is not a literal this module could have read instead: the
    conditional markers refuse a *missing* sibling before any shape rule is
    reached, so a plant that broke one key of a borrowed block would redden on
    whatever else the borrowing left out and prove nothing about the branch it
    was written for. Each value here is a stand-in with no project in it.
    """

    def mutate(data: Block) -> Block:
        node = _block_under(data, "e2e_register")
        node.clear()
        node.update(
            {
                "carrier": "file",
                "suite": "a-suite-root",
                "register": "a-suite-root/a-register.md",
                "heading": "A heading the table sits under",
                "exemptions": "A heading the written-down gaps sit under",
                "judged": ["a-judged-tree"],
            }
        )
        node.update(overrides)
        return data

    return mutate


def _an_executed_with(**overrides: Value) -> Mutation:
    """§ 16's facet carried, with one key replaced.

    Written out rather than borrowed from whichever example states the facet,
    for the reason stated one fixture up: the conditional markers refuse a
    *missing* `declares` or `reports` before any shape rule is reached, so a
    plant that broke one key of a borrowed block would redden on whatever the
    borrowing left out. ⚠️ `min` is deliberately absent from the base, since two
    of the plants above are about what a stated floor may be and a base carrying
    one would have each of them mutate a value rather than introduce it. ⛔ That
    leaves the **accepted** floor planted nowhere here, and what holds it is the
    arm that loads every example: the one carrying the facet in full states
    `min: 1`, so a refusal that caught the legitimate value would redden there.
    """

    def mutate(data: Block) -> Block:
        node = _block_under(data, "executed")
        node.clear()
        node.update(
            {
                "carrier": "command",
                "declares": "a-command-printing-a-count",
                "reports": "a-command-printing-a-run",
            }
        )
        node.update(overrides)
        return data

    return mutate


def _an_absent_executed_with(**overrides: Value) -> Mutation:
    """§ 16's facet stated absent, with one key written beside the absence.

    The other half of the facet's shape rules: the block above is reached only
    under `carrier: command`, so these plants are what hold the arm that refuses
    a value beside a stated absence. ⛔ Without them the one value § 16 says a
    reader refuses rather than silently accepts loads clean on every project
    whose carrier is `none`.
    """

    def mutate(data: Block) -> Block:
        node = _block_under(data, "executed")
        node.clear()
        node.update({"carrier": "none", "absent_reason": "a stated reason"})
        node.update(overrides)
        return data

    return mutate


def _an_absence_mirroring(facet: str, command: str) -> Mutation:
    """A facet stated absent beside a `host.checks` entry mirroring `command`.

    §§ 15 and 16's rule against § 2's own list, which is the one pairing on this
    surface whose halves are each ordinary alone: the absence is what a project
    with no such tier states, and an entry is what every other check in a gate
    list is. ⛔ So a plant for it writes **both**, and the arms beside it write
    the same pair with the asserting flag on -- the permitted half, which a rule
    widened to the entry rather than to its command would refuse.

    ⚠️ The facet is written out rather than overridden, for the reason the
    fixtures above are: the example this breaks may state the facet rather than
    its absence, and a plant that only appended an entry would then not reach the
    rule at all and would still read as a plant.
    """

    def mutate(data: Block) -> Block:
        node = _block_under(data, facet)
        node.clear()
        node.update({"carrier": "none", "absent_reason": "a stated reason"})
        checks = _get(data, "host.checks")
        if not isinstance(checks, list):
            raise TypeError("host.checks holds no list to plant an entry in")
        checks.append(
            {
                "workflow": "A planted entry",
                "mirrors": command,
                "triggers": "pull_request -> *",
            }
        )
        return data

    return mutate


def _an_at_release(
    block: Value, **suite: Value | _Dropped | _Same | Iterable[Value | _Same],
) -> Mutation:
    """§ 31's facet carried with one suite, and § 56's `at_release` written as `block`."""
    carried = _a_test_tiers_block(**suite)

    def mutate(data: Block) -> Block:
        data = carried(data)
        _block_under(data, "test_tiers")["at_release"] = block
        return data

    return mutate


def _a_unit_suite(**overrides: Value | _Dropped | _Same | Iterable[Value | _Same]) -> Mutation:
    stated: dict[str, Value | _Dropped | _Same | Iterable[Value | _Same]] = {
        "tier": "unit", "needs": [], "stood_up_by": _DROP}
    stated.update(overrides)
    return _a_test_tiers_block(**stated)


def _with_a_mirrored_suite(mutate: Mutation, parts: list[Value] | None = None) -> Mutation:
    def composed(data: Block) -> Block:
        checks = _get(data, "host.checks")
        if not isinstance(checks, list):
            raise TypeError("host.checks holds no list to plant an entry in")
        entry: Block = {"workflow": "A planted suite", "mirrors": "a-planted-runner whole",
                        "triggers": "pull_request -> *"}
        if parts is not None:
            entry["parts"] = parts
        checks.append(entry)
        return mutate(data)

    return composed


def _with_a_shared_job(mutate: Mutation) -> Mutation:
    def composed(data: Block) -> Block:
        checks = _get(data, "host.checks")
        if not isinstance(checks, list):
            raise TypeError("host.checks holds no list to plant an entry in")
        checks.append({"workflow": "A planted group", "triggers": "pull_request -> *", "jobs": [
            {"job": "checks", STEP: "Planted one", "mirrors": "a-planted-runner one"},
            {"job": "checks", STEP: "Planted two", "mirrors": "a-planted-runner two"}]})
        return mutate(data)

    return composed


def _with_full_suite(mutate: Mutation, value: Value) -> Mutation:
    def composed(data: Block) -> Block:
        data = mutate(data)
        _block_under(data, "test_tiers")["full_suite_locally"] = value
        return data

    return composed


def _with_remote_end_to_end(mutate: Mutation, value: Value) -> Mutation:
    def composed(data: Block) -> Block:
        data = mutate(data)
        _block_under(data, "test_tiers")["remote_end_to_end"] = value
        return data

    return composed


def _at_release_beside_the_absence(block: Block) -> Mutation:

    def mutate(data: Block) -> Block:
        node = _block_under(data, "test_tiers")
        node.clear()
        node.update({"carrier": "none", "absent_reason": "a planted absence",
                     "at_release": dict(block)})
        return data

    return mutate


def _a_test_tiers_block(
    **overrides: Value | _Dropped | _Same | Iterable[Value | _Same],
) -> Mutation:
    """§ 31's facet carried, with one key of its single suite replaced.

    Written out rather than borrowed from whichever example states the facet, for
    the reason § 15's and § 16's fixtures are: the conditional marker refuses a
    *missing* `tiers` before any shape rule is reached, so a plant that broke one
    key of a borrowed block would redden on whatever the borrowing left out.

    ⚠️ `tiers` itself is overridable, which is what lets the same helper plant a
    list of the wrong shape and a member of the wrong shape as well as a suite
    with one key wrong.
    """

    def mutate(data: Block) -> Block:
        suite_overrides = dict(overrides)
        tiers = suite_overrides.pop("tiers", None)
        if "workflow" in suite_overrides and isinstance(suite_overrides["workflow"], _Same):
            suite_overrides["workflow"] = _a_workflow_the_base_states(data)
        # ⛔ `refused_on` takes the same sentinel as `workflow` above, and for
        # the same reason: § 31's entries are resolved against § 33's own names,
        # so a literal here is refused for naming no target instead of reaching
        # the arm it was written for -- the shape that reads green under the
        # right key while asserting nothing. ⚠️ A target is **added** where the
        # example states none: the base carries `deploy: []`, which is a project
        # that may refuse a tier on nothing at all.
        if "refused_on" in suite_overrides:
            stated = suite_overrides["refused_on"]
            if isinstance(stated, _Same) or (
                isinstance(stated, list) and any(isinstance(item, _Same) for item in stated)
            ):
                targets = _absent_as(_get(data, "deploy"), [])
                first = targets[0] if isinstance(targets, list) and targets else None
                if not isinstance(first, dict):
                    first = _a_deploy_target()
                    data["deploy"] = [first]
                name = first["name"]
                resolved: list[Value] = (
                    [name] if isinstance(stated, _Same)
                    else [name if isinstance(item, _Same) else item for item in stated]
                )
                suite_overrides["refused_on"] = resolved
        node = _block_under(data, "test_tiers")
        node.clear()
        node["carrier"] = "list"
        if tiers is not None:
            planted = _a_resolved_override(tiers)
            if isinstance(planted, _Dropped):
                raise TypeError("tiers: a suite list cannot be dropped, only replaced")
            node["tiers"] = planted
        else:
            node["tiers"] = [_a_suite(**{
                key: _a_resolved_override(value) for key, value in suite_overrides.items()
            })]
        return data

    return mutate


def _a_resolved_override(
    value: Value | _Dropped | _Same | Iterable[Value | _Same],
) -> Value | _Dropped:
    """`value` as a suite carries it, once every `_SAME` in it has been resolved.

    A `_SAME` still standing is a fixture asking for a name no arm resolves, and is
    refused rather than planted.
    """
    if isinstance(value, _Same):
        raise TypeError("a _SAME override stands where no name is resolved for it")
    if isinstance(value, (str, dict)) or not isinstance(value, Iterable):
        return value
    items: list[Value] = []
    for item in value:
        if isinstance(item, _Same):
            raise TypeError("a _SAME item stands where no name is resolved for it")
        items.append(item)
    return items


class _Same:
    """The type of `_SAME`, which no parsed value can be."""


_SAME = _Same()


def _and_a_second_deploy_target(mutate: Mutation, name: str = "another-target") -> Mutation:
    """`mutate`'s project with a second § 33 target beside the one it states.

    ⛔ The not-refused arm cannot be written without it: a project stating one
    target can only be asked about the target its suite is already refused on,
    so `refused: false` would be a reading no fixture reaches and the arm
    holding it would be green on an answer the reader never produces.
    """

    def composed(data: Block) -> Block:
        data = mutate(data)
        targets = data.get("deploy")
        if not isinstance(targets, list):
            targets = []
            data["deploy"] = targets
        targets.append(_a_deploy_target(name=name))
        return data

    return composed


def _an_absent_test_tiers_block(**overrides: Value) -> Mutation:
    """§ 31's facet stated absent, with a value written beside the absence.

    The other half of its shape rules: the walk above is reached only under
    `carrier: list`, so this is what holds the arm refusing a suite beside a
    stated absence. ⛔ Without it, a list of suites loads clean on every project
    whose carrier is `none` and reads to the next person as suites something
    holds.
    """

    def mutate(data: Block) -> Block:
        node = _block_under(data, "test_tiers")
        node.clear()
        node.update({"carrier": "none", "absent_reason": "a stated reason"})
        node.update(overrides)
        return data

    return mutate


def _two_suites_under_one_tier_with_no_verdict(data: Block) -> Block:
    """Two suites under one tier, neither naming a verdict (§ 31).

    ⛔ The complement of the plant above, and the reason the rule has two arms:
    with the identity being the source, entries that state none are told apart by
    nothing -- so one tier carrying two of them is one entry written twice.
    """
    data["test_tiers"] = {
        "carrier": "list",
        "tiers": [_a_suite(), _a_suite()],
    }
    return data


def _an_opt_in_suite_with_nothing_denied(data: Block) -> Block:
    """An opt-in suite whose command resolves, on a project denying nothing.

    ⛔ The command is added to `checks_local` as well, or the resolution arm
    refuses first and this one is asserted by nothing -- the plant has to reach
    *this* mechanism, which means every earlier arm has to be satisfied. Measured
    by writing it without the entry and watching the wrong key come back.
    """
    command = "a-command-no-workflow-mirrors"
    data["checks_local"] = [
        {"command": command, "proves": "what one run of it establishes"}
    ]
    _block_under(data, "spend_guard")["deny"] = []
    data["test_tiers"] = {
        "carrier": "list",
        "tiers": [_a_suite(started="asked", stood_up_by=_DROP, needs=["deploy"],
                           tier="end_to_end", command=command)],
    }
    return data


def _a_person_judged_suite(data: Block) -> Block:
    """One person-judged suite, on a project whose done list asks a person.

    ⛔ The `done:` entry is added here rather than assumed: the example these
    fixtures are built from asks nobody, which is what the *derivation's second
    column* plant asserts -- so a fixture that did not add one would redden on
    that arm instead and say nothing about the reading.
    """
    done = list(as_list(_get(data, "done")))
    done.append(
        {
            "check": "human_verification",
            "answered_by": "human",
            "stop": "Drive the change and record what you saw.",
        }
    )
    data["done"] = done
    data["test_tiers"] = {
        "carrier": "list",
        "tiers": [
            _a_suite(
                tier="acceptance",
                needs=["deploy"],
                stood_up_by=_DROP,
                started=_DROP,
            )
        ],
    }
    return data


def _the_planted_suites(data: Block) -> list[Value]:
    """The suite list a fixture above has just written under `test_tiers.tiers`."""
    suites = _get(data, "test_tiers.tiers")
    if not isinstance(suites, list):
        raise TypeError("test_tiers.tiers holds no list to plant a suite in")
    return suites


def _two_person_judged_suites(data: Block) -> Block:
    """Two person-judged suites, which § 31 admits and the collision rule must not reach.

    ⚠️ Told apart by `selects`, which every entry states — the discriminator the
    sourceless-collision rule cannot use for the one tier whose only legal shape
    is sourceless.
    """
    data = _a_person_judged_suite(data)
    _the_planted_suites(data).append(
        _a_suite(
            tier="acceptance",
            needs=["deploy"],
            stood_up_by=_DROP,
            started=_DROP,
            selects="a second criterion, for the screens the first one leaves",
        )
    )
    return data


def _two_person_judged_suites_alike(data: Block) -> Block:
    """Two person-judged suites stating one criterion (§ 31).

    ⛔ The plant the first form of the exemption had no answer to: byte-identical
    entries loaded clean and the reading printed every line of them twice. ⚠️ It
    is the criterion that is repeated and not the whole entry, so what reddens is
    the discriminator rather than any other key.
    """
    data = _a_person_judged_suite(data)
    _the_planted_suites(data).append(
        _a_suite(
            tier="acceptance",
            needs=["deploy", "credential"],
            stood_up_by=_DROP,
            started=_DROP,
        )
    )
    return data


def _an_opt_in_suite_with_nothing_denied_but_denying(data: Block) -> Block:
    """The same opt-in suite, on a project that does deny something.

    ⛔ The green side of the arm the plant above reddens on, and it is a fixture
    of its own rather than the plant reused: an opt-in suite that *loads* is what
    the reading's report line is asserted against, and without it that line would
    be asserted only where the configuration is refused -- which is to say
    nowhere.
    """
    data = _an_opt_in_suite_with_nothing_denied(data)
    _block_under(data, "spend_guard")["deny"] = [
        {
            "command": "a-command-no-workflow-mirrors",
            "reason": "what one run of it costs, and against which budget",
        }
    ]
    return data


def _a_count_configured_for_a_tier_the_list_denies(data: Block) -> Block:
    """§ 16's arithmetic stated while no suite carries a dependency (§ 31).

    The one agreement the two facets are held to. ⚠️ Both halves are written
    here: the base example states the count absent, so a plant that only
    rewrote the suite list would leave the condition unmet and redden on
    nothing.
    """
    data["executed"] = {
        "carrier": "command",
        "declares": "a-command-printing-a-count",
        "reports": "a-command-printing-a-run",
    }
    data["test_tiers"] = {
        "carrier": "list",
        "tiers": [
            _a_suite(tier="end_to_end", needs=["deploy"], stood_up_by=_DROP)
        ],
    }
    return data


def _a_count_configured_beside_a_stated_absence(data: Block) -> Block:
    """§ 16's arithmetic stated beside `test_tiers.carrier: none` (§ 31).

    ⛔ The strongest form of the same disagreement the plant above catches, and
    the one form the first implementation never reached: gated inside the `list`
    arm, the comparison could not see a project that had declared it has no such
    tier at all. Found by review, dormant across every shipped configuration,
    and now the arm that holds the carrier-independent evaluation.
    """
    data["executed"] = {
        "carrier": "command",
        "declares": "a-command-printing-a-count",
        "reports": "a-command-printing-a-run",
    }
    data["test_tiers"] = {"carrier": "none", "absent_reason": "a stated reason"}
    return data


def _a_staging_entry_keyed_by_a_number(data: Block) -> Block:
    """An entry whose key YAML reads as a number rather than a role's name.

    Written here rather than through the path helper, which writes every segment
    as a string: the defect is a key that is not a string, so a plant that wrote
    `"1"` would assert the wrong thing and stay green.
    """
    staging: object = _block_under(_block_under(data, "commit"), "staging")
    if isinstance(staging, dict):
        keyed: dict[object, object] = staging
        keyed[1] = "all"
    return data


if TYPE_CHECKING:
    from typing import Protocol

    class _Check(Protocol):
        """The self-test's `check`: a label, whether it held, and what was read."""

        def __call__(self, label: str, condition: bool, detail: str = "") -> None: ...


def _overrides(*parts: dict[str, Value | _Absent]) -> dict[str, Value | _Absent]:
    """The keyword overrides a fixture builder is handed, merged left to right."""
    merged: dict[str, Value | _Absent] = {}
    for part in parts:
        merged.update(part)
    return merged


def _first_check(data: Block, planted: Block, *, stating: str | None = None) -> Block:
    """The first entry of `host.checks`, with `planted` put in front where that
    entry is not a mapping -- or, with `stating`, where it does not state that key."""
    checks = _list_under(_block_under(data, "host"), "checks")
    first = checks[0] if checks else None
    if not isinstance(first, dict) or (stating is not None and not first.get(stating)):
        first = planted
        checks.insert(0, first)
    return first


def _a_type_with_no_prefix(data: Block) -> Block:
    """A type added to `values` whose branch prefix nobody wrote.

    Added rather than subtracted on purpose: dropping an existing prefix would
    have the plant depend on which value the first example happens to carry,
    and this is the shape the rule is for -- a type gains a value and the map
    that is a function of it is not extended (§ 4.1).
    """
    node = _block_under(_block_under(data, "work_item"), "type")
    node["values"] = as_list(node.get("values")) + ["epic"]
    return data


def _a_priority_carried_as(carrier: str, **overrides: Value) -> Mutation:
    """§ 4.6's facet rewritten whole, so a plant states every key it means to.

    Written as a replacement rather than as a key set on top of the example's
    own: the keys a carrier owes differ per carrier, so a plant that edited one
    key would leave the fixture carrying another carrier's keys and could pass
    for a reason this plant does not name.
    """

    def mutate(data: Block) -> Block:
        node: Block = {"carrier": carrier}
        node.update(overrides)
        _block_under(data, "work_item")["priority"] = node
        return data

    return mutate


def _gates_on_a_queue_with_no_priority(data: Block) -> Block:
    """§ 5's one check that reads another facet, configured where it is absent.

    The check is **added** to whatever gate the fixture carries rather than the
    gate being replaced, for the reason `_a_type_with_no_prefix` adds a value:
    the shape the rule is for is a project that configures the check and does
    not carry the facet, which is a gate growing an entry and not a gate
    rewritten.
    """
    _block_under(data, "work_item")["priority"] = {
        "carrier": "none",
        "absent_reason": "nothing here ranks one item against another",
    }
    gate = data.get("readiness")
    data["readiness"] = (gate if isinstance(gate, list) else []) + [
        {"check": "queue_position", "ahead_allowed": 0, "stop": "Higher-ranked work is ahead."}
    ]
    return data


def _a_people_map_carried_as(key: str, **overrides: Value) -> Mutation:
    """§ 27's facet rewritten whole, so a plant states every key it means to.

    Written as a replacement for the reason `_a_priority_carried_as` is: the
    keys `key`'s own readings owe differ per reading, so a plant that edited one
    would leave another reading's keys standing and could pass for a reason it
    does not name.
    """

    def mutate(data: Block) -> Block:
        node: Block = {"carrier": "file", "source": "a-map-this-tree-does-not-hold", "key": key}
        node.update(overrides)
        data[PEOPLE_KEY] = node
        return data

    return mutate


# § 30's fixture classes, one per shape the facet has: decided by the paths
# alone, decided by the kind alone, and decided by both. ⛔ Written here rather
# than taken from an example, for the reason § 27's planted map is: an example is
# a project's own illustration and free to change, while what these arms assert is
# the conjunction, so a fixture that moved with an example would stop asserting it.
EXEMPT_BY_PATH = "prose"
EXEMPT_BY_KIND = "release tooling"
EXEMPT_BY_BOTH = "the tools directory"

PLANTED_CLASSES: list[Value] = [
    {"name": EXEMPT_BY_PATH, "paths": ["docs/*", "*.md"]},
    {"name": EXEMPT_BY_KIND, "kinds": ["tooling"]},
    {"name": EXEMPT_BY_BOTH, "paths": ["tools/*"], "kinds": ["tooling"]},
]

# A path no fixture class covers, which is the second half of § 30's `every` rule
# and the one the facet exists against.
NON_EXEMPT_PATH = "app/main.py"


def _rule_on(
    paths: Sequence[object], branch: str, rules: Sequence[Value] | None,
    ahead: list[str] | None = None,
) -> Block:
    """§ 6's answer on one commit, under the branch rules handed (None: unstated)."""
    data = _a_valid_example()
    if rules is None:
        _must_block(data.get("commit", {})).pop("branch_rules", None)
    else:
        _block_under(data, "commit")["branch_rules"] = copy.deepcopy(list(rules))
    with open_surface(SURFACE) as handle:
        facts = surface_facts(handle.read())
    return _resolve(data, EXAMPLES, facts, False).commit_rule_for(paths, branch, ahead)


class _ExemptKeys(TypedDict, total=False):
    """The § 30 facet's keys an arm of the self-test states, beside the planted defaults."""

    classes: Sequence[Value]
    borderline: Value
    destination: Value


def _answer_on(paths: Sequence[object], kind: str | None = None, *,
               classes: Sequence[Value] | None = None, borderline: Value = None,
               destination: Value = None) -> Block:
    """§ 30's whole answer for one change, or the `ConfigError` it refused with.

    ⛔ The dict rather than a rendering, because the rendering below reads five of
    its nine fields: `why`, `paths` and `kind` were each replaceable by a constant
    with the whole suite green, found by review. The arms that hold those read
    this.
    """
    data = _a_valid_example()
    node = _block_under(data, LOOP_EXEMPT_KEY)
    node["classes"] = copy.deepcopy(PLANTED_CLASSES) if classes is None else list(classes)
    node["borderline"] = borderline or BORDERLINE_ASKS
    node["destination"] = destination
    with open_surface(SURFACE) as handle:
        facts = surface_facts(handle.read())
    return _resolve(data, EXAMPLES, facts, False).exempt_for(paths, kind)


def _tier_read(
    tier: str, mutate: Mutation | None = None, against_target: str | None = None
) -> Block:
    """§ 31's reading of one tier, or the `ConfigError` it refused with.

    ⛔ The whole answer rather than a rendering, for the reason `_answer_on`
    above returns one: the arms below read the fields the launching role reads,
    and a rendering would let a field be replaceable by a constant with the
    suite still green — which is exactly how an unrendered field goes unheld.

    ⚠️ `against_target` is passed through rather than defaulted to a name, so
    the no-target reading stays the one the arms below assert `refused: null`
    on: a helper that always asked about some target would make that answer
    unreachable and the arm holding it green on nothing.
    """
    data = _a_valid_example()
    if mutate is not None:
        data = mutate(data)
    with open_surface(SURFACE) as handle:
        facts = surface_facts(handle.read())
    return _resolve(data, EXAMPLES, facts, False).tier(tier, against_target)


def _verdict_on(paths: Sequence[object], kind: str | None = None, *,
                classes: Sequence[Value] | None = None, borderline: Value = None,
                destination: Value = None) -> str:
    """§ 30's verdict on one change, rendered for comparison, or the stop.

    Rendered as a string rather than compared as a dict so an arm states what it
    is asserting: the verdict, the classes that matched, and whatever else that
    verdict is supposed to carry. ⚠️ A refusal comes back as `stop <key>`, the way
    `_looked_up` renders § 27's.
    """
    try:
        answer = _answer_on(paths, kind, classes=classes, borderline=borderline,
                            destination=destination)
    except ConfigError as error:
        return f"stop {error.key}"
    shown = f"{answer['verdict']} {','.join(as_texts(answer['classes']))}".strip()
    if answer["asked_of"]:
        shown += f" of the {answer['asked_of']}"
    if answer["outside"]:
        shown += f" outside {','.join(as_texts(answer['outside']))}"
    if answer["destination"]:
        shown += f" onto {answer['destination']}"
    return shown


# § 4.2's classed form at its smallest: a class by paths, and the remainder.
TWO_WRITERS: tuple[Block, Block] = (
    {"writer": "procedure", "paths": ["ci/*"]},
    {"writer": "deploy", "rest": True},
)


def _classed(*writers: Value) -> Mutation:
    """The status list rewritten to one status carrying these classed writers."""

    def mutate(data: Block) -> Block:
        data["statuses"] = [
            {"name": "x", "role": "initial", "writers": copy.deepcopy(list(writers))}
        ]
        return data

    return mutate


def _an_exempt_class_of(*entries: Value) -> Mutation:
    """§ 30's class list rewritten whole, so a plant states every key it means to.

    Written as a replacement for `_a_people_map_carried_as`'s reason: a class's
    keys differ per class, so a plant that edited one entry of whatever the
    fixture carries would leave another entry's keys standing and could be
    refused for a rule it does not name. ⚠️ Which also fixes the index every
    plant's expected key carries -- the list is this function's, so `[0]` is the
    entry the plant wrote and not whichever one the example shipped.
    """

    def mutate(data: Block) -> Block:
        node = _block_under(data, LOOP_EXEMPT_KEY)
        node["classes"] = list(entries)
        return data

    return mutate


def _exempts_with_nothing_to_commit(data: Block) -> Block:
    """§ 30's class list kept, and § 23's commit third taken out from under it.

    ⛔ The staging entry goes with the third rather than being left standing: § 6
    refuses an entry for a third that does not run, and that refusal fires before
    this one -- so a fixture that dropped only the third would assert § 6's rule
    and leave this one unasserted. Measured on this change, where exactly that
    happened to three of this file's own plants.
    """
    parts = [third for third in _must_list(_absent_as(_get(data, "session.parts"), []))
             if third != COMMIT_THIRD]
    _block_under(data, "session")["parts"] = parts
    _must_block(_absent_as(_get(data, "commit.staging"), {})).pop(
        SESSION_ROLE, None)
    return data


def _gates_on_a_role_with_no_map(data: Block) -> Block:
    """§ 27's check configured where the project carries no map.

    The check is **added** to whatever gate the fixture carries rather than the
    gate being replaced, for `_gates_on_a_queue_with_no_priority`'s reason: the
    shape the rule is for is a project that configures the check and keeps no
    map, which is a gate growing an entry and not a gate rewritten.
    """
    data[PEOPLE_KEY] = {
        "carrier": "none",
        "absent_reason": "one identity holds every role here",
    }
    gate = data.get("readiness")
    data["readiness"] = (gate if isinstance(gate, list) else []) + [
        {"check": ASSIGNEE_CHECK, "role": "the one the work is for",
         "stop": "The item is on the wrong person."}
    ]
    return data


def _gates_on_a_role_it_does_not_name(data: Block) -> Block:
    """§ 27's check configured with no role to look up.

    ⛔ The map is carried, so the refusal this plant must reach is the missing
    `role` and not the missing facet one rule over: a plant that left both
    absent would redden on whichever rule runs first and assert nothing about
    this one.
    """
    _a_people_map_carried_as("handle")(data)
    gate = data.get("readiness")
    data["readiness"] = (gate if isinstance(gate, list) else []) + [
        {"check": ASSIGNEE_CHECK, "stop": "The item is on the wrong person."}
    ]
    return data


def _resolves_a_role_by_asking_who_is_running(data: Block) -> Block:
    """§ 27's procedure-marked key, written where a project would write it.

    ⚠️ Inside the facet's own block rather than at the top level, which is where
    somebody configuring this would put it -- and the marker is read wherever
    the key is, so the plant also asserts that the walk reaches a nested one.
    """
    _a_people_map_carried_as("handle")(data)
    _must_block(data[PEOPLE_KEY])["current_user"] = True
    return data


def _collides_with_a_mirrored_command(data: Block) -> Block:
    """§ 17's refusal, against whatever command the fixture's host already runs.

    The command is read out of the example rather than written here, for the
    reason the fixture itself is taken from the directory: a literal would be
    this reader's own code naming a project's command, and it would stop
    reaching this branch the moment the example was reworded.
    """
    first = _first_check(data, {"workflow": "Planted", "mirrors": "a-mirrored-command"},
                         stating="mirrors")
    return _a_local_check_of(command=first["mirrors"])(data)


def _parts_planted(parts: Value, mirrors: bool = True) -> Mutation:
    """An entry stating `parts`, beside a `mirrors` or with none (§ 2)."""
    def plant(data: Block) -> Block:
        entry: Block = {"workflow": "Planted", "parts": parts}
        if mirrors:
            entry["mirrors"] = "a-task-runner every-task"
        _block_under(data, "host")["checks"] = [entry]
        return data

    return plant


def _parts_beside_jobs(data: Block) -> Block:
    """`parts` on the entry rather than on the job whose command it parts (§ 2)."""
    _block_under(data, "host")["checks"] = [{
        "workflow": "Planted", "parts": ["a-task-runner one-task"],
        "jobs": [{"job": "a-job", "mirrors": "a-task-runner every-task"}],
    }]
    return data


def _a_jobs_blank_part(data: Block) -> Block:
    """A job's own `parts`, held to the same shape as an entry's (§ 2)."""
    _block_under(data, "host")["checks"] = [{
        "workflow": "Planted",
        "jobs": [{"job": "a-job", "mirrors": "a-task-runner every-task", "parts": [""]}],
    }]
    return data


def _several_commands_in_one_mirrors(data: Block) -> Block:
    """The shape that was the tolerance before § 2 stated the second form.

    It read as a workflow mirroring two commands with neither a job nor a filter
    of its own, which is the second shape of the fact `jobs` now states once.
    Planted so the refusal is exercised: the configurations this tolerance
    accepted load against this reader and have to stop loading.
    """
    _block_under(data, "host")["checks"] = [
        {"workflow": "Planted", "mirrors": ["the-first-command", "the-second-command"]}
    ]
    return data


def _four_jobs_behind_one_workflow() -> Block:
    """§ 2's second form written out: one workflow name, four mirrored commands.

    Written out rather than read from the example that illustrates the form, for
    the reason `_an_e2e_register_with` is: a plant that broke one key of a
    borrowed block would depend on how many jobs that example happens to carry,
    and the count is the whole of what this fixture asserts. ⚠️ The fourth job
    states no filter of its own, which is the arm an example with two jobs and
    two filters leaves asserted nowhere.
    """
    return {
        "workflow": "Planted",
        "triggers": ["pull_request -> *"],
        "jobs": [
            {"job": "a-first-job", "mirrors": "the-first-command",
             "paths": ["a-first-tree/**"]},
            {"job": "a-second-job", "mirrors": "the-second-command",
             "paths": ["a-second-tree/**"]},
            {"job": "a-third-job", "mirrors": "the-third-command",
             "paths": ["a-third-tree/**"]},
            {"job": "a-fourth-job", "mirrors": "the-fourth-command"},
        ],
    }


def _collides_with_a_jobs_command(data: Block) -> Block:
    """§ 17's refusal against a command one job of a workflow mirrors.

    The discrimination #33 and #39 could not make under the one-command entry,
    asserted where it is decidable: a local check colliding with the **third** of
    four commands behind one workflow name is refused exactly as one colliding
    with a workflow's only command is. ⚠️ What a hook does with that answer is
    its own item's; what is held here is that the answer is per command.
    """
    _block_under(data, "host")["checks"] = [_four_jobs_behind_one_workflow()]
    return _a_local_check_of(command="the-third-command")(data)


A_DECLARED_SECTION: Block = {
    "name": "plan",
    "heading": "Implementation plan",
    "fills": "the steps the work takes, read off a scan of the code",
    "source": "code",
    "required": True,
}


def _a_declared_section_of(
    *, second: Block | None = None, mapped: Value = None, **overrides: Value | _Absent
) -> Mutation:
    """§ 4.4's `declared` carried as one entry with the stated keys replaced.

    `second` adds a further entry, the base with those keys replaced, which is
    what the collision arms need; `mapped` states one heading under `sections`.
    `_ABSENT` drops a key, for `_a_body_section_of`'s reason.
    """

    def mutate(data: Block) -> Block:
        entry: dict[str, Value | _Absent] = {**A_DECLARED_SECTION, **overrides}
        entries: list[Value] = [_present(entry)]
        if second is not None:
            entries.append({**A_DECLARED_SECTION, **second})
        template = _block_under(_block_under(data, "work_item"), "template")
        template["declared"] = entries
        if mapped is not None:
            _block_under(template, "sections")["outcome"] = mapped
        return data

    return mutate


def _a_body_section_of(**overrides: Value | _Absent) -> Mutation:
    """§ 20's facet carried as one entry, with the stated keys replaced.

    Written out rather than borrowed from whichever example states the facet,
    for the reason `_a_local_check_of` below is. ⚠️ The base states every key the
    facet declares, all of them being required on every entry, so each plant
    here is about one key being absent, blank or of another shape.
    """

    def mutate(data: Block) -> Block:
        entry: dict[str, Value | _Absent] = {
            "heading": "A section this project requires",
            "read_by": "whatever collects it out of the change",
            "nothing_needed": "Nothing.",
            "when": "before",
            "answered_by": "human",
        }
        entry.update(overrides)
        # ⛔ `_ABSENT` drops the key, which is `_a_release_file`'s device and is
        # needed here for the same reason: a key written with nothing after it
        # and a key nobody wrote are two different configurations, and the
        # refusals they earn are two different arms.
        data["body_sections"] = [_present(entry)]
        return data

    return mutate


def _two_entries_under_one_heading(data: Block) -> Block:
    """§ 20's collision: one heading, two statements of what the section is for.

    ⛔ The two entries differ in `read_by`, so the refusal is about the heading
    rather than about a duplicated entry — a reader deduplicating whole entries
    would let this through, and the gate reading either one would be right.
    """
    data["body_sections"] = [
        {"heading": "A section this project requires",
         "read_by": "one reader", "nothing_needed": "Nothing.",
         "when": "before", "answered_by": "human"},
        {"heading": "a SECTION this project REQUIRES",
         "read_by": "another reader", "nothing_needed": "None.",
         "when": "after", "answered_by": "procedure"},
    ]
    return data


def _a_local_check_of(**overrides: Value) -> Mutation:
    """§ 17's facet carried as one entry, with the stated keys replaced.

    Written out rather than borrowed from whichever example states the facet, for
    the reason `_an_e2e_register_with` is: a plant that broke one key of a
    borrowed entry would redden on whatever else the borrowing left out and prove
    nothing about the branch it was written for. ⚠️ The base states `command` and
    `proves` and nothing else, since those two are the required pair and every
    other key's plants are about a value being written at all.

    ⛔ A key whose override is `None` is **written** with nothing after it rather
    than removed: the two are the same value once a mapping is parsed, and the
    blank form is the one a reader asking for truthiness lets through.
    """

    def mutate(data: Block) -> Block:
        entry: Block = {
            "command": "a-local-command",
            "proves": "what a pass of it establishes",
        }
        entry.update(overrides)
        data["checks_local"] = [entry]
        return data

    return mutate


def _a_denial_of(**overrides: Value) -> Mutation:
    """§ 18's facet carried as one entry, with the stated keys replaced.

    Written out rather than borrowed from whichever example denies a command, for
    the reason `_a_resource_of` below is: an example states a project's own paid
    calls, and a plant that broke one key of a borrowed entry would redden on
    whichever other entry that project also wrote.

    ⛔ A key whose override is `None` is **written** with nothing after it rather
    than removed, the two being one value once a mapping is parsed -- and the
    blank form is the one a reader asking for truthiness lets through.
    """

    def mutate(data: Block) -> Block:
        entry: Block = {
            "command": "a-command-that-spends",
            "reason": "what one call of it costs",
        }
        entry.update(overrides)
        _block_under(data, "spend_guard")["deny"] = [entry]
        return data

    return mutate


def _a_session_tool_of(**overrides: Value) -> Mutation:
    """§ 21's facet carried as one entry, with the stated keys replaced.

    Written out rather than borrowed from whichever example names a session
    command, for the reason `_a_denial_of` above is: an example states a
    project's own commands, and a plant that broke one key of a borrowed entry
    would redden on whichever other entry that project also wrote.

    ⚠️ The `allowlist` beside it is written on every plant, because § 21 requires
    it wherever an entry exists: without it each of these would redden on the
    missing sibling instead of on the key it was written for -- the hazard the
    end-to-end fixture one facet over records.
    """

    def mutate(data: Block) -> Block:
        entry: Block = {"command": "a-command-that-opens-a-session"}
        entry.update(overrides)
        node = _block_under(data, "live_guard")
        node["session_tools"] = [entry]
        node.setdefault("allowlist", "/a-place-outside-every-tree/a-list-of-names")
        return data

    return mutate


def _a_session_tool_with_no_allowlist(data: Block) -> Block:
    """§ 21's facet carrying an entry and no file for the names that clear it.

    ⛔ The one plant of this facet the helper above cannot write, since that one
    supplies the sibling deliberately: what this breaks is the requirement
    itself, which has no key line of its own to mutate.
    """
    node = _block_under(data, "live_guard")
    node["session_tools"] = [{"command": "a-command-that-opens-a-session"}]
    node.pop("allowlist", None)
    return data


def _an_unbounded_call_of(**overrides: Value) -> Mutation:
    """§ 22's facet carried as one entry, with the stated keys replaced.

    Written out rather than borrowed from whichever example names an unbounded
    command, for the reason `_a_session_tool_of` above is: an example states a
    project's own commands, and a plant that broke one key of a borrowed entry
    would redden on whichever other entry that project also wrote.

    ⚠️ The entry carries `bound` by default, so a plant that drops `command`,
    `reason` or `args_match` reddens on the key it was written for rather than on
    § 22's one-of-two rule -- and the plants for that rule state the pair
    themselves.
    """

    def mutate(data: Block) -> Block:
        entry: Block = {
            "command": "a-command-whose-output-nothing-bounds",
            "bound": "--A-BOUNDING-FLAG 200",
            "reason": "what one call of it would put in the window",
        }
        entry.update(overrides)
        _block_under(data, "context_guard")["unbounded"] = [entry]
        return data

    return mutate


def _an_unbounded_call_stating(*stated: str) -> Mutation:
    """§ 22's facet carrying an entry that states neither route past it, or both.

    ⛔ The one rule the helper above cannot plant, since that one supplies
    `bound` deliberately: what this breaks is the exclusive pair, which has no
    single key line to mutate.
    """

    def mutate(data: Block) -> Block:
        entry: Block = {
            "command": "a-command-whose-output-nothing-bounds",
            "reason": "what one call of it would put in the window",
        }
        for key in stated:
            entry[key] = (
                "--A-BOUNDING-FLAG 200" if key == "bound" else "a-bounded-form-to-run"
            )
        _block_under(data, "context_guard")["unbounded"] = [entry]
        return data

    return mutate


def _a_bounded_form_that_is_blank(data: Block) -> Block:
    """§ 22's entry taking the `instead` route, with nothing written in it.

    ⛔ Written out rather than taken from `_an_unbounded_call_of`, which supplies
    `bound`: overriding that key to nothing leaves both stated, so the plant
    would redden on the exclusive pair and assert nothing about this key.
    """
    _block_under(data, "context_guard")["unbounded"] = [{
        "command": "a-command-whose-output-nothing-bounds",
        "instead": "   ",
        "reason": "what one call of it would put in the window",
    }]
    return data


def _a_replaced_result_with_no_sidecar(data: Block) -> Block:
    """§ 22's limit stated with nowhere to write what a replacement replaces.

    ⛔ The requirement itself rather than a key's shape, which is why it is a
    mutation of its own: there is no `sidecar_dir` line to break where the whole
    defect is that none was written.
    """
    node = _block_under(data, "context_guard")
    node["result_limit_chars"] = 20000
    node.pop("sidecar_dir", None)
    return data


def _two_sharing_one_name(data: Block) -> Block:
    """§ 10's list carrying two entries under one `shared_as`."""
    first = as_blocks(_block_under(
        _a_resource_of(shared_as="docker", probe=None)(data), "branch_model"
    )["exclusive_resources"])[0]
    _block_under(data, "branch_model")["exclusive_resources"] = [
        first, {**first, "name": "another thing"}]
    return data


def _a_resource_of(**overrides: Value) -> Mutation:
    """§ 10's facet carried as one entry, with the stated keys replaced.

    Written out rather than borrowed from whichever example carries a resource,
    for the reason `_a_local_check_of` is: an example states a project's two
    resources, and a plant that broke one key of a borrowed entry would redden on
    whichever other entry of that list the project also wrote.

    ⛔ A key whose override is `None` is **written** with nothing after it rather
    than removed, the two being one value once a mapping is parsed -- and the
    blank form is the one a reader asking for truthiness lets through.
    """

    def mutate(data: Block) -> Block:
        entry: Block = {
            "name": "what is held",
            "cap": 1,
            "subject": "tree",
            "claimed_by": "a-command-that-claims-it",
            "probe": "a-command-that-counts-them",
            "ttl": 600,
        }
        entry.update(overrides)
        _block_under(data, "branch_model")["exclusive_resources"] = [entry]
        return data

    return mutate


def _a_runner_of(**overrides: Value) -> Mutation:
    """§ 2's `host.runner` written whole, with the stated keys replaced.

    Written out rather than borrowed from whichever example states the block,
    for the reason `_a_resource_of` is: a plant that broke one key of a borrowed
    block would redden on whatever else that project's block left out and prove
    nothing about the branch it was written for.

    ⛔ A key whose override is `None` is **written** with nothing after it rather
    than removed, the two being one value once a mapping is parsed -- and the
    blank form is the one a reader asking for truthiness lets through.

    ⚠️ The green side of this block is asserted separately, by the examples and
    by the absent-case arm: a refusal widened until it rejected a legitimate
    runner statement would redden the load rather than passing quietly.
    """

    def mutate(data: Block) -> Block:
        block: Block = {
            "label": "a-runner-label",
            "concurrent_jobs": 1,
            "budget_minutes": 30,
            "supersedes": "a-supersession-group",
        }
        block.update(overrides)
        _block_under(data, "host")["runner"] = block
        return data

    return mutate


def _a_title_form_of(**overrides: Value) -> Mutation:
    """§ 2's `host.pull_request_title` written whole, with the stated keys replaced.

    Written out rather than borrowed from the example that states the block, for
    `_a_runner_of`'s reason: a plant breaking one key of a borrowed block reddens
    on whatever else that project left out and proves nothing about its branch.

    ⛔ A key whose override is `None` is **written** with nothing after it rather
    than removed, which is the form a reader asking for truthiness lets through.
    """

    def mutate(data: Block) -> Block:
        block: Block = {
            "reference": f"[A-KEY-{PLACEHOLDER}]",
            "repeated": True,
            "into": [ANY_REF],
        }
        block.update(overrides)
        _block_under(data, "host")["pull_request_title"] = block
        return data

    return mutate


def _mirroring_both_ways(data: Block) -> Block:
    """An entry stating a `mirrors` and a `jobs` list together."""
    first = _first_check(data, {"workflow": "Planted", "mirrors": "a-mirrored-command"},
                         stating="mirrors")
    first["jobs"] = [{"job": "a-job", "mirrors": "a-second-command"}]
    return data


def _a_job_list_of(jobs: Value) -> Mutation:
    """An entry whose `jobs` is the stated value, and which mirrors nothing else.

    `mirrors` is cleared rather than left in place, so each of these reddens on
    the branch it was written for instead of on the exclusivity refusal above --
    which is the way a plant goes quietly wrong: it fails, the key it names is
    the one expected, and the branch it was meant to assert is never reached.
    """

    def mutate(data: Block) -> Block:
        first = _first_check(data, {"workflow": "Planted"})
        first.pop("mirrors", None)
        first["jobs"] = jobs
        return data

    return mutate


def _a_path_filter_of(paths: Value, instead: Block | None = None) -> Mutation:
    """An entry whose own `paths` is the stated value.

    ⚠️ `None` is a plant here and not a no-op: the key is written with nothing
    after it, which is a different shape from the key being absent, and the two
    are the same value once a mapping is parsed. A reader asking for the value
    rather than for the key reads the first as the second -- measured on this
    change, where the filter was held by its value and `paths:` passed blank.

    ⚠️ `instead` writes keys onto the entry **without** a `paths` beside them,
    which is the one shape this helper could not otherwise state: the sense's
    own key written one level too high, where there is no `paths` for a reader
    to refuse on.
    """

    def mutate(data: Block) -> Block:
        first = _first_check(data, {"workflow": "Planted", "mirrors": "a-mirrored-command"})
        if instead is None:
            first["paths"] = paths
        else:
            first.pop("paths", None)
            first.update(instead)
        return data

    return mutate


def _a_trigger_of(triggers: Value) -> Mutation:
    """An entry whose `triggers` is the stated value.

    ⚠️ The green side is asserted by every example and by this project's own
    configuration, which between them carry the single-string form, the list
    form and a pattern with a type clause -- so an arm widened until it refused
    a legitimate trigger reddens the load rather than passing quietly.

    ⛔ **One green shape none of them is in**, so it is asserted on its own: an
    entry stating no `triggers` at all. § 2 marks the key neither required nor
    defaulted, and a reader that refused the absence would refuse an adopter's
    first entry -- written before anybody tells them the key exists.
    """

    def mutate(data: Block) -> Block:
        first = _first_check(data, {"workflow": "Planted", "mirrors": "a-mirrored-command"})
        first["triggers"] = triggers
        return data

    return mutate


def _two_entries_keyed_on_one_workflow(data: Block) -> Block:
    """§ 2's key stated twice, the two entries differing in what they mirror.

    ⛔ They differ in `mirrors` on purpose: a reader deduplicating whole entries
    lets exactly this one through, and measured on the reader before this rule
    the per-command map answered *the `A run` workflow* for **both** commands --
    one name for two entries, with nothing saying which answered. ⚠️ So the
    refusal has to be the **name's** and never the content's, and it is not an
    ordering defect: ordering decides a different shape, one command mirrored by
    two entries, which this rule does not reach.
    """
    _block_under(data, "host")["checks"] = [
        {"workflow": "A planted workflow", "mirrors": "the-first-command",
         "triggers": "pull_request -> *"},
        {"workflow": "A planted workflow", "mirrors": "the-second-command",
         "triggers": "pull_request -> *"},
    ]
    return data


def _one_entry_stated_twice(data: Block) -> Block:
    """The same entry written out twice, verbatim.

    ⛔ The other direction of the pair above and not the same plant: this one a
    whole-entry deduplication absorbs in silence, where the one above survives
    it. § 2 makes the key the thing that may not repeat, so both are refused on
    the name and neither on the content beside it.
    """
    entry: Block = {"workflow": "A planted workflow", "mirrors": "a-mirrored-command",
                    "triggers": "pull_request -> *"}
    _block_under(data, "host")["checks"] = [entry, dict(entry)]
    return data


CHANGE, MERGED = "pull_request -> *", "push -> main"


def _watching(entry: Block, mode: Value = "radius", radius: Value = "read", **selection: Value
              ) -> Block:
    return {"levels": {"radius": {"mode": radius}},
            "host": {"selection": {"mode": mode, "watched_by_all": ["all.py"], **selection},
                     "checks": [entry]}}


def _what_a_check_watches(check: _Check) -> None:
    lists: Block = {"paths": ["a.py", "a.md"], "imports": ["b.py"]}
    own: Block = {"trigger": CHANGE, **lists}
    entry: Block = {"workflow": "A run", "mirrors": "one", "triggers": [own, MERGED]}
    read = mirrored_runs(_watching(entry))[0]
    plain = mirrored_runs({"host": {"checks": [{**entry, "triggers": [CHANGE, MERGED]}]}})[0]
    check("a trigger that states its own paths reads back as the pattern it states",
          read["triggers"] == plain["triggers"] == [CHANGE, MERGED], repr(read["triggers"]))
    check("and a trigger stated alone reads back as one pattern",
          defined_runs(_watching({**entry, "triggers": own}))[0]["triggers"] == CHANGE)
    check("what a check watches is on its record, and nothing is where none is stated",
          read["watches"] == lists and plain["watches"] is None, repr(read["watches"]))
    check("the filter of a change is what the check watches with what every check watches",
          read["change_paths"] == {"excluding": False, "globs": ["a.md", "a.py", "all.py", "b.py"]},
          repr(read["change_paths"]))
    check("a missing imports list is an empty one",
          mirrored_runs(_watching({**entry, "triggers": [
              {"trigger": CHANGE, "paths": ["a.py"]}, MERGED]}))[0]["watches"]
          == {"paths": ["a.py"], "imports": []})
    steps: Block = {"workflow": "A group", "triggers": [CHANGE, MERGED], "jobs": [
        {"job": "a", STEP: "First", "mirrors": "two", "watches": {"paths": ["one.py"]}},
        {"job": "a", STEP: "Second", "mirrors": "three", "watches": {"paths": ["two.py"]}}]}
    shared = mirrored_runs(_watching(steps))
    check("each check of a shared job watches its own files, and the workflow all of them",
          [record["watches"] for record in shared]
          == [{"paths": ["one.py"], "imports": []}, {"paths": ["two.py"], "imports": []}]
          and [_must_block(record["change_paths"])["globs"] for record in shared]
          == [["all.py", "one.py"], ["all.py", "two.py"]]
          and _must_block(defined_runs(_watching(steps))[0]["change_paths"])["globs"]
          == ["all.py", "one.py", "two.py"], repr(shared))
    partly: Block = {**steps, "jobs": [as_blocks(steps["jobs"])[0],
                                       {"job": "a", STEP: "Second", "mirrors": "three"}]}
    halves = [record["change_paths"] for record in mirrored_runs(_watching(partly))]
    check("a shared job with a check that states no list has no filter, and each check its own",
          defined_runs(_watching(partly))[0]["change_paths"] is None
          and _must_block(halves[0])["globs"] == ["all.py", "one.py"] and halves[1] is None,
          repr(halves))
    for on_change, on_push, held in (
            ("main", "main", True), ("release/1", "release/*", True), ("*", "main", True),
            ("*", "*", True), ("*", "release/*", False), ("main", "release/*", False)):
        reached: Block = {**entry, "triggers": [
            {"trigger": f"pull_request -> {on_change}", **lists}, f"push -> {on_push}"]}
        check(f"a change to `{on_change}` with a run after a push to `{on_push}` "
              + ("is filtered" if held else "is not filtered"),
              (mirrored_runs(_watching(reached))[0]["change_paths"] is not None) == held)
    unset: Block = {**_watching(entry), "host": {"checks": [entry]}}
    unfiltered: tuple[tuple[str, Block], ...] = (
        ("with the setting off", _watching(entry, mode="none")),
        ("with no setting stated", unset),
        ("with no radius read", _watching(entry, radius="none")),
        ("with no run after a merge", _watching({**entry, "triggers": [own]})),
        ("with no run after a merge for a job one of whose checks states no list",
         _watching({**partly, "triggers": [CHANGE]})))
    for name, data in unfiltered:
        check(f"{name} no change is filtered",
              mirrored_runs(data)[0]["change_paths"] is None)
    check("a check that states no list needs no run after a merge",
          selection_stop(_watching(entry), host_selection(_watching(entry)), defined_runs(
              {"host": {"checks": [entry, {"workflow": "Body", "triggers": CHANGE}]}})) is None)

    def refused_at(data: Block) -> str:
        try:
            host_selection(data)
            defined_runs(data)
        except ConfigError as refused:
            return refused.key
        return "nothing"

    at = "host.checks[0].triggers"
    unmarked: Block = {"host": {"selection": {"mode": "radius"}, "checks": []}}
    refusals: tuple[tuple[str, Block, str], ...] = (
        ("lists on a push", _watching({**entry, "triggers": [
            CHANGE, {"trigger": MERGED, "paths": ["a.py"]}]}), f"{at}[1]"),
        ("an unknown field beside the lists",
         _watching({**entry, "triggers": [{**own, "files": ["a"]}, MERGED]}), f"{at}[0]"),
        ("a trigger block with no trigger",
         _watching({**entry, "triggers": [{"paths": ["a.py"]}, MERGED]}), at),
        ("a trigger block with no paths",
         _watching({**entry, "triggers": [{"trigger": CHANGE, "imports": ["a.py"]}, MERGED]}),
         f"{at}[0].paths"),
        ("a glob written as a string",
         _watching({**entry, "triggers": [{"trigger": CHANGE, "paths": "a.py"}, MERGED]}),
         f"{at}[0].paths"),
        ("a filter on the entry beside its lists",
         _watching({**entry, "paths": ["a.py"]}), "host.checks[0].paths"),
        ("a filter on the entry beside what its steps watch",
         _watching({**steps, "paths": ["a.py"]}), "host.checks[0].paths"),
        ("a filter on a job beside the lists of its workflow", _watching({
            "workflow": "By jobs", "triggers": [own, MERGED],
            "jobs": [{"job": "a", "mirrors": "two", "paths": ["a"]}]}),
         "host.checks[0].jobs[0].paths"),
        ("two triggers of a change that watch different files", _watching({
            **entry, "triggers": [own, "pull_request(edited) -> *", MERGED]}), at),
        ("the lists of a workflow whose checks are steps",
         _watching({**steps, "triggers": [own, MERGED]}), at),
        ("what a job with no step watches", _watching({
            "workflow": "By jobs", "triggers": [CHANGE, MERGED],
            "jobs": [{"job": "a", "mirrors": "two", "watches": {"paths": ["a"]}}]}),
         "host.checks[0].jobs[0].watches"),
        ("an unknown mode", _watching(entry, mode="all"), "host.selection"),
        ("an unknown key of the setting", _watching(entry, watched=["a"]), "host.selection"),
        ("an empty list of the setting", _watching(entry, read_by_none=[]),
         "host.selection.read_by_none"),
        ("a selection with no files every check watches",
         unmarked, "host.selection.watched_by_all"))
    for name, data, key in refusals:
        found = refused_at(data)
        check(f"{name} is refused", found == key, f"refused at {found!r}")


def _an_entry_whose_workflow_is(name: Value) -> Mutation:
    """An entry whose `workflow` is the stated value, the key it is keyed on."""

    def mutate(data: Block) -> Block:
        first = _first_check(data, {"mirrors": "a-mirrored-command"})
        first["workflow"] = name
        return data

    return mutate


def _a_mirrors_of(mirrors: Value) -> Mutation:
    """An entry whose `mirrors` is the stated value, its jobs left out."""

    def mutate(data: Block) -> Block:
        first = _first_check(data, {"workflow": "Planted"})
        first.pop("jobs", None)
        first["mirrors"] = mirrors
        return data

    return mutate


def _mirroring_both_ways_one_blank(data: Block) -> Block:
    """Both forms on one entry, with the `mirrors` written blank.

    The arm a value-read exclusivity rule lets through: blank, the key satisfies
    *states no command* and *states no jobs beside a command* at once, so the
    entry states both forms and is read as stating one.
    """
    first = _first_check(data, {"workflow": "Planted"})
    first["mirrors"] = None
    first["jobs"] = [{"job": "a-job", "mirrors": "a-second-command"}]
    return data


def _unreadable_mirrors(data: Block) -> Block:
    """A `mirrors` that is no command at all, the list form having its own."""
    first = _first_check(data, {"workflow": "Planted"})
    first["mirrors"] = {"command": "a-command"}
    return data


def _cuts_trees_nowhere(data: Block) -> Block:
    """§ 10's placement rule, which needs both keys to be wrong together.

    `kind` is set as well as `tree_dir` cleared, because the examples are not
    all `worktree` and a plant that only cleared the path would pass against
    whichever one the fixture happened to pick.
    """
    model = _block_under(data, "branch_model")
    model["kind"] = "worktree"
    model["tree_dir"] = None
    return data


def _in_tree_and_uncommitted(data: Block) -> Block:
    """§ 11's in-tree rule, broken in the one way that needs three keys."""
    _block_under(_block_under(data, "context"), "artifacts").update(
        {"carrier": "file", "dir": ".claude/artifacts", "committed": False}
    )
    _block_under(data, "branch_model")["kind"] = "worktree"
    return data


def _committed_with_no_directory(data: Block) -> Block:
    """§ 11's default store is under the common git directory, which no commit carries."""
    artifacts = _block_under(_block_under(data, "context"), "artifacts")
    artifacts.update({"carrier": "file", "committed": True})
    artifacts.pop("dir", None)
    return data


def _an_in_place_memory_project() -> Block:
    """A project that runs the memory third and cuts no tree.

    ⛔ Built from two shipped examples rather than written here, and built at all
    because no single example is in this state: every one that runs the memory
    third cuts a tree per item, so § 25's *this key decides nothing* line would be
    a branch nothing could fail. ⚠️ Both halves are found by the value they carry
    rather than named, which is the rule `_a_valid_example` above follows.
    """
    pinned = _example_meeting(f"{MEMORY_KEY}.carrier", "path")
    in_place = _example_meeting("branch_model.kind", "in_place")
    if pinned is None or in_place is None:
        return {}
    return _with(dict(pinned), "branch_model", in_place["branch_model"])


def _refused_or_reported(data: Block) -> list[str]:
    """What `unavailable()` reports for `data`, or the one refusal it raised."""
    if not data:
        return ["no example carries the halves this fixture is built from"]
    with open_surface(SURFACE) as handle:
        facts = surface_facts(handle.read())
    try:
        return _resolve(data, EXAMPLES, facts, False).unavailable()
    except ConfigError as error:
        return [f"refused {error.key}"]


def _committed(ready_writer: str | None, **values: Value) -> Mutation:
    """A mutation giving an example a `ready` status written `ready_writer`, and
    the commitment value blocks named -- or no `ready` status where it is None.

    ⛔ The status word is a placeholder rather than any example's, so the
    fixture names no tracker's vocabulary.
    """

    def mutate(data: Block) -> Block:
        statuses = [
            s for s in _must_list(data.get("statuses") or [])
            if _must_block(s).get("role") != COMMITTED_ROLE
        ]
        if ready_writer is not None:
            statuses.insert(
                1, {"name": "<committed>", "role": COMMITTED_ROLE, "writer": ready_writer}
            )
        data["statuses"] = statuses
        for value, block in values.items():
            _block_under(data, "work_item")[value] = block
        return data

    return mutate


def _commitment_of(ready_writer: str | None, **values: Value) -> Block:
    """What `--commitment` answers for an example `_committed` reshaped."""
    with open_surface(SURFACE) as handle:
        facts = surface_facts(handle.read())
    data = _committed(ready_writer, **values)(_a_valid_example())
    return _resolve(data, EXAMPLES, facts, False).commitment()


def _a_role_no_status_maps() -> str:
    """A role § 4.2 states that the example `_a_valid_example` maps no status to.

    ⛔ Derived from the surface and the example together, because a literal here
    is one rename away from sending its plant into the **vocabulary** branch
    under the same key -- which reads green while asserting nothing about the
    agreement between `reversals` and `statuses` (§ 32). ⚠️ Raises rather than
    answering where the example maps every role the surface states: there is then
    no such role to plant, and a plant built on a fallback would assert whatever
    the fallback happened to be.
    """
    mapped = {
        status.get("role")
        for status in _must_list(_absent_as(_get(_a_valid_example(), "statuses"), []))
        if isinstance(status, dict)
    }
    for role in facts_for("role"):
        if role not in mapped:
            return role
    raise ConfigError(
        "statuses",
        "the example maps every role the surface states, so § 32's "
        "target-no-status-maps plant has no role to aim at and would assert "
        "nothing. Plant it against an example that maps a subset.",
    )


def _a_role_some_status_maps() -> str:
    """A role the example `_a_valid_example` **does** map a status to (§ 4.2).

    ⛔ The complement of `_a_role_no_status_maps` above, and derived for the same
    reason: § 33's batch plant needs an advance that gets **past** the
    role-no-status-maps branch, so a literal here is one example away from being
    refused by that branch instead — which reads green under the same key while
    asserting nothing about the rule it was written for.
    """
    for status in _must_list(_absent_as(_get(_a_valid_example(), "statuses"), [])):
        role = status.get("role") if isinstance(status, dict) else None
        if isinstance(role, str) and role in facts_for("role"):
            return role
    raise ConfigError(
        "statuses",
        "the example maps no role the surface states, so § 33's batch plant has "
        "no advance to aim at and would assert nothing.",
    )


def _a_workflow_the_example_states() -> str:
    """A workflow name `_a_valid_example`'s own `host.checks` carries (§ 2).

    ⛔ Derived rather than written, for `_a_role_no_status_maps`'s reason: a
    § 33 plant aimed past the workflow-agreement branch has to carry a name that
    branch accepts, and a literal is one example away from being refused there
    instead — green under a key that says nothing about the arm planted for.
    """
    with open_surface(SURFACE) as handle:
        facts = surface_facts(handle.read())
    stated = sorted(_workflows_anywhere(_a_valid_example(), facts))
    if not stated:
        raise ConfigError(
            "host.checks",
            "the example states no workflow, so § 33's input plants have no name "
            "to carry past the workflow-agreement branch and would assert nothing.",
        )
    return stated[0]


def _a_choice(**overrides: Value | _Absent) -> Block:
    """One § 33 choice, minimal and correct."""
    choice: dict[str, Value | _Absent] = {
        "name": "scope", "values": ["some", "all"], "default": "some",
        "warnings": {"all": "slow"},
    }
    choice.update(overrides)
    if "values" in overrides and "warnings" not in overrides:
        choice.pop("warnings")
    return _present(choice)


def _a_side_choice(**overrides: Value | _Absent) -> Block:
    """One § 33 choice between § 35's two sides, earlier first by default.

    ⛔ Its values read off the surface, for `_the_sides`'s reason.
    """
    before, after = _the_sides()
    choice: dict[str, Value | _Absent] = {
        "name": "side", "values": [before, after], "default": before,
        "warnings": {after: "the new code serves first"},
    }
    choice.update(overrides)
    return _present(choice)


def _a_tree_condition(**overrides: Value | _Absent) -> Block:
    """One § 33 tree condition, minimal and correct."""
    condition: dict[str, Value | _Absent] = {"condition": "clean", "holds": "deploy"}
    condition.update(overrides)
    return _present(condition)


def _an_example_stating_a_tier() -> tuple[Block, str]:
    """An example whose `test_tiers` states a tier, and that tier's name (§ 31).

    ⛔ Found rather than named, for `_a_valid_example`'s reason; raises where no
    example states one, since the green arm of § 33's `tier` check would then
    assert nothing.
    """
    for path in _examples():
        with open(path, encoding="utf-8") as handle:
            data = _must_block(_load_yaml(handle.read(), CONFIG_PATH))
        tiers = sorted(_stated_tier_names(data))
        if tiers:
            return data, tiers[0]
    raise ConfigError(
        "test_tiers",
        "no example states a tier, so § 33's `tier` check has no green arm.",
    )


def _surface_advance_outcomes() -> dict[str, bool]:
    """§ 33's outcome table, read back: each outcome and whether it releases.

    ⛔ Read off the subsection's own rows -- a backticked word in the first cell
    and `yes` or `no` in the last -- so the suite compares the carrier's literal
    with what the surface states rather than with a third copy written here.
    """
    with open_surface(SURFACE) as handle:
        text = handle.read()
    start = text.find("### What an advance requires, and what holds it")
    if start < 0:
        return {}
    end = text.find("\n### ", start + 1)
    rows: dict[str, bool] = {}
    for line in text[start:end].splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if (
            len(cells) == 3
            and re.fullmatch(r"`[a-z]+`", cells[0])
            and cells[2] in ("yes", "no")
        ):
            rows[cells[0].strip("`")] = cells[2] == "yes"
    return rows


def _no_facts() -> Facts:
    """A `Facts` that states nothing, for a reading held apart from the surface's."""
    return {
        "defaults": {}, "enums": {}, "lists": {}, "required": {}, "required_when": {},
        "absent_reason": {}, "private": {}, "private_blocks": {}, "unread": {},
        "suggested": {}, "procedure": {},
        "ports": {}, "per_root": [], "declared": set(),
    }


def _opens_with_a_mapping(value: Value) -> bool:
    """Whether `value` is a list whose first entry is a mapping."""
    return isinstance(value, list) and bool(value) and isinstance(value[0], dict)


def _rules_files_suite(check: _Check) -> None:
    """§ 38's `rules_files`: both figures answered for a project stating neither, and whether
    each was stated or defaulted kept for the report, in the single and the collection form."""
    print("\n§ 38, what one rules file may hold, answered whether or not a project states it:")
    paths = (RULES_FILES_CEILING, RULES_FILES_ON_DEMAND)
    with open(os.path.join(EXAMPLES, "none.yaml"), encoding="utf-8") as handle:
        base = _must_block(_load_yaml(handle.read(), "none.yaml"))
    _must_block(base["documents"]).pop("rules_files", None)

    def loaded(document: Block) -> Config:
        return load_text(_dump_yaml(document, sort_keys=False), EXAMPLES)

    silent = loaded(copy.deepcopy(base))
    shown = {path: silent.facts["defaults"].get(path) for path in paths}
    check("a project stating neither figure is answered the surface's defaults, under "
          "`carrier: none`",
          silent.get("documents.carrier") == "none"
          and all(isinstance(value, int) for value in shown.values())
          and {path: silent.get(path) for path in paths} == shown, f"read {shown!r}")
    check("and both are kept as defaulted", set(paths) <= silent.defaulted,
          f"kept {sorted(silent.defaulted)!r}")
    stating = copy.deepcopy(base)
    _must_block(stating["documents"])["rules_files"] = {"ceiling": 9, "on_demand": 8}
    stated = loaded(stating)
    check("a stated figure is read, and neither is kept as defaulted",
          [stated.get(path) for path in paths] == [9, 8] and not set(paths) & stated.defaulted,
          f"kept {sorted(stated.defaulted)!r}")
    half = copy.deepcopy(base)
    _must_block(half["documents"])["rules_files"] = {"ceiling": 9}
    one = loaded(half)
    check("one stated and one not are told apart",
          RULES_FILES_CEILING not in one.defaulted and RULES_FILES_ON_DEMAND in one.defaulted,
          f"kept {sorted(one.defaulted)!r}")
    with open(os.path.join(EXAMPLES, "trello.yaml"), encoding="utf-8") as handle:
        several = _must_block(_load_yaml(handle.read(), "trello.yaml"))
    _must_block(several["documents"]).pop("rules_files", None)
    project = loaded(several)
    check("in the collection form every root answers defaulted, the second as the first",
          len(project.views) > 1
          and all(set(paths) <= view.defaulted for view in project.views.values())
          and set(paths) <= project.defaulted,
          f"kept {[(key, sorted(view.defaulted)) for key, view in project.views.items()]!r}")


def _a_radius_of(**overrides: Value | _Absent) -> Block:
    radius: dict[str, Value | _Absent] = {
        "mode": RADIUS_READ, "guarded": ["src/auth/**"], "irreversible": []}
    radius.update(overrides)
    return _stated(radius)


def _unread_suite(check: _Check) -> None:
    """§ 46: the settings a verified loop reads, and the `# unread` mark.

    ⛔ The first arm is the item's own acceptance: a configuration stating none
    of § 46's keys reads exactly as one stating every one at its default, which
    is the state every configuration written before § 46 is in. The rest hold
    the mark both ways -- a stated non-default resolves to the default and is
    reported, a misspelt one is refused rather than resolved -- and the two
    values no marker reaches, the critics and the budget.
    """
    print("\n§ 46, the settings a verified loop reads, and the default each one keeps:")
    section_keys = ("contract", "critics", "critic_areas", "qa_passes", "goal", "orchestration", "merge")
    with open(os.path.join(EXAMPLES, "none.yaml"), encoding="utf-8") as handle:
        stated = _must_block(_load_yaml(handle.read(), "none.yaml"))
    check("the example the plants start from states every § 46 key",
          all(key in stated for key in section_keys), f"carries {sorted(stated)!r}")
    silent = {key: value for key, value in stated.items() if key not in section_keys}

    def loaded(document: Block) -> Config:
        return load_text(_dump_yaml(document, sort_keys=False), EXAMPLES)

    at_defaults, unstated = loaded(copy.deepcopy(stated)), loaded(copy.deepcopy(silent))
    check("a configuration stating none of § 46's keys resolves to the same facts "
          "as one stating each at its default",
          unstated.data == at_defaults.data,
          f"read {unstated.data!r}")
    check("and reports the same, so no role reads it differently",
          unstated.unavailable() == at_defaults.unavailable())
    check("and nothing is reported as unread", unstated.unread == {} and at_defaults.unread == {},
          f"reported {unstated.unread!r} and {at_defaults.unread!r}")
    check("the budget a project states nothing about is three",
          unstated.get("goal.budget") == 3, f"read {unstated.get('goal.budget')!r}")

    planted = copy.deepcopy(stated)
    _must_block(planted["goal"])["on_spent"] = "ask"
    planted["critics"] = 2
    held = loaded(planted)
    check("a stated non-default resolves to the default",
          held.get("goal.on_spent") == "stop", f"read {held.get('goal.on_spent')!r}")
    check("and a stated number of critics is read, the key carrying no mark",
          held.get("critics") == 2, f"read {held.get('critics')!r}")
    check("the critics of a project that states nothing about areas are given none",
          unstated.get("critic_areas") == "none", f"read {unstated.get('critic_areas')!r}")
    by_change = copy.deepcopy(stated)
    by_change["critic_areas"] = "by_change"
    given_areas = loaded(by_change)
    check("and areas a project asks for are read, the key carrying no mark",
          given_areas.get("critic_areas") == "by_change" and given_areas.unread == {},
          f"read {given_areas.get('critic_areas')!r}, unread {given_areas.unread!r}")
    check("and the value it stated is kept for the report",
          held.unread == {"goal.on_spent": "ask"},
          f"kept {held.unread!r}")
    check("and the report reaches `unavailable`, naming the value and § 46 by its number",
          any("`goal.on_spent` is stated as 'ask'" in line and line.endswith("(§ 46).")
              for line in held.unavailable()))

    blank = copy.deepcopy(stated)
    _must_block(blank["goal"])["on_spent"] = None
    silent_blank = loaded(blank)
    check("a marked key written blank takes the default, with nothing reported as stated",
          silent_blank.get("goal.on_spent") == "stop" and silent_blank.unread == {},
          f"read {silent_blank.get('goal.on_spent')!r}, unread {silent_blank.unread!r}")

    # § 49's setting is read, and its tiers are an optional limit on what it admits.
    a_tier: Block = {"name": "docs", "paths": ["docs/**"], "max_changed_lines": 40,
                     "max_deleted_lines": 10}
    policy = copy.deepcopy(stated)
    policy["merge"] = {"mode": "auto_when_proven", "tiers": [a_tier]}
    admitted = loaded(policy)
    check("a stated `auto_when_proven` is read rather than resolved, the key carrying no mark",
          admitted.get("merge.mode") == "auto_when_proven" and admitted.unread == {}
          and admitted.get("merge.tiers") == [a_tier],
          f"read {admitted.get('merge.mode')!r}, unread {admitted.unread!r}")
    policy["merge"] = {"mode": "auto_when_proven"}
    unlimited = loaded(policy)
    check("and it loads with no `merge.tiers`, which states no path or size limit",
          unlimited.get("merge.mode") == "auto_when_proven" and unlimited.unread == {}
          and unlimited.get("merge.tiers") is None,
          f"read {unlimited.get('merge.mode')!r}, tiers {unlimited.get('merge.tiers')!r}")

    # ⛔ The collection form, whose views share every block with the project's
    # dict and with each other: a key resolved in place at the first root left
    # the rest nothing to record. Nested and top-level keys both, since only
    # the nested ones are shared.
    collection = _a_collection_example()
    check("an example carries named roots, so the collection arm has a subject",
          bool(collection))
    if collection:
        several = copy.deepcopy(_must_block(collection))
        several["goal"] = {**_must_block(several.get("goal") or {}), "on_spent": "ask"}
        several["critics"] = 2
        wanted: dict[str, Value] = {"goal.on_spent": "ask"}
        project = loaded(several)
        check("in the collection form the project's record holds every stated value",
              project.unread == wanted, f"kept {project.unread!r}")
        check("and so does every root's own view, each resolved to the default",
              len(project.views) > 1 and all(
                  view.unread == wanted and view.get("critics") == 2
                  and view.get("goal.on_spent") == "stop"
                  for view in project.views.values()),
              f"kept {[(k, v.unread) for k, v in project.views.items()]!r}")

    budget = copy.deepcopy(stated)
    _must_block(budget["goal"])["budget"] = 5
    read = loaded(budget)
    check("a stated budget is read rather than resolved, the key carrying no mark",
          read.get("goal.budget") == 5 and read.unread == {},
          f"read {read.get('goal.budget')!r}, unread {read.unread!r}")
    check("the attempts a project states nothing about are one",
          unstated.get("orchestration.attempts") == 1,
          f"read {unstated.get('orchestration.attempts')!r}")
    several_attempts = copy.deepcopy(stated)
    several_attempts["orchestration"] = {**_must_block(several_attempts.get("orchestration")
                                                       or {}), "attempts": 3}
    tried = loaded(several_attempts)
    check("a stated attempt count is read rather than resolved, the key carrying no mark",
          tried.get("orchestration.attempts") == 3 and tried.unread == {},
          f"read {tried.get('orchestration.attempts')!r}, unread {tried.unread!r}")
    check("the width a project states nothing about is one",
          unstated.get("orchestration.width") == 1,
          f"read {unstated.get('orchestration.width')!r}")
    widened = copy.deepcopy(stated)
    widened["orchestration"] = {**_must_block(widened.get("orchestration") or {}),
                                "milestone": "workflow", "width": 3}
    wide = loaded(widened)
    check("a stated width and a stated milestone mechanism are read rather than resolved (§ 51)",
          wide.get("orchestration.width") == 3
          and wide.get("orchestration.milestone") == "workflow" and wide.unread == {},
          f"read {wide.get('orchestration.width')!r}, unread {wide.unread!r}")
    scoped = copy.deepcopy(stated)
    scoped["contract"] = {"scope": "item"}
    item_scoped = loaded(scoped)
    check("a stated item contract is read rather than resolved, the key carrying no mark",
          item_scoped.get("contract.scope") == "item" and item_scoped.unread == {},
          f"read {item_scoped.get('contract.scope')!r}, unread {item_scoped.unread!r}")

    refusals: tuple[tuple[str, Callable[[Block], None], str], ...] = (
        ("a value outside the key's alternation, which no mark resolves away",
         lambda d: _must_block(d["merge"]).__setitem__("mode", "auto"), "merge.mode"),
        ("a list of tiers written empty, which could mean no limit or an unwritten one",
         lambda d: d.__setitem__("merge", {"mode": "auto_when_proven", "tiers": []}),
         "merge.tiers"),
        ("a list of tiers written blank, for the same reason",
         lambda d: d.__setitem__("merge", {"mode": "auto_when_proven", "tiers": None}),
         "merge.tiers"),
        ("a list of tiers under a misspelt key, which would read as no limit",
         lambda d: d.__setitem__("merge", {"mode": "auto_when_proven", "tier": [a_tier]}),
         "merge.tier"),
        ("a tier with no glob, which holds no path",
         lambda d: d.__setitem__("merge", {"mode": "auto_when_proven", "tiers": [
             {"name": "a", "paths": [], "max_changed_lines": 1, "max_deleted_lines": 0}]}),
         "merge.tiers[0]"),
        ("a tier whose bound is no whole number",
         lambda d: d.__setitem__("merge", {"mode": "auto_when_proven", "tiers": [
             {"name": "a", "paths": ["**"], "max_changed_lines": -1, "max_deleted_lines": 0}]}),
         "merge.tiers[0].max_changed_lines"),
        ("a tier's name stated twice, which the record could not tell apart",
         lambda d: d.__setitem__("merge", {"mode": "auto_when_proven", "tiers": [
             {"name": "a", "paths": ["**"], "max_changed_lines": 1, "max_deleted_lines": 0},
             {"name": "a", "paths": ["**"], "max_changed_lines": 1, "max_deleted_lines": 0}]}),
         "merge.tiers[1]"),
        ("no critic at all, which would take away the reviewing role's read",
         lambda d: d.__setitem__("critics", 0), "critics"),
        ("a count of critics written as a list of uses",
         lambda d: d.__setitem__("critics", ["qa"]), "critics"),
        ("a count of critics written as a boolean",
         lambda d: d.__setitem__("critics", True), "critics"),
        ("a misspelt value for the areas, which would otherwise read as none",
         lambda d: d.__setitem__("critic_areas", "by_changes"), "critic_areas"),
        ("a QA pass cap of zero, which asks before any critic read the work",
         lambda d: d.__setitem__("qa_passes", 0), "qa_passes"),
        ("a QA pass cap written as a boolean",
         lambda d: d.__setitem__("qa_passes", True), "qa_passes"),
        ("a budget of zero, which forbids the returns rather than bounding them",
         lambda d: _must_block(d["goal"]).__setitem__("budget", 0), "goal.budget"),
        ("a budget written as a boolean",
         lambda d: _must_block(d["goal"]).__setitem__("budget", True), "goal.budget"),
        ("a budget written as text",
         lambda d: _must_block(d["goal"]).__setitem__("budget", "3"), "goal.budget"),
        ("a budget written blank, which would hand the reading role nothing",
         lambda d: _must_block(d["goal"]).__setitem__("budget", None), "goal.budget"),
        ("an attempt count of zero, which would run no implementation",
         lambda d: d.__setitem__("orchestration", {"attempts": 0}), "orchestration.attempts"),
        ("an attempt count written as a boolean",
         lambda d: d.__setitem__("orchestration", {"attempts": True}), "orchestration.attempts"),
        ("an attempt count written as text",
         lambda d: d.__setitem__("orchestration", {"attempts": "2"}), "orchestration.attempts"),
        ("a metric goal naming no command",
         lambda d: _must_block(d["goal"]).__setitem__("source", "metric"), "goal.metric"),
        ("a grouping contract naming no grouping",
         lambda d: _must_block(d["contract"]).__setitem__("scope", "grouping"),
         "contract.grouping"),
        ("a grouping contract naming a grouping the project does not carry",
         lambda d: d.__setitem__("contract", {"scope": "grouping", "grouping": "no_such"}),
         "contract.grouping"),
        ("a grouping contract on a project planning into no grouping, the single form named",
         lambda d: d.__setitem__("contract", {"scope": "grouping", "grouping": "grouping"}),
         "contract.grouping"),
        ("a width of zero, which would run no item pipeline",
         lambda d: d.__setitem__("orchestration", {"width": 0}), "orchestration.width"),
        ("a width written as a boolean",
         lambda d: d.__setitem__("orchestration", {"width": True}), "orchestration.width"),
        ("a width written as text",
         lambda d: d.__setitem__("orchestration", {"width": "2"}), "orchestration.width"),
    )
    for label, plant, key in refusals:
        document = copy.deepcopy(stated)
        plant(document)
        try:
            loaded(document)
        except ConfigError as exc:
            check(f"{label} is refused, with the key named", exc.key == key,
                  f"named {exc.key!r}: {exc}")
        else:
            check(f"{label} is refused, with the key named", False, "loaded")

    with open_surface(SURFACE) as handle:
        surface = handle.read()
    marks: tuple[tuple[str, str], ...] = (
        ("the mark on a key with no default", "planted: a | b  # unread"),
        ("a clause meaning to be the mark and not parsing",
         "planted: a | b  # default: a; Unread: yes"),
    )
    ordered = surface_facts(
        f"{surface}\n## Planted\n\n```yaml\nplanted: a | b  # unread; default: a\n```\n"
    )
    check("the mark read before the default on the same line is still a mark",
          ordered["unread"].get("planted") == "Planted" and ordered["defaults"].get("planted") == "a",
          f"read {ordered['unread'].get('planted')!r}")
    for label, line in marks:
        try:
            surface_facts(f"{surface}\n## Planted\n\n```yaml\n{line}\n```\n")
        except ConfigError as exc:
            check(f"{label} is refused on the surface, with the key named",
                  exc.key == "planted", f"named {exc.key!r}")
        else:
            check(f"{label} is refused on the surface, with the key named", False,
                  "read as a surface")


def _suggested_suite(check: _Check) -> None:
    """§ The file itself: the `# suggested` mark, and what a project left undecided.

    ⛔ Every arm loads, which is the half an earlier configuration rests on: a key marked after it
    was written is reported by the reader and refuses nothing.
    """
    print("\nA key the surface suggests a value for (§ The file itself):")
    with open(os.path.join(EXAMPLES, "none.yaml"), encoding="utf-8") as handle:
        document = _must_block(_load_yaml(handle.read(), "none.yaml"))

    unread_radius = copy.deepcopy(document)
    _must_block(unread_radius[LEVELS_KEY]).pop("radius", None)
    open_radius = load_text(_dump_yaml(unread_radius, sort_keys=False), EXAMPLES)
    check("a configuration stating no radius mode loads, undecided, with nothing applied, and is "
          "told how to decide it",
          open_radius.undecided() == [RADIUS_MODE] and open_radius.get(RADIUS_MODE) is None
          and any(RADIUS_MODE in line and declined_by(RADIUS_MODE) in line
                  for line in open_radius.unavailable()),
          f"undecided {open_radius.undecided()!r}")

    def under(window: Block | None) -> Config:
        planted = copy.deepcopy(document)
        context = _must_block(planted["context"])
        context.pop("window", None)
        if window is not None:
            context["window"] = window
        return load_text(_dump_yaml(planted, sort_keys=False), EXAMPLES)

    def said(held: Config) -> str:
        return " ".join(line for line in held.unavailable() if WINDOW_THRESHOLD in line)

    bare = under(None)
    check("a configuration stating no threshold loads, undecided, and is told how to decide it",
          bare.undecided() == [WINDOW_THRESHOLD] and WINDOW_DECLINED in said(bare),
          f"undecided {bare.undecided()!r}; said {said(bare)!r}")
    check("and the suggestion is applied to nothing", bare.get(WINDOW_THRESHOLD) is None,
          f"resolved {bare.get(WINDOW_THRESHOLD)!r}")
    declined = under({"absent_reason": "a planted reason"})
    check("a declined threshold loads, decided, and its reason is what is reported",
          declined.undecided() == [] and "a planted reason" in said(declined)
          and "State it" not in said(declined),
          f"undecided {declined.undecided()!r}; said {said(declined)!r}")
    stated = under({"save_at": 1000})
    check("a stated threshold is decided, and reported by nothing",
          stated.undecided() == [] and not said(stated),
          f"undecided {stated.undecided()!r}; said {said(stated)!r}")

    # The command a role runs, over a project stating no threshold: it resolves and exits 0.
    import subprocess  # noqa: PLC0415 -- the one arm that runs the command itself

    with tempfile.TemporaryDirectory() as root:
        os.makedirs(os.path.join(root, os.path.dirname(CONFIG_PATH)))
        unstated = copy.deepcopy(document)
        _must_block(unstated["context"]).pop("window", None)
        with open(os.path.join(root, CONFIG_PATH), "w", encoding="utf-8") as handle:
            handle.write(_dump_yaml(unstated, sort_keys=False))
        ran = subprocess.run(
            [sys.executable, os.path.abspath(config.__file__), "--facets", "context"],
            cwd=root, capture_output=True, text=True, check=False)
        check("`--facets context` over a project stating no threshold resolves, exits 0 and "
              "names the key",
              ran.returncode == 0 and WINDOW_THRESHOLD in ran.stdout,
              f"exit {ran.returncode}: {ran.stderr or ran.stdout}")

    with open_surface(SURFACE) as handle:
        surface = handle.read()

    def planted_line(line: str) -> Facts:
        return surface_facts(f"{surface}\n## Planted\n\n```yaml\n{line}\n```\n")

    check("a value the line does not show is the one suggested, and is no default",
          planted_line("planted: a  # suggested: 7; prose")["suggested"].get("planted") == 7
          and "planted" not in planted_line("planted: a  # suggested: 7")["defaults"])
    for label, line in (
        ("a clause meaning to be the mark and not parsing", "planted: 7  # suggested 7"),
        ("the mark capitalised", "planted: 7  # Suggested"),
        ("the mark beside a default", "planted: 7  # suggested; default"),
        ("the mark beside a requirement", "planted: 7  # required; suggested"),
    ):
        try:
            planted_line(line)
        except ConfigError as exc:
            check(f"{label} is refused on the surface, with the key named",
                  exc.key == "planted", f"named {exc.key!r}")
        else:
            check(f"{label} is refused on the surface, with the key named", False,
                  "read as a surface")


_C_ONLY = (
    ("a tab after a value", "a:\n  - one\nb: value\t# a note\n"),
    ("a tab between a key's colon and its value", "host:\tgithub\n"),
    ("`[x?y]`", "a: [x?y]\n"),
)
_PYTHON_ONLY = "a: [a:]\n"
_TAB_FIRST = "a: |\n  \tone\n  two\n"
_LONE_SURROGATE = "a: \udc80\n"
_SLIP = "host:\n  kind: github\n   repo: x\n"
_YAML_1_1 = (
    "a: [yes, no, on, off, Yes, NO, true, False, ~, null, '', y, n]\n",
    "a: [010, 0o10, 0x1F, 0b101, 1_000, 190:20:30, 1.5, 1e3, 1.0e+3, .inf, -.INF, 685.230_15]\n",
    "a: 2026-12-29\nb: 2026-12-29T01:02:03Z\nc: 2026-12-29 01:02:03.5 +02:00\nd: '2026-12-29'\n",
    "base: &b {one: 1, two: 2}\nover:\n  <<: *b\n  two: 3\n",
    "a: 1\nb: 2\na: 3\n",
    "a: >\n  one\n  two\n\n  three\n    four\nb: >-\n  one\n  two\n\nc: >+\n  one\n\n\nd: 1\n",
    "a: |\n  one\n\n  two\nb: |-\n  one\n\nc: |+\n  one\n\n\nd: |2\n    one\n",
    'a: "\\t\\n\\x41\\u00e9\\U0001F600\\\\ \\"q\\" one\\\n  two"\nb: "one\n  two\n\n  three"\n',
    "a: 'it''s'\nb: one\n  two\n\n  three\nc: {d: e, f: [g, h]}\n? k\n: v\n",
    "a: \u00e9\u4e2d\U0001F600 \u2028 b\n# only a comment\n",
    "",
)


def _same_value(one: object, other: object) -> bool:
    return one == other and repr(one) == repr(other)


def _parser_suite(check: _Check) -> None:
    import yaml  # noqa: PLC0415 -- present, which every configuration read above established

    print("\nThe parser a configuration is read with:")

    @contextlib.contextmanager
    def c_loader(loader: type[object] | None) -> Iterator[None]:
        held: object = getattr(yaml, "CSafeLoader", None)
        if held is not None:
            delattr(yaml, "CSafeLoader")
        if loader is not None:
            setattr(yaml, "CSafeLoader", loader)
        try:
            yield
        finally:
            if hasattr(yaml, "CSafeLoader"):
                delattr(yaml, "CSafeLoader")
            if held is not None:
                setattr(yaml, "CSafeLoader", held)

    handed: list[str] = []

    class Recording(yaml.SafeLoader):
        def __init__(self, stream: str) -> None:
            handed.append(stream)
            super().__init__(stream)

    class Refusing(yaml.SafeLoader):
        def __init__(self, stream: str) -> None:
            raise yaml.YAMLError("the stand-in refuses everything")

    def by_the_hooks(text: str) -> Value:
        return _load_yaml(text, CONFIG_PATH)

    def answered(read: Callable[[str], Value], text: str) -> tuple[str, str]:
        try:
            return "read", repr(read(text))
        except (ConfigError, yaml.YAMLError, ValueError) as error:
            return "refused", f"{type(error).__name__}: {' '.join(str(error).split())}"

    readings: tuple[tuple[str, Callable[[str], Value]], ...] = (
        ("the hooks' reading", by_the_hooks), ("setup's reading", _loaded),
    )
    valid = "host:\n  kind: github\n"
    for label, read in readings:
        handed.clear()
        with c_loader(Recording):
            value = read(valid)
        check(f"{label} hands the text to the C parser",
              handed == [valid] and value == {"host": {"kind": "github"}},
              f"handed {handed!r}, read {value!r}")
        with c_loader(Refusing):
            kept = answered(read, valid)
            refused = answered(read, _SLIP)
        with c_loader(None):
            alone = answered(read, _SLIP)
        check(f"{label} reads what the C parser refuses with the Python one",
              kept == ("read", repr({"host": {"kind": "github"}})), f"answered {kept!r}")
        check(f"{label} refuses with the Python parser's own message",
              refused == alone and refused[0] == "refused" and "line 3, column 8" in refused[1],
              f"answered {refused!r}, against {alone!r}")

    files = [*_examples()]
    own = os.path.join(REPO_ROOT, CONFIG_PATH)
    if os.path.exists(own):
        files.append(own)
    texts = {path: Path(path).read_text(encoding="utf-8") for path in files}
    for path, text in texts.items():
        with c_loader(None):
            without: object = by_the_hooks(text)
        plain: object = yaml.safe_load(text)
        check(f"{os.path.relpath(path, REPO_ROOT)} loads the same with no C parser",
              _same_value(without, plain))

    present = hasattr(yaml, "CSafeLoader")
    check("PyYAML here has the C parser the comparisons need", present,
          "it does not, so no comparison of the two parsers ran: reinstall PyYAML from a wheel "
          "(`python3 -m pip install --force-reinstall --only-binary :all: pyyaml`)")
    if not present:
        return

    for path, text in texts.items():
        by_c: object = yaml.load(text, Loader=yaml.CSafeLoader)
        plain = yaml.safe_load(text)
        check(f"{os.path.relpath(path, REPO_ROOT)} gives the same values with both parsers",
              _same_value(by_c, plain))
    for text in _YAML_1_1:
        by_c = yaml.load(text, Loader=yaml.CSafeLoader)
        plain = yaml.safe_load(text)
        check(f"{text[:40]!r} gives the same values with both parsers", _same_value(by_c, plain),
              f"C {by_c!r}, Python {plain!r}")

    with open_surface(SURFACE) as handle:
        surface = handle.read()

    def off_the_surface() -> str:
        config._FACTS.clear()
        _SHAPES.clear()
        heads, tails = declared_shapes(surface)
        return repr((surface_facts(surface), sorted(heads), sorted(tails)))

    with_c = off_the_surface()
    with c_loader(None):
        without_c = off_the_surface()
    config._FACTS.clear()
    _SHAPES.clear()
    check("the surface states the same with both parsers", with_c == without_c)

    def takes(loader: Callable[[str], object], text: str) -> bool:
        try:
            loader(text)
        except yaml.YAMLError:
            return False
        return True

    def in_c(text: str) -> object:
        read: object = yaml.load(text, Loader=yaml.CSafeLoader)
        return read

    for label, text, by_c_alone in (
        *((label, text, True) for label, text in _C_ONLY),
        ("`[a:]`", _PYTHON_ONLY, False),
        ("a text block opening on a tab", _TAB_FIRST, False),
    ):
        check(f"{label} is read by one parser alone",
              (takes(in_c, text), takes(yaml.safe_load, text)) == (by_c_alone, not by_c_alone))
        if not by_c_alone:
            check(f"{label} still loads, as the Python parser reads it",
                  answered(by_the_hooks, text) == ("read", repr(yaml.safe_load(text))),
                  f"answered {answered(by_the_hooks, text)!r}")
    for label, text in _C_ONLY:
        for where, loader, wanted in (("loads with the C parser", yaml.CSafeLoader, "read"),
                                      ("is refused without it", None, "refused")):
            with c_loader(loader):
                outcomes = [answered(read, text)[0] for _label, read in readings]
            check(f"{label} {where}, for setup and the hooks", outcomes == [wanted] * 2,
                  f"answered {outcomes!r}")
    for label, read in readings:
        with_c_parser = answered(read, _LONE_SURROGATE)
        with c_loader(None):
            without_it = answered(read, _LONE_SURROGATE)
        check(f"{label} refuses a lone surrogate as it does without the C parser",
              with_c_parser == without_it and with_c_parser[0] == "refused",
              f"answered {with_c_parser!r}, against {without_it!r}")
    for label, text in (*_C_ONLY, ("`[a:]`", _PYTHON_ONLY), ("an indentation slip", _SLIP)):
        for where, loader in (("with the C parser", yaml.CSafeLoader), ("without it", None)):
            with c_loader(loader):
                hooks, setup = (answered(read, text) for _label, read in readings)
            check(f"{label} gets one answer from setup and the hooks, {where}",
                  hooks[0] == setup[0] and (hooks[0] == "refused" or hooks == setup),
                  f"hooks {hooks!r}, setup {setup!r}")

    _parser_process_suite(check)


_THROUGH_ONE_PARSER = """
import os, runpy, sys
side, planted, script = sys.argv[1:4]
sys.argv = sys.argv[3:]
sys.path[0] = os.path.dirname(script)
if side == "python":
    sys.modules["yaml._yaml"] = None
import yaml
if side == "python" and hasattr(yaml, "CSafeLoader"):
    sys.exit("the C parser is still there")
if side == "c":
    with open(planted, encoding="utf-8") as handle:
        text = handle.read()
    built = yaml.SafeLoader.__init__
    def refusing(self, stream):
        if stream == text:
            raise RuntimeError("the planted configuration reached the Python parser")
        built(self, stream)
    yaml.SafeLoader.__init__ = refusing
runpy.run_path(script, run_name="__main__")
"""


def _parser_process_suite(check: _Check) -> None:
    import subprocess  # noqa: PLC0415 -- the arms run the commands themselves
    from concurrent.futures import ThreadPoolExecutor  # noqa: PLC0415 -- the same arms

    scripts = os.path.dirname(os.path.abspath(config.__file__))
    with tempfile.TemporaryDirectory() as scratch:
        root = os.path.join(scratch, "project")
        slipped = os.path.join(scratch, "slipped")
        machines = os.path.join(scratch, "machines")
        Path(machines).write_text("a-test-machine\n", encoding="utf-8")
        document = _must_block(_example_at(os.path.join(EXAMPLES, "github-issues.yaml")))
        document["spend_guard"] = {
            "deny": [{"command": "a-paid-runner", "reason": "it spends"}], "approval": "denied"}
        document["live_guard"] = {
            "session_tools": [{"command": "a-session-tool", "valued_flags": []}],
            "allowlist": machines, "local_names": []}
        _must_block(document["context_guard"])["unbounded"] = [
            {"command": "a-log-printer", "instead": "a-log-printer | tail",
             "reason": "it prints everything"}]
        for place, text in ((root, _dump_yaml(document, sort_keys=False)), (slipped, _SLIP)):
            os.makedirs(os.path.join(place, os.path.dirname(CONFIG_PATH)))
            Path(place, CONFIG_PATH).write_text(text, encoding="utf-8")

        def ran(side: str, place: str, script: str, words: Sequence[str],
                handed: str) -> tuple[int, str, str]:
            with tempfile.TemporaryDirectory(dir=scratch) as data:
                done = subprocess.run(
                    [sys.executable, "-c", _THROUGH_ONE_PARSER, side,
                     os.path.join(place, CONFIG_PATH), os.path.join(scripts, script), *words],
                    cwd=place, input=handed, capture_output=True, text=True, check=False,
                    env={**os.environ, "CLAUDE_PLUGIN_DATA": data, "CLAUDE_PROJECT_DIR": place,
                         "MJOLNIR_SUITE": "1"})
            return done.returncode, done.stdout, done.stderr

        harmless = "git status"
        stopped = ("a-paid-runner && a-session-tool a-live-machine && a-log-printer "
                   "&& gh pr create --title x")

        def guarded(asking: tuple[str, str, str]) -> tuple[int, str, str]:
            script, command, side = asking
            payload: Block = {
                "session_id": "a-planted-session", "cwd": root, "permission_mode": "auto",
                "transcript_path": os.path.join(scratch, "none.jsonl"),
                "hook_event_name": "PreToolUse", "tool_name": "Bash",
                "tool_input": {"command": command}, "tool_use_id": "a-planted-call"}
            return ran(side, root, script, ["guard"], json.dumps(payload))

        def slip(side: str) -> tuple[int, str, str]:
            return ran(side, slipped, "config.py", ["--skills-root", slipped], "")

        hooks = ("spend.py", "live.py", "enforce.py", "context.py")
        asked = [(script, command, side) for script in hooks for command in (harmless, stopped)
                 for side in ("c", "python")]
        with ThreadPoolExecutor(max_workers=4) as pool:
            answers = dict(zip(asked, pool.map(guarded, asked)))
            slips = list(pool.map(slip, ("c-unplanted", "python")))
        for script in hooks:
            for label, command, denies in (("a harmless command", harmless, False),
                                           ("a command it stops", stopped, True)):
                by_c, by_python = (answers[script, command, side] for side in ("c", "python"))
                check(f"{script} reads its configuration through the C parser and answers {label} "
                      "as it does without it",
                      by_c == by_python and by_c[0] == 0
                      and ('"deny"' in by_c[1]) is denies
                      and (denies or "permissionDecision" not in by_c[1]),
                      f"C {by_c!r}, Python {by_python!r}")
        for where, (code, _out, said) in zip(("with the C parser", "without it"), slips):
            check(f"an indentation slip is refused by name and place, {where}",
                  code != 0 and CONFIG_PATH in said and "line 3, column 8" in said
                  and "Traceback" not in said, f"exit {code}: {said!r}")
        check("and in the same words", slips[0] == slips[1], f"{slips!r}")


def _undeclared_suite(check: _Check) -> None:
    """§ A key the surface declares nowhere: reported, at any depth.

    ⛔ Both directions are held, and the second is the half a check written
    against a line walk of the surface gets wrong: a key the surface declares
    only in flow form -- § 5's `stop` and `roles`, § 4.2's `name` -- or only in a
    fence that opens at an indent stays unreported, and so does an entry of a
    collection whose keys the project chooses.
    """
    print("\nA configured key the surface declares nowhere (§ A key the surface "
          "declares nowhere):")
    def loaded_from(document: Block) -> Config:
        return load_text(_dump_yaml(document, sort_keys=False), EXAMPLES)

    planted_in_an_entry = 0
    for path in _examples():
        name = os.path.basename(path)
        with open(path, encoding="utf-8") as handle:
            document = _must_block(_load_yaml(handle.read(), name))
        stated = loaded_from(copy.deepcopy(document))
        check(f"{name} carries no key the surface does not declare",
              stated.undeclared() == [], f"reported {stated.undeclared()!r}")
        listed = next(
            (key for key in ("readiness", "statuses", "done")
             if _opens_with_a_mapping(document.get(key))),
            None,
        )
        entry_key = listed if listed is not None else ""

        def into_an_entry(d: Block) -> None:
            entries = _must_list(d[entry_key])
            entries[0] = {**_must_block(entries[0]), "a_key_nobody_declares": 1}

        plants: tuple[tuple[str, Callable[[Block], None], str], ...] = (
            ("a block at the head of the file",
             lambda d: d.__setitem__("a_block_nobody_declares", {"a_key": 1}),
             "a_block_nobody_declares"),
            ("a key inside a declared block",
             lambda d: _must_block(d["tracker"]).__setitem__(
                 "a_key_nobody_declares", "a value"),
             "tracker.a_key_nobody_declares"),
            ("a key inside a list entry", into_an_entry,
             f"{listed}[0].a_key_nobody_declares"),
        )
        for label, plant, named in plants:
            if listed is None and "list entry" in label:
                continue  # an example whose every list is empty, which is legitimate
            planted_in_an_entry += "list entry" in label
            planted = copy.deepcopy(document)
            plant(planted)
            try:
                held = loaded_from(planted)
            except ConfigError as exc:
                check(f"{name}: {label} is reported rather than refused", False, str(exc))
                continue
            check(f"{name}: {label} is reported, by its path",
                  held.undeclared() == [named], f"reported {held.undeclared()!r}")
            check(f"{name}: and the report reaches `unavailable`",
                  any(f"`{named}`" in line for line in held.unavailable()))

    check("a key inside a list entry was planted into at least one example",
          planted_in_an_entry > 0)

    # § 4.8's two forms: a block under the facet is a named grouping only where
    # the facet is the collection, so in the single form one carrying nothing
    # but the single form's own keys is still a stray.
    forms = {"single": 0, "collection": 0}
    for path in _examples():
        name = os.path.basename(path)
        with open(path, encoding="utf-8") as handle:
            document = _must_block(_load_yaml(handle.read(), name))
        grouping = _must_block(document.get("work_item") or {}).get("grouping")
        if not isinstance(grouping, dict) or not grouping:
            continue
        form = "single" if "carrier" in grouping else "collection"
        forms[form] += 1
        grouping["another_block"] = (
            {"carrier": "none"} if form == "single"
            else copy.deepcopy(next(iter(grouping.values())))
        )
        found = loaded_from(document).undeclared()
        expected = ["work_item.grouping.another_block"] if form == "single" else []
        check(f"{name}: a block beside § 4.8's {form} form is "
              f"{'reported' if expected else 'read as a named grouping'}",
              found == expected, f"reported {found!r}")
    check("an example carries each of § 4.8's two forms",
          all(forms.values()), f"carried {forms!r}")

    with open(os.path.join(EXAMPLES, "github-issues.yaml"), encoding="utf-8") as handle:
        document = _must_block(_load_yaml(handle.read(), "github-issues.yaml"))
    relative = [
        entry for entry in as_list(document.get("readiness"))
        if isinstance(entry, dict) and {"stop", "roles"} <= set(entry)
    ]
    check("an example carries a readiness entry with `stop` and `roles`, which the "
          "surface declares only in flow form, out of a line walk's reach", bool(relative))
    check("and neither key is reported",
          not any(path.startswith("readiness") for path in loaded_from(document).undeclared()))

    # The indented-fence half on a surface written for it: no configuration key
    # of the shipped surface is declared *only* in a fence opening at an indent
    # today, so the rule is held here rather than left to whichever key is the
    # first to be.
    import configure  # noqa: PLC0415

    fence = "`" * 3
    a_surface = (
        f"{fence}yaml\ntracker:\n  kind: a | b\n{fence}\n\n"
        f"{fence}yaml\n    shown_at_an_indent: \"…\"\n{fence}\n"
    )
    indented: tuple[tuple[str, Block, list[str]], ...] = (
        ("a key declared only in a fence opening at an indent is not reported",
         {"tracker": {"kind": "a", "shown_at_an_indent": "x"}}, []),
        ("while a key beside it that no fence declares is",
         {"tracker": {"kind": "a", "shown_nowhere": "x"}}, ["tracker.shown_nowhere"]),
        ("and the indented key is not read as a block of its own at the head",
         {"shown_at_an_indent": "x"}, ["shown_at_an_indent"]),
    )
    for label, document, expected in indented:
        found = configure.undeclared(a_surface, document, _no_facts())
        check(label, found == expected, f"reported {found!r}")

    own = os.path.join(REPO_ROOT, CONFIG_PATH)
    if os.path.exists(own):
        with open(own, encoding="utf-8") as handle:
            mine = load_text(handle.read(), REPO_ROOT)
        check("this project's own configuration carries no key the surface does not "
              "declare", mine.undeclared() == [], f"reported {mine.undeclared()!r}")


def _a_target_not_implemented(**overrides: Value | _Absent) -> Block:
    """§ 33's `not_implemented` entry, minimal and correct."""
    target: dict[str, Value | _Absent] = {
        "name": "a-planned-target",
        "invoke": NOT_IMPLEMENTED,
        NOT_IMPLEMENTED_REASON: "The host it would reach is not provisioned yet.",
    }
    target.update(overrides)
    return _present(target)


def _not_implemented_suite(check: _Check, facts: Facts) -> None:
    """§ 33's `not_implemented` shape: what loads, what is refused, and the stop.

    ⛔ The planted violation is a target nothing reaches carrying a key that
    says how it is reached -- each key the surface's entry fence declares is
    planted beside the shape in turn, so a key added to the fence is held with
    no edit here, and a reader that tolerated one would redden on its name.
    """
    print("\n§ 33, a target nothing reaches yet:")
    shapes = vocabulary(facts, "deploy.invoke", "a deploy invocation shape")
    check("the surface states `not_implemented` among the invocation shapes",
          NOT_IMPLEMENTED in shapes, f"states {shapes}")

    def resolved(*targets: Block) -> Block:
        loaded = _a_valid_example()
        deploy: list[Value] = [dict(one) for one in targets]
        loaded["deploy"] = deploy
        return loaded

    beside = resolved(_a_deploy_target(), _a_target_not_implemented())
    refusal = _refused(beside)
    check("a target stating only a name, the shape and a reason loads beside a live one",
          refusal is None, f"refused on {refusal!r}")

    declared = sorted({
        path.split(".")[1] for path in facts["declared"] if path.startswith("deploy.")
    })
    for key in declared:
        if key in NOT_IMPLEMENTED_KEYS:
            continue
        planted = resolved(_a_target_not_implemented(**{key: "anything"}))
        refusal = _refused(planted)
        check(f"`{key}` beside `not_implemented` is refused by name",
              refusal == f"deploy[0].{key}", f"refused on {refusal!r}")
    reasons: tuple[tuple[Value | _Absent, str], ...] = (
        (_ABSENT, "absent"), ("  ", "blank"), (["a"], "not a string"),
    )
    for value, label in reasons:
        refusal = _refused(resolved(_a_target_not_implemented(
            **_overrides({NOT_IMPLEMENTED_REASON: value}))))
        check(f"a `not_implemented` target with its reason {label} is refused",
              refusal == f"deploy[0].{NOT_IMPLEMENTED_REASON}", f"refused on {refusal!r}")
    refusal = _refused(resolved(_a_deploy_target(**{NOT_IMPLEMENTED_REASON: "why"})))
    check("a `reason` beside a shape that reaches the target is refused",
          refusal == f"deploy[0].{NOT_IMPLEMENTED_REASON}", f"refused on {refusal!r}")

    view = _resolve(beside, EXAMPLES, facts, False)
    stops: dict[str, str | None] = {}
    asks: tuple[tuple[str, Callable[[], Block]], ...] = (
        ("a deploy", lambda: view.deploy_target("a-planned-target")),
        ("a batch", lambda: view.deploy_batch("a-planned-target")),
        ("an advance", lambda: view.advance("a-planned-target", {})),
    )
    for label, ask in asks:
        try:
            ask()
            stops[label] = None
        # ⚠️ Any exception and not only the refusal: a reader that reached the
        # entry's absent keys raises something else, and that is this arm's
        # failure to report rather than a crash taking the arms after it.
        except Exception as error:  # noqa: BLE001
            stops[label] = f"{type(error).__name__}: {error}"
    for label, stop in stops.items():
        check(f"{label} of a target nothing reaches stops with its reason",
              stop is not None and "not provisioned yet" in stop
              and NOT_IMPLEMENTED in stop,
              f"answered {stop!r}")
    try:
        live = view.deploy_target("a-target")["target"]
    except ConfigError as error:
        live = str(error)
    check("the live target beside it is still reached as before",
          live == "a-target", f"answered {live!r}")
    listed = [line for line in view.unavailable() if "'a-planned-target'" in line]
    check("the target is listed among what is unavailable, with its reason",
          len(listed) == 1 and "not provisioned yet" in listed[0], f"listed {listed!r}")
    check("a live target is not listed among what is unavailable",
          not any("'a-target'" in line for line in view.unavailable()),
          "listed")

    collection = _a_collection_example()
    if collection is None:
        check("a shipped example carries several code roots", False, "none does")
        return
    collection = copy.deepcopy(collection)
    planned = _a_target_not_implemented()
    deploy: list[Value] = [
        *_must_list(_absent_as(collection.get("deploy"), [])), planned
    ]
    collection["deploy"] = deploy
    refusal = _refused(collection)
    check("under several code roots, a target nothing reaches names no root and loads",
          refusal is None, f"refused on {refusal!r}")
    planned[DEPLOY_CODE_ROOT] = _collection_keys()[0]
    refusal = _refused(collection)
    check("under several code roots, a root named beside `not_implemented` is refused",
          refusal == f"deploy[{len(deploy) - 1}].{DEPLOY_CODE_ROOT}",
          f"refused on {refusal!r}")


def _advance_requires_suite(check: _Check, facts: Facts) -> None:
    """§ 33's `advance_requires`: the green side of the load, and the carrier's verdicts.

    ⛔ The planted violation this facet exists for is a skipped required check
    that moves the items anyway; every outcome but `passed` is planted on a
    required check, and each must hold.
    """
    print("\n§ 33, what an advance requires -- the load's green side and the verdict:")
    loaded = _a_valid_example()
    loaded["deploy"] = [
        _an_advancing_target(advance_requires=[{"reading": "the served commit"}])
    ]
    refusal = _refused(loaded)
    check("a target naming a reading its advance rests on loads",
          refusal is None, f"refused on {refusal!r}")
    tiered, tier = _an_example_stating_a_tier()
    tiered = copy.deepcopy(tiered)
    tiered["deploy"] = [
        _an_advancing_target(advance_requires=[{"tier": tier}, {"reading": "every image"}])
    ]
    refusal = _refused(tiered)
    check("a target naming a tier its project states loads",
          refusal is None, f"refused on {refusal!r}")

    figured = _a_valid_example()
    figured["deploy"] = [
        _a_deploy_target(figures=[_a_figures_block()]),
    ]
    refusal = _refused(figured)
    check("a target that advances nothing may still read a check's figures",
          refusal is None, f"refused on {refusal!r}")
    figured["deploy"] = [_an_advancing_target(figures=[
        _a_figures_block(names=["cases", "score"], bounds=[
            {"figure": "cases", "min": 1}, {"figure": "score", "min": 0.5, "max": 1}]),
    ])]
    refusal = _refused(figured)
    check("an advancing target bounding two figures, one by both ends, loads",
          refusal is None, f"refused on {refusal!r}")

    surface_rows = _surface_advance_outcomes()
    check(
        "the surface's outcome table and the carrier's outcomes are the same set",
        set(surface_rows) == set(ADVANCE_OUTCOMES),
        f"surface states {sorted(surface_rows)}, carrier {sorted(ADVANCE_OUTCOMES)}",
    )
    check(
        "the surface releases an advance on exactly the carrier's one outcome",
        [o for o, releases in surface_rows.items() if releases] == [ADVANCE_RELEASES],
        f"surface releases on {[o for o, r in surface_rows.items() if r]}",
    )

    def verdict(data: Block, readings: dict[str, str]) -> Block:
        return _resolve(data, EXAMPLES, facts, False).advance("a-target", readings)

    named = _a_valid_example()
    named["deploy"] = [_an_advancing_target(
        advance_requires=[{"reading": "the served commit"}, {"reading": "every image"}]
    )]
    released = verdict(named, {"the served commit": "passed", "every image": "passed"})
    check("every required check passed releases the advance",
          released["held"] is False, f"held on {released['holding']}")
    for outcome in ADVANCE_OUTCOMES:
        if outcome == ADVANCE_RELEASES:
            continue
        got = verdict(named, {"the served commit": outcome, "every image": "passed"})
        check(
            f"a required check that came back `{outcome}` holds the advance",
            got["holding"] == ["the served commit"],
            f"held on {got['holding']}",
        )
    unreported = verdict(named, {"every image": "passed"})
    check(
        "a required check handed no outcome is unread and holds",
        unreported["holding"] == ["the served commit"]
        and as_blocks(unreported["checks"])[0]["outcome"] == ADVANCE_UNREPORTED,
        f"read {unreported['checks']}",
    )
    extra = verdict(named, {"the served commit": "passed", "every image": "passed",
                            "a smoke run": "failed"})
    check(
        "a check the target does not name is reported and holds nothing, even failed",
        extra["held"] is False
        and any(c["name"] == "a smoke run" and not c["required"]
                for c in as_blocks(extra["checks"])),
        f"read {extra}",
    )

    # ⛔ The stated default, and the half that keeps a project stating nothing
    # new where it was: failed holds, every other outcome moves the items.
    unnamed = _a_valid_example()
    unnamed["deploy"] = [_a_deploy_target()]
    failed = verdict(unnamed, {"a tier": "failed"})
    check("under the default a failed check holds the advance",
          failed["holding"] == ["a tier"], f"held on {failed['holding']}")
    for outcome in ADVANCE_OUTCOMES:
        if outcome == ADVANCE_DEFAULT_HOLDS:
            continue
        got = verdict(unnamed, {"a tier": outcome})
        check(f"under the default a `{outcome}` check is reported and holds nothing",
              got["held"] is False, f"held on {got['holding']}")
    check("under the default nothing handed holds nothing",
          verdict(unnamed, {})["held"] is False, "held")

    for label, readings in (
        ("an outcome outside the table is refused", {"the served commit": "green"}),
        ("an outcome spelled in another case is refused", {"the served commit": "Passed"}),
    ):
        try:
            verdict(named, readings)
        except ConfigError:
            check(label, True, "")
        else:
            check(label, False, "read rather than refused")
    try:
        verdict(_a_valid_example(), {})
    except ConfigError:
        check("an advance asked of a target nothing states is refused", True, "")
    else:
        check("an advance asked of a target nothing states is refused", False, "answered")
    for label, pairs in (
        ("a reading with no outcome separator is refused", ["the served commit"]),
        ("one check handed two outcomes is refused", ["a=passed", "a=failed"]),
        ("a reading with no name is refused", ["=passed"]),
    ):
        try:
            _parse_readings(pairs)
        except ConfigError:
            check(label, True, "")
        else:
            check(label, False, "parsed")


def _a_step_after(**overrides: Value | _Absent) -> Block:
    """One whole step of § 33's `after_verified`, to break one key of at a time."""
    step: dict[str, Value | _Absent] = {
        "name": "a-tag",
        "command": "git tag deployed-{deploy:target} {deploy:commit}",
        "performed_by": "procedure",
    }
    step.update(overrides)
    return _present(step)


def _surface_step_outcomes() -> list[str]:
    """§ 33's step outcome table, read back in the order it states them.

    ⛔ Read off the subsection's own rows -- a backticked word in the first of
    two cells -- so the suite compares the carrier's literal with the surface
    rather than with a third copy written here.
    """
    with open_surface(SURFACE) as handle:
        text = handle.read()
    start = text.find("### What runs after a verified deploy, and what a failed step leaves standing")
    if start < 0:
        return []
    end = text.find("\n### ", start + 1)
    rows: list[str] = []
    for line in text[start:end].splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) == 2 and re.fullmatch(r"`[a-z_]+`", cells[0]):
            rows.append(cells[0].strip("`"))
    return rows


def _after_verified_suite(check: _Check, facts: Facts) -> None:
    """§ 33's `after_verified`: the green side of the load, the plan and the report.

    ⛔ The planted violations this facet exists for are a step that runs on a
    verification that is not clean, a step run after one that failed, and a
    failed step reported as a failed deploy; each is planted and must come out
    the other way.
    """
    print("\n§ 33, what runs after a verified deploy -- the load, the plan, the report:")
    check(
        "the surface's step outcome table and the carrier's outcomes are the same, in order",
        _surface_step_outcomes() == list(STEP_OUTCOMES),
        f"surface states {_surface_step_outcomes()}, carrier {list(STEP_OUTCOMES)}",
    )
    steps: list[Value] = [
        _a_step_after(),
        _a_step_after(name="a-fast-forward", command="git push origin {deploy:commit}:{choose:scope}"),
        _a_step_after(name="a-rebase", command="rebase-next", performed_by="human"),
    ]
    loaded = _a_valid_example()
    loaded["deploy"] = [_an_advancing_target(
        command="ship {choose:scope}", choices=[_a_choice()],
        advance_requires=[{"reading": "the served commit"}],
        after_verified=steps,
    )]
    refusal = _refused(loaded)
    check("a target stating steps after its verification loads",
          refusal is None, f"refused on {refusal!r}")
    if refusal is not None:
        return
    commit = "0123456789abcdef0123456789abcdef01234567"
    clean = {"the served commit": "passed"}

    def plan(readings: dict[str, str], chosen: Iterable[str] = (), handed: str | None = commit,
             outcomes: dict[str, str] | None = None) -> Block:
        return _resolve(loaded, EXAMPLES, facts, False).after_verified(
            "a-target", readings, list(chosen), handed, outcomes
        )

    got = plan(clean, ["scope=all"])
    check("a clean verification runs every step, in the order stated",
          [s["name"] for s in as_blocks(got["steps"]) if s["runs"]]
          == ["a-tag", "a-fast-forward", "a-rebase"],
          f"read {got['steps']}")
    check("a step reads the deployed commit and the target",
          as_blocks(got["steps"])[0]["command"] == f"git tag deployed-a-target {commit}",
          f"read {as_blocks(got['steps'])[0]['command']!r}")
    check("a step reads the value the run chose",
          as_blocks(got["steps"])[1]["command"] == f"git push origin {commit}:all",
          f"read {as_blocks(got['steps'])[1]['command']!r}")
    check("a step reads the default where the run chose nothing",
          as_text(as_blocks(plan(clean)["steps"])[1]["command"]).endswith(
              ":" + as_text(_a_choice()["default"])),
          f"read {as_blocks(plan(clean)['steps'])[1]['command']!r}")
    check("each step carries who performs it",
          [s["performed_by"] for s in as_blocks(got["steps"])]
          == ["procedure", "procedure", "human"],
          f"read {got['steps']}")
    for outcome in ADVANCE_OUTCOMES:
        if outcome == ADVANCE_RELEASES:
            continue
        held = plan({"the served commit": outcome})
        check(f"a verification whose required check came back `{outcome}` runs no step",
              held["clean"] is False and not any(s["runs"] for s in as_blocks(held["steps"])),
              f"read {held}")
    unread = plan({})
    check("a verification nothing reported runs no step",
          unread["clean"] is False and not any(s["runs"] for s in as_blocks(unread["steps"])),
          f"read {unread}")
    reported = plan({"the served commit": "failed"}, outcomes={})
    check("a step on a verification that is not clean is reported not run",
          all(s["outcome"] == STEP_NOT_RUN for s in as_blocks(reported["steps"])),
          f"read {reported['steps']}")

    done = plan(clean, outcomes={"a-tag": "done", "a-fast-forward": "done", "a-rebase": "done"})
    check("every step done stops nowhere", done["stopped_at"] is None, f"read {done}")
    for outcome in STEP_OUTCOMES:
        if outcome == STEP_DONE:
            continue
        failed = plan(clean, outcomes={"a-tag": "done", "a-fast-forward": outcome})
        check(
            f"a step that came back `{outcome}` stops the sequence there",
            failed["stopped_at"] == "a-fast-forward"
            and [s["outcome"] for s in as_blocks(failed["steps"])]
            == ["done", outcome, STEP_NOT_RUN],
            f"read {failed['steps']}",
        )
        check(
            f"a step that came back `{outcome}` does not report the deploy failed",
            failed["deploy_failed"] is False,
            f"read {failed}",
        )
        check(
            f"a step that came back `{outcome}` names what it left standing",
            any("'a-tag' done" in line and "'a-rebase'" in line and commit in line
                for line in as_texts(failed["report"])),
            f"read {failed['report']}",
        )
    silent = plan(clean, outcomes={"a-tag": "done"})
    check("a step handed no outcome is unanswered and stops the sequence",
          silent["stopped_at"] == "a-fast-forward"
          and as_blocks(silent["steps"])[1]["outcome"] == STEP_UNREPORTED,
          f"read {silent['steps']}")

    calls: tuple[tuple[str, Callable[[], Block]], ...] = (
        ("a step placing the commit with none handed over is refused",
         lambda: plan(clean, handed=None)),
        ("a commit that is not an object name is refused",
         lambda: plan(clean, handed="HEAD; rm -rf /")),
        ("an outcome for a step the target does not state is refused",
         lambda: plan(clean, outcomes={"a-deploy": "done"})),
        ("an outcome outside the table is refused",
         lambda: plan(clean, outcomes={"a-tag": "green"})),
        ("a value the choice does not allow is refused",
         lambda: plan(clean, ["scope=most"])),
    )
    for label, call in calls:
        try:
            call()
        except ConfigError:
            check(label, True, "")
        else:
            check(label, False, "answered rather than refused")
    for label, pairs in (
        ("a step outcome with no separator is refused", ["a-tag"]),
        ("one step handed two outcomes is refused", ["a-tag=done", "a-tag=failed"]),
    ):
        try:
            _parse_steps(pairs)
        except ConfigError:
            check(label, True, "")
        else:
            check(label, False, "parsed")

    # ⛔ The half that keeps a project stating nothing new where it was.
    plain = _a_valid_example()
    plain["deploy"] = [_a_deploy_target()]
    none = _resolve(plain, EXAMPLES, facts, False).after_verified("a-target", {}, [], None)
    check("a target stating no step runs none, and says so",
          none["steps"] == [] and none["clean"] is True and bool(none["report"]),
          f"read {none}")


def _grouping_value_suite(check: _Check, facts: Facts) -> None:
    """§ 33's `{deploy:grouping}`: the load, and the value reaching every command.

    ⛔ The planted violations are a placement on a target scoped to no grouping, a
    placement in the one live data command a check reads with no deploy behind
    it, and a placement no value was handed for; each must come out refused.
    """
    print("\n§ 33's grouping value, placed in every command a target states:")
    grouping = _a_grouping_the_example_plans_in()
    placed = "{deploy:grouping}"
    commit = "0123456789abcdef0123456789abcdef01234567"

    def target(**overrides: Value | _Absent) -> Block:
        stated: dict[str, Value | _Absent] = {
            "advances": _a_role_some_status_maps(),
            "grouping": grouping,
            "command": f"ship {placed}",
            "batch": f"carried {placed}",
            "advance_requires": [{"reading": "the served commit"}],
            "after_verified": [
                _a_step_after(command=f"git tag v{placed} {{deploy:commit}}")
            ],
            FIGURES: [_a_figures_block(reads=f"read-figures {placed}")],
            "live_data_step": _a_live_data_step(
                backup={"run": f"a-dump {placed}", "verify": f"a-read-back {placed}"},
                preview={"run": f"a-preview {placed}",
                         "nothing_pending_run": f"a-pending {placed}"},
                rehearse=f"a-write --dry {placed}",
                apply=f"a-write {placed}",
            ),
        }
        stated.update(overrides)
        return _a_deploy_target(**stated)

    def loaded_with(**overrides: Value | _Absent) -> Block:
        loaded = _a_valid_example()
        loaded["deploy"] = [target(**overrides)]
        return loaded

    refusal = _refused(loaded_with())
    check(
        "a target scoped to a grouping places its value in its command, batch, "
        "steps, figure commands and live data commands, and loads",
        refusal is None, f"refused on {refusal!r}",
    )
    if refusal is not None:
        return
    plants: tuple[tuple[str, dict[str, Value | _Absent], str], ...] = (
        ("a command placing it on a target scoped to no grouping",
         {"grouping": "none", "batch": "carried", "after_verified": _ABSENT,
          "advance_requires": _ABSENT, "live_data_step": _ABSENT, FIGURES: _ABSENT},
         "deploy[0].command"),
        ("a batch placing it on a target scoped to no grouping",
         {"grouping": "none", "command": "ship", "after_verified": _ABSENT,
          "advance_requires": _ABSENT, "live_data_step": _ABSENT, FIGURES: _ABSENT},
         "deploy[0].batch"),
        ("a step after the verification placing it on a target scoped to no grouping",
         {"grouping": "none", "command": "ship", "batch": "carried",
          "live_data_step": _ABSENT, FIGURES: _ABSENT},
         "deploy[0].after_verified[0].command"),
        ("a live data write placing it on a target scoped to no grouping",
         {"grouping": "none", "command": "ship", "batch": "carried",
          "after_verified": _ABSENT, "advance_requires": _ABSENT, FIGURES: _ABSENT,
          "live_data_step": _a_live_data_step(apply=f"a-write {placed}")},
         "deploy[0].live_data_step.apply"),
        ("a figure command placing it on a target scoped to no grouping",
         {"grouping": "none", "command": "ship", "batch": "carried",
          "after_verified": _ABSENT, "live_data_step": _ABSENT},
         f"deploy[0].{FIGURES}[0].reads"),
        ("a figure command placing a run fact other than the grouping value",
         {FIGURES: [_a_figures_block(reads="read-figures {deploy:commit}")]},
         f"deploy[0].{FIGURES}[0].reads"),
        ("a live data `record` placing it",
         {"live_data_step": _a_live_data_step(record=f"a-listing {placed}")},
         "deploy[0].live_data_step.record"),
        ("a command placing a run fact other than the grouping value",
         {"command": "ship {deploy:commit}"}, "deploy[0].command"),
        ("a live data write placing a run fact other than the grouping value",
         {"live_data_step": _a_live_data_step(apply="a-write {deploy:target}")},
         "deploy[0].live_data_step.apply"),
    )
    for label, overrides, key in plants:
        refused = _refused(loaded_with(**overrides))
        check(f"{label} is refused at the load, with the path named",
              refused == key, f"refused on {refused!r}")

    reader = _resolve(loaded_with(), EXAMPLES, facts, False)
    got = reader.deploy_target("a-target", None, "5.7")
    check(
        "the target's command is handed the value the go named",
        as_text(got["command"]).startswith("ship 5.7") and got["grouping"] == "5.7"
        and got["grouping_unhanded"] is False,
        f"answered {got!r}",
    )
    got = reader.deploy_target("a-target")
    check(
        "a command placing it with no value handed comes back marked unhanded, unfilled",
        got["grouping_unhanded"] is True and placed in as_text(got["command"]),
        f"answered {got!r}",
    )
    for label, value, key in (
        ("a value a shell would split", "5.7; rm", "deploy[a-target].grouping"),
        ("a value opening with an option's dash", "-rf", "deploy[a-target].grouping"),
    ):
        try:
            reader.deploy_target("a-target", None, value)
            said = None
        except ConfigError as error:
            said = error.key
        check(f"{label} is refused before anything is resolved", said == key,
              f"refused on {said!r}")
    plain = _a_valid_example()
    plain["deploy"] = [_a_deploy_target()]
    plain_reader = _resolve(plain, EXAMPLES, facts, False)
    try:
        plain_reader.deploy_target("a-target", None, "5.7")
        said = None
    except ConfigError as error:
        said = error.key
    check("a value handed to a target scoped to no grouping is refused",
          said == "deploy[a-target].grouping", f"refused on {said!r}")
    got = plain_reader.deploy_target("a-target")
    check(
        "a target placing nothing answers as before, with no grouping value",
        as_text(got["command"]).startswith("a-command") and got["grouping"] is None
        and got["grouping_unhanded"] is False,
        f"answered {got!r}",
    )

    got = reader.deploy_batch("a-target", None, commit, "5.7")
    check("the batch is handed the value",
          as_text(as_blocks(got["purposes"])[0]["command"]).startswith("carried 5.7"),
          f"answered {got!r}")
    try:
        reader.deploy_batch("a-target", None, commit)
        said = None
    except ConfigError as error:
        said = error.key
    check("a batch placing it with no value handed is a stop",
          said == "deploy.batch", f"refused on {said!r}")

    clean = {"the served commit": "passed"}
    got = reader.after_verified("a-target", clean, [], commit, None, "5.7")
    check("a step after a clean verification is handed the value beside the commit",
          as_blocks(got["steps"])[0]["command"] == f"git tag v5.7 {commit}",
          f"read {got['steps']}")
    try:
        reader.after_verified("a-target", clean, [], commit)
        said = None
    except ConfigError as error:
        said = error.key
    check("a step placing it with no value handed is a stop where it would run",
          said == "deploy[a-target].after_verified.a-tag", f"refused on {said!r}")
    held = reader.after_verified("a-target", {"the served commit": "failed"}, [], commit)
    check("and is no stop where a held verification runs no step",
          not any(step["runs"] for step in as_blocks(held["steps"])), f"read {held['steps']}")

    step = as_blocks(reader.live_data_step("a-target", None, "5.7")["steps"])[0]
    check(
        "every live data command placing it is handed the value, and the places named",
        step["apply"] == "a-write 5.7" and step["rehearse"] == "a-write --dry 5.7"
        and step["backup"] == {"run": "a-dump 5.7", "verify": "a-read-back 5.7"}
        and as_block(step["preview"])["run"] == "a-preview 5.7"
        and as_block(step["preview"])["nothing_pending_run"] == "a-pending 5.7"
        and step["grouping"] == "5.7" and step["grouping_unhanded"] == []
        and step["grouping_places"] == list(LIVE_DATA_GROUPED),
        f"answered {step!r}",
    )
    step = as_blocks(reader.live_data_step("a-target")["steps"])[0]
    check(
        "with no value handed the live data commands come back unfilled, each named",
        step["apply"] == f"a-write {placed}" and step["grouping"] is None
        and step["grouping_unhanded"] == list(LIVE_DATA_GROUPED),
        f"answered {step!r}",
    )
    step = plain_reader.live_data_step("a-target")
    check("a target stating no step is untouched by the grouping value",
          step["found"] is None, f"answered {step!r}")


def _a_figures_block(**overrides: Value | _Absent) -> Block:
    """One § 33 `figures` entry that loads, for the arms that plant one key wrong.

    ⚠️ `_ABSENT` drops a key, which is how an arm plants a key's absence.
    """
    block: Block = {"check": "a smoke run", "reads": "printf 'cases 3\\n'", "names": ["cases"]}
    for key, value in overrides.items():
        if not isinstance(value, _Absent):
            block[key] = value
        else:
            block.pop(key, None)
    return block


def _an_advancing_target(**overrides: Value | _Absent) -> Block:
    """`_a_deploy_target` that moves its items, for § 33's `advance_requires`.

    ⛔ The key is refused beside `advances: none`, the fixture's own default, so
    every arm about what a stated list has to *be* is written on a target that
    advances -- otherwise each would be refused for the advance first and read
    green under the same key while asserting nothing about its own arm.
    """
    return _a_deploy_target(
        advances=_a_role_some_status_maps(), batch="a-batch-command", **overrides
    )


def _a_grouping_the_example_plans_in() -> str:
    """The name a § 33 target may write for `_a_valid_example`'s own grouping.

    ⛔ Derived rather than written, for `_a_workflow_the_example_states`'s
    reason: the single form resolves to one entry under `ONE_GROUPING` and the
    collection form carries the project's own names, so a literal here would be
    refused by the form rule instead of reaching the arm it was planted for --
    green under a key saying nothing about what was asserted.

    ⛔ Raises where the example plans in no grouping, rather than answering with
    something: the green arms below would then assert nothing while still
    reading as green, which is the one shape this module may not fail in.
    """
    with open_surface(SURFACE) as handle:
        facts = surface_facts(handle.read())
    data = _a_valid_example()
    groupings, collection = _groupings(data, facts)
    carried = sorted(
        name for name, entry in groupings.items()
        if isinstance(entry, dict) and entry.get("carrier") not in (None, "none")
    )
    if not carried:
        raise ConfigError(
            GROUPING_KEY,
            "the example plans in no grouping, so § 33's publishing arms have no "
            "name to carry and the plants aimed at them would be refused for the "
            "absence rather than for what they plant.",
        )
    return carried[0] if collection else ONE_GROUPING


def _unscope_targets(data: Block) -> Block:
    """Every § 33 target in `data` scoped to no grouping, and publishing none.

    ⛔ For the fixtures that make § 4.8's facet absent on a shipped file: a
    target naming a grouping the project no longer plans in is refused, which is
    the facet working rather than the fixture's problem -- so the fixture writes
    what such a project writes instead of asserting around the refusal.
    """
    for entry in _must_list(_absent_as(_get(data, "deploy"), [])):
        if isinstance(entry, dict):
            entry[GROUPING_ENTRY_KEY] = "none"
            entry["publishes"] = False
    return data


def _unkeep_record(data: Block, *, in_grouping: str | None = None) -> Block:
    """§ 40's record moved off a grouping `data` no longer carries.

    ⛔ The same shape `_unscope_targets` has above and for the same reason: an
    order of work kept in a grouping the project has stopped planning in is
    refused, which is § 40 working rather than the fixture's problem. ⚠️ Two
    outcomes, because the honest configuration differs: where a sibling grouping
    survives, that is where such a project would keep the order -- so the record
    is **pointed at it** rather than emptied, which keeps the fixture exercising
    the carrier it was written under.
    """
    record = _absent_as(_get(data, "ordering.record"), {})
    if not isinstance(record, dict) or record.get("carrier") != "grouping":
        return data
    if in_grouping is not None:
        record[GROUPING_ENTRY_KEY] = in_grouping
        return data
    record.clear()
    record["carrier"] = "none"
    record["absent_reason"] = (
        "the grouping the order was kept in is no longer planned in here."
    )
    return data


def _unscope_contract(data: Block) -> Block:
    """§ 51's grouping contract moved off a grouping `data` no longer carries.

    ⛔ The same shape as `_unkeep_record` and for the same reason: a contract kept for a grouping
    the project has stopped planning in is refused (§ 46), which is the key working rather than
    the fixture's problem. The contract falls back to the item's own, which needs no grouping.
    """
    contract = _get(data, "contract")
    if not isinstance(contract, dict) or contract.get("scope") != "grouping":
        return data
    # ⚠️ Only where the grouping it names is no longer one the project plans in, so a plant that
    # leaves that grouping standing still carries the contract it was written with.
    stated = _get(data, GROUPING_KEY)
    named = str(contract.get("grouping") or "")
    entry = stated.get(named) if isinstance(stated, dict) and "carrier" not in stated else (
        stated if named == ONE_GROUPING else None)
    if isinstance(entry, dict) and entry.get("carrier") not in (None, "none"):
        return data
    contract.clear()
    contract["scope"] = "item"
    return data


def _a_live_data_step(**overrides: Value | _Absent) -> Block:
    """§ 35's smallest valid block, to break one key of at a time.

    ⛔ Built here rather than borrowed from whichever example carries the facet,
    for `_a_deploy_target`'s reason: a plant that broke one key of a shipped file
    would stop asserting the moment that file grew a second target.
    ⚠️ It states neither `preview` nor `rehearse`, those being the two commands
    § 35 lets a block omit, so the arms about each state it themselves and the arm
    about their absence is the fixture as it stands.
    """
    step: dict[str, Value | _Absent] = {
        "backup": {"run": "a-dump", "verify": "a-read-back"},
        "apply": "a-write",
        # ⛔ Read off the surface rather than spelled, for the reason
        # `_a_workflow_the_example_states` is derived: a literal here is one
        # renamed alternation member away from being refused by the vocabulary
        # arm rather than by whichever arm the plant was aimed at -- green under
        # a key that says nothing about it.
        "apply_by": _a_member_of("deploy.live_data_step.apply_by"),
        "order": _a_member_of("deploy.live_data_step.order"),
        "record": "a-listing",
    }
    step.update(overrides)
    return _present(step)


def _a_member_of(path: str) -> str:
    """The surface's first stated member of one alternation.

    ⛔ Refused **with the path named** where the surface states none, rather than
    raising an index error out of the suite: the plants that carry this would
    otherwise break nothing while still reading as plants, and a traceback naming
    no key is the one shape this module may not fail in.
    """
    stated = facts_for(path)
    if not stated:
        raise ConfigError(
            path,
            "states no alternation, so the fixtures that carry a member of it "
            "would carry nothing and the arms they assert would be asserted by "
            "nothing.",
        )
    return stated[0]


def _the_sides() -> tuple[str, str]:
    """§ 35's two sides of the invocation, earlier first, read off the surface.

    ⛔ Read rather than spelled, for `_a_member_of`'s reason, and ⚠️ **the pair and
    not the first member alone**: every placement arm needs a side that falls after
    another, which one member cannot give it.
    """
    stated = facts_for("deploy.live_data_step.order")
    if len(stated) != 2:
        raise ConfigError(
            "deploy.live_data_step.order",
            f"states {stated!r} rather than two sides, so the placement arms would "
            "assert an order between sides that are not there.",
        )
    return stated[0], stated[1]


def _a_listed_step(name: str, **overrides: Value | _Absent) -> Block:
    """One step of a target's § 35 list: the smallest block, carrying a name."""
    return _a_live_data_step(name=name, **overrides)


def _a_release_file(**overrides: Value | _Absent) -> Block:
    """§ 34's smallest valid version-carrying file, to break one key of at a time.

    ⛔ Built here rather than borrowed from whichever example carries the facet,
    for `_a_deploy_target`'s reason: a plant that broke one key of a shipped file
    would stop asserting the moment that file's list grew a second entry.
    ⚠️ The `regex` kind, because it is the one with keys of its own -- the
    `changelog` plants state the kind themselves.
    """
    entry: dict[str, Value | _Absent] = {
        "path": "a-file",
        "kind": "regex",
        "pattern": f"v(?P<{VERSION_CAPTURE}>1)",
        "replace": "v1",
    }
    entry.update(overrides)
    return _stated(entry)


def _a_release_of(**overrides: Value | _Absent) -> Block:
    """§ 34's smallest facet that carries a list, for the arms above the entries.

    ⛔ The carrier is `list` in every one of them: a plant that left it `none`
    would be refused by the stated-beside-an-absent-carrier arm instead, which is
    a different branch under a different key -- green while asserting nothing
    about the one it was aimed at.
    """
    facet: dict[str, Value | _Absent] = {
        "carrier": "list",
        "files": [_a_release_file()],
        "publishes_packages": False,
        "changelog_ci_owned": False,
    }
    facet.update(overrides)
    return _stated(facet)


def _an_announcement(**overrides: Value | _Absent) -> Block:
    whole: dict[str, Value | _Absent] = {
        "tag": "v{version}", "readme": "a-readme", "page": True, "changelog": "a-changelog",
        "images": {"command": "a-command", "dir": "some/images"},
    }
    whole.update(overrides)
    return _stated(whole)


def _a_document_row(**overrides: Value | _Absent) -> Block:
    """§ 38's smallest valid graph row, to break one key of at a time.

    ⛔ Built here rather than borrowed from whichever example carries the facet,
    for `_a_release_file`'s reason: a plant that broke one key of a shipped row
    would stop asserting the moment that file's graph grew a row.
    """
    row: dict[str, Value | _Absent] = {
        "document": "a-document.md", "may_name": [], "derived_from": [],
    }
    row.update(overrides)
    return _stated(row)


def _a_documents_of(**overrides: Value | _Absent) -> Block:
    """§ 38's smallest facet that governs a document, for the arms above the rows.

    ⛔ The carrier is `list` in every one of them, for `_a_release_of`'s reason: a
    plant that left it `none` would be refused by the stated-beside-an-absent-
    carrier arm instead, which is a different branch under a different key --
    green while asserting nothing about the one it was aimed at.

    ⚠️ **One row and no edges**, so that every arm about an edge states its own:
    a fixture already carrying one would make an edge plant a *second* edge, and
    the refusal would then name an index the plant did not write.
    """
    facet: dict[str, Value | _Absent] = {
        "carrier": "list",
        "files": ["*.md"],
        "entry_points": ["a-document.md"],
        "graph": [_a_document_row()],
        "forbidden": [],
        "quoted": [],
    }
    facet.update(overrides)
    return _stated(facet)


def _a_spec_corpus_of(**overrides: Value | _Absent) -> Block:
    """§ 39's smallest facet that carries a corpus, for the arms above the globs.

    ⛔ The carrier is `repository` in every one of them, for `_a_documents_of`'s
    reason: a plant that left it `none` would be refused by the
    stated-beside-an-absent-carrier arm instead, which is a different branch
    under a different key -- green while asserting nothing about the one it was
    aimed at.

    ⚠️ **No `grouping` key**, because the example this is planted into carries
    § 4.8's single form: a fixture stating the name would be refused by the
    name-on-the-single-form arm before any glob arm could run, so each grouping
    plant states its own half instead.
    """
    facet: dict[str, Value | _Absent] = {
        "carrier": SPEC_CORPUS_REPOSITORY,
        "files": ["spec/**/*.md"],
        "load_bearing": [],
    }
    facet.update(overrides)
    return _stated(facet)


def _a_grouping_carrying_a_ref(name: str) -> Block:
    """One § 4.8 entry a ref is named after, for § 39's collection-form plants.

    ⛔ Every key § 4.8 requires of a carried grouping is stated, so a plant
    about *which* grouping a corpus names is not refused by a half-written entry
    first -- which is the way a plant certifies nothing while reading green.
    """
    return {
        "carrier": "native_milestone",
        "kind": "version",
        "current": "stated",
        "has_own_acceptance": False,
        "closes_items": False,
        "closed_by": "orderer",
        "ref_prefix": f"{name}/",
    }


def _a_stated_default(data: Block, *, priority: Value = None,
                      **overrides: Value | _Absent) -> Block:
    """`data` with § 4.8's single form carrying a default mapped from § 4.6.

    ⛔ The tier is carried with listed values unless a plant replaces it, so a
    plant about the map is not refused by an uncarried source first.
    """
    node = as_block(data.setdefault("work_item", {}))
    node["priority"] = priority or {
        "carrier": "label", "label_prefix": "P: ", "values": ["Highest", "High"],
        "writer": "orderer",
    }
    entry: dict[str, Value | _Absent] = {
        **_a_grouping_carrying_a_ref("a-scope"),
        DEFAULT_FROM_KEY: "priority",
        DEFAULT_MAP_KEY: {"Highest": "a-hotfix-scope", "High": "a-scope"},
        **overrides,
    }
    node[ONE_GROUPING] = _stated(entry)
    return data


def _an_order_default(data: Block, *, order: str = "stated", record: Block | None = None,
                      default_map: Value = None, default_by: Value = None,
                      current: str = "stated") -> Block:
    _a_stated_default(data, default_from=BY_ORDER, default_map=default_map or _ABSENT,
                      default_by=default_by or _ABSENT, current=current)
    kept: Block = {"carrier": "grouping", GROUPING_ENTRY_KEY: ONE_GROUPING, "order": order,
                   "dir": "/somewhere/outside"}
    if order == "stated":
        kept["sequence"] = ["a-hotfix-scope", "a-scope"]
    as_block(data["ordering"])["record"] = record or kept
    return data


def _an_order_on_the_other_grouping(data: Block) -> Block:
    _an_order_default(_two_groupings(data))
    _two_groupings(data)
    as_block(_get(data, f"{GROUPING_KEY}.one-scope"))[DEFAULT_FROM_KEY] = BY_ORDER
    as_block(as_block(data["ordering"])["record"])[GROUPING_ENTRY_KEY] = "another-scope"
    return data


def _two_groupings(data: Block, *, names: Iterable[str] = ("one-scope", "another-scope")) -> Block:
    """`data` with § 4.8 written as a collection of two, both carrying a ref.

    ⛔ Written over the single form the example ships rather than beside it: the
    two forms are told apart by a `carrier` at the top, so a collection left
    with one would be read as the single form and the plant would land on an
    alternation instead of on § 39's which-grouping arm.
    """
    node = as_block(data.setdefault("work_item", {}))
    node[ONE_GROUPING] = {name: _a_grouping_carrying_a_ref(name) for name in names}
    return data


def _a_box_diagrams(**overrides: Value | _Absent) -> Block:
    """§ 38's smallest stated diagram block, held and exempting nothing."""
    block: dict[str, Value | _Absent] = {"held": True, "exempt": []}
    block.update(overrides)
    return _stated(block)


def _a_budget(**overrides: Value | _Absent) -> Block:
    """§ 38's smallest stated budget: one class, one entry, an always-loaded total."""
    block: dict[str, Value | _Absent] = {
        "chars_per_token": 4,
        "classes": [_a_budget_class()],
        "baseline": [{"file": "a-document.md", "unit": "a-section", "lines": 9, "tokens": 90}],
        "always_loaded": {"frontmatter": ["a-document.md"], "rules": ["CLAUDE.md"],
                          "commands": [], "tokens": 50},
    }
    block.update(overrides)
    return _stated(block)


def _a_budget_class(**overrides: Value | _Absent) -> Block:
    """§ 38's smallest valid budget class."""
    entry: dict[str, Value | _Absent] = {
        "name": "a-class", "files": ["*.md"], "unit_lines": 5, "unit_tokens": 50,
    }
    entry.update(overrides)
    return _stated(entry)


def _a_diagram_exemption(**overrides: Value | _Absent) -> Block:
    """§ 38's smallest valid exemption, every key of which is stated."""
    entry: dict[str, Value | _Absent] = {
        "document": "a-document.md",
        "block": "a diagram drawn this way on purpose",
        "reason": "it reproduces a terminal's own output",
    }
    entry.update(overrides)
    return _stated(entry)


def _a_forbidden_name(**overrides: Value | _Absent) -> Block:
    """§ 38's smallest valid forbidding entry, every key of which is stated."""
    entry: dict[str, Value | _Absent] = {
        "pattern": "ALegacyName",
        "reason": "the component was deleted, so a document naming it describes nothing",
        "stable_because": "the name was removed rather than renamed",
    }
    entry.update(overrides)
    return _stated(entry)


def _an_exemption(**overrides: Value | _Absent) -> Block:
    """§ 38's smallest valid exemption on a forbidding entry."""
    entry: dict[str, Value | _Absent] = {
        "glob": "a-document.md", "reason": "it is the document that defines the ban",
    }
    entry.update(overrides)
    return _stated(entry)


def _a_billing_of(**overrides: Value | _Absent) -> Block:
    """§ 37's smallest facet that assembles a period, to break one key of at a time.

    ⛔ The carrier is `period` in every arm that uses this, for
    `_a_release_of`'s reason: a plant that left it `none` would be refused by
    the stated-beside-an-absent-carrier arm instead -- a different branch under
    a different key, green while asserting nothing about the one it was aimed
    at.

    ⛔ **And the root is absolute here**, which makes the fixture itself the
    green side of the one rule § 37 states in prose: the relative-root arm
    overrides this value, so that plant reddens on the thing it names rather
    than on a fixture that was never valid.
    """
    facet: dict[str, Value | _Absent] = {
        "carrier": "period",
        "projects": ["/a-project"],
        "rates": {"a-client": 1},
    }
    facet.update(overrides)
    return _stated(facet)


# The sentinel `_a_deploy_target` reads as *leave this key out*, which `None`
# cannot be: `None` is itself a value several arms refuse, and a fixture that
# used it would plant the wrong violation under the right key.
_ABSENT = _Absent()


def _a_chat_kind_that_reads_an_archive() -> str:
    """A chat kind from the surface's own alternation that is not the absent one.

    ⛔ Read off the surface rather than spelled here, for the reason
    `_a_valid_example` is found rather than named: a fixture naming one chat
    implementation would be this code naming a vendor, which is the thing § 9's
    `kind` exists to stop the procedure doing.

    ⛔ A surface stating only the absent case is refused **with the key named**
    rather than left to raise out of the suite: the plants that use this would
    then break nothing while still reading as plants, and a traceback naming no
    key is the one shape this module may not fail in.
    """
    reads_one = [k for k in facts_for(CHAT_KIND_PATH) if k != NO_CHAT]
    if not reads_one:
        raise ConfigError(
            CHAT_KIND_PATH,
            "states no kind that reads an archive, so the plants that break the "
            "chat source would break nothing and the arms they assert would be "
            "asserted by nothing.",
        )
    return reads_one[0]


def _a_chat_stream_with_no_source(data: Block) -> Block:
    """The chat stream measured while its source says there is no chat at all."""
    _with(data, CHAT_KIND_PATH, NO_CHAT)
    streams = _members(_absent_as(_get(data, STREAMS_PATH), []))
    if CHAT_STREAM not in streams:
        streams.append(CHAT_STREAM)
    return _with(data, STREAMS_PATH, streams)


def _a_chat_source_no_stream_reads(data: Block) -> Block:
    """An archive configured, addressed, and opened by no stream.

    ⚠️ The address goes in with the kind, or § 3's conditional marker refuses the
    missing `path` first and this arm is asserted by nothing.
    """
    _with(data, CHAT_KIND_PATH, _a_chat_kind_that_reads_an_archive())
    _with(data, f"{CHAT_BLOCK}.path", "<a planted archive>")
    streams = [s for s in _members(_absent_as(_get(data, STREAMS_PATH), [])) if s != CHAT_STREAM]
    return _with(data, STREAMS_PATH, streams)


def _example_meeting(on: str, value: Value) -> Block | None:
    """The first example whose `on` holds `value`, or None where none does.

    Found rather than named, for the reason `_a_valid_example` is: a fixture this
    code pointed at one tracker would be the toolkit naming a tracker, and a kind
    whose block no example illustrates has to fail rather than quietly borrow
    another kind's file.
    """
    for path in _examples():
        data = _example_at(path)
        if isinstance(data, dict) and _get(data, on) == value:
            return data
    return None


def _without(data: Block, path: str) -> Block:
    """The same configuration with one key removed, parents left as they are."""
    node, parts = data, path.split(".")
    for part in parts[:-1]:
        child = node.get(part)
        if not isinstance(child, dict):
            return data
        node = child
    node.pop(parts[-1], None)
    return data


def _an_append_mode(heading: Value | _Absent) -> Mutation:
    """§ 3's `append` stated, with § 4.4's dated heading written as `heading`."""

    def mutate(data: Block) -> Block:
        _with(data, "tracker.duplicate", "append")
        sections = _block_under(data, *("work_item", "template", "sections"))
        if isinstance(heading, _Absent):
            sections.pop("addendum", None)
        else:
            sections["addendum"] = heading
        return data

    return mutate


def _with(data: Block, path: str, value: Value) -> Block:
    """The same configuration with one key written back into it."""
    parts = path.split(".")
    _block_under(data, *parts[:-1])[parts[-1]] = value
    return data


def _stating_leftovers(data: Block, **changed: Value) -> Block:
    """The configuration stating all of § 10's leftover keys, with `changed` written over them."""
    stated: Block = {
        "resource_up": "a-check", "resource_left": "a-listing", "resource_remove": "a-removal",
        "resource_kept": [{"matches": "^shared-", "why": "every tree reads it"}],
    }
    stated.update(changed)
    for key, value in stated.items():
        data = _with(data, f"branch_model.{key}", value)
    return data


def _with_move_fields(data: Block, entries: list[Value]) -> Block:
    """§ 3's move fields written in, each entry to the example's first status."""
    first = str(_must_block(_members(data.get("statuses") or [{}])[0]).get("name"))
    return _with(
        data, "tracker.transitions.fields",
        [{"status": first, **_must_block(entry)} for entry in entries],
    )


def _said(data: Block) -> str:
    """What a refusal **said**, for the arms that share a key with a sibling.

    ⛔ **`_refused` answers the key and two arms can report the same one**, so a
    plant asserting the key alone passes with the arm it names deleted. ⚠️
    **Measured on § 37's blank root**: every whitespace-only string also fails
    the absoluteness test, so that plant stayed green with its own clause gone
    -- and the duplicate arm's two stated message properties, the written form
    of both entries, were asserted by nothing at all.
    """
    try:
        with open_surface(SURFACE) as handle:
            facts = surface_facts(handle.read())
        _resolve(data, EXAMPLES, facts, False)
    except ConfigError as error:
        return str(error)
    return ""


def _refused(data: Block, *, check_paths: bool = False, facts: Facts | None = None) -> str | None:
    """The key a resolution refuses on, or None where it is accepted.

    `facts` is the surface to resolve against, for the one assertion that needs
    a surface other than this tree's: a refusal is the surface's only if it
    stops happening when the surface stops stating it.
    """
    if facts is None:
        with open_surface(SURFACE) as handle:
            facts = surface_facts(handle.read())
    try:
        _resolve(data, EXAMPLES, facts, check_paths)
    except ConfigError as error:
        return error.key
    return None


def _refusal_said(data: Block) -> str:
    """The whole of a refusal's text, or the empty string where none was raised.

    ⛔ Beside `_refused` above rather than widening it: that one answers which
    key a configuration is refused on, which is what every plant in this module
    compares, and an arm asserting what a *message* names is a different
    question. ⚠️ Two rules refusing on one key is exactly where it is worth
    asking -- the key is then no evidence about which of them fired.
    """
    with open_surface(SURFACE) as handle:
        facts = surface_facts(handle.read())
    try:
        _resolve(data, EXAMPLES, facts, False)
    except ConfigError as error:
        return str(error)
    return ""


def _example_missing(path: str, _loaded: object) -> str | None:
    data = _a_valid_example()
    node, parts = data, path.split(".")
    for part in parts[:-1]:
        node = _must_block(node.get(part, {}))
    node.pop(parts[-1], None)
    return _refused(data)


def _example_without(path: str, _loaded: object) -> str | None:
    """Remove an `absent_reason` from a facet whose carrier is `none`."""
    facet = path.rsplit(".", 1)[0]
    data = _a_valid_example()
    node = _block_under(data, *facet.split("."))
    node["carrier"] = "none"
    node.pop("absent_reason", None)
    return _refused(data)


# § 27's map, written for the run rather than shipped. ⛔ The one fixture class
# here that is built instead of found, and for the opposite reason to
# `_a_collection_example`'s: what this facet points at is somebody's identities,
# so a shipped fixture would be this repository holding a name -- which is the
# whole of what § 27 forbids. The roles and the identities below are words no
# tracker resolves, and the map lives in a directory the run deletes.
PLANTED_ROLE = "the role the work is for"
PLANTED_IDENTITY = "an-identity-no-tracker-resolves"
PLANTED_MAP_FILE = "a-role-to-person-map.yaml"
PLANTED_MARK = "a-mark-the-gate-refuses"


def _with_marks(data: Block, count: int, **stated: Value) -> Block:
    """The example with exactly `count` `label_absent` entries and § 5's block.

    Every entry the example already carries for the check is taken out first,
    so the count is the arm's and not the example's.
    """
    gate = [entry for entry in _members(data.get("readiness") or [])
            if not (isinstance(entry, dict) and entry.get("check") == MARK_CHECK)]
    for n in range(count):
        gate.append({"check": MARK_CHECK, "label": f"{PLANTED_MARK}-{n}",
                     "stop": f"The item carries mark {n}."})
    data["readiness"] = gate
    if stated:
        data[OPEN_QUESTIONS_KEY] = stated
    else:
        data.pop(OPEN_QUESTIONS_KEY, None)
    return data


def _open_questions_suite(check: Callable[[str, bool, str], None]) -> None:
    """§ 5's open questions: the default, the mark resolved off the gate, the refusals."""
    print("\n§ 5's open questions, filed under the gate's own mark:")
    with open_surface(SURFACE) as handle:
        facts = surface_facts(handle.read())

    def answered(data: Block) -> Block:
        return _resolve(data, EXAMPLES, facts, False).open_questions()

    nothing = answered(_with_marks(_a_valid_example(), 0))
    check("a project stating nothing asks, and sets no mark",
          nothing == {"mode": "ask", "label": None, "stop": None,
                      "written_on": None, "heading": None},
          f"answered {nothing!r}")
    marked = answered(_with_marks(_a_valid_example(), 1, mode="file_marked"))
    check("file_marked takes the one label_absent entry's label and stop, in a comment",
          marked == {"mode": "file_marked", "label": f"{PLANTED_MARK}-0",
                     "stop": "The item carries mark 0.", "written_on": "comment",
                     "heading": None},
          f"answered {marked!r}")
    sectioned = answered(_with_marks(_a_valid_example(), 1, mode="file_marked",
                                     written_on="section", heading="Open questions"))
    check("under section the heading is answered with the mark",
          (sectioned["written_on"], sectioned["heading"], sectioned["label"])
          == ("section", "Open questions", f"{PLANTED_MARK}-0"),
          f"answered {sectioned!r}")
    asking = _with_marks(_a_valid_example(), 2, mode="ask")
    check("ask loads beside any number of label_absent entries",
          _refused(asking) is None, f"refused on {_refused(asking)!r}")
    # ⛔ A label that yields once its grouping is exhausted is never the mark, so one
    # beside the mark leaves exactly one to file under (§ 5).
    beside = _with_marks(_a_valid_example(), 1, mode="file_marked")
    gate = beside["readiness"]
    if isinstance(gate, list):
        gate.append({"check": MARK_CHECK, "label": "by-hand", YIELDS_KEY: YIELDS_EXHAUSTED,
                     "stop": "…"})
    beside_said = _refused(beside)
    check("file_marked beside a yielding label loads, and takes the mark that never yields",
          beside_said is None and answered(beside)["label"] == f"{PLANTED_MARK}-0",
          f"refused on {beside_said!r}")
    for count, label in ((0, "no"), (2, "two")):
        data = _with_marks(_a_valid_example(), count, mode="file_marked")
        said = _refusal_said(data)
        check(f"file_marked with {label} label_absent entries is refused on the mode",
              _refused(data) == f"{OPEN_QUESTIONS_KEY}.mode" and MARK_CHECK in said,
              f"refused on {_refused(data)!r}: {said!r}")
    bare = _with_marks(_a_valid_example(), 1, mode="file_marked", written_on="section")
    check("section with no heading is refused on the heading",
          _refused(bare) == f"{OPEN_QUESTIONS_KEY}.heading"
          and "required" in _refusal_said(bare),
          f"refused on {_refused(bare)!r}")
    idle = _with_marks(_a_valid_example(), 1, mode="file_marked", heading="Open questions")
    check("a heading under comment is refused, nothing reading it",
          _refused(idle) == f"{OPEN_QUESTIONS_KEY}.heading"
          and "is stated" in _refusal_said(idle),
          f"refused on {_refused(idle)!r}")
    wrong = _with_marks(_a_valid_example(), 1, mode="file_open")
    check("a mode outside the alternation is refused",
          _refused(wrong) == f"{OPEN_QUESTIONS_KEY}.mode",
          f"refused on {_refused(wrong)!r}")
    stated = _resolve(_with_marks(_a_valid_example(), 1, mode="file_marked"),
                      EXAMPLES, facts, False).unavailable()
    check("the block is declared, so the reader reports none of it as undeclared",
          not any(OPEN_QUESTIONS_KEY in line for line in stated),
          f"reported {[line for line in stated if OPEN_QUESTIONS_KEY in line]!r}")


def _without_facet(data: Block, key: str) -> Block:
    """An example with one top-level key taken out."""
    data.pop(key, None)
    return data


def _without_type_check(data: Block) -> Block:
    """An example with § 54's facet and its `done:` check both taken out."""
    data.pop(TYPE_CHECK_KEY, None)
    data["done"] = [
        entry for entry in as_list(data.get("done"))
        if not (isinstance(entry, dict) and entry.get("check") == TYPE_CHECK_DONE)
    ]
    return data


def _calling(data: Block, command: str) -> Block:
    """An example whose one local check runs `command`."""
    data["checks_local"] = [{"command": command, "proves": "a planted verdict"}]
    return data


def _a_performance_target(**overrides: Value | _Absent) -> Block:
    target: dict[str, Value | _Absent] = {
        "name": "start-up time", "command": "make measure", "figure": "startup_ms", "max": 200,
    }
    target.update(overrides)
    return _stated(target)


def _with_performance(
    *, targets: list[Block] | str | _Absent | None = None, reads: bool = True,
    answered_by: str = "procedure", deploy: Block | None = None, mirrored: bool = False,
    **overrides: Value | _Absent,
) -> Mutation:
    def mutate(data: Block) -> Block:
        if not isinstance(targets, _Absent):
            listed = [_a_performance_target(**overrides)] if targets is None else targets
            data[PERFORMANCE_KEY] = {
                "targets": listed if isinstance(listed, str) else [*listed]}
        if deploy is not None:
            data["deploy"] = [*as_list(data.get("deploy")), deploy]
        if mirrored:
            host = as_block(data["host"])
            host["checks"] = [*as_list(host.get("checks")), {
                "workflow": "A planted measurement", "mirrors": "make  measure",
                "triggers": ["pull_request -> *"]}]
        if reads:
            data["done"] = [{"check": PERFORMANCE_DONE, "answered_by": answered_by,
                             "stop": "a figure misses its limit"}, *as_list(data.get("done"))]
        return data

    return mutate


def _performance_suite(check: Callable[[str, bool, str], None]) -> None:
    print("\n§ 60, the figures a project holds a change to:")
    workflow = next(as_text(one.get("workflow")) for one in as_blocks(
        _get(_a_valid_example(), "host.checks")))
    for label, mutate in (
        ("a target with one limit loads", _with_performance()),
        ("a stated absence of targets loads", _with_performance(targets=PERFORMANCE_NONE,
                                                                reads=False)),
        ("a target with both limits, equal, loads", _with_performance(min=200)),
        ("a target with every plain key loads", _with_performance(
            min=0.5, paths=["src/**"], on_miss=PERFORMANCE_BLOCK, timeout_minutes=2.5)),
        ("a target a host run measures loads", _with_performance(workflow=workflow)),
        ("a mirrored command naming its workflow loads",
         _with_performance(mirrored=True, workflow="A planted measurement")),
        ("two targets of different names load", _with_performance(
            targets=[_a_performance_target(), _a_performance_target(name="memory")])),
    ):
        said = _refused(mutate(_a_valid_example()))
        check(label, said is None, f"refused {said!r}")
    with open_surface(SURFACE) as handle:
        facts = surface_facts(handle.read())
    unstated = _a_valid_example()
    unstated.pop(PERFORMANCE_KEY, None)
    unstated["done"] = [one for one in as_blocks(unstated.get("done"))
                        if one.get("check") != PERFORMANCE_DONE]
    heard = _resolve(unstated, EXAMPLES, facts, False)
    check("a project stating no target hears nothing about it",
          heard.get(PERFORMANCE_KEY) is None
          and not any(PERFORMANCE_KEY in line for line in heard.unavailable()), "it was named")


def _product_documents_suite(check: Callable[[str, bool, str], None]) -> None:
    print("\n§ 62, the documents that describe what a project does:")
    listed: list[Value] = ["README.md", "docs/**/*.md"]
    values: tuple[tuple[str, Value], ...] = (
        ("a list of globs loads", listed), ("a stated absence loads", PRODUCT_DOCUMENTS_NONE))
    for label, value in values:
        stated = _a_valid_example()
        stated[PRODUCT_DOCUMENTS_KEY] = {"files": value}
        said = _refused(stated)
        check(label, said is None, f"refused {said!r}")
    unstated = _a_valid_example()
    unstated.pop(PRODUCT_DOCUMENTS_KEY, None)
    said = _refused(unstated)
    check("a project stating nothing about them loads", said is None, f"refused {said!r}")


def _type_check_suite(check: Callable[[str, bool, str], None]) -> None:
    """§ 54: stated wherever the configuration calls Python, and read by `done:`."""
    print("\n§ 54, the static type check the code mjolnir runs is held to:")
    with open_surface(SURFACE) as handle:
        facts = surface_facts(handle.read())

    # ⛔ The rule's subject: Python called and nothing stated. Read as having no
    # check to run, this would load -- which is the silent default § 54 forbids.
    for label, command in (
        ("an interpreter", "python3 scripts/check.py"),
        ("an interpreter after a variable assignment", "ENV=ci python scripts/check.py"),
        ("a script run directly", "scripts/check.py --all"),
        ("a versioned interpreter later in a chain", "make build && python3.12 -m pytest"),
        ("a project runner", "uv run python scripts/check.py"),
        ("a project runner with an option taking a value",
         "uv run --with mypy python scripts/check.py"),
        ("a prefix that only changes how it runs", "env python3 scripts/check.py"),
        ("a shell's -c", "bash -c \"python3 scripts/check.py\""),
    ):
        data = _calling(_without_type_check(_a_valid_example()), command)
        said = _refusal_said(data)
        check(
            f"Python called through {label} with no type check stated is refused on the key",
            _refused(data) == TYPE_CHECK_KEY and "not the opt-out" in said,
            f"refused on {_refused(data)!r}: {said!r}",
        )
    # The complements: what calls no Python, or calls only the toolkit's own.
    for label, command in (
        ("a shell command", "make check"),
        ("the toolkit's own script through the plugin root",
         "python3 ${CLAUDE_PLUGIN_ROOT}/scripts/close_out.py --queue"),
        ("a word that merely contains the interpreter's name", "pythonic-lint src"),
        ("a gate script the installer copied into the toolkit's directory",
         f"python3 {TOOLKIT_DIRECTORY}/check_body_sections.py"),
    ):
        data = _calling(_without_type_check(_a_valid_example()), command)
        check(
            f"{label} with no type check stated loads",
            _refused(data) is None,
            f"refused on {_refused(data)!r}: {_refusal_said(data)!r}",
        )
    # ⛔ Whose code it is does not turn on the spelling: the same script named by
    # its real location is the toolkit's, through a `~`, an absolute path or a
    # link; and a path merely beside the plugin, or outside it, is not.
    own_script = os.path.join(PLUGIN_ROOT, "scripts", "close_out.py")
    home_before = os.environ.get("HOME")
    with tempfile.TemporaryDirectory() as scratch:
        linked = os.path.join(scratch, "linked-plugin")
        os.symlink(PLUGIN_ROOT, linked)
        outside = os.path.join(scratch, "tools", "check.py")
        os.environ["HOME"] = os.path.dirname(PLUGIN_ROOT)
        try:
            for label, command, loads in (
                ("the toolkit's own script by its absolute path",
                 f"python3 {own_script} --queue", True),
                ("the toolkit's own script by a ~ path into the plugin",
                 f"python3 ~/{os.path.basename(PLUGIN_ROOT)}/scripts/close_out.py --queue",
                 True),
                ("the toolkit's own script through a link to the plugin",
                 f"python3 {linked}/scripts/close_out.py --queue", True),
                ("the toolkit's own script run directly by its absolute path",
                 f"{own_script} --queue", True),
                ("a script by absolute path outside the plugin", f"python3 {outside}", False),
                ("a script in a directory that only shares the plugin's name as a prefix",
                 f"python3 {PLUGIN_ROOT}-fork/scripts/close_out.py", False),
                ("a ~ path outside the plugin",
                 "python3 " + os.path.join("~", "elsewhere", "check.py"), False),
            ):
                data = _calling(_without_type_check(_a_valid_example()), command)
                check(
                    f"{label} with no type check stated "
                    + ("loads" if loads else "is refused on the key"),
                    (_refused(data) is None) if loads else _refused(data) == TYPE_CHECK_KEY,
                    f"refused on {_refused(data)!r}: {_refusal_said(data)!r}",
                )
        finally:
            if home_before is None:
                del os.environ["HOME"]
            else:
                os.environ["HOME"] = home_before
    # ⛔ A string that is not a command is not a call: a label, and a path or a
    # glob outside a key whose value is a command.
    check(
        "a label, a .py glob and a lone .py path outside a command key are not calls",
        python_commands({"labels": ["python"], "spec_corpus": {"files": ["src/**/*.py"]},
                         "e2e_register": {"register": "tests/e2e/test_x.py"}}) == [],
        "counted a string that runs nothing",
    )
    check(
        "and a lone .py script under a command key is one",
        python_commands({"ordering": {"command": "scripts/queue.py"}}) == ["scripts/queue.py"],
        "missed a script a command key runs",
    )
    check(
        "a key the surface states as a command is a command key, § 16's declaration included",
        python_commands({"executed": {"declares": "scripts/count.py"}}) == ["scripts/count.py"],
        "missed a script `executed.declares` runs",
    )
    # ⛔ And the facet's own checker is not a call that makes it required, or the
    # opt-out could never be reached by a project whose only Python it was.
    check(
        "the checker's own command is not counted as calling Python",
        python_commands({TYPE_CHECK_KEY: {"checkers": [{"command": "python3 -m mypy x"}]}})
        == [],
        "counted the facet's own command",
    )

    # The opt-out: loads with a reason, is reported, and carries no done check.
    opted = _calling(_without_type_check(_a_valid_example()), "python3 scripts/check.py")
    opted[TYPE_CHECK_KEY] = {
        "carrier": "none", "absent_reason": "a planted reason", "revisit_when": "never",
    }
    check("the opt-out with a reason loads beside Python",
          _refused(opted) is None, f"refused on {_refused(opted)!r}")
    reported = _resolve(opted, EXAMPLES, facts, False).unavailable()
    check(
        "and the reader names the opt-out, with its reason, under unavailable",
        any(TYPE_CHECK_CARRIER in line and "a planted reason" in line for line in reported),
        f"reported {[line for line in reported if TYPE_CHECK_KEY in line]!r}",
    )
    bare = _calling(_without_type_check(_a_valid_example()), "python3 scripts/check.py")
    bare[TYPE_CHECK_KEY] = {"carrier": "none"}
    check("the opt-out with no reason is refused",
          _refused(bare) is not None and _refused(bare) != TYPE_CHECK_KEY,
          f"refused on {_refused(bare)!r}")
    stated = _resolve(_a_valid_example(), EXAMPLES, facts, False).unavailable()
    check(
        "a stated checker is not reported as unavailable, and is not undeclared",
        not any(TYPE_CHECK_KEY in line for line in stated),
        f"reported {[line for line in stated if TYPE_CHECK_KEY in line]!r}",
    )
    baselined = _a_valid_example()
    _set_path(baselined, TYPE_CHECK_BASELINE, ["scripts/a.py", "hooks/b.py"])
    check("a baseline beside a checker loads, and is not undeclared",
          _refused(baselined) is None
          and not any(TYPE_CHECK_KEY in line
                      for line in _resolve(baselined, EXAMPLES, facts, False).unavailable()),
          f"refused on {_refused(baselined)!r}: {_refusal_said(baselined)!r}")

    # The tree half: Python only the project's own hooks or skills run, with no
    # configuration key calling it, is counted on a load that reads the tree.
    def refused_in(project: str, data: Block) -> str:
        try:
            _resolve(data, project, facts, True)
        except ConfigError as error:
            return f"{error.key}: {error}"
        return ""

    def planted(project: str, relative: str, text: str) -> None:
        path = os.path.join(project, relative)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def hooked(command: str) -> str:
        hook: Block = {"type": "command", "command": command}
        hooks: list[Value] = [hook]
        matcher: Block = {"matcher": "Bash", "hooks": hooks}
        matchers: list[Value] = [matcher]
        event: Block = {"PreToolUse": matchers}
        settings: Block = {"hooks": event}
        return json.dumps(settings)

    for label, relative, text in (
        ("a hook calling Python", HOOK_SETTINGS[0],
         hooked('python3 "$CLAUDE_PROJECT_DIR"/.claude/hooks/guard.py')),
        ("a hook running a .py script directly", HOOK_SETTINGS[0],
         hooked('"$CLAUDE_PROJECT_DIR"/.claude/hooks/guard.py')),
        ("a skill's Python script", os.path.join(SKILLS_DIRECTORY, "own", "run.py"),
         "print('planted')\n"),
    ):
        with tempfile.TemporaryDirectory() as project:
            planted(project, relative, text)
            said_in = refused_in(project, _calling(_without_type_check(_a_valid_example()),
                                                   "make check"))
            check(
                f"⛔ {label}, with nothing in the configuration calling Python and no type "
                "check stated, is refused on the key",
                said_in.startswith(f"{TYPE_CHECK_KEY}:") and "not the opt-out" in said_in,
                said_in or "it loaded",
            )
            opted_in = _calling(_without_type_check(_a_valid_example()), "make check")
            opted_in[TYPE_CHECK_KEY] = {"carrier": "none", "absent_reason": "a planted reason"}
            said_in = refused_in(project, opted_in)
            check(f"and the opt-out lets {label} load",
                  not said_in.startswith(f"{TYPE_CHECK_KEY}:"), said_in)
    for label, relative, text in (
        ("a hook running the toolkit's own script", HOOK_SETTINGS[0],
         hooked('python3 "${CLAUDE_PLUGIN_ROOT}/scripts/enforce.py" pre')),
        ("a skill's shell script", os.path.join(SKILLS_DIRECTORY, "own", "run.sh"),
         "#!/bin/sh\necho planted\n"),
        ("a hook in the one person's settings.local.json", HOOK_SETTINGS[1],
         hooked('python3 "$CLAUDE_PROJECT_DIR"/.claude/hooks/guard.py')),
        ("a hook whose script is outside the project", HOOK_SETTINGS[0],
         hooked("python3 /usr/local/bin/a-planted-notifier.py")),
    ):
        with tempfile.TemporaryDirectory() as project:
            planted(project, relative, text)
            said_in = refused_in(project, _calling(_without_type_check(_a_valid_example()),
                                                   "make check"))
            check(f"{label} does not make the key required",
                  not said_in.startswith(f"{TYPE_CHECK_KEY}:"), said_in)
    with tempfile.TemporaryDirectory() as project:
        planted(project, os.path.join(SKILLS_DIRECTORY, "own", "run.py"), "print('planted')\n")
        try:
            _resolve(_calling(_without_type_check(_a_valid_example()), "make check"),
                     project, facts, False)
            read_tree = ""
        except ConfigError as error:
            read_tree = f"{error.key}: {error}"
        check("a load that reads no tree does not count what the tree runs",
              not read_tree.startswith(f"{TYPE_CHECK_KEY}:"), read_tree)


def _untracked_in_tree_suite(check: Callable[[str, bool, str], None]) -> None:
    """§ 28's private file and § 27's map, read from a tree that carries neither.

    ⛔ A real repository with a real second tree, because what is under test is
    where git says the main checkout is: a fake of that answer would test the
    fake. The files are git-ignored in it, as a project's are.
    """
    import subprocess  # noqa: PLC0415 -- the arms need a repository and a tree
    import tempfile  # noqa: PLC0415

    print("\n§ 28's untracked files, read from a tree that carries none of them:")
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

    def git(where: str, *args: str) -> None:
        subprocess.run(
            ["git", "-c", "user.name=suite", "-c", "user.email=suite@invalid",
             "-c", "commit.gpgsign=false", "-C", where, *args],
            capture_output=True, text=True, check=True, env=env,
        )

    def write(path: str, payload: Value) -> None:
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(_dump_yaml(payload, allow_unicode=True))

    def refusal(read: Callable[[], object]) -> str:
        try:
            read()
        except ConfigError as error:
            return f"{error.key}: {error}"
        return ""

    private_file, people_file = "private.yaml", "people.yaml"
    with open_surface(SURFACE) as handle:
        facts = surface_facts(handle.read())
    with tempfile.TemporaryDirectory() as scratch:
        main = os.path.join(scratch, "main")
        tree = os.path.join(scratch, "tree")
        os.makedirs(main)
        git(main, "init", "-q")
        with open(os.path.join(main, ".gitignore"), "w", encoding="utf-8") as handle:
            handle.write(f"{private_file}\n{people_file}\n")
        git(main, "add", ".gitignore")
        git(main, "commit", "-q", "-m", "ignore the untracked files")
        git(main, "worktree", "add", "-q", "-b", "an-item", tree)
        write(os.path.join(main, private_file), {"a.key": "the main checkout's"})
        write(os.path.join(main, people_file), {PLANTED_ROLE: PLANTED_IDENTITY})

        def people_in(root: str) -> Block:
            data = _a_valid_example()
            data[PEOPLE_KEY] = {"carrier": "file", "source": people_file, "key": "handle"}
            return _resolve(data, root, facts, False).person_for(PLANTED_ROLE)

        read = refusal(lambda: check(
            "a tree lacking the private file reads the main checkout's",
            _read_private_file(tree, private_file, ["a.key"])
            == {"a.key": "the main checkout's"}, "read"))
        if read:
            check("a tree lacking the private file reads the main checkout's", False, read)
        read = refusal(lambda: check(
            "a tree lacking the people map reads the main checkout's",
            people_in(tree)["identity"] == PLANTED_IDENTITY, "read"))
        if read:
            check("a tree lacking the people map reads the main checkout's", False, read)

        block = sorted(facts.get("private_blocks") or {})[0]
        write(os.path.join(main, private_file), {
            "a.key": "the main checkout's", block: {"a": "block the file supplies"}})
        named: Block = {PRIVATE_KEY: {"carrier": PRIVATE_FILE, "source": private_file,
                               "keys": [], "blocks": [{"block": block, "reason": "r"}]}}
        read = refusal(lambda: check(
            "a tree lacking the private file loads a named block from the main checkout's",
            _get(_with_private_blocks(named, tree, facts)[0], block)
            == {"a": "block the file supplies"}, "read"))
        if read:
            check("a tree lacking the private file loads a named block from the main "
                  "checkout's", False, read)

        write(os.path.join(tree, private_file), {"a.key": "the tree's own"})
        check("a tree's own copy is read before the main checkout's",
              _read_private_file(tree, private_file, ["a.key"])
              == {"a.key": "the tree's own"}, "read the main checkout's")
        os.remove(os.path.join(tree, private_file))

        os.remove(os.path.join(main, private_file))
        os.remove(os.path.join(main, people_file))
        mains = os.path.join(os.path.realpath(main), private_file)
        said = refusal(lambda: _read_private_file(tree, private_file, ["a.key"]))
        check("held by neither, the private file is refused naming both paths",
              said.startswith(PRIVATE_SOURCE_PATH)
              and os.path.join(tree, private_file) in said and mains in said, said)
        said = refusal(lambda: people_in(tree))
        check("held by neither, the people map is refused naming both paths",
              said.startswith(f"{PEOPLE_KEY}.source")
              and os.path.join(tree, people_file) in said
              and os.path.join(os.path.realpath(main), people_file) in said, said)

        said = refusal(lambda: _read_private_file(main, private_file, ["a.key"]))
        check("the main checkout reads and names only its own path",
              os.path.join(main, private_file) in said
              and "main checkout" not in said, said)
        check("the main checkout is asked about no second path",
              _untracked_source(main, private_file)[1]
              == [os.path.join(main, private_file)],
              f"{_untracked_source(main, private_file)}")
        loose = os.path.join(scratch, "no-repository")
        os.makedirs(loose)
        check("a skills root in no repository is asked about no second path",
              _untracked_source(loose, private_file)[1]
              == [os.path.join(loose, private_file)],
              f"{_untracked_source(loose, private_file)}")


def _looked_up(role: str, mapping: Value, *, key: str = "handle", written: bool = True,
               carrier: str = "file", source: str = PLANTED_MAP_FILE, **keys: Value) -> str:
    """`identity <value>` where § 27's lookup answers, `stop <key>` where it does not.

    The map is written into a directory of its own and the configuration is
    resolved against that directory, because the pointer is relative to the
    skills root (§ 1).

    ⛔ Every arm reads the **whole** answer and not merely whether one came
    back: the failure § 27 exists against is a lookup that answers with the
    identity this session authenticates as, which is a successful-looking
    answer and not an error.
    """
    import tempfile  # noqa: PLC0415 -- one of the arms that needs a directory

    data = _a_valid_example()
    if carrier == "none":
        data[PEOPLE_KEY] = {
            "carrier": "none",
            "absent_reason": "one identity holds every role here",
        }
    else:
        data[PEOPLE_KEY] = dict(carrier="file", source=source, key=key, **keys)
    with open_surface(SURFACE) as handle:
        facts = surface_facts(handle.read())
    with tempfile.TemporaryDirectory() as root:
        if written:
            with open(os.path.join(root, source), "w", encoding="utf-8") as handle:
                handle.write(_dump_yaml(mapping, allow_unicode=True))
        try:
            config = _resolve(data, root, facts, False)
            return f"identity {config.person_for(role)['identity']}"
        except ConfigError as error:
            return f"stop {error.key}"


# § 7's routes, written for the run. ⛔ The carrier is planted in a directory the
# run deletes, and its name is a word no project uses.
PLANTED_ROUTE_LABEL = "a-label-a-route-names"
PLANTED_ROUTE_TYPE = "a-type-a-route-names"
PLANTED_TYPE_PREFIX = "kind/"
PLANTED_CARRIER = "a-carrier-of-the-projects-own"


# Stands in for the label an item carries for the planted type, which `_routed`
# reads off the example once the prefix that example states is known.
class _Held:
    """The type of `TYPE_LABEL_HELD`, of which that stand-in is the one instance."""


TYPE_LABEL_HELD = _Held()


def _a_classification(**over: Value) -> Block:
    """§ 4.9's facet on labels over a two-label set, with `over` written in."""
    facet: Block = {"carrier": "label", "name": "component", "values": ["backend", "frontend"]}
    facet.update(over)
    return {key: value for key, value in facet.items() if value is not None}


def at_path(data: Block, path: str, value: Value) -> Block:
    """`data` with `value` written at the dotted `path`, intermediate blocks made."""
    parts = path.split(".")
    _block_under(data, *parts[:-1])[parts[-1]] = value
    return data


def _with_typed_routes(data: Block, routes: list[Value]) -> Block:
    """§ 7's routes written in, over a § 4.1 type carried as a prefixed label.

    ⚠️ The planted type is **added** to whatever the example states rather than
    replacing it, since an example's template and prefix map are keyed by its
    own types and a replaced list is refused there before a route is read.
    """
    item = _block_under(data, *("work_item",))
    stated = item.get("type")
    facet = stated if isinstance(stated, dict) else {}
    if facet.get("carrier") != "label":
        facet = {"carrier": "label", "label_prefix": PLANTED_TYPE_PREFIX, "values": []}
        item.pop("template", None)
        item["type_branch_prefix"] = {}
    facet["values"] = [*_members(facet.get("values") or []), PLANTED_ROUTE_TYPE]
    item["type"] = facet
    _block_under(item, *("type_branch_prefix",))[PLANTED_ROUTE_TYPE] = "feature"
    by_type = _get(data, "work_item.template.by_type")
    if isinstance(by_type, dict) and by_type:
        by_type[PLANTED_ROUTE_TYPE] = next(iter(by_type.values()))
    data[ROUTES_KEY] = routes
    return data


def _planted_type_label(data: Block) -> str:
    """The label an item carries for the planted type, under the stated prefix."""
    return f"{_get(data, 'work_item.type.label_prefix') or ''}{PLANTED_ROUTE_TYPE}"


# Where the harness reads a project's own carrier of each kind, written out
# rather than taken from `ROUTE_PLACES`: a fixture placed through the table it
# tests follows that table wherever it points, and asserts nothing about it.
HARNESS_PLACES = {
    "skill": f".claude/skills/{PLANTED_CARRIER}/SKILL.md",
    "command": f".claude/commands/{PLANTED_CARRIER}.md",
}


def _routed(routes: list[Value], values: list[str | _Held], *, written: bool = True,
            root_name: str = "root") -> str:
    """`<kind> <carrier> <present>`, `loop` where nothing routes, `stop <key>`.

    The carrier's file is written only where the harness reads the first
    route's own kind, so a kind read at another kind's place answers absent.
    """
    import tempfile  # noqa: PLC0415 -- one of the arms that needs a directory

    data = _with_typed_routes(_a_valid_example(), routes)
    labels = [_planted_type_label(data) if isinstance(value, _Held) else value
              for value in values]
    with open_surface(SURFACE) as handle:
        facts = surface_facts(handle.read())
    with tempfile.TemporaryDirectory() as scratch:
        root = os.path.join(scratch, root_name)
        os.makedirs(root)
        if written:
            path = os.path.join(root, HARNESS_PLACES[as_text(_must_block(routes[0])["kind"])])
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("a carrier of the project's own\n")
        try:
            answer = _resolve(data, root, facts, False).route_for(labels)
        except ConfigError as error:
            return f"stop {error.key}"
    if not answer["routed"]:
        return "loop"
    return f"{answer['kind']} {answer['carrier']} {answer['present']}"


# § 28's layer, written for the run rather than shipped, and for the reason
# § 27's map is: what the pointer addresses is the class of value this repository
# may not hold, so a shipped fixture would be the tree holding one. ⛔ The value
# below is a word no project uses, and the file lives in a directory the run
# deletes.
PLANTED_PRIVATE_FILE = "a-private-layer.yaml"
PLANTED_PRIVATE_VALUE = "a-value-this-repository-may-not-hold"


def _resolved_privately(listed: list[str], values: Value, *, written: bool = True,
                        read: str | None = None,
                        source: str = PLANTED_PRIVATE_FILE, carrier: str = PRIVATE_FILE,
                        valued: Block | None = None) -> str:
    """`value <v>` where § 28's read answers, `stop <key>` where it does not.

    The listed keys are cleared from the tracked configuration first, which is
    what a project moving its values out of review actually leaves behind;
    `valued` is how an arm writes one back, that being the collision the facet
    refuses.

    ⛔ Every arm reads the **value** and not merely whether a read succeeded. The
    failure § 28 exists against is a layer that resolves to nothing -- an empty
    list is a successful-looking answer, and a day measured from no chats at all
    is what it buys.
    """
    import tempfile  # noqa: PLC0415 -- the layer needs a directory of its own

    data = _a_valid_example()
    for path in listed:
        _with(data, path, None)
    for path, value in (valued or {}).items():
        _with(data, path, value)
    if carrier == PRIVATE_NONE:
        data[PRIVATE_KEY] = {
            "carrier": PRIVATE_NONE,
            "absent_reason": "every value this project states may be committed",
        }
    else:
        data[PRIVATE_KEY] = {
            "carrier": carrier,
            "source": source,
            "keys": list(listed),
        }
    with open_surface(SURFACE) as handle:
        facts = surface_facts(handle.read())
    with tempfile.TemporaryDirectory() as root:
        if written:
            with open(os.path.join(root, source), "w", encoding="utf-8") as handle:
                handle.write(_dump_yaml(values, allow_unicode=True))
        try:
            configuration = _resolve(data, root, facts, False)
            return f"value {configuration.get(read or listed[0])!r}"
        except ConfigError as error:
            return f"stop {error.key}"


def _moved_blocks(rows: Sequence[Value], *, values: Value = None, keep: Iterable[str] = (),
                  keys: Iterable[str] = (), written: bool = True,
                  carrier: str = PRIVATE_FILE, read: str | None = None,
                  report: bool = False) -> str | Block:
    """`value <v>` where a project naming § 28 blocks resolves, `stop <key>` where not.

    Each named block is taken out of a valid example and written to the layer
    whole -- what a project moving a facet out of review leaves behind -- unless
    `values` states the layer instead, or `keep` leaves a block in the tracked
    file as well. `rows` are written into `private.blocks` as given, so a
    malformed row is a row of this call.
    """
    import tempfile  # noqa: PLC0415 -- the layer needs a directory of its own

    data = _a_valid_example()
    moved: Block = {}
    for row in rows:
        path = row.get("block") if isinstance(row, dict) else None
        if isinstance(path, str) and _has(data, path) and path not in moved:
            moved[path] = copy.deepcopy(_get(data, path))
            if path not in keep:
                *parents, leaf = path.split(".")
                _must_block(_get(data, ".".join(parents))).pop(leaf) if parents else data.pop(leaf)
    for key in keys:
        if _has(data, key):
            _with(data, key, None)
    layer = moved if values is None else values
    data[PRIVATE_KEY] = (
        {"carrier": PRIVATE_NONE, "absent_reason": "nothing here is private",
         "blocks": list(rows)}
        if carrier == PRIVATE_NONE
        else {"carrier": carrier, "source": PLANTED_PRIVATE_FILE, "keys": list(keys),
              "blocks": list(rows)}
    )
    with open_surface(SURFACE) as handle:
        facts = surface_facts(handle.read())
    with tempfile.TemporaryDirectory() as root:
        if written:
            with open(os.path.join(root, PLANTED_PRIVATE_FILE), "w", encoding="utf-8") as handle:
                handle.write(_dump_yaml(layer, allow_unicode=True))
        try:
            configuration = _resolve(data, root, facts, False)
        except ConfigError as error:
            return f"stop {error.key}"
        if report:
            return configuration.to_dict()
        return f"value {configuration.get(read or as_text(_must_block(rows[0])['block']))!r}"


def _reported_privately(listed: list[str]) -> Block:
    """What `to_dict` says about a project carrying § 28's layer.

    ⛔ Read off the report rather than asserted about the code: what this holds
    is that the key is named where it sits, that no value is anywhere in the
    output, and that the pointer and the list are stated once -- and the last of
    those is a property of the whole document rather than of any one key.
    """
    data = _a_valid_example()
    for path in listed:
        _with(data, path, None)
    data[PRIVATE_KEY] = {
        "carrier": PRIVATE_FILE,
        "source": PLANTED_PRIVATE_FILE,
        "keys": list(listed),
    }
    with open_surface(SURFACE) as handle:
        facts = surface_facts(handle.read())
    report = _resolve(data, EXAMPLES, facts, False).to_dict()
    rendered = json.dumps(report)
    return {
        "marked": all(
            str(_get(report["config"], path) or "").startswith("<private:")
            for path in listed
        ),
        "valued": PLANTED_PRIVATE_VALUE in rendered,
        "once": rendered.count(PLANTED_PRIVATE_FILE) == 1,
    }


def _refuses_missing_code_root() -> str | None:
    data = _a_valid_example()
    _must_block(data["roots"])["code"] = "a-directory-that-does-not-exist"
    return _refused(data, check_paths=True)


# § 1's named roots. ⛔ The fixtures below are the **shipped** collection rather
# than a shape written here: a hand-built one would be a form this repository
# ships nowhere, and what the arms are for is that the form an adopter copies is
# the form that is held. Found rather than named, for the reason
# `_a_valid_example` is -- a fixture this code pointed at one tracker would be
# the toolkit naming a tracker.
def _a_target_stating(key: str) -> int:
    """The index of the first target in the shipped collection stating `key`.

    ⛔ Found by shape rather than written, which is every fixture here's rule:
    an index spelled out is one reordering away from planting on a target whose
    shape never reads the key, and a plant like that reddens on the shape rule
    instead -- green under a key that says nothing about what was asserted.
    """
    for index, entry in enumerate(
        _members(_absent_as(_get(_a_collection_example() or {}, "deploy"), []))
    ):
        if isinstance(entry, dict) and entry.get(key):
            return index
    return -1


def _a_workflow_the_root_states(data: Block, key: str) -> str | None:
    """A workflow name the named root's own `host.checks` carries (§ 1, § 2)."""
    for check in _members(_absent_as(_get(data, f"roots.code.{key}.host.checks"), [])):
        workflow = check.get("workflow") if isinstance(check, dict) else None
        if isinstance(workflow, str):
            return workflow
    return None


def _deploy_root_broken(index: int, **keys: object) -> str | None:
    """The key the shipped collection refuses on with one target's keys changed.

    ⚠️ The refusals the arms over this expect are all § 33's references into one
    repository, so the plant is written as *which root the target is in* as
    often as it is written as the reference: a reference nobody states would
    redden on its own does-anything-state-it arm, which asserts the opposite of
    the union being closed.
    """
    data = _must_block(_a_collection_example())
    deploy = _get(data, "deploy")
    entry = _must_block(deploy[index] if isinstance(deploy, list) else None)
    for key, value in keys.items():
        if value is _DROP:
            entry.pop(key, None)
        else:
            entry[key] = as_value(value)
    return _refused(data)


def _keep_refusals_in(data: Block) -> Block:
    """Drop every § 31 refusal naming a target `data`'s own `deploy` no longer has.

    ⛔ For the fixtures that remove a target to reach a rule about something
    else: § 31's `refused_on` is resolved against § 33's names, so a target
    taken out from under a tier leaves a reference nothing carries and the
    configuration is refused for *that* instead of for what the fixture was
    built to exercise. ⚠️ It drops rather than rewrites: a tier refused on a
    target this project no longer deploys to is a tier refused on nothing, which
    is what the removal actually made true.
    """
    names = {
        entry.get("name")
        for entry in _members(_absent_as(data.get("deploy"), []))
        if isinstance(entry, dict)
    }
    for tier in _members(_absent_as(_get(data, "test_tiers.tiers"), [])):
        if not isinstance(tier, dict) or "refused_on" not in tier:
            continue
        kept = [
            target for target in _members(_absent_as(tier.get("refused_on"), []))
            if target in names
        ]
        if kept:
            tier["refused_on"] = kept
        else:
            tier.pop("refused_on")
    return data


def _collection_keys() -> list[str]:
    data = _a_collection_example()
    return [str(key) for key in _members(_get(data, "roots.code") or {})] if data else []


def _a_grouping_collection() -> Block | None:
    """The shipped example carrying § 4.8 as a block of named groupings.

    Found by shape rather than named, which is `_a_collection_example`'s rule
    one facet over: a fixture naming a tracker would be this code naming one.
    """
    for path in _examples():
        data = _example_at(path)
        if not isinstance(data, dict):
            continue
        stated = _get(data, GROUPING_KEY)
        if isinstance(stated, dict) and "carrier" not in stated:
            return data
    return None


def _a_carried_grouping() -> Block | None:
    """The shipped example carrying § 4.8's single form with a real carrier.

    ⚠️ Found by the carrier being anything but `none`, so the arms below run
    against the shape an adopter copies rather than one built here -- and an
    example set that ships no carried single form fails those arms instead of
    having them quietly pass against the collection.
    """
    for path in _examples():
        data = _example_at(path)
        if not isinstance(data, dict):
            continue
        if _get(data, f"{GROUPING_KEY}.carrier") not in (None, "none"):
            return data
    return None


def _grouping_stop(data: Block) -> str:
    """The whole refusal § 4.8's lookup gives for an unnamed one of several.

    ⛔ The message rather than the key, because the arm that reads it asserts the
    groupings are **named in it**: a stop that says only *several* leaves whoever
    reads it no further forward than before it fired.
    """
    try:
        with open_surface(SURFACE) as handle:
            _resolve(data, EXAMPLES, surface_facts(handle.read()), False).grouping()
    except ConfigError as error:
        return str(error)
    return "the lookup answered rather than stopping"


def _grouping_or_refused(data: Block, name: str | None = None) -> str:
    """`grouping <name>` where § 4.8's lookup answers, `stop <key>` where not."""
    if not data:
        return "no example carries the shape this fixture is built from"
    with open_surface(SURFACE) as handle:
        facts = surface_facts(handle.read())
    try:
        resolved = _resolve(data, EXAMPLES, facts, False).grouping(name)
    except ConfigError as error:
        return f"stop {error.key}"
    return f"grouping {resolved['name']}"


def _collection_broken(mutate: Callable[[Block], object]) -> str | None:
    """The key a collection with one plant in it refuses on."""
    data = _must_block(_a_collection_example())
    mutate(_must_block(_get(data, "roots.code")))
    return _refused(data)


def _a_plain_code_root() -> str:
    """The key of the code root that declares none, which is the facet's green side."""
    for key, entry in _must_block(_get(_a_collection_example() or {}, "roots.code") or {}).items():
        if isinstance(entry, dict) and not entry.get(COMMAND_ROOTS):
            return key
    return ""


def _command_root_broken(mutate: Callable[[Block], object], *,
                         check_paths: bool = False) -> str | None:
    """The key a collection with one plant in its command roots refuses on.

    `mutate` is handed the **entry** that declares them, so a plant reaches both
    the block and the `host.checks` beside it -- the two halves § 1 states, the
    roots and the reference into them.
    """
    data = _must_block(_a_collection_example())
    mutate(_must_block(_get(data, f"roots.code.{_a_command_root_root()}")))
    return _refused(data, check_paths=check_paths)


def configure_undeclared(data: Block, facts: Facts) -> list[str]:
    """What the report of keys the surface declares nowhere names for `data`."""
    import configure

    with open_surface(SURFACE) as handle:
        return configure.undeclared(handle.read(), data, facts)


def _a_collection_carrying(carrier: str, mapping: Block, **keys: Value) -> Block:
    """The shipped collection with § 4.7's facet carried another way.

    ⛔ The one place a § 4.7 fixture is built rather than shipped, and the reason
    is the shipped collection can carry one carrier at a time: the two it does
    not carry are the two whose matching rules differ from it, so arms over the
    shipped file alone leave `_opens_with` and the one-value rule unexercised.
    ⚠️ The roots are the shipped collection's own, so the mapping is still held
    to the keys a project actually has.
    """
    data = _must_block(_a_collection_example())
    facet = _must_block(_get(data, "work_item.code_root"))
    facet.clear()
    facet.update(carrier=carrier, roots=mapping, **keys)
    return data


def _resolved_or_refused(data: Block, values: list[str]) -> str:
    """`root <slug>` where § 4.7's resolution answers, `stop <key>` where it does not."""
    with open_surface(SURFACE) as handle:
        facts = surface_facts(handle.read())
    try:
        config = _resolve(data, EXAMPLES, facts, False)
    except ConfigError as error:
        return f"refused {error.key}"
    try:
        return f"root {config.root_for(values).root_key}"
    except ConfigError as error:
        return f"stop {error.key}"


def _project_read(configuration: Config, path: str) -> str | None:
    """The message a project-level read of a per-root fact is refused with.

    `None` where the read answered, which is what the complement arm asserts.
    `mirrors` names the accessor rather than a key: the two reach one refusal,
    the accessor asking for the key before it walks the facet.
    """
    try:
        if path == "mirrors":
            configuration.mirrors()
        else:
            configuration.get(path)
    except ConfigError as error:
        return str(error)
    return None


def _a_valid_example_with(path: str, value: Value) -> Block:
    """A complete example with one key written back into it."""
    return _with(_a_valid_example(), path, value)


def _place(data: Block, path: str, value: Value) -> str:
    """Write `value` at `path`, descending into the first entry of any list.

    Returns the path the configuration now carries it at, which is the dotted
    one with an index wherever a list was crossed. ⛔ The index is why this
    exists: a retired key declared inside a list member -- § 13's entries are
    list members -- cannot be written at the surface's own spelling of its path,
    and a plant that silently created a *dict* called `done` instead would
    redden on the shape rule rather than on the retirement it was written for.
    """
    node: Value = data
    parts = path.split(".")
    at: list[str] = []
    for part in parts[:-1]:
        if isinstance(node, list):
            if not node:
                node.append({})
            at.append("[0]")
            node = node[0]
        node = _must_block(node).setdefault(part, {})
        at.append(f".{part}" if at else part)
    if isinstance(node, list):
        if not node:
            node.append({})
        at.append("[0]")
        node = node[0]
    _must_block(node)[parts[-1]] = value
    at.append(f".{parts[-1]}" if at else parts[-1])
    return "".join(at)


def _refuses_a_root_with_no_config() -> tuple[str | None, bool]:
    """(the key the refusal names, whether it also names the root it looked in).

    The examples directory is a root with no configuration in it, so no
    temporary tree is needed to reach this branch.
    """
    root = EXAMPLES
    try:
        load(root)
    except ConfigError as error:
        return error.key, os.path.abspath(root) in str(error)
    return None, False


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, self_test))
