from __future__ import annotations

import os
import sys
from typing import Callable, NamedTuple

_SCRIPTS = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS not in sys.path:
    sys.path.insert(0, _SCRIPTS)

import config as reader  # noqa: E402
import critic  # noqa: E402
import ledger  # noqa: E402
from _test_results import CITATION, QAError  # noqa: E402

SHOWN_PATHS = 5
SHOWN_DIGITS = 12
CONFIGURATION = "the configuration"
ANSWERS_IT = ("it is fixed in this change, in a commit of its own, then each stale reading is taken again, "
              "`critic.py reproduce` is run over the same findings file and `qa.py confirm` over it "
              "again, with no new critic")


class Over(NamedTuple):
    judged: Callable[[reader.Block], str]
    each: Callable[[list[reader.Block]], dict[str, str]]
    shown: list[reader.Block]
    here: set[str]
    elsewhere: set[str]
    refused: bool


def _ident(entry: reader.Block) -> str:
    return reader.as_text(entry.get("id"))


def _held(confirmed: reader.Block, kind: str) -> dict[str, reader.Block]:
    return {_ident(entry): entry for entry in reader.as_blocks(confirmed.get(kind))}


def undecided(confirmed: reader.Block) -> list[reader.Block]:
    return reader.as_blocks(confirmed.get("dormant"))


def every(critic_reading: reader.Block) -> list[reader.Block]:
    return [critic_reading, *reader.as_blocks(critic_reading.get("earlier"))]


def which(one: reader.Block, among: list[reader.Block]) -> str:
    if len(among) < 2:
        return ""
    at = reader.as_text(one.get("read_at") or one.get("head"))[:12]
    return f" of the pass read at `{at}`, `{reader.as_text(one.get('wrote'))[:SHOWN_DIGITS]}`"


def withheld(critic_reading: reader.Block) -> list[str]:
    if critic_reading.get("confirmed") is not True:
        return []
    passes = every(critic_reading)
    return [f"the QA critic's pass keeps dormant finding {_ident(entry)}{which(one, passes)}, which "
            f"still reproduces and "
            f"is neither fixed nor left by the person: {reader.as_text(entry.get('claim'))}. "
            f"{ANSWERS_IT[0].upper()}{ANSWERS_IT[1:]} ({CITATION})"
            for one in passes for entry in undecided(one)]


def refused_since(bundle: reader.Block, confirmed: reader.Block) -> bool:
    seen = confirmed.get("seen")
    if not isinstance(seen, int):
        return True
    judged_after = [one.get("seen") for one in every(reader.as_block(bundle.get("confirmed")))]
    settled = max((count for count in judged_after if isinstance(count, int)), default=0)
    return any("answer" not in entry
               for entry in reader.as_blocks(bundle.get("passes"))[max(seen, settled):])


def settled_against(bundle: reader.Block, finding: str, head: str, standing: list[str],
                    of_pass: str) -> str | None:
    kept = [reader.as_text(one.get("wrote")) for one in every(reader.as_block(bundle.get("confirmed")))
            if isinstance(one.get("wrote"), str)
            and (one.get("head") == head or one.get("wrote") in standing)
            and reader.as_text(one.get("wrote")).startswith(of_pass)
            and not refused_since(bundle, one) and finding in _held(one, "dormant")]
    if len(kept) > 1:
        raise QAError(f"{len(kept)} passes keep a dormant finding {finding!r}, and one answer is given "
                      f"against one of them: name its pass with `--pass`, one of "
                      f"{[wrote[:SHOWN_DIGITS] for wrote in kept]} ({CITATION}).")
    return kept[0] if kept else None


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


def not_replaced(dropped: list[reader.Block], standing: list[reader.Block], bundle: reader.Block,
                 now: reader.Block) -> None:
    open_here = [_ident(entry) for one in dropped
                 if not ledger.stale_by(one, now) or (one in standing
                                                      and not refused_since(bundle, one))
                 for entry in undecided(one)]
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
    return _unlike(ident, judged[-1], after)


def _unlike(ident: str, before: reader.Block, after: reader.Block) -> str:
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
        return UNLIKE_THEN
    return ""


UNLIKE_THEN = "the criteria are not read or stood uncovered as they were when the pass judged them"


