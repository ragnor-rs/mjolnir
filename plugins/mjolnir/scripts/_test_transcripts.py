from __future__ import annotations

import json
import sys
from collections.abc import Iterable, Mapping
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from found_work import QUESTION_TOOL, _HUMAN, _block, _items, _text  # noqa: E402


def prompt(text: str, kind: str = _HUMAN, **more: object) -> dict[str, object]:
    """A `user` record as the harness writes a prompt, for a suite's transcript."""
    message: dict[str, object] = {"role": "user", "content": text}
    record: dict[str, object] = {"type": "user", "message": message, "promptSource": "typed"}
    if kind:
        origin: dict[str, object] = {"kind": kind}
        record["origin"] = origin
    record.update(more)
    return record


def pick(text: str) -> dict[str, object]:
    """A question's answer as the harness writes it: a tool result, whatever it says."""
    part: dict[str, object] = {"type": "tool_result", "tool_use_id": "q", "content": text}
    message: dict[str, object] = {"role": "user", "content": [part]}
    return {"type": "user", "message": message}


def put_question(tool_input: Mapping[str, object], use_id: str = "q1",
                 **more: object) -> dict[str, object]:
    """The `assistant` record of a call putting a question, as the harness writes it."""
    record = replied(**more)
    used: dict[str, object] = {"type": "tool_use", "id": use_id, "name": QUESTION_TOOL,
                               "input": {**tool_input}}
    _items(_block(record["message"])["content"]).append(used)
    return record


def answered(tool_input: Mapping[str, object], value: str, use_id: str = "q1", *,
             decision: str = "accept", source: str = "user_temporary",
             **result: object) -> dict[str, object]:
    """The `user` record a question's answer comes back in, as measured on 2.1.355: `value` is the
    label picked, or the text typed, and `result` whatever else `toolUseResult` holds."""
    put = _text(_block(_items(tool_input.get("questions"))[0]).get("question"))
    said = f'Your questions have been answered: "{put}"="{value}".'
    part: dict[str, object] = {"type": "tool_result", "tool_use_id": use_id, "content": said}
    message: dict[str, object] = {"role": "user", "content": [part]}
    mark: dict[str, object] = {"decision": decision, "source": source, "grantScope": "once",
                               "reasonCode": "unknown"}
    chosen: dict[str, object] = {put: value}
    noted: dict[str, object] = {}
    held: dict[str, object] = {"questions": tool_input.get("questions"), "answers": chosen,
                               "annotations": noted, **result}
    return {"type": "user", "message": message, "toolUseResult": held, "permissionDecision": mark}


def replied(*texts: str, **more: object) -> dict[str, object]:
    """An `assistant` record carrying a reply's text, a part to a text."""
    parts: list[object] = [{"type": "text", "text": one} for one in texts]
    message: dict[str, object] = {"role": "assistant", "model": "a-model", "content": parts}
    return {"type": "assistant", "message": message, **more}


def question(*options: str, text: str = "What is done with this?",
             described: str = "") -> dict[str, object]:
    """The question tool's input, one question carrying the options named."""
    listed: list[object] = [{"label": one, "description": described} for one in options]
    one_question: dict[str, object] = {"question": text, "header": "Work", "options": listed,
                                       "multiSelect": False}
    return {"questions": [one_question]}


# The question a typed yes was refused after, word for word (issue 904).
OBSERVED = ("Do you want me to file a mjolnir issue saying that, when a person merges on GitHub, the "
            "open session should wait for the merge through one built-in, rate-limited command and "
            "then finish the cleanup itself?")

# The options measured offering found work as an item of its own (issue 854), a question to a row.
MEASURED = (
    ("File it", "Fix it here"),
    ("File a follow-up item (Recommended)", "Fix it here"),
    ("Narrow only, file the rest", "Do all of it"),
    ("File both as bugs", "Don't file"),
)


def write_transcript(path: Path, records: Iterable[Mapping[str, object]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for one in records:
        written: dict[str, object] = {**one}
        lines.append(json.dumps(written) + "\n")
    path.write_text("".join(lines), encoding="utf-8")
    return path


# The three messages issue 908 was filed over, word for word, and a remark that asks for nothing.
MISREAD = ("i mean file you", "it's your job to route to file item", "make sure you filed them botrh")
