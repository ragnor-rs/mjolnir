from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Sequence

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import holder  # noqa: E402
import throttle  # noqa: E402
from _host_reads import COMMIT, _run_host  # noqa: E402
from _leases import HOST_TIMEOUT  # noqa: E402

if TYPE_CHECKING:
    from _leases import HostRun

RECORD_CITATION = "schema § 7 → What a hook refuses, and the record it reads"
# --- the record a guard reads ----------------------------------------------
#
# The form is the surface's: one comment on the change, keyed by the repository
# and the change's own number, stating the question, its verdict, the answer as it
# came back, who answered and when. It is a visible table rather than a hidden marker, for
# two reasons: the boundary carrier reports an HTML comment as a span that
# renders as nothing, so a record written as one would be surfaced as a finding
# every time a role ingested the change; and a record a person cannot read on the
# change is a record only a machine can audit.

RECORD_MARKER = "**mjolnir · recorded answer**"
RECORD_COLUMNS = ["question", "verdict", "answer", "answered by", "answered at", "at commit"]

# ⚠️ A record written without a verdict or a commit is still read, so that the
# questions no guard holds keep their answers and the merge guard can say what the
# answer lacks rather than that there is no answer.
OPTIONAL_COLUMNS = ("verdict", "at commit")

# The question a merge is held on, and where the whole vocabulary comes from.
# ⛔ The name is read out of the surface's own alternation rather than carried
# here: a role recording `merge-now` would satisfy nothing, and a guard matching
# a spelling this file invented would be the second statement of a vocabulary the
# surface already publishes.
#
# ⚠️ The spelling below is the one the guard matches, and `_enforce_suite.py` asserts
# the surface still states it. That is the bargain every citation of the surface
# makes: one name, held by a run rather than by whoever edits either file.
#
# ⛔ This is the ask the route puts to a person immediately before the merge, and
# that is the point rather than an accident of which key was free. A guard keyed
# on any other question refuses a merge the person has already authorized --
# measured, and the reason the key moved here from `read_by_a_person`, which the
# surface has since retired from the alternation entirely.
#
# ⚠️ What this guard therefore establishes is that an approval is recorded, never
# that a person gave it: the verdict and the `answered by` cell are written by the
# same pass that writes the answer. § 7 states that bound rather than implying the
# stronger one, and what holds that cell honest is the authorship rule.
MERGE_QUESTION = "merge_now"

# The question whose record says the plan was run, which a plan not whole refuses (§ 41).
PLAN_QUESTION = "plan_run_by"
QUESTION_VOCABULARY = "recorded_answer.question"

# The one verdict that allows a merge, held to the surface's list the same way.
APPROVED = "approved"
WAIVED = "waived"
DECLINED = "declined"
VERDICT_VOCABULARY = "recorded_answer.verdict"
DONE_VOCABULARY = "done.check"
DONE_CITATION = "schema § 7 → A done check a person answers holds the merge before the ask does"

# The person-answered check a configured try-it target's run is handed with (§ 53).
TRY_IT_CHECK = "human_verification"

# § 49's merge policy: the name a record it writes carries in `answered by`, the
# setting under which a guard holds such a record, and the digest of the bundle
# it admitted on. ⛔ A record naming the policy is written by its carrier alone:
# the `record` arm refuses the name, so an answer typed in a session cannot pass
# for the policy's.
POLICY_CITATION = "schema § 49 → A merge a project's policy admits, and the record it writes"
AUTO = "auto_when_proven"
PERSON_ON_HOST = "person_on_host"
POLICY_BY = f"policy merge.mode {AUTO}"
AHEAD_CITATION = "schema § The loop → An approval the person gives in advance"
AHEAD_BY = "the person running the session, in advance"

# A change named the way the record is keyed. ⛔ The repository is part of the
# address and not context: a bare number names a different change in every
# repository the route carries.
CHANGE_ADDRESS = re.compile(r"^(?P<slug>[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)#(?P<number>\d+)$")

# A cell's own pipe, escaped on the way in so an answer carrying one does not
# become two columns. Read back by the inverse, so the answer a guard reports is
# the answer somebody gave.
PIPE = "|"
PIPE_ESCAPED = "\\|"

# `write_record`'s status for a write whose outcome is unknown: the client was
# stopped at its bound, so the comment may or may not have reached the host. ⛔
# Apart from a refusal, which is a write that did not land; the carrier exits 1
# on either.
WRITE_UNKNOWN = 3


def _cell(text: str) -> str:
    # ⛔ One line: a newline inside a cell cuts the row in two, and a refusal that
    # does not parse would leave the approval before it standing.
    return " ".join(text.split()).replace(PIPE, PIPE_ESCAPED)


