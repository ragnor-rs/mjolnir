from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import documents  # noqa: E402
import performance  # noqa: E402
import rules_files  # noqa: E402
import try_it  # noqa: E402
from _guard_answers import Reading  # noqa: E402
from _host_reads import (  # noqa: E402
    COMMIT, _run_host, _throttled, _timed_out, change_head, host_comments,
)
from _leases import HOST_TIMEOUT  # noqa: E402
from _merge_record import (  # noqa: E402
    APPROVED, CHANGE_ADDRESS, DECLINED, DONE_CITATION, MERGE_QUESTION, POLICY_BY, TRY_IT_CHECK,
    WAIVED, answers_in, recorded_answer,
)
from _offer import waiver_unproved  # noqa: E402
from _values import Block, ConfigError, as_block, as_blocks, as_texts, as_value  # noqa: E402
from config import Config, as_patterns, parse_trigger  # noqa: E402

if TYPE_CHECKING:
    from _leases import HostRun

# § 2's key for what an approval covers, the value that widens it, and the value
# a project that states nothing has.
APPROVAL_COVERS = "host.landing.approval_covers"
COVERS_COMMIT = "commit"
COVERS_CONTENT = "content"

# § 13's done list as the guard reads it (issue 712). ⛔ The check names are the
# surface's: a question carries a verdict where it is both a recorded question and
# a done check, read from the two alternations, so no list of them is kept here.
DONE_KEY = "done"
DONE_BY_PERSON = "human"
DONE_MERGED = "merged"
TRY_IT_CITATION = "schema § 53 → What the finishing role does with it"
MERGES = "This command merges"

# The newest run of a gate that reads the change's body holds the merge (issue 839).
GATE_CITATION = (
    "schema § 7 → The newest run of a body-reading gate holds the merge beside the done checks"
)

# The event type whose trigger makes a workflow one that reads the body as it stands.
BODY_EDITED = "edited"

# The events whose `edited` is the change's own, and whose runs read the change: a run of
# any other event at the same head -- a push -- is not a reading of the body.
CHANGE_EVENTS = ("pull_request", "pull_request_target")

# ⛔ What the gate's reads share, in seconds, beside the done checks' reads: the guard's
# carrier timeout holds HOST_TIMEOUT x MERGE_READS + GATE_BUDGET and the budget § 38's
# reading of a split shares, which `_enforce_suite.py` asserts, since a
# hook killed at its limit lets the merge through unheld.
GATE_BUDGET = 10

# The largest page the run listing asks for; a full page is read as unread, never whole.
GATE_PAGE = 100
MERGE_MODE_KEY = "merge.mode"

# The setting under which a person merges on the host's own interface, and no
# session merges by any route this guard holds.
MERGE_MODE_PERSON = "person_on_host"


def patch_lines(diff: str) -> list[str] | None:
    """What a diff changes, with where it sits taken out; None where it cannot say.

    ⛔ What is dropped is the hunk's line numbers and the blob names, the two
    things a rebase moves without changing a line. Every other character is kept,
    whitespace included, which is why this is not `git patch-id`.

    ⛔ A file the diff does not show is one nothing can be said about: a binary
    file's bytes are not in the text, so it answers None rather than *the same*.
    """
    kept = []
    in_hunk = False
    # ⚠️ Split on the newline alone: `splitlines` also cuts at a form feed or a
    # carriage return inside a line, and the remainder would read as a header.
    for line in diff.split("\n"):
        if line.startswith("diff --git "):
            in_hunk = False
        elif line.startswith("@@"):
            in_hunk = True
            kept.append("@@")
            continue
        if not in_hunk:
            if line.startswith(("Binary files ", "GIT binary patch")):
                return None
            if line.startswith("index "):
                continue
        kept.append(line)
    return kept


