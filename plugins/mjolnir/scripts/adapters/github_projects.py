#!/usr/bin/env python3
"""A board behind the port: items are issues, and the state is a field on a card.

The tracker the copies this toolkit was extracted from used most, and the one
whose shapes were the hardest to read off those copies: a status is not a word on
the item but an **option id** of a **field id** of a **project id**, and all three
of those were copy-pasted around rather than resolved.

What it implements, and what it deliberately does not:

  * **Not every operation § 3 states; the checklist ones are absent.** A task list on
    an issue is markdown inside the body -- there is no check-item object to read,
    tick or delete -- so their stated fallbacks are already the right behaviour
    and implementing them against body text would dress a fallback up as a
    capability. The same absence as the plain-issues implementation beside
    this one, and for the same reason rather than by copying it.
  * **`set_state` writes the board's column and never the issue's own state.**
    That is what the tracker holds: a card's status is a single-select value, and
    an issue being open or closed is a different fact the host's own automation
    writes. ⚠️ A `statuses` list here maps the **board's option names** (§ 4.2),
    so a word with no option on the board is refused with the key named rather
    than coerced to the nearest column.
  * **Ids are resolved by name, in one place, and none is written anywhere.**
    [`resolve`](#) is `by_name` on this surface and this is the module that makes
    that true: the project id, every field id and every option id come from one
    query keyed on the configured `project.owner` and `project.number`, and the
    names come from the configuration. ⛔ The self-test sweeps every shipped
    carrier for an id shape, because the measured defect was a four-line table of
    option ids pasted verbatim into three skills and the same ids inlined again in
    four mutations.
  * **Every list is read whole or refused, never returned short.** A board past
    its first page is the measured case: the host's pagination flag follows
    top-level pages and not a nested items connection, so a first-page query is a
    ceiling and **a round total is the signature of an unfollowed cursor**. One
    cursor-follower reads every connection this module pages, and one guard
    refuses a connection that claims a next page where this module cannot follow
    one. ⛔ Neither ever truncates quietly: a short answer to a duplicate check
    reads exactly like a tracker with nothing in it.
  * **Two fields in one read, by reading them all at once.** Asking for a field
    *by name* twice in one query is refused by the host -- measured, `fieldValueByName`
    twice in one selection comes back `fieldConflict: Field 'fieldValueByName'
    has an argument conflict`, and an alias on each is what makes it legal. So
    this module asks for none of them by name: it reads the card's whole
    `fieldValues` connection once and keys the answer on each value's own field
    name, which has no alias to get wrong and costs one request rather than one
    per field. ⛔ The self-test holds the queries to carrying no by-name field
    read, which is where that decision would otherwise rot back.
  * **`link_dependency` posts a relation on the *blocked* item, keyed on the
    blocker's internal id** -- the same REST shape plain issues take, because a
    board is a view over issues and the dependency is a fact about the issues.
  * **`read_blockers` reads that relation back, paged whole**, and answers with
    each blocker's **issue** state rather than its column: a column is the
    project's own vocabulary (§ 4.2), and the readiness gate reading this needs a
    fact every project shares. It decides nothing -- which bar a blocker is held
    to depends on what it produced, and that is the gate's question.
  * **`advance_on_merge` confirms and never asserts.** Two automations can move a
    card -- the host closing the issue off a merged pull request's closing
    reference, and the board's own workflow setting a column when an issue closes
    -- so this asks what happened and reports the issue's state, the card's column
    and which merged pull request closed it. ⚠️ A board whose workflow is not
    enabled leaves the column where it was with the issue closed, which the answer
    shows rather than hides.
  * **The pull-request guard is the host's own typename.** Issues and pull
    requests share one number sequence here, and `issueOrPullRequest` answers
    which of the two a number names -- measured, a merged pull request's number
    comes back `__typename: PullRequest` with `state: MERGED`, a word no
    `statuses` list contains. Every operation taking a number resolves it through
    `read_item` first, which is what makes one guard cover all of them rather
    than cover one.

Every call goes through `gh`, which holds the credential and the host's base URL.
⛔ **Through one named seam**, `TRANSPORT`: the decisions worth testing here are
parses and orderings over the host's answers, and a suite that cannot hand this
module an answer would have to reach the live board to exercise any of them.

The configuration arrives from the port through `bind`; nothing here resolves a
project for itself.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from typing import Callable, Iterable, Protocol, SupportsFloat, SupportsIndex, TypedDict

# The package's parent, appended rather than prepended: this module is imported
# as `adapters.github_projects`, so the contract beside it is not otherwise on
# the path, and putting it first would shadow a standard-library name.
_SCRIPTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _SCRIPTS not in sys.path:
    sys.path.append(_SCRIPTS)

import config  # noqa: E402
import port  # noqa: E402
from config import Block, ConfigError, Value, _at, _must_block, _must_list, _must_text  # noqa: E402

from adapters import _code_host_closing as closing_reading  # noqa: E402
from adapters import _code_host_comments as conversation  # noqa: E402
from adapters import _code_host_dependency as relation  # noqa: E402
from adapters import _code_host_milestone as milestone  # noqa: E402
from adapters import _code_host_type as native_type  # noqa: E402
from adapters import _search as coverage  # noqa: E402
from port import HostUnavailable  # noqa: E402

KIND = "github-projects"

# A bound on the follower, so a host that keeps claiming another page is a
# refusal rather than a process nobody can stop. ⛔ Set far above any real board:
# a run that reaches it has met a defect, not a big project.
MAX_PAGES = 200

# The configured status column's name, and the only key this module needs that
# the surface marks neither required nor absent-with-a-reason: § 3 states that a
# board whose states nobody moves needs no mapping, so an absent one cannot be
# told from an oversight at configuration time and is refused here instead --
# where a move is actually being asked for.
STATUS_FIELD_NAME = "tracker.status_field.name"

# What `set_field` can write, by the field's own `dataType`. Everything else on a
# board is either host-managed -- the title, the labels, the assignees, the
# repository, the linked pull requests, the created and updated stamps -- or an
# iteration, which is addressed by an iteration id rather than a value.
TEXT, NUMBER, DATE, SINGLE_SELECT = "TEXT", "NUMBER", "DATE", "SINGLE_SELECT"
WRITABLE = (TEXT, NUMBER, DATE, SINGLE_SELECT)

# What the host's client writes to stderr when the thing asked for is not there.
NOT_FOUND = "(HTTP 404)"


class _Bound(Protocol):
    """What this module reads off a bound configuration: one value by its dotted path."""

    def get(self, path: str, default: Value = None) -> Value: ...


# The configuration the port last handed down, and the only place one comes from.
# ⛔ Never resolved here and never from the working directory, for § 3's reason:
# a process serving more than one project must address each one's own board.
_bound: _Bound | None = None

# Resolved boards, keyed by the **address** they were resolved from. Keyed rather
# than process-wide: two projects in one process have two boards, and an earlier
# implementation of the tracker next door cached one and pinned every later
# project to the first one's repository. ⚠️ A board resolved here can go stale
# within a run -- a column added seconds ago is absent from it -- so a name that
# does not resolve re-reads the board once before refusing.
class Field(TypedDict):
    """One of the board's fields, as `index_fields` reads it off the host."""

    id: Value
    name: str
    data_type: Value
    options: dict[str, str]
    iterations: dict[str, str]


class Board(TypedDict):
    """The configured board, as `_resolve_board` reads it off the host."""

    id: Value
    number: Value
    owner: str
    fields: Block


_boards: dict[tuple[str, int], Board] = {}


def _get(value: Value, key: str, default: Value = None) -> Value:
    """`value.get(key, default)` on a value read off the host.

    Anything but a mapping raises the `AttributeError` that `.get` on it would.
    """
    if isinstance(value, dict):
        return value.get(key, default)
    raise AttributeError(f"'{type(value).__name__}' object has no attribute 'get'")


def _listed(values: Iterable[Value]) -> list[Value]:
    """`values` as a list of values, for an answer handed on as data."""
    return list(values)


def _as_int(value: Value) -> int:
    """`int(value)` for a value read off the host, raising what `int` would."""
    if isinstance(value, (str, int, float)):
        return int(value)
    raise TypeError(
        f"int() argument must be a string, a bytes-like object or a real number, "
        f"not '{type(value).__name__}'"
    )


def _item_number_of(item: Block) -> int:
    """The host's own number off an item `read_item` answered, which it holds to an `int`."""
    number = item["number"]
    if isinstance(number, int):
        return number
    raise TypeError(f"an item read carries {number!r} as its number")


def bind(configuration: _Bound | None) -> None:
    """Take the configuration for the operation about to run.

    `Port.invoke` calls this before every operation, so it is per call rather
    than per process and switching projects needs no reset.
    """
    global _bound
    _bound = configuration


def _configuration() -> _Bound:
    if _bound is None:
        raise ConfigError(
            "tracker.adapters.github_projects",
            "was asked for an operation before the port bound a configuration "
            "to it. Every operation is reached through `Port.invoke`, which "
            "binds first; a direct call bypasses the one place the project is "
            "stated.",
        )
    return _bound


def _repo() -> str:
    """The repository the issues behind the cards live in.

    A board can hold cards from several repositories, and this is the one the
    procedure files into and addresses an item by number in -- `host.repo`, which
    § 2 marks required. What is refused here is the shape, which nothing else
    checks.
    """
    repo = _configuration().get("host.repo")
    if not repo or str(repo).count("/") != 1:
        raise ConfigError(
            "host.repo",
            f"is `{repo}`, which is not `owner/name`. An item here is an issue in "
            "one repository with a card on the board, and every call addresses "
            "that repository by the pair, so a URL or a bare name has no reading "
            "this tracker could act on.",
        )
    return str(repo)


def _address() -> tuple[str, int]:
    """The board's own address: the owner it sits under and its number.

    Both are marked `required_when: tracker.kind = github-projects` on the
    surface, so a configuration that reached here states them; what is refused is
    a number that is not one, since the host's query takes an `Int` and a string
    would come back as a syntax error from the host rather than as a configuration
    this reader can name.
    """
    configuration = _configuration()
    owner = configuration.get("tracker.project.owner")
    stated = configuration.get("tracker.project.number")
    if not owner:
        raise ConfigError(
            "tracker.project.owner",
            "states no owner, so the board cannot be addressed. It is the user or "
            "organisation the project sits under, not the repository's owner, and "
            "the two differ wherever a board spans repositories.",
        )
    try:
        number = _as_int(stated)
    except (TypeError, ValueError):
        raise ConfigError(
            "tracker.project.number",
            f"is `{stated}`, which is not a project number. It is the small "
            "integer in the board's own URL -- never its node id, which this "
            "module resolves and nothing configures.",
        ) from None
    return str(owner), number


# --- the host, through one named seam ---------------------------------------