def _judged_again(bundle: reader.Block, confirmed: reader.Block, over: Over
                  ) -> tuple[str, list[reader.Value], bool]:
    shown = {_ident(one): one for one in over.shown}
    digests = over.each(over.shown)
    readings = {_ident(entry): reader.as_blocks(entry.get("readings"))
                for entry in reader.as_blocks(bundle.get("criteria"))}
    held: list[reader.Value] = []
    unmoved, still_read = True, False
    for entry in reader.as_blocks(confirmed.get("judged")):
        ident, digest = _ident(entry), entry.get("digest")
        now_read = digests.get(ident)
        if now_read is None:
            return UNLIKE_THEN, [], False
        if now_read != digest:
            if ident in over.elsewhere:
                continue
            unmoved = False
            before = next((one for one in readings.get(ident, [])
                           if over.each([{"id": ident, "latest": one}]).get(ident) == digest), None)
            if before is None or "latest" not in shown[ident]:
                return UNLIKE_THEN, [], False
        else:
            before = None
        if "latest" in shown[ident] and ident not in over.here:
            return (f"criterion {ident}'s latest reading was not taken at this commit and does not "
                    f"hold here, so it is taken again first"), [], False
        if before is not None:
            apart = _unlike(f"criterion {ident}", before, reader.as_block(shown[ident]["latest"]))
            if apart:
                return apart, [], False
        still_read = still_read or "latest" in shown[ident]
        held.append({"id": ident, "digest": now_read})
    if not held:
        return "every criterion it judged was judged again by another pass", [], False
    return "", held, unmoved and still_read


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
          now: reader.Block, over: Over) -> reader.Block:
    read_at = reader.as_text(findings.get("head"))
    wrote = critic.claims_digest(findings)
    confirmed = reader.as_block(bundle.get("confirmed"))

    def owed(why: str) -> QAError:
        return QAError(f"the critic read at {read_at!r}, not at the head the tree stands at, and its "
                       f"pass does not stand here: {why} ({CITATION}).")

    if confirmed.get("wrote") != wrote:
        raise owed("it judged another state of the work, and it is not the pass the bundle keeps")
    if over.refused:
        raise owed("a pass was refused since it was confirmed, so a new pass is owed")
    if (now.get("worktree") != ledger.CLEAN_WORKTREE
            or confirmed.get("worktree") != ledger.CLEAN_WORKTREE):
        raise owed("the tree carries changes that are not committed, here or where it was confirmed")
    held: list[reader.Value] = [{"id": ident, "digest": digest}
                                for ident, digest in over.each(over.shown).items()]
    unmoved = False
    if "judged" in confirmed:
        apart, held, unmoved = _judged_again(bundle, confirmed, over)
    else:
        apart = _readings_apart(bundle, confirmed, now, over.judged)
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
    if moved and not unmoved and not waiting & shown_fixed:
        copied = sorted(ident for ident in waiting if _reads_an_artifact(bundle, written[ident]))
        if copied:
            raise owed(f"the probes of findings {copied} read an artifact kept from an earlier "
                       f"reading, which no fix changes, so they cannot show one")
        raise owed(f"its {', '.join(moved)} moved and no dormant finding it keeps was fixed since, so "
                   f"the change is one the critic has to read and a new pass is owed")
    touched = _touched(root, read_at, reader.as_text(now.get("head")))
    if "config" in moved or CONFIGURATION in reader.as_texts(confirmed.get("touched")):
        touched.append(CONFIGURATION)
    record: reader.Block = {"bundle": over.judged(bundle), **now, "wrote": wrote, "judged": held,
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
    if not read_at:
        return []
    touched = reader.as_texts(critic_reading.get("touched"))
    more = len(touched) - SHOWN_PATHS
    paths = ", ".join(f"`{path}`" for path in touched[:SHOWN_PATHS]) or "no file"
    return [*(f"dormant finding {_ident(entry)}, fixed since the critic read: "
              f"{reader.as_text(entry.get('claim'))}"
              for entry in reader.as_blocks(critic_reading.get("fixed"))),
            f"the critic read at `{read_at}`, and changed since: {paths}"
            + (f" and {more} more" if more > 0 else "")]
