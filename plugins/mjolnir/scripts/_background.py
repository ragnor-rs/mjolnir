from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING, Sequence

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import _command_words as words_of  # noqa: E402

if TYPE_CHECKING:
    from _values import Block

CITATION = "schema § 2 → A check run and a wait for one are started in the background"
WORD = "in the background"
RUNS = {
    "local_checks.py": "run",
    "local_tests.py": "run",
    "scenarios.py": "run",
    "release_runs.py": "run",
    "performance.py": "measure",
}
PORT, LINE = "port.py", "enforce.py"
ASKED_TO_WAIT = ("yes", "true", "1", "wait")
WAIT_ASKED_AT = {"settle": 2, "conclusion": 1}
ALWAYS_WAITS = "await_merge"
SHOWN_EITHER_WAY = "wait--or-no"
FENCE = "```"
TAKES_A_VALUE = ("-X", "-W")


def _operation(arguments: Sequence[str]) -> tuple[str, list[str]]:
    invoked, handed = "", []
    for place, word in enumerate(arguments):
        flag, joined, value = word.partition("=")
        given = value if joined else (arguments[place + 1] if place + 1 < len(arguments) else "")
        if flag == "--invoke":
            invoked = given
        elif flag == "--argument":
            handed.append(given)
    return invoked, handed


def _named(script: str, arguments: Sequence[str]) -> str:
    if RUNS.get(script) in arguments:
        return f"`{script} {RUNS[script]}`, a check run"
    if script == LINE and "wait" in arguments[:1]:
        return f"`{LINE} wait`, a wait"
    if script == PORT:
        invoked, handed = _operation(arguments)
        asked = "".join(handed[WAIT_ASKED_AT.get(invoked, len(handed)):][:1]).strip().lower()
        if invoked == ALWAYS_WAITS or asked in (*ASKED_TO_WAIT, SHOWN_EITHER_WAY):
            return f"the runs port's `{invoked}`, a wait"
    return ""


def owed(command: str, launchers: Sequence[Block] = ()) -> str:
    for segment in words_of.segments(command, launchers):
        for called, arguments in words_of.command_chain(segment, launchers):
            script = called
            if os.path.basename(called).startswith("python"):
                rest = [word for word in arguments]
                while rest and rest[0].startswith("-"):
                    rest = rest[2 if rest[0] in TAKES_A_VALUE else 1:]
                if not rest:
                    continue
                script, arguments = rest[0], rest[1:]
            named = _named(os.path.basename(script), arguments)
            if named:
                return named
    return ""


def refusal(named: str) -> str:
    return (f"This call starts {named}, and it is not {WORD} ({CITATION}). Make the same call with "
            f"the harness's background option, `run_in_background`, and go on when it ends: the "
            f"session has to stay free to be told that its branch conflicts with its base.")


def _placeholders_as_words(command: str) -> str:
    first, *rest = command.split("<")
    said = first
    for one in rest:
        inner, closed, after = one.partition(">")
        if closed and inner and "\n" not in inner:
            said += "".join(each if each.isalnum() else "-" for each in inner) + after
        else:
            said += "<" + one
    return said


def _parted_at_fences(text: str) -> list[str]:
    parts = [""]
    for line in text.split("\n"):
        if line.lstrip().startswith(FENCE):
            parts.append("")
        else:
            parts[-1] += line + "\n"
    return parts


def shown_without_it(text: str) -> list[str]:
    parts, found = _parted_at_fences(text), list[str]()
    for place in range(1, len(parts), 2):
        shown = parts[place].replace("\\\n", " ")
        named = owed(_placeholders_as_words(shown))
        if not named:
            continue
        before = [one for one in parts[place - 1].split("\n\n") if one.strip()]
        after = [one for one in (parts[place + 1] if place + 1 < len(parts) else "").split("\n\n")
                 if one.strip()]
        if WORD not in " ".join(" ".join([*before[-2:], *after[:1]]).split()):
            found.append(named)
    return found


def role_texts(plugin: Path) -> list[Path]:
    return sorted([*plugin.glob("skills/**/*.md"), *plugin.glob("agents/*.md"),
                   *plugin.glob("config/schema/*.md")])


def main(argv: Sequence[str]) -> int:
    if [*argv] != ["--self-test"]:
        print("usage: _background.py --self-test", file=sys.stderr)
        return 2
    return self_test()