def _subprocess_gh(args: list[str], parse: bool) -> Value:
    """One host call. Every failure comes back as the contract's own exception.

    ⛔ `port.HostUnavailable` rather than a class of this module's: the port turns
    it into a `failed` outcome, and a role must be able to tell a broken call from
    a missing capability without knowing which tracker answered. The command is in
    every message, so a failure is reproducible by hand.
    """
    shown = "gh " + " ".join(args)
    try:
        done = subprocess.run(
            ["gh"] + args, capture_output=True, text=True, timeout=60, check=True
        )
    except FileNotFoundError:
        raise HostUnavailable(f"`gh` is not on PATH, so `{shown}` could not run") from None
    except subprocess.TimeoutExpired:
        raise HostUnavailable(f"`{shown}` timed out after 60s") from None
    except subprocess.CalledProcessError as error:
        stderr: object = error.stderr
        printed: object = error.stdout
        port.refuse_a_throttle(shown, str(printed or ""), str(stderr or ""))
        raise HostUnavailable(
            f"`{shown}` failed: {str(stderr).strip() or 'no stderr'}"
        ) from None
    if not parse:
        return done.stdout.strip()
    if not done.stdout.strip():
        raise HostUnavailable(f"`{shown}` answered with nothing where a body was expected")
    # ⛔ A body that is not one document is refused rather than parsed, for the
    # reason `_code_host_dependency.blockers_of` states.
    try:
        parsed: object = json.loads(done.stdout)
    except ValueError as error:
        raise HostUnavailable(
            f"`{shown}` answered something that is not one JSON document "
            f"({error}). An unreadable answer is not the same as a clean one."
        ) from None
    return config.as_value(parsed)


def _subprocess_probe(args: list[str]) -> tuple[int, str, str]:
    """One host call whose **failure** is the answer, as its three parts.

    ⛔ Separate from `_subprocess_gh` because that one turns every non-zero exit
    into the same refusal, and the one caller here needs three answers apart:
    present, absent by the host's own `404`, and could-not-be-established.
    """
    shown = "gh " + " ".join(args)
    try:
        done = subprocess.run(["gh"] + args, capture_output=True, text=True, timeout=30)
    except FileNotFoundError:
        raise HostUnavailable(f"`gh` is not on PATH, so `{shown}` could not run") from None
    except subprocess.TimeoutExpired:
        raise HostUnavailable(f"`{shown}` timed out after 30s") from None
    # ⛔ A refusal for a rate limit is none of the three answers: neither the
    # host's `404` nor a failure the caller reads as one, so it is raised here.
    if done.returncode != 0:
        port.refuse_a_throttle(shown, done.stdout, done.stderr)
    return done.returncode, done.stdout, done.stderr




# The two seams. ⛔ Named, rather than left as calls this module makes directly:
# what earns a test here is a parse, an ordering or a guard over the host's
# answers, and every one of those is unreachable from a suite that cannot answer
# as the host. ⚠️ **Both** of them, because one caller reads a failure rather than
# a body -- a path that went straight to the client would reach the live host
# from a suite that believes it reaches nothing. Rebound for the length of a case
# and restored, never for a process.
TRANSPORT: Callable[[list[str], bool], Value] = _subprocess_gh
PROBE = _subprocess_probe


def _gh(args: list[str], *, parse: bool = True) -> Value:
    return TRANSPORT(args, parse)


def _graphql(query: str, **variables: object) -> Value:
    """One GraphQL request, with its variables typed as the host's client wants.

    ⚠️ A variable whose value is `None` is **left off** rather than sent empty: an
    optional cursor is absent on the first page, and `-f after=` would send the
    empty string, which is a cursor the host rejects rather than no cursor at all.

    ⛔ An answer carrying an `errors` array is a failure even where the client
    exited zero. The client does exit non-zero on a GraphQL error -- measured, a
    project number nothing resolves comes back `NOT_FOUND` with exit 1 -- so this
    is the arm that stays correct if that ever stops being true, and it is the arm
    a substituted transport reaches.
    """
    args = ["api", "graphql", "-f", f"query={query}"]
    for name, value in variables.items():
        if value is None:
            continue
        # ⛔ A float is refused rather than sent. The client's typed field parses
        # an **integer** and leaves anything else a string -- measured, a `Float!`
        # variable comes back *provided invalid value* -- and the untyped field is
        # a string by definition, so there is no form a float can arrive in. The
        # one value that needs one is formatted into its document instead, and a
        # caller reaching here with a float would otherwise get the host's refusal
        # for a reason nothing in this module explains.
        if isinstance(value, float):
            raise ConfigError(
                f"tracker.operations.{name}",
                f"would send `{name}={value!r}` as a variable, which the host's "
                "client has no typed form for: it parses an integer and leaves a "
                "float a string. A value of this kind is written into its own "
                "document rather than handed in as a variable.",
            )
        flag = "-F" if isinstance(value, (int, bool)) else "-f"
        args += [flag, f"{name}={value}"]
    answer = _gh(args)
    if isinstance(answer, dict) and answer.get("errors"):
        messages = "; ".join(
            str(_get(error, "message", error)) for error in _must_list(answer["errors"])
        )
        # ⚠️ The query interface can answer a rate limit with a success status and
        # the limit's type in its errors, which is a throttle and not an error.
        port.refuse_a_throttle("gh api graphql", "", "\n".join(
            f"{_get(error, 'type', '')} {_get(error, 'message', '')}"
            for error in _must_list(answer["errors"])
        ))
        raise HostUnavailable(
            f"the host answered a GraphQL error rather than data: {messages}"
        )
    return _at(answer, "data")


# --- reading a list whole, or refusing it -----------------------------------


def _whole(connection: Value, what: str) -> list[Value]:
    """Every node of a connection this module asks for in one page.

    ⛔ A connection that claims another page is **refused**, because there is no
    cursor to follow in the shape it was asked in -- it is nested inside a single
    object rather than paged on its own. Returning the short list would be the
    silent truncation this module exists not to do: a duplicate check reads an
    answer that is missing items exactly as it reads a tracker that holds none.
    """
    if connection is None:
        raise HostUnavailable(
            f"the host answered no connection where {what} was expected, so the "
            "list could not be read at all -- which is not the same as its being "
            "empty."
        )
    nodes = _must_list(_get(connection, "nodes") or [])
    info = _get(connection, "pageInfo") or {}
    if _get(info, "hasNextPage"):
        raise HostUnavailable(
            f"{what} came back with {len(nodes)} node(s) and the host saying it "
            "has more, in a shape this module asks for in one page. The answer is "
            "refused rather than returned short."
        )
    return nodes


def _paged(fetch: Callable[[str | None], Value], what: str, first: Value = None) -> list[Value]:
    """Every node of a paged connection, following its cursor to the end.

    `fetch(cursor)` asks the host for one page and returns the connection, and
    `first` is a page already in hand -- the connection that arrived inside an
    answer this module had to make anyway. ⚠️ Without it the first page is asked
    for twice: measured on the board's own resolution, which read the project and
    then re-read it to get at page one of its fields.

    ⚠️ The
    measured defect this exists for: a first-page query reads as a complete
    answer, and the host's own paginate flag follows top-level pages rather than a
    nested items connection -- so a board that has passed the page size answers
    with a round number of items and nothing says so.

    ⛔ Three refusals rather than a short list: a page that claims a successor and
    names no cursor, a cursor the host repeats, and more pages than any real board
    has. Each of them is a loop or a truncation, and both read as data.
    """
    nodes: list[Value] = []
    cursor: str | None = None
    seen: set[str] = set()
    pages = 0
    # The page in hand is used once and then dropped, so an empty first page that
    # claims a successor still goes to the host for the next one.
    page, first = first, None
    while True:
        connection, page = (page, None) if page is not None else (fetch(cursor), None)
        if connection is None:
            raise HostUnavailable(
                f"the host answered no connection where {what} was expected."
            )
        nodes.extend(_must_list(_get(connection, "nodes") or []))
        info = _get(connection, "pageInfo") or {}
        if not _get(info, "hasNextPage"):
            return nodes
        named = _get(info, "endCursor")
        if not named:
            raise HostUnavailable(
                f"{what}: the host says there is another page and named no cursor, "
                f"after {len(nodes)} node(s). The answer is refused rather than "
                "returned short -- a list cut here reads as a complete one."
            )
        if not isinstance(named, str):
            raise HostUnavailable(
                f"{what}: the host named the next page by {named!r}, which is not "
                f"a cursor, after {len(nodes)} node(s)."
            )
        cursor = named
        if cursor in seen:
            raise HostUnavailable(
                f"{what}: the host handed back a cursor it had already given, so "
                "following it would read the same page forever."
            )
        seen.add(cursor)
        pages += 1
        if pages > MAX_PAGES:
            raise HostUnavailable(
                f"{what}: more than {MAX_PAGES} pages, which is past any real "
                "board and reads as a cursor that never ends."
            )


# --- the board, resolved by name in one place -------------------------------

BOARD_QUERY = """
query Board($owner:String!, $number:Int!, $after:String) {
  repositoryOwner(login:$owner) {
    __typename
    ... on User { projectV2(number:$number) { ...boardFacts } }
    ... on Organization { projectV2(number:$number) { ...boardFacts } }
  }
}
fragment boardFacts on ProjectV2 {
  id
  number
  title
  fields(first:100, after:$after) {
    pageInfo { hasNextPage endCursor }
    nodes {
      __typename
      ... on ProjectV2FieldCommon { id name dataType }
      ... on ProjectV2SingleSelectField { id name options { id name } }
      ... on ProjectV2IterationField {
        id
        name
        configuration { iterations { id title } }
      }
    }
  }
}
"""


def _board_payload(owner: str, number: int, cursor: Value) -> Value:
    """One page of the board's own facts, as the host answers them.

    ⛔ Addressed through `repositoryOwner` with a fragment on each of the two
    owner kinds, rather than by asking whether the owner is a user or an
    organisation first. The surface states one `project.owner` and does not say
    which kind it is -- measured, asking `user(login:)` for an organisation's
    login answers `null` **and** a `NOT_FOUND` error, which arrives here as a
    failed call: a guess therefore costs a round trip and a refusal about the
    wrong thing, while the owner interface answers either kind in one.
    """
    owned = _at(_graphql(BOARD_QUERY, owner=owner, number=number, after=cursor), "repositoryOwner")
    if owned is None:
        raise HostUnavailable(
            f"no user or organisation named `{owner}` answers on this host, so "
            "`tracker.project.owner` addresses nothing."
        )
    board = _get(owned, "projectV2")
    if board is None:
        raise HostUnavailable(
            f"`{owner}` has no project number {number} this credential can see. "
            "That is the board's own number from its URL, and a board somebody "
            "else owns is invisible rather than refused."
        )
    return board