def same_content(slug: str, base: str, approved: str, head: str,
                 run: HostRun | None = None) -> tuple[bool | None, str]:
    """(whether both commits carry one change against the base, why not where not).

    ⛔ None where either diff went unread -- stopped at its bound, refused for a rate
    limit, or failed: an unread comparison is no answer that the two differ, and
    the caller refuses it as unestablished rather than asking a person again.
    """
    runner = run if run is not None else _run_host
    read: list[list[str]] = []
    for commit in (approved, head):
        what = f"what {commit} changes"
        try:
            code, out = runner(
                ["api", "-H", "Accept: application/vnd.github.diff",
                 f"repos/{slug}/compare/{quote(base, safe='')}...{commit}"],
                HOST_TIMEOUT,
            )
        except subprocess.TimeoutExpired:
            return None, _timed_out(what, HOST_TIMEOUT)
        except Exception as error:  # noqa: BLE001 -- any failure is a named absence
            return None, f"{type(error).__name__} while reading what {commit} changes"
        lines = patch_lines(out) if code == 0 else None
        if code != 0:
            return None, _throttled(out, what) or f"the host did not say {what}"
        if lines is None:
            return False, f"what {commit} changes includes a binary file the diff does not show"
        if not any(lines):
            return False, f"the host's answer about what {commit} changes was empty"
        read.append(lines)
    if read[0] != read[1]:
        return False, "the two commits do not carry the same change against the base"
    return True, ""


def _views(config: Reading) -> list[Config]:
    """§ 1's roots of a configuration, or none for a stand-in that carries no roots."""
    return list(config.views.values()) if isinstance(config, Config) else []


def _landing(config: Reading, slug: str, key: str, narrow: str) -> str:
    """One of § 2's landing keys for the repository a change is in.

    ⛔ Read from the root whose repository the change is in, and the narrow value
    where there is none: a repository the project states nothing about has not
    widened anything.
    """
    for view in [*_views(config), config]:
        try:
            if view.get("host.repo") == slug:
                return str(view.get(key) or narrow)
        except Exception:  # noqa: BLE001 -- a read that stops widens nothing
            continue
    return narrow


def approval_covers(config: Reading, slug: str) -> str:
    """What an approval covers in this repository, by § 2's key."""
    return _landing(config, slug, APPROVAL_COVERS, COVERS_COMMIT)


def person_merges(config: Reading) -> bool:
    """Whether the project states that a person merges on the host, and no session does.

    ⛔ A setting that cannot be read is not this one: the guard then holds the merge to
    its record as it always has, which refuses rather than allows.
    """
    try:
        return str(config.get(MERGE_MODE_KEY) or "") == MERGE_MODE_PERSON
    except Exception:  # noqa: BLE001 -- an unread setting is the default's
        return False


def person_checks(config: Reading) -> tuple[list[str], str | None]:
    """The done checks a person answers that stand before `merged`, or why they are unread.

    ⛔ The whole list where no `merged` entry stands, which § 13 reads as entirely
    pre-merge. A list that is absent or empty holds nothing here.
    """
    try:
        entries = as_blocks(as_value(config.get(DONE_KEY)))
    except Exception as error:  # noqa: BLE001 -- an unread list is named, never empty
        return [], f"`{DONE_KEY}` could not be read ({type(error).__name__})"
    held: list[str] = []
    for entry in entries:
        check = str(entry.get("check") or "")
        if check == DONE_MERGED:
            break
        if str(entry.get("answered_by") or "") == DONE_BY_PERSON and check:
            held.append(check)
    return held, None


def _check_remedy(config: Reading, slug: str, number: str, head: str, check: str) -> str:
    if check != TRY_IT_CHECK or person_merges(config):
        return (
            f"Put `{check}` to a person about {head}, on its own and before the merge ask, then "
            f"record their answer:\n"
            f"  python3 {HERE / 'enforce.py'} record \\\n"
            f"    --change {slug}#{number} --question {check} --head {head} \\\n"
            f"    --verdict '<the verdict>' --given '<the answer as it came back>' "
            "--by '<who answered>'"
        )
    script = HERE / "merge_offer.py"
    ran = " --run <the run record>" if try_it.target(config) is not None else ""
    return (
        f"Put the merge offer to a person about {head}, exactly as the first command prints it, "
        "then record their pick with the second:\n"
        f"  python3 {script} compose --change {slug}#{number} --head {head} \\\n"
        "    --item <the item> --body <the change's body> --facts <the ask's facts> "
        f"--root <the item's tree>{ran}\n"
        f"  python3 {script} record --change {slug}#{number} --head {head} "
        "--by '<who answered>'"
    )


