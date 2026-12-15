#!/usr/bin/env python3
"""Hold what a role puts to the person to naming work by its number and its title.

The rule is `schema.md § 8 -> What a reply says below the opening, and where the rest goes`: an
item, a change or a branch put to the person is never named by its number alone. It is cited and
not restated here. What this module adds is the grammar that finds a bare reference, which the
surface does not carry, stated at the functions that use it.

Two readers of it:

- **The question, before it is put.** A `PreToolUse` hook on the harness's question tool refuses a
  question naming work by number with no title anywhere in it. The question is where the person
  chooses the work, and a refusal there reaches the writer before the person sees anything, at no
  cost of a further reply -- the opposite of a check after a reply, whose cost § 8's record
  measured.
- **Anything else a role is about to pass on** -- a carrier's output, a reply drafted to a file --
  through `check --file`, which exits 1 naming each bare reference.

⛔ **A reference counts as named where any occurrence of it in the same text carries its title**,
since a question names an item once in its text and again in a short option label, and a reply
names it once and then by number. ⚠️ So a reference titled once and later meant as another item
is missed; the person reading it covers that.

Measured on 2026-12-15 over every question this repository's sessions had put: 301 of 328 named
work by number alone, nearly all a change offered for merge by its number with no title of its
own. Two false shapes were found. A release after an act (*finish 0.2.0*) is excluded below. A
position in a list written as an item (*item 8 is blocked by 1 and 2*) cannot be told from a
tracker's item by grammar, so it is refused, and rewording it is the cost.

Usage:
    named_work.py hook                 read a PreToolUse payload on stdin, answer on stdout
    named_work.py check --file PATH [--root DIR]
                                       name each bare reference; exit 1 where there is one
    named_work.py --self-test
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
import tempfile
from collections.abc import Mapping
from pathlib import Path
from typing import Optional, Protocol

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all.
CARRIER_CLASS = "guard"

CITATION = "schema § 8 → What a reply says below the opening, and where the rest goes"
ANCHOR = "what-a-reply-says-below-the-opening-and-where-the-rest-goes"
SURFACE = HERE.parent / "config" / "schema.md"
CARRIER = HERE.parent / "hooks" / "hooks.json"

# The harness's question tool, the one act by which a person is asked to choose.
QUESTION_TOOL = "AskUserQuestion"

# What stands in a title's place where the tracker could not be read, so the reference is still
# not bare: the person is told the title exists and was not read, never left with a number alone.
UNREAD = "title unread"

# The words prose puts before a work number: its nouns, and the acts a question offers on it, as in
# *Take 4*, the form issue 701 measured. ⚠️ A closed list, safe in the direction that matters: a
# word it does not carry leaves a bare reference missed, never one invented.
_WORDS = (r"(?:issues?|items?|PRs?|pull\s+requests?|changes?|tickets?|cards?|tasks?"
          r"|branch(?:es)?|take|start|claim|land|merge|review|finish|close|reopen)")
_BY_HASH = r"(?<![\w&/#])#(?P<hash>\d+)\b"
# ⚠️ Not a version: *finish 0.2.0* names a release, measured as a false refusal before this.
_BY_WORD = rf"(?i:\b{_WORDS})\s+#?(?P<word>\d+)\b(?!\.\d)"
# A title is quoted as the tracker holds it, so an opening quote is what follows a titled
# reference, after at most a separator; or what closes just before it, `"Title" (#7)`.
_TITLE_AFTER = re.compile(r'^\s*[:,(\-–—]?\s*(?:["“«„]|\(?\s*' + UNREAD + r")")
_TITLE_BEFORE = re.compile(r'["”»]\s*[(\[]?\s*$')
# Code is not prose put to a person: a fence or a span is skipped.
_CODE = re.compile(r"```.*?```|`[^`\n]*`", re.DOTALL)


def _blanked(match: re.Match[str]) -> str:
    """Code replaced by as many spaces, so every later position still indexes the same text."""
    return " " * len(match.group(0))


def _block(value: object) -> dict[str, object]:
    """`value` where it is a mapping, else an empty one."""
    if isinstance(value, dict):
        pairs: dict[str, object] = value
        return pairs
    return {}


def _items(value: object) -> list[object]:
    """`value` where it is a list, else an empty one."""
    if isinstance(value, list):
        listed: list[object] = value
        return listed
    return []


def _position_titled(text: str, at: int) -> bool:
    """Whether `at` is on a line of the position statement that § 8 makes the naming itself.

    The statement (§ 8 → Where the item stands) carries the item's quoted title on its `Work` line
    and the identifier on the `Item` line under it, and the change's full address on its `PR` line.
    """
    whole = text[:at].split("\n")
    line = whole[-1].lstrip("*_ -")
    above = whole[-2].lstrip("*_ -") if len(whole) > 1 else ""
    rest = line + text[at:].split("\n", 1)[0]
    if line.startswith("Item:"):
        return above.startswith("Work:") and bool(re.search(r'["“«„]', above))
    return line.startswith("PR:") and "://" in rest


def _pattern(key: Optional[str]) -> re.Pattern[str]:
    parts = [_BY_HASH, _BY_WORD]
    if key:
        parts.append(rf"\b(?P<key>{re.escape(key)}-\d+)\b")
    return re.compile("|".join(parts))


def references(text: str, key: Optional[str] = None) -> dict[str, bool]:
    """Each work reference the text makes, in order, and whether any occurrence carries a title.

    `#7`, `PR 7` and `item #7` are one reference, `7`: on a host where items and changes share a
    sequence they are one number, and on one where they do not, a title tells them apart.
    """
    plain = _CODE.sub(_blanked, text)
    found: dict[str, bool] = {}
    for match in _pattern(key).finditer(plain):
        one = match.group("hash") or match.group("word") or match.group("key")
        if not one:
            continue
        titled = bool(_TITLE_AFTER.match(plain[match.end():])
                      or _TITLE_BEFORE.search(plain[:match.start()])
                      or _position_titled(plain, match.start()))
        found[one] = found.get(one, False) or titled
    return found


def bare(text: str, key: Optional[str] = None) -> list[str]:
    """The references the text makes by number alone, none of their occurrences titled."""
    return [one for one, titled in references(text, key).items() if not titled]


def named(identifier: str, title: Optional[str], why: Optional[str] = None) -> str:
    """One item named for the person: `#7 "Its title"`, or the title said to be unread."""
    shown = f"#{identifier}" if identifier.isdigit() else identifier
    if title:
        return f'{shown} "{title}"'
    return f"{shown} ({UNREAD}{': ' + why if why else ''})"


# ---- the question --------------------------------------------------------------------------


def question_text(tool_input: Mapping[str, object]) -> str:
    """Every string the question tool shows the person, one to a line."""
    said: list[str] = []
    for asked in _items(tool_input.get("questions")):
        question = _block(asked)
        fields = [question.get("question"), question.get("header")]
        for offered in _items(question.get("options")):
            option = _block(offered)
            fields.extend(option.get(name) for name in ("label", "description", "preview"))
        said.extend(value for value in fields if isinstance(value, str))
    return "\n".join(said)


def _states_a_configuration(cwd: Optional[str]) -> bool:
    """Whether the project this event names states a configuration (§ 7); no where unreachable."""
    try:
        import config  # noqa: PLC0415 -- the path is set at the top
        return bool(config.configured(config.hook_root(cwd)))
    except Exception:  # noqa: BLE001 -- an unreachable reader answers no, the silent direction
        return False


def _key(root: Optional[str]) -> Optional[str]:
    """The key this project's tracker puts before a number, or None."""
    try:
        import load  # noqa: PLC0415 -- the one reading of the key
        return load.project_key(root or ".")
    except Exception:  # noqa: BLE001 -- no key read means numbers alone are found
        return None


