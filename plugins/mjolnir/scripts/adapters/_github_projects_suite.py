#!/usr/bin/env python3
"""The board implementation's suite: the shapes it was measured against, as code.

⛔ **A module of its own rather than a mode of the implementation**, and the host
decided that: a single file carrying both reaches the code host with **no patch**,
and the gate that holds every added line to the deferral rule refuses a change it
cannot read. ⚠️ The name opens with `_` so that discovery skips it -- a module in
the port's `adapters/` package that names no kind is refused rather than skipped,
which is exactly right for an implementation and exactly wrong for a suite.

What it holds, and the one kind of plant it cannot carry, are recorded in
`docs/single-source-of-truth.md` § Beside the contract. Nothing here restates
them.

The implementation is imported by **name** for everything the cases call, and
through the **module** for the two seams they substitute: rebinding a name this
module imported would leave the implementation calling its own.
"""

from __future__ import annotations

import functools
import os
import re
import subprocess
import sys
from typing import Callable, Optional, Sequence, TypeVar, Union

_SUITE_SCRIPTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _SUITE_SCRIPTS not in sys.path:
    sys.path.append(_SUITE_SCRIPTS)

import config  # noqa: E402
import port  # noqa: E402
from config import Block, ConfigError, Value  # noqa: E402
from port import HostUnavailable  # noqa: E402

# ⚠️ Not `board`: a case below names a resolved board that, so the module alias
# has to be the thing under test rather than the thing it answers about.
from adapters import _code_host_dependency as relation  # noqa: E402
from adapters import github_projects as under_test  # noqa: E402
from adapters.github_projects import (  # noqa: E402
    ADAPTER,
    ADD_CARD,
    BOARD_QUERY,
    CLOSED_BY_QUERY,
    DATE,
    DELIBERATELY_ABSENT,
    ITEMS_QUERY,
    ITEM_QUERY,
    KIND,
    NOT_FOUND,
    NUMBER,
    SET_DATE,
    SET_NUMBER,
    SET_OPTION,
    SET_TEXT,
    SINGLE_SELECT,
    STATUS_FIELD_NAME,
    VALUE_FACTS,
    TEXT,
    WRITABLE,
    WRITES,
    _SCRIPTS,
    _board,
    _boards,
    _paged,
    _status_field,
    _whole,
    advance_on_merge,
    assign,
    bind,
    comment,
    create_item,
    index_fields,
    item_number,
    link_dependency,
    link_for_close,
    matches,
    read_blockers,
    read_item,
    read_vocabulary,
    search_items,
    set_field,
    set_labels,
    set_state,
    close_item,
    values_by_field,
    write_body,
)

# The id shapes this host hands out for a board, its fields, its cards and a
# single-select option. ⛔ Carried here as a **grammar to forbid**, never as a
# value: the sweep in the self-test holds every shipped carrier to containing
# none of them, which is the mechanical half of `resolve: by_name`.
ID_SHAPES = (
    re.compile(r"\bPVT_[A-Za-z0-9_-]{6,}"),      # a project
    re.compile(r"\bPVTF_[A-Za-z0-9_-]{6,}"),     # a field
    re.compile(r"\bPVTSSF_[A-Za-z0-9_-]{6,}"),   # a single-select field
    re.compile(r"\bPVTI_[A-Za-z0-9_-]{6,}"),     # a card
    re.compile(r"(?<![0-9a-zA-Z])[0-9a-f]{8}(?![0-9a-zA-Z])"),  # an option id
)

# What the fake host answers a name with: a payload, or a function of the call
# that builds one. ⚠️ `Union` rather than `|`: an alias is evaluated at runtime.
Answer = Union[Value, Callable[[list[str]], Value]]
# A paged document's answer, built from the cursor it was asked after.
Page = Callable[[Optional[str]], Value]
Returned = TypeVar("Returned")


def _block_at(block: Block, *keys: str) -> Block:
    """The mapping nested under `keys`, itself and not a copy, for a case to edit.

    A step that is not a mapping raises, which is what the subscript it stands for
    did.
    """
    found: Value = block
    for key in keys:
        if not isinstance(found, dict):
            raise TypeError(f"`{key}` is asked of {found!r}, which is not a mapping")
        found = found[key]
    if not isinstance(found, dict):
        raise TypeError(f"{found!r} is not a mapping")
    return found


# --- self-test --------------------------------------------------------------
#
# The work item's acceptance check, run as code, and nothing that needs the live
# board: the ids resolved by name, a board past one page read whole, two fields
# out of one read, and every guard and ordering that could put a write on the
# wrong object. What the suite cannot answer is what the host does with a
# payload, which is the live run the work item's record carries.


def _example_configuration() -> config.Config:
    """The shipped example for this kind, as the fixture.

    ⛔ Named from `KIND` rather than spelled: this module is the one place a
    tracker's name belongs, and the example beside it is the configuration a
    project of this kind actually writes -- a hand-built fixture here would be a
    second statement of the same block, allowed to disagree with it.
    """
    path = os.path.join(config.EXAMPLES, f"{KIND}.yaml")
    with open(path, encoding="utf-8") as handle:
        return config.load_text(handle.read(), config.EXAMPLES)


# A board's fields as the host answers them, carrying the whole production shape
# -- the host-managed columns included, because a fixture holding only what the
# code reads is a fixture testing itself. The ids are this suite's own and
# resolve nowhere; what matters is that every id the code uses comes from here.
FIELD_NODES: list[Value] = [
    {"__typename": "ProjectV2Field", "id": "PVTF_title", "name": "Title", "dataType": "TITLE"},
    {
        "__typename": "ProjectV2Field",
        "id": "PVTF_assignees",
        "name": "Assignees",
        "dataType": "ASSIGNEES",
    },
    {
        "__typename": "ProjectV2SingleSelectField",
        "id": "PVTSSF_status",
        "name": "Status",
        "dataType": "SINGLE_SELECT",
        "options": [
            {"id": "aaaaaaa1", "name": "Todo"},
            {"id": "aaaaaaa2", "name": "In Progress"},
            {"id": "aaaaaaa3", "name": "Merged"},
            {"id": "aaaaaaa4", "name": "Done"},
        ],
    },
    {"__typename": "ProjectV2Field", "id": "PVTF_labels", "name": "Labels", "dataType": "LABELS"},
    {
        "__typename": "ProjectV2Field",
        "id": "PVTF_estimate",
        "name": "Estimate",
        "dataType": "NUMBER",
    },
    {"__typename": "ProjectV2Field", "id": "PVTF_due", "name": "Due", "dataType": "DATE"},
    {"__typename": "ProjectV2Field", "id": "PVTF_notes", "name": "Notes", "dataType": "TEXT"},
    {
        "__typename": "ProjectV2IterationField",
        "id": "PVTIF_sprint",
        "name": "Sprint",
        "dataType": "ITERATION",
        "configuration": {"iterations": [{"id": "iter-1", "title": "Sprint 1"}]},
    },
]


def _value_nodes(status: str | None = "Todo") -> list[Value]:
    """A card's field values, one of each type this module maps."""
    nodes: list[Value] = [
        {
            "__typename": "ProjectV2ItemFieldTextValue",
            "text": "a card",
            "field": {"name": "Title"},
        },
        {
            "__typename": "ProjectV2ItemFieldNumberValue",
            "number": 3.0,
            "field": {"name": "Estimate"},
        },
        {
            "__typename": "ProjectV2ItemFieldDateValue",
            "date": "2026-10-22",
            "field": {"name": "Due"},
        },
        {
            "__typename": "ProjectV2ItemFieldIterationValue",
            "title": "Sprint 1",
            "iterationId": "iter-1",
            "field": {"name": "Sprint"},
        },
        {
            "__typename": "ProjectV2ItemFieldUnknownValue",
            "field": {"name": "Something new"},
        },
    ]
    if status is not None:
        nodes.insert(
            0,
            {
                "__typename": "ProjectV2ItemFieldSingleSelectValue",
                "name": status,
                "optionId": "aaaaaaa1",
                "field": {"name": "Status"},
            },
        )
    return nodes


def _page_of(nodes: list[Value], *, more: bool = False, cursor: str | None = None) -> Block:
    return {
        "totalCount": len(nodes),
        "pageInfo": {"hasNextPage": more, "endCursor": cursor},
        "nodes": nodes,
    }


def _issue_payload(
    number: int = 7,
    *,
    typename: str = "Issue",
    status: str | None = "Todo",
    on_board: bool = True,
    project_number: int = 0,
    state: str = "OPEN",
) -> Block:
    """What `ITEM_QUERY` answers, in the shape the host answers it.

    ⛔ A pull request answers in the **same** shape with a different typename, and
    not as a stub. Measured on this suite itself: a thinner pull-request payload
    made every *wrote nothing against it* assertion pass for the wrong reason --
    with the guard deleted the call still failed, on a connection the stub did not
    carry, so four assertions about a write being refused were green against a
    missing fixture rather than against the guard.
    """
    cards: list[Value] = []
    if on_board:
        cards.append({
            "id": "PVTI_card",
            "isArchived": False,
            "project": {"number": project_number},
            "fieldValues": _page_of(_value_nodes(status)),
        })
    return {
        "repository": {
            "issueOrPullRequest": {
                "__typename": typename,
                "id": "I_issue",
                "number": number,
                "title": "an item",
                "body": "what it is",
                "state": state,
                "url": f"https://example.invalid/issues/{number}",
                "labels": _page_of([{"name": "port"}]),
                "assignees": _page_of([{"login": "somebody"}]),
                "projectItems": _page_of(cards),
            }
        }
    }


def _board_payload_for(fields_page: Block) -> Block:
    return {
        "repositoryOwner": {
            "__typename": "User",
            "projectV2": {"id": "PVT_board", "number": 0, "title": "a board", "fields": fields_page},
        }
    }


def _item_card(number: int, title: str, status: str = "Todo", kind: str = "Issue") -> Block:
    content: Block = {"__typename": kind, "title": title}
    if kind != "DraftIssue":
        content.update({
            "number": number,
            "state": "OPEN",
            "url": f"https://example.invalid/issues/{number}",
        })
    if kind == "Issue":
        content["labels"] = _page_of([{"name": "port"}])
    return {
        "id": f"PVTI_{number}",
        "isArchived": False,
        "type": "ISSUE" if kind == "Issue" else kind.upper(),
        "content": content,
        "fieldValues": _page_of(_value_nodes(status)),
    }


def _dependencies_page(entries: list[tuple[int, str, str, str | None]]) -> list[Value]:
    """The host's own answer for the dependencies endpoint: plain issue objects.

    ⚠️ A different shape from everything else this fake answers, and that is the
    fact rather than an inconsistency: the board is the query interface and the
    relation is REST, so the two halves of a dependency are read off two
    interfaces.

    ⛔ **Every entry carries its repository address**, because that is the half a
    bare number loses: a relation is recordable across repositories, a board draws
    its cards from more than one, and the wrong `#13` answers perfectly. A fixture
    that left it out would let an implementation assuming the configured
    repository read as correct.

    ⛔ **And every entry carries the host's own reason for its state**, which is
    the half a closed state loses: an item abandoned rather than finished is
    closed, and § 5's bar is what the dependency produced. A fixture whose closed
    entries were all finished would let an implementation dropping the reason read
    as correct -- measured on this repository's own backlog, which holds items
    closed that way.
    """
    return [
        {
            "number": number,
            "state": state,
            "state_reason": reason,
            "title": f"a recorded blocker, #{number}",
            "html_url": f"https://example.invalid/{repo}/issues/{number}",
            "repository_url": f"https://api.example.invalid/repos/{repo}",
        }
        for number, state, repo, reason in entries
    ]


def _asked_for(args: list[str], default: int = 7) -> int:
    """The item number a call carried, read off the call itself.

    The client passes a typed variable as `number=11`, so this is what lets the
    fake answer for the object that was asked for rather than for one constant.
    """
    for part in args:
        if part.startswith("number="):
            return int(part.split("=", 1)[1])
    return default