def _waiver_refused(slug: str, number: str, head: str, comments: list[str], answer: dict[str, str],
                    check: str, transcript: str) -> str:
    if check != TRY_IT_CHECK:
        return f"`{WAIVED}` is a verdict of `{TRY_IT_CHECK}` alone"
    if answer["at commit"] != head:
        return f"it was waived at {answer['at commit'] or 'no commit'}, and a waiver is one commit's"
    written = next(body for body in reversed(comments)
                   if any(row["question"] == check for row in answers_in(body)))
    merging = recorded_answer([written], MERGE_QUESTION)
    if (merging is None or merging["verdict"] != APPROVED or merging["at commit"] != head
            or merging["answered by"] != answer["answered by"]
            or answer["answered by"] == POLICY_BY):
        return ("the comment waiving it carries no approval of the merge by the same person at this "
                "commit")
    return waiver_unproved(transcript, f"{slug}#{number}", head)


def check_unpassed(config: Reading, slug: str, number: str, base: str, head: str,
                   comments: list[str], check: str, *, host: HostRun | None = None,
                   acting: str = MERGES, transcript: str = "") -> str:
    """Why a person-answered done check does not pass at this head; empty where it does.

    `acting` opens the refusal: the merge guard's command, or the merge ask `qa.py ask` holds.
    """
    answer = recorded_answer(comments, check)
    offered = check == TRY_IT_CHECK and not person_merges(config)
    remedy = _check_remedy(config, slug, number, head, check)
    if answer and answer["verdict"] == APPROVED:
        given = answer["at commit"]
        if given == head:
            return ""
        why = "the two are not the same commit"
        if not COMMIT.match(given):
            given, why = given or "no commit", "the record names no commit to compare"
        elif approval_covers(config, slug) == COVERS_CONTENT:
            same, why = same_content(slug, base, given, head, run=host)
            if same:
                return ""
            if same is None:
                return (
                    f"{acting} {slug}#{number} at {head}, and whether it carries the "
                    f"change `{check}` was answered for at {given} could not be established: "
                    f"{why}. ⛔ Refused rather than allowed ({DONE_CITATION})."
                )
        found = f"was answered at {given}: {why}"
    elif answer and answer["verdict"] == WAIVED:
        why = _waiver_refused(slug, number, head, comments, answer, check, transcript)
        if not why:
            return ""
        found = f"is recorded last as `{WAIVED}`, by {answer['answered by']}, and {why}"
    elif answer and offered and answer["verdict"] == DECLINED and answer["at commit"] == head:
        return (
            f"{acting} {slug}#{number} at {head}, and the done check `{check}` is recorded last as "
            f"`{DECLINED}` there: {answer['answer']!r}, by {answer['answered by']} "
            f"({DONE_CITATION}). ⛔ Refused whatever the merge ask's record says. The change goes "
            "back for the fix, and the merge offer is put at the head that carries it."
        )
    elif answer:
        found = (f"is recorded last as `{answer['verdict'] or 'no verdict'}`: "
                 f"{answer['answer']!r}, by {answer['answered by']}")
    else:
        found = "has no complete answer recorded on it"
    return (
        f"{acting} {slug}#{number} at {head}, and the done check `{check}`, which a "
        f"person answers before the merge, {found} ({DONE_CITATION}). ⛔ Refused whatever the "
        f"merge ask's record says, and never put to the person as the merge: only a recorded "
        f"`{APPROVED}` at this head passes it"
        + (f", or the person's own `{WAIVED}` through the merge offer" if offered else "")
        + f". {remedy}"
    )


