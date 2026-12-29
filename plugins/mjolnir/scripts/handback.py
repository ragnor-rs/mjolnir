#!/usr/bin/env python3
"""Keep a shipped agent's report in the store as it is handed back, and hand the parent a reference.

The rule is `schema.md § 45 -> A critic's report is kept as it is handed back`, which § 47 and § 59
cite for the researcher and the web reader. This script is its carrier, run as two hook arms:

    pre     a `PreToolUse` payload on stdin: a `SubagentHandback` call whose message carries the
            agent's report has the report kept, and the message replaced through `updatedInput`
            by the kept path, its digest and counts -- so the parent never receives the report
    stop    a `SubagentStop` payload on stdin: a final message carrying the report has it kept, and
            the stop blocked once with the lines the agent is to end on instead

⛔ **No agent gains a tool.** The report is caught at the hand-back, which every report crosses,
so the critic, the researcher and the web reader keep their reading tools alone (§ 45, § 47).

⛔ **The hook computes the digest, not the agent**, and records it beside the kept file at the
moment of capture: a carrier reading the file later refuses one whose content no longer answers
the recorded digest. A critic's report is digested by `critic.claims_digest`, which leaves out
what the dispatching role adds afterwards, so `critic.py reproduce` writing into the file keeps it
valid.

⛔ **One file per dispatch**: the path is keyed on the agent's id, which the harness gives every
dispatch, so agents run in parallel never write one file.

⛔ **The reply carries no report text**: the path, the digest and counts. A project stating
`context_guard.result_limit_chars` holds it to that bound too; one stating none holds it to its
form alone, and the record says which. No size is written in this script.

Fails open: a payload this cannot read, or a store it cannot resolve, passes the report through
whole, as before this hook existed.

Usage:
    handback.py pre | stop          a hook payload on stdin
    handback.py verify --file PATH  whether a kept report still answers its recorded digest
    handback.py --self-test
"""

from __future__ import annotations

import datetime
import hashlib
import io
import json
import os
import re
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import IO, TYPE_CHECKING

sys.path.insert(0, str(Path(__file__).resolve().parent))

if TYPE_CHECKING:
    from _values import Block

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all.
CARRIER_CLASS = "guard"

CITATION = "schema § 45 → A critic's report is kept as it is handed back"
TYPES = ("mjolnir:critic", "mjolnir:planner", "mjolnir:researcher", "mjolnir:web-reader")
TOOL = "SubagentHandback"
SUBDIR = "handbacks"
RECORD = ".record.json"
KEPT = re.compile(r"^kept: (\S+)$", re.MULTILINE)
WRITING_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit")
HERE = Path(__file__).resolve().parent
CARRIER = HERE.parent / "hooks" / "hooks.json"
AGENTS = HERE.parent / "agents"


class HandbackError(Exception):
    """A report that cannot be kept, or a kept report that no longer holds."""


def document_in(text: object) -> Block | None:
    """The first JSON document a report carries findings in; None where it carries none.

    ⛔ Decoded from each `{` in turn rather than sliced from the first to the last, so prose
    around the document -- a brace in a sentence before it included -- does not hide it.
    """
    import config as reader  # noqa: PLC0415 -- the path is set at import time

    if not isinstance(text, str):
        return None
    decoder = json.JSONDecoder()
    start = text.find("{")
    while start >= 0:
        try:
            decoded: tuple[object, int] = decoder.raw_decode(text, start)
        except ValueError:
            start = text.find("{", start + 1)
            continue
        document = reader.as_block(reader.as_value(decoded[0]))
        if isinstance(document.get("findings"), list):
            return document
        start = text.find("{", start + 1)
    return None


def digest_of(document: Block) -> str:
    """A critic's claims digest for a findings document with a use; the canonical JSON otherwise."""
    import _findings_form  # noqa: PLC0415

    if "use" in document:
        return _findings_form.claims_digest(document)
    return hashlib.sha256(json.dumps(document, sort_keys=True, ensure_ascii=False)
                          .encode("utf-8")).hexdigest()