def _deny(reason: str) -> dict[str, object]:
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                   "permissionDecision": "deny",
                                   "permissionDecisionReason": reason}}


def answer(payload: Mapping[str, object], key: Optional[str] = None,
           configured: Optional[bool] = None) -> dict[str, object]:
    """The `PreToolUse` answer: a refusal where the question names work by number alone.

    ⛔ Silent in a project that states no configuration (§ 7), and on any other tool. ⚠️ A
    payload it cannot read lets the question through: the question is not a safety boundary,
    and refusing every question over an unreadable payload would stop the person being asked.
    """
    if payload.get("tool_name") != QUESTION_TOOL:
        return {}
    cwd = payload.get("cwd")
    where = cwd if isinstance(cwd, str) else None
    if not (configured if configured is not None else _states_a_configuration(where)):
        return {}
    found = bare(question_text(_block(payload.get("tool_input"))),
                 key if key is not None else _key(where))
    if not found:
        return {}
    listed = ", ".join(f"#{one}" if one.isdigit() else one for one in found)
    return _deny(
        f"This question names work by number alone: {listed}. A person reading the question "
        f"cannot tell what they are choosing between ({CITATION}). Put each one's title next to "
        f'it, quoted as the tracker or host holds it -- `#7 "Its title"` -- reading it through '
        f"the tracker port's `read_item` or the host, or write `({UNREAD})` where it could not "
        "be read. Then ask the question again."
    )


