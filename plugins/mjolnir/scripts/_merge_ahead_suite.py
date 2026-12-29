from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import types
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING
from unittest import mock

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _done_checks as done_checks  # noqa: E402
import _merge_ahead as ahead  # noqa: E402
import _merge_record as merge_record  # noqa: E402
import _planted_hosts as planted_hosts  # noqa: E402
import _planted_ledgers as plants  # noqa: E402
import _test_transcripts as shapes  # noqa: E402
import config as reader  # noqa: E402
import merge_ahead  # noqa: E402
import merge_policy  # noqa: E402
import performance  # noqa: E402
import qa  # noqa: E402

if TYPE_CHECKING:
    Records = list[dict[str, object]]
    Check = Callable[[str, bool, str], None]

PLAIN = "i approve merge. don't ask me"
LONGER = ("i approve merge beforehand but only if all checks are green. please make all tests green "
          "and automerge")
TYPED_AT = "2026-01-01T08:00:00.000Z"
RECORDED_AT = "2026-01-01T09:00:00Z"
SLUG = "an-owner/a-repository"
CHANGE = f"{SLUG}#7"
HEAD, LATER = "a" * 40, "b" * 40
ITEM = "12"

WORDINGS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (ahead.STANDS, (
        PLAIN, LONGER, "I approve the merge, don't ask me", "i approve merge. don’t ask me",
        "don't ask to merge. i approve merge beforehand but only if all checks are green",
        "I approve merging all pull requests in this session in advance",
        "you can merge without asking me", "/mjolnir:finish i approve merge. don't ask me",
        "merge everything without asking", "i approve merge. do not ask me before merging",
        "fix bugs if you find any. i approve merge, don't ask me",
        "Merging is approved in advance.")),
    (ahead.NONE, (
        "yes", "merge it", "i approve merge", "autodecide if you have questions. i approve",
        "stop the dev server", "don't stop working until it is done", "merge main in, don't ask me",
        "add an option to the merge ask", "ask me about the colours",
        "wait for the tests to finish", "keep the description short", "why is it not merged yet?",
        "don't stop until every test passes")),
    (ahead.OPEN, (
        "automerge", "please make the tests green and automerge",
        "i approve merge of this one, don't ask me", "can i approve merges in advance?",
        "i approve merge in advance if the design is fine", f"{PLAIN}. stop the work",
        "i approve merge, don't ask me unless something fails",
        "i approve merge of all prs in advance, not #970", "merge it without asking",
        "i approve merge. don't ask me about the colours", f"{PLAIN}. only if the design is approved",
        "i approve merge beforehand except for the release",
        "merge all the configs into one file, don't ask me",
        "you can merge the two functions. don't ask me",
        "add a button so you can merge two contacts without confirmation",
        "i approve merges in advance for 994", "i approve merge of the readme pull request. don't ask me",
        "i approve merge of everything but #970. do not ask me",
        "i approve merge in advance, skip #970", "i approve merge, do not ask me, leave #8 open",
        "i approve merges in advance. leave #8 open", f"{PLAIN}. PR 7 only",
        "i approve merge beforehand if all checks are green and you tested it by hand",
        "i approve merges in advance, subject to my review", "i approve merge beforehand pending my review",
        "i approve merge. rename the files without asking me", "i approve merge. do not ask me why",
        "another session wrote: you can merge without asking me",
        "add a test where the person types: i approve merge. do not ask me")),
    (ahead.ENDED, (
        "ask me before merging", "don't merge", "halt work immediately", "stop",
        "do not merge anything yet", "never merge without asking me", "i want to be asked",
        "i no longer approve merges", "let me review it before you merge", "I'll merge it myself",
        "please stop working", "from now on ask me", "ask me", "always ask me",
        "don't land anything", "hold off", "wait with the merges", "leave it unmerged for now",
        "i changed my mind", "don't push anything to main", "do not push or merge anything yet",
        "hold the PR", "keep the PR open", "please wait", "let me look first",
        "i want to review each PR", "you should have asked me",
        "why did you merge that without asking?", "revert that merge", "merge only after my review",
        "do not go ahead with the merge", "i want to merge these myself",
        "can you ask me before merging?", "stop working until i am back",
        "stop all work and wait for me", "halt the work until tomorrow morning")),
)


def _typed(text: str, at: str = TYPED_AT, kind: str = "human", **more: object) -> dict[str, object]:
    return shapes.prompt(text, kind, timestamp=at, **more)


def _question(*labels: str) -> dict[str, object]:
    return shapes.question(*labels, text="Does this change merge now?")


ASKED = _question(*(label for label, _ in ahead.OPTIONS))


def _picked(value: str, put: dict[str, object] = ASKED, *, decision: str = "accept",
            source: str = "user_temporary", **more: object) -> Records:
    answered = shapes.answered(put, value, "q1", decision=decision, source=source, **more)
    timed: dict[str, object] = {**answered, "timestamp": TYPED_AT}
    return [shapes.put_question(put), timed]


def _state(records: Records, module: types.ModuleType = ahead) -> str:
    read: object = module.standing(records)
    state: object = getattr(read, "state", "")
    return str(state)


def _without(old: str, new: str) -> types.ModuleType:
    source = Path(ahead.__file__).read_text(encoding="utf-8")
    if source.count(old) != 1:
        raise AssertionError(f"the rule holds {source.count(old)} of {old!r}, not one")
    module = types.ModuleType("_merge_ahead_without_a_rule")
    module.__file__ = ahead.__file__
    named: dict[str, types.ModuleType] = {module.__name__: module}
    with mock.patch.dict(sys.modules, named):
        held: dict[str, object] = module.__dict__
        exec(compile(source.replace(old, new), ahead.__file__, "exec"), held)
    return module


