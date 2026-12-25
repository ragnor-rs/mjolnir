#!/usr/bin/env python3
"""Plain GitHub issues behind the port: no board, no status field, no `in_flight`.

The cheapest real tracker there is, and what a new adopter has on their first
day. It is also what this repository runs on, which is the whole reason this
adapter exists first: a surface nothing stands on is a surface whose holes are
nobody's problem.

What it implements, and what it deliberately does not:

  * **Not every operation § 3 states**, and the ones it leaves are named once in
    `DELIBERATELY_ABSENT` below, with the reason beside each there rather than
    here. ⛔ No count of them is carried and no subset is named: the list is
    closed and stated once, in § 3, and either shape here would be wrong the next
    time it grows. What happened when this bullet named one is recorded with the
    list itself.
  * **`set_state` writes `open` or `closed` and refuses any other word.** A
    project whose `statuses` name a third state has written something plain
    issues cannot hold, and that is a statement the surface has to answer rather
    than a value to coerce. ⚠️ Whether the procedure may make the move at all is
    `advance_to`'s business one layer up (§ 4.2's writer), never this module's.
  * **`link_dependency` posts a relation, never a `Depends on #N` line.** Keyed
    on the blocker's **internal id** and posted on the *blocked* item, which is
    the inversion `docs/configuration-surface.md` measured. A prose line is what
    the stated fallback does where the capability is absent; here it is present,
    and writing both would be two statements allowed to disagree.
  * **`read_blockers` reads the same relation back, paged whole.** It is what the
    readiness gate's blocker predicate has as a source, and the one thing it does
    not do is decide: each blocker comes back with the host's own state word and
    the repository it lives in, because which bar a blocker is held to depends on
    what it produced and that is the gate's question. ⚠️ An item with no recorded
    blocker is a real answer here; a tracker that *cannot* be asked is the absent
    case and belongs to the port.
  * **`advance_on_merge` confirms rather than asserts.** The host's own
    automation closes an issue when a pull request carrying a closing reference
    merges, so the capability is present and the procedure does not make the
    move itself. The callable therefore *asks the host what happened* and reports
    whether it actually did it -- a declaration nothing can observe would leave a
    role unable to tell automation that worked from automation that was never
    wired.
  * **`search_items` answers across both states and takes no state argument.**
    It is the one read here that needs no pull-request guard, because the host's
    issue search excludes them outright -- measured, not assumed, and stated on
    the operation itself. What it does guard is the two ways an empty answer
    lies: a state qualifier hidden in the terms, and a label the repository does
    not have.
  * **§ 33's publishing pair addresses the milestone an issue carries natively,
    by title.** § 4.8's value is the word on the item and this host's milestone
    number is its own, so the title is what is matched and the number is what the
    write then uses. Both operations ask the milestone listing across **both**
    states, which is this host's own trap: it answers with the open ones by
    default, so a release already marked would read as *no such milestone*. ⚠️ A
    carrier plain issues have no object for is refused with the key named rather
    than answered -- `set_state`'s rule for a status word this tracker cannot
    hold, at the grouping instead of at the item.
  * **Every operation taking an item number resolves it through `read_item`
    first**, which is what makes the pull-request guard there cover them rather
    than cover one. ⚠️ Measured: an earlier draft claimed that coverage while
    `comment` and `link_dependency` went straight to the host, so both could
    write against a pull request. The ones that make no call at all are named as
    such where they are defined.

Every call goes through `gh`, which holds the credential and the host's base URL,
so an enterprise host needs no key here. The configuration arrives from the port
through `bind`; nothing here resolves a project for itself.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.parse
from typing import Callable

# The package's parent, appended rather than prepended: this module is imported
# as `adapters.github_issues`, so the contract beside it is not otherwise on the
# path, and putting it first would shadow a standard-library name.
_SCRIPTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _SCRIPTS not in sys.path:
    sys.path.append(_SCRIPTS)

import port  # noqa: E402

from adapters import _code_host_closing as closing_reading  # noqa: E402
from adapters import _code_host_comments as conversation  # noqa: E402
from adapters import _code_host_dependency as relation  # noqa: E402
from adapters import _code_host_milestone as milestone  # noqa: E402
from adapters import _code_host_type as native_type  # noqa: E402
from adapters import _search as coverage  # noqa: E402
from adapters._search import Settings  # noqa: E402
from config import (  # noqa: E402
    Block, ConfigError, Value, _at, _list_at, _must_block, _must_list, _must_text, as_block,
    as_list, as_value,
)

KIND = "github-issues"

# The two states plain issues have. Written here because they are the host's
# vocabulary rather than the project's: a `statuses` list is free to choose which
# of them it maps and to which role (§ 4.2), and free to leave one out, but it
# cannot invent a third and have this tracker hold it.
OPEN = "open"
CLOSED = "closed"

# A term that would narrow the states searched. ⛔ Refused rather than honoured:
# the search operation is stated across **every** state the tracker holds, and a
# query carrying one of these silently answers for one of them -- measured,
# `--search "prose width state:closed"` came back with the two closed items and
# dropped the four open ones, with `--state all` still on the command line. A
# duplicate check narrowed to one state is the failure § 2's absence-of-signal
# rule describes, and it looks exactly like a clean answer.
#
# Deliberately a shade over-broad -- a leading `-`, any spacing -- because the
# wrong direction here is the silent one, and the words are refused by name.
STATE_QUALIFIER = re.compile(r"-?\b(?:state|is)\s*:\s*(?:open|closed)\b", re.IGNORECASE)

# A term that would choose the texts searched. ⛔ Refused rather than honoured, for
# the state qualifier's reason one question over: which texts a term is matched in
# is `tracker.search.texts`, and a qualifier riding in with the terms would answer
# for other texts than the ones the answer reports it searched (§ 3).
TEXT_QUALIFIER = re.compile(r"-?\bin\s*:", re.IGNORECASE)

# The texts this host's issue search can match a term in, by § 3's names, and the
# qualifier each takes. ⚠️ With no qualifier the host matches the title, the body
# and the comments -- its own documented default, not measured here -- which is
# what a project stating no `texts` keeps.
SEARCHABLE = {"title": "title", "body": "body"}
SEARCHED_BEFORE = ("title", "body", "comments")

# What the host's client writes to stderr when the thing asked for is not there.
# ⛔ Carried as a constant rather than spelled into a condition, because *absent*
# and *could not be established* are two different answers here and this string is
# the whole of what separates them.
NOT_FOUND = "(HTTP 404)"

# What a search with no terms is ordered by. The keyword-independent layer of the
# duplicate check reads titles rather than matches, so it asks for the most
# recently updated under a bound; the host's own default order is relevance,
# which means nothing to a query with no terms in it.
RECENT_FIRST = "sort:updated-desc"

# The bound on one milestone's listing. ⛔ Carried rather than left to the host's
# own default, which is 30: a release of forty items would have come back as
# thirty with no warning, and § 33's precondition reads *nothing is short* off a
# set that was quietly cut. The answer says whether it filled the bound, which is
# the honest reading of a listing that may be short.
MILESTONE_LIMIT = 500

# The bound on this repository's label listing, carried for the reason the one
# above it is: the host's own default would cut a long convention short with
# nothing saying so, and a vocabulary read for a setup step is the one reading
# where a quietly truncated list becomes a prefix nobody notices is wrong.
LABEL_LIMIT = 500

# The configuration the port last handed down, and the only place one comes from.
# ⛔ Never resolved here, and never from the working directory: which repository
# an item lives in is `host.repo`'s to say (§ 2), and a process serving more than
# one project -- which the adoption check's own run already is -- must address each
# one's own. An earlier draft read it from the invocation directory and cached it
# process-wide, which pinned every later project to the first one's repository.
_bound: Settings | None = None


def bind(configuration: Settings | None) -> None:
    """Take the configuration for the operation about to run.

    `Port.invoke` calls this before every operation, so it is per call rather
    than per process and switching projects needs no reset.
    """
    global _bound
    _bound = configuration


def _repo() -> str:
    """The repository the bound configuration addresses.

    The surface marks `host.repo` `# required`, so a configuration that reached
    here states one; what this refuses is the shape, which nothing else checks.
    """
    if _bound is None:
        raise ConfigError(
            "tracker.adapters.github_issues",
            "was asked for an operation before the port bound a configuration to "
            "it. Every operation is reached through `Port.invoke`, which binds "
            "first; a direct call bypasses the one place the project is stated.",
        )
    repo = _bound.get("host.repo")
    # ⛔ An absent slug is refused as the configuration's own error and never
    # reached as `None.count`: a view bound before every required key is written
    # -- setup's provisional one -- can carry none, and an `AttributeError` is
    # the one failure no caller of the port catches.
    if not isinstance(repo, str) or not repo:
        raise ConfigError(
            "host.repo",
            "is not stated, and plain issues are addressed by nothing else: the "
            "repository's `owner/name` is the whole address of this tracker",
        )
    if repo.count("/") != 1:
        raise ConfigError(
            "host.repo",
            f"is `{repo}`, which is not `owner/name`. Plain issues live in one "
            "repository and every call here addresses it by that pair, so a URL "
            "or a bare name has no reading this tracker could act on.",
        )
    return repo


def _subprocess_gh(args: list[str], parse: bool) -> Value:
    """One host call. Every failure comes back as the contract's own exception.

    ⛔ `port.HostUnavailable` rather than a class of this module's: the port
    turns it into a `failed` outcome, and a role must be able to tell a broken
    call from a missing capability without knowing which tracker answered. The
    command is in every message, so a failure is reproducible by hand.
    """
    shown = "gh " + " ".join(args)
    try:
        done = subprocess.run(
            ["gh"] + args, capture_output=True, text=True, timeout=30, check=True
        )
    except FileNotFoundError:
        raise port.HostUnavailable(f"`gh` is not on PATH, so `{shown}` could not run") from None
    except subprocess.TimeoutExpired:
        raise port.HostUnavailable(f"`{shown}` timed out after 30s") from None
    except subprocess.CalledProcessError as error:
        stderr: object = error.stderr
        printed: object = error.stdout
        port.refuse_a_throttle(shown, str(printed or ""), str(stderr or ""))
        raise port.HostUnavailable(
            f"`{shown}` failed: {str(stderr).strip() or 'no stderr'}"
        ) from None
    if not parse:
        return done.stdout.strip()
    # ⚠️ An empty body is refused rather than parsed to `None`. It used to become
    # `null`, and the next `.get` on it raised an `AttributeError` -- a traceback
    # where a verdict belongs, from the one path meant to report cleanly.
    if not done.stdout.strip():
        raise port.HostUnavailable(f"`{shown}` answered with nothing where a body was expected")
    # ⛔ And a body that is not one document is refused here too, for the reason
    # `_code_host_dependency.blockers_of` states.
    try:
        parsed: object = json.loads(done.stdout)
        return as_value(parsed)
    except ValueError as error:
        raise port.HostUnavailable(
            f"`{shown}` answered something that is not one JSON document "
            f"({error}). An unreadable answer is not the same as a clean one."
        ) from None




# The named seam, as the implementations after this one have. ⚠️ Added later than
# they were, and the reason is the suite beside this module: the refusals above
# are this function's own, and a suite that substitutes `_gh` replaces the thing
# that raises them. With the seam, they are reachable.
TRANSPORT: Callable[[list[str], bool], Value] = _subprocess_gh


def _gh(args: list[str], *, parse: bool = True) -> Value:
    return TRANSPORT(args, parse)


def _number(item: Block) -> int:
    """The host's own number off an item `read_item` answered, which held it to one."""
    held = item["number"]
    if isinstance(held, int):
        return held
    raise TypeError(f"an item numbered {held!r} was not read through `read_item`")