def index_fields(nodes: list[Value]) -> dict[str, Block]:
    """`field name -> the field's own facts`, as the host stated them.

    ⛔ Every id in the answer is the host's. Nothing here composes one, and the
    names are the configuration's -- which is the whole of `resolve: by_name`.

    A single-select field carries its options by name, and an iteration field its
    iterations by title, for the same reason: both are addressed by id in a write
    and named by a person everywhere else.
    """
    fields: dict[str, Block] = {}
    for node in nodes:
        name = _get(node, "name")
        if not name:
            continue
        options: Block = {
            _must_text(_at(option, "name")): _must_text(_at(option, "id"))
            for option in _must_list(_get(node, "options") or [])
        }
        iterations: Block = {
            _must_text(_at(iteration, "title")): _must_text(_at(iteration, "id"))
            for iteration in _must_list(
                _get(_get(node, "configuration") or {}, "iterations") or []
            )
        }
        fields[_must_text(name)] = {
            "id": _get(node, "id"),
            "name": _must_text(name),
            "data_type": _get(node, "dataType"),
            "options": options,
            "iterations": iterations,
        }
    return fields


def _texts_by_name(value: Value) -> dict[str, str]:
    """A name-to-id mapping `index_fields` built, read back as text."""
    return {name: _must_text(one) for name, one in _must_block(value).items()}


def _field_of(value: Value) -> Field:
    """One of the fields `index_fields` built, read back as the facts it holds."""
    held = _must_block(value)
    return {
        "id": held.get("id"),
        "name": _must_text(held.get("name")),
        "data_type": held.get("data_type"),
        "options": _texts_by_name(held.get("options")),
        "iterations": _texts_by_name(held.get("iterations")),
    }


def _resolve_board(owner: str, number: int) -> Board:
    board = _board_payload(owner, number, None)
    nodes = _paged(
        lambda cursor: _at(_board_payload(owner, number, cursor), "fields"),
        what=f"the fields of project {number}",
        first=_at(board, "fields"),
    )
    return {
        "id": _at(board, "id"),
        "number": _get(board, "number", number),
        "owner": owner,
        "fields": {name: field for name, field in index_fields(nodes).items()},
    }


def _board(*, again: bool = False) -> Board:
    """The configured board, resolved once per address.

    `again=True` re-reads it, which is the one answer to a name that does not
    resolve: a column or an option added after this process started is absent from
    a board resolved before it existed, and refusing on a stale reading would be a
    refusal about the host's state at the wrong moment.
    """
    owner, number = _address()
    if again or (owner, number) not in _boards:
        _boards[(owner, number)] = _resolve_board(owner, number)
    return _boards[(owner, number)]


def _field(name: str, *, key: str) -> Field:
    """One of the board's fields, by name, re-reading the board before refusing."""
    board = _board()
    if name not in board["fields"]:
        board = _board(again=True)
    if name not in board["fields"]:
        raise ConfigError(
            key,
            f"names the field `{name}`, which project {board['number']} does not "
            f"have. Its fields are: {', '.join(sorted(board['fields'])) or 'none'}. "
            "A field is addressed by name here and the id is read from the board, "
            "so this is a name the board does not answer to rather than an id gone "
            "stale.",
        )
    return _field_of(board["fields"][name])


def _status_field() -> Field:
    """The field a status lives in, named by the configuration.

    ⛔ Not defaulted. § 3 states `status_field` is deliberately not required --
    a project whose states nobody moves needs no mapping -- so an absent name is a
    legitimate configuration right up to the moment a move is asked for, which is
    here. The refusal names the key rather than guessing a column, because a board
    can hold several single-select fields and writing the wrong one moves the card
    somewhere nobody asked for.
    """
    name = _configuration().get(STATUS_FIELD_NAME)
    if not name:
        raise ConfigError(
            STATUS_FIELD_NAME,
            "states no field, so there is no column to write a status into. A "
            "board holds its states in a field of its own and § 4.2's `statuses` "
            "name that field's options, so the move cannot be made from the status "
            "words alone.",
        )
    return _field(str(name), key=STATUS_FIELD_NAME)


def _option_id(field: Field, word: str, *, key: str) -> str:
    """The option id for one of a single-select column's names.

    ⛔ **The key is the caller's**, because the same resolution answers for two
    different statements: a status word comes from `statuses` (§ 4.2) and any other
    column's value comes from the facet that points at that column. A refusal that
    always named `statuses` would send somebody to the wrong part of their
    configuration for every column but one.

    ⚠️ The board is re-read once before refusing: an option added after this
    process started is absent from a board resolved before it existed.
    """
    if word in field["options"]:
        return field["options"][word]
    refreshed = _field(field["name"], key=key)
    if word in refreshed["options"]:
        return refreshed["options"][word]
    raise ConfigError(
        key,
        f"names `{word}`, which the `{field['name']}` field has no option for. Its "
        f"options are: {', '.join(sorted(refreshed['options'])) or 'none'}. A value "
        "here is one of that column's options by name; add the option to the board "
        "or name one it already has.",
    )


def _as_number(value: object, *, key: str) -> float:
    """A value a number column can hold, or a refusal naming the column.

    ⛔ Both refusals are stated here rather than at the write: the value is
    formatted into its document, so a word the host would read as a syntax error
    has to be refused before anything is built -- and the caller is the only place
    that knows which column was asked for.
    """
    try:
        if not isinstance(value, (str, bytes, bytearray, SupportsFloat, SupportsIndex)):
            raise TypeError(f"float() argument must be a string or a real number, not "
                            f"'{type(value).__name__}'")
        number = float(value)
    except (TypeError, ValueError):
        raise ConfigError(
            key,
            f"was handed `{value!r}` for a number column, which is not a number. "
            "The column's own type is what the value is shaped to, so this is a "
            "facet writing the wrong kind of thing rather than a host refusal.",
        ) from None
    if number != number or number in (float("inf"), float("-inf")):
        raise ConfigError(
            key,
            f"was handed `{value!r}` for a number column, which is not finite. The "
            "value is formatted into the request, and a word the host would read as "
            "a syntax error is refused here instead.",
        )
    return number


# What a date column holds. ⛔ Held here rather than left to the host: a date is
# the one value this module sends as an opaque string, so an unparseable one comes
# back as a GraphQL error naming the scalar and not the column a facet pointed at.
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _as_date(value: object, *, key: str) -> str:

    if not ISO_DATE.match(str(value)):
        raise ConfigError(
            key,
            f"was handed `{value!r}` for a date column, which is not a date in "
            "`YYYY-MM-DD`. That is the form the host's own scalar takes, and a "
            "refusal naming the column is more use than one naming the scalar.",
        )
    return str(value)


# --- the item ---------------------------------------------------------------

# What a card's values are asked for with, stated **once** and formatted into
# every query that reads them. ⛔ Not written out per query: two copies of one
# selection are two statements allowed to disagree, and the one that drifts is
# whichever query a reader was not looking at -- a value type added to one and
# not the other reads as a column with no value rather than as an omission.
VALUE_FACTS = """
fragment valueFacts on ProjectV2ItemFieldValue {
  __typename
  ... on ProjectV2ItemFieldSingleSelectValue {
    name
    optionId
    field { ... on ProjectV2FieldCommon { name } }
  }
  ... on ProjectV2ItemFieldTextValue {
    text
    field { ... on ProjectV2FieldCommon { name } }
  }
  ... on ProjectV2ItemFieldNumberValue {
    number
    field { ... on ProjectV2FieldCommon { name } }
  }
  ... on ProjectV2ItemFieldDateValue {
    date
    field { ... on ProjectV2FieldCommon { name } }
  }
  ... on ProjectV2ItemFieldIterationValue {
    title
    iterationId
    field { ... on ProjectV2FieldCommon { name } }
  }
}
"""

ITEM_QUERY = VALUE_FACTS + """
query Item($owner:String!, $name:String!, $number:Int!) {
  repository(owner:$owner, name:$name) {
    issueOrPullRequest(number:$number) {
      __typename
      ... on Issue {
        id
        number
        title
        body
        state
        url
        labels(first:100) { pageInfo { hasNextPage endCursor } nodes { name } }
        assignees(first:100) { pageInfo { hasNextPage endCursor } nodes { login } }
        projectItems(first:100, includeArchived:true) {
          pageInfo { hasNextPage endCursor }
          nodes {
            id
            isArchived
            project { number }
            fieldValues(first:100) {
              pageInfo { hasNextPage endCursor }
              nodes { ...valueFacts }
            }
          }
        }
      }
    }
  }
}
"""

# What each value type carries its value in. ⛔ Read as a mapping rather than a
# chain of conditions, because the defect it replaces is a missing arm reading as
# an empty field: a value type nobody mapped came back as *no value*, which is the
# answer a card with an empty column gives.
VALUE_KEYS = {
    "ProjectV2ItemFieldSingleSelectValue": "name",
    "ProjectV2ItemFieldTextValue": "text",
    "ProjectV2ItemFieldNumberValue": "number",
    "ProjectV2ItemFieldDateValue": "date",
    "ProjectV2ItemFieldIterationValue": "title",
}


def values_by_field(nodes: list[Value]) -> Block:
    """`field name -> the value on this card`, every field from one read.

    ⛔ This is the answer to the host's refusal of two by-name field reads in one
    query: nothing here asks for a field by name, so there is no alias to get
    wrong and two fields cost one request rather than two.

    ⚠️ A value whose type this module does not map is carried as the typename
    rather than dropped. A field read as absent and a field read as a shape nobody
    mapped are two different facts, and the second one silently became the first
    when the mapping was a chain of conditions.
    """
    values: Block = {}
    for node in nodes:
        name = _get(_get(node, "field") or {}, "name")
        if not name:
            continue
        typename = _get(node, "__typename")
        if isinstance(typename, str) and typename in VALUE_KEYS:
            values[_must_text(name)] = _get(node, VALUE_KEYS[typename])
        else:
            values[_must_text(name)] = {"unmapped": typename}
    return values


def _card(item: Value, number: object) -> Value:
    """The card this item has on the configured board, or `None` for no card.

    ⛔ An issue with no card is a fact and not a failure: it is on the host and off
    the board, which is what a role sees between a filing that could not finish
    and an item somebody added by hand. Every operation that needs a card says so
    where it needs one.
    """
    _, wanted = _address()
    cards = _whole(_get(item, "projectItems"), f"the cards of item #{number}")
    for card in cards:
        if _get(_get(card, "project") or {}, "number") == wanted:
            return card
    return None