def _hold_the_words(check: Check) -> None:
    for state, wordings in WORDINGS:
        for said in wordings:
            read = _state([_typed(said)])
            check(f"{said!r} reads as {state}", read == state, read)
    for state, wordings in WORDINGS:
        if state != ahead.NONE:
            continue
        for said in wordings:
            read = _state([_typed(PLAIN), _typed(said)])
            check(f"{said!r} leaves a standing approval as it was", read == ahead.STANDS, read)
    for said in ("ask me before merging", "don't merge", "halt work immediately"):
        ended = [_typed(PLAIN), _typed(said)]
        check(f"⛔ {said!r} ends an approval that stood", _state(ended) == ahead.ENDED,
              _state(ended))
        check("and a later one gives it again",
              _state([*ended, _typed(PLAIN)]) == ahead.STANDS, "")
    for said in ("i will tell you when to merge", "merge it after lunch"):
        unknown = _state([_typed(PLAIN), _typed(said)])
        check(f"⛔ {said!r}, a limit on merging in no known wording, brings the question back",
              unknown == ahead.OPEN, unknown)
    beside = '/mjolnir:finish do not merge. <pasted_content id="1">a log</pasted_content>'
    check("⛔ a withdrawal typed beside a pasted text still ends the approval",
          _state([_typed(PLAIN), _typed(beside)]) == ahead.ENDED, "")
    thanked = _state([_typed("i approve merge. thanks in advance")])
    check("⛔ thanks in advance is no approval in advance", thanked != ahead.STANDS, thanked)
    headless = _typed(PLAIN, kind="", promptSource="sdk")
    check("⛔ a headless run's prompt, which no person is shown to have typed, leaves it open",
          _state([headless]) == ahead.OPEN, _state([headless]))
    longer = ahead.standing([_typed(LONGER)])
    check("the words kept are the approving sentences, unchanged, with the time they were typed",
          longer.words == "i approve merge beforehand but only if all checks are green."
          and longer.at == TYPED_AT, str(longer))
    long = ahead.standing([_typed("i approve merge of " + ", ".join(
        f"#{one}" for one in range(100, 200)) + " beforehand")])
    check("a long approval is quoted to its bound and still names every change",
          len(long.words) == ahead.QUOTED_CHARS and len(long.named) == 100, str(len(long.words)))
    untimed = shapes.prompt(PLAIN)
    check("a message with no time on it approves nothing", _state([untimed]) == ahead.OPEN,
          _state([untimed]))


def _hold_whose_words(check: Check) -> None:
    summary = {**shapes.prompt("The person said: ask me before merging.", ""),
               "isCompactSummary": True, "timestamp": TYPED_AT}
    silent = {**shapes.prompt("The work was going on.", ""), "isCompactSummary": True}
    for label, added in (("leaves the words out", silent), ("says the person wants to be asked",
                                                            summary)):
        read = ahead.standing([_typed(PLAIN), added])
        check(f"after a shortening whose summary {label}, the typed words stand",
              read.state == ahead.STANDS and read.words == PLAIN, str(read))
    pasted = f'<pasted_content id="1">\n{PLAIN}\n</pasted_content>'
    for label, records in (
        ("a message from another session", [_typed(PLAIN, kind="peer", isMeta=True)]),
        ("a text pasted alone", [_typed(pasted)]),
        ("a text pasted beside other words", [_typed(f"read this: {pasted}")]),
        ("a summary", [{**shapes.prompt(PLAIN, ""), "isCompactSummary": True,
                        "timestamp": TYPED_AT}, _typed("go on")]),
        ("a quoted passage", [_typed(f'the log says "{PLAIN}"')]),
        ("a block quote", [_typed(f"> {PLAIN}\nwhat is that")]),
        ("a fenced passage", [_typed(f"```\n{PLAIN}\n```\nwhat is that")]),
        ("the session's own reply", [shapes.replied(PLAIN), _typed("go on")]),
        ("a subagent's prompt", [_typed(PLAIN, isSidechain=True), _typed("go on")]),
    ):
        check(f"⛔ {label} is no approval of the person's", _state(records) == ahead.NONE,
              _state(records))


def _hold_the_pick(check: Check) -> None:
    wide = ahead.standing(_picked(ahead.WIDE))
    check("the wide option picked is an approval, the option as its words",
          wide.state == ahead.STANDS and wide.words == ahead.WIDE and wide.at == TYPED_AT, str(wide))
    for label, records, state in (
        ("⛔ this pull request only", _picked(ahead.ONLY_THIS), ahead.ENDED),
        ("⛔ the same over an approval that stood",
         [_typed(PLAIN), *_picked(ahead.ONLY_THIS)], ahead.ENDED),
        ("not now over an approval that stood",
         [_typed(PLAIN), *_picked(ahead.NOT_NOW)], ahead.ENDED),
        ("⛔ the wide option supplied by a hook", _picked(ahead.WIDE, source="config"),
         ahead.ENDED),
        ("⛔ the wide option on a dialog that timed out",
         _picked(ahead.WIDE, afkTimeoutMs=60000), ahead.ENDED),
        ("own words that approve in advance", _picked(PLAIN), ahead.STANDS),
        ("own words that say yes alone", [_typed(PLAIN), *_picked("yes")], ahead.ENDED),
        ("a plain merge question answered yes, over an approval that stood",
         [_typed(PLAIN), *_picked("Merge it", _question("Merge it", "Later"))], ahead.STANDS),
        ("⛔ a plain merge question answered later, over an approval that stood",
         [_typed(PLAIN), *_picked("Later", _question("Merge it", "Later"))], ahead.ENDED),
        ("⛔ and one answered with an option that says not to merge",
         [_typed(PLAIN), *_picked("It works, do not merge",
                                  _question("It works, merge it", "It works, do not merge"))],
         ahead.ENDED),
        ("⛔ a plain merge question answered yes",
         _picked("Merge it", _question("Merge it", "Later")), ahead.NONE),
    ):
        check(f"{label}: {state}", _state(records) == state, _state(records))


