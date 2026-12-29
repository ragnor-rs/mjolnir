from __future__ import annotations

import os
import sys
from typing import Callable

_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import config as reader  # noqa: E402
import critic  # noqa: E402
import ledger  # noqa: E402
from _test_results import CITATION, QAError  # noqa: E402

SHOWN_PATHS = 5
CONFIGURATION = "the configuration"
ANSWERS_IT = ("it is fixed in this change, in a commit of its own, then the readings are taken again, "
              "`critic.py reproduce` is run over the same findings file and `qa.py confirm` over it "
              "again, with no new critic")


def _ident(entry: reader.Block) -> str:
    return reader.as_text(entry.get("id"))


def _held(confirmed: reader.Block, kind: str) -> dict[str, reader.Block]:
    return {_ident(entry): entry for entry in reader.as_blocks(confirmed.get(kind))}


def undecided(confirmed: reader.Block) -> list[reader.Block]:
    return reader.as_blocks(confirmed.get("dormant"))


def withheld(critic_reading: reader.Block) -> list[str]:
    if critic_reading.get("confirmed") is not True:
        return []
    return [f"the QA critic's pass keeps dormant finding {_ident(entry)}, which still reproduces and "
            f"is neither fixed nor left by the person: {reader.as_text(entry.get('claim'))}. "
            f"{ANSWERS_IT[0].upper()}{ANSWERS_IT[1:]} ({CITATION})"
            for entry in undecided(critic_reading)]


def refused_since(bundle: reader.Block, confirmed: reader.Block) -> bool:
    seen = confirmed.get("seen")
    if not isinstance(seen, int):
        return True
    return any("answer" not in entry for entry in reader.as_blocks(bundle.get("passes"))[seen:])


def settled_against(bundle: reader.Block, finding: str, head: str) -> str | None:
    confirmed = reader.as_block(bundle.get("confirmed"))
    wrote = confirmed.get("wrote")
    if (not isinstance(wrote, str) or confirmed.get("head") != head
            or refused_since(bundle, confirmed) or finding not in _held(confirmed, "dormant")):
        return None
    return wrote


def left(bundle: reader.Block, wrote: str) -> dict[str, reader.Block]:
    return {reader.as_text(entry.get("finding")): entry
            for entry in reader.as_blocks(bundle.get("settled")) if entry.get("pass") == wrote}


def _answered(ident: str, claim: str, answer: reader.Block) -> reader.Block:
    return {"id": ident, "claim": claim, "settled": reader.as_text(answer.get("id")),
            "record": reader.as_text(answer.get("record"))}


def sorted_out(entry: reader.Block, answers: dict[str, reader.Block]) -> tuple[str, reader.Block]:
    ident, claim = _ident(entry), reader.as_text(entry.get("claim"))
    if ident in answers:
        return "answered", _answered(ident, claim, answers[ident])
    return "dormant", {"id": ident, "claim": claim,
                       "dormancy": reader.as_text(entry.get("dormancy"))}


def still_kept(bundle: reader.Block, wrote: str, now: reader.Block,
               counted: set[str]) -> dict[str, list[reader.Block]]:
    confirmed = reader.as_block(bundle.get("confirmed"))
    if confirmed.get("wrote") != wrote or ledger.stale_by(confirmed, now):
        return {}
    return {kind: [entry for ident, entry in _held(confirmed, kind).items() if ident not in counted]
            for kind in ("dormant", "answered", "carried")}


def seen(bundle: reader.Block, wrote: str, answered_since: bool) -> int:
    confirmed = reader.as_block(bundle.get("confirmed"))
    before = confirmed.get("seen")
    if confirmed.get("wrote") == wrote and isinstance(before, int) and not answered_since:
        return before
    return len(reader.as_blocks(bundle.get("passes")))


def not_replaced(bundle: reader.Block, wrote: str, now: reader.Block) -> None:
    confirmed = reader.as_block(bundle.get("confirmed"))
    if confirmed.get("wrote", wrote) == wrote or ledger.stale_by(confirmed, now):
        return
    open_here = [_ident(entry) for entry in undecided(confirmed)]
    if open_here:
        raise QAError(f"the pass confirmed at this state keeps dormant findings {open_here}, neither "
                      f"fixed nor left by the person, and this pass would drop them. "
                      f"{ANSWERS_IT[0].upper()}{ANSWERS_IT[1:]} ({CITATION}).")


def _not_again(entry: reader.Block, confirmed: reader.Block, now: reader.Block) -> str:
    ident = f"criterion {_ident(entry)}"
    readings = reader.as_blocks(entry.get("readings"))
    if not readings:
        return ""
    judged = [one for one in readings if not ledger.stale_by(one, confirmed)]
    after = readings[-1]
    if ledger.stale_by(after, now):
        return f"{ident}'s latest reading was not taken at this commit, so it is taken again first"
    if not judged:
        return f"{ident} had no reading at the commit the pass was confirmed at"
    before = judged[-1]
    for part in ("text", "command", "state"):
        if before.get(part) != after.get(part):
            return f"{ident}'s reading is not the one the pass judged: its `{part}` differs"
    was, ran = before.get("executed"), after.get("executed")
    if (ran if isinstance(ran, int) else 0) < (was if isinstance(was, int) else 0):
        return f"{ident}'s reading executed {ran}, fewer than the {was} the pass judged"
    if "artifact" in before and "artifact" not in after:
        return f"{ident}'s reading kept no artifact, and the one the pass judged did"
    return ""