def read_item(number: object) -> Block:
    """The item's own facts and its card's, in one call.

    ⛔ **Guarded against a pull request number**, by the host's own typename
    rather than by sniffing a URL: `issueOrPullRequest` says which of the two a
    number names, and the two share one sequence here. Measured on a live
    repository -- a merged pull request's number answers `__typename:
    PullRequest`, `state: MERGED`, a word no `statuses` list contains. Every
    operation here that **calls the host** resolves its number through this
    function, which is what makes one guard cover all of them, the writes among
    them being why; the two that make no call are named as such where they are
    defined.

    ⚠️ A number the repository does not have answers `null` **and** a `NOT_FOUND`
    error, so it arrives as a failed call rather than here. The `null` arm below is
    the one that stays correct if that stops being true.
    """
    owner, name = _repo().split("/")
    # ⛔ Refused as a configuration rather than let out as a `ValueError`. The
    # port passes every value from an invocation as text and catches only the
    # contract's own exceptions, so a non-numeric argument reached the operator as
    # a traceback where § 3 states three answers and none of them is one -- the
    # same contract this module's own dispatch was repaired for. ⚠️ Every
    # operation here that calls the host routes through this function, so the
    # refusal covers all of those rather than one.
    # ⚠️ Decimal digits rather than whatever `int()` accepts, and the shapes it
    # would have accepted are the cases in this kind's suite. ⛔ `isdecimal` and
    # not `isdigit`: a superscript answers `isdigit` and then raises in `int`,
    # which is the traceback this guard exists to replace.
    # ⚠️ Positive, for `item_number`'s own reason.
    addressed = number if isinstance(number, int) and not isinstance(number, bool) else None
    if addressed is None and isinstance(number, str) and number.isdecimal():
        addressed = int(number)
    if addressed is not None and addressed <= 0:
        addressed = None
    if addressed is None:
        raise ConfigError(
            "tracker.operations.read_item",
            f"was handed {number!r}, which is not an item number. This tracker "
            "numbers its items, and a value that is not one addresses nothing -- "
            "so it is refused here rather than reaching the host as a query it "
            "cannot answer.",
        )
    answer = _graphql(ITEM_QUERY, owner=owner, name=name, number=addressed)
    found = _get(_get(answer, "repository") or {}, "issueOrPullRequest")
    if found is None:
        raise HostUnavailable(
            f"the host answered nothing for #{number} in {owner}/{name}, so "
            "whether it is an item, a pull request or absent could not be told. An "
            "unreadable answer is not the same as a clean one."
        )
    typename = _get(found, "__typename")
    if typename != "Issue":
        raise HostUnavailable(
            f"#{number} in {owner}/{name} is a {typename} and not a work item -- "
            "the host numbers both in one sequence. A role holding a pull request "
            "number has the wrong identifier, which is a different fault from an "
            "item that does not exist."
        )
    # ⛔ And the answer's own number, which every operation here that calls the
    # host reads back off this answer: the sibling kind's guard, for its reason.
    # ⚠️ A bool is an `int`, so the arm says so, as the identifier arms below do.
    answered = _get(found, "number")
    if not isinstance(answered, int) or isinstance(answered, bool) \
            or answered <= 0:
        raise HostUnavailable(
            f"the host answered for #{number} in {owner}/{name} with no number, so "
            "what it answered for could not be established."
        )
    card = _card(found, number)
    fields: Block = (
        values_by_field(_whole(_get(card, "fieldValues"), f"the fields of #{number}'s card"))
        if card
        else {}
    )
    status_name = _configuration().get(STATUS_FIELD_NAME)
    item: Block = {
        "number": _at(found, "number"),
        "title": _get(found, "title"),
        "body": _get(found, "body"),
        "state": _get(found, "state"),
        "url": _get(found, "url"),
        "id": _get(found, "id"),
        "labels": _whole(_get(found, "labels"), f"the labels of #{number}"),
        "assignees": _whole(_get(found, "assignees"), f"the assignees of #{number}"),
        "on_board": card is not None,
        "card": {"id": _at(card, "id"), "archived": _get(card, "isArchived")} if card else None,
        "fields": fields,
        # ⚠️ `None` where the configuration names no status field, which reads
        # apart from `None` for a card whose column is empty only by asking the
        # configuration -- so both are reported rather than collapsed.
        "status": fields.get(str(status_name)) if status_name else None,
    }
    # ⛔ Asked only where § 4.1's carrier is the host's own, so a project carrying
    # its type elsewhere spends no call on it and its answer has no such key.
    if native_type.carried(_configuration()):
        item["type"] = native_type.type_of(_gh, _repo(), answered)
    return item


def item_number(item: object, *, operation: str = "item_number") -> int:
    """The identifier the branch name and the pull request carry.

    ⚠️ Makes **no host call**, so the pull-request guard does not apply: an `int`
    is returned as given. The card's node id is not this -- a branch name and a
    pull request body carry the issue's number, and the card is addressed by id
    only inside this module.
    """
    # ⛔ Every shape the port passes, which includes text: the first form
    # subscripted anything that was not an `int`, so the ordinary CLI argument
    # came back as a `TypeError` -- from the one operation that cannot fail for
    # any other reason. The refusal is the sibling kind's, for its reason.
    # ⛔ The sibling kind's arms, for their reasons: positive, no bool, and a
    # mapping only where it carries a number this can read.
    carried: object = None
    if isinstance(item, dict):
        pairs: dict[str, object] = item
        carried = pairs.get("number")
    for handed in (item, carried):
        if isinstance(handed, int) and not isinstance(handed, bool) and handed > 0:
            return handed
        if isinstance(handed, str) and handed.strip().isdecimal() \
                and int(handed.strip()) > 0:
            return int(handed.strip())
    raise ConfigError(
        f"tracker.operations.{operation}",
        f"was handed {item!r}, which carries no item number. This operation "
        "reads an identifier out of what it was given and makes no call, so "
        "there is nothing to resolve a value of another shape against.",
    )


# --- searching the board ----------------------------------------------------

ITEMS_QUERY = VALUE_FACTS + """
query Items($owner:String!, $number:Int!, $after:String) {
  repositoryOwner(login:$owner) {
    ... on User { projectV2(number:$number) { items(first:100, after:$after) { ...itemPage } } }
    ... on Organization {
      projectV2(number:$number) { items(first:100, after:$after) { ...itemPage } }
    }
  }
}
fragment itemPage on ProjectV2ItemConnection {
  totalCount
  pageInfo { hasNextPage endCursor }
  nodes {
    id
    isArchived
    type
    content {
      __typename
      ... on Issue {
        number
        title
        state
        stateReason
        url
        labels(first:100) { pageInfo { hasNextPage endCursor } nodes { name } }
      }
      ... on PullRequest { number title state url }
      ... on DraftIssue { title }
    }
    fieldValues(first:100) {
      pageInfo { hasNextPage endCursor }
      nodes { ...valueFacts }
    }
  }
}
"""

# The same read with each card's body in it, asked only where a search matches
# terms in the body (§ 3). ⚠️ Not the default read: every body on the board in one
# listing is what a search matching titles alone never needed.
ITEMS_WITH_BODIES_QUERY = (
    ITEMS_QUERY.replace("        title\n        state\n", "        title\n        body\n        state\n", 1)
    .replace("... on PullRequest { number title state url }",
             "... on PullRequest { number title body state url }", 1)
    .replace("... on DraftIssue { title }", "... on DraftIssue { title body }", 1)
)

# The texts a term is matched in, by § 3's names, each the key a card entry
# carries it under. ⚠️ Before `tracker.search.texts` existed the title alone was
# matched, which is what a project stating none keeps.
SEARCHABLE = ("title", "body")
SEARCHED_BEFORE = ("title",)

# What a card's content is, by the host's typename. A board holds all three, and
# only the first is addressable by the number a role carries.
CONTENT_KINDS = {
    "Issue": "issue",
    "PullRequest": "pull_request",
    "DraftIssue": "draft",
}


def card_entry(node: Value, status_field: str | None) -> Block:
    """One card, in the shape a candidate is judged in.

    ⚠️ A draft card and a pull request card are carried with their kind named and
    **no number**, rather than dropped: a draft saying the same thing as the item
    about to be filed is the duplicate most worth finding, and a list that quietly
    omits it answers the duplicate question wrongly. A role reads `kind` to know
    what it can address.
    """
    content = _must_block(_get(node, "content") or {})
    typename = content.get("__typename")
    fields = values_by_field(_whole(_get(node, "fieldValues"), "a card's fields"))
    labels = (
        _whole(content.get("labels"), f"the labels of #{content.get('number')}")
        if "labels" in content
        else []
    )
    entry: Block = {
        "kind": CONTENT_KINDS.get(typename, typename) if isinstance(typename, str) else typename,
        "number": content.get("number"),
        "title": content.get("title"),
        "state": content.get("state"),
        "state_reason": content.get("stateReason"),
        "url": content.get("url"),
        "labels": labels,
        "card": {"id": _get(node, "id"), "archived": _get(node, "isArchived")},
        "fields": fields,
        "status": fields.get(status_field) if status_field else None,
    }
    # ⛔ A body that was not read is left out rather than carried as `None`: an
    # unread body is never a card with an empty one.
    if "body" in content:
        entry["body"] = content.get("body")
    return entry


def matches(
    entry: Block,
    words: list[str],
    labels: list[str],
    fields: Block,
    texts: list[str] | tuple[str, ...] = ("title",),
) -> bool:
    """Whether one card answers the query.

    ⛔ Matched on the title and the card's own field values, which is what a board
    read gives: a body is one read per card and the layer that judges a candidate
    does that read itself. ⚠️ Stated on the answer as `matched_on`, so a filing
    role reporting a duplicate check reports what the check covered rather than
    what a reader assumes it did.

    ⚠️ **Every term is a substring, in any order and whatever the case** -- so
    `number 42` matches *item number 142* as well as *item number 42*. That
    direction is deliberate: this is the duplicate check, and the failure that
    costs something is a near-duplicate the search did not surface, not a
    candidate the role reads and sets aside.

    ⛔ **A term matches in any of the texts searched** (§ 3), and a field holding
    several values matches when any one of them is the value asked for.
    """
    if not coverage.term_in(words, [config.as_text(entry.get(text)) for text in texts]):
        return False
    carried = {_get(label, "name") for label in _must_list(entry.get("labels") or [])}
    if any(label not in carried for label in labels):
        return False
    for name, value in (fields or {}).items():
        if not coverage.holds(_get(entry["fields"], name), value):
            return False
    return True