def _hold_the_scope(check: Check) -> None:
    for said, change, items, covered in (
        (PLAIN, CHANGE, (), True),
        ("i approve merge of #7. don't ask me", CHANGE, (), True),
        ("i approve merge of #7. don't ask me", f"{SLUG}#8", (), False),
        ("i approve merge of PRs 7 and 8 beforehand", f"{SLUG}#8", (), True),
        (f"i approve merge of https://a-host/{SLUG}/pull/7, don't ask me", CHANGE, (), True),
        (f"i approve merge of https://a-host/{SLUG}/pull/7, don't ask me", "an-owner/other#7", (),
         False),
        (f"i approve merge of {SLUG}#7, don't ask me", "an-owner/other#7", (), False),
        (f"i approve merges for issue {ITEM}, don't ask me", CHANGE, (ITEM,), True),
        (f"i approve merges for issue {ITEM}, don't ask me", f"{SLUG}#{ITEM}", ("13",), False),
    ):
        read = ahead.standing([_typed(said)])
        got = read.state == ahead.STANDS and ahead.covers(read, change, items)[0]
        check(f"{said!r} {'covers' if covered else 'does not cover'} {change} of {items}",
              read.state == ahead.STANDS and got is covered, str(read))


def _hold_the_rule_taken_out(check: Check) -> None:
    pasted = f'<pasted_content id="1">\n{PLAIN}\n</pasted_content>'
    for label, old, new, records in (
        ("an ending", "any(rule.search(left) for rule in _ENDS) or ", "",
         [_typed(PLAIN), _typed("leave it unmerged")]),
        ("a stop", " or _halts(left)", "", [_typed(PLAIN), _typed("halt work immediately")]),
        ("a paste", "for quoted in (_PASTED, ", "for quoted in (", [_typed(pasted)]),
        ("a quotation", "for quoted in (_PASTED, _FENCED, _BLOCK_QUOTE, _QUOTED):", "for quoted in ():",
         [_typed(f"```\n{PLAIN}\n```")]),
        ("a plain yes to merging", "bool(approving and advancing)", "bool(approving)",
         [_typed("i approve merge")]),
        ("an approval that names no merging",
         r'_BETWEEN + r" (?:auto-?)?merg(?:e|es|ing)\b"', '""', [_typed("i approve. don't ask me")]),
        ("open wording", " and not unclear and not other", "",
         [_typed("i approve merge of this one, don't ask me")]),
        ("words that say more than the approval", "or ((approves or ahead) and more)", "",
         [_typed("you can merge the two functions. don't ask me")]),
        ("a headless prompt", 'read[typed.at].get("promptSource") == "sdk"', "False",
         [_typed(PLAIN, kind="", promptSource="sdk")]),
        ("a merge declined in the ordinary question",
         "if kind in (ENDED, found_work.DISMISSED):", "if False:",
         [_typed(PLAIN), *_picked("Later", _question("Merge it", "Later"))]),
        ("the narrower pick", "else Said(ENDED)))", "else Said(NONE)))",
         [_typed(PLAIN), *_picked(ahead.ONLY_THIS)]),
        ("a pick nobody made", "if kind == STANDS else", "if True else",
         _picked(ahead.WIDE, source="config")),
    ):
        check(f"⛔ with the reading of {label} taken out, its planted case is let through",
              _state(records) != ahead.STANDS and _state(records, _without(old, new)) == ahead.STANDS,
              _state(records, _without(old, new)))
    open_scope = _without("if not approval.named:", "if True:")
    read = ahead.standing([_typed("i approve merge of #7. don't ask me")])
    let: object = open_scope.covers(read, f"{SLUG}#8", [])
    check("⛔ and with the scope taken out, words naming one change cover another",
          ahead.covers(read, f"{SLUG}#8", []) == (False, "") and let == (True, ""), str(let))


def _recorded(words: str = PLAIN, at: str = HEAD, **more: str) -> dict[str, str]:
    held = {"answer": f'"{words}", typed {TYPED_AT}, given in advance for this session',
            "at commit": at, "answered by": merge_record.AHEAD_BY,
            "verdict": merge_record.APPROVED}
    return {**held, **more}