def try_it_unrun(config: Reading, slug: str, number: str, base: str, head: str,
                 comments: list[str], *, host: HostRun | None = None,
                 acting: str = MERGES, offered: bool = False) -> str:
    """Why a configured target's run does not hold at this head; empty where it does.

    ⛔ Read off the marker `try_it.py` writes as the run comment's first line, so a note
    written by hand is no run. Under `approval_covers: content` a run at an earlier head of
    the same change passes, as an answer given there does. ⛔ And the run comes first: an
    answer to `human_verification` recorded before the run was written is no answer about
    it (§ 53's order), so it is put again once the run is on the change.
    """
    name = try_it.target(config)
    if name is None:
        return ""
    runs = [(at, ran) for at, body in enumerate(comments) for ran in try_it.run_heads([body])]
    heads = [ran for _, ran in runs]
    passing = next((at for at, ran in reversed(runs) if ran == head), None)
    script = Path(try_it.__file__).resolve()
    remedy = (
        f"Stand the target up from the item's tree at {head}, run every step against it, hold "
        "the run record to § 53, post the `comment` it prints onto the change as printed -- its "
        f"first line is the marker this reads -- then put `{TRY_IT_CHECK}`, which the merge offer "
        "carries:\n"
        f"  python3 {script} start --tree <the item's tree> --head {head}\n"
        f"  python3 {script} check --file <the run record> --tree <the item's tree>"
    )
    if passing is None and runs and approval_covers(config, slug) == COVERS_CONTENT:
        unread = ""
        for at, ran in reversed(runs):
            same, why = same_content(slug, base, ran, head, run=host)
            if same:
                passing = at
                break
            if same is None and not unread:
                unread = why
        if passing is None and unread:
            return (
                f"{acting} {slug}#{number} at {head}, and whether it carries the change the "
                f"try-it run at {heads[-1]} ran could not be established: {unread}. ⛔ Refused "
                f"rather than allowed ({TRY_IT_CITATION})."
            )
    if passing is None:
        found = (f"the last try-it run written on it is at {heads[-1]}" if heads
                 else "no try-it run is written on it")
        return (
            f"{acting} {slug}#{number} at {head}, and `try_it.target` is `{name}`, so "
            f"`{TRY_IT_CHECK}` is handed with a run of the change at its head, and {found} "
            f"({TRY_IT_CITATION}). ⛔ Refused whatever is recorded for `{TRY_IT_CHECK}`: an "
            f"answer given without the run is an answer about nothing the person could repeat. "
            f"{remedy}"
        )
    answered = next((at for at in range(len(comments) - 1, -1, -1)
                     if recorded_answer([comments[at]], TRY_IT_CHECK)), None)
    if answered is not None and answered < passing and not offered:
        return (
            f"{acting} {slug}#{number} at {head}, and the answer recorded for `{TRY_IT_CHECK}` "
            f"was written before the try-it run it is handed with ({TRY_IT_CITATION}). ⛔ The "
            "check is put once the run is on the change, so an answer given before it is about "
            "nothing the person could repeat. "
            + _check_remedy(config, slug, number, head, TRY_IT_CHECK)
        )
    return ""


def performance_unclear(config: Reading, slug: str, number: str, base: str, head: str,
                        comments: list[str], *, acting: str = MERGES) -> str:
    found = performance.marked(comments)
    if found == (head, performance.CLEAR):
        return ""
    if found is None:
        why = "no measuring comment is written on it"
    elif found[0] != head:
        why = f"the last measuring comment on it is for {found[0]}"
    else:
        why = ("the measuring comment for it says a target holds the merge, which a fix lifts, "
               "or a change of the target that the merge ask then names")
    script = Path(performance.__file__).resolve()
    return (
        f"{acting} {slug}#{number} at {head}, and `done` states `{performance.CHECK}` "
        f"before `{DONE_MERGED}`, and {why} ({performance.CITATION}). ⛔ Refused whatever the merge "
        "ask's record says. Measure at this head in the item's tree, then post what `comment` "
        "prints onto the change as printed -- its first line is the marker this reads:\n"
        f"  python3 {script} measure --root <the item's tree> --base <the remote>/{base}\n"
        f"  python3 {script} comment --root <the item's tree> --base <the remote>/{base}"
    )


def done_unpassed(config: Reading, slug: str, number: str, base: str, head: str,
                  comments: list[str], *, host: HostRun | None = None,
                  acting: str = MERGES, transcript: str = "",
                  offered: bool = False) -> tuple[list[str], str | None]:
    """Every reason the done checks read off the change hold this head, or why they are unread.

    ⛔ The one reading the merge guard and the merge ask share (issue 801): § 60's figures
    where `done` carries that check before `merged`, then the try-it run, where a target is
    set and `human_verification` is a person check before `merged`, then every
    person-answered check that does not pass -- all of them, never the first.
    `offered` leaves out `human_verification`'s own answer, which the merge offer is about to ask.
    """
    pending, unread = person_checks(config)
    if unread:
        return [], unread
    held: list[str] = []
    if performance.holds_the_merge(as_value(config.get(DONE_KEY))):
        refused = performance_unclear(config, slug, number, base, head, comments, acting=acting)
        if refused:
            held.append(refused)
    if TRY_IT_CHECK in pending:
        refused = try_it_unrun(config, slug, number, base, head, comments, host=host,
                               acting=acting, offered=offered)
        if refused:
            held.append(refused)
    for check in pending:
        if offered and check == TRY_IT_CHECK:
            continue
        refused = check_unpassed(config, slug, number, base, head, comments, check, host=host,
                                 acting=acting, transcript=transcript)
        if refused:
            held.append(refused)
    return held, None