def self_test() -> int:
    failed: list[str] = []
    ran = 0

    def check(label: str, condition: bool, detail: str = "") -> None:
        nonlocal ran
        ran += 1
        if not condition:
            failed.append(f"{label}: {detail}")

    at = "python3 '/a tool/scripts/"
    for command in (
        f"{at}local_checks.py' run --root .",
        f"{at}local_checks.py' --skills-root . run --check One",
        f"cd /tree && {at}local_tests.py' run",
        f"{at}scenarios.py' run --item 7",
        f"{at}release_runs.py' run --version 1.0.0",
        f"{at}performance.py' measure --root .",
        f"{at}enforce.py' wait --resource 1",
        f"{at}port.py' --port host.runs.kind --invoke settle --argument abc --argument 7 "
        "--argument wait --argument opened",
        f"{at}port.py' --port=host.runs.kind --invoke=conclusion --argument=12 --argument=yes",
        f"{at}port.py' --port host.runs.kind --invoke await_merge --argument 7",
        "python3 -I scripts/local_checks.py run",
        "python3 -X utf8 -W error scripts/local_checks.py run",
        "timeout 60 python3 scripts/local_checks.py run",
    ):
        check(f"held: {command}", bool(owed(command)))
    for command in (
        f"{at}local_checks.py' report",
        f"{at}local_checks.py' plan --root .",
        f"{at}scenarios.py' read --item 7",
        f"{at}enforce.py' held",
        f"{at}port.py' --port host.runs.kind --invoke settle --argument abc --argument 7 "
        "--argument no --argument opened",
        f"{at}port.py' --port host.runs.kind --invoke settle --argument abc --argument 1 "
        "--argument no --argument opened",
        f"{at}port.py' --port host.runs.kind --invoke conclusion --argument 12",
        f"{at}port.py' --port host.runs.kind --invoke conclusion --argument 12 --argument no "
        "--argument 1",
        f"{at}port.py' --port host.runs.kind --invoke runs_for_ref --argument abc",
        "grep -rn 'local_checks.py run' docs",
        "echo local_checks.py run",
        "git status",
    ):
        check(f"let through: {command}", not owed(command), owed(command))

    shown = "```bash\npython3 scripts/local_checks.py run --root <r> \\\n  --skills-root <s>\n```\n"
    check("a text that shows a run and does not say it is refused",
          len(shown_without_it(f"Run the checks:\n\n{shown}\nThen push.\n")) == 1)
    for command in ("local_tests.py --skills-root <the root> run --root <r>",
                    "port.py --port host.runs.kind --invoke settle --argument <the commit> "
                    "--argument <the change's number> --argument <wait, or no> --argument <a type>"):
        check(f"a command shown with placeholders is read: {command}",
              len(shown_without_it(f"Run:\n\n```bash\npython3 scripts/{command}\n```\n")) == 1)
    inside = "".join(f"  {line}\n" for line in shown.splitlines())
    check("one that shows it inside a list is refused",
          len(shown_without_it(f"- Run the checks:\n\n{inside}\n- Then push.\n")) == 1)
    check("and is not where the list says it",
          not shown_without_it(f"- Run the checks in the background:\n\n{inside}\n- Push.\n"))
    check("one that says it before the command is not",
          not shown_without_it(f"Start it in the\nbackground:\n\n{shown}"))
    check("one that says it right after the command is not",
          not shown_without_it(f"Run it:\n\n{shown}\nIt goes in the background.\n"))
    check("one that says it far above is refused",
          len(shown_without_it(f"In the background.\n\nOne.\n\nTwo.\n\nThree.\n\n{shown}")) == 1)
    with tempfile.TemporaryDirectory() as made:
        planted = Path(made) / "skills" / "one"
        planted.mkdir(parents=True)
        (planted / "SKILL.md").write_text(f"Run:\n\n{shown}", encoding="utf-8")
        check("a planted role text is found",
              [bool(shown_without_it(one.read_text(encoding="utf-8")))
               for one in role_texts(Path(made))] == [True])
    texts = role_texts(HERE.parent)
    check("the role texts are found", len(texts) > 50, str(len(texts)))
    for one in texts:
        missing = shown_without_it(one.read_text(encoding="utf-8"))
        check(f"{one.relative_to(HERE.parent)} says that each run and wait it shows goes {WORD}",
              not missing, "; ".join(missing))

    for line in failed:
        print(f"FAIL {line}")
    print(f"{ran - len(failed)} of {ran} background cases passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    import run_log  # noqa: PLC0415

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