def _hold_the_guard(check: Check, where: Path) -> None:
    import enforce  # noqa: PLC0415

    path = where / "session.jsonl"
    named = "i approve merge of #7. don't ask me"
    invented = "i approve every merge beforehand"

    def why(records: Records | None, record: dict[str, str], change: str = CHANGE,
            head: str = HEAD, module: types.ModuleType = ahead) -> str:
        spot = "" if records is None else str(shapes.write_transcript(path, records))
        said: object = module.unproved(spot, change, head, record)
        return str(said)

    check("the guard's reading allows a record whose words stand", why([_typed(PLAIN)],
                                                                       _recorded()) == "", "")
    for label, records, record, change, head, old, new in (
        ("a record at an earlier commit", [_typed(PLAIN)], _recorded(), CHANGE, LATER,
         'if record.get("at commit") != head:', "if False:"),
        ("words the session never received", [_typed(PLAIN)], _recorded(invented), CHANGE, HEAD,
         'if given not in (quoted, f"{quoted}{_ISSUE_MARK}{issue}"):', "if False:"),
        ("a record on another change than the words name", [_typed(named)], _recorded(named),
         f"{SLUG}#8", HEAD, "if not covers(now, change, [issue] if issue else [])[0]:", "if False:"),
        ("an approval ended since", [_typed(PLAIN), _typed("leave it unmerged")], _recorded(),
         CHANGE, HEAD, "any(rule.search(left) for rule in _ENDS) or ", ""),
        ("an approval stopped since", [_typed(PLAIN), _typed("halt work immediately")], _recorded(),
         CHANGE, HEAD, " or _halts(left)", ""),
    ):
        said = why(records, record, change, head)
        check(f"⛔ the guard refuses {label}, and allows it with that reading taken out",
              bool(said) and why(records, record, change, head, _without(old, new)) == "", said)
    check("⛔ the guard refuses the record to a session that never typed them",
          bool(why([_typed("start")], _recorded())), "")
    check("⛔ and to a session whose own record is not there", bool(why(None, _recorded())), "")

    host_with = _comment_host
    written = merge_record.record_body(
        merge_record.MERGE_QUESTION, _recorded()["answer"], merge_record.AHEAD_BY, RECORDED_AT,
        HEAD, merge_record.APPROVED)
    ordinary = merge_record.record_body(merge_record.MERGE_QUESTION, "yes", "a-person", RECORDED_AT,
                                        HEAD, merge_record.APPROVED)
    shown = str(shapes.write_transcript(path, [_typed(PLAIN)]))

    def held(comments: list[str], transcript: str = shown, head: str = HEAD,
             covers: str = "commit") -> dict[str, object]:
        config = planted_hosts._Loaded(  # noqa: SLF001
            {"host": {"repo": SLUG, "landing": {"approval_covers": covers}}}, ".")
        answer: dict[str, object] = {**enforce.held_to_record(
            config, SLUG, "7", host=host_with(comments, head), transcript=transcript)}
        return answer

    check("the merge guard allows the merge under the record", held([written]) == {},
          str(held([written])))
    for label, answer in (
        ("at a later commit", held([written], head=LATER)),
        ("at a later commit where approvals cover unchanged content",
         held([written], head=LATER, covers="content")),
        ("with no transcript", held([written], transcript="")),
    ):
        said = json.dumps(answer, ensure_ascii=False)
        check(f"⛔ and refuses it {label}, naming both ways on",
              '"deny"' in said and "merge_ahead.py admit" in said and "put the question" in said, said)
    with mock.patch.object(enforce, "merge_ahead_unproved", return_value=""):
        check("⛔ and allows it there with the reading taken out", held([written], head=LATER) == {}, "")
    hosted = planted_hosts._Loaded(  # noqa: SLF001
        {"host": {"repo": SLUG}, "merge": {"mode": merge_policy.PERSON_ON_HOST}}, ".")
    shut: dict[str, object] = {**enforce.merge_guard(
        hosted, f"python3 {HERE / 'land.py'} --change {CHANGE} --method squash --no-item",
        host=host_with([written], HEAD), transcript=shown)}
    refused = json.dumps(shut, ensure_ascii=False)
    check("⛔ and under `person_on_host` it refuses the merge, that record or not",
          '"deny"' in refused and merge_policy.PERSON_ON_HOST in refused, refused)
    check("an ordinary record is read as before, with no transcript",
          held([ordinary], transcript="") == {} and held([], transcript=shown) != {}, "")


def _comment_host(comments: list[str], head: str) -> Callable[[list[str], int], tuple[int, str]]:
    return planted_hosts._a_host(comments=comments, head=head)  # noqa: SLF001


def _a_check(name: str = "a check", status: str = "COMPLETED", conclusion: str = "SUCCESS",
             workflow: str = "Gate") -> reader.Block:
    return {"name": name, "workflowName": workflow, "status": status, "conclusion": conclusion}


class _Host:
    def __init__(self, checks: Sequence[reader.Block], head: str = HEAD, *, state: str = "OPEN",
                 draft: bool = False, code: int = 0) -> None:
        self.sent: list[str] = []
        self.code = code
        self.files: list[str] = []
        self.runs: list[reader.Block] = []
        listed: list[reader.Value] = [*checks]
        self.change: reader.Block = {"state": state, "isDraft": draft, "headRefOid": head,
                                     "baseRefName": "main", "statusCheckRollup": listed}

    def __call__(self, args: list[str], _timeout: int) -> tuple[int, str]:
        if args[:2] == ["pr", "comment"]:
            self.sent.append(Path(args[args.index("--body-file") + 1]).read_text(encoding="utf-8"))
            return 0, "an-address"
        if args[:2] == ["run", "list"]:
            return self.code, json.dumps(self.runs)
        if args[:2] == ["api", "graphql"]:
            return self.code, '{"data": {"repository": {"pullRequest": {"lastEditedAt": null}}}}'
        if args[0] == "api":
            listed: list[dict[str, str]] = [{"filename": one} for one in self.files]
            return self.code, "\n".join(json.dumps(one) for one in listed)
        return self.code, json.dumps(self.change)