def search_items(
    terms: str | None = None,
    *,
    labels: list[str] | None = None,
    fields: Block | None = None,
    limit: int = 100,
) -> Block:
    """The cards a query matches, across every state the board holds.

    **Terms, or a field's value with no terms at all, or both** -- which on this
    tracker is the board's own columns, so a field's value is a first-class query
    rather than a label standing in for one.

    ⛔ **No state argument, by construction.** § 3 states the operation across
    every state the tracker holds: the whole board is read and nothing filters by
    status unless the caller asks for that column by name.

    ⛔ **The board is read whole.** Every page is followed, so `at_limit` here is
    exact -- it says the **matches** were cut by the bound, never that the read
    was. ⚠️ That is the one place this answer differs from the implementation next
    door, which cannot tell a result that fills the bound from one the bound cut.

    ⚠️ **Whole is whole as the host answered, and that is not the same as current.**
    Measured: a card added seconds earlier is **absent** from this list while the
    issue's own card list already carries it, and the host's own `totalCount`
    agrees with the short page -- four of four, with the fifth card missing and
    `hasNextPage` false. So the omission is invisible to anything this module can
    read, no guard here can catch it, and the honest statement is this one: a
    filing role searching immediately after a filing may not see what it just
    filed. ⛔ Nothing in this module waits on an index to make that go away: the
    card's existence is established from the item's own read, which is where
    `create_item` confirms it.

    ⛔ **An unknown field name or an unknown label is refused, never answered with
    an empty list.** Both come back empty from a board that holds the thing and
    from a board that does not, and this is the one search the filing role
    performs: the two readings are a duplicate check that found nothing and a
    duplicate check that never ran. ⚠️ The labels are checked only where the
    answer *is* empty -- a hit proves the label exists and spends no call proving
    it -- while a field name is checked against the board already resolved, which
    costs nothing.

    ⛔ **The texts a term is matched in are `tracker.search.texts`** (§ 3): the
    title from the board read, and the body by asking the same read for it --
    where it is asked for and only then. ⚠️ A field listed in
    `tracker.search.fields` that the board does not have is refused naming that
    list, since the list is what said it could be asked about.
    """
    owner, number = _address()
    stated = _configuration().get(STATUS_FIELD_NAME)
    status_field = str(stated) if stated else None
    listed = coverage.stated_fields(_configuration())
    for name in (fields or {}):
        _field(name, key=coverage.FIELDS_KEY if name in listed
               else f"tracker.project.field.{name}")
    words = [word for word in (terms or "").lower().split() if word]
    searched, missed = coverage.coverage(
        _configuration(), reachable=SEARCHABLE, default=SEARCHED_BEFORE, terms=bool(words)
    )
    bodies = bool(words) and "body" in searched
    nodes = _paged(
        lambda cursor: _page(owner, number, cursor, bodies=bodies),
        what=f"the items of project {number}",
    )
    entries = [card_entry(node, status_field) for node in nodes]
    matched: list[Value] = [
        entry for entry in entries
        if matches(entry, words, labels or [], fields or {}, searched)
    ]
    if labels and not matched:
        unknown = [label for label in labels if not _label_exists(_repo(), label)]
        if unknown:
            raise HostUnavailable(
                f"nothing on project {number} carries "
                f"{', '.join(repr(label) for label in labels)}, and "
                f"{', '.join(repr(label) for label in unknown)} is not a label "
                f"{_repo()} has -- so the empty answer is this search never "
                "running, not this board holding no such item."
            )
    return coverage.reported({
        "terms": terms or "",
        "labels": _listed(labels or []),
        "fields": dict(fields or {}),
        "matched_on": "the searched texts, labels and field values",
        "scanned": len(entries),
        "limit": limit,
        "at_limit": len(matched) > limit,
        "items": matched[:limit],
    }, searched, missed)


def _page(owner: str, number: int, cursor: Value, *, bodies: bool = False) -> Value:
    query = ITEMS_WITH_BODIES_QUERY if bodies else ITEMS_QUERY
    owned = _at(_graphql(query, owner=owner, number=number, after=cursor), "repositoryOwner")
    if owned is None or _get(owned, "projectV2") is None:
        raise HostUnavailable(
            f"`{owner}` has no project number {number} this credential can see, so "
            "its items could not be read."
        )
    return _at(owned, "projectV2", "items")



def _label_exists(repo: str, label: str) -> bool:
    """Whether the repository has this label, asked for by name.

    ⛔ Not through `_gh`, because the interesting answer here is a **failure**: the
    host's `404` is what *absent* looks like. So the three cases are separated --
    present, absent, and could-not-be-established -- and only the third raises.

    ⚠️ Asked for by name rather than looked up in a listing: a listing takes a
    bound, and a label past that bound comes back absent from an answer that
    reports no truncation.
    """
    code, _body, stderr = PROBE(["api", f"repos/{repo}/labels/{label}", "--jq", ".name"])
    if code == 0:
        return True
    if NOT_FOUND in stderr:
        return False
    raise HostUnavailable(
        f"`gh api repos/{repo}/labels/{label}` failed with neither a label nor a "
        f"`404`: {stderr.strip() or 'no stderr'}. Whether this repository has "
        "that label could not be established, which is not the same as it not "
        "having it."
    )


# --- writing ----------------------------------------------------------------

ADD_CARD = """
mutation AddCard($project:ID!, $content:ID!) {
  addProjectV2ItemById(input:{projectId:$project, contentId:$content}) {
    item { id }
  }
}
"""

# One document per value kind, each taking the value as a **typed scalar**.
#
# ⛔ Measured against the live host: handing the whole value object in as one
# variable is refused -- `Variable $value of type ProjectV2FieldValue! was
# provided invalid value` -- because the client sends a variable as a string and
# the host wants an input object. ⚠️ And the fix is not to build the input by
# pasting the value into the document: a scalar variable per kind lets the host do
# the typing and leaves nothing to quote. So the column's own `dataType` chooses
# the document, which is the same dispatch `WRITES` below states once.
_SET_VALUE = """
mutation %(name)s($project:ID!, $card:ID!, $field:ID!, $%(variable)s:%(type)s!) {
  updateProjectV2ItemFieldValue(
    input:{
      projectId:$project, itemId:$card, fieldId:$field,
      value:{%(key)s:$%(variable)s}
    }
  ) {
    projectV2Item { id }
  }
}
"""


def _document(template: str, parts: dict[str, str]) -> str:
    """`template` with its `%(name)s` places filled from `parts`."""
    return template % parts


SET_OPTION = _document(_SET_VALUE, {
    "name": "SetOption", "variable": "option", "type": "String",
    "key": "singleSelectOptionId",
})
SET_TEXT = _document(
    _SET_VALUE, {"name": "SetText", "variable": "text", "type": "String", "key": "text"}
)
SET_DATE = _document(
    _SET_VALUE, {"name": "SetDate", "variable": "date", "type": "Date", "key": "date"}
)

# ⛔ The one value that cannot travel as a variable at all. Measured against the
# live host: the client's typed field parses an integer and leaves anything else a
# **string**, so `Float!` comes back as *provided invalid value* -- and the
# untyped field is a string by definition. So the number is formatted into the
# document, which is safe for exactly one reason and it is not a general one: the
# value is a `float` by then, so it cannot carry a quote, a brace or a second
# field, and a non-finite one is refused rather than formatted.
SET_NUMBER = """
mutation SetNumber($project:ID!, $card:ID!, $field:ID!) {
  updateProjectV2ItemFieldValue(
    input:{
      projectId:$project, itemId:$card, fieldId:$field,
      value:{number:%(number)s}
    }
  ) {
    projectV2Item { id }
  }
}
"""


# `dataType -> the document that writes it, and the variable it carries the value
# in`. ⛔ A mapping rather than a chain, for the reason the value **reader** is
# one: a kind with no arm reads as a column nobody can write, and the refusal has
# to name the type rather than fall through to the text form and write something
# plausible. ⚠️ A `None` variable is the number, which has no typed form to travel
# in and is formatted into its own document instead.
WRITES: dict[str, tuple[str, str | None]] = {
    SINGLE_SELECT: (SET_OPTION, "option"),
    TEXT: (SET_TEXT, "text"),
    DATE: (SET_DATE, "date"),
    NUMBER: (SET_NUMBER, None),
}


def _write_value(card: str, field: Field, value: object) -> None:
    """One field value written, in the shape the column's own type takes.

    ⛔ The value arrives **already shaped and already refused** -- an option id
    resolved by name, a finite number, a date in the host's form -- because the
    caller is where the column a facet pointed at is known, and a refusal that
    could not name it sends somebody to the wrong configuration.
    """
    kind = field["data_type"]
    if not isinstance(kind, str):
        raise KeyError(kind)
    document, variable = WRITES[kind]
    variables: dict[str, object]
    if variable is None:
        document, variables = _document(document, {"number": repr(value)}), {}
    else:
        variables = {variable: value}
    _graphql(
        document,
        project=_board()["id"],
        card=card,
        field=field["id"],
        **variables,
    )


def create_item(
    title: str,
    body: str,
    labels: list[str] | None = None,
    *,
    type: str | None = None,
    grouping_value: str | None = None,
) -> Block:
    """A new item: the issue, then its card on the board.

    ⚠️ **Two writes, and the first one is what makes the item exist.** A card that
    cannot be added leaves an item on the host and off the board -- which is the
    filing role's own rule that an item exists the moment `create_item` returns,
    so the failure is reported and the create is never retried.

    ⛔ **No status is written here.** The copies measured did create, add and set
    status in one step; the port splits the last one off because a status is asked
    for by **role** (§ 4.2) and this operation has no role to resolve -- the filing
    role's own advance does that, through `set_state`, and a card this leaves with
    an empty column is a card whose status nobody has claimed yet.

    The type goes on with the issue where the filing states one (§ 4.1): it belongs
    to the issue, and a board draws its cards over it.

    ⛔ So does the grouping, where the filing names one: the milestone § 4.8's
    value names, resolved through the listing and refused by name before anything
    is filed where this repository holds none (§ 3).
    """
    args = ["issue", "create", "--repo", _repo(), "--title", title, "--body", body]
    args += native_type.flags(_gh, _configuration(), _repo(), type)
    if grouping_value is not None:
        held = milestone.named(_repository_milestones(), grouping_value, _repo())
        args += ["--milestone", str(held["title"])]
    for label in labels or []:
        args += ["--label", label]
    url = _gh(args, parse=False)
    tail = str(url).rstrip("/").rsplit("/", 1)[-1]
    if not tail.isdecimal() or int(tail) <= 0:
        raise HostUnavailable(
            f"`gh issue create` answered `{url!r}`, whose last path segment is not "
            "a number, so the created item cannot be addressed."
        )
    item = read_item(int(tail))
    if not item["on_board"]:
        _graphql(ADD_CARD, project=_board()["id"], content=item["id"])
        item = read_item(int(tail))
    # ⛔ After the card, so a type that did not land leaves no item off the board.
    return native_type.hold(item, type)


def _require_card(item: Block) -> str:
    owner, number = _address()
    if not item["on_board"]:
        raise HostUnavailable(
            f"#{item['number']} has no card on project {number} under `{owner}`, so "
            "there is no column to write. Adding it to the board is a different act "
            "from moving it, and this operation does not take one for the other: "
            "file through `create_item`, or add the existing item to the board."
        )
    return _must_text(_at(item, "card", "id"))


def set_state(number: int | str, *, status: str) -> Block:
    """Move the card to a column, by name.

    ⚠️ `status` is the **status word the port resolved from the role it was asked
    for** (§ 4.2) -- a role never names it and this adapter never guesses it.

    ⛔ **The board's column, never the issue's own state.** An issue being open or
    closed is a different fact on this tracker, written by the host's automation
    off a merged pull request; a `statuses` list here names this field's options.

    ⛔ Idempotent, by reading before writing -- which is also the pull-request
    guard for this operation. A card already in the column is returned unwritten,
    so a role advancing to a role the item already holds spends no write.
    """
    field = _status_field()
    option = _option_id(field, status, key="statuses")
    item = read_item(number)
    if item["status"] == status:
        return item
    card = _require_card(item)
    _write_value(card, field, option)
    return read_item(number)