# --- the operations ---------------------------------------------------------
#
# Each takes what a role already has and returns what a role can carry onward.
# None of them reads a capability: being here *is* the declaration (§ 3).


def read_item(number: object) -> Block:
    """The item's own facts, in one call.

    ⛔ **Guarded against a pull request number.** Issues and pull requests share
    one number sequence on this host, and the issue lookup *answers for a pull
    request* rather than refusing: measured on this repository, asking for item
    111 returned pull request 111 with `state: MERGED`. Every operation here that
    **calls the host** resolves its number through this function, which is what
    makes one guard cover all of them; the two that make no call are named as
    such where they are defined. The writes among them are why: the alternative
    was a comment posted on a pull request and a dependency relation recorded
    against one, neither of them erroring.

    The `url` path is what separates the two; the state word cannot, because a
    reopened pull request and an open issue both read `OPEN`. ⚠️ An answer
    carrying no `url` is refused rather than passed: the absent signal used to
    read as *not a pull request*, which is the green answer from the one guard
    everything else leans on.

    ⛔ **And the argument has to be a number before it reaches the client**, which
    is the sibling kind's refusal for the sibling kind's reason and one more of
    this one's own: the client documents its argument as a number *or a URL*, and
    a URL names its own repository and wins over `--repo`. So an argument that is
    not a number had this function validating an item in another repository while
    every write below addressed the configured one -- the two halves of a call
    addressing different things, which is the defect the answer's own number was
    normalised against.
    """
    # ⚠️ Decimal digits, for the reason the sibling kind's guard states: a
    # superscript answers `isdigit` and then raises in `int`.
    # ⚠️ Positive, for `item_number`'s own reason. A negative reaches the client
    # as a flag rather than an argument.
    addressed = number if isinstance(number, int) and not isinstance(number, bool) else None
    if addressed is None and isinstance(number, str) and number.isdecimal():
        addressed = int(number)
    if addressed is not None and addressed <= 0:
        addressed = None
    if addressed is None:
        raise ConfigError(
            "tracker.operations.read_item",
            f"was handed {number!r}, which is not an item number. This tracker "
            "numbers its items, and the client would read an address of another "
            "shape as naming a repository of its own -- so it is refused here "
            "rather than answering about an item nobody asked for.",
        )
    item = _must_block(_gh([
        "issue", "view", str(addressed), "--repo", _repo(),
        "--json", "number,title,body,state,labels,assignees,url",
    ]))
    # ⚠️ A bool is an `int`, so the arm says so: `true` in that field passed a
    # type test and propagated as this item's identifier, into every path and
    # every write composed from it.
    answered = item.get("number")
    if not isinstance(answered, int) or isinstance(answered, bool) \
            or answered <= 0:
        raise port.HostUnavailable(
            f"`gh issue view {addressed}` answered with no number, so what it "
            "answered for could not be established. Every operation here that "
            "calls the host reads its own identifier back off this answer, and a "
            "subscript on a missing one is the traceback § 3 states an outcome "
            "instead of."
        )
    url = item.get("url")
    if not isinstance(url, str) or not url:
        raise port.HostUnavailable(
            f"`gh issue view {addressed}` answered with no `url`, so whether "
            f"#{addressed} is an item or a pull request cannot be told. An "
            "unreadable answer is not the same as a clean one."
        )
    if "/pull/" in url:
        raise port.HostUnavailable(
            f"`gh issue view {addressed}` answered with pull request #{addressed} "
            f"({url}), not a work item -- the host numbers both in one sequence. "
            "A role holding a pull request number has the wrong identifier, which "
            "is a different fault from an item that does not exist."
        )
    # ⛔ Asked only where § 4.1's carrier is the host's own, so a project carrying
    # its type elsewhere spends no call on it and its answer has no such key.
    if native_type.carried(_bound):
        item["type"] = native_type.type_of(_gh, _repo(), answered)
    return item