def record_body(question: str, given: str, by: str, at: str, head: str = "",
                verdict: str = "") -> str:
    """The comment a recorded answer is, in the form the surface states."""
    return record_rows([(question, verdict)], given, by, at, head)


def record_rows(answered: Sequence[tuple[str, str]], given: str, by: str, at: str,
                head: str = "", note: str = "") -> str:
    rows = [[question, verdict, _cell(given), _cell(by), _cell(at), head]
            for question, verdict in answered]
    return "\n".join([
        RECORD_MARKER,
        "",
        *([_cell(note), ""] if note else []),
        "| " + " | ".join(RECORD_COLUMNS) + " |",
        "|" + "---|" * len(RECORD_COLUMNS),
        *("| " + " | ".join(cells) + " |" for cells in rows),
        "",
        f"Read by a guard rather than by a reader ({RECORD_CITATION}).",
    ])


def answers_in(text: str) -> list[dict[str, str]]:
    """Every recorded answer in one comment body.

    ⛔ The marker is required. A table of a few columns is an ordinary shape in a
    change's conversation, and reading one as a record would let a guard be
    satisfied by somebody's notes.
    """
    if RECORD_MARKER not in text:
        return []
    found: list[dict[str, str]] = []
    columns: list[str] = []
    for line in text.splitlines():
        if not line.strip().startswith(PIPE):
            continue
        split: list[str] = re.split(r"(?<!\\)\|", line.strip().strip(PIPE))
        cells = [cell.strip().replace(PIPE_ESCAPED, PIPE) for cell in split]
        named = [name for name in RECORD_COLUMNS
                 if name in cells or name not in OPTIONAL_COLUMNS]
        if cells == named:
            columns = cells
            continue
        if set("".join(cells)) <= set("-: "):
            continue
        if len(cells) != len(columns):
            # ⛔ Kept with nothing in it rather than skipped: a row that cannot be
            # read may be a refusal, and skipping it leaves the one before standing.
            cells = [cells[0], *[""] * (len(RECORD_COLUMNS) - 1)]
            found.append(dict(zip(RECORD_COLUMNS, cells)))
            continue
        found.append({**dict.fromkeys(OPTIONAL_COLUMNS, ""), **dict(zip(columns, cells))})
    return found


def recorded_answer(comments: list[str], question: str) -> dict[str, str] | None:
    """The last answer recorded for this question, or None.

    ⛔ The last and not the first: an answer recorded twice is a question asked
    again, and the standing answer is the one given most recently -- the same
    reading `§ An artifact states what is true now` gives every artifact. ⛔ And
    chosen before it is judged whole: an incomplete record dropped first would
    leave an earlier approval standing under a later answer.
    """
    recorded = [
        answer
        for text in comments
        for answer in answers_in(text)
        if answer["question"] == question
    ]
    if not recorded or not recorded[-1]["answer"] or not recorded[-1]["answered by"]:
        return None
    return recorded[-1]