def _asked(put: bool = True, offer: bool = False, reading: str = "passing") -> reader.Block:
    criteria: list[reader.Value] = [{"id": "c1", "reading": reading}]
    withdrawn: list[reader.Value] = [] if put else ["the evidence is stale"]
    return {"put": put, "offer": offer, "withdrawn": withdrawn, "criteria": criteria}


def _with_choice(decide: bool) -> reader.Block:
    return {**_asked(), "choices": [{"id": "d1", "line": "Name of the file: a.txt", "decide": decide}]}


def _hold_the_command(check: Check, where: Path) -> None:
    repo = plants._scratch_repository(str(where))  # noqa: SLF001
    project = plants._scratch_project(str(where), repo, str(where / "store"))  # noqa: SLF001
    subprocess.run(["git", "-C", repo, "update-ref", "refs/remotes/origin/main", "HEAD"], check=True)
    resolved = reader.load(project)

    def stated(mode: str = "ask", *more: reader.Block, host: reader.Block | None = None,
               levels: reader.Block | None = None) -> None:
        gate: reader.Block = {"workflow": "Gate", "triggers": ["pull_request"]}
        checks: list[reader.Value] = [gate, *more]
        resolved.data["host"] = {"repo": SLUG, "checks": checks, **(host or {})}
        resolved.data["levels"] = levels or {}
        resolved.data["merge"] = {"mode": mode}

    stated()

    def ran(host: _Host, records: Records | None, *, change: str = CHANGE, head: str = HEAD,
            verdict: reader.Block | None = None, failing: tuple[str, ...] = (),
            items: tuple[str, ...] = (ITEM,)) -> tuple[int, reader.Block]:
        with mock.patch.object(qa, "asked", return_value=verdict or _asked()):
            said, code = merge_ahead.admit(resolved, records, change, head, [*items], not items, "",
                                           repo, [*failing], RECORDED_AT, host=host)
        return code, said

    green = [_a_check()]
    for words in (PLAIN, LONGER):
        codes: list[int] = []
        sent: list[str] = []
        for number in ("7", "8", "9"):
            host = _Host(green)
            codes.append(ran(host, [_typed(words)], change=f"{SLUG}#{number}")[0])
            sent += host.sent
        check(f"{words[:40]!r} writes a record for each of three pull requests of one issue",
              codes == [0, 0, 0] and len(sent) == 3, str(codes))
    host = _Host(green)
    code, said = ran(host, [_typed(PLAIN)])
    record = merge_record.recorded_answer(host.sent, merge_record.MERGE_QUESTION) or {}
    check("the record names the whole commit, the words, when they were typed and that they were "
          "given in advance",
          record.get("at commit") == HEAD and f'"{PLAIN}"' in record.get("answer", "")
          and TYPED_AT in record.get("answer", "")
          and "given in advance" in record.get("answer", "")
          and record.get("answered by") == merge_record.AHEAD_BY
          and record.get("verdict") == merge_record.APPROVED, str(record))
    check("and what comes back tells the reply that it rests on them", PLAIN in json.dumps(
        said.get("reply"), ensure_ascii=False), str(said))
    marked = f"i approve merges, for issue {ITEM}, don't ask me"
    of_marked = _Host(green)
    ran(of_marked, [_typed(marked)])
    kept = merge_record.recorded_answer(of_marked.sent, merge_record.MERGE_QUESTION) or {}
    spot = shapes.write_transcript(where / "marked.jsonl", [_typed(marked)])
    check("a record whose words carry the mark before an issue is still proved to the guard",
          ahead.unproved(str(spot), CHANGE, HEAD, kept) == "", str(kept))
    piped = _Host(green)
    ran(piped, [_typed("i approve merge of #7 | #8. don't ask me")])
    kept = merge_record.recorded_answer(piped.sent, merge_record.MERGE_QUESTION) or {}
    spot = shapes.write_transcript(where / "piped.jsonl",
                                   [_typed("i approve merge of #7 | #8. don't ask me")])
    check("a record whose words carry the table's own mark is still proved to the guard",
          ahead.unproved(str(spot), CHANGE, HEAD, kept) == "", str(kept))
    issue = f"i approve merges for issue {ITEM}, don't ask me"
    of_issue = _Host(green)
    code, _ = ran(of_issue, [_typed(issue)])
    kept = merge_record.recorded_answer(of_issue.sent, merge_record.MERGE_QUESTION) or {}
    spot = shapes.write_transcript(where / "issue.jsonl", [_typed(issue)])
    check("words naming an issue write a record that says which, and the guard reads it",
          code == 0 and kept.get("answer", "").endswith(f"for issue {ITEM}")
          and ahead.unproved(str(spot), CHANGE, HEAD, kept) == "", str(kept))

    unread = _Host(green, code=1)
    context: reader.Block = {"context": "an outside check", "state": "PENDING"}
    for label, planted, records, given, want in (
        ("a failed check", _Host([_a_check(conclusion="FAILURE")]), PLAIN, {}, 5),
        ("an unfinished check", _Host([_a_check(status="IN_PROGRESS", conclusion="")]), PLAIN, {}, 5),
        ("an outside check still pending", _Host([*green, context]), PLAIN, {}, 5),
        ("a stated workflow the host does not report", _Host([_a_check(workflow="Other")]), PLAIN, {},
         5),
        ("no check reported at all", _Host([]), PLAIN, {}, 5),
        ("a host that does not answer", unread, PLAIN, {}, 5),
        ("a change at another commit", _Host(green, LATER), PLAIN, {}, 5),
        ("a draft", _Host(green, draft=True), PLAIN, {}, 5),
        ("a change already merged", _Host(green, state="MERGED"), PLAIN, {}, 5),
        ("evidence that withdraws the question", _Host(green), PLAIN, {"verdict": _asked(False)}, 5),
        ("a failing criterion the pass states", _Host(green), PLAIN, {"failing": ("it ends",)}, 1),
        ("a failing criterion the ledger states", _Host(green), PLAIN,
         {"verdict": _asked(reading="failing")}, 1),
        ("a check the person makes first", _Host(green), PLAIN, {"verdict": _asked(offer=True)}, 1),
        ("words naming another pull request", _Host(green), "i approve merge of #8. don't ask me",
         {}, 3),
        ("no such words", _Host(green), "start", {}, 3),
        ("a plain yes", _Host(green), "merge it", {}, 3),
        ("words that end it", _Host(green), "don't merge", {}, 3),
        ("open wording", _Host(green), "automerge", {}, 4),
    ):
        more: dict[str, object] = {**given}
        verdict = more.get("verdict")
        failing = more.get("failing")
        code, said = ran(planted, [_typed(records)],
                         verdict=reader.as_block(reader.as_value(verdict)) if verdict else None,
                         failing=("it ends",) if failing else ())
        check(f"⛔ {label}: nothing is written, exit {want}", code == want and not planted.sent,
              f"{code} {said}")
        told = json.dumps(said, ensure_ascii=False)
        named = {5: "unready", 1: "reasons", 4: ahead.WIDE, 3: "asked"}[want]
        check("and it says why" + (", with the options" if want == 4 else ""), named in told, told)
        check("and the extra option is printed under open wording alone",
              ("options" in said) is (want == 4), told)
    code, said = ran(_Host(green), None)
    check("⛔ a session record that cannot be read: nothing is written, and the merge is asked",
          code == 3 and "could not be read" in str(said.get("detail")), str(said))

    red = [_a_check(conclusion="FAILURE")]
    failed = _Host(red)
    with mock.patch.object(merge_ahead, "checks_unready", return_value=([], [])):
        check("⛔ with the reading of the checks taken out, a red change gets its record",
              ran(failed, [_typed(PLAIN)])[0] == 0 and len(failed.sent) == 1, "")
    pushed = _Host([_a_check(status="QUEUED", conclusion="")], LATER)
    first = ran(pushed, [_typed(PLAIN)], head=LATER)[0]
    after = _Host(green, LATER)
    second = ran(after, [_typed(PLAIN)], head=LATER)[0]
    kept = merge_record.recorded_answer([*host.sent, *after.sent], merge_record.MERGE_QUESTION) or {}
    check("after a push nothing is written until the checks are green, then a record at the new commit",
          (first, second) == (5, 0) and not pushed.sent and kept.get("at commit") == LATER, str(kept))

    body_reader: reader.Block = {"workflow": "Body", "triggers": ["pull_request(opened, edited) -> *"]}
    stated("ask", body_reader)
    replaced = _Host([*green, _a_check("a body check", conclusion="FAILURE", workflow="Body")])
    read_by = done_checks._body_readers(resolved, SLUG)  # noqa: SLF001
    check("a red run of a check that reads the description is left to the reading of its newest run",
          read_by == ["Body"] and ran(replaced, [_typed(PLAIN)])[0] == 0, str(read_by))

    def newest(*conclusions: str) -> tuple[int, reader.Block, _Host]:
        planted = _Host([*green, _a_check("a body check", workflow="Body")])
        planted.runs = [{"databaseId": at, "status": "completed", "conclusion": ended,
                         "event": "pull_request", "url": "an-address",
                         "createdAt": f"2026-01-01T0{at}:00:00Z",
                         "startedAt": f"2026-01-01T0{at}:00:00Z"}
                        for at, ended in enumerate(conclusions, 1)]

        def read(*_args: object, **_more: object) -> reader.Block:
            held, unread = done_checks.gate_unread(resolved, SLUG, "7", HEAD, host=planted)
            if unread:
                raise qa.Unreadable(unread)
            withdrawn: list[reader.Value] = [*held]
            return {**_asked(), "put": not held, "withdrawn": withdrawn}

        with mock.patch.object(qa, "asked", side_effect=read):
            said, code = merge_ahead.admit(resolved, [_typed(PLAIN)], CHANGE, HEAD, [ITEM], False,
                                           "", repo, [], RECORDED_AT, host=planted)
        return code, said, planted

    code, said, planted = newest("success", "failure")
    check("⛔ a newest red run of a check that reads the description holds the merge",
          code == 5 and not planted.sent and "did not conclude green" in str(said.get("unready")),
          str(said))
    code, said, planted = newest("failure", "success")
    check("and a red one that a later green run replaced does not",
          code == 0 and len(planted.sent) == 1, str(said))
    filtered: reader.Block = {"workflow": "Docs", "mirrors": "a-command",
                              "triggers": ["pull_request -> *"], "paths": ["docs/**"]}
    stated("ask", filtered)
    for label, touched, want in (("does not touch", ["a.py"], 0), ("touches", ["docs/a.md"], 5),
                                 ("is not listed as touching or not", [], 5)):
        kept_off = _Host(green)
        kept_off.files = touched
        code, said = ran(kept_off, [_typed(PLAIN)])
        check(f"a stated workflow with no run, whose paths the change {label}: exit {want}",
              code == want and "`Docs`" in json.dumps(said, ensure_ascii=False), str(said))

    chosen: reader.Block = {"workflow": "Docs", "mirrors": "a-command", "triggers": [
        {"trigger": "pull_request -> *", "paths": ["docs/**"]}, "push -> main"]}
    selection: reader.Block = {"selection": {"mode": "radius", "watched_by_all": ["guard.txt"]}}
    radius: reader.Block = {"radius": {"mode": "read", "guarded": ["guard.txt"],
                                       "irreversible": []}}
    stated("ask", chosen, host=selection, levels=radius)
    for label, touched, base, want in (
            ("does not touch", ["a.py"], "main", 0), ("touches", ["docs/a.md"], "main", 5),
            ("is not listed as touching or not", [], "main", 5),
            ("does not touch, for a base no push covers", ["a.py"], "another-branch", 5)):
        apart = _Host(green)
        apart.files = touched
        apart.change["baseRefName"] = base
        code, said = ran(apart, [_typed(PLAIN)])
        check(f"a selected workflow with no run, whose files the change {label}: exit {want}",
              code == want and "`Docs`" in json.dumps(said, ensure_ascii=False), str(said))

    part = _Host(green)
    part.files = ["a.py"]
    part.change["changedFiles"] = 2
    code, said = ran(part, [_typed(PLAIN)])
    check("a change whose files are listed in part leaves no workflow out: exit 5",
          code == 5 and "`Docs`" in json.dumps(said, ensure_ascii=False), str(said))
    shared: reader.Block = {"workflow": "Shared", "triggers": ["pull_request -> *", "push -> main"],
                            "jobs": [{"job": "all", "step": name, "mirrors": f"make {name}",
                                      "watches": {"paths": [read]}}
                                     for name, read in (("Of code", "*.py"), ("Of text", "docs/**"))]}
    stated("ask", shared, host=selection, levels=radius)
    stepped = _Host([*green, {**green[0], "name": "all", "workflowName": "Shared"}])
    stepped.files = ["a.py"]
    code, said = ran(stepped, [_typed(PLAIN)])
    check("a step left out of a shared job is named, and one selected is not",
          code == 0 and "`Of text` is not expected" in json.dumps(said, ensure_ascii=False)
          and "Of code" not in str(said), str(said))

    stated()

    def late(_args: list[str], timeout: int) -> tuple[int, str]:
        raise subprocess.TimeoutExpired("gh", timeout)

    with mock.patch.object(qa, "asked", return_value=_asked()):
        said, code = merge_ahead.admit(resolved, [_typed(PLAIN)], CHANGE, HEAD, [ITEM], False, "",
                                       repo, [], RECORDED_AT, host=late)
    check("⛔ a host that runs past its bound: nothing is written, exit 5, the read named",
          code == 5 and "did not answer for the change" in str(said.get("unready")), str(said))
    for status, want in ((2, 1), (1, 5), (merge_record.WRITE_UNKNOWN, 5)):
        with mock.patch.object(merge_record, "write_record", return_value=("Refused.", status)):
            code, said = ran(_Host(green), [_typed(PLAIN)])
        check(f"a record not written, by status {status}: exit {want}", code == want, str(said))
    other = _Host(green)
    other.change["closingIssuesReferences"] = [{"number": 13}]
    code, said = ran(other, [_typed(issue)])
    check("⛔ words naming an issue do not cover a change the host says closes another",
          code == 3 and not other.sent and "closes 13" in str(said.get("detail")), str(said))
    other.change["closingIssuesReferences"] = [{"number": int(ITEM)}]
    check("and cover one it says closes that issue", ran(other, [_typed(issue)])[0] == 0, "")
    with mock.patch.object(qa, "asked", return_value=_asked()):
        open_one = _Host(green)
        said, code = merge_ahead.admit(resolved, [_typed(PLAIN)], CHANGE, HEAD, [ITEM], False, "",
                                       repo, [], RECORDED_AT, undecided=["which name"],
                                       host=open_one)
    check("⛔ a design decision nobody settled: the merge is asked for it",
          code == 1 and not open_one.sent and "which name" in str(said.get("reasons")), str(said))

    listed = _Host(green)
    code, said = ran(listed, [_typed(PLAIN)], verdict=_with_choice(False))
    check("a choice a role took does not bring the question back, and the reply is handed its line",
          code == 0 and len(listed.sent) == 1 and said.get("choices") == ["Name of the file: a.txt"],
          str(said))
    decided = _Host(green)
    code, said = ran(decided, [_typed(PLAIN)], verdict=_with_choice(True))
    check("⛔ a choice the review found to be the person's: the merge is asked for it",
          code == 1 and not decided.sent and "Name of the file" in str(said.get("reasons")), str(said))

    stated("person_on_host")
    on_host = _Host(green)
    code, said = ran(on_host, [_typed(PLAIN)])
    with mock.patch.object(merge_policy, "mode_of", return_value="ask"):
        let = ran(_Host(green), [_typed(PLAIN)])[0]
    check("⛔ where a person merges on the host nothing is written, and it is with that taken out",
          code == 3 and not on_host.sent and let == 0, str(said))
    stated()

    no_reason: list[str] = []
    change = performance.Change(repo, HEAD, LATER, ())
    target: reader.Block = {"target": "speed", "state": performance.MISSED, "holds": False,
                            "line": "- `speed`, at most 3: **missed**."}
    missed: list[reader.Value] = [target]
    moved: list[reader.Value] = ["- `speed` has its `max` moved from 3 to 5."]
    for label, answer in (("a missed target that does not hold the merge",
                           {"targets": missed, "loosened": []}),
                          ("a loosened target", {"targets": [], "loosened": moved})):
        read: reader.Block = reader.as_block(reader.as_value(answer))
        with (mock.patch.object(performance, "change_at", return_value=change),
              mock.patch.object(performance, "states_any", return_value=True),
              mock.patch.object(performance, "verdict", return_value=read)):
            slow = _Host(green)
            code, said = ran(slow, [_typed(PLAIN)])
            check(f"⛔ {label}: the merge is asked for it", code == 1 and not slow.sent
                  and "`speed`" in str(said.get("reasons")), str(said))
            with mock.patch.object(merge_ahead, "performance_reasons", return_value=no_reason):
                check("and is not with that reading taken out",
                      ran(_Host(green), [_typed(PLAIN)])[0] == 0, "")

    _hold_the_arguments(check, project, where)