def kept_path(store: str, repository: str, agent: str) -> str:
    """Where one dispatch's report is kept: keyed on the agent's id, so no two dispatches share it."""
    return os.path.join(store, SUBDIR, repository, f"{agent}.json")


def _write(path: str, value: object) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    handle, scratch = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    with os.fdopen(handle, "w", encoding="utf-8") as out:
        json.dump(value, out, indent=2, ensure_ascii=False)
        out.write("\n")
    os.replace(scratch, path)


def keep(store: str, repository: str, agent: str, agent_type: str,
         document: Block, tree: str | None = None) -> tuple[str, str]:
    """Keep `document` for this dispatch; the path and the digest recorded beside it.

    `tree` is the work tree the agent ran in, recorded so a reader can hold a report to the item
    whose tree it came from: worker ids repeat across items, trees do not.
    """
    import config as reader  # noqa: PLC0415
    import _findings_form  # noqa: PLC0415 -- the one pattern a dispatch's id is read against

    if not _findings_form.AGENT_ID.fullmatch(agent):
        raise HandbackError(f"the agent id {agent!r} is no id a dispatch carries ({CITATION}).")
    path = kept_path(store, repository, agent)
    record_path = path[:-len(".json")] + RECORD
    if os.path.exists(record_path):
        with open(record_path, encoding="utf-8") as handle:
            held: object = json.load(handle)
        if reader.as_block(reader.as_value(held)).get("agent_id") != agent:
            raise HandbackError(f"{path} is another dispatch's kept report ({CITATION}).")
    digest = digest_of(document)
    _write(path, document)
    _write(record_path, {"agent_id": agent, "agent_type": agent_type, "digest": digest,
                         "kept": path, "tree": tree, "at": datetime.datetime.now(datetime.timezone.utc)
                         .strftime("%Y-%m-%dT%H:%M:%SZ")})
    return path, digest


def verify(path: str) -> str | None:
    """Why the kept report at `path` no longer holds; None where it answers its recorded digest."""
    import config as reader  # noqa: PLC0415

    record_path = path[:-len(".json")] + RECORD if path.endswith(".json") else path + RECORD
    try:
        with open(record_path, encoding="utf-8") as handle:
            held: object = json.load(handle)
        with open(path, encoding="utf-8") as handle:
            kept: object = json.load(handle)
    except (OSError, ValueError) as error:
        return f"the kept report at {path} or its record could not be read ({error}) ({CITATION})."
    recorded = reader.as_block(reader.as_value(held)).get("digest")
    now = digest_of(reader.as_block(reader.as_value(kept)))
    if recorded != now:
        return (f"the kept report at {path} no longer answers the digest recorded when it was "
                f"handed back ({recorded} recorded, {now} now): it was edited after the hand-back "
                f"({CITATION}).")
    return None


def record_of(path: str) -> Block:
    """The record kept beside a kept report; empty where there is none or it does not read."""
    import config as reader  # noqa: PLC0415

    try:
        with open(path[:-len(".json")] + RECORD, encoding="utf-8") as handle:
            held: object = json.load(handle)
    except (OSError, ValueError):
        return {}
    return reader.as_block(reader.as_value(held))


def has_record(path: str) -> bool:
    """Whether `path` is a report this hook kept, by the record beside it."""
    return path.endswith(".json") and os.path.exists(path[:-len(".json")] + RECORD)


def kept_named(text: object) -> str | None:
    """The kept path a short reply names, or None."""
    if not isinstance(text, str):
        return None
    found = KEPT.search(text)
    return found.group(1) if found else None


def limit_of(cwd: str | None) -> int | None:
    """The project's `context_guard.result_limit_chars`, or None where it states none."""
    try:
        import config as reader  # noqa: PLC0415

        loaded, _stop = reader.read_or_why(reader.hook_root(cwd))
    except Exception:  # noqa: BLE001 -- an unreachable reader states no bound
        return None
    stated = loaded.get("context_guard.result_limit_chars") if loaded is not None else None
    return stated if isinstance(stated, int) and not isinstance(stated, bool) else None