def set_field(number: int | str, field: str, value: Value) -> Block:
    """A value written onto the card, where a facet states the column.

    The operation § 4.3's estimate and § 4.5's date reach a board through. ⛔ The
    column is addressed **by name** like every other id here, and the value's shape
    is taken from the field's own `dataType` rather than from the value handed in:
    a number written into a text column is accepted by the host and read back by
    nobody.

    ⛔ A column the host writes itself -- the title, the labels, the assignees, the
    repository, the stamps -- is refused naming it and its type, because a facet
    pointing there is pointing at a value this procedure cannot own.
    """
    key = f"tracker.project.field.{field}"
    column = _field(field, key=key)
    kind = column["data_type"]
    if kind not in WRITABLE:
        raise ConfigError(
            key,
            f"is a `{kind}` field, which this tracker does not let a value be "
            f"written into. Writable here are: {', '.join(WRITABLE)}. A facet "
            "pointing at this column is pointing at something the host maintains, "
            "and the value belongs in a column of its own.",
        )
    # ⛔ Shaped and refused here, where the column is named. Each arm is one
    # statement of what that column can hold, and the text arm is the only one
    # with nothing to refuse -- a column that takes any string takes this one.
    shaped: object
    if kind == SINGLE_SELECT:
        shaped = _option_id(column, str(value), key=key)
    elif kind == NUMBER:
        shaped = _as_number(value, key=key)
    elif kind == DATE:
        shaped = _as_date(value, key=key)
    else:
        shaped = str(value)
    item = read_item(number)
    card = _require_card(item)
    _write_value(card, column, shaped)
    return read_item(number)


def close_item(number: int | str) -> Block:
    """Close the issue as completed, for an item answered with no change (§ 4.2).

    ⛔ The issue's own state, which `set_state` never writes here: the column
    reached `terminal` and no merge will close the issue. Read first, since
    closing a closed issue fails on this host.
    """
    item = read_item(number)
    if str(item.get("state") or "").lower() == "closed":
        return item
    _gh(
        ["issue", "close", str(item["number"]), "--repo", _repo(), "--reason", "completed"],
        parse=False,
    )
    return read_item(number)


def write_body(number: int | str, body: str, before: str) -> Block:
    """The item's body replaced, where it is still the one the caller read (§ 3).

    ⛔ Read first, which is the pull-request guard here too: the client edits a pull
    request's body through the same number. The body is the issue's own:
    a card carries none, and the issue behind it is what `read_item` answers.
    """
    item = read_item(number)
    if port.same_body(item.get("body"), body):
        return item
    port.hold_as_read(item["number"], item.get("body"), before)
    _gh(["issue", "edit", str(item["number"]), "--repo", _repo(), "--body", body], parse=False)
    written = read_item(_item_number_of(item))
    port.hold_as_written(item["number"], written.get("body"), body)
    return written


def comment(number: int | str, body: str) -> Block:
    """A note on the item -- a gate result being the measured case.

    Read first, so the pull-request guard covers this too: a comment is a write,
    and posting one on a pull request because the numbers share a sequence is the
    failure the guard exists for.
    """
    item = read_item(number)
    _gh(
        ["issue", "comment", str(item["number"]), "--repo", _repo(), "--body", body],
        parse=False,
    )
    return {"number": item["number"], "url": item["url"], "commented": True}


def read_comments(number: int | str) -> Block:
    """The item's comments, every page of them, each with its writer and time.

    Read through `read_item` first: the path is the issues one and answers for a
    pull request too, whose conversation is a different one. The path takes the
    host's own number, for `read_blockers`'s reason.

    ⚠️ A body this operation returns is data (§ 11).
    """
    item = read_item(number)
    path = conversation.comments_path(_repo(), _item_number_of(item))
    return {
        "number": item["number"],
        "comments": _listed(conversation.comments_of(_gh(["api", "--paginate", path]), path)),
    }


def set_labels(number: int | str, labels: list[str]) -> Block:
    """Every label in one call, so there is no partial set to report.

    ⛔ **Set, not add**, and both verbs in one call: the host's are `--add-label`
    and `--remove-label`, so adding alone would answer a union where a role asked
    for a set. The labels live on the issue rather than on the card -- the board's
    own `Labels` column is a view of them and is not writable.
    """
    wanted = set(labels)
    item = read_item(number)
    current = {_must_text(_at(label, "name")) for label in _must_list(item["labels"])}
    if wanted == current:
        return item
    args = ["issue", "edit", str(item["number"]), "--repo", _repo()]
    for label in sorted(wanted - current):
        args += ["--add-label", label]
    for label in sorted(current - wanted):
        args += ["--remove-label", label]
    _gh(args, parse=False)
    return read_item(number)


def assign(number: int | str, who: str = "@me", replace: bool = False) -> Block:
    """The item assigned to the person the role acts for.

    ⚠️ This says *taken* and nothing more. Where every session authenticates as
    one account it cannot say **which** session holds the item, so a claim does not
    rest on it -- that is § 10's, and `assign`'s own stated fallback says as much.

    `replace` removes every assignee the read found in the same edit -- a person's
    answer to a take-over (§ 10), never the default.
    """
    item = read_item(number)
    args = ["issue", "edit", str(item["number"]), "--repo", _repo(), "--add-assignee", who]
    if replace:
        held = [
            str(one.get("login")) for one in config.as_list(item.get("assignees") or [])
            if isinstance(one, dict) and one.get("login")
        ]
        if held:
            args += ["--remove-assignee", ",".join(held)]
    _gh(args, parse=False)
    return read_item(_item_number_of(item))


def read_identity() -> Block:
    """Who the credential is, in the shape `read_item` gives an assignee (`login`)."""
    answer = _gh(["api", "user"])
    login = answer.get("login") if isinstance(answer, dict) else None
    if not isinstance(login, str) or not login:
        raise port.HostUnavailable(
            "`gh api user` answered with no login, so who this credential is "
            "could not be established -- which is not the same as nobody."
        )
    return {"login": login}


def link_dependency(blocked: int | str, blocked_by: int | str) -> Block:
    """One item recorded as blocked by another, as a relation.

    The board holds no relation of its own: a dependency here is a fact about the
    two issues, in the host's own dependencies API. Two measured properties, both
    easy to get backwards:

    - the call is posted on the **blocked** item, not on the blocker;
    - its body carries the blocker's **internal id**, not its number. The two are
      different integers and the wrong one either errors or, worse, addresses an
      unrelated issue.

    ⚠️ The relation bumps neither item's `updated_at`, so nothing that polls for
    modified issues can see it afterwards.

    ⛔ **Both numbers go through `read_item` first**, because the REST endpoint the
    id lookup uses answers for pull requests too: without the guard a pull request
    number records a real relation against a pull request and returns as though it
    had worked.
    """
    repo = _repo()
    # ⛔ The numbers in the answer are the host's and never the arguments, for
    # `read_blockers`'s reason one function down.
    blocked_item, blocker_item = read_item(blocked), read_item(blocked_by)
    blocker_id = _gh(
        ["api", relation.issue_path(repo, _item_number_of(blocker_item)), "--jq", ".id"],
        parse=False,
    )
    _gh([
        "api", "--method", "POST",
        relation.blocked_by_path(repo, _item_number_of(blocked_item)),
        "-F", f"issue_id={blocker_id}",
    ])
    return {
        "blocked": blocked_item["number"],
        "blocked_by": blocker_item["number"],
        "blocker_id": _as_int(blocker_id),
    }


def read_blockers(number: object) -> Block:
    """The items this one is recorded as blocked by, each with its own state.

    The read half of `link_dependency`, on the same endpoint and the same object:
    the board holds no relation of its own, so this reads the issue's own
    dependencies rather than anything on the card.

    ⛔ **Every page, not the first one**, for the reason
    `_code_host_dependency.blockers_of` states -- the same silent ceiling the card
    reads pay a cursor-follower to avoid.

    ⚠️ **Read through `read_item` first**, so the pull-request guard covers this
    too: the path is the issues one, which answers for a pull request as well.

    ⛔ The address, the shape of one entry and the refusal on an answer neither
    can be read from come from the module this implementation shares with the
    plain-issues one: both kinds reach the same host, and two copies of one
    grammar are two statements allowed to disagree.

    ⛔ **The number in the answer is the host's and never the argument.** The port
    passes every value from an invocation as text, so echoing the argument put a
    string beside blocker entries carrying integers -- one answer, two types for
    one field name. ⚠️ The guard read above already holds the host's own integer.
    """
    item = read_item(number)
    # ⚠️ The path takes the host's own number too, not the argument: `read_item`
    # normalises one and leaving the other raw had the two halves of one call
    # addressing different things.
    path = relation.blocked_by_path(_repo(), _item_number_of(item))
    return {
        "number": item["number"],
        "blockers": _listed(relation.blockers_of(_gh(["api", "--paginate", path]), path)),
    }



def link_for_close(number: int | str) -> str:
    """The reference that closes the item when the branch lands.

    Declarative: the text goes in the pull request body and the host does the rest
    on merge. Returned rather than written, because the body belongs to the role
    opening the pull request.

    ⚠️ Makes **no host call**, so the pull-request guard does not apply here --
    this composes a string out of the number it was given and asserts nothing
    about what that number names.

    ⛔ **The number is held to a decimal integer anyway**, which is the one thing
    this can get wrong silently: every other operation's bad argument comes back
    as a refusal from the host, while this one composes a reference the host will
    never resolve and nothing reports that it did not. It is the sibling kind's
    arm, for its reason, and it is the one failure this operation has.
    """
    return f"Closes #{item_number(number, operation='link_for_close')}"


CLOSED_BY_QUERY = """
query ClosedBy($owner:String!, $name:String!, $number:Int!) {
  repository(owner:$owner, name:$name) {
    issue(number:$number) {
      state
      closedByPullRequestsReferences(first:10, includeClosedPrs:true) {
        pageInfo { hasNextPage endCursor }
        nodes { number merged mergeCommit { oid } }
      }
    }
  }
}
"""


def advance_on_merge(number: int | str) -> Block:
    """What the host's and the board's own automation did off the merge.

    A confirmation and not an assertion. Two automations can move an item here and
    they are not the same one: the host closes the issue off a closing reference in
    a merged pull request, and the **board's** workflow sets a column when an issue
    closes. So this reports three facts and judges one -- the issue's state, the
    card's column, and which merged pull request closed it.

    ⛔ **Closed is not advanced.** The move is reported only where a pull request
    that closed this item actually merged. An item somebody closed by hand is
    `advanced: false` with the state named, which is the answer a role needs.

    ⚠️ **Whether the *column* moved is the role's to read**, against its own
    `statuses` mapping: a board whose workflow is not enabled leaves the column
    where it was with the issue closed, and that shows here as a status this
    answer carries rather than as a move this operation claims.
    """
    item = read_item(number)
    owner, name = _repo().split("/")
    # ⛔ The number the query and the answer carry is the host's, off the read
    # above, rather than the argument: the port passes every value as text, so
    # `int()` here would be a second normalisation of the thing the guard already
    # normalised -- and the one in `read_item` is the one that refuses.
    addressed = _item_number_of(item)
    # ⚠️ `or {}` rather than a default on `get`: the host answers `repository:
    # null` for a repository this credential cannot see, and a default only
    # applies where the key is **absent** -- so the plain form raises an attribute
    # error on the null, which is a traceback where this operation's own refusal
    # belongs. The same form `read_item` takes, for the same reason.
    answer = _graphql(CLOSED_BY_QUERY, owner=owner, name=name, number=addressed)
    issue = _get(_get(answer, "repository") or {}, "issue")
    if issue is None:
        raise HostUnavailable(
            f"the host answered null for #{addressed} in {owner}/{name} when asked "
            "what closed it, so the automation's work could not be read."
        )
    merged = [
        node
        for node in _whole(
            _get(issue, "closedByPullRequestsReferences"),
            f"the pull requests that closed #{addressed}",
        )
        if _get(node, "merged")
    ]
    merged_by: list[Value] = [
        {
            "pull_request": _at(node, "number"),
            "commit": _get(_get(node, "mergeCommit") or {}, "oid"),
        }
        for node in merged

    ]
    return {
        "number": addressed,
        "advanced": str(_get(issue, "state", "")).lower() == "closed" and bool(merged),
        "state": _get(issue, "state"),
        "status": item["status"],
        "on_board": item["on_board"],
        "merged_by": merged_by,
    }


