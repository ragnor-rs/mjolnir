#!/usr/bin/env python3
"""The issue implementation's suite: the shapes it was written against, as code.

⛔ **A module of its own rather than a mode of the implementation**, for the
reason the two suites beside it record: a single file carrying both reaches the
code host with no patch, and the gate that holds every added line to the
deferral rule refuses a change it cannot read. ⚠️ The name opens with `_` so that
discovery skips it -- a module in the port's `adapters/` package that names no
kind is refused rather than skipped, which is right for an implementation and
wrong for a suite.

What it holds, and what it cannot reach, are recorded in
`docs/single-source-of-truth.md` § Beside the contract. Nothing here restates
them.

⛔ **No item key is written as a literal anywhere in this file.** Every key is
composed from the project key the shipped example states, which is both the
house rule about identifiers that resolve on somebody's tracker and the reason
the fixture cannot drift from the configuration it is supposed to be a fixture
for.

The implementation is imported by **name** for everything the cases call, and
through the **module** for the one seam they substitute: rebinding a name this
module imported would leave the implementation calling its own.
"""

from __future__ import annotations

import datetime
import json
import os
import re
import sys
import zoneinfo
from typing import Callable, Optional, Sequence, TypeVar, Union

_SUITE_SCRIPTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _SUITE_SCRIPTS not in sys.path:
    sys.path.append(_SUITE_SCRIPTS)

import config  # noqa: E402
import port  # noqa: E402
from config import ConfigError  # noqa: E402
from port import HostUnavailable  # noqa: E402

from adapters import jira as under_test  # noqa: E402
from adapters._policy import forbidden  # noqa: E402
from adapters.jira import (  # noqa: E402
    ACCOUNT_VARIABLE,
    ADAPTER,
    BLOCKS,
    DELIBERATELY_ABSENT,
    KIND,
    NOT_RENDERED,
    OWNED_ELSEWHERE,
    QUERYABLE,
    RENDERED,
    SPRINT_TYPE,
    TOKEN_VARIABLE,
    _sites,
    as_document,
    as_query,
    as_text,
    assign,
    bind,
    comment,
    create_item,
    item_number,
    link_dependency,
    link_relation,
    advance_on_merge,
    read_blockers,
    read_current_grouping,
    read_relations,
    read_item,
    read_vocabulary,
    search_items,
    set_field,
    set_labels,
    set_state,
    write_body,
)

# What the suite puts in the shell so a call can be made at all, and ⛔ what no
# message may contain. ⚠️ **Both** of them: the token for the obvious reason, and
# the account because it is an address, which § 14 bars from a surface outside
# the project just as firmly. The values are recognisable on purpose -- one case
# fails a call and reads the message for them.
AN_ACCOUNT = "ACCOUNT-VALUE-THAT-MUST-NOT-APPEAR"
A_TOKEN = "TOKEN-VALUE-THAT-MUST-NOT-APPEAR"

# Who this credential is, and somebody else. ⛔ Opaque ids rather than names or
# addresses, which is what this tracker answers with and what `assign` writes.
ME = "account-0000-this-credential"
SOMEBODY = "account-0001-somebody-else"

# The interface path a failure message quotes, read from the implementation
# rather than written here: the version is part of the address, and a literal
# would stop matching the day it moves.
API_SHOWN = under_test.API

# The field catalogue this site answers with. ⛔ Every entry carries the whole
# production shape -- an id, a display name and a schema -- because the three
# things the implementation does with a field are resolve the name, read the id
# and shape by the type, and a fixture short of any of them leaves one unreached.
#
# ⚠️ The display names are deliberately **not** the ids: a field is resolved per
# site from whichever name a project states, and a fixture whose names equalled its ids
# would let a guard that matched the caller's spelling read as correct.
FIELDS: list[config.Block] = [
    {"id": "summary", "name": "Summary", "schema": {"type": "string"}},
    {"id": "description", "name": "Description", "schema": {"type": "string"}},
    {"id": "duedate", "name": "Due date", "schema": {"type": "date"}},
    {"id": "timetracking", "name": "Time tracking", "schema": {"type": "timetracking"}},
    {"id": "priority", "name": "Priority", "schema": {"type": "priority"}},
    {"id": "labels", "name": "Labels", "schema": {"type": "array"}},
    {"id": "status", "name": "Status", "schema": {"type": "status"}},
    {"id": "assignee", "name": "Assignee", "schema": {"type": "user"}},
    # The tracker's own sprint field, a list of `json` members that is written by
    # one sprint's id -- recognised by its custom type, never by this name.
    {"id": "customfield_10020", "name": "Sprint",
     "schema": {"type": "array", "items": "json", "custom": SPRINT_TYPE},
     "searchable": True, "clauseNames": ["sprint"]},
    # A custom field, with the site-specific id that is the whole reason a field
    # is resolved per site: readable by name, and refused for a write because
    # this implementation has no shape for its type -- a list of `json` that is
    # not the sprint.
    {"id": "customfield_10060", "name": "Flags",
     "schema": {"type": "array", "items": "json", "custom": "com.example:flags"}},
    # One list field per element type a write is shaped for.
    {"id": "components", "name": "Parts", "schema": {"type": "array", "items": "component"},
     "searchable": True, "clauseNames": ["component"]},
    # ⚠️ Three strings for one field, as the host's own catalogue states them: the
    # display name a write is addressed by, the id, and the clause a query names.
    {"id": "fixVersions", "name": "Ships in", "schema": {"type": "array", "items": "version"},
     "searchable": True, "clauseNames": ["fixVersion"]},
    {"id": "customfield_10050", "name": "Areas", "schema": {"type": "array", "items": "option"},
     "searchable": True, "clauseNames": ["cf[10050]", "Areas"]},
    {"id": "customfield_10051", "name": "Readers", "schema": {"type": "array", "items": "user"}},
    {"id": "customfield_10052", "name": "Words", "schema": {"type": "array", "items": "string"},
     "searchable": False, "clauseNames": ["cf[10052]"]},
    # A number field, which is shaped, so the refusal above is about the type
    # and not about the field being custom.
    {"id": "customfield_10030", "name": "Story points", "schema": {"type": "number"}},
    # The field a move to a finished status offers, as the host's own catalogue
    # states it.
    {"id": "resolution", "name": "Resolution", "schema": {"type": "resolution"}},
]

# What a move into the finished category offers beside the status, as the host
# answers it under `expand=transitions.fields`: keyed by the field's id, with the
# values the move takes. ⚠️ Answered only where the expansion is asked for, which
# is what the host does -- so a move asked without it reads as offering nothing.
RESOLUTIONS = ["Done", "Won't Do"]
MOVE_OFFERS: config.Block = {
    "resolution": {
        "name": "Resolution",
        "required": True,
        "schema": {"type": "resolution"},
        "allowedValues": [{"name": name} for name in RESOLUTIONS],
    },
    "customfield_10030": {
        "name": "Story points", "required": False, "schema": {"type": "number"},
    },
    # One field per remaining shape a move's read-back compares by: a list, a
    # composite and a document.
    "components": {"name": "Parts", "schema": {"type": "array", "items": "component"}},
    "timetracking": {"name": "Time tracking", "schema": {"type": "timetracking"}},
    "description": {"name": "Description", "schema": {"type": "string"}},
    # Offered and of a type no write is shaped for, so the refusal of it is about
    # the type rather than the move.
    "customfield_10060": {
        "name": "Flags", "required": False,
        "schema": {"type": "array", "items": "json", "custom": "com.example:flags"},
    },
}

# Two fields carrying one name, which this tracker allows and which has no
# reading. ⛔ Kept out of the default catalogue and added by the case that wants
# it: a fixture that always carried the ambiguity would make every other case
# assert the refusal instead of the behaviour.
TWINS: list[config.Block] = [
    {"id": "customfield_10040", "name": "Twinned", "schema": {"type": "number"}},
    {"id": "customfield_10041", "name": "Twinned", "schema": {"type": "number"}},
]

# A body using every shape the renderer carries, and one it does not. ⚠️ The
# second is the honest half: what is not rendered comes back as the text it was
# written as, which is lossy and **visible** rather than lossy and silent.
A_BODY = "\n".join([
    "## What this is",
    "",
    "A paragraph, which is the commonest block there is",
    "and which carries a second line.",
    "",
    "- the first thing",
    "- the second thing",
    "",
    "1. one step",
    "2. another step",
    "",
    "```python",
    "return 1",
    "```",
])

A_TABLE = "\n".join([
    "| one | two |",
    "|---|---|",
    "| a | b |",
])

# ⛔ One plant per class the surface states, and a green-side plant beside them:
# an exemption with nothing asserted to stay green is a guard that could be
# refusing everything and reading as correct.
PLANTS = {
    "source_code": "the fix is\n\n```python\nreturn 1\n```\n",
    "file_paths": "it is in plugins/mjolnir/scripts/adapters/jira.py",
    "hosting_details": "reachable at https://internal.example.invalid/admin",
    "branch_names": "landed on feat/5-a-thing yesterday",
}

# ⚠️ Assembled rather than written as a literal, for the reason § 14's own arm
# assembles its plants: a file carrying a token-shaped literal is a secret
# committed by the check that exists to stop that, and the host's own push
# protection refuses the push.
PLANTS["credentials"] = "the key is " + "gh" + "p_" + ("A" * 36)

STAYS_GREEN = (
    "The gate went red on the second predicate, so the item stays where it is "
    "and the person who wrote it has one thing to fix rather than four."
)

# The parameters a write carries that reach the **item** rather than the address.
# ⛔ The distinction is the whole of the policy sweep: a policy bars what an item
# holds, and the path a call is made to is not something an item holds.
TEXT_FIELDS = ("summary", "description")


# --- the fixtures ------------------------------------------------------------


def _example_configuration() -> config.Config:
    """The shipped example for this kind, as the fixture.

    ⛔ Named from `KIND` rather than spelled: this package is the one place a
    tracker's name belongs, and the example beside it is the configuration a
    project of this kind actually writes -- a hand-built fixture here would be a
    second statement of the same block, allowed to disagree with it.
    """
    path = os.path.join(config.EXAMPLES, f"{KIND}.yaml")
    with open(path, encoding="utf-8") as handle:
        loaded = config.load_text(handle.read(), config.EXAMPLES)
    # The example requires a field of every filing; the cases about that state their own.
    config.as_block(loaded.data["tracker"]).pop("create_fields", None)
    return loaded


def _sprinted_configuration() -> config.Config:
    """The shipped example, with its time box held in the tracker's sprint field.

    ⛔ The example's own text with one placeholder filled, rather than a block
    written here: the grouping's every other key stays the example's.
    """
    path = os.path.join(config.EXAMPLES, f"{KIND}.yaml")
    with open(path, encoding="utf-8") as handle:
        text = handle.read().replace("<the field the time box is held in>", "Sprint")
    loaded = config.load_text(text, config.EXAMPLES)
    config.as_block(loaded.data["tracker"]).pop("create_fields", None)
    return loaded


def _versioned_configuration(by: str = "position") -> config.Config:
    """The shipped example, its release scope in the version field and mapped by tier.

    ⛔ The example's own text with its placeholder filled and § 4.8's three
    default keys added under the release scope, rather than a block written
    here: every other key of the grouping stays the example's.
    """
    path = os.path.join(config.EXAMPLES, f"{KIND}.yaml")
    with open(path, encoding="utf-8") as handle:
        text = handle.read().replace(
            "<the field the release scope is held in>", VERSION_FIELD_NAME
        )
    anchor = '      ref_prefix: "release/"\n'
    added = (
        "      default_from: priority\n"
        "      default_map: { High: first, Medium: second, Low: last }\n"
        f"      default_by: {by}\n"
    )
    loaded = config.load_text(text.replace(anchor, anchor + added), config.EXAMPLES)
    config.as_block(loaded.data["tracker"]).pop("create_fields", None)
    return loaded


def _statuses(configuration: config.Config) -> list[config.Block]:
    return config.as_blocks(configuration.get("statuses") or [])


def _status_names(configuration: config.Config) -> list[str]:
    return [str(status.get("name")) for status in _statuses(configuration)]


def _role_status(configuration: config.Config, role: str) -> str | None:
    for status in _statuses(configuration):
        if status.get("role") == role:
            return str(status.get("name"))
    return None


def _category(configuration: config.Config, name: str) -> str:
    """The tracker's own three-way category behind a project's status word.

    ⛔ Derived from the roles the example maps rather than written: `status` and
    `state` are reported apart by the implementation, and a fixture that gave
    every status one category would leave that distinction unasserted.
    """
    if name == _role_status(configuration, "initial"):
        return "new"
    if name == _role_status(configuration, "terminal"):
        return "done"
    return "indeterminate"


def _a_type(configuration: config.Config) -> str:
    """One of the types the example states, for a filing to carry.

    ⛔ Read off § 4.1's own `values` rather than written here: the carrier is
    native on this tracker, so the word is the tracker's and the example is where
    this project's are stated.
    """
    values = config.as_list(configuration.get("work_item.type.values") or [])
    return str(values[0]) if values else "Task"


# --- the host, as one seam ---------------------------------------------------
#
# ⛔ Routes in order, longest first where one path prefixes another. ⚠️ That
# ordering is a rule about this fake and is asserted below: `GET /issue/<key>`
# and `GET /issue/<key>/transitions` differ only in a suffix, and a fake that
# matched the shorter one first would answer a transition list as an issue -- the
# same shadowing the two suites beside this one record.

ROUTES = [
    ("GET", r"^/field$", "fields"),
    ("GET", r"^/myself$", "me"),
    ("GET", r"^/search/jql$", "search"),
    ("GET", r"^/issue/[^/]+/transitions$", "transitions"),
    ("POST", r"^/issue/[^/]+/transitions$", "transition"),
    ("POST", r"^/issue/[^/]+/comment$", "comment"),
    ("GET", r"^/issue/[^/]+/comment$", "conversation"),
    ("PUT", r"^/issue/[^/]+/assignee$", "assignee"),
    ("GET", r"^/issue/[^/]+$", "issue"),
    ("PUT", r"^/issue/[^/]+$", "update"),
    ("POST", r"^/issue$", "create"),
    ("POST", r"^/issueLink$", "link"),
    ("GET", r"^/project/[^/]+/statuses$", "statuses"),
    ("GET", r"^/project/[^/]+/version$", "versions"),
    ("PUT", r"^/version/[^/]+$", "version"),
    ("GET", r"^/project/[^/]+$", "project"),
    ("GET", r"^/rest/agile/1\.0/board/\d+/sprint$", "sprints"),
    ("GET", r"^/rest/agile/1\.0/board$", "boards"),
]

# The boards this project has and the sprints each one holds, as the board
# interface answers them. ⚠️ A board of the kind that carries no sprints sits
# beside the one that does, and it holds an "open" sprint the host would never
# answer for it -- so a read that asked it anyway would list one too many.
SPRINT_FIELD = "customfield_10020"
OPEN_SPRINT: config.Block = {"id": 42, "name": "Sprint 42", "state": "active"}
SECOND_SPRINT: config.Block = {"id": 43, "name": "Sprint 43", "state": "active"}
CLOSED_SPRINT: config.Block = {"id": 41, "name": "Sprint 41", "state": "closed"}
BOARDS: list[config.Block] = [
    {"id": 7, "name": "the sprint board", "type": "scrum"},
    {"id": 8, "name": "the flow board", "type": "kanban"},
]
SPRINTS: dict[int, list[config.Block]] = {7: [CLOSED_SPRINT, OPEN_SPRINT], 8: [SECOND_SPRINT]}

# This project's versions in the project's own order, as the listing answers them.
# ⚠️ The open ones in that order are 2.10, 2.2, 10.0, which no sort of the names
# gives -- so a read that sorted would place every position wrongly -- and a
# released and an archived version sit between them.
VERSION_FIELD_NAME = "Ships in"
VERSIONS: list[config.Block] = [
    {"id": "10001", "name": "1.9", "released": True, "releaseDate": "2026-09-30",
     "archived": False},
    {"id": "10002", "name": "2.10", "released": False, "archived": False},
    {"id": "10003", "name": "2.9-hotfix", "released": False, "archived": True},
    {"id": "10004", "name": "2.2", "released": False, "archived": False},
    {"id": "10005", "name": "10.0", "released": False, "archived": False},
]
# The two a release mark is asked about: one already released, and one open. A
# write carrying a version's other members back unchanged leaves them equal, so
# what holds a mark to its two members is the whole-body assertion.
SHIPPED_VERSION, OPEN_VERSION = VERSIONS[0], VERSIONS[1]
A_RELEASE_DATE = "2026-11-27"


T = TypeVar("T")

# What one of the fake host's routes is: handed the path, the parameters and the
# body, and answering with a body, a `(status, text)` pair, a text or nothing.
Route = Callable[[str, config.Block, Optional[config.Block]], object]

# What a case may hand the fake in place of a route's default: a route, or the
# answer itself.
Answer = Union[Route, "tuple[int, str]", config.Value]


def _block(value: object) -> config.Block:
    """`value` where it is a mapping, else an empty one -- the same object, not a copy."""
    if isinstance(value, dict):
        held: config.Block = value
        return held
    return {}


def _dumped(value: config.Value) -> str:
    """A host's JSON body, typed so the literal handed in is read as a value."""
    return json.dumps(value)


def _as_int(value: config.Value) -> int:
    """`int(value)`, for the values `int` reads."""
    return int(value) if isinstance(value, (int, float, str)) else int(str(value))


def _two_empty() -> tuple[config.Block, config.Block]:
    """Two empty answers, where a pair of reads did not come back as a pair."""
    return {}, {}


def _three_empty() -> tuple[config.Block, config.Block, config.Block]:
    """Three empty answers, where three reads did not come back as three."""
    return {}, {}, {}


def _at(value: config.Value, *keys: str) -> config.Value:
    """`value[key][key]...`, raising `KeyError` where a step is not there."""
    for key in keys:
        value = config.as_block(value)[key]
    return value


def route(method: str, path: str) -> str | None:
    for verb, pattern, name in ROUTES:
        if verb == method and re.match(pattern, path):
            return name
    return None