class Readable(Protocol):
    def read(self) -> str: ...


def hook(source: Readable) -> str:
    try:
        loaded: object = json.loads(source.read())
    except ValueError:
        return ""
    said = answer(_block(loaded))
    return json.dumps(said) if said else ""


# ---- the suite. Each rule is first shown a planted violation it must redden on. ----


def _payload(*options: str, question: str = "Which work does this start take?",
             tool: str = QUESTION_TOOL) -> dict[str, object]:
    listed: list[object] = [{"label": one, "description": ""} for one in options]
    asked: dict[str, object] = {"question": question, "header": "Item", "options": listed,
                                "multiSelect": False}
    return {"tool_name": tool, "cwd": "/nowhere", "tool_input": {"questions": [asked]}}


def _reason(said: Mapping[str, object]) -> str:
    reason = _block(said.get("hookSpecificOutput")).get("permissionDecisionReason")
    return reason if isinstance(reason, str) else ""


def _refused(said: Mapping[str, object]) -> bool:
    return _block(said.get("hookSpecificOutput")).get("permissionDecision") == "deny"


def _registered(carrier: Path) -> bool:
    """Whether the carrier registers `named_work.py hook` on PreToolUse matched on the question."""
    try:
        loaded: object = json.loads(carrier.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    for listed in _items(_block(_block(loaded).get("hooks")).get("PreToolUse")):
        entry = _block(listed)
        if entry.get("matcher") != QUESTION_TOOL:
            continue
        for one in _items(entry.get("hooks")):
            args = [str(arg) for arg in _items(_block(one).get("args"))]
            if len(args) == 2 and args[0].endswith("/named_work.py") and args[1] == "hook":
                return True
    return False


def self_test() -> int:
    failures = 0

    def check(label: str, held: bool, why: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if held else 'FAIL'} {label}" + ("" if held else f" -- {why}"))
        if not held:
            failures += 1

    key = "KEY"
    print("Questions naming work by number alone, each of which must be refused:")
    for label, payload in (
        ("an option naming the ordering's candidate by number", _payload(
            "Take 4, the ordering's first candidate")),
        ("an option naming an item by hash", _payload("Take #4, the ordering's first candidate")),
        ("a question naming a change by number", _payload(
            "Yes", question="Land PR 598 before the release?")),
        ("a plan step echoed by number beside a titled option", _payload(
            'Take #12 "Fix the reader"', question="The plan says doing #59, then #12.")),
        ("a keyed item with no title", _payload(f"Take {key}-7")),
    ):
        said = answer(payload, key=key, configured=True)
        check(label, _refused(said), json.dumps(said))
    reason = _reason(answer(_payload("Take #4", "Take #9"), key=key, configured=True))
    check("the refusal names each bare reference and the rule",
          "#4" in reason and "#9" in reason and CITATION in reason, reason)

    print("\nQuestions naming work by number and title, each of which must pass:")
    for label, payload in (
        ("the title quoted after the number", _payload('Take #4 "Read the plan first"')),
        ("the title in curly quotes after a dash", _payload("Take #4 — “Read the plan first”")),
        ("the title before the number", _payload('Take "Read the plan first" (#4)')),
        ("the title said to be unread", _payload(f"Take #4 ({UNREAD}: the tracker said no)")),
        ("titled in the question, by number in a short label", _payload(
            "Take #4", question='Take #4 "Read the plan first", or other work?')),
        ("a change titled after its word form", _payload(
            "Yes", question='Land PR 598 "Pace the waits" before the release?')),
        ("a keyed item titled", _payload(f'Take {key}-7 "Bill per deliverable"')),
        ("numbers that name no work", _payload(
            "Step 2 of the plan", question="§ 12 says 3 things on 2026-12-11; see UTF-8.")),
        ("a release named after an act", _payload("Finish 0.2.0, cut it, then start Codex")),
        ("a number inside code", _payload("Run `gh issue view 4`")),
    ):
        said = answer(payload, key=key, configured=True)
        check(label, said == {}, json.dumps(said))
    check("a tool other than the question is never answered",
          answer(_payload("Take #4", tool="Bash"), key=key, configured=True) == {})
    check("a project that states no configuration is answered with nothing",
          answer(_payload("Take #4"), key=key, configured=False) == {})
    check("a payload that does not parse lets the question through",
          hook(io.StringIO("{not json")) == "")

    print("\nThe naming a carrier prints:")
    check("a title read is quoted after the number", named("4", "Read it") == '#4 "Read it"')
    shown = named("4", None, "the tracker said no")
    check("a title unread is said to be unread, and the reference is not bare",
          UNREAD in shown and bare(shown) == [], shown)
    check("a keyed identifier is given no hash", named(f"{key}-7", "X") == f'{key}-7 "X"')
    statement = ('Work: "Read the plan first"\nItem: #4 — open — https://host/o/r/issues/4\n'
                 "PR: #5 — open — https://host/o/r/pull/5\n")
    check("a reply's position statement names its item and change by its own lines",
          bare(statement) == [], str(bare(statement)))
    untitled = statement.replace('"Read the plan first"', "the plan reader").replace(
        "https://host/o/r/pull/5", "")
    check("and one whose Work line carries no title, or whose PR line no address, is bare",
          bare(untitled) == ["4", "5"], str(bare(untitled)))

    print("\nThe carrier and the surface:")
    check("hooks.json registers `named_work.py hook` on PreToolUse matched on the question tool",
          _registered(CARRIER), str(CARRIER))
    planted = Path(tempfile.mkdtemp()) / "hooks.json"
    command: dict[str, object] = {"type": "command", "command": "python3",
                                  "args": ["x/named_work.py", "hook"]}
    entry: dict[str, object] = {"matcher": "Bash", "hooks": [command]}
    events: dict[str, object] = {"PreToolUse": [entry]}
    document: dict[str, object] = {"hooks": events}
    planted.write_text(json.dumps(document), encoding="utf-8")
    check("and the same entry under another matcher is not read as registered",
          not _registered(planted))
    try:
        import config  # noqa: PLC0415 -- the one reader of the surface's parts
        surface = config.read_surface(str(SURFACE))
    except OSError:
        surface = ""
    lines = surface.splitlines()
    starts = [at for at, line in enumerate(lines) if line.startswith("#")]
    unit = ""
    for at, end in zip(starts, starts[1:] + [len(lines)]):
        slug = re.sub(r"[^\w\s-]", "", lines[at].lstrip("#").strip().lower().replace("`", ""))
        if slug.replace(" ", "-") == ANCHOR:
            unit = "\n".join(lines[at:end])
    check(f"the surface carries the subsection this carrier cites (#{ANCHOR})", bool(unit))
    check("and that subsection states the rule this carrier holds, naming this carrier",
          "number alone" in unit and "named_work.py" in unit, str(SURFACE))

    print(f"\n{'FAILED' if failures else 'passed'}: {failures} failure(s).")
    return 1 if failures else 0


class _Arguments(argparse.Namespace):
    self_test: bool = False
    command: Optional[str] = None
    file: str = ""
    root: str = "."


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("--self-test", action="store_true")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("hook", help="the PreToolUse arm, payload on stdin")
    checking = sub.add_parser("check", help="name each bare reference in a file")
    checking.add_argument("--file", required=True)
    checking.add_argument("--root", default=".", help="the skills root, whose tracker key is read")
    args = parser.parse_args(argv, namespace=_Arguments())
    if args.self_test:
        return self_test()
    if args.command == "hook":
        said = hook(sys.stdin)
        if said:
            print(said)
        return 0
    if args.command == "check":
        try:
            text = Path(args.file).read_text(encoding="utf-8")
        except OSError as error:
            print(f"{args.file} could not be read ({error})", file=sys.stderr)
            return 2
        found = bare(text, _key(args.root))
        if not found:
            print(f"Every work reference in {args.file} carries its title ({CITATION}).")
            return 0
        listed = ", ".join(f"#{one}" if one.isdigit() else one for one in found)
        print(f"Named by number alone in {args.file}: {listed} ({CITATION}).")
        return 1
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
