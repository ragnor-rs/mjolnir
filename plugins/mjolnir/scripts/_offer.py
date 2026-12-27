from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

CITATION = "schema § 7 → A done check a person answers holds the merge before the ask does"
HEADER = "Merge offer"
THE_ASK = "Did you check this change yourself, and does it merge now?"
CHECKED_IT = "Checked it, merge"
UNCHECKED = "Merge without checking"
LATER = "Later"

OPTIONS = (
    (CHECKED_IT, "Records that you made the check on this change, and approves the merge of this "
                 "commit."),
    (UNCHECKED, "Approves the merge of this commit. The change and the reply say that the check was "
                "not made and that you waived it."),
    (LATER, "Approves neither. The change stays open."),
)
_CLOSING = ("\n\nChange: {change}\nCommit: {head}\nOffer: {digest}\n\n" + THE_ASK)

_ITS_TEXT = re.compile(
    r"(?P<facts>.+)\n\nChange: (?P<change>[\w.-]+/[\w.-]+#\d+)\nCommit: (?P<head>[0-9a-f]{40})\n"
    r"Offer: (?P<digest>[0-9a-f]{12})\n\n" + re.escape(THE_ASK), re.DOTALL)
CHECKED, WAIVED, PUT_OFF = "checked", "waived", "later"
PICKS = {CHECKED_IT: CHECKED, UNCHECKED: WAIVED, LATER: PUT_OFF}


@dataclass(frozen=True)
class Offer:
    change: str
    head: str
    digest: str


def _block(value: object) -> dict[str, object]:
    if isinstance(value, dict):
        pairs: dict[str, object] = value
        return pairs
    return {}


def _items(value: object) -> list[object]:
    if isinstance(value, list):
        listed: list[object] = value
        return listed
    return []


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _digest(change: str, head: str, facts: str) -> str:
    return hashlib.sha256(f"{change}\n{head}\n{facts}".encode("utf-8")).hexdigest()[:12]


def its_question(change: str, head: str, facts: str) -> dict[str, object]:
    told = facts.strip()
    closing = _CLOSING.format(change=change, head=head, digest=_digest(change, head, told))
    options: list[object] = [{"label": label, "description": said} for label, said in OPTIONS]
    one: dict[str, object] = {"question": told + closing, "header": HEADER, "options": options,
                              "multiSelect": False}
    return {"questions": [one]}


def read_offer(tool_input: Mapping[str, object]) -> Offer | None:
    listed = _items(tool_input.get("questions"))
    one = _block(listed[0]) if len(listed) == 1 else {}
    found = _ITS_TEXT.fullmatch(_text(one.get("question")))
    if found is None:
        return None
    whole: dict[str, object] = {**tool_input, "questions": [{"multiSelect": False, **one}]}
    if whole != its_question(found["change"], found["head"], found["facts"]):
        return None
    return Offer(_text(found["change"]).lower(), found["head"], found["digest"])


@dataclass(frozen=True)
class Put:
    offer: Offer | None
    kind: str


def _address(change: str) -> str:
    slug, _, number = change.rpartition("#")
    return rf"(?i:https?://[^\s/]+/{re.escape(slug)}/pull/{number}(?!\d))"


def _named_by(change: str) -> re.Pattern[str]:
    slug, _, number = change.rpartition("#")
    return re.compile(rf"{_address(change)}|(?i:(?<![\w./-]){re.escape(slug)}#{number}(?!\d))")


def last_put(records: Iterable[Mapping[str, object]], change: str) -> Put | None:
    import found_work  # noqa: PLC0415

    named = _named_by(change)

    def about(tool_input: Mapping[str, object]) -> Offer | str | None:
        offer = read_offer(tool_input)
        if offer is not None:
            return offer if offer.change == change.lower() else None
        said = "\n".join(_text(_block(one).get("question"))
                         for one in _items(tool_input.get("questions")))
        return said if named.search(said) else None

    found = found_work.results(records, about, PICKS)
    if not found:
        return None
    asked, kind, _, _ = found[-1]
    return Put(asked if isinstance(asked, Offer) else None, kind)


def offer_answer(records: Iterable[Mapping[str, object]], change: str, head: str) -> str | None:
    import found_work  # noqa: PLC0415

    kinds = [kind for offer, kind, _, _ in found_work.results(records, read_offer, PICKS)
             if offer.change == change.lower() and offer.head == head]
    return kinds[-1] if kinds else None


def waiver_unproved(transcript: str, change: str, head: str) -> str:
    import found_work  # noqa: PLC0415

    records = found_work.read_transcript(Path(transcript)) if transcript else None
    if records is None:
        return "this session's transcript could not be read, so no pick of the person's is shown"
    if offer_answer(records, change, head) != WAIVED:
        return (f"this session's transcript holds no pick of `{UNCHECKED}` as the last answer to an "
                f"offer for {change} at {head}")
    return ""


def approval_contradicted(records: Iterable[Mapping[str, object]] | None, change: str) -> str:
    last = last_put(records, change) if records is not None else None
    if last is None or last.offer is None or last.kind == CHECKED:
        return ""
    return (f"the last question put on {change} was the merge offer, and its answer was not "
            f"`{CHECKED_IT}`, so no check was made by it. Record that answer with "
            f"`merge_offer.py record`, or put the offer again ({CITATION}).")


def session_records(session: str = "") -> list[dict[str, object]] | None:
    import found_work  # noqa: PLC0415
    import holder  # noqa: PLC0415

    who = session or holder.identity()
    return found_work.read_transcript(found_work.transcript_of(who)) if who else None


def picked(put: Mapping[str, object], value: str, **more: object) -> list[dict[str, object]]:
    import _test_transcripts as shapes  # noqa: PLC0415

    decision, source = _text(more.pop("decision", "accept")), _text(more.pop("source",
                                                                             "user_temporary"))
    return [shapes.put_question(put, "o1"),
            shapes.answered(put, value, "o1", decision=decision, source=source, **more)]