def reply_lines(path: str, digest: str, document: Block, limit: int | None) -> str:
    """The reply the parent receives in the report's place: the path, the digest and counts."""
    import config as reader  # noqa: PLC0415

    findings = reader.as_blocks(document.get("findings"))
    firing = sum(1 for finding in findings if finding.get("firing") is True)
    unestablished = document.get("unestablished")
    counts = f"findings: {len(findings)}"
    if "use" in document:
        counts += f", firing: {firing}, use: {document.get('use')}"
    if isinstance(unestablished, list):
        counts += f", unestablished: {len(unestablished)}"
    corrections = document.get("corrections")
    if isinstance(corrections, list):
        counts += f", corrections: {len(corrections)}"
    taken = document.get("choices")
    if isinstance(taken, list):
        counts += f", choices: {len(taken)}"
    worker = document.get("worker")
    if isinstance(worker, str):
        counts += f", worker: {worker}"
    lines = [f"The report is kept in the store, not repeated here ({CITATION}).",
             f"kept: {path}", f"digest: {digest}", counts,
             "Read the kept file for the findings; a carrier refuses it once it no longer "
             "answers the digest."]
    text = "\n".join(lines)
    if limit is not None and len(text) > limit:
        text = "\n".join(lines[1:3])
    if limit is not None and len(text) > limit:
        text = lines[1][:limit]
    return text


def reply_carries_report(reply: str, document: Block) -> bool:
    """Whether a reply repeats the report: a findings document in it, or any finding's own text."""
    import config as reader  # noqa: PLC0415

    if document_in(reply) is not None:
        return True
    for finding in reader.as_blocks(document.get("findings")):
        for key in ("claim", "what"):
            said = finding.get(key)
            if isinstance(said, str) and len(said.strip()) > 1 and said.strip() in reply:
                return True
    return False


Store = Callable[[str | None], tuple[str, str]]


def tree_of(cwd: str | None) -> str | None:
    """The work tree `cwd` is in, or None where it is in none."""
    import _record_store as record_store  # noqa: PLC0415

    try:
        return record_store.top(cwd or os.getcwd())
    except Exception:  # noqa: BLE001 -- no tree is an answer, not a failure
        return None


def store_of(cwd: str | None) -> tuple[str, str]:
    """The run record store and the repository key the tree at `cwd` keeps reports under."""
    import config as reader  # noqa: PLC0415
    import _record_store as record_store  # noqa: PLC0415

    tree = record_store.top(cwd or os.getcwd())
    return record_store.record_store(reader.load(tree), tree), record_store.repository_key(tree)


def _ours(payload: Block) -> tuple[str, str] | None:
    agent_type = str(payload.get("agent_type") or "")
    agent = str(payload.get("agent_id") or "")
    return (agent_type, agent) if agent_type in TYPES and agent else None


def pre_answer(payload: Block, store: Store | None = None,
               limit: Callable[[str | None], int | None] | None = None) -> Block:
    """The `PreToolUse` answer: a hand-back carrying the report is kept and its message replaced."""
    import config as reader  # noqa: PLC0415

    ours = _ours(payload)
    if ours is None or payload.get("tool_name") != TOOL:
        return {}
    tool_input = reader.as_block(payload.get("tool_input"))
    document = document_in(tool_input.get("message"))
    if document is None:
        return {}
    cwd = payload.get("cwd")
    where = cwd if isinstance(cwd, str) else None
    home, repository = (store or store_of)(where)
    path, digest = keep(home, repository, ours[1], ours[0], document, tree_of(where))
    replaced: Block = dict(tool_input)
    replaced["message"] = reply_lines(path, digest, document, (limit or limit_of)(where))
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow",
                                   "permissionDecisionReason": f"report kept at {path}",
                                   "updatedInput": replaced}}