def _body_readers(config: Reading, slug: str) -> list[str]:
    """The workflows whose `host.checks` triggers name a change's `edited`, in its repository.

    ⛔ Read off the facet's entries and never off a name, a mirrored command or none: such a
    workflow reads the change's body when its job runs, so only its newest run at the head
    answers about the body that would merge. Only a change's own events count -- an
    `edited` comment is not the body -- and the repository is matched as the host matches
    it, without regard to case. A configuration stating no such entry names none.
    """
    names: list[str] = []
    wanted = slug.lower()
    for view in [*_views(config), config]:
        try:
            if str(view.get("host.repo") or "").lower() != wanted:
                continue
            entries = as_blocks(as_value(view.get("host.checks")))
        except Exception:  # noqa: BLE001 -- a root that cannot be read names nothing
            continue
        for entry in entries:
            name = str(entry.get("workflow") or "")
            stated = as_patterns(as_value(entry.get("triggers")))
            for pattern in [stated] if isinstance(stated, str) else as_texts(stated):
                parsed = parse_trigger(pattern)
                if (parsed is not None and parsed[0] in CHANGE_EVENTS
                        and BODY_EDITED in (parsed[1] or []) and name and name not in names):
                    names.append(name)
    return names


def _instant(stamp: object) -> float | None:
    """A host timestamp as seconds, or None where it states none."""
    if not isinstance(stamp, str) or not stamp.strip():
        return None
    try:
        from datetime import datetime
        return datetime.fromisoformat(stamp.strip().replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _gate_runs(slug: str, head: str, workflow: str, runner: HostRun,
               bound: int) -> tuple[list[Block], str | None]:
    """Every run of `workflow` at `head`, or why the listing is no answer."""
    what = f"the runs of `{workflow}` at {head}"
    try:
        code, out = runner(
            ["run", "list", "--repo", slug, "--commit", head, "--workflow", workflow,
             "--limit", str(GATE_PAGE), "--json",
             "databaseId,status,conclusion,createdAt,startedAt,event,url"],
            bound,
        )
    except subprocess.TimeoutExpired:
        return [], _timed_out(what, bound)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return [], f"{type(error).__name__} while reading {what}"
    if code != 0:
        return [], _throttled(out, what) or f"the host did not answer for {what}"
    try:
        loaded: object = json.loads(out or "[]")
        parsed = as_value(loaded)
    except (json.JSONDecodeError, TypeError, ValueError):
        return [], f"the host's answer about {what} did not parse"
    runs = [as_block(item) for item in parsed if isinstance(item, dict)] \
        if isinstance(parsed, list) else []
    if len(runs) >= GATE_PAGE:
        return [], (f"{what} filled the listing's whole page of {GATE_PAGE}, so the newest "
                    "of them is not established")
    return runs, None


def _body_edited_at(slug: str, number: str, runner: HostRun,
                    bound: int) -> tuple[float | None, str | None]:
    """When the change's body was last edited, None where never, or why it is unread."""
    owner, _, name = slug.partition("/")
    what = "when this change's body was last edited"
    query = ("query($o:String!,$r:String!,$n:Int!){repository(owner:$o,name:$r)"
             "{pullRequest(number:$n){lastEditedAt}}}")
    try:
        code, out = runner(["api", "graphql", "-f", f"query={query}", "-f", f"o={owner}",
                            "-f", f"r={name}", "-F", f"n={number}"], bound)
    except subprocess.TimeoutExpired:
        return None, _timed_out(what, bound)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return None, f"{type(error).__name__} while reading {what}"
    if code != 0:
        return None, _throttled(out, what) or f"the host did not answer for {what}"
    try:
        answered: object = json.loads(out)
        data = as_block(as_value(answered))
        change = as_block(as_block(as_block(data.get("data")).get("repository"))
                          .get("pullRequest"))
    except (json.JSONDecodeError, TypeError, ValueError):
        return None, f"the host's answer about {what} did not parse"
    if "lastEditedAt" not in change:
        return None, f"the host's answer about {what} carried no `lastEditedAt`"
    stamp = change.get("lastEditedAt")
    if stamp is None:
        return None, None
    found = _instant(stamp)
    if found is None:
        return None, f"the host's answer about {what} carried no readable time"
    return found, None


def _named(run: Block) -> str:
    """One run as a refusal names it: its id, its state and its page."""
    state = str(run.get("conclusion") or "") if run.get("status") == "completed" \
        else str(run.get("status") or "no status")
    page = str(run.get("url") or "")
    return f"run {run.get('databaseId')} ({state or 'no conclusion'}" + \
        (f", {page})" if page else ")")


def gate_unread(config: Reading, slug: str, number: str, head: str, *,
                host: HostRun | None = None,
                acting: str = MERGES) -> tuple[list[str], str | None]:
    """Every reason the newest run of a body-reading gate holds this head, or why unread.

    ⛔ Per workflow whose triggers name `edited`, the newest run at the head is read, never
    any green one (issue 839): none, or any not concluded, holds and names `settle` with its
    wait; a newest one concluded other than `success` holds; a newest `success` whose start
    is before the change's last body edit holds and names the run to re-run, a host write
    put to the person first. A read that does not answer is the unread reason.
    """
    names = _body_readers(config, slug)
    if not names:
        return [], None
    runner = host if host is not None else _run_host
    began = time.monotonic()

    def bound() -> int:
        return max(0, min(HOST_TIMEOUT, int(GATE_BUDGET - (time.monotonic() - began))))

    portal = HERE / "port.py"
    settle = (f"  python3 {portal} --port host.runs.kind --invoke settle \\\n"
              f"    --argument {head} --argument {number} --argument wait --argument edited")
    held: list[str] = []
    edited: tuple[float | None, str | None] | None = None
    for name in names:
        left = bound()
        if left <= 0:
            return [], _timed_out(f"the runs of `{name}` at {head}", GATE_BUDGET)
        runs, unread = _gate_runs(slug, head, name, runner, left)
        if unread:
            return [], unread
        opening = f"{acting} {slug}#{number} at {head}, and `{name}` reads the change's body"
        # ⛔ Only a run the change started reads it: a push at the same head does not.
        runs = [run for run in runs if str(run.get("event") or "").startswith("pull_request")]
        if not runs:
            held.append(
                f"{opening}, and no run of it is at this head ({GATE_CITATION}). ⛔ Refused "
                f"rather than allowed: no run has read the body that would merge. Wait for "
                f"its run with:\n{settle}"
            )
            continue
        pending = [run for run in runs if run.get("status") != "completed"]
        greens = [run for run in runs if run.get("status") == "completed"
                  and run.get("conclusion") == "success"]
        if pending:
            ignored = (f" The green {', '.join(_named(run) for run in greens)} is not counted: "
                       "the newest run answers, never any green one." if greens else "")
            held.append(
                f"{opening}, and {', '.join(_named(run) for run in pending)} of it has not "
                f"concluded ({GATE_CITATION}).{ignored} ⛔ Refused until it concludes green. "
                f"Wait for it with:\n{settle}"
            )
            continue
        timed: list[tuple[float, float, int, Block]] = []
        for run in runs:
            started = _instant(run.get("startedAt"))
            if started is None:
                return [], (f"{_named(run)} of `{name}` at {head} states no start, so which "
                            "run is the newest is not established")
            created = _instant(run.get("createdAt")) or 0.0
            try:
                ident = int(str(run.get("databaseId")))
            except ValueError:
                ident = 0
            timed.append((started, created, ident, run))
        newest = timed[0]
        for each in timed[1:]:
            if (each[0], each[1], each[2]) > (newest[0], newest[1], newest[2]):
                newest = each
        run = newest[3]
        if run.get("conclusion") == "cancelled":
            held.append(
                f"{opening}, and its newest run at this head, {_named(run)}, was cancelled "
                f"({GATE_CITATION}). ⛔ Refused: a cancelled run gave no answer, and by itself it is "
                "not a failed one. The next push makes a new run. Where no push is due, "
                f"re-running it is a host write, put to the person first:\n"
                f"  python3 {portal} --port host.runs.kind --invoke rerun \\\n"
                f"    --argument {run.get('databaseId')} --argument '<the go, as given>'\n"
                f"{settle}"
            )
            continue
        if run.get("conclusion") != "success":
            ignored = (f" The green {', '.join(_named(each) for each in greens)} is not "
                       "counted: the newest run answers, never an earlier one." if greens else "")
            held.append(
                f"{opening}, and its newest run at this head, {_named(run)}, did not conclude "
                f"green ({GATE_CITATION}).{ignored} ⛔ Refused: what that run found is the "
                "review's to fix, and a push makes the next run."
            )
            continue
        if edited is None:
            left = bound()
            if left <= 0:
                return [], _timed_out("when this change's body was last edited", GATE_BUDGET)
            edited = _body_edited_at(slug, number, runner, left)
        last, unread = edited
        if unread:
            return [], unread
        if last is not None and newest[0] < last:
            held.append(
                f"{opening}, and its newest run at this head, {_named(run)}, started before "
                f"the body was last edited, so it read an earlier body ({GATE_CITATION}). "
                f"⛔ Refused: no run has read the body that would merge. Re-running it is a "
                f"host write, put to the person first, then the runs read again:\n"
                f"  python3 {portal} --port host.runs.kind --invoke rerun \\\n"
                f"    --argument {run.get('databaseId')} --argument '<the go, as given>'\n"
                f"{settle}"
            )
    return held, None


ASKS = "This merge ask would merge"


def offer_owed(config: Reading, slug: str, number: str, base: str, head: str,
               comments: list[str], *, host: HostRun | None = None) -> bool:
    pending, unread = person_checks(config)
    if unread or TRY_IT_CHECK not in pending or person_merges(config):
        return False
    answer = recorded_answer(comments, TRY_IT_CHECK)
    if answer and answer["verdict"] == DECLINED and answer["at commit"] == head:
        return False
    if (answer and answer["verdict"] == APPROVED and answer["at commit"] != head
            and COMMIT.match(answer["at commit"])
            and approval_covers(config, slug) == COVERS_CONTENT
            and same_content(slug, base, answer["at commit"], head, run=host)[0] is None):
        return False
    if check_unpassed(config, slug, number, base, head, comments, TRY_IT_CHECK, host=host):
        return True
    alone, carried = (try_it_unrun(config, slug, number, base, head, comments, host=host,
                                   offered=offered) for offered in (False, True))
    return bool(alone) and not carried


def done_held(config: Reading, change: str, head: str, *,
              host: HostRun | None = None) -> tuple[list[str], str | None, bool]:
    """Every reason the merge ask on `change` at `head` is withdrawn, or why none could be read,
    and whether the ask is then put as the merge offer.

    ⛔ The host is read, so an unread host answers the reason and never an empty list: the
    ask's carrier (`qa.py ask --change`) exits 2 on it, never 0.
    """
    matched = CHANGE_ADDRESS.match(change)
    if not matched:
        return [], f"`{change}` is not a change's address, `<owner>/<repo>#<number>`", False
    slug, number = matched.group("slug"), matched.group("number")
    comments, unread = host_comments(slug, number, run=host)
    if unread:
        return [], unread, False
    actual, base, unread = change_head(slug, number, run=host)
    if unread:
        return [], unread, False
    held: list[str] = []
    if actual != head:
        held.append(
            f"{ASKS} {slug}#{number} at {actual}, its head on the host, and the ask was "
            f"prepared at {head}: push, or prepare the ask again at the head that would merge "
            f"({DONE_CITATION})."
        )
    offered = offer_owed(config, slug, number, base, actual, comments, host=host)
    found, unread = done_unpassed(config, slug, number, base, actual, comments, host=host,
                                  acting=ASKS, offered=offered)
    if unread:
        return [], unread, False
    gated, unread = gate_unread(config, slug, number, actual, host=host, acting=ASKS)
    if unread:
        return [], unread, False
    split, unread = split_unheld(config, slug, base, actual)
    if unread:
        return [], unread, False
    return [*held, *found, *gated, *split], None, offered


def split_unheld(config: Reading, slug: str, base: str, head: str) -> tuple[list[str], str | None]:
    """Why § 38 holds a change over the text of a rules file it splits, or why that is unread.

    ⛔ Read at the root whose repository the change is in, and nothing where no root is: a
    project states nothing about another's rules files. A change touching no rules file is
    answered from the clone, with no host and no network call.
    """
    for view in _views(config):
        try:
            if str(view.get("host.repo") or "").lower() != slug.lower():
                continue
            return rules_files.landing_reason(view.code_root, base, head, view), None
        except (documents.Unreadable, ConfigError) as error:
            return [], str(error)
    return [], None