def _label_exists(repo: str, label: str) -> bool:
    """Whether the repository has this label, asked for by name.

    ⛔ Not `_gh`, because the interesting answer here is a **failure**: the host's
    `404` is what *absent* looks like, and `_gh` turns every non-zero exit into
    the same refusal. So the three cases are separated here -- present, absent,
    and could-not-be-established -- and only the third raises.
    """
    # ⛔ The name is a path segment, so it goes on quoted: a label carrying a
    # space or a slash -- `priority: top` -- otherwise reaches the host as a
    # different path, or as two arguments.
    done = subprocess.run(
        ["gh", "api", f"repos/{repo}/labels/{urllib.parse.quote(label, safe='')}",
         "--jq", ".name"],
        capture_output=True, text=True, timeout=30,
    )
    if done.returncode == 0:
        return True
    # ⚠️ Measured: the host's own body lands on stdout and `gh` writes `(HTTP 404)`
    # to stderr, so this matches the latter rather than hunting `404` anywhere in
    # either -- a digit sequence in an unrelated message would otherwise read as
    # *absent*, which is the reading that invents an answer.
    if NOT_FOUND in done.stderr:
        return False
    port.refuse_a_throttle(f"gh api repos/{repo}/labels/{label}", done.stdout, done.stderr)
    raise port.HostUnavailable(
        f"`gh api repos/{repo}/labels/{label}` failed with neither a label nor a "
        f"`404`: {done.stderr.strip() or 'no stderr'}. Whether this repository has "
        "that label could not be established, which is not the same as it not "
        "having it."
    )


def search_items(
    terms: str | None = None,
    *,
    labels: list[str] | None = None,
    fields: Block | None = None,
    limit: int = 100,
) -> Block:
    """The items a query matches, in both shapes § 3 states, across both states.

    **Terms, or a field's value with no terms at all, or both.** Plain issues
    have one field worth filtering on -- the labels classification rides -- so
    the keyword-independent layer of the duplicate check filters by those and
    falls back to recency where it has none.

    ⛔ **No state argument, by construction.** § 3 states the operation across
    every state the tracker holds and the filing role is forbidden from
    narrowing, so `--state all` is not a default here but the only thing this
    passes; there is no parameter to get wrong. The one way state could still be
    narrowed is a qualifier smuggled in with the terms, which `STATE_QUALIFIER`
    refuses.

    ⚠️ **No pull-request guard, and that is measured rather than assumed.**
    Every other read here needs one because the two share a number sequence, but
    the host's *issue search* excludes pull requests: searching the exact title
    of pull request #120 answers with nothing, while the same terms through the
    pull-request listing answer with #120. So there is no shape here in which a
    pull request can arrive dressed as an item, and a guard would be asserting
    something this operation cannot be handed.

    ⛔ **An unknown label is refused, not answered with an empty list.** The host
    answers `[]` for a label that does not exist and `[]` for a label nothing
    carries, with exit 0 and no warning in either -- and this is the one search
    the filing role performs, so the two readings are a duplicate check that
    found nothing and a duplicate check that never ran. The labels are only
    checked where the answer *is* empty: a hit proves the label exists and spends
    no call proving it.

    ⚠️ **Each label is asked for by name rather than looked up in a listing.** A
    listing takes a bound, and a label past that bound comes back absent from an
    answer that reports no truncation -- so the guard would call a label the
    repository *has* unknown and refuse a search that was fine. Measured by
    shrinking the bound, which is what a repository with more labels than the
    bound does by itself. ⛔ And three answers, not two: present, absent by the
    host's own `404`, and **unestablished**, which is reported as a failure rather
    than folded into either.

    The answer carries its own bound, because the layer that uses it is required
    to report one. ⚠️ `at_limit` says the host had at least this many, never that
    it had more -- a result that exactly fills the bound is indistinguishable
    from one the bound cut, and the honest reading of it is *this answer may be
    short*.

    Items come back in the host's own field names, the ones `read_item` returns,
    so a candidate moves from this answer into that one with nothing renamed.
    `body` is **not** among them: judging a candidate means reading its body, and
    that is a `read_item` per candidate rather than a list call pulling every
    body in the backlog -- which is a different thing from **matching** a term
    in the body, which the host's search does itself.

    ⛔ **The texts a term is matched in are `tracker.search.texts`** (§ 3), sent
    as the host's own qualifier, and the answer names what it searched and what
    it did not. ⛔ **And a field is refused, every one**: a plain issue carries no
    field a query can filter on, so a field asked for -- listed in
    `tracker.search.fields` or not -- is a question this tracker cannot ask
    rather than one it answered with nothing.
    """
    repo = _repo()
    for name in fields or {}:
        if name in coverage.stated_fields(_bound):
            raise coverage.unqueryable(
                name,
                "a plain issue carries no field a query can filter on -- the "
                "labels classification rides are this tracker's one filter.",
            )
        raise coverage.not_admitted(name, ())
    query = (terms or "").strip()
    if query and TEXT_QUALIFIER.search(query):
        raise ConfigError(
            "tracker.operations.search_items",
            f"was asked for `{query}`, whose `in:` qualifier would choose the texts "
            "a term is matched in. That is `tracker.search.texts`, and the answer "
            "reports the texts it searched -- a qualifier in the terms would make "
            "that report wrong. Drop it, and state the texts there (§ 3).",
        )
    searched, missed = coverage.coverage(
        _bound, reachable=tuple(SEARCHABLE), default=SEARCHED_BEFORE, terms=bool(query)
    )
    if query and STATE_QUALIFIER.search(query):
        raise ConfigError(
            "tracker.operations.search_items",
            f"was asked for `{query}`, whose state qualifier would narrow the "
            "search to one state. The operation is stated across every state the "
            "tracker holds -- a closed item answers the duplicate question as "
            "well as an open one, and an idea raised and dropped is the duplicate "
            "most worth finding. Drop the qualifier; the states are already all "
            "of them.",
        )
    args = [
        "issue", "list", "--repo", repo,
        "--state", "all",
        "--limit", str(limit),
        "--json", "number,title,state,labels,updatedAt,url",
    ]
    for label in labels or []:
        args += ["--label", label]
    sent = query or RECENT_FIRST
    if query and _bound is not None and _bound.get(coverage.TEXTS_KEY) is not None:
        sent = f"{query} in:{','.join(SEARCHABLE[text] for text in searched)}"
    args += ["--search", sent]
    items = _must_list(_gh(args))
    if labels and not items:
        unknown = [label for label in labels if not _label_exists(repo, label)]
        if unknown:
            raise port.HostUnavailable(
                f"`gh issue list --label {' --label '.join(labels)}` answered with "
                f"nothing, and {', '.join(repr(label) for label in unknown)} is not "
                f"a label {repo} has -- so the empty answer is this search never "
                "running, not this tracker holding no such item."
            )
    return coverage.reported({
        # ⚠️ The query as **sent**, not as handed in: the filing role records every
        # query against its hit count, and a record of the unstripped argument is a
        # record of something the host was never asked.
        "terms": sent,
        "labels": [label for label in labels or []],
        "limit": limit,
        "at_limit": len(items) >= limit,
        "items": items,
    }, searched, missed)