class _Host:
    """A transport that answers as the host does, and records what was asked.

    ⛔ A fake rather than a mock: it answers by **which route was called** rather
    than by the order this module happens to call in, so a refactor that reorders
    calls does not redden it and a call that moves to the wrong object does.

    ⛔ **It keeps state, which the two fakes beside it do not need to.** Three
    properties of this implementation are only reachable through a write followed
    by a read -- the dependency direction, a set of labels that replaces rather
    than adds, and a transition that lands on the status it was matched by -- so
    the writes below mutate the stored items and the reads answer from them.
    ⚠️ **And the link is stored by the host's own rule rather than by the
    adapter's choice**: an entry on the outward issue carries `inwardIssue` and
    the other way round, which is what makes the direction a round trip can fail.
    """

    def __init__(
        self,
        configuration: config.Config,
        answers: dict[str, Answer] | None = None,
        issues: list[config.Block] | None = None,
        *,
        fields: list[config.Block] | None = None,
        boards: list[config.Block] | None = None,
        sprints: dict[int, list[config.Block]] | None = None,
        versions: list[config.Block] | None = None,
        changelog: dict[str, list[config.Block]] | None = None,
    ):
        self.configuration = configuration
        self.answers: dict[str, Answer] = dict(answers or {})
        self.issues: dict[str, config.Block] = {
            config.as_text(issue["key"]): issue
            for issue in (self._default_issues() if issues is None else issues)
        }
        # The fixtures the routes answer from, each the shared one unless a case
        # hands its own.
        self.fields = list(FIELDS if fields is None else fields)
        self.boards = list(BOARDS if boards is None else boards)
        self.sprints = dict(SPRINTS if sprints is None else sprints)
        self.versions = [dict(one) for one in (VERSIONS if versions is None else versions)]
        self.changelog = dict({} if changelog is None else changelog)
        self.filed = 0
        self.calls: list[str] = []
        self.sent: list[tuple[str, config.Block]] = []
        self.addressed: list[str] = []
        self.authorised: list[bool] = []

    # -- the items this site holds

    def key(self, number: int) -> str:
        return f"{self.configuration.get('tracker.project_key')}-{number}"

    def _issue(
        self,
        number: int,
        summary: str,
        *,
        status: str | None = None,
        labels: Sequence[config.Value] = (),
        assignee: str | None = None,
        body: str | None = None,
        estimate: str | None = None,
    ) -> config.Block:
        names = _status_names(self.configuration)
        word = status or names[0]
        return {
            "id": str(10000 + number),
            "key": self.key(number),
            "fields": {
                "summary": summary,
                "description": as_document(A_BODY if body is None else body),
                "status": {
                    "name": word,
                    "statusCategory": {"key": _category(self.configuration, word)},
                },
                "issuetype": {"name": _a_type(self.configuration)},
                "priority": {"name": "Medium"},
                "labels": list(labels),
                "assignee": None if assignee is None else {
                    "accountId": assignee, "displayName": "Whoever"
                },
                "issuelinks": [],
                "timetracking": {} if estimate is None else {"originalEstimate": estimate},
                "duedate": None,
                "fixVersions": [],
                "created": "2026-10-01T00:00:00.000+0000",
                "updated": "2026-10-02T00:00:00.000+0000",
                "customfield_10020": [{"name": "a sprint"}],
                "customfield_10030": None,
            },
        }

    def _default_issues(self) -> list[config.Block]:
        names = _status_names(self.configuration)
        return [
            self._issue(1, "a first item", labels=["alpha"]),
            self._issue(
                2, "a second item", status=names[1] if len(names) > 1 else names[0]
            ),
            self._issue(3, "a third item", assignee=ME, estimate="2h"),
        ]

    def item(self, path: str) -> config.Block:
        wanted = path.split("/")[2]
        if wanted not in self.issues:
            raise AssertionError(
                f"this suite's host was asked for `{wanted}`, which it does not "
                "hold -- a call addressed an item no fixture states"
            )
        return self.issues[wanted]

    # -- the routes

    def _answer_issue(
        self, path: str, params: config.Block, _body: config.Block | None
    ) -> config.Block:
        issue = self.item(path)
        held = config.as_block(issue["fields"])
        # A user is written by `id` and answered as `accountId`.
        for name, value in held.items():
            if isinstance(value, list):
                held[name] = [
                    {"accountId": one["id"]}
                    if isinstance(one, dict) and one.get("id") in (ME, SOMEBODY) else one
                    for one in value
                ]
        wanted = {name for name in str(params.get("fields") or "").split(",") if name}
        fields = (
            held
            if not wanted
            else {
                name: value for name, value in held.items() if name in wanted
            }
        )
        answer: config.Block = {"id": issue["id"], "key": issue["key"], "fields": fields}
        if "changelog" in str(params.get("expand") or ""):
            # ⚠️ Newest first, which is the one ordering this host's own
            # item-level history gives -- and the bound the operation reading it
            # states, since it is one page and not the whole log.
            histories: list[config.Value] = list(
                self.changelog.get(config.as_text(issue["key"]), [])
            )
            answer["changelog"] = {"histories": histories}
        return answer

    def _answer_transitions(
        self, path: str, params: config.Block | None, _body: config.Block | None
    ) -> config.Block:
        issue = self.item(path)
        expanded = "transitions.fields" in str((params or {}).get("expand") or "")
        here = _at(issue, "fields", "status", "name")
        offered: list[config.Value] = []
        for index, name in enumerate(_status_names(self.configuration)):
            if name == here:
                continue
            # ⛔ The transition's own name is deliberately **not** the status it
            # leads to. Every workflow is free to name a verb nothing like its
            # target, and a fixture whose two fields agreed would let an
            # implementation matching the wrong one read as correct.
            category = _category(self.configuration, name)
            move: config.Block = {
                "id": str(10 + index),
                "name": f"a verb {index}",
                "to": {"name": name, "statusCategory": {"key": category}},
                "hasScreen": category == "done",
                "isAvailable": True,
            }
            if expanded:
                move["fields"] = dict(MOVE_OFFERS) if category == "done" else {}
            offered.append(move)
        return {"transitions": offered}

    def _do_transition(
        self, path: str, _params: config.Block, body: config.Block | None
    ) -> tuple[int, str] | None:
        issue = self.item(path)
        wanted = str(config.as_block((body or {}).get("transition") or {}).get("id"))
        sent = config.as_block((body or {}).get("fields") or {})
        expand: config.Block = {"expand": "transitions.fields"}
        for move in config.as_blocks(self._answer_transitions(path, expand, None)["transitions"]):
            if move["id"] == wanted:
                unoffered = sorted(set(sent) - set(config.as_block(move["fields"])))
                if unoffered:
                    # The host's own refusal of a field the move has no screen
                    # for, which is a `400` naming it.
                    return 400, _dumped({"errors": {
                        name: "Field cannot be set." for name in unoffered
                    }})
                held = config.as_block(issue["fields"])
                held["status"] = {
                    "name": _at(move, "to", "name"),
                    "statusCategory": _at(move, "to", "statusCategory"),
                }
                held.update(sent)
                return None
        raise AssertionError(
            f"this suite's host was asked for transition `{wanted}`, which it did "
            "not offer -- the id written was not one read"
        )

    def _sprint_held(self, value: config.Value) -> list[config.Value] | None:
        """A sprint write, stored as this host stores it; `None` where it refuses.

        ⛔ The host takes one sprint's id and answers the field as a list of the
        sprint's own structure; anything else is its `400`, so a write that sent a
        name or a list fails here exactly where it would there.
        """
        if isinstance(value, bool) or not isinstance(value, int):
            return None
        for sprints in self.sprints.values():
            for sprint in sprints:
                if sprint["id"] == value:
                    return [dict(sprint)]
        return None

    def _do_update(
        self, path: str, _params: config.Block, body: config.Block | None
    ) -> tuple[int, str] | None:
        issue = self.item(path)
        for name, value in config.as_block((body or {}).get("fields") or {}).items():
            if name == SPRINT_FIELD:
                value = self._sprint_held(value)
                if value is None:
                    return 400, _dumped({"errors": {name: "Number value expected"}})
            config.as_block(issue["fields"])[name] = value
        return None

    def _answer_boards(
        self, _path: str, params: config.Block, _body: config.Block | None
    ) -> config.Block:
        kind = params.get("type")
        boards: list[config.Value] = [
            board for board in self.boards if kind in (None, board["type"])
        ]
        return {"startAt": 0, "isLast": True, "values": boards}

    def _answer_versions(
        self, _path: str, params: config.Block, _body: config.Block | None
    ) -> config.Block:
        """The paged version listing, in the project's order only when asked for.

        ⚠️ Asked for no order, it answers by id, newest first, which is an order
        the host is free to use -- so a read that dropped the order it asked for
        would count positions in that one instead.
        """
        held = [dict(version) for version in self.versions]
        if params.get("orderBy") not in ("sequence", "+sequence"):
            held.sort(key=lambda version: -int(config.as_text(version["id"])))
        values: list[config.Value] = list(held)
        return {"startAt": 0, "isLast": True, "values": values}

    def _answer_sprints(
        self, path: str, params: config.Block, _body: config.Block | None
    ) -> tuple[int, str] | config.Block:
        board = int(path.split("/")[-2])
        held = next(one for one in self.boards if one["id"] == board)
        if held["type"] != "scrum":
            return 400, _dumped({"errorMessages": ["The board does not support sprints"]})
        state = params.get("state")
        sprints: list[config.Value] = [
            sprint for sprint in self.sprints.get(board, [])
            if state in (None, sprint["state"])
        ]
        return {"startAt": 0, "isLast": True, "values": sprints}

    def _do_version(
        self, path: str, _params: config.Block, body: config.Block | None
    ) -> tuple[int, str] | config.Block:
        """A version write, stored as this host stores it: the members sent replace
        the ones held, and the whole version comes back."""
        wanted = path.split("/")[-1]
        for version in self.versions:
            if version["id"] == wanted:
                version.update(body or {})
                return dict(version)
        return 404, _dumped({"errorMessages": [f"Could not find version {wanted}"]})

    def _do_assignee(
        self, path: str, _params: config.Block, body: config.Block | None
    ) -> None:
        issue = self.item(path)
        account = (body or {}).get("accountId")
        config.as_block(issue["fields"])["assignee"] = (
            None if account is None else {"accountId": account, "displayName": "Whoever"}
        )
        return None

    def _do_create(
        self, _path: str | None, _params: config.Block | None, body: config.Block | None
    ) -> tuple[int, str] | config.Block:
        fields = config.as_block((body or {}).get("fields") or {})
        self.filed += 1
        number = 100 + self.filed
        issue = self._issue(
            number,
            str(fields.get("summary") or ""),
            labels=list(config.as_list(fields.get("labels") or [])),
        )
        held = config.as_block(issue["fields"])
        held["description"] = fields.get("description")
        held[SPRINT_FIELD] = None
        for name, value in fields.items():
            if name == SPRINT_FIELD:
                value = self._sprint_held(value)
                if value is None:
                    self.filed -= 1
                    return 400, _dumped({"errors": {name: "Number value expected"}})
                held[name] = value
            elif name not in held or held[name] in (None, []):
                # A field an item is made with empty, the version list among
                # them, takes what the filing sent.
                held[name] = value
        held["issuetype"] = {
            "name": str(config.as_block(fields.get("issuetype") or {}).get("name"))
        }
        self.issues[config.as_text(issue["key"])] = issue
        return {"id": issue["id"], "key": issue["key"], "self": "<the item's own address>"}

    def _do_link(
        self, _path: str, _params: config.Block, body: config.Block | None
    ) -> None:
        """One link, stored by **this host's** rule and not by the adapter's.

        ⛔ The entry an issue carries names the *other* side, so the outward
        issue's entry holds `inwardIssue` and the inward issue's holds
        `outwardIssue`. Which is what makes the direction falsifiable: an adapter
        that swapped the two would write a link this stores the other way round,
        and the read-back would name the wrong item.
        """
        body = body or {}
        kind = config.as_block(body.get("type") or {}).get("name")
        inward = config.as_block(body.get("inwardIssue") or {}).get("key")
        outward = config.as_block(body.get("outwardIssue") or {}).get("key")
        for key, side, other in ((outward, "inwardIssue", inward), (inward, "outwardIssue", outward)):
            if key not in self.issues:
                raise AssertionError(
                    f"this suite's host was asked to link `{key}`, which it does "
                    "not hold"
                )
            links = config.as_list(_at(self.issues[config.as_text(key)], "fields", "issuelinks"))
            beside = config.as_block(self.issues[config.as_text(other)]["fields"])
            links.append({
                "id": f"link-{len(links) + 1}",
                # ⚠️ The dependency's own wording for its own type, and a
                # wording of the type's own name for any other: which side an
                # entry is read from is the fact under test, and a fixture
                # wording every type as the dependency would let a relation
                # read back in words that belong to a blocker.
                "type": {
                    "name": kind,
                    "inward": under_test.INWARD_READS if kind == BLOCKS else f"is {kind} of",
                    "outward": under_test.OUTWARD_READS if kind == BLOCKS else str(kind),
                },
                # ⚠️ The summary as well as the status, because the host puts both
                # in a link payload. A fixture carrying only what the code read at
                # the time it was written is a fixture that cannot see a field go
                # unread -- which is how the blocker's own name went uncarried.
                side: {
                    "key": other,
                    "fields": {
                        "status": beside["status"],
                        "summary": beside.get("summary"),
                    },
                },
            })
        return None

    def _answer_search(
        self, _path: str, params: config.Block, _body: config.Block | None
    ) -> config.Block:
        issues: list[config.Value] = list(self.issues.values())
        return {
            "issues": issues,
            "isLast": True,
            "jql": params.get("jql"),
        }

    def defaults(self) -> dict[str, Route]:
        return {
            "fields": lambda *_: self.fields,
            "me": lambda *_: {"accountId": ME, "displayName": "This Credential"},
            "issue": self._answer_issue,
            "transitions": self._answer_transitions,
            "transition": self._do_transition,
            "update": self._do_update,
            "assignee": self._do_assignee,
            "comment": lambda *_: {"id": "comment-1"},
            "conversation": lambda *_: {"total": 0, "comments": []},
            "create": self._do_create,
            "link": self._do_link,
            "search": self._answer_search,
            "boards": self._answer_boards,
            "sprints": self._answer_sprints,
            "versions": self._answer_versions,
            "version": self._do_version,
            # ⛔ Two issue types with **overlapping** state sets, which is what
            # this tracker actually publishes: a vocabulary read that took one
            # type's words would state a set the other half of the backlog
            # cannot hold, and one that concatenated them would state a word
            # twice.
            "statuses": lambda *_: [
                {"name": "Task", "statuses": [
                    {"name": "To Do"}, {"name": "In Progress"}, {"name": "Done"},
                ]},
                {"name": "Bug", "statuses": [
                    {"name": "To Do"}, {"name": "Triage"}, {"name": "Done"},
                ]},
            ],
            "project": lambda *_: {
                "key": str(self.configuration.get("tracker.project_key") or ""),
                "issueTypes": [{"name": "Task"}, {"name": "Bug"}],
            },
        }

    def __call__(
        self,
        method: str,
        path: str,
        params: config.Block | None = None,
        body: config.Block | None = None,
        *,
        where: str = "",
        auth: str = "",
    ) -> tuple[int, str]:
        # ⛔ Recorded rather than ignored. The address and the credential are
        # resolved above this seam, and a transport that was handed neither is
        # how a guard on either comes to be unreachable -- which is the defect
        # this suite found and the assertion below is what holds it.
        self.addressed.append(where)
        self.authorised.append(bool(auth))
        name = route(method, path)
        if name is None:
            raise AssertionError(
                f"this suite's host was called as `{method} {path}`, which no route "
                "of it names -- a call that moved to another object, or a route the "
                "fake has not grown yet"
            )
        self.calls.append(name)
        self.sent.append((name, {"path": path, "params": dict(params or {}), "body": body}))
        found = self.answers.get(name, self.defaults()[name])
        answer: object = found(path, dict(params or {}), body) if callable(found) else found
        if isinstance(answer, tuple):
            pair: tuple[int, str] = answer
            return pair
        if answer is None:
            # The empty answer two of this host's writes give, which is a `204`
            # and not a body nobody sent.
            return 204, ""
        if isinstance(answer, str):
            return 200, answer
        return 200, json.dumps(answer)

    def writes(self) -> list[str]:
        reads = {
            "fields", "me", "issue", "transitions", "search", "boards", "sprints",
            "versions", "statuses",
        }
        return [call for call in self.calls if call not in reads]

    def sent_for(self, name: str) -> list[config.Block]:
        return [what for called, what in self.sent if called == name]


# --- self-test ---------------------------------------------------------------


