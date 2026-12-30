from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import throttle  # noqa: E402
from _leases import HOST_TIMEOUT  # noqa: E402
from _values import Block, Value, as_block, as_blocks, as_value  # noqa: E402

if TYPE_CHECKING:
    from _leases import HostRun, HostRunIn

# ⛔ The whole commit and never a prefix: a comparison with an abbreviation is a
# comparison something has to resolve, and the guard resolves nothing.
COMMIT = re.compile(r"^[0-9a-f]{40}(?:[0-9a-f]{24})?$")

# What every refusal of a host read names as its remedy. ⛔ A re-run, and never a
# wait inside the hook: a hook ended at its time limit lets its call through
# unheld (ruling 56 in `docs/divergences-and-rulings.md`), so the wait is named
# and the person or role re-runs the call once it has passed.
RERUN = "Re-run this command"

# What the already-run guard's reports name instead: that guard proceeds on what
# it could not read, so nothing is re-run -- it reads the host again on the next
# call.
READ_AGAIN = "The next call reads the host again"

# ⚠️ Tighter than the merge guard's, because this arm may make three reads where
# that one makes two and runs on every call rather than on a merge: the whole of
# what it may cost has to stay inside the carrier's own timeout, and a guard that
# makes a session slow is a guard somebody removes.
ALREADY_RUN_TIMEOUT = 5


def _key(value: Value, key: str) -> Value:
    """`value[key]` for a parsed mapping, raising as subscripting anything else would."""
    if isinstance(value, dict):
        return value[key]
    raise TypeError(f"'{type(value).__name__}' object is not subscriptable by {key!r}")