def create_item(
    title: str,
    body: str,
    labels: list[str] | None = None,
    *,
    type: str | None = None,
    grouping_value: str | None = None,
) -> Block:
    """A new item, from the body the filing role wrote.

    Labels go on at creation -- one call, unlike the tracker that cannot set them
    until the card exists. The number is taken from the URL the host returns and
    the item is then read back, so what a role carries onward is the same shape
    `read_item` gives it and `item_number` can read either.

    The type goes on in the same call where the filing states one, and is held to
    that read-back (§ 4.1).

    ⛔ **The grouping goes on in the same call too**, where the filing names one:
    the milestone § 4.8's value names, resolved through the listing so a value
    this repository holds no milestone for is refused by name before anything is
    filed, rather than an item created and left in no grouping (§ 3).
    """
    args = ["issue", "create", "--repo", _repo(), "--title", title, "--body", body]
    args += native_type.flags(_gh, _bound, _repo(), type)
    if grouping_value is not None:
        args += ["--milestone", str(_milestone(grouping_value)["title"])]
    for label in labels or []:
        args += ["--label", label]
    url = _gh(args, parse=False)
    tail = url.rstrip("/").rsplit("/", 1)[-1] if isinstance(url, str) else ""
    if not tail.isdecimal() or int(tail) <= 0:
        # A keyed refusal rather than a bare `ValueError` out of `int()`: the
        # host answered, so this is its answer not matching its documented shape.
        raise port.HostUnavailable(
            f"`gh issue create` answered `{url!r}`, whose last path segment is not "
            "a number, so the created item cannot be addressed."
        )
    return native_type.hold(read_item(int(tail)), type)


def item_number(item: object, *, operation: str = "item_number") -> int:
    """The identifier the branch name and the pull request carry.

    ⚠️ Makes **no host call**, so the pull-request guard does not apply: an
    `int` is returned as given. A role that hands this a pull request number gets
    it back, which is correct -- the operation reads an identifier out of what it
    was given and never asserts the thing exists.

    Plain issues have a short number and it is the same one everywhere, so there
    is no URL to parse for want of a short-id field.

    ⛔ **A string is one of the shapes this is handed**, the port passing every
    value from an invocation as text. The first form subscripted anything that was
    not an `int`, so the ordinary CLI shape came back as a `TypeError` -- a
    traceback from the one operation that cannot fail for any other reason.
    """
    # ⛔ Positive, because this host numbers from one, which the shared
    # dependency grammar's own arm reads them for: `#0` and a negative name no
    # item, and `link_for_close` below would compose a reference out of either.
    # ⚠️ A mapping only where it carries a number this can read: the first form
    # subscripted every one of them, so an item answering no `number` arrived as
    # a `KeyError` and one answering a word as a `ValueError` -- the traceback the
    # arms above were given a refusal for, from the same operation.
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
        f"was handed {item!r}, which carries no item number. This operation reads "
        "an identifier out of what it was given and makes no call, so there is "
        "nothing to resolve a value of another shape against.",
    )


def set_state(number: int | str, *, status: str) -> Block:
    """Write one of the host's two states.

    ⚠️ `status` is the **status word the port resolved from the role it was
    asked for** (§ 4.2) -- a role never names it and this adapter never guesses
    it. A word that is neither of the two is a configuration this tracker cannot
    hold, refused with the key named rather than coerced to the nearer state.
    """
    # ⛔ Refused before anything is read or written. A word this tracker has no
    # room for is a defect in the text, not a value to coerce to the nearer
    # state, and checking it first keeps a mis-mapped project from spending a
    # host call to find out.
    if status not in (OPEN, CLOSED):
        raise ConfigError(
            "statuses",
            f"names `{status}`, which plain issues cannot hold: an issue is "
            f"`{OPEN}` or `{CLOSED}` and there is no status field to carry a "
            "third word. Map the roles this project needs onto those two, or "
            "state a tracker that has more states.",
        )
    # ⛔ Idempotent, by reading before writing -- which is also the pull-request
    # guard for this operation. The host's two verbs are transitions rather than
    # assignments: closing a closed item and reopening an open one both **fail**,
    # so a role advancing to a role the item already holds would get a failure
    # for something that had in fact already happened.
    item = read_item(number)
    if _must_text(item["state"]).lower() == status:
        return item
    verb = "close" if status == CLOSED else "reopen"
    _gh(["issue", verb, str(item["number"]), "--repo", _repo()], parse=False)
    return read_item(_number(item))


def close_item(number: int | str) -> Block:
    """Close the item as completed, for one answered with no change (§ 4.2).

    ⛔ Read first, as `set_state` reads: closing a closed issue fails on this
    host, and a `terminal` status mapped to `closed` has closed it already.
    """
    item = read_item(number)
    if _must_text(item["state"]).lower() == CLOSED:
        return item
    _gh(["issue", "close", str(item["number"]), "--repo", _repo(),
         "--reason", "completed"], parse=False)
    return read_item(_number(item))


def write_body(number: int | str, body: str, before: str) -> Block:
    """The item's body replaced, where it is still the one the caller read (§ 3).

    ⛔ Read first, which is the pull-request guard here too: the client edits a pull
    request's body through the same number. A body already equal to the new one
    is written nowhere.
    """
    item = read_item(number)
    if port.same_body(item.get("body"), body):
        return item
    port.hold_as_read(item["number"], item.get("body"), before)
    _gh(["issue", "edit", str(item["number"]), "--repo", _repo(), "--body", body], parse=False)
    written = read_item(_number(item))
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
    path = conversation.comments_path(_repo(), _number(item))
    return {
        "number": item["number"],
        "comments": [
            one for one in conversation.comments_of(_gh(["api", "--paginate", path]), path)
        ],
    }