def questions(surface_text: str | None = None,
              vocabulary: str = QUESTION_VOCABULARY) -> list[str]:
    """The questions an answer may be recorded for, read out of the surface.

    ⛔ Through the surface's own reader and never parsed here, which is what makes
    the alternation one statement rather than two. An empty list where the
    alternation cannot be read at all, which the caller reports rather than
    treating as *every question is fine*.

    ⚠️ **Which copy of the surface** is § 1's question and not this arm's, so it
    is asked through the reader rather than answered here: the working directory
    is the skills root this arm is invoked from, and a tree that ships the surface
    is read against its own copy. Without that, a question a branch adds to the
    vocabulary is refused by the installed branch's list while the configuration
    beside it loads -- the same skew one facet over.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import config as reader  # noqa: PLC0415 -- the path is set one line up
        text = (
            surface_text
            if surface_text is not None
            else reader.read_surface(reader.surface_for())
        )
        return list(reader.surface_facts(text)["enums"].get(vocabulary) or [])
    except Exception:  # noqa: BLE001 -- any failure is a named absence to the caller
        return []


def verdicts(surface_text: str | None = None) -> list[str]:
    """The verdicts the merge ask is answered with, read as the questions are."""
    return questions(surface_text, VERDICT_VOCABULARY)


def _plan_held(runner: HostRun, slug: str, number: str) -> tuple[str, int] | None:
    """Why the plan is not recorded as run, read off the change's body, or `None` where it is.

    ⛔ A plan line that left the plan for a heading no role collects is held as unrun, and so is an
    unticked one (§ 41 → A criterion only a deploy target can answer): the record that the plan
    was run is refused rather than written over either.
    """
    import held  # noqa: E402 -- the plan's one reader

    try:
        code, printed = runner(
            ["pr", "view", number, "--repo", slug, "--json", "body", "--jq", ".body"],
            HOST_TIMEOUT,
        )
    except (subprocess.TimeoutExpired, OSError) as error:
        code, printed = 1, f"{type(error).__name__}: {error}"
    if code != 0:
        return (
            f"⛔ Not established: the body of {slug}#{number} could not be read ({printed.strip()}), "
            f"so whether its plan is whole is unknown. Nothing was recorded for "
            f"`{PLAN_QUESTION}`.",
            1,
        )
    refusal = held.plan_refusal(held.plan(printed, held.configured_headings(".")))
    if refusal is None:
        return None
    return (f"Refused: the plan on {slug}#{number} is not run — {refusal} Nothing was recorded "
            f"for `{PLAN_QUESTION}`.", 2)


def write_record(address: str, question: str, given: str, by: str, at: str,
                 head: str = "", run: HostRun | None = None, *,
                 verdict: str = "", policy: bool = False, ahead: bool = False) -> tuple[str, int]:
    """Write a recorded answer onto a change, and say where it went.

    ⛔ A question outside the surface's own vocabulary is refused rather than
    written. A record under a name nothing reads is a record a guard sees as
    absent, so writing one would report an answer recorded and leave the act
    refused — which is the failure the keying rule above is about, one field over.
    """
    if by.strip() == POLICY_BY and not policy:
        return (
            f"Refused: `{POLICY_BY}` is the name the merge policy's own record carries, and "
            f"only its carrier writes it ({POLICY_CITATION}). ⛔ Nothing was written: an "
            "answer recorded here names whoever gave it.",
            2,
        )
    if by.strip() == AHEAD_BY and not ahead:
        return (
            f"Refused: `{AHEAD_BY}` is the name the record of an approval given in advance "
            f"carries, and only `merge_ahead.py admit` writes it, off the words the person typed "
            f"({AHEAD_CITATION}). ⛔ Nothing was written.",
            2,
        )
    known = questions()
    if not known:
        return (
            "⛔ Not established: the surface's own list of questions could not be read, so "
            f"whether `{question}` is one of them is unknown. Nothing was recorded — a record "
            "under a name nothing reads is a record a guard sees as absent.",
            1,
        )
    if question not in known:
        return (
            f"Refused: `{question}` is not one of the questions an answer is recorded for "
            f"({' | '.join(known)}). ⛔ Nothing was written: a record under a name nothing "
            f"reads leaves the act refused however it was answered ({RECORD_CITATION}).",
            2,
        )
    if verdict == WAIVED:
        return (
            f"Refused: `{WAIVED}` is written by the merge offer's own recorder alone, off the "
            f"option the person picked, and never by this command ({DONE_CITATION}). ⛔ Nothing was "
            "written: put the offer `merge_offer.py compose` prints, then run `merge_offer.py "
            "record`.",
            2,
        )
    allowed = [one for one in verdicts() if one != WAIVED]
    # ⛔ A done check's answer is held to a commit by the guard, so it carries a
    # verdict and a head as the merge ask's does (issue 712).
    judged = question == MERGE_QUESTION or question in questions(vocabulary=DONE_VOCABULARY)
    if judged and not allowed:
        return (
            "⛔ Not established: the surface's own list of verdicts could not be read, so "
            "nothing was recorded.",
            1,
        )
    if judged and verdict not in allowed:
        return (
            f"Refused: an answer to `{question}` is recorded with a verdict, and "
            f"{verdict!r} is not one ({' | '.join(allowed)}). Nothing was written: add "
            f"`--verdict` with the one the answer gives, and leave the words as given "
            f"({RECORD_CITATION}).",
            2,
        )
    if not judged and verdict:
        return (
            f"Refused: `{question}` carries no verdict, only `{MERGE_QUESTION}` and a done "
            f"check a person answers do ({RECORD_CITATION}). Nothing was written.",
            2,
        )
    if not given.strip() or not by.strip():
        return (
            "Refused: a record states the answer as it came back and who gave it, and one of "
            f"the two is empty ({RECORD_CITATION}). Nothing was written.",
            2,
        )
    found = CHANGE_ADDRESS.match(address.strip())
    if not found:
        return (
            f"Refused: {address!r} is not a change the way a record is keyed. The form is "
            f"`<owner>/<repository>#<number>` ({RECORD_CITATION}): a bare number names a "
            "different change in every repository the route carries.",
            2,
        )
    if (head or judged) and not COMMIT.match(head):
        # ⛔ Stated by the pass that asked and never read from the host here: a
        # push between the ask and this call would be recorded as approved.
        return (
            f"Refused: {head!r} is not the commit the answer was given for. ⛔ Nothing was "
            f"written: `{question}` covers one commit, so its record names the whole "
            f"head commit the person was asked about, on `--head` ({RECORD_CITATION}).",
            2,
        )
    slug, number = found.group("slug"), found.group("number")
    body = record_body(question, given, by, at, head, verdict)
    runner = run if run is not None else _run_host
    if question == PLAN_QUESTION:
        held_back = _plan_held(runner, slug, number)
        if held_back is not None:
            return held_back
    return _post_record(
        slug, number, body,
        f"`{question}` answered {given!r} by {by} at {at}"
        + (f", verdict `{verdict}`" if verdict else ""), runner)


def write_offer(address: str, checked: str, merged: str, given: str, by: str, at: str, head: str,
                note: str = "", run: HostRun | None = None) -> tuple[str, int]:
    found = CHANGE_ADDRESS.match(address.strip())
    known = verdicts()
    if not found or not COMMIT.match(head) or not by.strip() or by.strip() in (POLICY_BY, AHEAD_BY):
        return ("Refused: the offer's answer is recorded on a change keyed `<owner>/<repository>"
                f"#<number>`, at the whole commit it named, by the person who answered "
                f"({DONE_CITATION}). Nothing was written.", 2)
    if checked not in known or merged not in known or merged == WAIVED:
        return (f"⛔ Not established: {checked!r} and {merged!r} are not both verdicts the surface "
                f"lists for these two questions ({' | '.join(known)}). Nothing was recorded.", 1)
    body = record_rows([(TRY_IT_CHECK, checked), (MERGE_QUESTION, merged)], given, by, at, head,
                       note)
    return _post_record(
        found.group("slug"), found.group("number"), body,
        f"{given!r} by {by} at {at}: `{TRY_IT_CHECK}` is `{checked}` and `{MERGE_QUESTION}` is "
        f"`{merged}`, both at {head}", run if run is not None else _run_host)


def _post_record(slug: str, number: str, body: str, said: str,
                 runner: HostRun) -> tuple[str, int]:
    import boundary  # noqa: PLC0415
    import leads  # noqa: PLC0415

    private = leads.sent_refusal([body], boundary.side_of_repo(slug), holder.identity())
    if private:
        return f"Refused: {private} Nothing was written.", 2
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as out:
        out.write(body + "\n")
        path = out.name
    try:
        code, printed = runner(
            ["pr", "comment", number, "--repo", slug, "--body-file", path], HOST_TIMEOUT
        )
    except subprocess.TimeoutExpired:
        # ⛔ Neither landed nor not: the client was stopped at its bound, and a
        # comment it had already sent is on the change while one it had not is
        # not. Reported as unknown with the read that settles it, never as a
        # traceback and never as *not recorded* -- a record written again on that
        # word may be written twice.
        return (
            f"⛔ Unknown whether the record reached {slug}#{number}: the host's client did not "
            f"answer within {HOST_TIMEOUT} s and was stopped at that bound, so the comment may "
            "or may not have reached the host. Read the change's comments before writing "
            f"again ({RECORD_CITATION}).",
            WRITE_UNKNOWN,
        )
    except OSError as error:
        # ⛔ The client never started, so nothing was sent: a refusal naming why,
        # never a traceback.
        return (
            f"Refused: the host's client could not be run to record on {slug}#{number} "
            f"({type(error).__name__}: {error}). ⛔ Nothing was recorded, so a guard reading this "
            "change still has no answer to read. Run `record` again once the client runs.",
            1,
        )
    finally:
        os.unlink(path)
    if code != 0:
        refused = throttle.reading(printed)
        if refused is not None:
            return (
                f"Refused: the host refused the record for {slug}#{number} for a rate limit "
                f"(“{refused.said}”), and the wait is {throttle.stated(refused)}. ⛔ Nothing was "
                "recorded, so a guard reading this change still has no answer to read. Run "
                "`record` again once that wait has passed.",
                1,
            )
        return (
            f"Refused: the host did not accept the record for {slug}#{number}. ⛔ Nothing was "
            "recorded, so a guard reading this change still has no answer to read.",
            1,
        )
    return (
        f"Recorded on {slug}#{number}: {said}.\n{printed.strip()}",
        0,
    )