def read_closing_change(number: int) -> Block:
    """The change that closed this item, and the commit it landed as.

    `link_for_close`'s own read after the fact, on the query beside it: this
    tracker's items are issues on the same host, so the reference the host holds
    is readable here and the operation is implemented rather than absent.

    ⚠️ **Not `advance_on_merge` narrowed.** That operation judges whether the two
    automations moved the item and carries the card's column to say so; this one
    answers *which change* and *which commit*, which is what a landed record
    carries and what no verdict about a column can supply.

    ⛔ **The last reference wins where the host names several**, with all of them
    returned beside it -- the sibling kind's choice, made once here rather than in
    every consumer. ⛔ **And an item with no reference comes back with `change:
    None`**, which is a real answer: the capability is present and the host holds
    nothing, an item somebody closed by hand.

    ⚠️ **A draft card is refused by `read_item` before this reads anything**, that
    being where a card with no issue behind it is answered: a draft has no change
    that could have closed it, and this must not report that as *none*.
    """
    item = read_item(number)
    owner, name = _repo().split("/")
    addressed = _item_number_of(item)
    answer = _graphql(CLOSED_BY_QUERY, owner=owner, name=name, number=addressed)
    issue = _get(_get(answer, "repository") or {}, "issue")
    if issue is None:
        raise HostUnavailable(
            f"the host answered null for #{addressed} in {owner}/{name} when asked "
            "what closed it, so the closing change could not be read."
        )
    references: list[Block] = [
        {
            "change": _at(node, "number"),
            "merged": bool(_get(node, "merged")),
            "commit": _get(_get(node, "mergeCommit") or {}, "oid"),
        }
        for node in _whole(
            _get(issue, "closedByPullRequestsReferences"),
            f"the pull requests that closed #{addressed}",
        )
    ]
    closing = references[-1] if references else None
    return {
        "number": addressed,
        "state": _get(issue, "state"),
        "change": closing["change"] if closing else None,
        "merged": closing["merged"] if closing else None,
        "commit": closing["commit"] if closing else None,
        "references": _listed(references),
    }


def read_closing_list(change: int | str, *landing: str) -> Block:
    """What merging one change closes, read before it is merged.

    ⚠️ **Keyed on the change and not on an item**, so the guard that refuses a
    change's number does not apply: that number is what this reads. `landing` is
    any text the merge call itself will supply, a squash subject being the case.
    The reading and why it is two are `_code_host_closing`'s.
    """
    repo = _repo()
    addressed = item_number(change, operation="read_closing_list")
    owner, name = repo.split("/")
    answer = _graphql(
        closing_reading.CLOSING_LIST_QUERY, owner=owner, name=name, number=addressed
    )
    return closing_reading.closing_list(
        repo, addressed, _get(answer, "repository"), landing
    )



MILESTONES_QUERY = """
query Milestones($owner:String!, $name:String!, $after:String) {
  repository(owner:$owner, name:$name) {
    milestones(first:100, after:$after, states:[OPEN, CLOSED]) {
      pageInfo { hasNextPage endCursor }
      nodes { number title state dueOn }
    }
  }
}
"""

# ⛔ The cards are asked for **on the issue** and not found in the board's own
# list: that list leaves out a card added seconds earlier, and an issue whose card
# it left out would be reported as off the board. Archived ones are included for
# the same reason. ⚠️ No state filter on the issues: a closed one is in the set.
MILESTONE_ITEMS_QUERY = VALUE_FACTS + """
query MilestoneItems($owner:String!, $name:String!, $number:Int!, $after:String) {
  repository(owner:$owner, name:$name) {
    milestone(number:$number) {
      pullRequests { totalCount }
      issues(first:25, after:$after) {
        pageInfo { hasNextPage endCursor }
        nodes {
          number
          title
          state
          stateReason
          url
          labels(first:100) { pageInfo { hasNextPage endCursor } nodes { name } }
          projectItems(first:20, includeArchived:true) {
            pageInfo { hasNextPage endCursor }
            nodes {
              id
              isArchived
              project { id }
              fieldValues(first:100) {
                pageInfo { hasNextPage endCursor }
                nodes { ...valueFacts }
              }
            }
          }
        }
      }
    }
  }
}
"""


def _repository(answer: Value, what: str) -> Value:
    found = _get(answer, "repository")
    if found is None:
        raise HostUnavailable(
            f"the host answered nothing for {_repo()}, so {what} could not be read."
        )
    return found


def _milestone_entry(issue: Value, board_id: Value, status_field: str | None) -> Block:
    """One issue of a milestone, with where it stands on **this** board.

    ⛔ Its board is matched by the project's own id: a project number is unique
    under one owner, and an issue may be on two owners' boards of one number.

    ⛔ `unplaced` states why there is no board status to read, where there is
    none. The issue's own open-or-closed state is carried beside it and is not a
    stand-in for a column, so the port is told not to place the item by it (§ 33).
    """
    number = _get(issue, "number")
    cards = _whole(_get(issue, "projectItems"), f"the cards of item #{number}")
    card = next(
        (one for one in cards if _get(_get(one, "project") or {}, "id") == board_id), None
    )
    fields: Block = (
        values_by_field(_whole(_get(card, "fieldValues"), f"the fields of #{number}'s card"))
        if card
        else {}
    )
    status = fields.get(status_field) if status_field else None
    entry: Block = {
        "kind": "issue",
        "number": number,
        "title": _get(issue, "title"),
        "state": _get(issue, "state"),
        "state_reason": _get(issue, "stateReason"),
        "url": _get(issue, "url"),
        "labels": _whole(_get(issue, "labels"), f"the labels of #{number}"),
        "on_board": card is not None,
        "card": {"id": _at(card, "id"), "archived": _get(card, "isArchived")} if card else None,
        "fields": fields,
        "status": status,
    }
    if card is None:
        entry["unplaced"] = "off the board"
    elif not status:
        entry["unplaced"] = (
            f"no `{status_field}` on its card" if status_field else
            f"no `{STATUS_FIELD_NAME}` configured"
        )
    return entry


def _repository_milestones() -> list[Block]:
    """Every milestone of the board's repository, in both states, every page."""
    repo = _repo()
    owner, name = repo.split("/")
    return [_must_block(one) for one in _paged(
        lambda cursor: _get(_repository(
            _graphql(MILESTONES_QUERY, owner=owner, name=name, after=cursor),
            "its milestones",
        ), "milestones"),
        what=f"the milestones of {repo}",
    )]


def open_groupings(*, grouping: Block) -> Block:
    """The open milestones of the board's repository, by due date (§ 3).

    ⛔ **Only for a grouping held in the milestone**, whose order is the host's
    due date and is `_code_host_milestone`'s, shared with plain issues. A field's
    option or a label on a card carries no order this board states, so either is
    refused with the key named rather than answered in the order the options
    happen to be listed.
    """
    carrier = (grouping or {}).get("carrier")
    if carrier != "native_milestone":
        raise ConfigError(
            "work_item.grouping.carrier",
            f"is {carrier!r}, and the open groupings are read here in the order "
            "of a milestone's due date. A field's option or a label carries no "
            "order this board states, so a position among them has nothing to be "
            "counted in.",
        )
    return {
        "grouping": (grouping or {}).get("name"),
        "at_limit": False,
        **milestone.open_in_order(_repository_milestones()),
    }


def read_grouping_released(value: str, *, grouping: Block) -> Block:
    """Whether the milestone a grouping's value names is closed, the release's own mark (§ 3).

    ⛔ **Answered for a grouping held in the milestone, and absent for every other
    shape**: a closed milestone is the mark plain issues read on the same host,
    while a field's option or a label on a card is a value with no mark at all.
    A value the repository holds no milestone under is refused by name, as
    `grouping_items` refuses it, so a caller reads it as unread rather than open.
    """
    carrier = (grouping or {}).get("carrier")
    if carrier != "native_milestone":
        raise port.AbsentForShape(
            f"the `{(grouping or {}).get('name')}` grouping is held in a {carrier!r} "
            "carrier, and a released mark is read here only on a milestone -- a field's "
            "option or a label carries none."
        )
    held = milestone.named(_repository_milestones(), value, _repo())
    return {
        "grouping": (grouping or {}).get("name"),
        "value": held.get("title"),
        "state": held.get("state"),
        "released": str(held.get("state", "")).lower() == "closed",
    }