def set_labels(number: int | str, labels: list[str]) -> Block:
    """Every label in one call, so there is no partial set to report.

    ⛔ **Set, not add.** The host's verbs are `--add-label` and
    `--remove-label`, so adding alone would leave whatever was already there and
    `set_labels(n, ["a"])` on an item labelled `b` would answer `[a, b]` -- a
    role asking for a set and getting a union. Both verbs go in **one** `gh`
    call, which is what the operation asks for and what keeps a partial set from
    existing at all: there is no window in which the additions have landed and
    the removals have not.
    """
    wanted = set(labels)
    item = read_item(number)
    current = {str(_at(label, "name")) for label in _must_list(item["labels"])}
    if wanted == current:
        return item
    args = ["issue", "edit", str(item["number"]), "--repo", _repo()]
    for label in sorted(wanted - current):
        args += ["--add-label", label]
    for label in sorted(current - wanted):
        args += ["--remove-label", label]
    _gh(args, parse=False)
    return read_item(_number(item))


def create_label(name: str) -> Block:
    """One label brought into the repository's own label set, by its name.

    ⛔ **A label already there is reported and left alone**, never recreated or
    recoloured: the repository's own colour and description for it are somebody's
    choice, and `gh label create --force` would overwrite both. Asked by name
    first, through the reading that separates *absent* from *could not be read*,
    so a label nobody could look up is a failure rather than a create made blind.
    """
    label = str(name).strip()
    if not label:
        raise ConfigError(
            "tracker.operations.create_label",
            f"was handed {name!r}; a label is created by its name, and a blank one "
            "is no name a configuration could carry.",
        )
    repo = _repo()
    if _label_exists(repo, label):
        return {"label": label, "created": False}
    _gh(["label", "create", label, "--repo", repo], parse=False)
    return {"label": label, "created": True}