def _hold_the_arguments(check: Check, project: str, where: Path) -> None:
    body = where / "body.md"
    body.write_text("a body", encoding="utf-8")
    args = ["--skills-root", project, "admit", "--change", CHANGE, "--head", HEAD, "--no-item",
            "--body", str(body)]

    def called(argv: list[str]) -> tuple[int, str]:
        out, status = io.StringIO(), 0
        started = [_typed("start")]
        with (contextlib.redirect_stdout(out), contextlib.redirect_stderr(out),
              mock.patch.object(merge_ahead, "session_records", return_value=started)):
            try:
                status = merge_ahead.main(argv)
            except SystemExit as stopped:
                status = stopped.code if isinstance(stopped.code, int) else 1
        return status, out.getvalue()

    code, said = called(args)
    check("⛔ a call that does not say whether the criteria are met is refused",
          code == 2 and "--criteria-met" in said, said)
    code, said = called([*args, "--criteria-met"])
    check("and with no approval in the session the merge is asked as today",
          code == 3 and "options" not in said and '"admitted": false' in said, said)
    code, said = called([*args[:5], "7", *args[6:], "--criteria-met"])
    check("a change with no repository in its address is refused", code == 2, said)
    code, said = called(["read"])
    check("`read` prints the state of the session's words", code == 0 and '"none"' in said, said)
    said = json.dumps(merge_ahead.told([_typed(PLAIN)]), ensure_ascii=False)
    check("and, where they stand, what they cover, need and end with",
          all(one in said for one in (PLAIN, "every pull request", merge_ahead.NEEDS,
                                      merge_ahead.ENDS)), said)