def host_comments(slug: str, number: str,
                  run: HostRun | None = None) -> tuple[list[str], str | None]:
    """Every comment on a change, or why they could not be read.

    ⛔ Full pages of a hundred, the host's largest: its default is thirty, and every merge
    attempt reads the whole list again, so a change of 150 comments was five requests an attempt
    where it is two (issue 695).
    """
    runner = run if run is not None else _run_host
    what = "this change's comments"
    try:
        code, out = runner(
            ["api", "--paginate", f"repos/{slug}/issues/{number}/comments?per_page=100"],
            HOST_TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        return [], _timed_out(what, HOST_TIMEOUT)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return [], f"{type(error).__name__} while reading the change's own comments"
    if code != 0:
        return [], _throttled(out, what) or f"the host did not answer for {what}"
    bodies: list[str] = []
    # ⚠️ A paginated read prints one array per page, so the text is read as a
    # stream of values rather than as one document.
    decoder = json.JSONDecoder()
    index, text = 0, out.strip()
    while index < len(text):
        try:
            decoded: tuple[object, int] = decoder.raw_decode(text, index)
        except json.JSONDecodeError:
            return [], "the host's answer about this change's comments did not parse"
        parsed, index = decoded
        value = as_value(parsed)
        while index < len(text) and text[index] in " \t\r\n":
            index += 1
        for item in value if isinstance(value, list) else []:
            if isinstance(item, dict):
                body = item.get("body")
                if isinstance(body, str):
                    bodies.append(body)
    return bodies, None


def change_head(slug: str, number: str,
                run: HostRun | None = None) -> tuple[str, str, str | None]:
    """(the change's head commit, the ref it lands on, or why they are unknown)."""
    runner = run if run is not None else _run_host
    what = "this change's head commit"
    try:
        code, out = runner(["api", f"repos/{slug}/pulls/{number}"], HOST_TIMEOUT)
    except subprocess.TimeoutExpired:
        return "", "", _timed_out(what, HOST_TIMEOUT)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return "", "", f"{type(error).__name__} while reading {what}"
    refused = _throttled(out, what) if code != 0 else None
    if refused:
        return "", "", refused
    try:
        parsed: object = None
        if code == 0:
            parsed = json.loads(out)
        loaded = as_value(parsed)
        if loaded is None:
            return "", "", "the host did not say what this change's head commit is"
        head = str(_key(_key(loaded, "head"), "sha"))
        base = str(_key(_key(loaded, "base"), "ref"))
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return "", "", f"{type(error).__name__} while reading this change's head commit"
    if not COMMIT.match(head) or not base:
        return "", "", "the host's answer named no head commit"
    return head, base, None


def _run_host(args: list[str], timeout: int) -> tuple[int, str]:
    """The host's client: its body where it answered, everything it printed where not.

    ⛔ An `api` call asks for the response's headers, which is where the host
    states how long a refusal for a rate limit lasts, and they are taken out of a
    body that answered. ⛔ A failed call hands back standard output and standard
    error both, since standard error is where the client prints the host's own
    line -- a refusal kept only on standard output cannot say what the host said.
    `subprocess.TimeoutExpired` is let out, for each reader to name the bound.
    """
    included = args[:1] == ["api"]
    sent = ["api", "--include", *args[1:]] if included else args
    # ⛔ Decoded here and not by `text=True`, which rewrites a carriage return: two
    # diffs that differ in their line endings alone would come back the same.
    proc = subprocess.run(["gh", *sent], capture_output=True, timeout=timeout)
    printed = proc.stdout.decode("utf-8", errors="replace")
    if proc.returncode != 0:
        return proc.returncode, throttle.refused_text(
            printed, proc.stderr.decode("utf-8", errors="replace"))
    return proc.returncode, throttle.body_of(printed) if included else printed


def _timed_out(what: str, bound: int, again: str = RERUN) -> str:
    """Why a read stopped at its bound is no answer, naming the bound and the re-run."""
    return (
        f"the host did not answer for {what} within {bound} s, the bound each of this guard's "
        f"host reads is held to, so the read was stopped there and nothing about it is "
        f"established. {again} once the host answers"
    )


def _throttled(printed: str, what: str, again: str = RERUN) -> str | None:
    """Why a failed read is a refusal for a rate limit, naming its wait; None where it is not.

    ⛔ Read off what the client printed, the answer's own headers where it printed
    them, and never waited out here: a hook does not sleep (ruling 56), so the
    wait is named in the refusal and the call is made again once it has passed.
    """
    found = throttle.reading(printed)
    return throttle.refusal(what, found, again) if found is not None else None


RUNS_PAGE = 100
RUNS_DEEP = 500


def runs_for_commit(slug: str, head: str, root: str, run: HostRunIn | None = None,
                    bound: int = ALREADY_RUN_TIMEOUT) -> tuple[list[Block], str | None]:
    """Every run the host made for this commit, or why they could not be read.

    ⛔ **The client's exit status is not read as the answer anywhere here.** The
    measured client exits non-zero while runs are pending and also when one has
    failed, so a guard reading it is a no-op while the host runs and a blocker
    once it has finished. What is read is the runs themselves; a non-zero exit is
    the host not answering, which proceeds.

    ⚠️ **The page is bounded**: a listing of `RUNS_PAGE` runs may be cut, so a
    workflow missing from a full one is not established rather than not run.
    """
    return _listed_runs(["--commit", head], "databaseId,workflowName,status,conclusion",
                        "which runs exist for this commit", "this commit's runs", slug, root, run, bound)


def runs_on_branch(slug: str, branch: str, root: str, run: HostRunIn | None = None,
                   bound: int = ALREADY_RUN_TIMEOUT,
                   limit: int = RUNS_PAGE) -> tuple[list[Block], str | None]:
    return _listed_runs(["--branch", branch, "--event", "push"],
                        "databaseId,workflowName,status,conclusion,headSha,attempt",
                        f"which runs a push to `{branch}` made", f"the runs on `{branch}`", slug,
                        root, run, bound, limit)


def _listed_runs(narrowed: list[str], fields: str, what: str, about: str, slug: str, root: str,
                 run: HostRunIn | None, bound: int,
                 limit: int = RUNS_PAGE) -> tuple[list[Block], str | None]:
    runner = run if run is not None else _run_host_in
    try:
        code, out = runner(
            ["run", "list", "--repo", slug, *narrowed, "--limit", str(limit), "--json", fields],
            root, bound,
        )
    except subprocess.TimeoutExpired:
        return [], _timed_out(what, bound, READ_AGAIN)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return [], f"{type(error).__name__} while asking the host {what}"
    if code != 0:
        return [], _throttled(out, what, READ_AGAIN) or f"the host did not say {what}"
    try:
        parsed: object = json.loads(out or "[]")
    except json.JSONDecodeError:
        return [], f"the host's answer about {about} did not parse"
    return as_blocks(as_value(parsed)), None


def jobs_of_run(slug: str, ident: str, root: str, run: HostRunIn | None = None,
                bound: int = ALREADY_RUN_TIMEOUT) -> tuple[list[Block], str | None]:
    view, unread = _run_view(slug, ident, ["--json", "jobs"], root, run, bound)
    return as_blocks(view.get("jobs")), unread


def attempt_of_run(slug: str, ident: str, attempt: int, root: str, run: HostRunIn | None = None,
                   bound: int = ALREADY_RUN_TIMEOUT) -> tuple[Block, str | None]:
    return _run_view(slug, ident, ["--attempt", str(attempt), "--json", "conclusion,jobs"], root,
                     run, bound)


def _run_view(slug: str, ident: str, asked: list[str], root: str, run: HostRunIn | None,
              bound: int) -> tuple[Block, str | None]:
    runner = run if run is not None else _run_host_in
    what = "which jobs this commit's run executed"
    try:
        code, out = runner(["run", "view", ident, "--repo", slug, *asked], root, bound)
    except subprocess.TimeoutExpired:
        return {}, _timed_out(what, bound, READ_AGAIN)
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return {}, f"{type(error).__name__} while reading the jobs of the run for this commit"
    if code != 0:
        return {}, _throttled(out, what, READ_AGAIN) or f"the host did not say {what}"
    try:
        parsed: object = json.loads(out or "{}")
    except json.JSONDecodeError:
        return {}, "the host's answer about this run's jobs did not parse"
    return as_block(as_value(parsed)), None


def steps_of(jobs: list[Block]) -> list[list[Block]]:
    return [[{"name": str(step.get("name") or ""),
              "status": str(step.get("status") or "").lower(),
              "conclusion": str(step.get("conclusion") or "").lower()}
             for step in as_blocks(job.get("steps"))] for job in jobs]


ENDED = {"success": True, "failure": False, "timed_out": False}
STOPPED_STEP = "stopped"
OVER_ITS_LIMIT = "exceeded the maximum execution time"


def mark_stopped(steps: list[Block], started: list[bool], notes: list[str]) -> list[Block]:
    by_a_cancel = bool(notes) and not any(OVER_ITS_LIMIT in note for note in notes)
    return [{**step, STOPPED_STEP: by_a_cancel} if step["conclusion"] == "cancelled" and began
            else step for step, began in zip(steps, started)]


def none_failed(steps: list[Block]) -> bool:
    return not any(ENDED.get(str(step["conclusion"])) is False or step.get(STOPPED_STEP) is False
                   for step in steps)


def was_stopped(jobs: list[list[Block]] | None) -> bool:
    steps = [step for each in jobs or [] for step in each]
    return any(step.get(STOPPED_STEP) for step in steps) and none_failed(steps)


def _steps_named(name: str, jobs: list[list[Block]]) -> list[tuple[list[Block], int]]:
    return [(steps, position) for steps in jobs for position, step in enumerate(steps)
            if step["name"] == name]


def step_reading(name: str, names: list[str], jobs: list[list[Block]] | None) -> Block:
    import host_checks  # noqa: PLC0415 -- the guard loads this module on every call

    held = _steps_named(name, jobs or [])
    if not held and (not jobs or not all(jobs)) and not was_stopped(jobs):
        return host_checks.check_reading(
            None, None, False, "the host states no step list for this run, so its result is not "
            "established (§ 2)")
    if len(held) != 1:
        return host_checks.check_reading(len(held), None, False)
    steps, position = held[0]
    concluded = steps[position]["conclusion"]
    if concluded in ENDED:
        return host_checks.check_reading(1, True, ENDED[str(concluded)])
    by_a_cancel = steps[position].get(STOPPED_STEP)
    if by_a_cancel is not None:
        return host_checks.check_reading(1, True, False, stopped=bool(by_a_cancel))
    if concluded == "cancelled":
        return host_checks.check_reading(1, False, False, "its step was cancelled")
    if concluded == "skipped":
        broke = [step for step in steps[:position] if step["name"] not in names
                 and step["conclusion"] not in ("success", "skipped")]
        return host_checks.check_reading(
            1, False, False,
            f"the setup step `{broke[0]['name']}` ended as {broke[0]['conclusion'] or 'unknown'} "
            "before it" if broke else "its step was skipped")
    return host_checks.check_reading(1, None, False)


def step_awaited(name: str, jobs: list[list[Block]]) -> bool:
    held = _steps_named(name, jobs)
    return not held or (len(held) == 1 and not held[0][0][held[0][1]]["conclusion"])


def _run_host_in(args: list[str], root: str, timeout: int) -> tuple[int, str]:
    """The host client, run from the tree whose change is being asked about.

    ⚠️ Rooted deliberately: the client resolves which change is open from the
    branch it is standing on, and a call made wherever the hook happened to start
    would answer about another tree or about none.
    """
    proc = subprocess.run(
        ["gh", *args], cwd=str(root), capture_output=True, text=True, timeout=timeout,
    )
    # ⛔ Standard error too where the call failed: it holds the host's own line,
    # a refusal for a rate limit's and *no change open*'s alike.
    if proc.returncode != 0:
        return proc.returncode, throttle.refused_text(proc.stdout, proc.stderr)
    return proc.returncode, proc.stdout