def assign(number: int | str, who: str = "@me", replace: bool = False) -> Block:
    """The item assigned to the person the role acts for.

    ⚠️ This says *taken* and nothing more. Where every session authenticates as
    one account it cannot say **which** session holds the item, so a claim does
    not rest on it -- that is #70's, and `assign`'s own stated fallback says as
    much.

    ⛔ **Read first, like every other write here.** This was the one operation
    that wrote before it read, so neither the pull-request guard nor the argument
    guard covered it: an argument the client reads as naming its own repository
    had the assignment land there, and the read that would have refused it ran
    afterwards.

    `replace` removes every assignee the read found in the same edit, which is a
    person's answer to a take-over (§ 10) and never the default: without it the
    identity is added beside whoever is already there.
    """
    item = read_item(number)
    args = ["issue", "edit", str(item["number"]), "--repo", _repo(), "--add-assignee", who]
    if replace:
        held = [
            str(one.get("login")) for one in as_list(item.get("assignees") or [])
            if isinstance(one, dict) and one.get("login")
        ]
        if held:
            args += ["--remove-assignee", ",".join(held)]
    _gh(args, parse=False)
    return read_item(_number(item))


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

    Two measured properties, both easy to get backwards:

    - the call is posted on the **blocked** item, not on the blocker;
    - its body carries the blocker's **internal id**, not its number. The two
      are different integers and the wrong one either errors or, worse,
      addresses an unrelated issue.

    ⚠️ The relation bumps neither item's `updated_at`, so nothing that polls for
    modified issues can see it afterwards. That is why the close-out role reads
    the graph in full rather than asking what changed.

    ⛔ **Both numbers go through `read_item` first.** The id lookup below uses the
    REST issues endpoint, which answers for pull requests too, so without this a
    pull request number recorded a real relation against a pull request and
    returned as though it had worked. This is a write, and it was the worst of
    the two the guard was missing.
    """
    repo = _repo()
    # ⛔ The numbers in the answer are the host's and never the arguments, for
    # `read_blockers`'s reason one function down: the port passes every value
    # from an invocation as text, and the two guard reads already hold the
    # host's own integers.
    blocked_item, blocker_item = read_item(blocked), read_item(blocked_by)
    blocker_id = _gh(
        ["api", relation.issue_path(repo, _number(blocker_item)), "--jq", ".id"],
        parse=False,
    )
    _gh([
        "api", "--method", "POST",
        relation.blocked_by_path(repo, _number(blocked_item)),
        "-F", f"issue_id={blocker_id}",
    ])
    return {
        "blocked": blocked_item["number"],
        "blocked_by": blocker_item["number"],
        "blocker_id": _integer(blocker_id),
    }


def read_blockers(number: object) -> Block:
    """The items this one is recorded as blocked by, each with its own state.

    The read half of `link_dependency`, on the same endpoint and the same object:
    a relation is posted on the **blocked** item, so this reads that item's own
    dependencies rather than searching for what points at it.

    ⛔ **Every page, not the first one**, for the reason
    `_code_host_dependency.blockers_of` states.

    ⚠️ **Read through `read_item` first**, so the pull-request guard covers this
    too: the path is the issues one, which answers for a pull request as well, and
    a blocker list read off a pull request is an answer about the wrong object.

    ⚠️ An empty answer is an item with no recorded blocker, which is a real
    answer here -- the capability is present. A tracker that *cannot* be asked is
    the absent case, and the port reports that rather than this.

    ⛔ The address and the shape of one entry come from the module the board's
    implementation shares with this one: both kinds reach the same host, and two
    copies of one grammar are two statements allowed to disagree.

    ⛔ **The number in the answer is the host's and never the argument.** The
    port passes every value from an invocation as text, so echoing the argument
    put a string beside blocker entries carrying integers -- one answer, two types
    for one field name, and a consumer keying a dict on either mismatches in
    silence. ⚠️ The guard read above already holds the host's own integer, so this
    costs no call.
    """
    item = read_item(number)
    # ⚠️ The path takes the host's own number too, not the argument: the guard
    # read above normalises one and leaving the other raw had the two halves of
    # one call addressing different things.
    path = relation.blocked_by_path(_repo(), _number(item))
    return {
        "number": item["number"],
        "blockers": [
            one for one in relation.blockers_of(_gh(["api", "--paginate", path]), path)
        ],
    }


def _integer(value: Value) -> int:
    """`value` as `int` reads it, refused as `int` refuses it."""
    if isinstance(value, (int, float, str)):
        return int(value)
    raise TypeError(
        f"int() argument must be a string or a number, not {type(value).__name__!r}"
    )


def link_for_close(number: int | str) -> str:
    """The reference that closes the item when the branch lands.

    Declarative: the text goes in the pull request body and the host does the
    rest on merge. Returned rather than written, because the body belongs to the
    role opening the pull request and this adapter has no business composing it.

    ⚠️ Makes **no host call**, so the pull-request guard does not apply here
    either -- this composes a string out of the number it was given and asserts
    nothing about what that number names.

    ⛔ **The number is held to a decimal integer anyway**, which is the one thing
    this can get wrong silently: every other operation's bad argument comes back
    as a refusal from the host, while this one composes a reference the host will
    never resolve and nothing reports that it did not. ⚠️ Measured on a non-ASCII
    decimal digit, which `isdecimal` admits and the host does not.
    """
    return f"Closes #{item_number(number, operation='link_for_close')}"


# What closed an item, and whether that thing merged. ⚠️ The state word alone
# cannot answer this: measured on a probe item closed by hand, reading only the
# state reported the host's automation as having fired when nothing had merged.
# `includeClosedPrs` is needed because a pull request that closed an item is
# itself closed by then.
CLOSED_BY_QUERY = """
query($owner:String!, $name:String!, $number:Int!) {
  repository(owner:$owner, name:$name) {
    issue(number:$number) {
      state
      closedByPullRequestsReferences(first:10, includeClosedPrs:true) {
        pageInfo { hasNextPage }
        nodes { number merged mergeCommit { oid } }
      }
    }
  }
}
"""


def advance_on_merge(number: int | str) -> Block:
    """Whether the host's own automation moved the item off a merge.

    A confirmation and not an assertion: the capability being present means the
    procedure does **not** call `set_state` itself, and the only honest way to
    report that is to ask the host what happened. `advanced: false` is a real
    answer -- the closing reference was missing from the body, or the pull
    request was closed rather than merged -- and it is one a role can act on,
    which a no-op declaration would have hidden.

    ⛔ **Closed is not advanced.** The move is reported only where a pull request
    that closed this item actually merged, and `merged_by` names it. An item
    somebody closed by hand is `advanced: false` with `state: CLOSED`, which is
    the answer a role needs: the item is off the board, and the automation this
    capability claims did not do it.
    """
    repo = _repo()
    # Read first, so this operation is guarded too. The query below addresses
    # `issue(number:)`, which answers null for a pull request rather than
    # refusing, and null is indistinguishable here from an item that is not
    # there -- so the clearer refusal has to come from the guard.
    # ⛔ And the number the query and the answer carry is the **host's**, read off
    # that guard's own answer rather than taken from the argument: the port passes
    # every value as text, and a typed GraphQL variable built from the argument is
    # the half of one call that disagrees with the other.
    addressed = read_item(number)["number"]
    owner, name = repo.split("/")
    issue = _at(_gh([
        "api", "graphql", "-f", f"query={CLOSED_BY_QUERY}",
        "-f", f"owner={owner}", "-f", f"name={name}", "-F", f"number={addressed}",
    ]), "data", "repository", "issue")
    if issue is None:
        raise port.HostUnavailable(
            f"`gh api graphql` (closedByPullRequestsReferences) answered null for "
            f"#{addressed} in {repo}, so what closed it could not be read."
        )
    merged = [
        node for node in _list_at(issue, "closedByPullRequestsReferences", "nodes")
        if _at(node, "merged")
    ]
    return {
        "number": addressed,
        "advanced": _must_text(_at(issue, "state")).lower() == CLOSED and bool(merged),
        "state": _at(issue, "state"),
        "merged_by": [
            {"pull_request": _at(node, "number"), "commit": _oid(_at(node, "mergeCommit"))}
            for node in merged
        ],
    }


def _oid(commit: Value) -> Value:
    """The commit a reference merged as, `None` where the host names none."""
    return _must_block(commit or {}).get("oid")


def read_closing_change(number: int | str) -> Block:
    """The change that closed this item, and the commit it landed as.

    `link_for_close`'s own read, after the fact: that operation composes the
    reference and this one reports what the host did with it. ⚠️ **Not
    `advance_on_merge` under another name** -- that one answers whether the
    automation moved the item and carries a verdict about the item's state, while
    this answers *which change* and *which commit*, which is what a landed record
    carries. One query serves both and the two readings are deliberately apart:
    a role wanting the pull request has no use for an `advanced` boolean, and a
    role wanting the move has no use for a commit.

    ⛔ **The last reference wins where the host names several.** The list is the
    host's own order and the newest is the one that closed it; an answer carrying
    all of them would leave every consumer picking, which is this choice made
    once rather than per reader. ⚠️ **Every reference is still returned** beside
    it, so a consumer that needs to see the pile can. ⛔ **And that choice is
    exactly why a short answer is refused below rather than read**: *the last of
    what came back* is only the newest where everything came back.

    ⛔ **An item with no closing reference comes back with `change: None`**, which
    is a real answer and not an absence: the capability is present and the host
    holds nothing -- an item closed by hand. ⚠️ The port's stated fallback covers
    a tracker that cannot be asked, and a role must not read this as that.

    ⛔ **A merged reference with no commit is reported as it reads.** The commit
    is the host's and a reference that merged always carries one, so a null there
    is the host declining to answer rather than a change that landed nowhere --
    and it is handed on as null rather than filled in from the branch.

    ⚠️ **Read through `read_item` first**, for `advance_on_merge`'s reason: the
    query addresses `issue(number:)`, which answers null for a pull request, and
    null here is indistinguishable from an item that is not there.
    """
    repo = _repo()
    addressed = read_item(number)["number"]
    owner, name = repo.split("/")
    issue = _at(_gh([
        "api", "graphql", "-f", f"query={CLOSED_BY_QUERY}",
        "-f", f"owner={owner}", "-f", f"name={name}", "-F", f"number={addressed}",
    ]), "data", "repository", "issue")
    if issue is None:
        raise port.HostUnavailable(
            f"`gh api graphql` (closedByPullRequestsReferences) answered null for "
            f"#{addressed} in {repo}, so what closed it could not be read."
        )
    # ⛔ **A connection the host says has more is refused and never taken short**,
    # which is the sibling kind's own rule over this same connection: the query
    # asks for one page because it is nested inside a single object with no
    # cursor to follow, so a truncated answer would hand a *last reference* that
    # is the newest of ten rather than the newest there is -- and a landed record
    # naming the wrong change reads exactly like one naming the right one.
    closed_by = _must_block(_at(issue, "closedByPullRequestsReferences"))
    if _must_block(closed_by.get("pageInfo") or {}).get("hasNextPage"):
        raise port.HostUnavailable(
            f"the pull requests that closed #{addressed} came back with "
            f"{len(_list_at(closed_by, 'nodes'))} node(s) and the host saying it has more, in "
            "a shape this query asks for in one page. The answer is short and "
            "nothing in it says so, so it is refused rather than read."
        )
    references: list[Block] = [
        {
            "change": _at(node, "number"),
            "merged": bool(_at(node, "merged")),
            "commit": _oid(_at(node, "mergeCommit")),
        }
        for node in _list_at(closed_by, "nodes")
    ]
    closing = references[-1] if references else None
    return {
        "number": addressed,
        "state": _at(issue, "state"),
        "change": closing["change"] if closing else None,
        "merged": closing["merged"] if closing else None,
        "commit": closing["commit"] if closing else None,
        "references": [one for one in references],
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
    answer = _gh([
        "api", "graphql", "-f", f"query={closing_reading.CLOSING_LIST_QUERY}",
        "-f", f"owner={owner}", "-f", f"name={name}", "-F", f"number={addressed}",
    ])
    return closing_reading.closing_list(
        repo, addressed, _must_block(_must_block(answer).get("data") or {}).get("repository"),
        landing,
    )


def create_grouping(value: str, *, grouping: Block) -> Block:
    """The milestone this grouping names, brought into existence.

    ⛔ **Idempotent, by reading before writing**, which is
    `mark_grouping_released`'s rule at the same object: a second create answers
    with the milestone that is already there rather than refusing, because a run
    that retried after a failure partway through would otherwise be stopped by
    its own first attempt. ⚠️ **And `created` says which happened**, a grouping
    this call found being a different fact from one it made.

    ⛔ **A closed milestone of that title is answered as found and never
    reopened.** Reopening is a state change about a published grouping, which is
    `mark_grouping_released`'s own direction, so a create that silently undid one
    would be making a release's mark on the strength of a name collision.

    ⛔ **The title is the project's own word for the grouping**, matched the way
    `_milestone` matches it, and nothing here invents one: § 4.8's value is what
    sits on the item.
    """
    _native_milestone(grouping, "create_grouping")
    # ⛔ `_held_milestone` and not `_milestone`, which is the one place the two
    # differ and the reason the pair exists: *no such milestone* is what this
    # operation is for, while an **ambiguous** title still refuses here -- two
    # milestones a project cannot tell apart is a defect in the text either way,
    # and a create that caught that refusal would answer *already there* about a
    # grouping it could not name.
    held = _held_milestone(value)
    if held is not None:
        return {
            "grouping": (grouping or {}).get("name"),
            "value": held["title"],
            "state": held.get("state"),
            "created": False,
            "already": True,
        }
    made = _must_block(_gh([
        "api", "--method", "POST", f"repos/{_repo()}/milestones",
        "-f", f"title={value}",
    ]))
    return {
        "grouping": (grouping or {}).get("name"),
        "value": made.get("title", value),
        "state": made.get("state"),
        "created": True,
        "already": False,
    }


def _milestones() -> list[Block]:
    """Every milestone this repository holds.

    ⛔ **Across both states**, which is this host's own trap: the listing
    defaults to the open ones, so a release already marked would come back
    absent and the next ask would read as *no such milestone* rather than as
    *already closed*.
    """
    repo = _repo()
    held = _gh(["api", "--paginate", f"repos/{repo}/milestones?state=all"])
    if not isinstance(held, list):
        raise port.HostUnavailable(
            f"`gh api repos/{repo}/milestones` answered something that is not a "
            "list, so which milestones this repository holds could not be read."
        )
    return [_must_block(one) for one in held]


def _held_milestone(value: str) -> Block | None:
    """The milestone this repository holds under `value`, or `None` for none.

    ⛔ **Absence is returned and ambiguity is raised**, which is the whole reason
    this is not `_milestone` below: one caller exists to create what is not there
    and every other caller addresses what must already be, so the *absent* answer
    is a value and the *unnameable* one is a refusal for all of them. The matching
    itself is `_code_host_milestone`'s.
    """
    return milestone.held(_milestones(), value, _repo())


def _milestone(value: str) -> Block:
    """The milestone `value` names, refusing where this repository holds none.

    The reading every operation but `create_grouping` takes: a grouping that is
    not there is a defect in the text rather than a capability that is absent.
    """
    return milestone.named(_milestones(), value, _repo())


def _native_milestone(grouping: Block, operation: str) -> None:
    """Refuse a grouping this tracker holds nowhere, with the key named.

    ⛔ `set_state`'s refusal one facet over, and the same kind of answer: a
    carrier plain issues have no object for is a **defect in the text** rather
    than an absent capability (§ 4.2's rule for a status word this tracker
    cannot hold). An implementation that answered for a label grouping here
    would be closing something that is not a release.
    """
    carrier = (grouping or {}).get("carrier")
    if carrier != "native_milestone":
        raise ConfigError(
            "work_item.grouping.carrier",
            f"is {carrier!r}, and `{operation}` on plain issues addresses the "
            "milestone an issue carries natively. A label is a word on an item "
            "with nothing to close and no field exists here to hold a grouping, "
            "so this is a configuration this tracker cannot hold rather than an "
            "operation it is missing.",
        )


def grouping_items(value: str, *, grouping: Block) -> Block:
    """The items this repository holds in one milestone, across both states.

    ⛔ **Both states, as `search_items` is**: § 33 reads this set to hold it to a
    role, and a release held by an item somebody closed by hand is still a fact
    about the release. The set narrowed to the open ones would answer *nothing is
    short* for a grouping whose every item had moved.

    Items come back in the host's own field names, the ones `read_item` returns,
    so the port places each of them against `statuses` with nothing renamed --
    and ⛔ **`body` is not among them**, for `search_items`'s reason: this is a
    set, and a set call pulling every body is a backlog in the window.

    ⚠️ The bound is this host's listing bound and the answer carries it, because
    the layer reading this is required to report one: `at_limit` says the host
    had at least this many and never that it had more.
    """
    _native_milestone(grouping, "grouping_items")
    # ⛔ Resolved through the listing first, so a milestone this repository does
    # not hold is refused by name rather than coming back as an empty set -- which
    # is `search_items`'s unknown-label rule, at the one read a release rests on.
    held = _milestone(value)
    items = _must_list(_gh([
        "issue", "list", "--repo", _repo(),
        "--milestone", str(held["title"]),
        "--state", "all",
        "--limit", str(MILESTONE_LIMIT),
        "--json", "number,title,state,stateReason,labels,assignees,updatedAt,url",
    ]))
    return {
        "grouping": (grouping or {}).get("name"),
        "value": held["title"],
        "state": held.get("state"),
        "limit": MILESTONE_LIMIT,
        "at_limit": len(items) >= MILESTONE_LIMIT,
        "items": items,
    }


def mark_grouping_released(value: str, *, grouping: Block) -> Block:
    """Close the milestone this grouping names, which is the release's own mark.

    ⛔ **Idempotent, by reading before writing**, which is `set_state`'s rule at
    the one object a deploy touches that is not an item: a release marked twice
    is a second write nobody asked for, and a run that retried after a failure
    partway through would make one.

    ⚠️ **Closing the milestone closes nothing in it**, which is § 4.8's
    `closes_items` as this host behaves: the issues keep whatever state they
    have, and the items' own move is the port's separate advance. A project
    stating otherwise is refused where the configuration is read.
    """
    _native_milestone(grouping, "mark_grouping_released")
    held = _milestone(value)
    if str(held.get("state", "")).lower() == CLOSED:
        return {
            "grouping": (grouping or {}).get("name"),
            "value": held["title"],
            "state": held.get("state"),
            "marked": False,
            "already": True,
        }
    marked = _must_block(_gh([
        "api", "-X", "PATCH",
        f"repos/{_repo()}/milestones/{held['number']}",
        "-f", f"state={CLOSED}",
    ]))
    return {
        "grouping": (grouping or {}).get("name"),
        "value": marked.get("title", held["title"]),
        "state": marked.get("state"),
        "marked": True,
        "already": False,
    }


def read_grouping_released(value: str, *, grouping: Block) -> Block:
    """Whether the milestone this grouping's value names is closed, the release's own mark.

    ⛔ **A read of the state `mark_grouping_released` writes, and nothing else**:
    a closed milestone is released, an open one is not, and the issues in it are
    not read -- whether they are done is each item's own state. A milestone this
    repository does not hold is refused by name through the listing, as the close
    refuses it, so a caller reads it as unread rather than as open.
    """
    _native_milestone(grouping, "read_grouping_released")
    held = _milestone(value)
    return {
        "grouping": (grouping or {}).get("name"),
        "value": held["title"],
        "state": held.get("state"),
        "released": str(held.get("state", "")).lower() == CLOSED,
    }


def open_groupings(*, grouping: Block) -> Block:
    """The open milestones, in the order of their due dates (§ 3).

    ⛔ The order and the unplaced ones are `_code_host_milestone`'s, shared with
    the board beside this module. ⚠️ The listing is read whole, through the
    host's own pagination, so nothing here is cut by a page bound.
    """
    _native_milestone(grouping, "open_groupings")
    return {
        "grouping": (grouping or {}).get("name"),
        "at_limit": False,
        **milestone.open_in_order(_milestones()),
    }


def self_test() -> int:
    """This implementation's suite, which lives in the module beside it.

    ⛔ **Scoped to the relation between two work items, and the scope is printed
    by every run** rather than left in a docstring: this module had no suite at
    all until those operations landed, and a suite that exists reads as a module
    that is held. What the rest of it is held by is still the port's own contract
    and a reader, and the run says so in both directions.

    ⚠️ The suite's module name opens with `_`, which is what keeps discovery from
    reading it as an implementation that names no kind.
    """
    from adapters import _github_issues_suite as suite

    run: object = getattr(suite, "self_test")
    failed: object = None
    if callable(run):
        failed = run()
    if not isinstance(failed, int):
        raise TypeError(f"the suite answered {failed!r} where an exit status belongs")
    return failed


def read_vocabulary() -> Block:
    """What this tracker states its own words are, before a configuration exists.

    ⛔ **Three readings, each answering for itself.** A vocabulary read, one the
    tracker states none of, and one this module could not establish are three
    different facts, and a shape that could only say *empty* would collapse the
    last two into the first -- which is § 2's absence-of-signal rule arriving
    where a setup step would quietly write a guess.

    ⚠️ **The statuses are not a call.** An issue here is open or closed and there
    is no status field to carry a third word, which `set_state` above already
    refuses anything else for -- so this reads that same pair rather than asking
    the host what its states are.

    ⚠️ **The types are the repository's own answer**, and stating them is not a
    project carrying its type in them: that is § 4.1's question and stays asked.

    ⛔ **No repository at all refuses the whole read**, by `_repo`'s own refusal
    naming `host.repo`. The status pair is this module's constant rather than
    anything the tracker said, so returning it beside two unestablished parts
    would report a tracker interrogated when nothing was addressed. ⚠️ A slug in
    the wrong shape is a different case and stays per vocabulary, below.
    """
    if _bound is None or not _bound.get("host.repo"):
        _repo()
    reading: Block = {
        "statuses": {
            "answer": port.VOCABULARY_READ,
            "values": [OPEN, CLOSED],
            "because":
                "an issue here is one of the host's own two states, and there is "
                "no field to carry a third word",
        },
    }
    try:
        labels = _gh(["label", "list", "--repo", _repo(), "--json", "name",
                      "--limit", str(LABEL_LIMIT)])
    # ⛔ The configuration's own refusal is caught here as well as the host's,
    # and per vocabulary rather than for the whole read: a slug this adapter
    # cannot address is a reason the **labels** are unestablished, and the status
    # pair above does not depend on it. Letting it out would take a reading that
    # answered down with one that could not.
    except (ConfigError, port.HostUnavailable) as error:
        reading["labels"] = {
            "answer": port.VOCABULARY_UNESTABLISHED,
            "values": None,
            "because":
                f"this repository's labels could not be read: {error}. ⛔ Not "
                "read as a repository with no labels",
        }
    else:
        names = [
            str(name) for one in _must_list(labels)
            for name in (_must_block(one).get("name"),) if name
        ]
        reading["labels"] = {
            "answer": port.VOCABULARY_READ if names else port.VOCABULARY_NONE,
            "values": [name for name in names],
            "because":
                f"{len(names)} label(s) on {_repo()}"
                if names else
                f"{_repo()} carries no label at all, which is a repository's "
                "ordinary state rather than a reading that failed",
        }
    reading["types"] = native_type.vocabulary(_gh, _repo)
    return reading


ADAPTER = port.Adapter(binder=bind, operations={
    "read_item": read_item,
    "read_vocabulary": read_vocabulary,
    "search_items": search_items,
    "create_item": create_item,
    "item_number": item_number,
    "set_state": set_state,
    "close_item": close_item,
    "write_body": write_body,
    "comment": comment,
    "read_comments": read_comments,
    "set_labels": set_labels,
    "create_label": create_label,
    "assign": assign,
    "read_identity": read_identity,
    "link_dependency": link_dependency,
    "read_blockers": read_blockers,
    "link_for_close": link_for_close,
    "read_closing_change": read_closing_change,
    "read_closing_list": read_closing_list,
    "advance_on_merge": advance_on_merge,
    "grouping_items": grouping_items,
    "create_grouping": create_grouping,
    "open_groupings": open_groupings,
    "mark_grouping_released": mark_grouping_released,
    "read_grouping_released": read_grouping_released,
    # ⛔ The operations this tracker has nothing to implement against are named
    # once, below, and read from there by the suite.
}, state_only=True)  # a plain issue is open or closed, and nothing else records where it stands

# The ones absent because the tracker has nothing to implement them against, each
# with its reason:
#
#   * the checklist operations, because plain issues have no check-item
#     object at all -- a task list is markdown inside the body, which is precisely
#     what `checklist_write`'s stated fallback already says to do, so implementing
#     them against body text would dress the fallback up as a capability and cost
#     a role the knowledge that it is reading prose;
#   * `set_field`, for the same kind of reason one object up: an issue here has no
#     field of its own to write, and what another tracker keeps in a field -- an
#     estimate, a date, a code root -- reaches a plain issue as a label or as body
#     text, which is that operation's own stated fallback.
#   * `link_relation` and `read_relations`, because this host has no link type a
#     project can name: what it records between two issues is the dependency,
#     which is `link_dependency`'s, and a parent and its sub-issues, which is a
#     decomposition the host counts progress over rather than a relation that
#     blocks nothing. Mapping a project's *related* onto the hierarchy would file
#     one item as a piece of another. So the relation stays the prose line a body
#     already carries, which is § 3's stated fallback.
#   * `read_current_grouping`, because a milestone here carries no mark saying it
#     is the open one: several stay open at once and a due date is a date rather
#     than a mark, so reading one as current would be this module choosing the
#     grouping. The value arrives on the invocation, which is § 3's fallback.
#
# ⛔ Written once, here, and read by the suite rather than restated in it: one more
# absence would otherwise be an operation nobody noticed going missing -- which is
# exactly what happened to `set_field`, absent while the docstring said *except
# the checklist ones*.
DELIBERATELY_ABSENT = (
    "set_field",
    "link_relation",
    "read_relations",
    "read_current_grouping",
    "checklist_read",
    "checklist_write",
    "checklist_item_delete",
)