def _default_answers() -> dict[str, Answer]:
    """An answer for every call this module can make.

    ⛔ **A fake answers everything the host would**, and a case states only what
    it wants to differ. Measured on this suite: fakes that carried just the calls
    the passing path makes turned two deliberate breaks into a traceback inside
    the operation -- so an assertion about *what was called* died before it could
    report, and both cases read as green. A fake that refuses an unexpected call
    cannot tell a behaviour that moved from a fixture that is thin.
    """
    return {
        "Board": _board_payload_for(_page_of(FIELD_NODES)),
        # ⛔ Answers for the number that was **asked for**, not one canned number
        # for every ask. ⚠️ Measured: while it answered a fixed number, an
        # implementation that read a number back off this answer and used it
        # addressed that one instead — so a case about which object a call
        # addresses was asserting the fixture's constant. A case that wants a
        # particular item still overrides this key.
        "Item": lambda args: _issue_payload(_asked_for(args)),
        "Items": {"repositoryOwner": {"projectV2": {"items": _page_of([])}}},
        # Prefix-matched across the four documents a value is written through,
        # which all answer in the same shape.
        "Set": {"updateProjectV2ItemFieldValue": {"projectV2Item": {"id": "PVTI_card"}}},
        "AddCard": {"addProjectV2ItemById": {"item": {"id": "PVTI_card"}}},
        "ClosedBy": {
            "repository": {
                "issue": {"state": "OPEN", "closedByPullRequestsReferences": _page_of([])}
            }
        },
        "issue create": "https://example.invalid/issues/31",
        "issue comment": "",
        "issue edit": "",
        # ⚠️ Named by the **paging flag** rather than by the path, because
        # `args[:2]` is what this fake reads and the path is the third word --
        # so the two paged REST reads in the module share one name, and the answer
        # is told apart by the path it was asked at.
        #
        # ⚠️ **Its position among the keys is not load-bearing**, and the first
        # form of this comment claimed it was: `_answer_for` tries every exact
        # match across both tables before any prefix, this name is exactly what
        # `_name` returns for the paged call, and it is a prefix of nothing else.
        # Reproduced by moving it after `api` and watching the suite stay green --
        # a comment asserting an ordering nothing depends on is the restated-fact
        # class one layer down.
        "api --paginate": lambda args: (
            [] if "/comments?" in args[-1] else _dependencies_page([])
        ),
        # Prefix-matched: the dependency lookup addresses one issue by path, and
        # the relation itself is posted with `--method`.
        "api": 4321,
    }


class _Host:
    """A transport that answers as the host does, and records what was asked.

    ⛔ A fake rather than a mock: it answers by **what was asked for** -- the
    operation name in a GraphQL document, or the subcommand of a client call --
    rather than by the order this module happens to call in, so a refactor that
    reorders calls does not redden it and a call that moves to the wrong object
    does.

    A name is matched exactly, then by prefix, then against the default answers
    above; what a case passes in `answers` is what it wants to differ from the
    host answering normally.
    """

    def __init__(self, answers: dict[str, Answer], *, pages: dict[str, Page] | None = None) -> None:
        self.answers = answers
        self.pages = pages or {}
        self.defaults = _default_answers()
        self.calls: list[str] = []
        self.sent: list[list[str]] = []

    def _answer_for(self, name: str) -> Answer:
        # ⛔ Every exact match first, across both tables, and only then a prefix
        # one. ⚠️ Measured on this fake rather than on the module: the document
        # names are `Item` and `Items`, so a case overriding `Item` had its
        # override answer a call for `Items` by prefix -- the item payload where a
        # page of cards belongs, silently, in the one direction a case cannot see.
        for table in (self.answers, self.defaults):
            if name in table:
                return table[name]
        for table in (self.answers, self.defaults):
            for key, answer in table.items():
                if name.startswith(key):
                    return answer
        raise HostUnavailable(
            f"this suite's host was asked for `{name}`, which it has no answer for"
        )

    # A document's operation name, which is what this fake answers by. ⚠️ Read
    # with a pattern rather than by splitting the string: the documents are
    # written starting on their own line, so a split on the first bracket
    # carried the newline and the keyword into the name.
    OPERATION = re.compile(r"\b(?:query|mutation)\s+(?P<name>[A-Za-z][A-Za-z0-9_]*)")

    def _name(self, args: list[str]) -> str:
        if args[:2] == ["api", "graphql"]:
            document = next(part for part in args if part.startswith("query="))
            found = self.OPERATION.search(document)
            if not found:
                raise AssertionError(f"this suite's host cannot name {document[:40]!r}")
            return found.group("name")
        return " ".join(args[:2])

    def __call__(self, args: list[str], parse: bool = True) -> Value:
        name = self._name(args)
        self.calls.append(name)
        # ⚠️ The whole call beside the name it answers by. The name is
        # `args[:2]`, which is the right key for a fake that must not care about
        # argument order -- and it loses a path that sits behind a flag, so a
        # write's own address is unassertable from `calls` alone. Measured: the
        # relation is posted with `--method` in front of its path, so every
        # dependency write read as the same call.
        self.sent.append(list(args))
        after = next(
            (part.split("=", 1)[1] for part in args if part.startswith("after=")), None
        )
        if name in self.pages:
            return self._envelope(self.pages[name](after))
        answer = self._answer_for(name)
        return self._envelope(answer(args) if callable(answer) else answer)

    @staticmethod
    def _envelope(answer: Value) -> Value:
        """The host's own wrapper around a GraphQL answer.

        ⚠️ Added here rather than written into every fixture: the client hands
        back `{"data": ...}`, and a fake that answered the inner half would be a
        fake of something no host returns -- the arm that reads an `errors` array
        would then be unreachable. A fixture that states the whole envelope is
        passed through, which is how the error case states both halves.
        """
        if isinstance(answer, dict) and ("data" in answer or "errors" in answer):
            return answer
        if isinstance(answer, dict):
            return {"data": answer}
        return answer


def _carrier_texts() -> list[str]:
    """Every shipped carrier's text, for the sweep the first acceptance item asks.

    A carrier is a skill, a command or a hook (§ 7), and what this sweeps is the
    text a role reads -- the place the measured id tables were pasted into. ⚠️ The
    roots are matched by shape rather than listed, which is the grammar the gate in
    `tools/` already reads carrier roots with.
    """
    root = os.path.dirname(os.path.dirname(os.path.dirname(_SCRIPTS)))
    found: list[str] = []
    for base, directories, names in os.walk(root):
        if ".git" in base.split(os.sep):
            directories[:] = [name for name in directories if name != ".git"]
            continue
        parts = base.split(os.sep)
        if not any(part in ("skills", "commands", "hooks") for part in parts):
            continue
        for name in names:
            if name.endswith((".md", ".sh", ".json", ".yaml", ".yml")):
                found.append(os.path.join(base, name))
    return found


def names_an_id(text: str) -> list[str]:
    """Every board id shape the text carries, in the spellings the host hands out."""
    return [match.group(0) for shape in ID_SHAPES for match in shape.finditer(text)]