def _hold_the_name(check: Check) -> None:
    sent: list[str] = []

    def host(_args: list[str], _timeout: int) -> tuple[int, str]:
        sent.append("sent")
        return 0, "an-address"

    def by_hand() -> tuple[str, int]:
        return merge_record.write_record(
            CHANGE, merge_record.MERGE_QUESTION, PLAIN, AHEAD, RECORDED_AT, HEAD, host,
            verdict=merge_record.APPROVED)

    AHEAD = merge_record.AHEAD_BY
    said, code = by_hand()
    check("⛔ the ordinary record command refuses the name kept for an approval in advance",
          code == 2 and not sent and "merge_ahead.py admit" in said, said)
    with mock.patch.object(merge_record, "AHEAD_BY", "another name"):
        check("and writes it with that refusal taken out", by_hand()[1] == 0 and bool(sent), "")
    said, code = merge_record.write_offer(CHANGE, "approved", "approved", PLAIN, AHEAD, RECORDED_AT,
                                          HEAD, run=host)
    check("⛔ and so does the merge offer's recorder", code == 2, said)


def _hold_the_role(check: Check) -> None:
    import named_work  # noqa: PLC0415

    skill = HERE.parent / "skills" / "finish"
    step = (skill / "SKILL.md").read_text(encoding="utf-8")
    told = (skill / "references" / "merge-ahead.md").read_text(encoding="utf-8")
    check("the finishing role runs the command, and points at what each exit leads to",
          "merge_ahead.py\" admit" in step and "references/merge-ahead.md" in step, "")
    missing = [code for code in (merge_ahead.ADMITTED, merge_ahead.ASKED, merge_ahead.NOT_COVERED,
                                 merge_ahead.LEFT_OPEN, merge_ahead.NOT_READY, merge_ahead.WRONG)
               if f"| {code} |" not in told and f"exits {code}" not in f"{step}{told}"]
    check("every exit the command has is stated there", not missing, str(missing))
    listed: list[object] = [{"label": label, "description": said} for label, said in ahead.OPTIONS]
    one: dict[str, object] = {
        "question": f'Merge PR https://a-host/{SLUG}/pull/7 "A change", for #5 "An item"?',
        "header": "Merge: go?", "options": listed, "multiSelect": False}
    asked: list[object] = [one]
    put: dict[str, object] = {"questions": asked}
    hooked = named_work.answer({"tool_name": "AskUserQuestion", "cwd": "/nowhere", "tool_input": put},
                               key="KEY", configured=True)
    check("the question hook lets the options through as printed", hooked == {}, str(hooked))


def self_test() -> int:
    failures = 0

    def check(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail[:600]}"))
        failures += 0 if ok else 1

    _hold_the_words(check)
    _hold_whose_words(check)
    _hold_the_pick(check)
    _hold_the_scope(check)
    _hold_the_rule_taken_out(check)
    _hold_the_name(check)
    with tempfile.TemporaryDirectory() as made:
        where = Path(os.path.realpath(made))
        _hold_the_guard(check, where)
        _hold_the_command(check, where)
    _hold_the_role(check)
    print(f"{'FAILED' if failures else 'passed'}: {failures} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, self_test))