def stop_answer(payload: Block, store: Store | None = None,
                limit: Callable[[str | None], int | None] | None = None) -> Block:
    """The `SubagentStop` answer: a final message carrying the report is kept, the stop blocked once."""
    ours = _ours(payload)
    if ours is None or payload.get("stop_hook_active") is True:
        return {}
    document = document_in(payload.get("last_assistant_message"))
    if document is None:
        return {}
    cwd = payload.get("cwd")
    where = cwd if isinstance(cwd, str) else None
    home, repository = (store or store_of)(where)
    if has_record(kept_path(home, repository, ours[1])):
        # Already kept and replaced at the hand-back: the dispatch is done, and not blocked.
        return {}
    path, digest = keep(home, repository, ours[1], ours[0], document, tree_of(where))
    lines = reply_lines(path, digest, document, (limit or limit_of)(where))
    return {"decision": "block",
            "reason": "Your report is kept in the store; do not repeat it. End now with exactly "
                      f"these lines and nothing else:\n\n{lines}"}


def hook(stream: IO[str], answer: Callable[[Block], Block], out: IO[str] | None = None) -> int:
    """Answer one payload. ⛔ Fails open: the report passes through whole where this cannot act."""
    out = out if out is not None else sys.stdout
    try:
        import config as reader  # noqa: PLC0415

        payload: object = json.load(stream)
        answered = answer(reader.as_block(reader.as_value(payload)))
    except Exception:  # noqa: BLE001 -- a hand-back is never stopped by this hook failing
        return 0
    if answered:
        print(json.dumps(answered), file=out)
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return self_test()
    if argv == ["pre"]:
        return hook(sys.stdin, pre_answer)
    if argv == ["stop"]:
        return hook(sys.stdin, stop_answer)
    if len(argv) == 3 and argv[:2] == ["verify", "--file"]:
        reason = verify(argv[2])
        verdict: dict[str, object] = {"file": argv[2], "holds": reason is None,
                                      "refused": reason}
        print(json.dumps(verdict))
        return 0 if reason is None else 1
    print(f"unrecognised argument(s): {' '.join(argv)}\n\n{__doc__}")
    return 2


# ---- The suite. Each case is held by a check that is first shown a planted violation. ----


def tools_widened(text: str) -> list[str]:
    """Every writing tool an agent definition's tool list names."""
    import _frontmatter as agent_files  # noqa: PLC0415

    named = agent_files.tools_of(agent_files.frontmatter(text)) or []
    return [tool for tool in named if tool in WRITING_TOOLS]


def carrier_routes(text: str) -> list[str]:
    """What the hook file fails to route to this script: the hand-back call and the stop."""
    import config as reader  # noqa: PLC0415

    loaded: object = json.loads(text)
    registered = reader.as_block(reader.as_block(reader.as_value(loaded)).get("hooks"))
    problems: list[str] = []
    for event, verb, matcher in (("PreToolUse", "pre", TOOL), ("SubagentStop", "stop", None)):
        found = False
        for entry in reader.as_blocks(registered.get(event)):
            if matcher is not None and entry.get("matcher") != matcher:
                continue
            for arm in reader.as_blocks(entry.get("hooks")):
                args = reader.as_texts(arm.get("args"))
                if any(part.endswith("/handback.py") for part in args) and verb in args:
                    found = True
        if not found:
            problems.append(f"no `{event}` handler calls `handback.py {verb}`")
    return problems


def _read_json(path: str) -> object:
    loaded: object = json.loads(Path(path).read_text(encoding="utf-8"))
    return loaded


def _critic_report() -> Block:
    return {"format": 1, "use": "diff", "head": "a" * 40, "findings": [
        {"id": "f1", "claim": "The hook drops the reading where the file is torn.",
         "where": "x.py:1", "firing": True, "probe": {"command": "true", "expect_exit": 0}},
        {"id": "f2", "claim": "A second claim the reply must not carry.", "where": "x.py:2",
         "firing": False, "dormancy": "rare", "probe": {"command": "true", "expect_exit": 1}}]}