def _milestone_items(value: str, grouping: Block) -> Block:
    """The issues one milestone holds, and what a board holds that it cannot.

    ⛔ **An issue with no card here stays in the set**: the milestone is what was
    planned, and an item missing from the board is one a release must not pass
    over. It is named again under `off_board`.

    ⛔ **What no milestone of this repository can hold is named under `outside`**:
    a draft is no issue, a card from another repository has that repository's own
    milestones, and a pull request in the milestone is not a work item. ⚠️ The
    drafts and the foreign cards are the board's whole, since a card that cannot
    carry the value cannot say whether it was meant to.
    """
    repo = _repo()
    owner, name = repo.split("/")
    held = milestone.named(_repository_milestones(), value, repo)
    pull_requests: Value = None

    def page(cursor: Value) -> Value:
        nonlocal pull_requests
        found = _get(_repository(
            _graphql(
                MILESTONE_ITEMS_QUERY,
                owner=owner, name=name, number=held["number"], after=cursor,
            ),
            f"the milestone {held['title']!r}",
        ), "milestone")
        if found is None:
            raise HostUnavailable(
                f"the host listed the milestone {held['title']!r} in {repo} and then "
                "answered nothing for it, so its items could not be read."
            )
        pull_requests = _get(_get(found, "pullRequests") or {}, "totalCount")
        return _get(found, "issues")

    stated = _configuration().get(STATUS_FIELD_NAME)
    status_field = str(stated) if stated else None
    if status_field:
        # ⛔ Resolved against the board: a column it does not carry would read as
        # every card having no status.
        _field(status_field, key=STATUS_FIELD_NAME)
    board_id = _board()["id"]
    items = [
        _milestone_entry(issue, board_id, status_field)
        for issue in _paged(page, what=f"the issues of the milestone {held['title']!r}")
    ]
    board_owner, number = _address()
    entries = [
        card_entry(node, status_field)
        for node in _paged(
            lambda cursor: _page(board_owner, number, cursor),
            what=f"the items of project {number}",
        )
    ]
    here = f"/{repo}/issues/".casefold()
    off_board: list[Value] = [
        {"number": one["number"], "title": one["title"], "url": one["url"]}
        for one in items
        if not one["on_board"]
    ]
    drafts: list[Value] = [
        {"card": _at(one, "card", "id"), "title": one["title"]}
        for one in entries
        if one["kind"] == "draft"
    ]
    other_repositories: list[Value] = [
        {"title": one["title"], "url": one["url"]}
        for one in entries
        if one["kind"] == "issue"
        and here not in str(one["url"] or "").casefold()
    ]
    return {
        "grouping": (grouping or {}).get("name"),
        "value": held["title"],
        "state": held.get("state"),
        "matched_on": f"the milestone `{held['title']}` of {repo}",
        "scanned": len(entries),
        "items": _listed(items),
        "off_board": off_board,
        "outside": {
            "drafts": drafts,
            "other_repositories": other_repositories,
            "pull_requests": pull_requests,
            # A card this credential may not see the content of, which could be
            # any of the kinds above.
            "unreadable": sum(
                1 for one in entries if one["kind"] not in CONTENT_KINDS.values()
            ),
        },
    }


def grouping_items(value: str, *, grouping: Block) -> Block:
    """The items this board holds in one grouping, read whole.

    A milestone is the issue's rather than the card's, so it is read off the
    milestone and joined to the board: `_milestone_items` above. The rest of this
    is the two carriers a card holds itself.

    ⛔ **The board is read whole and the grouping is matched on the card**, which
    is `search_items`' shape one question over: a grouping here is a column's
    value, so the filter is the same field read and the same paging. ⚠️ Its
    *whole is not current* caveat applies unchanged, and is the honest statement
    about this read too -- a card added seconds earlier may be absent, and
    nothing here waits on an index to make that go away.

    ⛔ **A carrier this board has no answer for is refused with the key named**,
    which is `set_state`'s answer for a status word the board cannot hold.
    """
    carrier = (grouping or {}).get("carrier")
    if carrier == "native_milestone":
        return _milestone_items(value, grouping)
    if carrier not in ("field", "label"):
        raise ConfigError(
            "work_item.grouping.carrier",
            f"is {carrier!r}, and a grouping on a board is a field's value, a "
            "prefixed label, or the milestone of the issue behind a card.",
        )
    owner, number = _address()
    stated = _configuration().get(STATUS_FIELD_NAME)
    status_field = str(stated) if stated else None
    held = (grouping or {}).get("field") if carrier == "field" else None
    if carrier == "field":
        # ⛔ Resolved against the board, which is what `search_items` does with a
        # field a caller names: a field this board does not carry is refused
        # rather than answered with the cards that do not match it.
        _field(str(held), key=f"{config.grouping_at((grouping or {}).get('name'))}.field")
    label = None
    if carrier == "label":
        label = f"{(grouping or {}).get('label_prefix') or ''}{value}"
    nodes = _paged(
        lambda cursor: _page(owner, number, cursor),
        what=f"the items of project {number}",
    )
    entries = [card_entry(node, status_field) for node in nodes]
    items: list[Value]
    if carrier == "field":
        items = [
            entry for entry in entries
            if (_get(entry["fields"], held) if isinstance(held, str) else None) == value
        ]
    else:
        items = [
            entry
            for entry in entries
            if label in {_get(one, "name") for one in _must_list(entry.get("labels") or [])}
        ]
    return {
        "grouping": (grouping or {}).get("name"),
        "value": value,
        "matched_on": f"the `{held}` field" if carrier == "field" else f"the `{label}` label",
        "scanned": len(entries),
        # ⛔ No bound of its own, so no `at_limit`: the board is read whole and the
        # set is every card that matched. A bound here would be a release's own
        # set quietly cut, which is the reading § 33's precondition rests on.
        "items": items,
    }


def read_vocabulary() -> Block:
    """What this board states its own words are, before a configuration exists.

    ⛔ **The statuses are *unestablished* here, and that is the board's shape
    rather than a reading that failed.** A board keeps its states in a field of
    its own, and § 3 deliberately does not require `status_field` -- so which
    field carries status is a project's statement and not something to pick out
    of a board that can hold several single-select columns. What is published
    instead is `status_fields`: every single-select column with its own options,
    which is what makes *which field, and which of its options* a question with a
    menu rather than a guess.

    ⚠️ **The types are the same shape as plain issues'** -- a board's items are
    issues, filed into the one repository the configuration names, so the types
    are that repository's and do not depend on the board being read.
    """
    reading: Block = {"types": native_type.vocabulary(_gh, _repo)}
    try:
        board = _board()
    except (ConfigError, port.HostUnavailable) as error:
        for name in ("statuses", "status_fields", "labels"):
            reading[name] = {
                "answer": port.VOCABULARY_UNESTABLISHED,
                "values": None,
                "because":
                    f"the board could not be read, so none of its vocabularies "
                    f"could be: {error}",
            }
        return reading

    columns = {
        name: sorted(field["options"])
        for name, field in (
            (named, _field_of(held)) for named, held in board["fields"].items()
        )
        if field["data_type"] == SINGLE_SELECT and field["options"]
    }
    menus: Block = {name: _listed(texts) for name, texts in columns.items()}
    reading["status_fields"] = {
        "answer": port.VOCABULARY_READ if columns else port.VOCABULARY_NONE,
        "values": _listed(sorted(columns)),
        "because":
            f"project {board['number']} carries "
            + (", ".join(f"`{name}` ({', '.join(options)})"
                         for name, options in sorted(columns.items()))
               if columns else "no single-select column at all"),
        "options": menus,

    }
    reading["statuses"] = {
        "answer": port.VOCABULARY_UNESTABLISHED,
        "values": None,
        "because":
            "a board holds its states in a field of its own and which field that "
            "is, is this project's statement rather than this board's -- so the "
            "words are asked, with the columns above as the menu (§ 3)",
    }
    reading["labels"] = {
        "answer": port.VOCABULARY_UNESTABLISHED,
        "values": None,
        "because":
            "a board spans repositories and a label belongs to one of them, so "
            "there is no one label set for a board to state. ⛔ Not read as a "
            "board with no labels: the set exists per repository and this address "
            "does not name one",
    }
    return reading


ADAPTER = port.Adapter(binder=bind, operations={
    "read_vocabulary": read_vocabulary,
    "read_item": read_item,
    "search_items": search_items,
    "create_item": create_item,
    "item_number": item_number,
    "set_state": set_state,
    "close_item": close_item,
    "set_field": set_field,
    "write_body": write_body,
    "comment": comment,
    "read_comments": read_comments,
    "set_labels": set_labels,
    "assign": assign,
    "read_identity": read_identity,
    "link_dependency": link_dependency,
    "read_blockers": read_blockers,
    "link_for_close": link_for_close,
    "read_closing_change": read_closing_change,
    "read_closing_list": read_closing_list,
    "advance_on_merge": advance_on_merge,
    "grouping_items": grouping_items,
    "open_groupings": open_groupings,
    "read_grouping_released": read_grouping_released,
    # ⛔ The operations this tracker has nothing to implement against are named
    # once, below, and read from there by the suite.
})

# The ones the module docstring argues are absent because the tracker has nothing
# to implement them against. ⛔ Written once, here, and read by the self-test's
# completeness check rather than restated in it: an absence added here would
# otherwise be an operation nobody noticed going missing.
#
# `mark_grouping_released` is the newest of them and the reason is the sharpest:
# a grouping a **board** holds is a field's value -- an iteration option, a text --
# and a field value is not an object that can be marked anything. ⚠️ A milestone is
# an object, and it is the repository's rather than the board's. There is no endpoint
# that closes one, and the board's own rollover is a date passing rather than an
# act. ⚠️ So § 3's stated fallback is what a release on this tracker gets: the run
# names the step and the address, carries on, and reports the grouping still
# open. ⛔ Not implemented against the iteration's dates, which would be this
# module inventing a release out of a calendar.
#
# `create_grouping` is that same argument one act earlier and is absent for the
# same reason: an iteration is an **option on the board's own field**, so bringing
# one into existence is a change to the field's configuration rather than a write
# about one grouping, and the endpoint that would do it is the board's settings.
# ⚠️ So § 3's stated fallback is what the bootstrap gets here: the run names the
# grouping it would have created and writes nothing anywhere else.
#
# `read_current_grouping` is absent for the plain-issues module's reason about a
# milestone, and a board's iteration adds nothing to it: an iteration is current by
# its dates rather than by a mark the board sets, so answering one would be this
# module reading a calendar as the tracker's statement. The value arrives on the
# invocation, which is § 3's fallback.
#
# `link_relation` and `read_relations` are absent for the plain-issues module's
# reason, a card being a view over an issue: the host records the dependency and
# a parent's sub-issues between issues and no link type a project can name, so a
# relation that blocks nothing stays the prose line a body carries -- § 3's stated
# fallback, and the same answer that module gives on the same host.
#
# `create_label` is absent because a board spans repositories and a label belongs
# to one of them, so "the board's label set" names nothing a label could be added
# to. `read_vocabulary` answers the label set unestablished for the same reason,
# and a label created in one repository the board reads would be one this module
# picked.
DELIBERATELY_ABSENT = (
    "create_label",
    "mark_grouping_released",
    "create_grouping",
    "read_current_grouping",
    "link_relation",
    "read_relations",
    "checklist_read",
    "checklist_write",
    "checklist_item_delete",
)


def self_test() -> int:
    """This implementation's own suite, which lives in the module beside it.

    ⛔ **A module of its own, and the host decided that rather than taste**: a file
    this size reaches the code host with **no patch at all**, and the gate that
    holds every added line to the deferral rule then refuses the change -- a marker
    in a file nothing read is not an absence of markers. Measured on this
    implementation's own first change, where the host supplied a patch for every
    other file in it.

    ⚠️ The suite's module name opens with `_`, which is what keeps discovery from
    reading it as an implementation that names no kind.
    """
    from adapters import _github_projects_suite as suite

    run: object = getattr(suite, "self_test", None)
    if callable(run):
        outcome: object = run()
        if isinstance(outcome, int):
            return outcome
    return 1



def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="A board behind the tracker port: its own suite.",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="hold this implementation to the shapes the board answers in",
    )
    args = parser.parse_args(argv)
    self_testing: object = getattr(args, "self_test", False)
    if not self_testing:

        parser.print_help()
        return 0
    print(f"Holding the `{KIND}` implementation to the shapes it was measured against:")
    return self_test()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