def _readings_apart(bundle: reader.Block, confirmed: reader.Block, now: reader.Block,
                    judged: Callable[[reader.Block], str]) -> str:
    was: list[reader.Value] = []
    for entry in reader.as_blocks(bundle.get("criteria")):
        apart = _not_again(entry, confirmed, now)
        if apart:
            return apart
        readings = reader.as_list(entry.get("readings"))
        while readings and ledger.stale_by(reader.as_block(readings[-1]), confirmed):
            readings = readings[:-1]
        was.append({**entry, "readings": [*readings]} if "readings" in entry else entry)
    if judged({"criteria": was}) != confirmed.get("bundle"):
        return "the criteria are not read or stood uncovered as they were when the pass judged them"
    return ""


def _touched(root: str, since: str, head: str) -> list[str]:
    listed = ledger._git(root, "diff", "--name-only", "-z", since, head)  # noqa: SLF001
    return [name for name in listed.decode("utf-8", "replace").split("\0") if name]


def _reads_an_artifact(bundle: reader.Block, finding: reader.Block) -> bool:
    command = reader.as_text(reader.as_block(finding.get("probe")).get("command"))
    kept = (reader.as_text(reader.as_block(reading.get("artifact")).get("path"))
            for entry in reader.as_blocks(bundle.get("criteria"))
            for reading in reader.as_blocks(entry.get("readings")))
    return any(path and path in command for path in kept)


def later(bundle: reader.Block, findings: reader.Block, tally: reader.Block, root: str,
          now: reader.Block, judged: Callable[[reader.Block], str]) -> reader.Block:
    read_at = reader.as_text(findings.get("head"))
    wrote = critic.claims_digest(findings)
    confirmed = reader.as_block(bundle.get("confirmed"))

    def owed(why: str) -> QAError:
        return QAError(f"the critic read at {read_at!r}, not at the head the tree stands at, and its "
                       f"pass does not stand here: {why} ({CITATION}).")

    if confirmed.get("wrote") != wrote:
        raise owed("it judged another state of the work, and it is not the pass the bundle keeps")
    if refused_since(bundle, confirmed):
        raise owed("a pass was refused since it was confirmed, so a new pass is owed")
    if (now.get("worktree") != ledger.CLEAN_WORKTREE
            or confirmed.get("worktree") != ledger.CLEAN_WORKTREE):
        raise owed("the tree carries changes that are not committed, here or where it was confirmed")
    apart = _readings_apart(bundle, confirmed, now, judged)
    if apart:
        raise owed(apart)

    answered, carried = _held(confirmed, "answered"), _held(confirmed, "carried")
    written = {_ident(entry): entry for entry in reader.as_blocks(findings.get("findings"))}
    known = {*_held(confirmed, "dormant"), *_held(confirmed, "fixed")}
    counted = {_ident(entry) for entry in reader.as_blocks(tally.get("counted"))}
    fresh = sorted(counted - known - set(answered) - set(carried))
    if fresh:
        raise owed(f"findings {fresh} reproduce here and the pass did not keep them, so the work is "
                   f"fixed and a new pass is owed")
    shown_fixed = {_ident(entry) for entry in reader.as_blocks(tally.get("unreproduced"))
                   if entry.get("why") == critic.OTHERWISE}
    gone = sorted(set(carried) & shown_fixed)
    if gone:
        raise owed(f"findings {gone} the person carried no longer reproduce, and the fix of a firing "
                   f"finding is one the critic has to read, so a new pass is owed")
    answers = left(bundle, wrote)
    kept: dict[str, list[reader.Value]] = {"dormant": [], "answered": [*answered.values()],
                                           "carried": [*carried.values()], "fixed": []}
    for ident in sorted(known, key=list(written).index):
        if ident in shown_fixed and ident not in answers:
            kept["fixed"].append({"id": ident,
                                  "claim": reader.as_text(written[ident].get("claim"))})
        else:
            kind, one = sorted_out(written[ident], answers)
            kept[kind].append(one)
    moved = ledger.stale_by(confirmed, now)
    waiting = {_ident(entry) for entry in undecided(confirmed)}
    if moved and not waiting & shown_fixed:
        copied = sorted(ident for ident in waiting if _reads_an_artifact(bundle, written[ident]))
        if copied:
            raise owed(f"the probes of findings {copied} read an artifact kept from an earlier "
                       f"reading, which no fix changes, so they cannot show one")
        raise owed(f"its {', '.join(moved)} moved and no dormant finding it keeps was fixed since, so "
                   f"the change is one the critic has to read and a new pass is owed")
    touched = _touched(root, read_at, reader.as_text(now.get("head")))
    if "config" in moved or CONFIGURATION in reader.as_texts(confirmed.get("touched")):
        touched.append(CONFIGURATION)
    record: reader.Block = {"bundle": judged(bundle), **now, "wrote": wrote,
                            "seen": confirmed.get("seen"), "read_at": read_at,
                            "touched": [*touched]}
    if carried:
        record["carried_by"] = confirmed.get("carried_by")
    for kind, entries in kept.items():
        if entries:
            record[kind] = entries
    record.setdefault("fixed", [])
    return record


def fixed_lines(critic_reading: reader.Block) -> list[str]:
    read_at = reader.as_text(critic_reading.get("read_at"))
    if critic_reading.get("confirmed") is not True or not read_at:
        return []
    touched = reader.as_texts(critic_reading.get("touched"))
    more = len(touched) - SHOWN_PATHS
    paths = ", ".join(f"`{path}`" for path in touched[:SHOWN_PATHS]) or "no file"
    return [*(f"dormant finding {_ident(entry)}, fixed since the critic read: "
              f"{reader.as_text(entry.get('claim'))}"
              for entry in reader.as_blocks(critic_reading.get("fixed"))),
            f"the critic read at `{read_at}`, and changed since: {paths}"
            + (f" and {more} more" if more > 0 else "")]