def self_test() -> int:  # noqa: PLR0915 -- one assertion per rule, read top to bottom
    import config as reader  # noqa: PLC0415
    import window  # noqa: PLC0415 -- the one scan for a size written in a script

    failures = 0

    def check(label: str, held: bool, why: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'} {label}" + ("" if held else f" -- {why}"))
        if not held:
            failures += 1

    home = tempfile.mkdtemp()

    def store(_cwd: str | None) -> tuple[str, str]:
        return home, "repo"

    def unbounded(_cwd: str | None) -> int | None:
        return None

    report = _critic_report()
    message = "Here are my findings:\n" + json.dumps(report)

    def payload(agent: str, text: str = message) -> Block:
        return {"hook_event_name": "PreToolUse", "tool_name": TOOL, "agent_id": agent,
                "agent_type": "mjolnir:critic", "cwd": "/nowhere",
                "tool_input": {"message": text}}

    print("planted violations:")
    check("⛔ a reply that passes the report through is caught",
          reply_carries_report(message, report))
    def by_type(agent_type: str, _agent: str) -> str:
        # The planted path: keyed on the agent type, which parallel dispatches share.
        return os.path.join(home, SUBDIR, f"{agent_type}.json")

    check("a path keyed on the agent type, shared by parallel dispatches, is caught",
          by_type("mjolnir:critic", "a1") == by_type("mjolnir:critic", "a2")
          and kept_path(home, "repo", "a1") != kept_path(home, "repo", "a2"))
    widened = "---\nname: critic\ntools: Read, Grep, Write\n---\nbody\n"
    check("a critic definition widened with a writing tool is caught",
          tools_widened(widened) == ["Write"], repr(tools_widened(widened)))
    planted_size = "def f(text):\n    return text[:20000]\n"
    check("⛔ a size written as the reply's bound is caught",
          window.sizes_written(planted_size) == ["line 2: 20000"])
    tampered_path, _ = keep(home, "repo", "tamper", "mjolnir:critic", report)
    findings = reader.as_blocks(report.get("findings"))
    reworded: list[reader.Value] = [{**findings[0], "claim": "reworded by the session"},
                                    *findings[1:]]
    tampered: Block = {**report, "findings": reworded}
    Path(tampered_path).write_text(json.dumps(tampered), encoding="utf-8")
    check("⛔ a kept report edited after the hand-back is refused, naming the digest",
          "digest" in str(verify(tampered_path)), repr(verify(tampered_path)))

    print("\nthe rule, held:")
    answered = pre_answer(payload("ag1"), store=store, limit=unbounded)
    inner = reader.as_block(answered.get("hookSpecificOutput"))
    replaced = str(reader.as_block(inner.get("updatedInput")).get("message"))
    kept = kept_named(replaced)
    check("⛔ a hand-back carrying the report is replaced by its kept path, digest and counts",
          inner.get("permissionDecision") == "allow" and kept is not None
          and "digest: " in replaced and "findings: 2, firing: 1" in replaced, replaced)
    check("⛔ and the replaced message carries no finding's text and no document",
          not reply_carries_report(replaced, report), replaced)
    check("the kept file is the report, and answers its recorded digest",
          kept is not None and verify(kept) is None
          and _read_json(str(kept)) == report)
    reproduced: list[reader.Value] = [{**findings[0], "reproduction": {"exit": 0}},
                                      *findings[1:]]
    added: Block = {**report, "agent": "ag1", "findings": reproduced}
    Path(str(kept)).write_text(json.dumps(added), encoding="utf-8")
    check("what the role adds afterwards (a reproduction, the agent) leaves it valid",
          verify(str(kept)) is None, repr(verify(str(kept))))
    second = pre_answer(payload("ag2"), store=store, limit=unbounded)
    other = kept_named(reader.as_block(reader.as_block(second.get("hookSpecificOutput"))
                                       .get("updatedInput")).get("message"))
    check("⛔ two dispatches in parallel keep two files", other is not None and other != kept)
    check("a hand-back carrying no report passes untouched",
          pre_answer(payload("ag3", "Nothing found worth a document."), store=store,
                     limit=unbounded) == {})
    check("another agent's hand-back is not this hook's",
          pre_answer({**payload("ag4"), "agent_type": "Explore"}, store=store,
                     limit=unbounded) == {})
    one_finding: dict[str, object] = {"what": "a fact", "where": "a.py:1"}
    worker_findings: dict[str, object] = {"worker": "w1", "findings": [one_finding],
                                          "unestablished": [], "outside": []}
    planned: Block = {"worker": "planner", "findings": [], "unestablished": [], "outside": [],
                      "corrections": [{"old": "a", "new": "b", "where": "c", "changes": "fact"}],
                      "choices": [{"id": "d1", "choice": "a", "taken": "b"}]}
    check("the reply counts the corrections a planner reported, where its report has the list",
          "corrections: 1" in reply_lines("p", "d", planned, None)
          and "corrections" not in reply_lines("p", "d", {"worker": "w1", "findings": []}, None))
    check("and the choices it took without asking",
          "choices: 1" in reply_lines("p", "d", planned, None)
          and "choices" not in reply_lines("p", "d", {"worker": "w1", "findings": []}, None))
    stop: Block = {"hook_event_name": "SubagentStop", "agent_id": "ag5",
                   "agent_type": "mjolnir:researcher", "cwd": "/nowhere",
                   "stop_hook_active": False,
                   "last_assistant_message": json.dumps(worker_findings)}
    blocked = stop_answer(stop, store=store, limit=unbounded)
    check("⛔ outside auto mode, a final message carrying the report is kept and the stop blocked "
          "once with the lines to end on",
          blocked.get("decision") == "block" and "kept: " in str(blocked.get("reason"))
          and "worker: w1" in str(blocked.get("reason")), repr(blocked))
    check("⛔ a stop after the hand-back arm already kept this dispatch's report is not blocked",
          stop_answer({**stop, "agent_id": "ag1", "agent_type": "mjolnir:critic",
                       "last_assistant_message": message}, store=store, limit=unbounded) == {})
    braced = "Each probe is a {command, expect_exit} pair.\n" + json.dumps(report)
    check("⛔ a brace in the prose before the document does not hide it",
          document_in(braced) == report)
    tight = reply_lines("/s/k.json", "d" * 64, report, 5)
    check("a bound shorter than the path is still held", len(tight) <= 5, repr(tight))
    check("and a stop already continued is never blocked again",
          stop_answer({**stop, "stop_hook_active": True}, store=store, limit=unbounded) == {})
    cut = reply_lines("/s/k.json", "d" * 64, report, 100)
    check("a project's stated result limit cuts the reply to the path and the digest",
          cut == f"kept: /s/k.json\ndigest: {'d' * 64}", cut)
    with_key = os.path.join(home, SUBDIR, "repo", "ag1.json")
    check("the store keeps reports under its own directory, keyed on the agent id",
          kept == with_key, repr(kept))
    for name in ("critic", "planner", "researcher", "web-reader"):
        text = (AGENTS / f"{name}.md").read_text(encoding="utf-8")
        check(f"the {name} definition holds no writing tool", tools_widened(text) == [],
              repr(tools_widened(text)))
    problems = carrier_routes(CARRIER.read_text(encoding="utf-8"))
    check("the hook file routes the hand-back call and the stop to this script", not problems,
          "; ".join(problems))
    own = window.outside_the_suite(Path(__file__).read_text(encoding="utf-8"))
    check("⛔ the script writes no size of its own, outside the suite",
          window.sizes_written(own) == [], repr(window.sizes_written(own)))
    out = io.StringIO()
    hook(io.StringIO(json.dumps(payload("ag6"))),
         lambda given: pre_answer(given, store=store, limit=unbounded), out)
    check("the hook prints one JSON answer", "updatedInput" in out.getvalue(), out.getvalue())
    print()
    if failures:
        print(f"{failures} check(s) failed.")
        return 1
    print("All checks held.")
    return 0


# ---- End of the suite. ----


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