def self_test() -> int:
    failures = 0

    def check(label: str, condition: bool, detail: str = "") -> None:
        nonlocal failures
        if condition:
            print(f"  ok    {label}")
        else:
            failures += 1
            print(f"  FAIL  {label}{': ' + detail if detail else ''}")

    # ⛔ Both helpers catch **everything**, each reporting the other outcomes as
    # themselves rather than letting them out. A deliberate break that made an
    # operation raise the other kind of exception killed the run on a traceback
    # where a verdict belongs -- the same defect the port's own suite records one
    # file over, and the reason this gate must always print a count.
    def refused(call: Callable[[], object]) -> str | None:
        """The key a call refuses on, or None where it returns instead."""
        try:
            call()
        except ConfigError as error:
            return error.key
        except Exception as error:
            return f"<{type(error).__name__}: {error}>"
        return None

    def unavailable(call: Callable[[], object]) -> str | None:
        """The host failure a call reports, or None where it returns instead."""
        try:
            call()
        except HostUnavailable as error:
            return str(error)
        except Exception as error:
            return f"<{type(error).__name__}: {error}>"
        return None

    def at(mapping: Value, *keys: str) -> Value:
        """One nested value out of an answer, or None where any step is absent.

        ⛔ **Because a subscript inside an assertion raises where the comparison
        is written.** The regression these rows exist to catch is a shaping that
        stops producing a key, so the direct form ends the run on a `KeyError`
        exactly when the mechanism breaks -- a traceback where a verdict belongs,
        which is the one shape this gate must never take. ⚠️ The sibling suite's
        rows were corrected for this and these were left.
        """
        found = mapping
        for key in keys:
            if not isinstance(found, dict):
                return None
            found = found.get(key)
        return found

    def ran(call: Callable[[], Returned]) -> Returned | Block:
        """A call expected to go through, with any exception reported as a value.

        The cases below assert on *what was called*; an operation that raised
        where it should not have is a FAIL in the assertion that reads the calls,
        and must not be a traceback that stops the count.
        """
        try:
            return call()
        except Exception as error:
            raised: Block = {"<raised>": f"{type(error).__name__}: {error}"}
            return raised

    def with_host(
        host: Callable[[list[str], bool], Value], call: Callable[[], Returned]
    ) -> Returned | Block:
        """Run one call against a substituted transport, restoring it after.

        ⛔ Through `ran`, so a case whose operation raises reports in the
        assertion that reads it rather than ending the run. The two helpers above
        catch first where a case is *about* a refusal, so nothing is hidden: what
        this adds is a verdict for the case that was not expecting one.
        """
        was = under_test.TRANSPORT
        under_test.TRANSPORT = host
        try:
            return ran(call)
        finally:
            under_test.TRANSPORT = was

    def with_client(
        answered: str | type[BaseException], call: Callable[[], Returned]
    ) -> Returned:
        """One level deeper than `with_host`, for the client's own refusals.

        ⛔ **Because the seam's depth decides what it can test.** `with_host`
        substitutes the transport, which hands back values already parsed — so
        every refusal the client function raises for itself is above the fake
        and none of them is ever executed: `gh` absent, a timeout, a non-zero
        exit, an empty body, a body that is not one JSON document. The sibling
        kind's suite has this seam for exactly these five, and this one did not.

        `answered` is what the client prints, or an exception class to raise.
        """
        # ⚠️ This suite's own `subprocess`, which is the module object the
        # implementation imported: an attribute it does not export is not typed.
        was = subprocess

        class _Answered:
            stdout = answered if isinstance(answered, str) else ""
            stderr = "a reason the host gave"
            returncode = 0

        class _Client:
            TimeoutExpired = was.TimeoutExpired
            CalledProcessError = was.CalledProcessError

            @staticmethod
            def run(*arguments: object, **keywords: object) -> _Answered:
                if isinstance(answered, str):
                    return _Answered()
                if answered is was.TimeoutExpired:
                    raise was.TimeoutExpired(cmd="gh", timeout=60)
                if answered is was.CalledProcessError:
                    raise was.CalledProcessError(
                        returncode=1, cmd="gh", stderr="a reason the host gave")
                raise answered()

        # ⚠️ Through `setattr`: a class standing in for a module is not that module.
        setattr(under_test, "subprocess", _Client)
        try:
            return call()
        finally:
            setattr(under_test, "subprocess", was)

    # The fixture configuration, and the registry entry this module is.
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
    _boards.clear()

    # --- the operation list, against the surface the port reads -------------
    # --- what a merge will close ---------------------------------------------
    #
    # The shaping is shared and the sibling kind's suite holds it; what is held
    # here is that this kind's own transport reaches it.
    closing = with_host(
        _Host({"ClosingList": {"repository": {
            "defaultBranchRef": {"name": "main"},
            "pullRequest": {
                "baseRefName": "main", "body": "This does not close #34.",
                "closingIssuesReferences": {"pageInfo": {"hasNextPage": False}, "nodes": [
                    {"number": 34, "repository": {"nameWithOwner": under_test._repo()}}]},
                "commits": {"pageInfo": {"hasNextPage": False}, "nodes": [
                    {"commit": {"oid": "abc1234", "message": "Fixes #35"}}]},
            },
        }}}),
        lambda: under_test.read_closing_list("9", "Closes #36"),
    )
    check(
        "the closing list is the host's, with every text that closes beside it",
        at(closing, "listed") == ["34"]
        and [(at(one, "item"), at(one, "where"))
             for one in config.as_list(at(closing, "mentions"))]
        == [("34", "body"), ("35", "commit"), ("36", "landing")],
        f"answered {closing!r}",
    )

    # --- the vocabularies this board states, before a configuration ---------
    #
    # ⛔ The decision this tracker makes that no other does: the statuses are
    # **unestablished** rather than read, because which field carries status is a
    # project's statement and a board may hold several single-select columns. A
    # reading that picked one would write a column nobody named into a
    # configuration, and every move after it would land somewhere else.
    _boards.clear()
    vocabulary = config.as_block(with_host(_Host({}), read_vocabulary))
    columns = config.as_block(vocabulary.get("status_fields"))
    statuses = config.as_block(vocabulary.get("statuses"))
    check(
        "every single-select column is published, with its own options",
        columns.get("answer") == port.VOCABULARY_READ
        and columns.get("values") == ["Status"]
        and config.as_block(columns.get("options")).get("Status")
        == ["Done", "In Progress", "Merged", "Todo"],
        f"answered {columns!r}",
    )
    check(
        "the status words are unestablished, the field being this project's to name",
        statuses.get("answer") == port.VOCABULARY_UNESTABLISHED
        and statuses.get("values") is None,
        f"answered {statuses!r}",
    )
    check(
        "and the labels are unestablished too, a board spanning repositories",
        config.as_block(vocabulary.get("labels")).get("answer")
        == port.VOCABULARY_UNESTABLISHED,
        f"answered {vocabulary.get('labels')!r}",
    )
    _boards.clear()
    # ⚠️ A plain raising transport rather than an answer of the fake's: the fake
    # envelopes whatever it is given as a host answer, so an exception handed to
    # it arrives as a payload and is subscripted rather than raised. Measured
    # here -- the first form of this case reported a `TypeError` where it wanted
    # an unreachable host.
    def unreachable(_args: list[str], parse: bool = True) -> Value:
        raise HostUnavailable("the host did not answer")

    vocabulary = config.as_block(with_host(unreachable, read_vocabulary))
    check(
        "a board that could not be read leaves every vocabulary unestablished",
        all(
            config.as_block(vocabulary.get(name)).get("answer")
            == port.VOCABULARY_UNESTABLISHED
            for name in ("statuses", "status_fields", "labels", "types")
        ),
        f"answered {vocabulary!r}",
    )
    _boards.clear()

    stated = port.surface_operations()
    check(
        "every operation the surface states is implemented or deliberately absent",
        set(stated) - set(ADAPTER.operations) == set(DELIBERATELY_ABSENT),
        f"unimplemented and unaccounted for: "
        f"{sorted(set(stated) - set(ADAPTER.operations) - set(DELIBERATELY_ABSENT))}",
    )
    check(
        "and nothing is implemented that the surface does not state",
        not set(ADAPTER.operations) - set(stated),
        f"implements {sorted(set(ADAPTER.operations) - set(stated))}",
    )
    # ⚠️ Compared by the operations it declares rather than by identity: under
    # `--self-test` this module runs as `__main__` and discovery imports it a
    # second time as a package member, so the two `ADAPTER` objects are different
    # objects stating the same thing -- the caveat `adapters/__init__.py` records.
    discovered = port.Port(configuration).adapter
    check(
        "the port resolves an implementation of this kind, declaring these operations",
        discovered is not None
        and discovered is not port.UNCONFIGURED
        and sorted(discovered.operations) == sorted(ADAPTER.operations),
        f"resolved {discovered!r}",
    )

    # --- ids resolved by name, in one place ---------------------------------
    # ⚠️ Held as a plain mapping of values, which a field's block is one of.
    fields: Block = dict(index_fields(FIELD_NODES))
    check(
        "a field's id is the one the board answered, resolved by its name",
        at(fields, "Status", "id") == "PVTSSF_status"
        and at(fields, "Status", "options", "In Progress") == "aaaaaaa2",
        f"resolved {fields.get('Status')!r}",
    )
    check(
        "and an iteration is resolved by its title, for the same reason",
        at(fields, "Sprint", "iterations") == {"Sprint 1": "iter-1"},
        f"resolved {at(fields, 'Sprint', 'iterations')!r}",
    )
    check(
        "a host-managed column keeps its type, so a write into it can be refused",
        at(fields, "Labels", "data_type") == "LABELS"
        and at(fields, "Estimate", "data_type") == NUMBER,
        f"resolved {at(fields, 'Labels', 'data_type')!r} and "
        f"{at(fields, 'Estimate', 'data_type')!r}",
    )

    # The sweep the first acceptance item asks for, with a plant per id shape so
    # that each spelling is asserted to redden rather than assumed to.
    carriers = _carrier_texts()
    check("the sweep for ids reaches at least one carrier text", bool(carriers))
    carrying = []
    for path in carriers:
        with open(path, encoding="utf-8") as handle:
            found = names_an_id(handle.read())
        if found:
            carrying.append((os.path.relpath(path, os.path.dirname(_SCRIPTS)), found[:3]))
    check("no shipped carrier names a board, field, card or option id", not carrying, f"{carrying}")
    for planted, what in (
        ("PVT_kwDOAbCdEf4AaBcD", "a project id"),
        ("PVTF_lADOAbCdEf4AaBcDzgAbCdEf", "a field id"),
        ("PVTSSF_lADOAbCdEf4AaBcDzgAbCdEf", "a single-select field id"),
        ("PVTI_lADOAbCdEf4AaBcDzgAbCdEf", "a card id"),
        ("47fc9ee4", "an option id"),
    ):
        text = f"| Status | In Progress | `{planted}` |\n"
        check(
            f"the sweep reddens on {what}",
            names_an_id(text) == [planted],
            f"found {names_an_id(text)!r}",
        )
    check(
        "and stays green on prose that merely talks about ids",
        not names_an_id(
            "The option id is read from the board by name, never written here, and "
            "a status word like Todo carries no id at all.\n"
        ),
    )

    # --- the client's own refusals, which only the deeper seam reaches -------
    #
    # ⛔ One per refusal `_subprocess_gh` raises for itself. ⚠️ Every one of these
    # was unreachable from this suite until the seam below it existed: the fake
    # transport answers with values already parsed, so the parse, the exit code
    # and the empty body never happened. Each is asserted to arrive as the
    # contract's own exception carrying the command, which is what makes a failed
    # call reproducible by hand rather than a traceback.
    for label, printed, expected in (
        ("`gh` is not on PATH", FileNotFoundError, "not on PATH"),
        ("the call timed out", subprocess.TimeoutExpired, "timed out"),
        ("the host answered non-zero", subprocess.CalledProcessError,
         "a reason the host gave"),
        ("an empty body where one was expected", "", "answered with nothing"),
        ("a body that is not one JSON document", "not a document", "not one JSON document"),
    ):
        reported: str | Block | None = with_client(
            printed,
            lambda: unavailable(lambda: under_test.TRANSPORT(["api", "x"], True)),
        )
        check(
            f"the client refuses {label}, naming the command",
            reported is not None and expected in reported and "gh api x" in reported,
            f"got {reported!r}",
        )
    unparsed = with_client(
        '  {"ok": 1}  ', lambda: ran(lambda: under_test.TRANSPORT(["api", "x"], False))
    )
    check(
        "and a call asking for no parse gets the text back, stripped",
        unparsed == '{"ok": 1}',
        f"got {unparsed!r}",
    )

    # --- a board past one page, read whole ----------------------------------
    pages = [
        _page_of([{"name": f"field {index}", "id": f"PVTF_{index}"}], more=True, cursor=f"c{index}")
        for index in range(3)
    ]
    pages.append(_page_of([{"name": "last", "id": "PVTF_last"}]))
    read = _paged(lambda cursor: pages[0 if cursor is None else int(cursor[1:]) + 1], what="pages")
    check(
        "a connection past one page is read whole, every page followed",
        len(read) == 4 and at(read[-1] if read else None, "name") == "last",
        f"read {len(read)} node(s)",
    )
    short = unavailable(
        lambda: _paged(lambda cursor: _page_of([{"name": "one"}], more=True), what="a short answer")
    )
    check(
        "a page claiming a successor and naming no cursor is refused, not returned short",
        short is not None and "refused rather than returned short" in short,
        f"got {short!r}",
    )
    repeated = unavailable(
        lambda: _paged(
            lambda cursor: _page_of([{"name": "one"}], more=True, cursor="same"),
            what="a repeated cursor",
        )
    )
    check(
        "a cursor the host repeats is refused rather than followed forever",
        repeated is not None and "already given" in repeated,
        f"got {repeated!r}",
    )
    # ⚠️ A cursor that is new every time, not one derived from the last: a
    # derived one repeated itself and this case reddened on the repeat guard
    # above instead of on the bound, which is a case believed and unexercised.
    forever: dict[str, int] = {"n": 0}

    def _never_ends(cursor: str | None, forever: dict[str, int] = forever) -> Block:
        forever["n"] += 1
        return _page_of([{"name": "one"}], more=True, cursor=f"c{forever['n']}")

    endless = unavailable(lambda: _paged(_never_ends, what="an endless cursor"))
    check(
        "and a cursor that never ends is bounded rather than spun on",
        endless is not None and "past any real board" in endless,
        f"got {endless!r}",
    )
    truncated = unavailable(
        lambda: _whole(_page_of([{"name": "one"}], more=True), "a nested list")
    )
    check(
        "a nested list the host says it has more of is refused, never truncated",
        truncated is not None and "refused rather than returned short" in truncated,
        f"got {truncated!r}",
    )

    # The board read as an operation does it, across two pages, through the seam.
    board_pages: dict[str, Page] = {
        "Board": lambda after: _board_payload_for(
            _page_of(FIELD_NODES[:4], more=True, cursor="page-2")
            if after is None
            else _page_of(FIELD_NODES[4:])
        )
    }
    _boards.clear()
    counting = _Host({}, pages=board_pages)
    board = with_host(counting, lambda: _board())
    check(
        "the board's own fields are read across pages and keyed by name",
        set(config.as_block(board["fields"])) == {at(node, "name") for node in FIELD_NODES},
        f"read {sorted(config.as_block(board['fields']))}",
    )
    check(
        "and page one is asked for once, not again to get at the fields inside it",
        counting.calls == ["Board", "Board"],
        f"called {counting.calls}",
    )
    _boards.clear()
    cached = _Host({}, pages=board_pages)
    with_host(cached, lambda: (_board(), _board(), _board()))
    check(
        "a board resolved once is not resolved again for the same address",
        cached.calls == ["Board", "Board"],
        f"called {cached.calls}",
    )

    # --- two fields out of one read -----------------------------------------
    values = values_by_field(_value_nodes())
    check(
        "two fields come back from one read, keyed by their own names",
        at(values, "Status") == "Todo" and at(values, "Estimate") == 3.0
        and at(values, "Due") == "2026-10-22",
        f"read {values!r}",
    )
    check(
        "every value type this module maps is read, the iteration included",
        at(values, "Title") == "a card" and at(values, "Sprint") == "Sprint 1",
        f"read {values!r}",
    )
    check(
        "a value type nobody mapped is carried as unmapped rather than as absent",
        at(values, "Something new") == {"unmapped": "ProjectV2ItemFieldUnknownValue"},
        f"read {values.get('Something new')!r}",
    )
    documents = [
        BOARD_QUERY, ITEM_QUERY, ITEMS_QUERY, CLOSED_BY_QUERY, ADD_CARD,
        under_test.MILESTONES_QUERY, under_test.MILESTONE_ITEMS_QUERY,
        SET_OPTION, SET_TEXT, SET_NUMBER, SET_DATE,
    ]
    check(
        "no query asks for a field by name, which is the shape the host refuses twice over",
        not any("fieldValueByName" in document for document in documents),
    )
    # ⛔ One statement of the value selection, formatted into both queries that
    # read values. A second copy is the class this change's own review reads a
    # diff for: the copy that drifts is whichever query nobody was looking at, and
    # a value type added to one and missing from the other reads as a column with
    # no value rather than as an omission.
    check(
        "the value selection is stated once and used by every query that reads values",
        VALUE_FACTS in ITEM_QUERY
        and VALUE_FACTS in ITEMS_QUERY
        and VALUE_FACTS in under_test.MILESTONE_ITEMS_QUERY
        and under_test.MILESTONE_ITEMS_QUERY.count("fragment valueFacts") == 1
        and ITEM_QUERY.count("fragment valueFacts") == 1
        and ITEMS_QUERY.count("fragment valueFacts") == 1,
        f"{ITEM_QUERY.count('fragment valueFacts')} and "
        f"{ITEMS_QUERY.count('fragment valueFacts')} copies",
    )
    # And the fake's own shadowing rule, which is about this suite rather than the
    # module: `Item` is a prefix of `Items`.
    shadowing = _Host({"Item": {"marker": "the override"}})
    check(
        "an override for one document does not answer a call for another it prefixes",
        shadowing._answer_for("Items") is not shadowing.answers.get("Item")
        and shadowing._answer_for("Item") is shadowing.answers.get("Item"),
        f"answered {shadowing._answer_for('Items')!r}",
    )
    check(
        "a value that can travel as a variable does, rather than as the input object "
        "the host refuses",
        all(
            f"${variable}:" in document and "ProjectV2FieldValue" not in document
            for kind, (document, variable) in WRITES.items()
            if variable is not None
        ),
    )
    number_document, number_variable = WRITES[NUMBER]
    check(
        "and the one that cannot carries no variable, taking the value into its document",
        number_variable is None and "value:{number:%(number)s}" in number_document,
        f"built {number_document.strip().splitlines()[-5:]!r}",
    )
    # ⛔ The two refusals a number column states, asked of the shaping rather than
    # of the write: the value is formatted into a request, so a word the host would
    # read as a syntax error must be refused before anything is built -- and the
    # refusal names the column, which the write itself could not.
    for value, what in ((float("inf"), "a value that is not finite"), ("three", "a word")):
        reported = refused(
            functools.partial(under_test._as_number, value, key="tracker.project.field.Estimate")
        )
        check(
            f"{what} handed to a number column is refused, naming the column",
            reported == "tracker.project.field.Estimate",
            f"reported {reported!r}",
        )
    reported = refused(
        lambda: under_test._as_date("tomorrow", key="tracker.project.field.Due")
    )
    check(
        "and a date that is not the host's own form is refused, naming the column",
        reported == "tracker.project.field.Due",
        f"reported {reported!r}",
    )
    check(
        "while the form the host takes is passed through",
        under_test._as_date("2026-10-23", key="k") == "2026-10-23",
    )
    # ⛔ A float variable is refused before any call. The client has no typed form
    # for one -- measured against the live host -- so a caller reaching here would
    # otherwise get the host's refusal for a reason nothing in the module explains.
    silent_host = _Host({})
    reported = with_host(
        silent_host,
        lambda: refused(lambda: under_test._graphql("query X { x }", thing=1.5)),
    )
    check(
        "a float handed in as a variable is refused, naming the operation, before any call",
        reported == "tracker.operations.thing" and silent_host.calls == [],
        f"reported {reported!r} after {silent_host.calls}",
    )
    check(
        "and every type this module calls writable has something to write it",
        set(WRITES) == set(WRITABLE),
        f"writes {sorted(WRITES)} of {sorted(WRITABLE)}",
    )

    # --- the guard, and what must not have happened -------------------------
    _boards.clear()
    for typename in ("PullRequest",):
        host = _Host({"Item": _issue_payload(11, typename=typename)})
        reported = with_host(host, lambda: unavailable(lambda: read_item(11)))
        check(
            f"a number naming a {typename} is refused, naming what it is",
            reported is not None and typename in reported,
            f"got {reported!r}",
        )
        for operation, call in (
            ("comment", lambda: comment(11, "a note")),
            # ⚠️ A set that **differs** from the fixture's labels. Asking for the
            # labels it already carries made this case pass on the operation's
            # own short-circuit rather than on the guard -- measured by deleting
            # the guard and watching this one assertion stay green.
            ("set_labels", lambda: set_labels(11, ["infra"])),
            ("write_body", lambda: write_body(11, "a new body", "what it is")),
            ("assign", lambda: assign(11)),
            ("link_dependency", lambda: link_dependency(11, 12)),
        ):
            host = _Host({"Item": _issue_payload(11, typename=typename)})
            with_host(host, lambda: unavailable(call))
            check(
                f"and `{operation}` wrote nothing against it -- the refusal lands "
                "before the write",
                host.calls == ["Item"],
                f"called {host.calls}",
            )

    # `write_body`: the body of the issue behind the card, where it is still the one read.
    def replacing(held: str, before: str, stores: str | None = None) -> tuple[str, list[list[str]]]:
        """What the write came to, and the edits it made over a host holding `held`."""
        body = {"held": held}

        def shown(args: list[str]) -> Value:
            payload = _issue_payload(_asked_for(args))
            _block_at(payload, "repository", "issueOrPullRequest")["body"] = body["held"]
            return payload

        def stored(args: list[str]) -> Value:
            body["held"] = args[args.index("--body") + 1] if stores is None else stores
            return ""

        _boards.clear()
        host = _Host({"Item": shown, "issue edit": stored})
        answer = with_host(host, lambda: ran(lambda: write_body("011", "a new body", before)))
        said = answer.get("<raised>") if isinstance(answer, dict) else None
        came = str(at(answer, "body")) if said is None else str(said).split(":", 1)[0]
        return came, [args for args in host.sent if args[:2] == ["issue", "edit"]]

    came, edits = replacing("what it says\r\n", "what it says")
    check(
        "`write_body` replaces the body that was read, on the host's own number, and reads it back",
        came == "a new body" and [args[2] for args in edits] == ["11"], f"{came!r} after {edits!r}")
    came, edits = replacing("what somebody wrote since", "what it says")
    check("⛔ a body edited since it was read is refused, with no write call",
          came == "ChangedSince" and not edits, f"{came!r} after {edits!r}")
    came, edits = replacing("a new body", "what it says")
    check("a body already equal to the new one is written nowhere",
          came == "a new body" and not edits, f"{came!r} after {edits!r}")
    came, edits = replacing("what it says", "what it says", stores="what it says")
    check("a write the host does not show on the read-back is a failed call",
          came == "HostUnavailable" and bool(edits), f"{came!r} after {edits!r}")

    # ⛔ And every write addresses the number the host answered with rather than
    # the argument's spelling. ⚠️ Asked with a **zero-padded** decimal, which is
    # the observable shape: the guard accepts it and normalises it, while `str()`
    # of the argument and of the host's integer differ -- with an unpadded
    # argument the two render identically and a case cannot tell the mechanism
    # from its absence.
    # ⛔ One per write, because each builds its own call and the rule is per call,
    # and ⚠️ **each row names the call it must have made**: these read the item
    # first, so an assertion satisfied by *some* clean call would be satisfied by
    # the read and say nothing about the write it is here for.
    for operation, call, mark in (
        ("assign", lambda: assign("011"), "--add-assignee"),
        ("comment", lambda: comment("011", "a note"), "--body"),
        ("set_labels", lambda: set_labels("011", ["infra"]), "--add-label"),
        ("link_dependency", lambda: link_dependency("011", 12), "dependencies/blocked_by"),
    ):
        _boards.clear()
        padded = _Host({
            "Board": _board_payload_for(_page_of(FIELD_NODES)),
            "Item": _issue_payload(11),
        })
        with_host(padded, call)
        written = [args for args in padded.sent
                   if any(mark in str(arg) for arg in args)]
        # ⛔ The number per **argument**, not as a substring of the whole vector:
        # over the repr, `11` inside an unrelated argument satisfies a call that
        # carries no item number at all.
        addressed_by = [
            args for args in written
            if any(str(arg) in ("11", "#11") or "/11/" in str(arg)
                   or str(arg).endswith("/11") for arg in args)
        ]
        check(
            f"`{operation}` addresses the host's own number, not the argument's spelling",
            bool(written) and addressed_by == written
            and all("011" not in str(args) for args in written),
            f"sent {[args for args in written]!r}",
        )

    # ⛔ § 10's take-over: `replace` takes the assignee the read found off in the
    # same edit, and without it nobody is removed.
    for replace, wanted in ((False, None), (True, "somebody")):
        _boards.clear()
        taking = _Host({
            "Board": _board_payload_for(_page_of(FIELD_NODES)),
            "Item": _issue_payload(11),
        })
        with_host(taking, lambda: assign(11, "@me", replace=replace))
        edits = [args for args in taking.sent if "--add-assignee" in args]
        removed = [
            args[args.index("--remove-assignee") + 1] for args in edits
            if "--remove-assignee" in args
        ]
        check(
            "⛔ a replacement removes the assignee the read found, in the same edit" if replace
            else "⛔ an assignment that is not a replacement removes nobody",
            len(edits) == 1 and removed == ([wanted] if wanted else []),
            f"sent {edits!r}",
        )
    # ⚠️ This fake wraps every object in a GraphQL envelope, which a REST answer
    # does not carry; an answer already holding a `data` key passes through whole.
    me = with_host(_Host({"api user": {"data": None, "login": "me"}}), under_test.read_identity)
    check("`read_identity` answers the login in an assignee's shape", me == {"login": "me"},
          f"got {me!r}")

    # ⛔ The answer's own number, which this kind had no guard on: the sibling
    # kind's, for its reason. ⚠️ One per shape the guard holds, the bool because
    # it is an `int` and passed a type test while naming no item.
    # ⚠️ And the two a host counting from one cannot mean, for the sibling kind's
    # reason: `0` and a negative name no item, and either shaped into this item's
    # identifier reaches every path and every write composed from it.
    for label, planted_number in (
        ("carrying no number", None),
        ("answering `true` for one", True),
        ("answering zero", 0),
        ("answering below zero", -13),
    ):
        _boards.clear()
        numberless = _issue_payload(7)
        if planted_number is None:
            del _block_at(numberless, "repository", "issueOrPullRequest")["number"]
        else:
            _block_at(numberless, "repository", "issueOrPullRequest")["number"] = planted_number
        reported = with_host(
            _Host({"Board": _board_payload_for(_page_of(FIELD_NODES)), "Item": numberless}),
            lambda: unavailable(lambda: read_item(7)),
        )
        check(
            f"an answer {label} is a failed call, not a subscript on nothing",
            reported is not None and "no number" in reported,
            f"got {reported!r}",
        )
    # ⛔ Every shape the port passes, which is text. ⚠️ Through `ran`, so a shape
    # that raises reddens a line rather than killing the run. The non-ASCII
    # decimal digit is the one `isdecimal` admits and the host does not resolve,
    # so normalising is what makes the reference below one the host can read.
    read_shapes = [
        ran(functools.partial(item_number, handed))
        for handed in (12, "12", "  12  ", "١١", {"number": 13})
    ]
    check(
        "the identifier operation reads a number out of every shape the port passes",
        read_shapes == [12, 12, 12, 11, 13],
        f"read {read_shapes!r}",
    )
    # ⛔ One per shape that carries no number this can read, the arm each falls
    # out of being its own, for the reason the sibling kind's suite states.
    refusals = {
        label: refused(functools.partial(item_number, handed))
        for label, handed in (
            ("text that is no number", "not-a-number"),
            ("a mapping with no `number`", {}),
            ("a mapping whose `number` is a word", {"number": "abc"}),
            ("a bool", True),
            ("a value of another shape", 3.0),
            ("zero", 0),
            ("a negative", -13),
            ("a mapping carrying zero", {"number": 0}),
            ("text carrying a negative", "-13"),
        )
    }
    check(
        "every shape carrying no readable number is refused, naming the operation",
        set(refusals.values()) == {"tracker.operations.item_number"},
        f"reported {refusals!r}",
    )
    composed = [ran(functools.partial(link_for_close, handed))
                for handed in (14, "١١")]
    check(
        "the closing reference carries a number the host can resolve, not the argument",
        composed == ["Closes #14", "Closes #11"],
        f"composed {composed!r}",
    )
    check(
        "and names itself where what it was handed carries no number",
        refused(lambda: link_for_close("not-a-number")) == "tracker.operations.link_for_close",
        f"reported {refused(lambda: link_for_close('not-a-number'))!r}",
    )

    silent = _Host({})
    with_host(silent, lambda: (item_number(12), link_for_close(12)))
    check("without making a host call", silent.calls == [], f"called {silent.calls}")

    # --- `link_dependency`: which object each half of the write addresses -----
    #
    # ⛔ The two halves run opposite ways and nothing held them for this kind: the
    # id is looked up on the **blocker** and the relation is posted on the
    # **blocked** item. Swap them and the call still succeeds, recording a real
    # relation the wrong way round — and the readiness gate reading it then starts
    # the item that is actually blocked. ⚠️ Asserted off the calls as sent rather
    # than off the names, because the posted path sits behind a flag.
    _boards.clear()
    own_repo = str(configuration.get("host.repo") or "")
    relating = _Host({})
    with_host(relating, lambda: link_dependency(11, 12))
    posted = [args for args in relating.sent if args[:1] == ["api"] and "--method" in args]
    looked_up = [
        args for args in relating.sent if args[:1] == ["api"] and "--jq" in args
    ]
    check(
        "the relation is posted on the blocked item and the id read off the blocker",
        len(posted) == 1 and len(looked_up) == 1
        and relation.blocked_by_path(own_repo, 11) in posted[0]
        and relation.issue_path(own_repo, 12) in looked_up[0],
        f"posted {posted!r} after looking up {looked_up!r}",
    )

    # --- `read_comments`: the shaping is the sibling suite's to hold --------
    _boards.clear()
    conversing = _Host({"api --paginate": [{
        "id": 1, "user": {"login": "a-writer"}, "body": "a decision",
        "created_at": "2026-10-01T00:00:00Z", "updated_at": "2026-10-01T00:00:00Z",
        "html_url": "https://example.invalid/c/1",
    }]})
    answered = with_host(conversing, lambda: under_test.read_comments("011"))
    check(
        "this kind's own read of the comments reaches the shared shaping, every page",
        answered.get("number") == 11
        and [(at(c, "author"), at(c, "body")) for c in config.as_list(answered.get("comments"))]
        == [("a-writer", "a decision")]
        and conversing.sent[-1]
        == ["api", "--paginate", f"repos/{own_repo}/issues/11/comments?per_page=100"],
        f"answered {answered!r} after {conversing.sent!r}",
    )
    guarded = _Host({"Item": _issue_payload(11, typename="PullRequest")})
    with_host(guarded, lambda: unavailable(lambda: under_test.read_comments(11)))
    check("and a pull request's conversation is not read as an item's",
          guarded.calls == ["Item"], f"called {guarded.calls!r}")

    # --- `read_blockers`: the source the readiness gate's blocker check has ---
    #
    # ⛔ The relation is a fact about the issues and not about the card, so this
    # reads REST while every other read here reads the query interface. What the
    # cases below hold is the three things a gate would be wrong about: which
    # repository a blocker is in, which state word it carries, and whether the
    # answer is the first page or all of them.
    _boards.clear()
    elsewhere = "another-owner/another-name"
    recorded = _Host({
        "api --paginate": _dependencies_page([
            (12, "closed", own_repo, "completed"),
            (13, "open", elsewhere, None),
            (14, "closed", own_repo, "not_planned"),
        ]),
    })
    answered = with_host(recorded, lambda: read_blockers(11))
    blockers = answered.get("blockers") if isinstance(answered, dict) else None

    # ⛔ Every field read with `.get` and never by subscript. ⚠️ Measured on this
    # block's own first form: a plant that dropped a field killed the run with a
    # `KeyError` where a verdict belongs, which is the shape the suite beside this
    # one records -- an assertion about a missing field cannot be the thing that
    # cannot survive it.
    def field(name: str) -> list[Value]:
        return [config.as_block(entry).get(name) for entry in config.as_list(blockers) or [{}]]

    # ⛔ **What the shaping makes of a blocker is asserted once, and not here.**
    # The state word, the reason beside it and the repository each blocker is in
    # are `_code_host_dependency.blocker`'s, shared by this kind and the
    # plain-issues one, and that kind's suite holds all three — a derivation
    # asserted in two places being the class this change exists to delete, and
    # the one its own review found reintroduced twice.
    # ⚠️ **What is this suite's own is the transport**: that this kind's paged
    # read arrives at that shaping at all, carrying every page, which is a
    # different client and a different path composition from the sibling's.
    check(
        "this kind's own read reaches the shared shaping, every page of it",
        list(zip(field("number"), field("repo")))
        == [(12, own_repo), (13, elsewhere), (14, own_repo)],
        f"answered {blockers!r}",
    )
    # ⛔ The answer's keys, exactly, at **both** levels -- and that is the arm this
    # case was rewritten for. The first form asserted that a hardcoded set of
    # verdict words was absent from the top level, which `{"number","blockers"}`
    # cannot contain and an empty dict satisfies: near-vacuous, and blind to the
    # place a verdict would actually be derived, which is the entry. Reproduced by
    # making the shared shaping derive one and watching the old assertion pass.
    # ⚠️ What is asserted is that the two levels carry these fields and no
    # others, so an added key reddens whichever level grew it.
    check(
        "and nothing beyond the fields the operation states, at either level",
        set(answered or {}) == {"number", "blockers"}
        and all(
            set(config.as_block(entry))
            == {"number", "state", "state_reason", "title", "url", "repo"}
            for entry in config.as_list(blockers) or [{}]
        ),
        f"answered {sorted(answered or {})!r} over "
        f"{sorted(config.as_block((config.as_list(blockers) or [{}])[0]))!r}",
    )
    # ⛔ The paging flag is asserted on the **call**, not inferred from the answer:
    # the fake merges nothing, so an implementation reading one page would pass
    # every case above while shortening a real answer. ⚠️ Measured as the residue
    # of this fake rather than hidden -- what the client does with the flag is the
    # client's, and this holds that the flag is there to be acted on.
    paged = [call for call in recorded.calls if call.startswith("api")]
    check(
        "and asks for every page rather than the first",
        paged == ["api --paginate"],
        f"called {paged!r}",
    )
    # ⛔ The endpoint itself, as a literal. ⚠️ The direction case below compares
    # the call against the production helper, so it holds which object each half
    # addresses and says nothing about the address -- an endpoint renamed to
    # something that does not exist passed every case here, measured. ⚠️ The
    # sibling kind shares this helper and states the literal in its own suite, so
    # a rename reddens in both: one assertion per kind, which is what the shared
    # helper cannot give.
    endpoint_reads = [args for args in recorded.sent if args[:2] == ["api", "--paginate"]]
    check(
        "at the endpoint this host keeps the relation on, written out here once",
        endpoint_reads
        == [["api", "--paginate", f"repos/{own_repo}/issues/11/dependencies/blocked_by"]],
        f"called {endpoint_reads!r}",
    )
    # ⛔ An answer the shared grammar cannot read is a failed outcome and not a
    # traceback, which is the contract § 3 states. Two shapes, because the client's
    # own help says each page is a separate array and an outer wrapper is opt-in --
    # so both are shapes its merging could become.
    planted_answers: list[tuple[str, Value]] = [
        ("an object where an array belongs", {"total_count": 1}),
        ("an array whose entry is not an item", ["#13"]),
    ]
    for label, planted_answer in planted_answers:
        malformed = _Host({"api --paginate": planted_answer})
        reported = with_host(malformed, lambda: unavailable(lambda: read_blockers(11)))
        check(
            f"and {label} is a failed call naming the call that made it",
            # ⚠️ The path through the production helper rather than as a literal:
            # the case above is what holds the literal, and spelling it here too
            # would make an endpoint rename redden three cases by one route.
            reported is not None and relation.blocked_by_path(own_repo, 11) in reported,
            f"got {reported!r}",
        )
    # ⛔ The guard, in the direction that matters: the path is the issues one,
    # which answers for a pull request, so a blocker list read with a pull request
    # number is an answer about the wrong object.
    guarded = _Host({"Item": _issue_payload(11, typename="PullRequest")})
    reported = with_host(guarded, lambda: unavailable(lambda: read_blockers(11)))
    check(
        "a pull request number is refused before the relation is read",
        reported is not None and "PullRequest" in reported
        and guarded.calls == ["Item"],
        f"got {reported!r} after {guarded.calls}",
    )
    # ⛔ And a value that is not a number at all is refused as a configuration
    # rather than let out as a `ValueError`, every operation here routing through
    # the same guard. The port catches the contract's own exceptions and nothing
    # else, so this is the difference between a reported refusal and a traceback.
    # ⚠️ The shapes are the ones `int()` accepts and an item number is not, that
    # being the guard's first form: a bool addresses item 1, a float addresses its
    # floor, a padded string addresses the number inside it, and a superscript
    # answers `isdigit` and then raises in `int` -- while the refusal's own
    # message says a value that is not a number addresses nothing.
    # ⚠️ And the two this host numbers from one rules out, on the argument as well
    # as on its own answer above: `#0` and a negative name no item, and a negative
    # reaches the client as a flag rather than as an argument.
    for handed in ("not-a-number", True, 1.9, " 11 ", "²", 0, -13, "0", "-13"):
        shapeless = _Host({})
        reported = with_host(
            shapeless, functools.partial(refused, functools.partial(read_blockers, handed))
        )
        check(
            f"{handed!r} is refused as an item number, before any call",
            reported == "tracker.operations.read_item" and shapeless.calls == [],
            f"reported {reported!r} after {shapeless.calls}",
        )
    check(
        "while the two shapes a number does arrive in are accepted",
        all(
            isinstance(
                (with_host(_Host({}), functools.partial(read_blockers, handed))
                 or {}).get("number"),
                int,
            )
            for handed in (11, "11")
        ),
        "an integer or a string of digits was refused",
    )
    # ⛔ The repository address is matched whole, and this is the arm that holds
    # it: the guard's first form tested the arity of a split and was dead for
    # every input containing a slash, so a truncated or unexpected address came
    # back as a plausible-looking repository instead of as nothing. ⚠️ Asserted
    # through the shared module directly -- it is a pure shaping with no host in
    # it, and the alternative is a fixture per malformed address.
    misread = [
        address for address in (
            "https://api.example.invalid/repos",
            "https://api.example.invalid/",
            "https://api.example.invalid/repos/o/n/issues/13",
        )
        if relation.blocker({"repository_url": address})["repo"] is not None
    ]
    check(
        "an address this host did not write answers no repository rather than a guess",
        not misread
        and relation.blocker(
            {"repository_url": "https://api.example.invalid/repos/o/n/"}
        )["repo"] == "o/n",
        f"read a repository out of {misread!r}",
    )

    # --- `set_state`: the column, by name, read before written --------------
    #
    # A write is recognised by the document it goes through, one per value kind.
    def writes(host: _Host) -> list[str]:
        return [call for call in host.calls if call.startswith("Set")]

    _boards.clear()
    moved = _Host({"Item": _issue_payload(7, status="Todo")})
    with_host(moved, lambda: set_state(7, status="In Progress"))
    check(
        "an advance reads the item before it writes the column",
        bool(writes(moved)) and moved.calls.index("Item") < moved.calls.index(writes(moved)[0]),
        f"called {moved.calls}",
    )
    check("and writes it once", len(writes(moved)) == 1, f"called {moved.calls}")
    check(
        "through the document that writes an option, which is what a column of states holds",
        writes(moved) == ["SetOption"],
        f"wrote through {writes(moved)}",
    )

    _boards.clear()
    already = _Host({"Item": _issue_payload(7, status="In Progress")})
    with_host(already, lambda: set_state(7, status="In Progress"))
    check(
        "an advance to the column the card already holds writes nothing",
        not writes(already),
        f"called {already.calls}",
    )

    _boards.clear()
    unknown = _Host(
        {
            "Board": _board_payload_for(_page_of(FIELD_NODES)),
            "Item": _issue_payload(7),
        }
    )
    reported = with_host(unknown, lambda: refused(lambda: set_state(7, status="Shipped")))
    check(
        "a status word the board has no option for is refused, naming `statuses`",
        reported == "statuses",
        f"reported {reported!r}",
    )
    check(
        "and nothing was written for it",
        not writes(unknown),
        f"called {unknown.calls}",
    )

    # --- `close_item`: the issue's own state, which no column writes ---------
    def closes(host: _Host) -> list[list[str]]:
        return [args for args in host.sent if args[:2] == ["issue", "close"]]

    _boards.clear()
    open_one = _Host({"Item": _issue_payload(7, status="Done"), "issue close": ""})
    with_host(open_one, lambda: close_item(7))
    check(
        "`close_item` closes the open issue behind a card, with the reason `completed`",
        [args[-2:] for args in closes(open_one)] == [["--reason", "completed"]],
        f"sent {open_one.sent!r}",
    )
    _boards.clear()
    shut = _Host({"Item": _issue_payload(7, status="Done", state="CLOSED"),
                  "issue close": ""})
    with_host(shut, lambda: close_item(7))
    check(
        "and leaves an issue already closed alone, since this host fails that close",
        not closes(shut),
        f"sent {shut.sent!r}",
    )

    _boards.clear()
    off_board = _Host(
        {
            "Board": _board_payload_for(_page_of(FIELD_NODES)),
            "Item": _issue_payload(7, on_board=False),
        }
    )
    reported = with_host(off_board, lambda: unavailable(lambda: set_state(7, status="Todo")))
    check(
        "an item with no card is refused with the remedy named, never added silently",
        reported is not None and "no card" in reported and "AddCard" not in off_board.calls,
        f"got {reported!r} after {off_board.calls}",
    )

    # A card on another board is not this board's card, which is the one thing
    # `projectItems` cannot be trusted to answer by itself.
    _boards.clear()
    other_board = _Host(
        {
            "Board": _board_payload_for(_page_of(FIELD_NODES)),
            "Item": _issue_payload(7, project_number=99),
        }
    )
    item = with_host(other_board, lambda: read_item(7))
    check(
        "a card on a different board is not read as this board's",
        item["on_board"] is False and item["status"] is None,
        f"read {item['card']!r}",
    )

    # --- the status field, and the key that has to be stated ----------------
    no_field = _example_configuration()
    _block_at(no_field.data, "tracker").pop("status_field", None)
    bind(no_field)
    _boards.clear()
    reported = refused(lambda: _status_field())
    check(
        "a configuration naming no status field refuses the move, naming the key",
        reported == STATUS_FIELD_NAME,
        f"reported {reported!r}",
    )
    bind(configuration)

    # --- `set_field`: the column's own type decides the value ---------------
    #
    # ⛔ Asserted on the **document** and the **variable** the host is handed, not
    # on a value this suite rebuilt: the measured defect was a value sent as one
    # string where the host wants a typed input, and a case reading the string
    # back would have called that correct.
    columns_written: list[tuple[str, Value, str, str, str | None]] = [
        # ⚠️ The number carries no variable at all, so what this case reads is the
        # document the host was handed: that is where the value is.
        ("Estimate", 3, "SetNumber", "number:3.0", None),
        ("Due", "2026-10-22", "SetDate", "date", "2026-10-22"),
        ("Notes", "a note", "SetText", "text", "a note"),
        ("Status", "Done", "SetOption", "option", "aaaaaaa4"),
    ]
    for column, column_value, document, variable, sent_as in columns_written:
        _boards.clear()
        host = _Host({"Item": _issue_payload(7)})
        sent: list[str] = []
        recording = host.__call__

        # ⚠️ Recorded from the **write** call only. A filter on the variable name
        # alone also caught the project's own number and the item's, which are
        # `number=` on two reads -- so the case read three values where one was
        # sent and reported a defect that was its own.
        def transport(
            args: list[str], parse: bool = True,
            recording: Callable[[list[str], bool], Value] = recording, sent: list[str] = sent,
            variable: str = variable, document: str = document, sent_as: str | None = sent_as,
        ) -> Value:
            if any(document in part for part in args):
                sent.extend(
                    part for part in args
                    if part.startswith(f"{variable}=")
                    or (sent_as is None and variable in part)
                )
            return recording(args, parse)

        with_host(transport, functools.partial(set_field, 7, column, column_value))
        carried = f"{variable}={sent_as}" if sent_as is not None else variable
        check(
            f"a `{column}` column goes through `{document}`, carrying `{carried}`",
            writes(host) == [document]
            and len(sent) == 1
            and (sent == [carried] if sent_as is not None else variable in sent[0]),
            f"wrote through {writes(host)} carrying {sent!r}",
        )

    _boards.clear()
    host = _Host({"Board": _board_payload_for(_page_of(FIELD_NODES)), "Item": _issue_payload(7)})
    reported = with_host(host, lambda: refused(lambda: set_field(7, "Labels", "port")))
    check(
        "a host-managed column is refused for a write, naming the column",
        reported == "tracker.project.field.Labels",
        f"reported {reported!r}",
    )
    _boards.clear()
    host = _Host({"Board": _board_payload_for(_page_of(FIELD_NODES)), "Item": _issue_payload(7)})
    reported = with_host(host, lambda: refused(lambda: set_field(7, "Nowhere", 1)))
    check(
        "a column the board does not have is refused, naming it",
        reported == "tracker.project.field.Nowhere",
        f"reported {reported!r}",
    )
    _boards.clear()
    host = _Host({"Board": _board_payload_for(_page_of(FIELD_NODES)), "Item": _issue_payload(7)})
    reported = with_host(host, lambda: refused(lambda: set_field(7, "Estimate", "three")))
    check(
        "and a value the column's type cannot hold is refused before any write",
        reported == "tracker.project.field.Estimate" and not writes(host),
        f"reported {reported!r} after {host.calls}",
    )
    # ⛔ A column of options that is **not** the status column refuses on the
    # facet that points at it, never on `statuses`. A resolution that always named
    # the status key sent somebody to the wrong part of their configuration for
    # every column but one.
    _boards.clear()
    host = _Host({"Item": _issue_payload(7)})
    reported = with_host(host, lambda: refused(lambda: set_field(7, "Status", "Shipped")))
    check(
        "an option no column has is refused on the key the caller named, not on `statuses`",
        reported == "tracker.project.field.Status" and not writes(host),
        f"reported {reported!r} after {host.calls}",
    )

    # --- searching the board ------------------------------------------------
    _boards.clear()
    cards: list[Value] = [_item_card(index, f"item number {index}") for index in range(1, 151)]
    cards.append(_item_card(151, "a draft saying the same thing", kind="DraftIssue"))
    search_pages: dict[str, Page] = {
        "Board": lambda after: _board_payload_for(_page_of(FIELD_NODES)),
        "Items": lambda after: {
            "repositoryOwner": {
                "projectV2": {
                    "items": _page_of(cards[:100], more=True, cursor="page-2")
                    if after is None
                    else _page_of(cards[100:])
                }
            }
        },
    }
    answer = with_host(_Host({}, pages=search_pages), lambda: search_items())
    check(
        "a board past one page is searched whole, not to the first page's ceiling",
        at(answer, "scanned") == len(cards)
        and len(config.as_list(at(answer, "items"))) == 100,
        f"scanned {at(answer, 'scanned')!r}",
    )
    check(
        "and the bound it reports is about the matches, which it can state exactly",
        at(answer, "at_limit") is True and at(answer, "limit") == 100,
        f"reported {at(answer, 'at_limit')!r} and {at(answer, 'limit')!r}",
    )
    check(
        "a draft card is carried with its kind and no number, rather than dropped",
        any(at(entry, "kind") == "draft" and at(entry, "number") is None
            for entry in config.as_list(at(answer, "items")))
        or any(at(entry, "kind") == "draft" for entry in
               config.as_list(at(with_host(_Host({}, pages=search_pages),
                                           lambda: search_items(terms="draft")), "items"))),
    )
    terms = with_host(
        _Host({}, pages=search_pages), lambda: search_items(terms="42 number")
    )
    check(
        "every term is a substring of the title, in any order -- the recall a "
        "duplicate check wants",
        [at(entry, "number") for entry in config.as_list(at(terms, "items"))] == [42, 142],
        f"matched {[at(entry, 'number') for entry in config.as_list(at(terms, 'items'))]}",
    )
    upper = with_host(
        _Host({}, pages=search_pages), lambda: search_items(terms="NUMBER 42")
    )
    check(
        "and the case of neither side decides it",
        [at(entry, "number") for entry in config.as_list(at(upper, "items"))] == [42, 142],
        f"matched {[at(entry, 'number') for entry in config.as_list(at(upper, 'items'))]}",
    )
    nothing = with_host(
        _Host({}, pages=search_pages), lambda: search_items(terms="number 999")
    )
    check(
        "a term nothing carries answers empty, which is what makes the matching bite",
        at(nothing, "items") == [] and at(nothing, "scanned") == len(cards),
        f"matched {len(config.as_list(at(nothing, 'items')))} of {at(nothing, 'scanned')!r}",
    )
    by_field = with_host(
        _Host({}, pages=search_pages), lambda: search_items(fields={"Status": "Todo"})
    )
    check(
        "a field's value with no terms at all is a query of its own",
        at(by_field, "scanned") == len(cards)
        and len(config.as_list(at(by_field, "items"))) == 100,
        f"matched {len(config.as_list(at(by_field, 'items')))}",
    )
    none_match = with_host(
        _Host({}, pages=search_pages), lambda: search_items(fields={"Status": "Merged"})
    )
    check(
        "and a column nothing is in answers empty rather than matching everything",
        at(none_match, "items") == [],
        f"matched {len(config.as_list(at(none_match, 'items')))}",
    )
    _boards.clear()
    reported = with_host(
        _Host({}, pages=search_pages),
        lambda: refused(lambda: search_items(fields={"Nowhere": "x"})),
    )
    check(
        "a field name the board does not have is refused, never answered empty",
        reported == "tracker.project.field.Nowhere",
        f"reported {reported!r}",
    )

    # --- what a search covers (§ 3) -------------------------------------------
    #
    # ⛔ The texts a term is matched in are the project's. A body is asked of the
    # board read only where the body is searched, and the answer names both lists.
    def bodied(number: int, title: str, body: str) -> Block:
        card = _item_card(number, title)
        _block_at(card, "content")["body"] = body
        return card

    bodied_cards: list[Value] = [bodied(1, "an unrelated title", "the duplicate is in the body"),
                    bodied(2, "the duplicate title", "nothing here")]
    bodied_pages: dict[str, Page] = {
        "Board": lambda after: _board_payload_for(_page_of(FIELD_NODES)),
        "Items": lambda after: {
            "repositoryOwner": {"projectV2": {"items": _page_of(bodied_cards)}}},
    }

    def read_with(host: _Host) -> list[str]:
        return [" ".join(args) for args in host.sent if "query Items" in " ".join(args)]

    _boards.clear()
    plain = _Host({}, pages=bodied_pages)
    answer = with_host(plain, lambda: search_items(terms="duplicate"))
    check(
        "a project stating no texts matches the title alone, as before, and says so",
        [at(entry, "number") for entry in config.as_list(at(answer, "items"))] == [2]
        and at(answer, "texts_searched") == ["title"]
        and at(answer, "texts_not_searched") == []
        and not any(" body" in document for document in read_with(plain)),
        f"answered {answer!r}",
    )
    covering = _example_configuration()
    _block_at(covering.data, "tracker")["search"] = {"texts": ["title", "body"], "fields": ["Area"]}
    bind(covering)
    _boards.clear()
    asked = _Host({}, pages=bodied_pages)
    answer = with_host(asked, lambda: search_items(terms="duplicate"))
    check(
        "stated texts match a term in the body too, the body asked of the board read",
        [at(entry, "number") for entry in config.as_list(at(answer, "items"))] == [1, 2]
        and at(answer, "texts_searched") == ["title", "body"]
        and any(" body" in document for document in read_with(asked)),
        f"answered {answer!r}",
    )
    _boards.clear()
    reported = with_host(
        _Host({}, pages=bodied_pages),
        lambda: refused(lambda: search_items(fields={"Area": "core"})),
    )
    check(
        "a listed field the board does not have is refused naming the list, never answered empty",
        reported == "tracker.search.fields",
        f"reported {reported!r}",
    )
    check(
        "a field holding several values matches when any one of them is the value",
        under_test.matches({"title": "", "labels": [], "fields": {"Parts": ["a", "b"]}},
                           [], [], {"Parts": "b"})
        and not under_test.matches(
            {"title": "", "labels": [], "fields": {"Parts": ["a"]}}, [], [], {"Parts": "b"}),
    )
    bind(configuration)
    _boards.clear()

    # § 33's publishing set, which on this tracker is the same board read with a
    # different question asked of it. ⛔ The grouping's field is the
    # configuration's and is resolved against the board, so a field this board
    # does not carry is refused rather than answered with the cards that do not
    # match it. ⚠️ The value comes off the fixture's own iteration field, which is
    # the shape § 4.8's `carrier: field` describes here.
    _boards.clear()
    IN_A_FIELD: Block = {"carrier": "field", "field": "Sprint", "name": "grouping"}
    in_grouping = with_host(
        _Host({}, pages=search_pages),
        lambda: under_test.grouping_items("Sprint 1", grouping=IN_A_FIELD),
    )
    check(
        "a grouping held in a field is read off the whole board, every page of it",
        at(in_grouping, "scanned") == len(cards)
        and len(config.as_list(at(in_grouping, "items"))) == len(cards),
        f"scanned {at(in_grouping, 'scanned')!r}, matched "
        f"{len(config.as_list(at(in_grouping, 'items')))}",
    )
    check(
        "and the set carries no bound of its own, a release's set never being cut",
        "at_limit" not in (in_grouping if isinstance(in_grouping, dict) else {}),
        f"answered {sorted(in_grouping) if isinstance(in_grouping, dict) else in_grouping!r}",
    )
    _boards.clear()
    other_grouping = with_host(
        _Host({}, pages=search_pages),
        lambda: under_test.grouping_items("a release nothing is in", grouping=IN_A_FIELD),
    )
    check(
        "a grouping value nothing carries answers empty, which is what makes the "
        "filter bite",
        at(other_grouping, "items") == [] and at(other_grouping, "scanned") == len(cards),
        f"matched {len(config.as_list(at(other_grouping, 'items')))} of "
        f"{at(other_grouping, 'scanned')!r}",
    )
    _boards.clear()
    nowhere = with_host(
        _Host({}, pages=search_pages),
        lambda: refused(
            lambda: under_test.grouping_items(
                "Sprint 1",
                grouping={"carrier": "field", "field": "Nowhere", "name": "grouping"},
            )
        ),
    )
    check(
        "a grouping held in a field the board does not have is refused, naming the key",
        nowhere == "work_item.grouping.field",
        f"reported {nowhere!r}",
    )
    # ⛔ A carrier a board has no answer for is refused with the key named.
    _boards.clear()
    off_card = with_host(
        _Host({}, pages=search_pages),
        lambda: refused(
            lambda: under_test.grouping_items(
                "Sprint 1", grouping={"carrier": "none", "name": "grouping"}
            )
        ),
    )
    check(
        "a grouping carrier a board cannot answer for is refused, naming the carrier",
        off_card == "work_item.grouping.carrier",
        f"reported {off_card!r}",
    )

    # A milestone, which is the repository's and not the board's: the set is the
    # milestone's issues, and what the board holds that it cannot is named.
    IN_A_MILESTONE: Block = {"carrier": "native_milestone", "name": "grouping"}
    repo = _example_configuration().get("host.repo")

    def planned(
        number: int, *, state: str = "OPEN", status: str | None = "Todo",
        board: str | None = "PVT_board",
    ) -> Block:
        carded: list[Value] = [] if board is None else [{
            "id": f"PVTI_{number}",
            "isArchived": False,
            "project": {"id": board},
            "fieldValues": _page_of(_value_nodes(status)),
        }]
        return {
            "number": number,
            "title": f"item {number}",
            "state": state,
            "url": f"https://example.invalid/{repo}/issues/{number}",
            "labels": _page_of([{"name": "port"}]),
            "projectItems": _page_of(carded),
        }

    def board_card(number: int, address: Value) -> Block:
        node = _item_card(number, f"item {number}")
        _block_at(node, "content")["url"] = f"https://example.invalid/{address}/issues/{number}"
        return node

    def milestone_pages(
        first: Sequence[Value], second: Sequence[Value] = (),
        titles: Sequence[str] = ("a release",),
    ) -> dict[str, Page]:
        held: list[Value] = [
            {"number": 30 + index, "title": title, "state": "CLOSED"}
            for index, title in enumerate(titles)
        ]
        return {
            "Board": lambda after: _board_payload_for(_page_of(FIELD_NODES)),
            "Milestones": lambda after: {"repository": {"milestones": (
                _page_of([], more=True, cursor="m-2") if after is None
                else _page_of(held)
            )}},
            "MilestoneItems": lambda after: {"repository": {"milestone": {
                "pullRequests": {"totalCount": 2},
                "issues": (
                    _page_of(list(first), more=bool(second), cursor="i-2")
                    if after is None else _page_of(list(second))
                ),
            }}},
            "Items": lambda after: {"repositoryOwner": {"projectV2": {"items": (
                _page_of([board_card(1, repo)], more=True, cursor="b-2")
                if after is None
                else _page_of([
                    board_card(8, "somebody/elsewhere"),
                    _item_card(9, "a draft", kind="DraftIssue"),
                    _item_card(10, "a change", kind="PullRequest"),
                    {**_item_card(11, "hidden"), "type": "REDACTED", "content": None},
                ])
            )}}},
        }

    _boards.clear()
    asking = _Host({}, pages=milestone_pages(
        [planned(1), planned(2, state="CLOSED", status="Done")],
        [planned(3, board=None), planned(4, board="PVT_another"),
         planned(5, status=None)],
    ))
    in_milestone = with_host(
        asking, lambda: under_test.grouping_items("a release", grouping=IN_A_MILESTONE)
    )
    held_items = config.as_blocks(at(in_milestone, "items"))
    check(
        "a milestone's items are read whole, each with its state and its board status",
        [(one["number"], one["state"], one["status"]) for one in held_items]
        == [(1, "OPEN", "Todo"), (2, "CLOSED", "Done"), (3, "OPEN", None),
            (4, "OPEN", None), (5, "OPEN", None)],
        f"read {held_items!r}",
    )
    check(
        "the milestone's own number is what its items are asked for by",
        any("number=30" in sent for sent in asking.sent
            if any("MilestoneItems" in part for part in sent)),
        f"sent {asking.calls!r}",
    )
    check(
        "an item with no card here, and one carded on another board, are named as "
        "off the board and stay in the set",
        [one["number"] for one in config.as_blocks(at(in_milestone, "off_board"))] == [3, 4],
        f"named {at(in_milestone, 'off_board')!r}",
    )
    check(
        "an item with no column to read says why, and one with a column does not",
        [one.get("unplaced") for one in held_items]
        == [None, None, "off the board", "off the board", "no `Status` on its card"],
        f"read {[one.get('unplaced') for one in held_items]!r}",
    )
    outside = config.as_block(at(in_milestone, "outside"))
    check(
        "drafts, another repository's cards, the milestone's pull requests and a "
        "card this credential cannot see are reported as outside the set",
        [at(one, "title") for one in config.as_list(outside.get("drafts"))] == ["a draft"]
        and [at(one, "title") for one in config.as_list(outside.get("other_repositories"))]
        == ["item 8"]
        and outside.get("pull_requests") == 2
        and outside.get("unreadable") == 1,
        f"reported {outside!r}",
    )
    check(
        "every state of milestone is asked for, and no state of issue is filtered on",
        "states:[OPEN, CLOSED]" in under_test.MILESTONES_QUERY
        and "states" not in under_test.MILESTONE_ITEMS_QUERY
        and "includeArchived:true" in under_test.MILESTONE_ITEMS_QUERY,
    )
    for said, titles in (
        ("a milestone this repository does not hold is refused, never an empty set",
         ("another release",)),
        ("two milestones one value folds onto are refused rather than resolved",
         ("A release", "A RELEASE")),
    ):
        _boards.clear()
        reported = with_host(
            _Host({}, pages=milestone_pages([], titles=titles)),
            lambda: refused(lambda: under_test.grouping_items(
                "a release", grouping=IN_A_MILESTONE)),
        )
        check(said, reported == "work_item.grouping", f"reported {reported!r}")
    # § 3's `open_groupings` on the milestone: every page read, the open ones by
    # due date (an order no sort of the titles gives here), a closed one left out
    # and an undated one listed apart. ⛔ A field's option carries no order this
    # board states, so a grouping held in one is refused with the key named.
    _boards.clear()
    dated = with_host(
        _Host({}, pages={"Milestones": lambda after: {"repository": {"milestones": (
            _page_of([
                {"number": 40, "title": "b later", "state": "OPEN",
                 "dueOn": "2027-03-01T00:00:00Z"},
                {"number": 41, "title": "a shipped", "state": "CLOSED",
                 "dueOn": "2026-01-01T00:00:00Z"},
            ], more=True, cursor="m-2") if after is None
            else _page_of([
                {"number": 42, "title": "z sooner", "state": "OPEN",
                 "dueOn": "2027-01-01T00:00:00Z"},
                {"number": 43, "title": "c someday", "state": "OPEN", "dueOn": None},
            ])
        )}}}),
        lambda: under_test.open_groupings(grouping=IN_A_MILESTONE),
    )
    check(
        "the open milestones are read over every page and come back by due date, "
        "the undated one apart",
        [one["value"] for one in config.as_blocks(at(dated, "open"))] == ["z sooner", "b later"]
        and [one["value"] for one in config.as_blocks(at(dated, "unplaced"))] == ["c someday"],
        f"answered {dated!r}",
    )
    check(
        "the milestone listing asks for each milestone's due date",
        "dueOn" in under_test.MILESTONES_QUERY,
    )
    # ⛔ The released reading on the milestone: the closed one reads released, the
    # open one does not, and a grouping held in a field is the reading absent.
    def released(value: str) -> Value:
        return with_host(
            _Host({}, pages={"Milestones": lambda after: {"repository": {"milestones": _page_of([
                {"number": 40, "title": "b later", "state": "OPEN", "dueOn": None},
                {"number": 41, "title": "a shipped", "state": "CLOSED", "dueOn": None},
            ])}}}),
            lambda: under_test.read_grouping_released(value, grouping=IN_A_MILESTONE),
        )
    shipped, ongoing = released("a shipped"), released("b later")
    check(
        "a closed milestone reads released and an open one does not",
        at(shipped, "released") is True and at(ongoing, "released") is False,
        f"answered {shipped!r} and {ongoing!r}",
    )
    try:
        under_test.read_grouping_released(
            "a shipped", grouping={"carrier": "field", "field": "Release", "name": "grouping"})
        absent: object = None
    except port.AbsentForShape as error:
        absent = str(error)
    check(
        "the released reading on a field's option is absent for that shape",
        isinstance(absent, str) and "'field'" in absent,
        f"answered {absent!r}",
    )
    reported = with_host(_Host({}), lambda: refused(
        lambda: under_test.open_groupings(grouping={"carrier": "field", "field": "Release"})))
    check(
        "`open_groupings` on a field's option is refused, naming the carrier",
        reported == "work_item.grouping.carrier",
        f"reported {reported!r}",
    )
    _boards.clear()
    gone = milestone_pages([])
    gone["MilestoneItems"] = lambda after: {"repository": {"milestone": None}}
    vanished = with_host(
        _Host({}, pages=gone),
        lambda: unavailable(lambda: under_test.grouping_items(
            "a release", grouping=IN_A_MILESTONE)),
    )
    check(
        "a milestone the host stops answering for is a failed read, never an empty set",
        vanished is not None and "could not be read" in vanished,
        f"got {vanished!r}",
    )

    # The label guard, through the second seam -- the one path that reads a
    # failure rather than a body. ⚠️ Each of the three answers is a different
    # fact, and the empty one is the only reading that lies.
    def with_probe(answer: tuple[int, str, str], call: Callable[[], Returned]) -> Returned:
        was = under_test.PROBE
        under_test.PROBE = lambda args: answer
        try:
            return call()
        finally:
            under_test.PROBE = was

    _boards.clear()
    absent = with_probe(
        (1, "", f"gh: Not Found {NOT_FOUND}"),
        lambda: with_host(
            _Host({}, pages=search_pages),
            lambda: unavailable(lambda: search_items(labels=["nothing-carries-this"])),
        ),
    )
    check(
        "an empty answer under a label the repository does not have is refused",
        absent is not None and "never running" in absent,
        f"got {absent!r}",
    )
    _boards.clear()
    real = with_probe(
        (0, "a-real-label\n", ""),
        lambda: with_host(
            _Host({}, pages=search_pages),
            lambda: search_items(labels=["a-real-label"]),
        ),
    )
    check(
        "while an empty answer under a label it does have is an answer",
        isinstance(real, dict) and at(real, "items") == []
        and at(real, "scanned") == len(cards),
        f"got {real!r}",
    )
    _boards.clear()
    unestablished = with_probe(
        (1, "", "502 Bad Gateway"),
        lambda: with_host(
            _Host({}, pages=search_pages),
            lambda: unavailable(lambda: search_items(labels=["unknowable"])),
        ),
    )
    check(
        "and a label that could not be established is neither of those two",
        unestablished is not None and "could not be established" in unestablished,
        f"got {unestablished!r}",
    )

    # --- the host answering an error, and the arm that catches it -----------
    _boards.clear()
    erroring = _Host({"Item": {"data": {"repository": None}, "errors": [{"message": "bad credentials"}]}})
    reported = with_host(erroring, lambda: unavailable(lambda: read_item(7)))
    check(
        "a GraphQL error is a failed call, not an answer, even with data beside it",
        reported is not None and "bad credentials" in reported,
        f"got {reported!r}",
    )

    # --- `advance_on_merge`: three facts, one judgement ---------------------
    _boards.clear()
    merged_answer: Block = {
        "repository": {
            "issue": {
                "state": "CLOSED",
                "closedByPullRequestsReferences": _page_of(
                    [{"number": 20, "merged": True, "mergeCommit": {"oid": "abc123"}}]
                ),
            }
        }
    }
    host = _Host({
        "Board": _board_payload_for(_page_of(FIELD_NODES)),
        "Item": _issue_payload(7, status="Merged"),
        "ClosedBy": merged_answer,
    })
    answered = with_host(host, lambda: advance_on_merge(7))
    check(
        "an item closed by a merged pull request reads as advanced, with the column reported",
        answered["advanced"] is True
        and answered["status"] == "Merged"
        and answered["merged_by"] == [{"pull_request": 20, "commit": "abc123"}],
        f"answered {answered!r}",
    )
    by_hand = dict(_block_at(merged_answer, "repository", "issue"))
    by_hand["closedByPullRequestsReferences"] = _page_of(
        [{"number": 21, "merged": False, "mergeCommit": None}]
    )
    host = _Host({
        "Board": _board_payload_for(_page_of(FIELD_NODES)),
        "Item": _issue_payload(7, status="Todo"),
        "ClosedBy": {"repository": {"issue": by_hand}},
    })
    answered = with_host(host, lambda: advance_on_merge(7))
    check(
        "an item closed with nothing merged is not advanced, and says what state it is in",
        answered["advanced"] is False and answered["state"] == "CLOSED",
        f"answered {answered!r}",
    )
    # ⛔ Asked with text, which is how the port passes every argument -- so the
    # number in the answer is the host's own and the typed query variable is built
    # from it rather than from what the caller spelled. ⚠️ Every case above hands
    # an integer, where an echo and a read are the same value.
    host = _Host({
        "Board": _board_payload_for(_page_of(FIELD_NODES)),
        "Item": _issue_payload(7, status="Merged"),
        "ClosedBy": merged_answer,
    })
    as_text = with_host(host, lambda: advance_on_merge("7"))
    check(
        "and asked with text it answers the host's own number, not the argument",
        isinstance((as_text or {}).get("number"), int)
        and (as_text or {}).get("number") == 7,
        f"answered {(as_text or {}).get('number')!r}",
    )
    # ⛔ And the variable goes out **typed**, which is the observable the sibling
    # kind does not have: the client picks its flag off the value's own type, so a
    # query variable built from the argument's text would be sent as an untyped
    # one against an `Int!` and refused by the host. ⚠️ Asserted on the flag and
    # not on the rendered value, which is identical either way.
    closing_sent = [args for args in host.sent if "ClosedBy" in " ".join(args)]
    typed_flags = [
        args[index - 1]
        for args in closing_sent
        for index, part in enumerate(args)
        if part.startswith("number=")
    ]
    check(
        "and the query variable for it is sent typed rather than as text",
        typed_flags == ["-F"],
        f"sent {typed_flags!r} out of {closing_sent!r}",
    )
    # ⛔ A repository the credential cannot see answers `repository: null`, and a
    # null is not an absent key -- so a default on the lookup does not apply to it
    # and the plain form raises an attribute error where this operation's own
    # refusal belongs. The arm is reachable through a transport that answers
    # without an error array, which is what a suite is.
    _boards.clear()
    host = _Host({
        "Item": _issue_payload(7),
        "ClosedBy": {"repository": None},
    })
    reported = with_host(host, lambda: unavailable(lambda: advance_on_merge(7)))
    check(
        "a repository that answers null is this operation's refusal, not a traceback",
        reported is not None and "could not be read" in reported,
        f"got {reported!r}",
    )

    # --- `create_item`: the issue, then the card ----------------------------
    _boards.clear()
    filed: dict[str, int] = {"n": 0}

    def _filed_item(args: list[str], filed: dict[str, int] = filed) -> Value:
        filed["n"] += 1
        return _issue_payload(31, on_board=filed["n"] > 1)

    host = _Host({
        "Board": _board_payload_for(_page_of(FIELD_NODES)),
        "issue create": "https://example.invalid/issues/31",
        "Item": _filed_item,
        "AddCard": {"addProjectV2ItemById": {"item": {"id": "PVTI_card"}}},
    })
    created = with_host(host, lambda: create_item("a title", "a body", ["port"]))
    check(
        "a filing creates the issue, then adds the card, in that order",
        host.calls.index("issue create") < host.calls.index("AddCard")
        and created["on_board"] is True,
        f"called {host.calls}",
    )
    check(
        "and writes no status, which is the role's own advance to make",
        not writes(host),
        f"called {host.calls}",
    )
    # ⛔ A filing naming its grouping places the milestone in the issue's own create,
    # by title, and a value the repository holds no milestone for is refused before
    # anything is filed (§ 3).
    def placing_host() -> _Host:
        _boards.clear()
        filed["n"] = 0
        return _Host({
            "Board": _board_payload_for(_page_of(FIELD_NODES)),
            "issue create": "https://example.invalid/issues/31",
            "Item": _filed_item,
            "AddCard": {"addProjectV2ItemById": {"item": {"id": "PVTI_card"}}},
        }, pages={"Milestones": lambda after: {"repository": {"milestones": _page_of(
            [{"number": 30, "title": "a release", "state": "OPEN"}])}}})

    def issue_creates(host: _Host) -> list[list[str]]:
        return [args for args in host.sent if args[:2] == ["issue", "create"]]

    placed = placing_host()
    with_host(placed, lambda: create_item(
        "a title", "a body", ["port"], grouping_value="a release"))
    check(
        "a filing naming its grouping places the milestone in the issue's create, by title",
        len(issue_creates(placed)) == 1
        and ["--milestone", "a release"] == issue_creates(placed)[0][-4:-2],
        f"sent {issue_creates(placed)!r}",
    )
    unplaced = placing_host()
    unheld = with_host(unplaced, lambda: refused(lambda: create_item(
        "a title", "a body", ["port"], grouping_value="no such release")))
    check(
        "a grouping value no milestone answers to is refused, nothing filed",
        unheld is not None and not issue_creates(unplaced),
        f"answered {unheld!r} after {unplaced.sent!r}",
    )
    # ⛔ The type is the issue's (§ 4.1), and the card is added whatever came of it.
    labelled = under_test._bound
    check(
        "and asks about no type where the project carries its type elsewhere",
        "type" not in created
        and not {"IssueTypes", "TypeOf"} & set(host.calls)
        and not any("--type" in args for args in host.sent),
        f"called {host.calls}",
    )

    class _Native:
        def get(self, key: str, default: Value = None) -> Value:
            if key == "work_item.type.carrier":
                return "native"
            # ⚠️ What the attribute read on nothing raised, stated, so the read
            # below is of a configuration.
            if labelled is None:
                raise AttributeError("'NoneType' object has no attribute 'get'")
            return labelled.get(key, default)

    def typed(
        landed: str | None, wanted: str, bound: under_test._Bound | None
    ) -> tuple[_Host, Block | ConfigError | HostUnavailable]:
        _boards.clear()
        seen: dict[str, int] = {"n": 0}

        def item(_args: list[str]) -> Value:
            seen["n"] += 1
            return _issue_payload(31, on_board=seen["n"] > 1)

        host = _Host({
            "Item": item,
            "IssueTypes": {"repository": {"issueTypes": {
                "pageInfo": {"hasNextPage": False},
                "nodes": [{"name": "Bug", "isEnabled": True}]}}},
            "TypeOf": {"repository": {"issue": {
                "issueType": landed and {"name": landed}}}},
        })
        bind(bound)

        def call() -> Block | ConfigError | HostUnavailable:
            try:
                return create_item("a title", "a body", ["port"], type=wanted)
            except (ConfigError, HostUnavailable) as error:
                return error
        try:
            return host, with_host(host, call)
        finally:
            bind(labelled)

    host, made = typed("Bug", "Bug", _Native())
    filed_sent = [args for args in host.sent if args[:2] == ["issue", "create"]]
    check(
        "a filed item carries the type the filing states, and comes back with it",
        isinstance(made, dict) and made.get("type") == "Bug"
        and made.get("on_board") is True
        and len(filed_sent) == 1
        and filed_sent[0][-4:] == ["--type", "Bug", "--label", "port"],
        f"answered {made!r} after {filed_sent!r}",
    )
    host, made = typed(None, "Bug", _Native())
    check(
        "a type that did not land is a failed filing, with the card added",
        isinstance(made, HostUnavailable) and "#31" in str(made)
        and "AddCard" in host.calls and host.calls.count("issue create") == 1,
        f"answered {made!r} after {host.calls!r}",
    )
    host, made = typed("Bug", "Chore", _Native())
    check(
        "a type the host does not know is refused by name, with nothing filed",
        isinstance(made, ConfigError) and made.key == "work_item.type"
        and "`Chore`" in str(made) and "issue create" not in host.calls,
        f"answered {made!r} after {host.calls!r}",
    )
    host, made = typed("Bug", "Bug", labelled)
    check(
        "a native type stated under another carrier is refused unwritten",
        isinstance(made, ConfigError) and made.key == "work_item.type.carrier"
        and "issue create" not in host.calls,
        f"answered {made!r} after {host.calls!r}",
    )
    _boards.clear()
    reading = with_host(_Host({
        "IssueTypes": {"repository": {"issueTypes": {
            "pageInfo": {"hasNextPage": False},
            "nodes": [{"name": "Bug", "isEnabled": True}]}}},
        "Board": {"repositoryOwner": None},
    }), read_vocabulary)
    check(
        "the types are read even where the board is not",
        config.as_block(reading.get("types")).get("values") == ["Bug"]
        and config.as_block(reading.get("status_fields")).get("answer")
        == port.VOCABULARY_UNESTABLISHED,
        f"answered {reading!r}",
    )
    _boards.clear()
    # ⛔ And the address the host answered with, which is read rather than
    # trusted: the created item is addressed by the last segment of that URL, so
    # a segment that is no item number is an item nobody can address afterwards.
    # ⚠️ The shapes are the ones this guard holds and `int()` would not: a
    # superscript answers `isdigit` and then raises, and `0` names no item on a
    # host counting from one -- a decimal test alone admits both.
    for label, address in (
        ("a segment that is no number", "https://example.invalid/issues/not-a-number"),
        ("a superscript segment", "https://example.invalid/issues/²"),
        ("a segment numbered zero", "https://example.invalid/issues/0"),
        ("a segment numbered below zero", "https://example.invalid/issues/-13"),
        ("no segment at all", "https://example.invalid/issues/"),
    ):
        _boards.clear()
        shapeless = _Host({
            "Board": _board_payload_for(_page_of(FIELD_NODES)),
            "issue create": address,
            "Item": _issue_payload(31),
            "AddCard": {"addProjectV2ItemById": {"item": {"id": "PVTI_card"}}},
        })
        reported = with_host(
            shapeless,
            lambda: unavailable(lambda: create_item("a title", "a body", ["port"])),
        )
        check(
            f"a filing answered with {label} is a failed call, not a traceback",
            reported is not None and "cannot be addressed" in reported,
            f"got {reported!r}",
        )

    # --- a refusal for a rate limit -------------------------------------------
    #
    # ⛔ Planted one level under the transport, as the client prints it -- exit 1
    # and the host's line on standard error -- so the reading is the module's own
    # and not a fake raising the port's class. Through the port, which is where
    # `throttled` and the wait are reported.
    throttle_was = subprocess

    class _Refused:
        """What the client printed for a call the host refused."""

        stdout = ""

        def __init__(self, stderr: str) -> None:
            self.stderr = stderr
            self.returncode = 1

    def throttled_client(stderr: str) -> object:
        class _Limited:
            TimeoutExpired = throttle_was.TimeoutExpired
            CalledProcessError = throttle_was.CalledProcessError

            @staticmethod
            def run(arguments: list[str], **keywords: object) -> _Refused:
                if keywords.get("check"):
                    raise throttle_was.CalledProcessError(
                        returncode=1, cmd=arguments, output="", stderr=stderr)
                return _Refused(stderr)

        return _Limited

    for label, stderr in (
        ("the primary limit's line", "gh: API rate limit exceeded for user ID 1. (HTTP 403)"),
        ("the secondary limit's line under a 429",
         "gh: You have exceeded a secondary rate limit. (HTTP 429)"),
    ):
        setattr(under_test, "subprocess", throttled_client(stderr))
        try:
            limited = port.Port(
                configuration, port.port_spec("tracker.kind"), adapter=under_test.ADAPTER
            ).invoke("read_item", "1")
            probe_read = unavailable(
                lambda: under_test._subprocess_probe(["api", "repos/an-owner/a-name/labels/x"]))
        finally:
            setattr(under_test, "subprocess", throttle_was)
        limited_report = port.invocation_report("tracker.kind", "read_item", limited)
        check(
            f"{label}: answered failed and throttled through the port, with the wait",
            limited_report["failed"] is True and limited_report["throttled"] is True
            and limited_report["wait"] == 60,
            f"reported {limited_report!r}",
        )
        check(
            f"{label}: and never as the host not answering",
            "did not answer" not in limited.detail and "rate limit" in limited.detail,
            limited.detail,
        )
        check(
            f"{label}: the probe's failure, refused for a rate limit, is a throttle and no `404`",
            probe_read is not None and "rate limit" in probe_read,
            f"got {probe_read!r}",
        )

    # ⛔ The module left as the port found it. This suite binds a configuration
    # and resolves boards against a substituted host; a run inside a longer
    # process -- which is what the gate's runner is -- would otherwise leave an
    # example's address cached behind a real role's first call.
    bind(None)
    _boards.clear()

    if failures:
        print(f"\n{failures} assertion(s) did not hold.")
    return 1 if failures else 0


# ⛔ An entry point, for the reason the hosted tracker's suite beside this one
# states: a run that asserts nothing exits zero and reads as a held mechanism.
if __name__ == "__main__":
    sys.exit(self_test())