def self_test() -> int:
    failures = 0

    def check(label: str, condition: object, detail: str = "") -> None:
        nonlocal failures
        if condition:
            print(f"  ok    {label}")
        else:
            failures += 1
            print(f"  FAIL  {label}{': ' + detail if detail else ''}")

    # ⛔ All three helpers catch **everything**, each reporting the other
    # outcomes as themselves rather than letting them out. A deliberate break
    # that made an operation raise the other kind of exception killed the run on
    # a traceback where a verdict belongs -- the defect the port's own suite
    # records, and the reason this gate must always print a count.
    def refused(call: Callable[[], object]) -> str | None:
        try:
            call()
        except ConfigError as error:
            return error.key
        except Exception as error:
            return f"<{type(error).__name__}: {error}>"
        return None

    def refused_with(call: Callable[[], object]) -> str:
        """`refused`'s key, with the refusal's own words after it, or `""` where nothing refused."""
        try:
            call()
        except ConfigError as error:
            return f"{error.key}: {error}"
        except Exception as error:
            return f"<{type(error).__name__}: {error}>"
        return ""

    def unavailable(call: Callable[[], object]) -> str | None:
        try:
            call()
        except HostUnavailable as error:
            return str(error)
        except Exception as error:
            return f"<{type(error).__name__}: {error}>"
        return None

    def ran(call: Callable[[], T]) -> T | config.Block:
        try:
            return call()
        except Exception as error:
            return {"<raised>": f"{type(error).__name__}: {error}"}

    def with_host(host: under_test.Transport, call: Callable[[], T]) -> T | config.Block:
        was = under_test.TRANSPORT
        under_test.TRANSPORT = host
        try:
            return ran(call)
        finally:
            under_test.TRANSPORT = was

    def got(answer: object, key: str, default: config.Value = None) -> config.Value:
        """One key out of an operation's answer, or `default` where it failed."""
        return _block(answer).get(key, default) if isinstance(answer, dict) else default

    def keys_of(answer: object, key: str) -> list[config.Value]:
        return [entry.get("key") for entry in config.as_blocks(got(answer, key))]

    def body_of(host: _Host, name: str) -> config.Block:
        made = host.sent_for(name)
        return config.as_block(made[0]["body"] or {}) if made else {}

    def params_of(host: _Host, name: str) -> config.Block:
        made = host.sent_for(name)
        return config.as_block(made[0]["params"]) if made else {}

    # The shell this suite runs its calls in. ⛔ Set here and restored at the
    # end: `_credentials` reads the environment, so without this every case
    # below would be asserting the same missing-variable failure.
    was_environment = {
        name: os.environ.get(name) for name in (ACCOUNT_VARIABLE, TOKEN_VARIABLE)
    }
    os.environ[ACCOUNT_VARIABLE], os.environ[TOKEN_VARIABLE] = AN_ACCOUNT, A_TOKEN

    try:
        configuration = _example_configuration()
        broken = None
    except Exception as error:  # the example is this suite's one input
        configuration, broken = None, f"{type(error).__name__}: {error}"
    check(f"the shipped example for `{KIND}` loads", configuration is not None, broken or "")
    if configuration is None:
        print(f"\n{failures} assertion(s) did not hold.")
        return 1
    check(
        "and states this kind, so the fixture is the configuration a project writes",
        configuration.tracker_kind == KIND,
        f"states {configuration.tracker_kind!r}",
    )
    bind(configuration)
    _sites.clear()

    def host(
        answers: dict[str, Answer] | None = None,
        issues: list[config.Block] | None = None,
        *,
        fields: list[config.Block] | None = None,
        boards: list[config.Block] | None = None,
        sprints: dict[int, list[config.Block]] | None = None,
        versions: list[config.Block] | None = None,
        changelog: dict[str, list[config.Block]] | None = None,
    ) -> _Host:
        _sites.clear()
        # The workflow of the type this suite's items carry holds the example's own words, so
        # a move is held to the type's set (§ 4.2) and a case that plants another set says so.
        # ⛔ And each type the example states a workflow of its own for holds that workflow's
        # words, so the port's refusal at load reads the example's own per-type statement.
        workflows: list[config.Value] = [{
            "name": _a_type(configuration),
            "statuses": [{"name": word} for word in names],
        }]
        for kind, listed in config.as_block(
            configuration.get(f"work_item.type.{config.STATUSES_BY_TYPE}") or {}
        ).items():
            words: list[config.Value] = [
                {"name": config.as_block(one).get("name")} for one in config.as_list(listed)
            ]
            workflows.append({"name": kind, "statuses": words})
        typed: dict[str, Answer] = {"statuses": workflows}
        return _Host(
            configuration, {**typed, **(answers or {})}, issues, fields=fields, boards=boards,
            sprints=sprints, versions=versions, changelog=changelog,
        )

    # ⛔ The status words, the project key and the type these cases use are read
    # off the example, never written here: a literal would be a second statement
    # of the same vocabulary and would rot the day the example is reworded.
    names = _status_names(configuration)
    project = str(configuration.get("tracker.project_key") or "")
    initial = _role_status(configuration, "initial")
    second = names[1] if len(names) > 1 else None
    third = names[2] if len(names) > 2 else None
    check(
        "the example states a project key, an `initial` role and two more statuses",
        bool(project) and bool(initial) and bool(second) and bool(third),
        f"states project={project!r} initial={initial!r} second={second!r} third={third!r}",
    )
    if not (project and initial and second and third):
        print(f"\n{failures} assertion(s) did not hold.")
        return 1

    def key(number: int) -> str:
        return f"{project}-{number}"

    def foreign(number: int) -> str:
        """A key of **another** project, composed rather than written.

        ⛔ No item key is a literal anywhere in this file: a quoted string of
        that shape reads as an identifier resolving on somebody's tracker, which
        the sweep in `tools/` forbids anywhere in the tree. Composing it from the
        example's own key is also what keeps this fixture from drifting away
        from the configuration it is a fixture for.
        """
        return f"{project}X-{number}"

    # --- the operation list, against the surface the port reads -------------
    # --- the vocabularies this project states, before a configuration -------
    #
    # ⛔ The decision this tracker makes that no other does: statuses are stated
    # **per issue type**, so the read flattens them and keeps first appearance.
    # A reading that took one type's would state a set half the backlog cannot
    # hold, and one that concatenated them would offer a word twice.
    site = _Host(configuration)
    vocabulary = with_host(site, read_vocabulary)
    statuses = _block(got(vocabulary, "statuses"))
    status_words = config.as_list(statuses.get("values"))
    types = _block(got(vocabulary, "types"))
    labels = _block(got(vocabulary, "labels"))
    check(
        "the status words are every issue type's, flattened in first-appearance order",
        statuses.get("answer") == port.VOCABULARY_READ
        and statuses.get("values") == ["To Do", "In Progress", "Done", "Triage"],
        f"answered {statuses!r}",
    )
    check(
        "a word two types share is stated once rather than twice",
        status_words.count("To Do") == 1,
        f"answered {statuses.get('values')!r}",
    )
    per_type = _block(got(vocabulary, config.STATUSES_BY_TYPE))
    check(
        "and each type's own words are published beside them, for § 4.2's load-time check",
        per_type.get("answer") == port.VOCABULARY_READ
        and per_type.get("values") == {
            "Task": ["To Do", "In Progress", "Done"], "Bug": ["To Do", "Triage", "Done"]},
        f"answered {per_type!r}",
    )
    check(
        "the native issue types are read, which is what § 4.1's carrier turns on",
        types.get("answer") == port.VOCABULARY_READ
        and types.get("values") == ["Task", "Bug"],
        f"answered {types!r}",
    )
    # ⛔ The label set is this tracker's own absence: site-wide rather than a
    # project's, so there is no set a project states -- reported unestablished
    # and never as a project with no labels.
    check(
        "the label set is unestablished, a label here belonging to the whole site",
        labels.get("answer") == port.VOCABULARY_UNESTABLISHED
        and labels.get("values") is None,
        f"answered {labels!r}",
    )
    down = _Host(configuration, answers={"statuses": (500, "the host is down")})
    vocabulary = with_host(down, read_vocabulary)
    check(
        "a site that did not answer leaves the statuses unestablished, not empty",
        _block(got(vocabulary, "statuses")).get("answer")
        == port.VOCABULARY_UNESTABLISHED,
        f"answered {got(vocabulary, 'statuses')!r}",
    )

    stated = port.surface_operations()
    check(
        "every operation the surface states is implemented or deliberately absent",
        set(stated) - set(ADAPTER.operations) == set(DELIBERATELY_ABSENT),
        "unimplemented and unaccounted for: "
        f"{sorted(set(stated) - set(ADAPTER.operations) - set(DELIBERATELY_ABSENT))}",
    )
    check(
        "and nothing is implemented that the surface does not state",
        not set(ADAPTER.operations) - set(stated),
        f"implements {sorted(set(ADAPTER.operations) - set(stated))}",
    )
    # ⛔ Read through `check`, not beside it. Discovery refuses a module in the
    # package it cannot import, so a stray file beside this one takes the
    # registry down -- and an uncaught refusal here ends the run on a traceback
    # where the verdict and the count belong.
    try:
        discovered, unresolved = port.Port(configuration).adapter, None
    except ConfigError as error:
        discovered, unresolved = None, str(error)
    check(
        "the port resolves an implementation of this kind, declaring these operations",
        discovered is not None
        and discovered is not port.UNCONFIGURED
        and sorted(discovered.operations) == sorted(ADAPTER.operations),
        unresolved or f"resolved {discovered!r}",
    )
    # ⛔ The claim about this kind that cannot be read off the absence list in
    # general: there is no closing keyword here, so this is the first
    # implementation to leave `link_for_close` absent while implementing the
    # advance that follows a merge.
    check(
        "`link_for_close` is absent while `advance_on_merge` is implemented",
        "link_for_close" not in ADAPTER.operations
        and "advance_on_merge" in ADAPTER.operations,
    )
    absent_port = port.Port(configuration, adapter=ADAPTER, stated=stated)
    outcomes = {name: absent_port.invoke(name) for name in DELIBERATELY_ABSENT}
    check(
        "each absent operation comes back as the surface's stated fallback",
        all(
            not outcome.performed and not outcome.failed and outcome.detail == stated[name]
            for name, outcome in outcomes.items()
        ),
        f"got {[str(outcome) for outcome in outcomes.values()]!r}",
    )
    check(
        "and the capability query answers no for each of them",
        not any(absent_port.implements(name) for name in DELIBERATELY_ABSENT),
    )
    check(
        "while every operation this tracker does have reads as present",
        all(absent_port.implements(name) for name in ADAPTER.operations),
    )

    # --- `writer: never`, honoured through the port rather than here ---------
    #
    # ⛔ Asked through `Port.advance_to` and not of this module, because the
    # writer refusal is § 4.2's and the port is what performs it: a case that
    # checked the words here would prove nothing about what a role meets. What
    # this holds is the half that is **this** example's -- every status it maps
    # is written by somebody other than the procedure, so a whole loop over them
    # writes nothing at all and says so for each.
    writers = {
        str(status.get("role")): str(status.get("writer"))
        for status in _statuses(configuration)
    }
    check(
        "the example states a writer other than the procedure for every status",
        bool(writers) and all(writer != "procedure" for writer in writers.values()),
        f"states {writers!r}",
    )
    refusals: dict[str, port.Outcome | config.Block] = {}
    never_writing = host()
    # ⚠️ A Bug, whose type states no workflow of its own: the example states a Task's (§ 4.2),
    # and these arms are about `statuses`, which a move naming no item is never read against.
    a_bug: config.Block = {"key": key(1), "type": "Bug"}
    for role in sorted(writers):

        def advance(role: str = role) -> port.Outcome:
            return port.Port(configuration, adapter=ADAPTER, stated=stated).advance_to(
                role, a_bug
            )

        outcome = with_host(never_writing, advance)
        refusals[role] = outcome
    check(
        "an advance to each of them is refused with the writer named, and none is a failure",
        all(
            (isinstance(outcome, port.Outcome) and outcome.refused)
            and (outcome.writer if isinstance(outcome, port.Outcome) else None) == writers[role]
            and writers[role] in (outcome.detail if isinstance(outcome, port.Outcome) else "")
            for role, outcome in refusals.items()
        ),
        f"got {[str(outcome) for outcome in refusals.values()]!r}",
    )
    check(
        "and a pass over every one of them reaches the host not once",
        never_writing.calls == [],
        f"called {never_writing.calls}",
    )
    # ⚠️ The other half of the same rule, and the half that is **not** a failure:
    # a role no status here maps is a legitimate configuration (§ 4.2), so it is
    # reported rather than refused -- a vocabulary this project does not have is
    # not a vocabulary this tracker cannot hold.
    unmapped = [role for role in config.facts_for("role") if role not in writers]
    check(
        "the example leaves a role unmapped, so the reported arm is reachable",
        bool(unmapped),
        f"maps {sorted(writers)!r} of {config.facts_for('role')!r}",
    )
    if unmapped:
        quiet = host()
        outcome = with_host(
            quiet,
            lambda: port.Port(configuration, adapter=ADAPTER, stated=stated)
            .advance_to(unmapped[0], a_bug),
        )
        check(
            "and an advance to it is reported, not refused and not raised",
            not (outcome.performed if isinstance(outcome, port.Outcome) else True)
            and not (outcome.refused if isinstance(outcome, port.Outcome) else True)
            and unmapped[0] in (outcome.detail if isinstance(outcome, port.Outcome) else "")
            and quiet.calls == [],
            f"got {str(outcome)!r} after {quiet.calls}",
        )

    # --- the two languages this kind's branch slug depends on ----------------
    #
    # ⛔ Asserted of the **example**: where the two languages differ, § 10 drops
    # the title and a branch carries the item's identifier alone, since two
    # sessions translate one title two ways. What this keeps is the condition the
    # rule needs in order to be exercised at all: the day this example's two
    # languages become one, the number-alone arm stops being reachable from any
    # shipped configuration and nothing else would say so.
    item_language = str(configuration.get("language.work_item") or "")
    repo_language = str(configuration.get("language.repo") or "")
    check(
        "the example states an item language and a repository language, and they differ",
        bool(item_language) and bool(repo_language) and item_language != repo_language,
        f"states work_item={item_language!r} repo={repo_language!r}",
    )

    # --- the identifier, and the project guard ------------------------------
    check("a key is the identifier, returned as given", item_number(key(7)) == key(7))
    check(
        "and is read off an item the same way",
        item_number({"key": key(8)}) == key(8),
        f"read {ran(lambda: item_number({'key': key(8)}))!r}",
    )
    reported: str | config.Block | None = refused(lambda: item_number({"id": "10001"}))
    check(
        "an item carrying no key is refused, naming the operation",
        reported == "tracker.operations.item_number",
        f"reported {reported!r}",
    )
    # ⛔ A bare number is this project's key, so a claim handed `7` and one handed
    # the key name one branch.
    check(
        "a bare number answers this project's key, as text and as a number",
        item_number("7") == key(7) and item_number(7) == key(7),
        f"read {ran(lambda: item_number('7'))!r} and {ran(lambda: item_number(7))!r}",
    )
    reported = refused(lambda: item_number("07"))
    check(
        "and a number with a leading zero is refused, naming the operation",
        reported == "tracker.operations.item_number",
        f"reported {reported!r}",
    )
    silent = host()
    with_host(
        silent,
        lambda: (item_number(key(7)), item_number({"key": key(8)}), item_number("7")),
    )
    check("and none of that reaches the host", silent.calls == [], f"called {silent.calls}")

    # ⛔ The guard this tracker needs, and the direction that matters: a key from
    # another project resolves site-wide, so the refusal has to come **before**
    # the call rather than from the host.
    elsewhere_project = host()
    reported = with_host(
        elsewhere_project, lambda: refused(lambda: read_item(foreign(1)))
    )
    check(
        "a key from another project is refused, naming `tracker.project_key`",
        reported == "tracker.project_key" and elsewhere_project.calls == [],
        f"reported {reported!r} after {elsewhere_project.calls}",
    )
    shapeless = host()
    reported = with_host(shapeless, lambda: refused(lambda: read_item("not-a-key")))
    check(
        "a value that is not a key is refused before any call, naming the operation",
        reported == "tracker.operations.read_item" and shapeless.calls == [],
        f"reported {reported!r} after {shapeless.calls}",
    )
    # ⛔ A bare number is this project's item, qualified before the call -- the
    # form a start hands over -- and the path the host is asked for carries the
    # key, never the digits alone.
    numbered = host()
    item = with_host(numbered, lambda: read_item("1"))
    read_at = [str(what["path"]) for what in numbered.sent_for("issue")]
    check(
        "a bare number reads this project's item, the path carrying its key",
        got(item, "key") == key(1) and read_at == [f"/issue/{key(1)}"],
        f"read {got(item, 'key')!r} at {read_at}",
    )
    for label, call, called in (
        ("assign", lambda: assign("1"), "assignee"),
        ("comment", lambda: comment("1", "a note"), "comment"),
        ("set_state", lambda: set_state("1", status=second), "transition"),
    ):
        written = host()
        with_host(written, call)
        paths = [str(what["path"]) for what in written.sent_for(called)]
        check(
            f"`{label}` handed a bare number writes this project's item",
            bool(paths) and all(key(1) in path for path in paths),
            f"wrote at {paths}",
        )
    for shape in ("0", "01", "-1", "1a"):
        misnumbered = host()

        def misread(shape: str = shape) -> str | None:
            return refused(lambda: read_item(shape))

        reported = with_host(misnumbered, misread)
        check(
            f"a number of no item's shape ({shape!r}) is still refused before any call",
            reported == "tracker.operations.read_item" and misnumbered.calls == [],
            f"reported {reported!r} after {misnumbered.calls}",
        )

    # ⛔ And the guard covers the **writes**, which is the whole reason every
    # operation resolves its key through `read_item` first.
    for label, call in (
        ("comment", lambda: comment(foreign(1), "a note")),
        ("read_comments", lambda: under_test.read_comments(foreign(1))),
        ("set_labels", lambda: set_labels(foreign(1), ["alpha"])),
        ("assign", lambda: assign(foreign(1))),
        ("set_state", lambda: set_state(foreign(1), status=second)),
        ("link_dependency", lambda: link_dependency(foreign(1), key(1))),
        ("advance_on_merge", lambda: advance_on_merge(foreign(1))),
    ):
        guarded = host()

        def refusal(call: Callable[[], object] = call) -> str | None:
            return refused(call)

        reported = with_host(guarded, refusal)
        check(
            f"`{label}` refuses another project's key before it writes anything",
            reported == "tracker.project_key" and not guarded.writes(),
            f"reported {reported!r} after {guarded.calls}",
        )

    # --- reading --------------------------------------------------------------
    reading = host()
    item = with_host(reading, lambda: read_item(key(1)))
    check(
        "an item's status is the project's own word, which is § 4.2's vocabulary",
        got(item, "status") == initial,
        f"read {item!r}",
    )
    check(
        "and the tracker's own category behind it is reported apart, never as the status",
        got(item, "state") == "new",
        f"read {got(item, 'state')!r}",
    )
    check(
        "the body comes back as text, the host holding it as a document",
        got(item, "body") == A_BODY,
        f"read {got(item, 'body')!r}",
    )
    check(
        "and one call does it",
        reading.calls.count("issue") == 1,
        f"called {reading.calls}",
    )
    # ⛔ The seam is handed the address and the credential rather than resolving
    # them. Measured on this module's first draft, where both were resolved
    # inside the transport: every guard on either was then a guard a substituted
    # transport walked past, and three refusals this suite asserts happened after
    # the call rather than before it.
    check(
        "the transport is handed the configured site rather than composing one",
        elsewhere_project.addressed == []
        and reading.addressed == [str(configuration.get("tracker.site"))],
        f"addressed {reading.addressed!r}",
    )
    check(
        "and is handed a credential it did not read for itself",
        reading.authorised == [True],
        f"authorised {reading.authorised!r}",
    )
    check(
        "a field nobody asked for is absent from the answer, never carried as None",
        "fields" not in (item if isinstance(item, dict) else {}),
        f"carried {sorted(item) if isinstance(item, dict) else item!r}",
    )
    named = with_host(host(), lambda: read_item(key(1), fields=["Sprint"]))
    check(
        "a named field is answered under the name it was asked with, not the site's id",
        list(_block(got(named, "fields"))) == ["Sprint"]
        and _block(got(named, "fields"))["Sprint"] == [{"name": "a sprint"}],
        f"read {got(named, 'fields')!r}",
    )
    rereading = host()
    reported = with_host(
        rereading, lambda: refused(lambda: read_item(key(1), fields=["No such field"]))
    )
    check(
        "a field name the site does not have re-reads the catalogue once, then refuses",
        reported == "tracker.operations.read_item" and rereading.calls.count("fields") == 2,
        f"reported {reported!r} after {rereading.calls}",
    )
    twinned = host(fields=FIELDS + TWINS)
    reported = with_host(
        twinned, lambda: refused(lambda: read_item(key(1), fields=["Twinned"]))
    )
    check(
        "a field name two fields carry is refused rather than resolved by position",
        reported == "tracker.operations.read_item",
        f"reported {reported!r}",
    )

    # --- the document, both ways ----------------------------------------------
    rendered = as_document(A_BODY)
    shapes = [node.get("type") for node in config.as_blocks(rendered["content"])]
    check(
        "a body is rendered as the document shapes this module carries and no others",
        set(shapes) <= set(RENDERED) and set(shapes) == set(RENDERED),
        f"rendered {shapes!r} against {list(RENDERED)!r}",
    )
    check(
        "and a round trip through the document gives the body back",
        as_text(rendered) == A_BODY,
        f"came back {as_text(rendered)!r}",
    )
    # ⚠️ The honest half, asserted rather than claimed: a shape the renderer does
    # not carry keeps the reader's **words** and loses their shape.
    table = as_document(A_TABLE)
    check(
        "a shape this module does not render carries no node of its own",
        all(node.get("type") == "paragraph" for node in config.as_blocks(table["content"])),
        f"rendered {[node.get('type') for node in config.as_blocks(table['content'])]!r}",
    )
    check(
        "and its text survives, so the loss is visible to whoever reads the item",
        as_text(table) == A_TABLE,
        f"came back {as_text(table)!r}",
    )
    check(
        "the module names what it does not render, so the loss is stated somewhere",
        bool(NOT_RENDERED),
    )

    # --- `set_state`: the transition that leads to the status ----------------
    moved = host()
    answered = with_host(moved, lambda: set_state(key(1), status=second))
    check(
        "an advance reads the item, reads the transitions, then writes one",
        moved.calls.count("transition") == 1
        and moved.calls.index("issue") < moved.calls.index("transitions")
        < moved.calls.index("transition"),
        f"called {moved.calls}",
    )
    check(
        "carrying the transition's own id, read from the host rather than composed",
        str(_block(body_of(moved, "transition").get("transition")).get("id"))
        == str(10 + names.index(second)),
        f"sent {moved.sent_for('transition')!r}",
    )
    check(
        "and the item comes back in the status that was asked for",
        got(answered, "status") == second,
        f"read {got(answered, 'status')!r}",
    )
    already = host()
    with_host(already, lambda: set_state(key(1), status=initial))
    check(
        "an advance to the status the item already holds writes nothing",
        not already.writes(),
        f"called {already.calls}",
    )
    # ⛔ The sharp plant: a transition whose own **name** is the status asked for
    # and which leads somewhere else. Matching the name would take it.
    misleading = host({
        "transitions": {"transitions": [{
            "id": "99",
            "name": second,
            "to": {"name": third, "statusCategory": {"key": "indeterminate"}},
            "hasScreen": False,
            "isAvailable": True,
        }]},
    })
    reported = with_host(misleading, lambda: refused(lambda: set_state(key(1), status=second)))
    check(
        "a transition named after the status but leading elsewhere is not taken",
        reported == "statuses" and not misleading.writes(),
        f"reported {reported!r} after {misleading.calls}",
    )
    unreachable = host({"transitions": {"transitions": []}})
    reported = with_host(
        unreachable, lambda: refused(lambda: set_state(key(1), status=second))
    )
    check(
        "a status no transition reaches is refused naming `statuses`, never moved near",
        reported == "statuses" and not unreachable.writes(),
        f"reported {reported!r} after {unreachable.calls}",
    )
    # § 4.2's workflow per type: a word the item's type's workflow does not hold is refused
    # before any transition is read, naming the type.
    other_workflow = host({"statuses": [{
        "name": _a_type(configuration), "statuses": [{"name": initial}],
    }]})
    said = str(with_host(
        other_workflow, lambda: refused_with(lambda: set_state(key(1), status=second))
    ))
    check(
        "a word the item's type's workflow does not hold is refused naming `statuses`",
        said.startswith("statuses") and _a_type(configuration) in said
        and "transitions" not in other_workflow.calls and not other_workflow.writes(),
        f"said {said!r} after {other_workflow.calls}",
    )
    twice_over = host({
        "transitions": {"transitions": [
            {
                "id": str(identifier),
                "name": f"a verb {identifier}",
                "to": {"name": second, "statusCategory": {"key": "indeterminate"}},
                "hasScreen": False,
                "isAvailable": True,
            }
            for identifier in (41, 42)
        ]},
    })
    reported = with_host(
        twice_over, lambda: refused(lambda: set_state(key(1), status=second))
    )
    check(
        "two transitions to one status are refused rather than resolved by order",
        reported == "statuses" and not twice_over.writes(),
        f"reported {reported!r} after {twice_over.calls}",
    )

    # --- the fields a move carries (§ 3's `transitions.fields`) ---------------
    check(
        "a project stating no move fields asks for no field offers and sends the "
        "transition alone",
        "expand" not in params_of(moved, "transitions")
        and set(body_of(moved, "transition")) == {"transition"},
        f"asked {params_of(moved, 'transitions')!r}, sent {body_of(moved, 'transition')!r}",
    )
    finished = _role_status(configuration, "terminal") or ""

    def stating(entries: list[config.Value]) -> object:
        stated = _example_configuration()
        config.as_block(_at(stated.data, "tracker", "transitions"))["fields"] = entries
        bind(stated)
        return stated

    stating([
        {"status": finished, "field": "Resolution", "value": RESOLUTIONS[0].lower()},
        {"status": finished, "field": "Story points", "value": 3},
    ])
    carried = host()
    answered = with_host(carried, lambda: set_state(key(1), status=finished))
    check(
        "a move to a status that states fields asks the host what the move offers",
        params_of(carried, "transitions").get("expand") == "transitions.fields",
        f"asked {params_of(carried, 'transitions')!r}",
    )
    check(
        "and sends exactly the stated fields, shaped by type, beside the transition",
        body_of(carried, "transition").get("fields")
        == {"resolution": {"name": RESOLUTIONS[0].lower()}, "customfield_10030": 3}
        and carried.writes() == ["transition"],
        f"sent {carried.sent_for('transition')!r} after {carried.calls}",
    )
    check(
        "and the item is read back with the status and every stated field",
        got(answered, "status") == finished
        and _block(got(answered, "fields")).get("Story points") == 3
        and _block(_block(got(answered, "fields")).get("Resolution")).get("name")
        == RESOLUTIONS[0].lower(),
        f"read {answered!r}",
    )
    stating([
        {"status": finished, "field": "Parts", "value": ["One", "Two"]},
        {"status": finished, "field": "Time tracking", "value": "2h"},
        {"status": finished, "field": "Description", "value": "a closing note"},
    ])
    shaped = host()
    answered = with_host(shaped, lambda: set_state(key(1), status=finished))
    check(
        "a list, a composite and a document a move carries each read back as landed",
        got(answered, "status") == finished
        and _block(got(answered, "fields")).get("Time tracking") == {"originalEstimate": "2h"},
        f"read {answered!r}",
    )
    alterations: tuple[tuple[str, Callable[[config.Block], config.Block]], ...] = (
        ("Parts", lambda sent: {**sent, "components": [{"name": "One"}]}),
        ("Time tracking", lambda sent: {**sent, "timetracking": {"originalEstimate": "1h"}}),
        ("Description", lambda sent: {**sent, "description": as_document("another note")}),
    )
    for field, kept in alterations:
        def altering(
            path: str,
            _params: config.Block,
            body: config.Block | None,
            kept: Callable[[config.Block], config.Block] = kept,
        ) -> tuple[int, str] | None:
            sent = body or {}
            return short_host._do_transition(
                path, {}, {**sent, "fields": kept(config.as_block(sent.get("fields") or {}))}
            )

        short_host = host()
        short_host.answers["transition"] = altering
        reported = with_host(
            short_host, lambda: unavailable(lambda: set_state(key(1), status=finished))
        )
        check(
            f"and `{field}` read back as something else is reported, not taken as landed",
            reported is not None and f"`{field}`" in reported,
            f"got {reported!r}",
        )
    elsewhere = host()
    with_host(elsewhere, lambda: set_state(key(1), status=second))
    check(
        "a move to a status the list states nothing for carries nothing",
        "expand" not in params_of(elsewhere, "transitions")
        and set(body_of(elsewhere, "transition")) == {"transition"},
        f"sent {elsewhere.sent_for('transition')!r}",
    )
    stating([{"status": second, "field": "Story points", "value": 3}])
    unoffered = host()
    reported = with_host(unoffered, lambda: refused(lambda: set_state(key(1), status=second)))
    check(
        "a field the transition does not offer is refused before the move",
        reported == "tracker.transitions.fields" and not unoffered.writes(),
        f"reported {reported!r} after {unoffered.calls}",
    )
    stating([{"status": finished, "field": "Resolution", "value": "a resolution nobody has"}])
    disallowed = host()
    reported = with_host(
        disallowed, lambda: refused(lambda: set_state(key(1), status=finished))
    )
    check(
        "a value outside the ones the transition takes is refused before the move",
        reported == "tracker.transitions.fields" and not disallowed.writes(),
        f"reported {reported!r} after {disallowed.calls}",
    )
    stating([{"status": finished, "field": "Flags", "value": "a flag"}])
    unshaped = host()
    reported = with_host(unshaped, lambda: refused(lambda: set_state(key(1), status=finished)))
    check(
        "a field whose type has no shape here is refused before the move",
        reported == "tracker.transitions.fields.Flags" and not unshaped.writes(),
        f"reported {reported!r} after {unshaped.calls}",
    )
    stating([{"status": finished, "field": "Resolution", "value": RESOLUTIONS[0]}])

    def dropping(
        path: str, _params: config.Block, body: config.Block | None
    ) -> tuple[int, str] | None:
        """A host that takes the move and keeps none of its fields."""
        return carried_host._do_transition(path, {}, {"transition": (body or {})["transition"]})

    carried_host = host()
    carried_host.answers["transition"] = dropping
    reported = with_host(
        carried_host, lambda: unavailable(lambda: set_state(key(1), status=finished))
    )
    check(
        "a stated field that did not land is reported, and the move is not retried",
        reported is not None and "`Resolution`" in reported
        and carried_host.calls.count("transition") == 1,
        f"got {reported!r} after {carried_host.calls}",
    )
    bind(configuration)

    # --- `create_item` --------------------------------------------------------
    typeless = host()
    reported = with_host(typeless, lambda: refused(lambda: create_item("a title", "a body")))
    check(
        "a filing with no type is refused naming `work_item.type`, before any call",
        reported == "work_item.type" and typeless.calls == [],
        f"reported {reported!r} after {typeless.calls}",
    )
    filed = host()
    created = with_host(
        filed,
        lambda: create_item("a title", A_BODY, ["alpha", "beta"], type=_a_type(configuration)),
    )
    sent_fields = _block(body_of(filed, "create").get("fields"))
    check(
        "a filing names the project, the type and the labels in one call",
        _block(sent_fields.get("project")).get("key") == project
        and _block(sent_fields.get("issuetype")).get("name") == _a_type(configuration)
        and sent_fields.get("labels") == ["alpha", "beta"]
        and filed.calls.count("create") == 1,
        f"sent {sent_fields!r}",
    )
    check(
        "with the body sent as a document rather than as a string",
        isinstance(sent_fields.get("description"), dict)
        and _block(sent_fields["description"]).get("type") == "doc",
        f"sent {sent_fields.get('description')!r}",
    )
    check(
        "and the item is read back, so what a role carries on is a read item",
        got(created, "key") and got(created, "title") == "a title",
        f"read {created!r}",
    )
    short = host({"create": {"id": "10404", "key": key(1)}})
    reported = with_host(
        short,
        lambda: unavailable(
            lambda: create_item("a title", "a body", ["gamma"], type=_a_type(configuration))
        ),
    )
    check(
        "a create that came back short of its labels is reported, naming them",
        reported is not None and "gamma" in reported and "did not land" in reported,
        f"got {reported!r}",
    )
    check(
        "and is never retried, because a second create would file the work twice",
        short.calls.count("create") == 1,
        f"called {short.calls}",
    )
    spaced = host()
    reported = with_host(
        spaced,
        lambda: refused(
            lambda: create_item("a title", "a body", ["two words"], type=_a_type(configuration))
        ),
    )
    check(
        "a label carrying whitespace is refused before any call, this host taking one word",
        reported == "tracker.operations.set_labels" and spaced.calls == [],
        f"reported {reported!r} after {spaced.calls}",
    )

    # --- `set_labels`: set, not add ------------------------------------------
    relabelled = host()
    answered = with_host(relabelled, lambda: set_labels(key(1), ["beta"]))
    check(
        "a set of labels is written whole, so what the item carried is not kept",
        _block(body_of(relabelled, "update").get("fields")).get("labels") == ["beta"]
        and got(answered, "labels") == ["beta"],
        f"sent {relabelled.sent_for('update')!r} and read {got(answered, 'labels')!r}",
    )
    same = host()
    with_host(same, lambda: set_labels(key(1), ["alpha"]))
    check(
        "the set the item already carries writes nothing",
        not same.writes(),
        f"called {same.calls}",
    )
    cleared = host()
    answered = with_host(cleared, lambda: set_labels(key(1), []))
    check(
        "the empty set is one ordinary write here, where the card tracker has no form for it",
        _block(body_of(cleared, "update").get("fields")).get("labels") == []
        and cleared.calls.count("update") == 1
        and got(answered, "labels") == [],
        f"sent {cleared.sent_for('update')!r}",
    )

    # --- `set_field`: the field's own type decides the value -----------------
    dated = host()
    with_host(dated, lambda: set_field(key(1), "Due date", "2026-10-22"))
    check(
        "a date field is written by the site's own id, in § 4.5's own form",
        _block(body_of(dated, "update").get("fields")).get("duedate") == "2026-10-22",
        f"sent {dated.sent_for('update')!r}",
    )
    loose = host()
    reported = with_host(loose, lambda: refused(lambda: set_field(key(1), "Due date", "soon")))
    check(
        "a date that is not that form is refused naming the field, before any write",
        reported == "tracker.fields.Due date" and not loose.writes(),
        f"reported {reported!r} after {loose.calls}",
    )
    estimated = host()
    with_host(estimated, lambda: set_field(key(1), "Time tracking", "4h"))
    check(
        "§ 4.3's estimate is written as a member of the composite field, not as a scalar",
        _block(body_of(estimated, "update").get("fields")).get("timetracking")
        == {"originalEstimate": "4h"},
        f"sent {estimated.sent_for('update')!r}",
    )
    bare = host()
    reported = with_host(bare, lambda: refused(lambda: set_field(key(1), "Time tracking", 4)))
    check(
        "a bare number for a duration is refused, the unit being the project's and not the site's",
        reported == "tracker.fields.Time tracking" and not bare.writes(),
        f"reported {reported!r}",
    )
    ranked = host()
    with_host(ranked, lambda: set_field(key(1), "Priority", "High"))
    check(
        "§ 4.6's priority is written as the named value this host takes",
        _block(body_of(ranked, "update").get("fields")).get("priority") == {"name": "High"},
        f"sent {ranked.sent_for('update')!r}",
    )
    pointed = host()
    with_host(pointed, lambda: set_field(key(1), "Story points", 3))
    check(
        "a number field takes the number itself",
        _block(body_of(pointed, "update").get("fields")).get("customfield_10030") == 3,
        f"sent {pointed.sent_for('update')!r}",
    )
    worded = host()
    reported = with_host(worded, lambda: refused(lambda: set_field(key(1), "Story points", "3")))
    check(
        "while a string handed to one is refused rather than sent for the host to reject",
        reported == "tracker.fields.Story points" and not worded.writes(),
        f"reported {reported!r}",
    )
    unshaped = host()
    reported = with_host(unshaped, lambda: refused(lambda: set_field(key(1), "Flags", "a flag")))
    check(
        "a field type this module has no shape for is refused, naming the field",
        reported == "tracker.fields.Flags" and not unshaped.writes(),
        f"reported {reported!r}",
    )
    check(
        "and a list whose elements have no shape is refused by the element's own type",
        "`json`" in with_host(
            host(),
            lambda: str(ran(lambda: set_field(key(1), "Flags", ["a"])).get("<raised>")),
        ),
    )
    # --- a field holding several values --------------------------------------
    several: tuple[tuple[str, str, config.Value, config.Value], ...] = (
        ("Parts", "components", ["One", "Two"], [{"name": "One"}, {"name": "Two"}]),
        ("Ships in", "fixVersions", ["1.0"], [{"name": "1.0"}]),
        # ⛔ The id names the same field: § 3's one name, stated either way.
        ("fixVersions", "fixVersions", ["1.0"], [{"name": "1.0"}]),
        ("Areas", "customfield_10050", ["A", "B"], [{"value": "A"}, {"value": "B"}]),
        ("Readers", "customfield_10051", [ME, SOMEBODY],
         [{"id": ME}, {"id": SOMEBODY}]),
        ("Words", "customfield_10052", ["x", "y z"], ["x", "y z"]),
        ("Words", "customfield_10052", "a, b", ["a, b"]),
        ("Parts", "components", '["One", "Two"]', [{"name": "One"}, {"name": "Two"}]),
        ("Parts", "components", [], []),
    )
    for name, identifier, given, wire in several:
        listed = host()
        config.as_block(listed.issues[key(1)]["fields"])[identifier] = [{"name": "held before"}]
        answered = with_host(listed, lambda: set_field(key(1), name, given))
        read_back = [
            {"accountId": one["id"]} if isinstance(one, dict) and "id" in one else one
            for one in config.as_list(wire)
        ]
        check(
            f"`{name}` handed {given!r} is written as the whole list its elements take",
            _block(body_of(listed, "update").get("fields")).get(identifier) == wire
            and _block(got(answered, "fields")).get(name) == read_back,
            f"sent {listed.sent_for('update')!r} and read {answered!r}",
        )
    recased = host({"update": lambda *_: None})
    config.as_block(recased.issues[key(1)]["fields"])["components"] = [{"id": "7", "name": "ONE"}]
    check(
        "a member the host answers in its own spelling has landed",
        "<raised>" not in with_host(
            recased, lambda: ran(lambda: set_field(key(1), "Parts", ["One"]))
        ),
    )
    reported = with_host(
        recased, lambda: unavailable(lambda: set_field(key(1), "Parts", ["One", "Two"]))
    )
    check(
        "a member that did not read back is reported by name",
        reported is not None and "`Two` in `Parts`" in reported and "`One`" not in reported,
        f"got {reported!r}",
    )
    malformed: tuple[tuple[str, str, config.Value], ...] = (
        ("a member that is not text", "Parts", ["One", 2]),
        ("an empty member", "Parts", ["One", " "]),
        ("text that opens a list and is not one", "Parts", "[One"),
        ("a list handed to a field holding one value", "Priority", ["High"]),
    )
    for label, name, given in malformed:
        wrong = host()
        reported = with_host(
            wrong, lambda: refused(lambda: set_field(key(1), name, given))
        )
        check(
            f"{label} is refused before any write",
            reported == f"tracker.fields.{name}" and not wrong.writes(),
            f"reported {reported!r} after {wrong.calls}",
        )

    # --- the fields a filing sends with the create ----------------------------
    a_type = _a_type(configuration)
    requiring = _example_configuration()
    config.as_block(requiring.data["tracker"])["create_fields"] = [
        {"field": "Parts"}, {"field": "Areas", "value": ["A"]},
    ]
    bind(requiring)
    unsupplied = host()
    reported = with_host(
        unsupplied, lambda: refused(lambda: create_item("t", "b", type=a_type))
    )
    check(
        "a required field nobody supplied is refused before the create",
        reported == "tracker.create_fields" and unsupplied.calls == [],
        f"reported {reported!r} after {unsupplied.calls}",
    )
    filings: tuple[tuple[str, config.Block | str, str], ...] = (
        ("the configured value is sent beside the filing's", {"Parts": ["One"]}, "A"),
        ("the filing's value wins over the configured one",
         {"Parts": ["One"], "Areas": ["B"]}, "B"),
        ("a filing states its fields as text, as the command line passes them",
         '{"Parts": ["One"]}', "A"),
    )
    for label, stated_filing, areas in filings:
        supplied = host()
        answered = with_host(
            supplied, lambda: ran(lambda: create_item("t", "b", "[]", a_type, stated_filing))
        )
        sent = _block(body_of(supplied, "create").get("fields"))
        check(
            label,
            sent.get("components") == [{"name": "One"}]
            and sent.get("customfield_10050") == [{"value": areas}]
            and _block(got(answered, "fields")).get("Parts") == [{"name": "One"}]
            and supplied.writes() == ["create"],
            f"sent {sent!r} and read {answered!r}",
        )
    overwriting = host()
    reported = with_host(overwriting, lambda: refused(lambda: create_item(
        "t", "b", type=a_type, fields={"Parts": ["One"], "Summary": "another"}
    )))
    check(
        "a field the filing already states is refused rather than written over",
        reported == "tracker.fields.Summary" and not overwriting.writes(),
        f"reported {reported!r} after {overwriting.calls}",
    )
    dropped = host({"create": {"id": "10404", "key": key(1)}})
    reported = with_host(dropped, lambda: unavailable(lambda: create_item(
        "t", "b", type=a_type, fields={"Parts": ["One"]}
    )))
    check(
        "a create that came back without a field's member is reported and not retried",
        reported is not None and "`One` in `Parts`" in reported
        and dropped.calls.count("create") == 1,
        f"got {reported!r} after {dropped.calls}",
    )
    bind(configuration)
    plain = host()
    with_host(plain, lambda: create_item("t", "b", type=a_type))
    check(
        "a project stating none sends what a filing states and reads no catalogue",
        set(_block(body_of(plain, "create").get("fields")))
        == {"project", "issuetype", "summary", "description"}
        and "fields" not in plain.calls,
        f"sent {plain.sent_for('create')!r} after {plain.calls}",
    )

    # --- `write_body`: the description, where it is still the one read ------
    def describing(document: config.Value) -> _Host:
        """A host whose item 1 stores `document` as its description."""
        on = host()
        config.as_block(on.issues[key(1)]["fields"])["description"] = document
        return on

    def replacing(on: _Host, before: str, item: str = "", new: str = "a new body") -> str:
        """What the write came to: the body answered, or the class of what it raised."""
        answer = with_host(on, lambda: write_body(item or key(1), new, before))
        said = got(answer, "<raised>")
        return str(got(answer, "body")) if said is None else str(said).split(":", 1)[0]

    bodied = host()
    came = replacing(bodied, A_BODY.replace("\n", "\r\n"))
    check(
        "`write_body` replaces the description that was read, as a document, and reads it back",
        came == "a new body"
        and _block(body_of(bodied, "update").get("fields")).get("description")
        == as_document("a new body"),
        f"{came!r} after {bodied.sent_for('update')!r}",
    )
    empty = describing(None)
    check("an item with no description is written over an empty one",
          replacing(empty, "") == "a new body", f"called {empty.calls}")
    elsewhere = describing(as_document("what somebody wrote since"))
    check("⛔ a description edited since it was read is refused, with no write call",
          replacing(elsewhere, A_BODY) == "ChangedSince" and not elsewhere.writes(),
          f"called {elsewhere.calls}")
    equal = describing(as_document("a new body"))
    check("a description already equal to the new one is written nowhere",
          replacing(equal, A_BODY) == "a new body" and not equal.writes(),
          f"called {equal.calls}")
    unshown = host({"update": None})
    check("a write the host does not show on the read-back is a failed call",
          replacing(unshown, A_BODY) == "HostUnavailable" and unshown.writes() == ["update"],
          f"called {unshown.calls}")
    abroad = host()
    check("⛔ a key of another project is refused before any call",
          replacing(abroad, A_BODY, foreign(1)) == "ConfigError" and not abroad.calls,
          f"called {abroad.calls}")
    # ⛔ The formatting a text form loses: writing the text back would take it off words
    # the caller never changed, so the operation is absent for that item.
    bold: config.Block = {"type": "text", "text": "bold", "marks": [{"type": "strong"}]}
    cell: config.Block = {"type": "tableCell", "content": [
        {"type": "paragraph", "content": [{"type": "text", "text": "a cell"}]}]}
    deep: config.Block = {"type": "listItem", "content": [
        {"type": "paragraph", "content": [{"type": "text", "text": "outer"}]},
        *config.as_list(as_document("- inner")["content"])]}
    lost_as_text: list[tuple[str, config.Block]] = [
        ("a mark inside a sentence", {"type": "paragraph", "content": [bold]}),
        ("a table", {"type": "table", "content": [{"type": "tableRow", "content": [cell]}]}),
        ("a nested list", {"type": "bulletList", "content": [deep]}),
    ]
    for label, block in lost_as_text:
        stored: config.Block = {"type": "doc", "version": 1, "content": [block]}
        rich = describing(stored)
        check(f"⛔ a description holding {label} is absent for the write, never flattened",
              replacing(rich, as_text(stored)) == "AbsentForShape" and not rich.writes(),
              f"called {rich.calls}")
    # ⛔ Each field another operation owns, refused by the **id** it resolves to
    # rather than by the name the caller used.
    owners = {
        "Labels": "labels", "Status": "status", "Assignee": "assignee",
        "Description": "description",
    }
    for name, identifier in owners.items():
        owned = host()
        reported = with_host(
            owned, lambda: refused(lambda: set_field(key(1), name, "x"))
        )
        check(
            f"`{name}` is refused for a write, naming the operation that owns `{identifier}`",
            reported == f"tracker.fields.{name}" and not owned.writes(),
            f"reported {reported!r}",
        )
    check(
        "and every id this module says is owned elsewhere names an operation",
        all(bool(owner) for owner in OWNED_ELSEWHERE.values()),
        f"owns {OWNED_ELSEWHERE!r}",
    )

    # --- `read_comments` ------------------------------------------------------
    def _said(number: int, **other: config.Value) -> config.Block:
        return {
            "id": str(number), "author": {"displayName": "A Writer", "accountId": "a"},
            "body": as_document(f"note {number}"),
            "created": "2026-10-01T00:00:00.000+0000",
            "updated": "2026-10-01T00:00:00.000+0000", **other,
        }

    def _in_pages(
        of: Sequence[config.Value], total: Callable[[int], int] | None = None
    ) -> Route:
        def answer(
            _path: str, params: config.Block, _body: config.Block | None
        ) -> config.Block:
            start = _as_int(params["startAt"])
            page: list[config.Value] = list(of[start:start + 2])
            return {
                "total": (len(of) if total is None else total(start)),
                "comments": page,
            }
        return answer

    three = [
        _said(1),
        _said(2, updated="2026-10-02T00:00:00.000+0000", author=None),
        _said(3, body={"type": "doc", "content": [{"type": "paragraph", "content": [
            {"type": "mention", "attrs": {"id": "a", "text": "@A Writer"}},
            {"type": "text", "text": " see "},
            {"type": "inlineCard", "attrs": {"url": "https://example.invalid/d"}},
        ]}]}),
    ]
    conversing = host({"conversation": _in_pages(three)})
    answered = with_host(conversing, lambda: under_test.read_comments(f" {key(1)} "))
    check(
        "every page of the comments is read, with writer, time and words",
        got(answered, "key") == key(1) and [
            (c["id"], c["author"], c["created"], c["edited"], c["body"])
            for c in config.as_blocks(got(answered, "comments"))
        ] == [
            ("1", "A Writer", "2026-10-01T00:00:00.000+0000", None, "note 1"),
            ("2", None, "2026-10-01T00:00:00.000+0000", "2026-10-02T00:00:00.000+0000", "note 2"),
            ("3", "A Writer", "2026-10-01T00:00:00.000+0000", None,
             "@A Writer see https://example.invalid/d"),
        ],
        f"answered {answered!r}",
    )
    plantings: tuple[tuple[str, Route], ...] = (
        ("an answer with no list", lambda *_: {"total": 0}),
        ("an answer with no total", lambda *_: {"comments": []}),
        ("an entry that is not a comment", lambda *_: {"total": 1, "comments": ["x"]}),
        ("a page that ends early", _in_pages(three, lambda start: 5)),
        ("a total that moves", _in_pages(three, lambda start: 3 if start else 4)),
        ("an entry read twice", _in_pages([_said(1), _said(2), _said(2)])),
        ("a comment with no text", _in_pages([_said(1, body=None)])),
        ("a comment whose text is no document", _in_pages([_said(1, body={"a": 1})])),
        ("a comment with no time", _in_pages([_said(1, created=None)])),
    )
    for label, planted in plantings:
        reported = with_host(
            host({"conversation": planted}),
            lambda: unavailable(lambda: under_test.read_comments(key(1))),
        )
        check(f"{label} is a failed read and never a shorter list",
              isinstance(reported, str) and not reported.startswith("<"),
              f"got {reported!r}")

    # --- `comment`, `assign` --------------------------------------------------
    noted = host()
    answered = with_host(noted, lambda: comment(key(1), STAYS_GREEN))
    check(
        "a comment is posted as a document on the item this tracker holds it on",
        noted.calls.count("comment") == 1
        and as_text(body_of(noted, "comment").get("body")) == STAYS_GREEN,
        f"sent {noted.sent_for('comment')!r}",
    )
    check(
        "and the answer names the item rather than the call",
        got(answered, "commented") is True and got(answered, "key") == key(1),
        f"got {answered!r}",
    )
    taken = host()
    with_host(taken, lambda: assign(key(1)))
    check(
        "`@me` is resolved through the site's own answer and written as an account id",
        "me" in taken.calls and body_of(taken, "assignee").get("accountId") == ME,
        f"called {taken.calls} sending {taken.sent_for('assignee')!r}",
    )
    held = host()
    with_host(held, lambda: assign(key(3)))
    check(
        "and an item the account already holds is not assigned again",
        "assignee" not in held.calls,
        f"called {held.calls}",
    )

    # --- the dependency, asserted as a round trip ----------------------------
    #
    # ⛔ The direction is **not** read off the call. The host stores a link by its
    # own rule -- the entry an issue carries names the other side -- so an
    # implementation that swapped inward and outward would write a link that
    # reads back the wrong way round, and these three cases are what catches it.
    linked = host()

    def _link_and_read() -> tuple[config.Block, config.Block]:
        link_dependency(key(1), key(2))
        return read_item(key(1)), read_item(key(2))

    pair = with_host(linked, _link_and_read)
    blocked, blocker = pair if isinstance(pair, tuple) else _two_empty()
    check(
        "the call puts the item that BLOCKS in the inward position",
        _block(body_of(linked, "link").get("inwardIssue")).get("key") == key(2)
        and _block(body_of(linked, "link").get("outwardIssue")).get("key") == key(1),
        f"sent {linked.sent_for('link')!r}",
    )
    check(
        "which is the opposite of the link type's own inward wording",
        under_test.INWARD_READS != under_test.OUTWARD_READS
        and body_of(linked, "link").get("type") == {"name": BLOCKS},
        f"the type reads inward {under_test.INWARD_READS!r}",
    )
    check(
        "and the blocked item reads the blocker back under `blocked_by`",
        keys_of(blocked, "blocked_by") == [key(2)] and keys_of(blocked, "blocks") == [],
        f"read blocked_by {keys_of(blocked, 'blocked_by')!r} blocks {keys_of(blocked, 'blocks')!r}",
    )
    check(
        "while the blocker reads the other item under `blocks`",
        keys_of(blocker, "blocks") == [key(1)] and keys_of(blocker, "blocked_by") == [],
        f"read blocks {keys_of(blocker, 'blocks')!r}",
    )
    other_link = host(issues=None)
    config.as_block(other_link.issues[key(1)]["fields"])["issuelinks"] = [{
        "id": "link-9",
        "type": {"name": "Relates", "inward": "relates to", "outward": "relates to"},
        "outwardIssue": {
            "key": key(2),
            "fields": {"status": {"name": initial, "statusCategory": {"key": "new"}}},
        },
    }]
    item = with_host(other_link, lambda: read_item(key(1)))
    check(
        "a link of another type is neither a blocker nor a thing blocked",
        keys_of(item, "blocked_by") == []
        and keys_of(item, "blocks") == []
        and keys_of(item, "links") == [key(2)],
        f"read {got(item, 'links')!r}",
    )

    # --- the read half, which is what a readiness gate has as a source --------
    #
    # ⛔ Asserted on the **same round trip** rather than on a fixture of its own:
    # the predicate § 5 states reads this operation, and what would make it wrong
    # is the write and the read disagreeing about the direction -- which a
    # hand-built blocker list cannot show, because it is the same hand that would
    # have built it the wrong way round.
    both_ways = host()

    def _link_and_read_blockers() -> tuple[config.Block, config.Block]:
        link_dependency(key(1), key(2))
        return read_blockers(key(1)), read_blockers(key(2))

    pair = with_host(both_ways, _link_and_read_blockers)
    of_blocked, of_blocker = pair if isinstance(pair, tuple) else _two_empty()
    check(
        "`read_blockers` answers the blocked item with the blocker and nothing else",
        keys_of(of_blocked, "blockers") == [key(2)],
        f"read {got(of_blocked, 'blockers')!r}",
    )
    check(
        "and answers the blocker itself with nothing, the relation having one direction",
        keys_of(of_blocker, "blockers") == [],
        f"read {got(of_blocker, 'blockers')!r}",
    )
    # ⛔ Both halves of the state, because a gate on this tracker can only use the
    # one every project here shares. The word is the project's own vocabulary and
    # a second project renames it; the category is the tracker's and does not
    # move. A suite asserting only the word would pass an implementation that
    # dropped the half the predicate needs.
    #
    # ⚠️ Both are read off the **blocker as the item read answers for it** rather
    # than written here, which is this suite's rule for a status word everywhere
    # else: a literal would be a second statement of the fixture's own vocabulary
    # and would rot the day that fixture is reworded.
    standing = host()
    blocker_itself = with_host(standing, lambda: read_item(key(2)))
    entry = _block((config.as_list(got(of_blocked, "blockers")) or [{}])[0])
    check(
        "each blocker carries the project's own status word and the tracker's category",
        entry.get("status") == got(blocker_itself, "status")
        and entry.get("state") == got(blocker_itself, "state")
        and entry.get("status") != entry.get("state"),
        f"carried status={entry.get('status')!r} state={entry.get('state')!r} against "
        f"{got(blocker_itself, 'status')!r}/{got(blocker_itself, 'state')!r}",
    )
    check(
        "and no verdict about whether the blocked item may start, which is § 5's",
        not {"blocked", "ready", "satisfied", "open_blockers"} & set(of_blocked),
        f"answered keys {sorted(of_blocked)!r}",
    )
    # ⛔ And a name and an address per blocker, so a role reporting one does not
    # need a call of its own per entry -- read off the item's own answer for the
    # blocker rather than written here, for the reason the status pair above is.
    check(
        "and the blocker's own title and address, as the item read answers them",
        entry.get("title") == got(blocker_itself, "title")
        and entry.get("url") == got(blocker_itself, "url"),
        f"carried {entry.get('title')!r} at {entry.get('url')!r} against "
        f"{got(blocker_itself, 'title')!r} at {got(blocker_itself, 'url')!r}",
    )
    # ⛔ The key in the answer is the item's own and never the argument's spelling,
    # which is the rule the code-host kinds carry for their numbers. ⚠️ Asked with a
    # padded key, that being the one legitimate shape where the argument and the
    # item's key differ: the guard matches on a stripped value, so this reaches the
    # host -- and it also holds the path, which carried the padding raw while the
    # guard had read the key without it.
    padded = host()
    answered_padded = with_host(padded, lambda: read_blockers(f"  {key(1)}  "))
    check(
        "the item's own key is the tracker's and not the spelling it was asked with",
        (answered_padded or {}).get("key") == key(1),
        f"answered {(answered_padded or {}).get('key')!r} for a padded {key(1)!r}",
    )
    # ⛔ And **every** path, not the read's alone. The guard matches on a stripped
    # value, so a padded key reaches a path -- and on a live site a path carrying
    # a space raises inside the client, below every exception the port states an
    # outcome for. ⚠️ Asserted on a write, which is the half that stayed raw while
    # the read was being fixed: the read then agreed with the guard and the write
    # did not, which is worse than both of them failing together.
    # ⛔ One per operation that puts a key in a call of its own, because each
    # builds its own and the rule is per call. ⛔ **Each row names the route the
    # operation's own call goes out on**, never a path substring: the read shares
    # a path prefix with the writes, so a row keyed on a substring was satisfied
    # by the read. ⚠️ **And a route an operation reaches twice needs more than a
    # count of calls on it**: this one's own call is a second read of the item,
    # so *two reads happened* is satisfied by any second read -- a regression
    # that read the item twice and never asked for the changelog included. ⛔ So
    # the row names a parameter its own call carries and no other call on that
    # route does, which identifies the call rather than counting it.
    addressing: tuple[tuple[str, Callable[[], object], str, tuple[str, str] | None], ...] = (
        ("comment", lambda: comment(f"  {key(1)}  ", "a note"), "comment", None),
        ("transitions", lambda: under_test.transitions(f"  {key(1)}  "), "transitions", None),
        ("set_state", lambda: under_test.set_state(f"  {key(1)}  ", status="<in flight>"),
         "transition", None),
        ("set_field", lambda: set_field(f"  {key(1)}  ", "Priority", "High"), "update", None),
        ("set_labels", lambda: under_test.set_labels(f"  {key(1)}  ", ["one"]), "update", None),
        ("assign", lambda: under_test.assign(f"  {key(1)}  "), "assignee", None),
        ("advance_on_merge", lambda: under_test.advance_on_merge(f"  {key(1)}  "),
         "issue", ("expand", "changelog")),
        ("link_dependency", lambda: link_dependency(f"  {key(1)}  ", key(2)), "link", None),
    )
    for operation, addressed_call, route_name, identifying in addressing:
        addressed = host()
        with_host(addressed, addressed_call)
        own = addressed.sent_for(route_name)
        if identifying is not None:
            parameter, value = identifying
            own = [what for what in own if _block(what["params"]).get(parameter) == value]
        every = [str(what["path"]) for _, what in addressed.sent] + [
            str(what["body"]) for _, what in addressed.sent]
        check(
            f"`{operation}` carries the key the guard read, in its `{route_name}`"
            " call and in every other it made",
            len(own) == 1 and not any("  " in where for where in every),
            f"sent {[(name, what['path'], what['params'], what['body']) for name, what in addressed.sent]!r}",
        )
    # ⛔ And every answer keyed on an item names the item's own key, not the
    # spelling it was asked with. ⚠️ One per operation and per **field**, the
    # field being why: the one operation that answers with two keys carries
    # neither of them under `key`, so a loop reading that name alone would have
    # reported it covered.
    keyed: tuple[tuple[str, Callable[[], config.Block], str], ...] = (
        ("read_blockers", lambda: read_blockers(f"  {key(1)}  "), "key"),
        ("comment", lambda: comment(f"  {key(1)}  ", "a note"), "key"),
        ("advance_on_merge", lambda: under_test.advance_on_merge(f"  {key(1)}  "), "key"),
        ("link_dependency", lambda: link_dependency(f"  {key(1)}  ", key(2)), "blocked"),
        ("link_dependency", lambda: link_dependency(key(2), f"  {key(1)}  "), "blocked_by"),
    )
    for operation, keyed_call, field in keyed:
        answered_key = (with_host(host(), keyed_call) or {}).get(field)
        check(
            f"`{operation}` answers with the item's own key, under `{field}`",
            answered_key == key(1),
            f"answered {answered_key!r}",
        )
    # ⛔ An address is composed only where there is a key to compose it from, by
    # the rule the shared code-host grammar states: a guess at a segment is a link
    # a role prints and a person clicks, while `None` says the answer did not
    # state one.
    keyless = host()
    config.as_block(keyless.issues[key(1)]["fields"])["issuelinks"] = [{
        "id": "link-1",
        "type": {
            "name": under_test.BLOCKS,
            "inward": under_test.INWARD_READS,
            "outward": under_test.OUTWARD_READS,
        },
        "inwardIssue": {"fields": {"status": config.as_block(keyless.issues[key(2)]["fields"])["status"]}},
    }]
    without = with_host(keyless, lambda: read_blockers(key(1)))
    check(
        "a blocker the answer named no key for carries no address rather than a composed one",
        [entry.get("url") for entry in config.as_blocks(config.as_list(got(without, "blockers")) or [{}])] == [None],
        f"answered {got(without, 'blockers')!r}",
    )
    # ⛔ The call count, not just the answer: this operation is stated to make no
    # request of its own, and an implementation that asked a second time could
    # answer correctly while being able to disagree with the item it was read
    # from. Measured against the reads the item itself costs.
    just_item = host()
    with_host(just_item, lambda: read_item(key(1)))
    just_blockers = host()
    with_host(just_blockers, lambda: read_blockers(key(1)))
    check(
        "`read_blockers` costs exactly what reading the item costs, making no call of its own",
        just_blockers.calls == just_item.calls,
        f"called {just_blockers.calls!r} against {just_item.calls!r}",
    )
    # ⛔ And the project guard reaches it, which is the whole reason it goes
    # through `read_item`: a key from another project resolves site-wide and
    # answers perfectly, so a blocker list read with one is a blocker list from
    # somebody else's backlog.
    elsewhere_blockers = host()
    reported = with_host(
        elsewhere_blockers, lambda: refused(lambda: read_blockers(foreign(1)))
    )
    check(
        "a key from another project is refused, naming `tracker.project_key`",
        reported == "tracker.project_key" and elsewhere_blockers.calls == [],
        f"reported {reported!r} after {elsewhere_blockers.calls}",
    )
    # ⛔ An answer that did not carry the links at all is a failed call, never an
    # item with no blocker, for the reason the operation's own docstring states.
    # ⚠️ The read makes no call of its own here, so an unread field is the way it
    # goes wrong.
    unread = host(issues=None)
    config.as_block(unread.issues[key(1)]["fields"]).pop("issuelinks", None)
    reported = with_host(unread, lambda: unavailable(lambda: read_blockers(key(1))))
    check(
        "an answer carrying no links field is a failed call, not an item with no blocker",
        reported is not None and "no links field" in reported,
        f"got {reported!r}",
    )

    # --- a relation that blocks nothing, asserted as a round trip -------------
    #
    # ⛔ The names and the types are read off the example rather than written
    # here: the example is the configuration a project of this kind writes, and a
    # literal would be a second statement of it. What is asserted is the shape §
    # 3 states -- a name per wording, a side held from both ends, and no relation
    # ever reaching the dependency's read.
    relations = config.as_block(configuration.get("tracker.relations") or {})
    unsided = sorted(
        name for name, mapped in relations.items() if not config.as_block(mapped).get("side")
    )
    sided = {
        str(config.as_block(mapped)["side"]): name
        for name, mapped in relations.items() if config.as_block(mapped).get("side")
    }
    check(
        "the example maps one relation worded the same both ways and one named per side",
        bool(unsided) and set(sided) == {"inward", "outward"},
        f"maps {relations!r}",
    )
    if unsided and set(sided) == {"inward", "outward"}:
        for first, then in (("outward", "inward"), ("inward", "outward")):
            sideways = host()

            def _relate_and_read(named: str = sided[first]) -> tuple[config.Block, config.Block]:
                link_relation(key(1), key(2), named)
                return read_relations(key(1)), read_relations(key(2))

            pair = with_host(sideways, _relate_and_read)
            of_first, of_other = pair if isinstance(pair, tuple) else _two_empty()
            check(
                f"a relation linked as `{sided[first]}` reads back under it on the item named first",
                [(entry.get("relation"), entry.get("key"))
                 for entry in config.as_blocks(got(of_first, "relations"))] == [(sided[first], key(2))],
                f"read {got(of_first, 'relations')!r}",
            )
            check(
                f"and under `{sided[then]}` on the other item, the side held from both ends",
                [(entry.get("relation"), entry.get("key"))
                 for entry in config.as_blocks(got(of_other, "relations"))] == [(sided[then], key(1))],
                f"read {got(of_other, 'relations')!r}",
            )
        both_same = host()

        def _relate_unsided() -> tuple[config.Block, config.Block]:
            link_relation(key(1), key(2), unsided[0])
            return read_relations(key(1)), read_relations(key(2))

        pair = with_host(both_same, _relate_unsided)
        of_first, of_other = pair if isinstance(pair, tuple) else _two_empty()
        check(
            "a relation worded the same both ways reads back under its one name from either end",
            [entry.get("relation") for entry in config.as_blocks(got(of_first, "relations"))] == [unsided[0]]
            and [entry.get("relation") for entry in config.as_blocks(got(of_other, "relations"))]
            == [unsided[0]],
            f"read {got(of_first, 'relations')!r} and {got(of_other, 'relations')!r}",
        )
        # ⛔ The readiness separation, on the same link: the other item is open,
        # so a relation read as a dependency would hold the first one back.
        held_back = host()

        def _relate_then_blockers() -> tuple[config.Block, config.Block, config.Block]:
            link_relation(key(1), key(2), unsided[0])
            return read_blockers(key(1)), read_blockers(key(2)), read_item(key(2))

        trio = with_host(held_back, _relate_then_blockers)
        of_first, of_other, other_item = (
            trio if isinstance(trio, tuple) else _three_empty()
        )
        check(
            "a relation to an open item is a blocker of neither item",
            got(other_item, "state") != "done"
            and keys_of(of_first, "blockers") == []
            and keys_of(of_other, "blockers") == [],
            f"read {got(of_first, 'blockers')!r} and {got(of_other, 'blockers')!r}",
        )
        dependency_only = host()

        def _depend_then_relations() -> tuple[config.Block, config.Block]:
            link_dependency(key(1), key(2))
            return read_relations(key(1)), read_relations(key(2))

        pair = with_host(dependency_only, _depend_then_relations)
        of_first, of_other = pair if isinstance(pair, tuple) else _two_empty()
        check(
            "and a dependency is a relation of neither item, named or not",
            all(got(answer, part) == [] for answer in (of_first, of_other)
                for part in ("relations", "unnamed")),
            f"read {of_first!r} and {of_other!r}",
        )

    # ⛔ A name the project does not map is refused before anything is sent, and
    # so is every name where the project maps none: that is what keeps a project
    # stating no `relations` filing exactly as it did.
    unmapped_host = host()
    reported = with_host(
        unmapped_host, lambda: refused(lambda: link_relation(key(1), key(2), "<no such name>"))
    )
    check(
        "a relation name the project does not map is refused, naming it, and nothing is sent",
        reported == "tracker.relations.<no such name>" and unmapped_host.writes() == [],
        f"reported {reported!r} after {unmapped_host.writes()}",
    )
    stated_relations = config.as_block(configuration.data["tracker"]).pop("relations", None)
    try:
        for name in sorted(config.as_block(stated_relations or {})):
            none_mapped = host()
            reported = with_host(
                none_mapped, lambda: refused(lambda: link_relation(key(1), key(2), name))
            )
            check(
                f"with no `relations` stated, `{name}` is refused and nothing is sent",
                reported == f"tracker.relations.{name}" and none_mapped.writes() == [],
                f"reported {reported!r} after {none_mapped.writes()}",
            )
        # ⛔ And the dependency's own type is never a relation, mapped or not.
        config.as_block(configuration.data["tracker"])["relations"] = {"waits": {"type": BLOCKS}}
        onto_blocks = host()
        reported = with_host(
            onto_blocks, lambda: refused(lambda: link_relation(key(1), key(2), "waits"))
        )
        check(
            "a relation mapped onto the dependency's own type is refused before anything is sent",
            reported == "tracker.relations.waits.type" and onto_blocks.writes() == [],
            f"reported {reported!r} after {onto_blocks.writes()}",
        )
        read_through = host()

        def _depend_then_read_as_mapped() -> config.Block:
            link_dependency(key(1), key(2))
            return read_relations(key(1))

        answered = with_host(read_through, _depend_then_read_as_mapped)
        check(
            "and a dependency is not read back as one even where a name maps that type",
            got(answered, "relations") == [] and got(answered, "unnamed") == [],
            f"read {answered!r}",
        )
    finally:
        config.as_block(configuration.data["tracker"]).pop("relations", None)
        if stated_relations is not None:
            config.as_block(configuration.data["tracker"])["relations"] = stated_relations

    # ⚠️ A link of a type no name maps is reported, never dropped and never named.
    unnamed_link = host(issues=None)
    config.as_block(unnamed_link.issues[key(1)]["fields"])["issuelinks"] = [{
        "id": "link-9",
        "type": {"name": "<a type no name maps>", "inward": "is mirrored by",
                 "outward": "mirrors"},
        "outwardIssue": {
            "key": key(2),
            "fields": {"status": {"name": initial, "statusCategory": {"key": "new"}}},
        },
    }]
    answered = with_host(unnamed_link, lambda: read_relations(key(1)))
    check(
        "a link of a type no name maps is reported under `unnamed` with the tracker's wording",
        got(answered, "relations") == []
        and [(entry.get("key"), entry.get("reads"))
             for entry in config.as_blocks(got(answered, "unnamed"))] == [(key(2), "this item mirrors it")],
        f"read {answered!r}",
    )
    unread_relations = host(issues=None)
    config.as_block(unread_relations.issues[key(1)]["fields"]).pop("issuelinks", None)
    reported = with_host(
        unread_relations, lambda: unavailable(lambda: read_relations(key(1)))
    )
    check(
        "an answer carrying no links field is a failed call, not an item with no relation",
        reported is not None and "no links field" in reported,
        f"got {reported!r}",
    )
    elsewhere_relations = host()
    reported = with_host(
        elsewhere_relations,
        lambda: refused(lambda: link_relation(foreign(1), key(1), unsided[0] if unsided else "")),
    )
    check(
        "a key from another project is refused before a relation is written",
        reported == "tracker.project_key" and elsewhere_relations.writes() == [],
        f"reported {reported!r} after {elsewhere_relations.writes()}",
    )

    # --- searching ------------------------------------------------------------
    #
    # ⛔ The query is bounded by the project, and that is the **host's** rule
    # rather than a convenience: a query with no restriction is refused outright.
    query = as_query(project, None, None, None)
    check(
        "every query is bounded by the project, which is what this host requires",
        query.startswith(f'project = "{project}"'),
        f"composed {query!r}",
    )
    check(
        "and carries no status restriction, the operation being across every state",
        "status" not in query,
        f"composed {query!r}",
    )
    with_terms = as_query(project, "two words", ["alpha"], {"status": initial})
    check(
        "terms, labels and a field each become a clause of their own",
        with_terms.count("summary ~") == 2
        and 'labels = "alpha"' in with_terms
        and f'status = "{initial}"' in with_terms,
        f"composed {with_terms!r}",
    )
    breaking: tuple[tuple[str, Callable[[], config.Block]], ...] = (
        ("a term", lambda: search_items(terms='a " quote')),
        ("a label", lambda: search_items(labels=['a " quote'])),
        ("a field value", lambda: search_items(fields={"status": 'a " quote'})),
    )
    for what, searching in breaking:
        broken_query = host()
        reported = with_host(broken_query, lambda: refused(searching))
        check(
            f"{what} that would end its operand is refused, before any call",
            reported == "tracker.operations.search_items" and broken_query.calls == [],
            f"reported {reported!r} after {broken_query.calls}",
        )
    unqueryable = host()
    reported = with_host(
        unqueryable, lambda: refused(lambda: search_items(fields={"Sprint": "a sprint"}))
    )
    check(
        "a field this tracker is not queried on here is refused, never answered empty",
        reported == "tracker.operations.search_items.Sprint" and unqueryable.calls == [],
        f"reported {reported!r}",
    )
    searched = host()
    answered = with_host(searched, lambda: search_items())
    check(
        "a search answers the items the host gave, in the shape a read gives them",
        len(config.as_list(got(answered, "items"))) == 3
        and all(entry.get("key") for entry in config.as_blocks(got(answered, "items"))),
        f"answered {answered!r}",
    )
    check(
        "and says which query it sent, so a record of it is a record of what was asked",
        got(answered, "jql") == as_query(project, "", [], {}),
        f"answered {got(answered, 'jql')!r}",
    )
    # ⛔ The cursor is followed. A first page that fills reads as a complete
    # answer, which is the measured defect the board implementation pays for too.
    pages = {"calls": 0}

    def _two_pages(
        _path: str, params: config.Block, _body: config.Block | None
    ) -> config.Block:
        pages["calls"] += 1
        if not params.get("nextPageToken"):
            return {
                "issues": [host_with_pages.issues[key(1)]],
                "isLast": False,
                "nextPageToken": "a-token",
            }
        return {"issues": [host_with_pages.issues[key(2)]], "isLast": True}

    host_with_pages = host({"search": _two_pages})
    answered = with_host(host_with_pages, lambda: search_items())
    check(
        "a search that answers with a cursor is followed to the end",
        pages["calls"] == 2
        and [entry.get("key") for entry in config.as_blocks(got(answered, "items"))] == [key(1), key(2)]
        and got(answered, "pages") == 2,
        f"made {pages['calls']} call(s) for {answered!r}",
    )
    bounded = host()
    answered = with_host(bounded, lambda: search_items(limit=2))
    check(
        "the caller's own bound cuts the answer and is reported as having done so",
        len(config.as_list(got(answered, "items"))) == 2 and got(answered, "at_limit") is True,
        f"answered {answered!r}",
    )
    check(
        "every field this module says it answers a query on becomes a clause",
        all(
            f"{name} = " in as_query(project, None, None, {name: "x"})
            for name in QUERYABLE
        ),
        f"states {QUERYABLE!r}",
    )

    # --- what a search covers (§ 3) -------------------------------------------
    #
    # ⛔ The texts a term is matched in, and the fields beyond the three above, are
    # the project's; every answer names what it searched.
    answered = with_host(host(), lambda: search_items("dup"))
    check(
        "a project stating no texts matches the summary alone, as before, and says so",
        'summary ~ "dup"' in str(got(answered, "jql"))
        and "description" not in str(got(answered, "jql"))
        and got(answered, "texts_searched") == ["title"]
        and got(answered, "texts_not_searched") == [],
        f"answered {answered!r}",
    )
    covering = _example_configuration()
    config.as_block(covering.data["tracker"])["search"] = {
        "texts": ["title", "body"], "fields": ["Parts", "Areas", "Readers", "Words"],
    }
    bind(covering)
    answered = with_host(host(), lambda: search_items("dup word"))
    check(
        "stated texts match each term in either, natively, and the answer says which",
        '(summary ~ "dup" OR description ~ "dup")' in str(got(answered, "jql"))
        and '(summary ~ "word" OR description ~ "word")' in str(got(answered, "jql"))
        and got(answered, "texts_searched") == ["title", "body"],
        f"answered {answered!r}",
    )
    for name, clause in (("Parts", 'component = "core"'), ("Areas", 'cf[10050] = "core"')):
        answered = with_host(host(), lambda: search_items(fields={name: "core"}))
        check(
            f"a listed list-valued field `{name}` filters by the clause the catalogue states",
            clause in str(got(answered, "jql")),
            f"sent {got(answered, 'jql')!r}",
        )
    for name, refused_on, why in (
        ("Readers", "tracker.search.fields", "states no clause"),
        ("Words", "tracker.search.fields", "is marked unsearchable"),
        ("Absent", "tracker.search.fields", "the site does not have"),
        ("Story points", "tracker.operations.search_items.Story points", "is not listed"),
    ):
        if name == "Absent":
            config.as_list(_at(covering.data, "tracker", "search", "fields")).append("Absent")
        asked = host()
        reported = with_host(
            asked, lambda: refused(lambda: search_items(fields={name: "x"})))
        check(
            f"a field that {why} is refused naming `{refused_on}`, never answered as no match",
            reported == refused_on and not any("search" in call for call in asked.calls),
            f"reported {reported!r} after {asked.calls}",
        )
    bind(configuration)

    # --- § 33's publishing set, by one bounded query --------------------------
    #
    # ⛔ The field is the **configuration's**, not one of `QUERYABLE`: § 4.8 says
    # where this project holds its grouping, and the catalogue states its clause. ⚠️
    # The grouping block is read off the shipped example rather than built here,
    # for the reason every other fixture in this module is read off it.
    A_RELEASE = "a release"
    scope = configuration.groupings.get("release_scope") or next(
        (
            entry
            for entry in (configuration.groupings or {}).values()
            if entry.get("carrier") == "field"
        ),
        None,
    )
    check(
        "the example states a grouping held in a field, so these arms have a subject",
        scope is not None,
        f"carries {sorted(configuration.groupings or {})!r}",
    )
    if scope is not None:
        # ⚠️ The example's field is a placeholder no catalogue answers to, so the
        # field is one this site holds; the rest of the block is the example's.
        in_a_field: config.Block = {**scope, "name": "release_scope", "field": "Ships in"}
        grouped = host()
        answered = with_host(
            grouped, lambda: under_test.grouping_items(A_RELEASE, grouping=in_a_field)
        )
        check(
            "a grouping held in a field becomes one clause of one bounded query, "
            "naming the field by the catalogue's clause",
            got(answered, "jql") == as_query(project, None, [], {"fixVersion": A_RELEASE}),
            f"sent {got(answered, 'jql')!r}",
        )
        # ⛔ § 3's one name: the id and the display name each reach the same clause,
        # which neither of them is.
        # ⚠️ And a clause spelling a project already states keeps reaching the
        # query, which took the configured name as written before any of this.
        for stated_field, clause in (
            ("fixVersions", "fixVersion"),
            ("Sprint", "sprint"),
            ("customfield_10020", "sprint"),
            ("fixVersion", "fixVersion"),
            ("sprint", "sprint"),
        ):
            either = host()
            named = with_host(
                either,
                lambda: under_test.grouping_items(
                    A_RELEASE, grouping={**in_a_field, "field": stated_field}
                ),
            )
            check(
                f"a grouping field named `{stated_field}` is queried by the clause `{clause}`",
                got(named, "jql") == as_query(project, None, [], {clause: A_RELEASE}),
                f"sent {got(named, 'jql')!r}",
            )
        # ⛔ A name the catalogue does not answer to is refused naming the key that
        # stated it -- in the collection form, the entry's own path -- and no query
        # is sent under it.
        stated_at = f"{config.grouping_at('release_scope')}.field"
        for stated_field, why in (
            ("Fix versions", "matches nothing on this site"),
            ("Words", "is marked unsearchable"),
            ("Time tracking", "states no clause"),
        ):
            unnamed = host()
            reported = with_host(
                unnamed,
                lambda: refused(
                    lambda: under_test.grouping_items(
                        A_RELEASE, grouping={**in_a_field, "field": stated_field}
                    )
                ),
            )
            check(
                f"a grouping field that {why} is refused naming `{stated_at}`, "
                "before any query",
                reported == stated_at
                and not any("search" in call for call in unnamed.calls),
                f"reported {reported!r} after {unnamed.calls}",
            )
        # ⛔ A name that is one field's id and another's display name is two fields,
        # refused as a display name two fields carry is.
        twice = host(fields=FIELDS + [
            {"id": "customfield_10070", "name": "fixVersions",
             "schema": {"type": "string"}, "searchable": True, "clauseNames": ["cf[10070]"]},
        ])
        reported = with_host(
            twice,
            lambda: refused(
                lambda: under_test.grouping_items(
                    A_RELEASE, grouping={**in_a_field, "field": "fixVersions"}
                )
            ),
        )
        check(
            "a name that is one field's id and another's display name is refused, "
            "before any query",
            reported == stated_at
            and not any("search" in call for call in twice.calls),
            f"reported {reported!r} after {twice.calls}",
        )
        # ⛔ The single form names the facet's own path, which is the other half of
        # the one derivation: a key composed by hand is wrong in one of the two.
        single = host()
        reported = with_host(
            single,
            lambda: refused(
                lambda: under_test.grouping_items(
                    A_RELEASE,
                    grouping={**in_a_field, "name": config.ONE_GROUPING, "field": "Nowhere"},
                )
            ),
        )
        check(
            "in the single form the refusal names `work_item.grouping.field`",
            reported == f"{config.GROUPING_KEY}.field",
            f"reported {reported!r}",
        )
        check(
            "and it carries no status clause, the set being every state the "
            "tracker holds",
            "status" not in str(got(answered, "jql"))
            and len(config.as_list(got(answered, "items"))) == 3,
            f"sent {got(answered, 'jql')!r} for {len(config.as_list(got(answered, 'items')))} item(s)",
        )
        # ⛔ The project bound is there whatever else the clause carries: an
        # unbounded query is refused by this host outright, so a grouping read
        # that dropped it would fail on every site rather than on this fixture.
        check(
            "the project bound is in the query a grouping read sends",
            "project = " in str(got(answered, "jql")),
            f"sent {got(answered, 'jql')!r}",
        )
        # ⛔ A carrier with nothing for a clause to name is refused with the key
        # named, and before any call: a grouping this project keeps nowhere a
        # query reaches is a defect in the text rather than an empty set.
        unqueryable_grouping = host()
        reported = with_host(
            unqueryable_grouping,
            lambda: refused(
                lambda: under_test.grouping_items(
                    A_RELEASE, grouping={"carrier": "native_milestone"}
                )
            ),
        )
        check(
            "a grouping carrier no clause can name is refused, naming the carrier, "
            "before any call",
            reported == "work_item.grouping.carrier"
            and unqueryable_grouping.calls == [],
            f"reported {reported!r} after {unqueryable_grouping.calls}",
        )
        # ⚠️ And the cursor is followed here too, under this module's own ceiling,
        # which is the half a release's set cannot survive being wrong about.
        grouped_pages = {"calls": 0}

        def _two_grouped_pages(
            _path: str, params: config.Block, _body: config.Block | None
        ) -> config.Block:
            grouped_pages["calls"] += 1
            if not params.get("nextPageToken"):
                return {
                    "issues": [grouped_host.issues[key(1)]],
                    "isLast": False,
                    "nextPageToken": "a-token",
                }
            return {"issues": [grouped_host.issues[key(2)]], "isLast": True}

        grouped_host = host({"search": _two_grouped_pages})
        answered = with_host(
            grouped_host,
            lambda: under_test.grouping_items(A_RELEASE, grouping=in_a_field),
        )
        check(
            "a grouping read that answers with a cursor is followed to the end",
            grouped_pages["calls"] == 2
            and [entry.get("key") for entry in config.as_blocks(got(answered, "items"))]
            == [key(1), key(2)]
            and got(answered, "at_limit") is False,
            f"made {grouped_pages['calls']} call(s) for {answered!r}",
        )

    # --- the sprint: the open one read, and its id written ---------------------
    in_sprints: config.Block = {
        "name": "time_box", "carrier": "field", "field": "Sprint",
        "current": "discoverable",
    }
    sprinted = host()
    answered = with_host(sprinted, lambda: read_current_grouping(grouping=in_sprints))
    check(
        "one open sprint is the answer, by the id a write takes and the name a person reads",
        got(answered, "value") == OPEN_SPRINT["id"]
        and got(answered, "name") == OPEN_SPRINT["name"]
        and got(answered, "ask") is None
        and got(answered, "current") == [{"value": 42, "name": "Sprint 42"}],
        f"answered {answered!r}",
    )
    check(
        "and a board that carries no sprints is not asked for any",
        not any("/board/8/" in str(what["path"]) for what in sprinted.sent_for("sprints"))
        and params_of(sprinted, "boards").get("projectKeyOrId") == project,
        f"sent {sprinted.sent_for('sprints')!r} and {sprinted.sent_for('boards')!r}",
    )
    two_open = host(sprints={7: [OPEN_SPRINT, SECOND_SPRINT], 8: []})
    answered = with_host(two_open, lambda: read_current_grouping(grouping=in_sprints))
    check(
        "two open sprints answer no value, list both, and say the role asks",
        got(answered, "value") is None
        and [entry["value"] for entry in config.as_blocks(got(answered, "current"))] == [42, 43]
        and "2 sprints" in str(got(answered, "ask")),
        f"answered {answered!r}",
    )
    shared = host(
        boards=[BOARDS[0], {"id": 9, "name": "a second sprint board", "type": "scrum"}],
        sprints={7: [OPEN_SPRINT], 9: [OPEN_SPRINT]},
    )
    answered = with_host(shared, lambda: read_current_grouping(grouping=in_sprints))
    check(
        "a sprint two boards share is one open sprint, not two",
        got(answered, "value") == 42 and len(config.as_list(got(answered, "current"))) == 1,
        f"answered {answered!r}",
    )
    none_open = host(sprints={7: [CLOSED_SPRINT], 8: []})
    answered = with_host(none_open, lambda: read_current_grouping(grouping=in_sprints))
    check(
        "no open sprint answers no value and says why, rather than a closed one",
        got(answered, "value") is None and got(answered, "current") == []
        and "no sprint is open" in str(got(answered, "ask")),
        f"answered {answered!r}",
    )
    reported = with_host(host(), lambda: refused(lambda: read_current_grouping(
        grouping={**in_sprints, "field": "Story points"}
    )))
    check(
        "a grouping held in a field that is not the sprint is refused, naming its field",
        reported == "work_item.grouping.time_box.field",
        f"reported {reported!r}",
    )
    labelled = host()
    reported = with_host(labelled, lambda: refused(lambda: read_current_grouping(
        grouping={**in_sprints, "carrier": "label"}
    )))
    check(
        "and one held in a label is refused before any call",
        reported == "work_item.grouping.time_box.carrier" and labelled.calls == [],
        f"reported {reported!r} after {labelled.calls}",
    )
    written = host()
    answered = with_host(written, lambda: set_field(key(1), "Sprint", 42))
    check(
        "the sprint is written by its id alone",
        _block(body_of(written, "update").get("fields")).get(SPRINT_FIELD) == 42
        and [entry.get("id") for entry in config.as_blocks(_block(got(answered, "fields")).get("Sprint"))]
        == [42],
        f"sent {written.sent_for('update')!r}, answered {answered!r}",
    )
    worded_id = host()
    with_host(worded_id, lambda: set_field(key(1), "Sprint", "43"))
    check(
        "and an id handed as text, as the command line hands it, is the same number",
        _block(body_of(worded_id, "update").get("fields")).get(SPRINT_FIELD) == 43,
        f"sent {worded_id.sent_for('update')!r}",
    )
    sprint_values: tuple[config.Value, ...] = ("Sprint 42", ["42"], True, 0)
    for given in sprint_values:
        named_sprint = host()
        reported = with_host(
            named_sprint, lambda: refused(lambda: set_field(key(1), "Sprint", given))
        )
        check(
            f"a sprint handed as {given!r} is refused rather than looked up or sent",
            reported == "tracker.fields.Sprint" and not named_sprint.writes(),
            f"reported {reported!r} after {named_sprint.calls}",
        )
    unheld = host({"update": lambda *_: None})
    failed = with_host(unheld, lambda: unavailable(lambda: set_field(key(1), "Sprint", 42)))
    check(
        "a sprint write that does not read back is a failure naming the sprint",
        isinstance(failed, str) and "sprint `42`" in failed,
        f"answered {failed!r}",
    )
    # ⛔ The acceptance case end to end: the open sprint read, its id filed, and
    # the item read back in it -- which is what `in_grouping` reads.
    filing = host()

    def _filed_into_the_open_sprint() -> config.Block:
        current = read_current_grouping(grouping=in_sprints)
        made = create_item(
            "a filed item", "a body", type=_a_type(configuration),
            fields={"Sprint": current["value"]},
        )
        return read_item(str(made["key"]), fields=["Sprint"])

    filed_item = with_host(filing, _filed_into_the_open_sprint)
    check(
        "a filing into the open sprint sends its id and the item reads back in it",
        _block(body_of(filing, "create").get("fields")).get(SPRINT_FIELD) == 42
        and [entry.get("name") for entry in config.as_blocks(_block(got(filed_item, "fields")).get("Sprint"))]
        == [OPEN_SPRINT["name"]],
        f"sent {filing.sent_for('create')!r}, read {filed_item!r}",
    )
    short_filing = host({"create": lambda _p, _q, body: filing_without_sprint(body)})

    def filing_without_sprint(body: config.Block | None) -> tuple[int, str] | config.Block:
        body = {"fields": {
            name: value for name, value in config.as_block((body or {}).get("fields", {})).items()
            if name != SPRINT_FIELD
        }}
        return short_filing._do_create(None, None, body)

    failed = with_host(short_filing, lambda: unavailable(lambda: create_item(
        "a filed item", "a body", type=_a_type(configuration), fields={"Sprint": 42},
    )))
    check(
        "a filing whose sprint did not land is reported, not filed again",
        isinstance(failed, str) and "sprint `42`" in failed and short_filing.filed == 1,
        f"answered {failed!r} after {short_filing.filed} filing(s)",
    )
    sprint_port = port.Port(
        _sprinted_configuration(), adapter=ADAPTER, stated=port.surface_operations()
    )
    sprint_host = host()
    outcome = with_host(sprint_host, lambda: sprint_port.current_in("time_box"))
    check(
        "the port hands the grouping's own block to the read under `discoverable`",
        (outcome.performed if isinstance(outcome, port.Outcome) else False)
        and _block(outcome.result if isinstance(outcome, port.Outcome) else None).get("value") == 42
        and (outcome.grouping if isinstance(outcome, port.Outcome) else None) == "time_box",
        f"answered {outcome!r}",
    )
    reported = refused(lambda: sprint_port.current_in("release_scope"))
    check(
        "and refuses the read for a grouping the project states, naming `current`",
        reported == f"{config.GROUPING_KEY}.current",
        f"reported {reported!r}",
    )

    # --- a release marked on the version a field's value names -----------------
    #
    # ⛔ The two members a mark writes are asserted as the **whole** body, so a
    # write that carried the name, the description or the start date back -- a
    # read-modify-write of the version -- reddens here rather than passing as a
    # mark that happened to set the right flag.
    in_versions: config.Block = {"name": "release_scope", "carrier": "field", "field": "Ships in"}
    was_released_on = under_test._released_on
    setattr(under_test, "_released_on", lambda: A_RELEASE_DATE)
    try:
        releasing = host()
        answered = with_host(releasing, lambda: under_test.mark_grouping_released(
            str(OPEN_VERSION["name"]), grouping=in_versions
        ))
        check(
            "publishing a grouping writes `released` and `releaseDate`, and nothing "
            "else, on that version's id",
            [what["path"] for what in releasing.sent_for("version")]
            == [f"/version/{OPEN_VERSION['id']}"]
            and body_of(releasing, "version")
            == {"released": True, "releaseDate": A_RELEASE_DATE},
            f"sent {releasing.sent_for('version')!r}",
        )
        check(
            "and the answer reports the mark made, with the date the host stored",
            got(answered, "marked") is True and got(answered, "already") is False
            and got(answered, "release_date") == A_RELEASE_DATE,
            f"answered {answered!r}",
        )
        again = host()
        answered = with_host(again, lambda: under_test.mark_grouping_released(
            str(SHIPPED_VERSION["name"]), grouping=in_versions
        ))
        check(
            "a version already released is reported and left alone",
            got(answered, "already") is True and got(answered, "marked") is False
            and got(answered, "release_date") == SHIPPED_VERSION["releaseDate"]
            and again.sent_for("version") == [],
            f"answered {answered!r} after {again.calls}",
        )
        unheld = host()
        reported = with_host(unheld, lambda: refused(lambda: under_test.mark_grouping_released(
            "9.9", grouping=in_versions
        )))
        check(
            "a value the project holds no version under is refused by name, and "
            "nothing is written",
            reported == "work_item.grouping.release_scope"
            and unheld.sent_for("version") == [],
            f"reported {reported!r} after {unheld.calls}",
        )
        # ⛔ Another shape of grouping is a configuration the surface allows, so it
        # is the operation absent for that shape -- never a refusal, which would
        # stop a deploy that § 3's fallback lets carry on.
        def absent_for_shape(call: Callable[[], object]) -> str | None:
            try:
                call()
            except port.AbsentForShape as error:
                return str(error)
            except Exception as error:
                return f"<raised {type(error).__name__}>"
            return None

        sprint_field = host()
        reported = with_host(sprint_field, lambda: absent_for_shape(
            lambda: under_test.mark_grouping_released(
                str(OPEN_VERSION["name"]), grouping={**in_versions, "field": "Sprint"}
            )
        ))
        check(
            "a grouping held in a field whose values are not versions is the mark "
            "absent for that shape, naming the field, before the versions are read",
            isinstance(reported, str) and "`Sprint`" in reported
            and "versions" not in sprint_field.calls,
            f"reported {reported!r} after {sprint_field.calls}",
        )
        labelled = host()
        reported = with_host(labelled, lambda: absent_for_shape(
            lambda: under_test.mark_grouping_released(
                str(OPEN_VERSION["name"]), grouping={**in_versions, "carrier": "label"}
            )
        ))
        check(
            "and a release mark for a grouping held in a label is absent before any "
            "call",
            isinstance(reported, str) and "'label'" in reported
            and labelled.calls == [],
            f"reported {reported!r} after {labelled.calls}",
        )
        # ⛔ The released reading is the mark read back and never written: the
        # released version reads released, the open one does not, and neither call
        # writes a version; a field holding no versions is the reading absent.
        reading = host()
        shipped = with_host(reading, lambda: under_test.read_grouping_released(
            str(SHIPPED_VERSION["name"]), grouping=in_versions))
        ongoing = with_host(reading, lambda: under_test.read_grouping_released(
            str(OPEN_VERSION["name"]), grouping=in_versions))
        check(
            "a released version reads released and an open one does not, writing nothing",
            got(shipped, "released") is True and got(ongoing, "released") is False
            and reading.sent_for("version") == [],
            f"answered {shipped!r} and {ongoing!r}",
        )
        sprint_read = host()
        reported = with_host(sprint_read, lambda: absent_for_shape(
            lambda: under_test.read_grouping_released(
                str(OPEN_VERSION["name"]), grouping={**in_versions, "field": "Sprint"})))
        check(
            "the released reading on a field holding no versions is absent for that shape",
            isinstance(reported, str) and "`Sprint`" in reported,
            f"reported {reported!r}",
        )
        unmarked = host({"version": lambda *_: dict(OPEN_VERSION)})
        failed = with_host(unmarked, lambda: unavailable(
            lambda: under_test.mark_grouping_released(
                str(OPEN_VERSION["name"]), grouping=in_versions
            )
        ))
        check(
            "a write the host answers without the mark is a failure, never a mark "
            "reported as made",
            isinstance(failed, str) and "marked released" in failed,
            f"answered {failed!r}",
        )

        # ⛔ Through the port, with the example's own release scope: who closes it
        # is § 4.8's `closed_by`, read before the adapter is reached, so a project
        # naming a person there gets the close reported and no version written.
        def _releasing_configuration(closed_by: str, field: str = "Ships in") -> port.Port:
            path = os.path.join(config.EXAMPLES, f"{KIND}.yaml")
            with open(path, encoding="utf-8") as handle:
                text = handle.read().replace(
                    "<the field the release scope is held in>", field
                )
            loaded = config.load_text(text, config.EXAMPLES)
            config.as_block(loaded.data["tracker"]).pop("create_fields", None)
            config.as_block(
                _at(loaded.data, "work_item", "grouping", "release_scope")
            )["closed_by"] = closed_by
            return port.Port(loaded, adapter=ADAPTER, stated=port.surface_operations())

        by_a_person = host()
        outcome = with_host(by_a_person, lambda: _releasing_configuration("orderer")
                            .mark_released("release_scope", str(OPEN_VERSION["name"]),
                                           as_writer="deploy"))
        check(
            "where `closed_by` names a person the close is refused for that writer, "
            "and no version is written",
            not (outcome.performed if isinstance(outcome, port.Outcome) else True)
            and (outcome.refused if isinstance(outcome, port.Outcome) else False)
            and (outcome.writer if isinstance(outcome, port.Outcome) else None) == "orderer"
            and by_a_person.sent_for("version") == [],
            f"answered {outcome!r} after {by_a_person.calls}",
        )
        by_the_procedure = host()
        outcome = with_host(by_the_procedure, lambda: _releasing_configuration("procedure")
                            .mark_released("release_scope", str(OPEN_VERSION["name"]),
                                           as_writer="procedure"))
        check(
            "and where the procedure may close it, the port reaches the mark",
            (outcome.performed if isinstance(outcome, port.Outcome) else False)
            and _block(outcome.result if isinstance(outcome, port.Outcome) else None).get("marked") is True
            and len(by_the_procedure.sent_for("version")) == 1,
            f"answered {outcome!r} after {by_the_procedure.calls}",
        )
        in_a_sprint = host()
        outcome = with_host(in_a_sprint, lambda: _releasing_configuration(
            "procedure", field="Sprint"
        ).mark_released("release_scope", str(OPEN_VERSION["name"]), as_writer="procedure"))
        check(
            "a release scope held in a field with no version takes § 3's fallback "
            "through the port -- not performed, not failed, nothing raised",
            (outcome.performed if isinstance(outcome, port.Outcome) else True) is False
            and (outcome.failed if isinstance(outcome, port.Outcome) else True) is False
            and str((outcome.detail if isinstance(outcome, port.Outcome) else "")).startswith(
                port.surface_operations()["mark_grouping_released"]
            )
            and "versions" not in in_a_sprint.calls,
            f"answered {outcome!r} after {in_a_sprint.calls}",
        )
    finally:
        setattr(under_test, "_released_on", was_released_on)

    # ⛔ The date is the day in the zone the credential's account states, read off
    # the site's own payload. Two zones 26 hours apart answer different days at
    # every instant, so a date taken from this machine's clock reddens one of them.
    def _day_in(zone: str) -> str | config.Block:
        zoned = host({"me": lambda *_: {"accountId": ME, "timeZone": zone}})
        return with_host(zoned, under_test._released_on)

    ahead, behind = _day_in("Pacific/Kiritimati"), _day_in("Etc/GMT+12")
    check(
        "the release date is the day in the zone the account states",
        ahead == datetime.datetime.now(zoneinfo.ZoneInfo("Pacific/Kiritimati")).date().isoformat()
        and behind == datetime.datetime.now(zoneinfo.ZoneInfo("Etc/GMT+12")).date().isoformat()
        and ahead != behind,
        f"answered {ahead!r} and {behind!r}",
    )
    # `read_identity` answers in the shape `read_item` gives an assignee, so § 10's
    # tracker reading can match the two; an answer with no account id is a failed
    # call and never an identity of nobody.
    me = with_host(host(), under_test.read_identity)
    check(
        "`read_identity` answers the account id in an assignee's shape",
        me == {"id": ME, "name": "This Credential"},
        f"answered {me!r}",
    )
    nobody = with_host(host({"me": lambda *_: {}}), under_test.read_identity)
    check(
        "and an answer with no account id is a failed call, never nobody",
        "no account id" in str(nobody),
        f"answered {nobody!r}",
    )
    unknown = _day_in("Nowhere/Such_Zone")
    check(
        "and a zone this machine cannot read falls back to its own day, not a failure",
        unknown == datetime.date.today().isoformat(),
        f"answered {unknown!r}",
    )

    # --- `open_groupings` and § 4.8's positional default ----------------------
    versioned = _versioned_configuration()
    version_port = port.Port(
        versioned, adapter=ADAPTER, stated=port.surface_operations()
    )
    scope = versioned.grouping("release_scope")
    open_listed = with_host(host(), lambda: under_test.open_groupings(grouping=scope))
    check(
        "the open versions come back in the project's own order, released and archived left out",
        [one["value"] for one in config.as_blocks(got(open_listed, "open", []))]
        == ["2.10", "2.2", "10.0"],
        f"answered {open_listed!r}",
    )
    reported = with_host(host(), lambda: refused(
        lambda: under_test.open_groupings(grouping={**scope, "field": "Sprint"})
    ))
    check(
        "a grouping held in a field that holds no versions is refused, naming the field",
        reported == "work_item.grouping.release_scope.field",
        f"reported {reported!r}",
    )
    landed: dict[str, object] = {}
    filing_host = host()
    for tier, expected in (("High", "2.10"), ("Medium", "2.2"), ("Low", "10.0")):
        answer = with_host(
            filing_host, lambda: version_port.default_in("release_scope", from_value=tier)
        )
        filed_tier = with_host(filing_host, lambda: create_item(
            f"a {tier} item", "a body", type=_a_type(versioned),
            fields={VERSION_FIELD_NAME: [got(answer, "value")]},
        ))
        tier_fields = _block(
            filing_host.issues.get(str(got(filed_tier, "key")), {}).get("fields", {})
        )
        landed[tier] = [
            one.get("name") for one in config.as_blocks(tier_fields.get("fixVersions") or [])
        ]
        check(
            f"a {tier} filing under the positional map lands in version {expected}",
            got(answer, "value") == expected and got(answer, "fallback") is None
            and landed[tier] == [expected],
            f"answered {answer!r}, filed into {landed[tier]!r}",
        )
    one_open = [VERSIONS[0], VERSIONS[3]]
    lone = host(versions=one_open)
    answers = {
        tier: with_host(lone, lambda: version_port.default_in(
            "release_scope", from_value=tier))
        for tier in ("High", "Medium", "Low")
    }
    check(
        "with one open version every tier lands in it",
        {tier: got(answer, "value") for tier, answer in answers.items()}
        == {"High": "2.2", "Medium": "2.2", "Low": "2.2"},
        f"answered {answers!r}",
    )
    check(
        "and the position past the end is reported as a fallback to the last",
        got(answers["Medium"], "fallback") == {"asked": "second", "took": "first"}
        and "second" in str(got(answers["Medium"], "report"))
        and got(answers["High"], "fallback") is None,
        f"answered {answers['Medium']!r}",
    )
    no_open_answer = with_host(host(versions=[VERSIONS[0]]), lambda: version_port.default_in(
        "release_scope", from_value="High"))
    check(
        "with no open version nothing is written and the answer says to create one",
        (got(no_open_answer, "source"), got(no_open_answer, "value")) == ("none_open", None)
        and "created first" in str(got(no_open_answer, "report")),
        f"answered {no_open_answer!r}",
    )
    blind_port = port.Port(
        versioned, adapter=port.Adapter(), stated=port.surface_operations()
    )
    blind = blind_port.default_in("release_scope", from_value="High")
    check(
        "with the read absent the positional map asks, saying the groupings went unread",
        (got(blind, "source"), got(blind, "value")) == ("ask", None)
        and "unread" in str(got(blind, "report")),
        f"answered {blind!r}",
    )
    names_port = port.Port(
        _versioned_configuration(by="value"), adapter=ADAPTER,
        stated=port.surface_operations(),
    )
    names_host = host()
    named = with_host(names_host, lambda: names_port.default_in("release_scope", from_value="High"))
    check(
        "a map read as names is the name and asks the tracker nothing",
        (got(named, "source"), got(named, "value")) == ("map", "first")
        and not names_host.sent_for("versions"),
        f"answered {named!r}",
    )

    # --- `advance_on_merge`: the tracker's half of the question ---------------
    def _history(account: str) -> dict[str, list[config.Block]]:
        return {key(1): [{
            "created": "2026-10-03T00:00:00.000+0000",
            "author": {"accountId": account},
            "items": [{"field": "status", "fromString": initial, "toString": second}],
        }]}

    somebody = host(changelog=_history(SOMEBODY))
    answered = with_host(somebody, lambda: advance_on_merge(key(1)))
    check(
        "a status change by something other than this credential reads as advanced",
        got(answered, "advanced") is True
        and _block(got(answered, "moved")).get("to") == second,
        f"got {answered!r}",
    )
    mine = host(changelog=_history(ME))
    answered = with_host(mine, lambda: advance_on_merge(key(1)))
    check(
        "a change this credential made does not, which is the procedure's own write",
        got(answered, "advanced") is False and got(answered, "moved") is not None,
        f"got {answered!r}",
    )
    nothing = host()
    answered = with_host(nothing, lambda: advance_on_merge(key(1)))
    check(
        "an item nothing moved reads as not advanced, with its status still reported",
        got(answered, "advanced") is False
        and got(answered, "moved") is None
        and got(answered, "status") == initial,
        f"got {answered!r}",
    )
    check(
        "and the answer states the bound rather than claiming an automation fired",
        "cannot see the merge" in str(got(answered, "bound")),
        f"stated {got(answered, 'bound')!r}",
    )

    # --- the site, which is half the address ---------------------------------
    for value, what in (
        ("https://<site>/jira/", "a site carrying a path"),
        ("<site>", "a value that is not an address"),
        ("", "no site at all"),
    ):
        elsewhere_site = _example_configuration()
        config.as_block(elsewhere_site.data["tracker"])["site"] = value
        bind(elsewhere_site)
        addressed = host()
        reported = with_host(addressed, lambda: refused(lambda: read_item(key(1))))
        check(
            f"{what} is refused, naming the key, before any call",
            reported == "tracker.site" and addressed.calls == [],
            f"reported {reported!r} after {addressed.calls}",
        )
    bind(configuration)

    # --- the credential, and the one surface a failure is read on ------------
    os.environ.pop(ACCOUNT_VARIABLE)
    os.environ.pop(TOKEN_VARIABLE)
    bare_shell = host()
    reported = with_host(bare_shell, lambda: unavailable(lambda: read_item(key(1))))
    check(
        "a shell holding neither variable is a failure naming both, before any call",
        reported is not None
        and ACCOUNT_VARIABLE in reported
        and TOKEN_VARIABLE in reported
        and bare_shell.calls == [],
        f"got {reported!r} after {bare_shell.calls}",
    )
    os.environ[ACCOUNT_VARIABLE] = AN_ACCOUNT
    # ⚠️ One of the two, which is the arm that matters: the pair addresses this
    # tracker **together**, so a shell holding the token alone is as unable to
    # make a call as one holding neither -- and only this arm would read as
    # *nearly configured* to somebody looking at the shell.
    half_shell = host()
    reported = with_host(half_shell, lambda: unavailable(lambda: read_item(key(1))))
    check(
        "and a shell holding one of them is a failure too, naming the one it lacks",
        reported is not None
        and TOKEN_VARIABLE in reported
        and ACCOUNT_VARIABLE not in reported
        and half_shell.calls == [],
        f"got {reported!r} after {half_shell.calls}",
    )
    os.environ[TOKEN_VARIABLE] = A_TOKEN

    for status, what, expected in (
        (429, "rate limited", "budget"),
        (401, "unauthorised", "address being wrong"),
        (403, "forbidden", "address being wrong"),
        (404, "not found", "one answer for two facts"),
        (500, "a server error", "failed with HTTP 500"),
        (0, "a call that never reached the host", "never reached the host"),
    ):
        answering = host({"issue": (status, '{"errorMessages":["x"]}')})
        reported = with_host(answering, lambda: unavailable(lambda: read_item(key(1))))
        check(
            f"{what} comes back as a failure saying so",
            reported is not None and expected in reported,
            f"got {reported!r}",
        )
    # ⛔ The one assertion that is about the report rather than the call: every
    # message quotes the call, and the pair is what must not be in it -- the
    # token for the obvious reason and the account because it is an address.
    answering = host({"issue": (500, "no")})
    reported = with_host(answering, lambda: unavailable(lambda: read_item(key(1))))
    check(
        "and no failure message carries the account or the token, only their names",
        reported is not None
        and AN_ACCOUNT not in reported
        and A_TOKEN not in reported
        and f"{API_SHOWN}/issue/" in reported,
        "a message carried a value" if reported and A_TOKEN in reported else f"got {reported!r}",
    )
    empty = host({"issue": (200, "   ")})
    reported = with_host(empty, lambda: unavailable(lambda: read_item(key(1))))
    check(
        "an answer with no body where one belongs is a failure rather than a None read on",
        reported is not None,
        f"got {reported!r}",
    )

    # --- the policy, which is the one half of the port a project states ------
    #
    # ⚠️ The shipped example for this kind bars nothing, which is a stated
    # decision rather than an omission -- so the classes are added to a copy of
    # it here. ⛔ Without this the guard would be unreachable from any case, and
    # an unreachable guard reads exactly like one that works.
    barring = _example_configuration()
    classes = sorted(PLANTS)
    barred: list[config.Value] = list(classes)
    config.as_block(barring.data["tracker"])["policy"] = {"forbid_on_item": barred}
    bind(barring)
    prefixes = [
        str(value)
        for value in _block(barring.get("work_item.type_branch_prefix")).values()
    ]
    for name, planted_text in PLANTS.items():
        found = [
            finding
            for finding in forbidden(planted_text, classes, prefixes)
            if finding.startswith(f"`{name}`")
        ]
        check(f"the guard reddens on a planted `{name}`", bool(found), f"found {found!r}")
    check(
        "and stays green on a body that carries none of them",
        forbidden(STAYS_GREEN, classes, prefixes) == [],
        f"found {forbidden(STAYS_GREEN, classes, prefixes)!r}",
    )
    for label, call in (
        ("create_item", lambda: create_item(
            "a title", PLANTS["branch_names"], type=_a_type(configuration)
        )),
        ("comment", lambda: comment(key(1), PLANTS["branch_names"])),
        ("set_field", lambda: set_field(key(1), "Summary", PLANTS["branch_names"])),
        ("write_body", lambda: write_body(key(1), PLANTS["branch_names"], A_BODY)),
        ("set_field, of a list", lambda: set_field(key(1), "Words", [PLANTS["branch_names"]])),
        ("create_item, of a field", lambda: create_item(
            "a title", "a body", type=_a_type(configuration),
            fields={"Words": [PLANTS["branch_names"]]},
        )),
    ):
        guarded = host()

        def refusal(call: Callable[[], object] = call) -> str | None:
            return refused(call)

        reported = with_host(guarded, refusal)
        check(
            f"`{label}` refuses a barred span, naming the key that bars it",
            reported == "tracker.policy.forbid_on_item" and not guarded.writes(),
            f"reported {reported!r} after {guarded.calls}",
        )
    # A pass over every write that carries a person's text, inspecting what
    # reached the item rather than what was handed in.
    sweeping = host()
    with_host(sweeping, lambda: (
        create_item("a clean title", STAYS_GREEN, ["alpha"], type=_a_type(configuration)),
        set_state(key(1), status=second),
        write_body(key(1), STAYS_GREEN, A_BODY),
        comment(key(1), STAYS_GREEN),
        set_labels(key(1), ["beta"]),
        assign(key(1)),
    ))
    carried_text: list[tuple[str, str, str]] = []
    for name, sent_call in sweeping.sent:
        sent_to_item = _block(_block(sent_call.get("body")).get("fields"))
        for field, held_value in (
            list(sent_to_item.items()) + [("body", _block(sent_call.get("body")).get("body"))]
        ):
            if field not in (*TEXT_FIELDS, "body") or held_value is None:
                continue
            text = as_text(held_value) if isinstance(held_value, dict) else str(held_value)
            if forbidden(text, classes, prefixes):
                carried_text.append((name, field, text))
    check(
        "a pass of every write sends nothing barred in the text that reaches the item",
        not carried_text,
        f"sent {carried_text!r}",
    )
    check(
        "and that pass did reach the host, so the sweep is over calls that were made",
        len(sweeping.writes()) >= 5,
        f"made {sweeping.writes()!r}",
    )
    bind(configuration)

    # --- this fake's own rule ------------------------------------------------
    check(
        "a transition list is not answered as an issue, which the route order decides",
        route("GET", f"/issue/{key(1)}/transitions") == "transitions"
        and route("GET", f"/issue/{key(1)}") == "issue"
        and route("PUT", f"/issue/{key(1)}/assignee") == "assignee"
        and route("PUT", f"/issue/{key(1)}") == "update"
        and route("POST", f"/issue/{key(1)}/comment") == "comment"
        and route("POST", "/issue") == "create",
        f"routed {route('GET', f'/issue/{key(1)}/transitions')!r}",
    )
    check(
        "and a call to a route the fake does not name is an error rather than an answer",
        isinstance(
            _block(ran(lambda: _Host(configuration)("GET", "/nowhere", {}, None))).get("<raised>"),
            str,
        ),
    )

    # ⛔ The module and the shell left as they were found. This suite binds a
    # configuration, resolves a site against a substituted host and writes two
    # variables; a run inside a longer process -- which is what the gate's runner
    # is -- would otherwise leave an example's site cached behind a real role's
    # first call, and a credential-shaped value in the environment.
    bind(None)
    _sites.clear()
    for name, was_value in was_environment.items():
        if was_value is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = was_value

    if failures:
        print(f"\n{failures} assertion(s) did not hold.")
    return 1 if failures else 0


# ⛔ An entry point, so that running this file is not a run that asserts nothing.
# `adapter_suites.py` is still the one command the host mirrors; what this closes
# is the shape measured while reviewing this change -- a plant aimed at a suite
# module invoked as a script reported green because the module exited zero without
# running a single assertion, which reads exactly like a held mechanism.
if __name__ == "__main__":
    sys.exit(self_test())
