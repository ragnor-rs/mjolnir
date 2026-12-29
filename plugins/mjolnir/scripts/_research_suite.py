from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tempfile
from functools import partial
from typing import Callable

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from _research_store import (  # noqa: E402
    CORRECTIONS, DRAFTS, FILES, REJECTED, ResearchError, Unreadable, _replace, draft, drop_draft,
)
from research import (  # noqa: E402
    AGENTS, DEEPER, DEEPER_SLICES, DEFINITIONS, FORMAT, HOOKS, PASS_DOCUMENTS, PLANNER, WORKER,
    _block, _git, _items, _read_text, check_definitions, decide, hook, keep_condition, outcome,
    read, refusal, reject, rejected_read, session_dir, validate_plan, write,
)


def _scratch_repository(where: str) -> str:
    root = os.path.join(where, "repo")
    os.makedirs(root)
    for args in (("init", "-q"), ("config", "user.email", "the-suite"),
                 ("config", "user.name", "suite"), ("config", "commit.gpgsign", "false")):
        _git(root, *args)
    with open(os.path.join(root, "a.txt"), "w", encoding="utf-8") as handle:
        handle.write("one\n")
    _git(root, "add", "a.txt")
    _git(root, "commit", "-q", "-m", "one")
    return root


def _plan(item: str, workers: list[dict[str, object]] | None = None) -> dict[str, object]:
    brief: dict[str, object] = {"id": "w1", "slice": "code", "objective": "where X is read",
                                "boundaries": "scripts/ only", "output": "the findings format"}
    return {"format": FORMAT, "item": item, "mode": "always", "scripts": HERE,
            "skills_root": os.path.dirname(HERE), "workers": workers if workers is not None else [brief]}


def self_test() -> int:
    import config as reader

    failures = 0

    def check_that(name: str, ok: bool, detail: str = "") -> None:
        nonlocal failures
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {detail}"))
        if not ok:
            failures += 1

    def refused(call: Callable[[], object], fragment: str) -> tuple[bool, str]:
        try:
            answer = call()
        except ResearchError as error:
            return fragment in str(error), str(error)
        return False, f"held: {answer}"

    print("research.py self-test")
    here = os.getcwd()
    script = os.path.join(HERE, "port.py")

    # --- the guard: what a worker's shell may run ---
    admitted = [
        f"python3 {script} --invoke read_item --argument 7",
        f"python3 {script} --invoke search_items --argument 'a phrase'",
        f"python3 {script}",
        f"python3 {os.path.join(HERE, 'config.py')} --root-for 'a label'",
        f"python3 {os.path.join(HERE, 'built.py')} decide --point implement",
        f"python3 {os.path.join(HERE, 'claim.py')} status --repo-root /x --item 7",
        f"python3 {os.path.join(HERE, 'spec_corpus.py')} --role implement",
        f"python3 {os.path.join(HERE, 'close_out.py')} --queue",
        "git log --oneline -5",
        "git -C /somewhere show HEAD:a.txt",
        "git --no-pager grep -n needle",
        "git log -p -3",
        f"python3 {os.path.join(HERE, 'close_out.py')} --queue --in x",
        f"python3 {os.path.join(HERE, 'ledger.py')} --skills-root /p read --item 7",
        f"python3 {os.path.join(HERE, 'research.py')} --skills-root=/p decide --point implement",
        f"python3 {script} --invoke=read_item --argument 7",
        f"python3 {os.path.relpath(script, here)} --invoke read_comments --argument 7",
    ]
    for command in admitted:
        check_that(f"a worker may run: {command[-60:]}", refusal(command, here) is None,
                   str(refusal(command, here)))
    # ⛔ § 47 → What a brief carries: an item tree's copy of these scripts is refused.
    tree_copy = "/elsewhere/.claude/worktrees/items/9-x/plugins/mjolnir/scripts"
    planted = {
        "a chain": (f"python3 {script} --invoke read_item; touch x", "chains"),
        "a pipe": ("git log | tee out", "chains"),
        "a redirect": ("git log > out", "chains"),
        "an expansion": ("python3 ${CLAUDE_PLUGIN_ROOT}/scripts/port.py", "expands"),
        "a substitution": ("git show $(git rev-parse HEAD)", "expands"),
        "a newline": ("git log\ntouch x", "chains"),
        "a writer": ("touch x", "neither git nor"),
        "a branch": ("git branch new", "only reads"),
        "a worktree": ("git worktree add ../t", "only reads"),
        "a fetch": ("git fetch origin", "only reads"),
        "git status, which writes the index": ("git status", "only reads"),
        "git diff, which writes the index": ("git diff", "only reads"),
        "git describe, which writes the index": ("git describe --dirty", "only reads"),
        "git log --output": ("git log --output=patch", "writes a file"),
        "git log --out, an abbreviation of --output": ("git log --out=patch", "writes a file"),
        "git grep -O": ("git grep -O needle", "runs a program"),
        "git grep -O with the program attached": ("git grep -Otouch needle", "runs a program"),
        "git grep -O bundled": ("git grep -nOtouch needle", "runs a program"),
        "git grep --open, an abbreviation": ("git grep --open=touch needle", "runs a program"),
        "git cat-file --filters": ("git cat-file --filters HEAD:a.txt", "runs a program"),
        "a refused flag abbreviated": (f"python3 {os.path.join(HERE, 'close_out.py')} --sta",
                                       "writes"),
        "another refused flag abbreviated": (
            f"python3 {os.path.join(HERE, 'close_out.py')} --cr --in x", "writes"),
        "a port write flag abbreviated": (f"python3 {script} --mark", "writes"),
        "a port write flag abbreviated with a value": (f"python3 {script} --adv done",
                                                       "writes"),
        "--invoke abbreviated to a write": (f"python3 {script} --inv comment --argument 7",
                                           "only reads"),
        "--invoke abbreviated with =": (f"python3 {script} --invo=set_state", "only reads"),
        "a suite abbreviated": (f"python3 {os.path.join(HERE, 'config.py')} --self-tes",
                                "writes"),
        "a writing subcommand behind the global flag's value": (
            f"python3 {os.path.join(HERE, 'ledger.py')} --skills-root read record --item 7 "
            "--criterion c1 --command x", "admitted only as"),
        "a go record behind the global flag's value": (
            f"python3 {os.path.join(HERE, 'approach.py')} --skills-root decide record --item 7",
            "admitted only as"),
        "a document write behind the global flag's value": (
            f"python3 {os.path.join(HERE, 'research.py')} --skills-root read write --item 7",
            "admitted only as"),
        "a subcommand after an end-of-options marker": (
            f"python3 {os.path.join(HERE, 'ledger.py')} -- record", "admitted only as"),
        "a script elsewhere": ("python3 /tmp/port.py --invoke read_item", "own scripts"),
        "a tree copy of this plugin's scripts": (
            f"python3 {tree_copy}/port.py --invoke read_item --argument 7", "own scripts"),
        "python -c": ("python3 -c print", "with a flag"),
        "a writing port operation": (f"python3 {script} --invoke comment --argument 7",
                                     "only reads"),
        "a writing port operation after =": (f"python3 {script} --invoke=set_state",
                                             "only reads"),
        "a port write by flag": (f"python3 {script} --mark-released", "writes"),
        "a suite": (f"python3 {os.path.join(HERE, 'built.py')} --self-test", "writes"),
        "a claim taken": (f"python3 {os.path.join(HERE, 'claim.py')} take --item 7",
                          "admitted only as"),
        "a baseline stamped": (f"python3 {os.path.join(HERE, 'close_out.py')} --stamp",
                               "writes"),
        "an unlisted script": (f"python3 {os.path.join(HERE, 'configure.py')}", "not one of"),
        "a research document written": (f"python3 {os.path.join(HERE, 'research.py')} write "
                                        "--item 7 --kind plan --file p", "admitted only as"),
        "an environment prefix": ("A=1 git log", "neither git nor"),
        "a brace expansion into a refused flag": ("git log {--output=README.md,-1}", "expands"),
        "an unbalanced quote": ("git log 'x", "does not parse"),
    }
    for name, (command, fragment) in planted.items():
        reason = refusal(command, here)
        check_that(f"a worker is refused {name}", reason is not None and fragment in reason,
                   str(reason))

    # --- the guard: what a planner's shell may run ---
    research_script = os.path.join(HERE, "research.py")
    practices_script = os.path.join(HERE, "practices.py")
    planner_admitted = [
        f"python3 {research_script} write --item 7 --kind plan --file /store/drafts/plan.json",
        f"python3 {research_script} draft --item 7 --name plan.json --text "
        "'{\"a\": \"$(x) `y` (z); a | b > c\"}\nline two'",
        f"python3 {research_script} draft --item 7 --name r.md --text 'it'\\''s here'",
        f"python3 {research_script} draft --item 7 --name l.md --text='- a list $(x)'",
        f"python3 {practices_script} keep --item 7 --file /store/drafts/note.json",
        f"python3 {practices_script} questions --file /store/drafts/q.txt",
        f"python3 {practices_script} list --root /tree",
        f"python3 {practices_script} show --rule 'Speak GraphQL' --root /tree",
        f"python3 {os.path.join(HERE, 'boundary.py')} write --file /store/drafts/q.txt "
        "--surface 'a web search' --no-project",
        f"python3 {os.path.join(HERE, 'boundary.py')} write --no-project "
        "--surface='a web search' --file=/store/drafts/q.txt",
        f"python3 {os.path.join(HERE, 'built.py')} check --file /store/drafts/f.json",
        f"python3 {script} --invoke read_item --argument 7",
        "git log --oneline -5",
    ]
    for command in planner_admitted:
        reason = refusal(command, here, agent=PLANNER)
        check_that(f"a planner may run: {command[-60:]!r}", reason is None, str(reason))
    reference = os.path.join(HERE, "..", "skills", "implement", "references", "practices.md")
    with open(reference, encoding="utf-8") as handle:
        spelled = handle.read().replace("\\\n", " ")
    carrier = '"${CLAUDE_PLUGIN_ROOT}/scripts/practices.py"'
    record_reads = [line for line in spelled.splitlines()
                    if line.startswith((f"python3 {carrier} list", f"python3 {carrier} show"))]
    check_that("the planner's reference spells both reads of the record", len(record_reads) == 2,
               f"{record_reads}")
    for line in record_reads:
        filled = re.sub(r"\[[^\]]*\]…?", "", line).replace(carrier, practices_script) \
            .replace("<work-root>", "/tree")
        reason = refusal(filled, here, agent=PLANNER)
        check_that(f"⛔ a planner may run it as spelled: {filled[-50:]!r}", reason is None,
                   str(reason))
    check_that("⛔ a worker is still refused a document write a planner may make",
               refusal(planner_admitted[0], here) is not None)
    # The lookup's outward check is the planner's (§ 59, measured refused on #822's design
    # stage), and stays outside a researcher's list, which runs no lookup.
    outward_check = next(command for command in planner_admitted if "boundary.py" in command)
    check_that("⛔ and a worker is refused the lookup's outward check a planner may run",
               refusal(outward_check, here) is not None, outward_check)
    planner_planted = {
        "a commit": ("git commit -m x", "only reads"),
        "a tree copy of this plugin's research.py": (
            f"python3 {tree_copy}/research.py write --item 7 --kind plan --file p", "own scripts"),
        "a redirect into the tree": (f"python3 {research_script} read --item 7 > notes.md",
                                     "outside single quotes"),
        "a tracker write": (f"python3 {script} --invoke comment --argument 7",
                            "only reads"),
        "the project's practice record, which is in the tree": (
            f"python3 {practices_script} record --rule r --case c", "admitted only as"),
        "a writer": ("touch x", "neither git nor"),
        "a double-quoted substitution": (f"python3 {research_script} draft --item 7 --name a "
                                         "--text \"$(touch x)\"", "double quote"),
        "a single quote inside double quotes, which opens nothing": (
            f"python3 {research_script} draft --item 7 --name a --text \"'$(touch x)'\"",
            "double quote"),
        "an escaped quote taken for an opening one": (
            f"python3 {research_script} draft --item 7 --name a --text \\'$(touch x)\\'",
            "outside single quotes"),
        "a backslash before anything but a quote": (
            f"python3 {research_script} draft --item 7 --name a --text \\$x", "backslash"),
        "a quote never closed": (f"python3 {research_script} draft --item 7 --name a --text 'x",
                                 "never closed"),
        "a chain after a closed quote": (
            f"python3 {research_script} draft --item 7 --name a --text 'x'; touch y",
            "outside single quotes"),
        "a suite": (f"python3 {research_script} --self-test", "writes"),
        "a brace expansion into a refused git flag": ("git log {--output=README.md,-1}",
                                                      "outside single quotes"),
        "a brace expansion into a tracker write": (
            f"python3 {script} {{--invoke,comment}} --argument 7", "outside single quotes"),
        "a brace expansion behind the global flag's value": (
            f"python3 {research_script} --skills-root {{.,--self-test}} read",
            "outside single quotes"),
    }
    # The outward check is admitted in the one form § 59's lookup runs, and no other (#842).
    boundary_script = os.path.join(HERE, "boundary.py")
    outward_planted = {
        "a write aimed at another surface": "--surface 'the item' --no-project --file q",
        "a write aimed at another surface, joined": (
            "--surface='a comment on the item' --no-project --file q"),
        "the web search without --no-project": "--file q --surface 'a web search'",
        "the web search with a target root": (
            "--file q --surface 'a web search' --no-project --target-root /x"),
        "the web search with a source root": (
            "--file q --surface 'a web search' --no-project --source-root /x"),
        "an abbreviated --surface": "--file q --surf 'a web search' --no-project",
        "an abbreviated --no-project": "--file q --surface 'a web search' --no-p",
        "a repeated --surface": (
            "--file q --surface 'a web search' --surface 'the item' --no-project"),
        "no --file, which reads stdin": "--surface 'a web search' --no-project",
        "--file with no value": "--surface 'a web search' --no-project --file",
        "--file joined to an empty value, which reads stdin": (
            "--file= --surface 'a web search' --no-project"),
        "--file given an empty word": "--file '' --surface 'a web search' --no-project",
        "--file given a value opening on a dash": (
            "--file -x --surface 'a web search' --no-project"),
        "--no-project carrying a value": "--file q --surface 'a web search' --no-project=1",
    }
    for name, tail in outward_planted.items():
        planner_planted[name] = (f"python3 {boundary_script} write {tail}", "outward check")
    for name, (command, fragment) in planner_planted.items():
        reason = refusal(command, here, agent=PLANNER)
        check_that(f"a planner is refused {name}", reason is not None and fragment in reason,
                   str(reason))

    def answered(payload: dict[str, object]) -> dict[str, object]:
        out = _Sink()
        hook(_Source(json.dumps(payload)), out)
        if not out.text:
            return {}
        loaded: object = json.loads(out.text)
        return _block(loaded)

    def denied(payload: dict[str, object]) -> bool:
        return _block(answered(payload).get("hookSpecificOutput")).get("permissionDecision") \
            == "deny"

    worker_write: dict[str, object] = {"tool_name": "Bash", "agent_type": WORKER, "cwd": here,
                    "tool_input": {"command": "touch x"}}
    check_that("the guard denies a worker's write", denied(worker_write))
    check_that("the guard answers nothing for the same command outside a worker",
               answered({**worker_write, "agent_type": None}) == {}
               and answered({k: v for k, v in worker_write.items() if k != "agent_type"}) == {})
    check_that("the guard answers nothing for another agent type",
               answered({**worker_write, "agent_type": "mjolnir:critic"}) == {})
    check_that("the guard answers nothing for a worker's read",
               answered({**worker_write, "tool_input": {"command": "git log -1"}}) == {})
    check_that("the guard denies a worker's call that carries no command",
               denied({**worker_write, "tool_input": {}}))
    check_that("the guard answers a payload that does not parse with a message and no denial",
               "systemMessage" in _answer_text("not json"))
    planner_write: dict[str, object] = {**worker_write, "agent_type": PLANNER}
    check_that("the guard denies a planner's write", denied(planner_write))
    check_that("the guard answers nothing for a planner's document kept in the store",
               answered({**planner_write,
                         "tool_input": {"command": planner_admitted[0]}}) == {})
    dispatch: dict[str, object] = {"tool_name": "Agent", "agent_type": PLANNER, "cwd": here,
                                   "tool_input": {"subagent_type": "mjolnir:researcher",
                                                  "prompt": "a brief"}}
    check_that("the guard answers nothing for a planner dispatching a researcher",
               answered(dispatch) == {})
    check_that("nor for a planner dispatching a web reader",
               answered({**dispatch, "tool_input": {"subagent_type": "mjolnir:web-reader"}})
               == {})
    for wanted in ("general-purpose", "mjolnir:planner", "mjolnir:test-writer", None):
        check_that(f"⛔ the guard denies a planner dispatching {wanted}",
                   denied({**dispatch, "tool_input": {"subagent_type": wanted}}))
    check_that("⛔ and under the agent tool's older name",
               denied({**dispatch, "tool_name": "Task",
                       "tool_input": {"subagent_type": "general-purpose"}}))
    check_that("the guard answers nothing for another agent's dispatch",
               answered({**dispatch, "agent_type": None,
                         "tool_input": {"subagent_type": "general-purpose"}}) == {})
    check_that("the guard denies a planner's call it cannot read",
               _block(_block(_crashing(planner_write)).get("hookSpecificOutput"))
               .get("permissionDecision") == "deny")
    check_that("the guard denies a worker's call it cannot read",
               _block(_block(_crashing(worker_write)).get("hookSpecificOutput"))
               .get("permissionDecision") == "deny")
    check_that("the guard answers nothing for another's call it cannot read",
               _crashing({**worker_write, "agent_type": None}) == {})

    # --- the definitions ---
    check_that("the shipped worker definitions hold", check_definitions() == [],
               "; ".join(check_definitions()))
    with tempfile.TemporaryDirectory() as where:
        agents = os.path.join(where, "agents")
        os.makedirs(agents)
        hooks_file = os.path.join(where, "hooks.json")
        shutil.copy(HOOKS, hooks_file)
        for name in DEFINITIONS:
            shutil.copy(os.path.join(AGENTS, name), os.path.join(agents, name))
        researcher = os.path.join(agents, "researcher.md")
        original = _read_text(researcher)

        def plant(tools_line: str | None) -> list[str]:
            text = re.sub(r"(?m)^tools:.*\n", "" if tools_line is None else tools_line + "\n",
                          original)
            _replace(researcher, text)
            return check_definitions(agents, hooks_file)

        check_that("a definition naming a writer is refused",
                   any("`Write`" in reason for reason in plant("tools: Read, Bash, Write")))
        check_that("a definition naming an agent is refused",
                   any("`Agent`" in reason for reason in plant("tools: Read, Agent")))
        check_that("a definition naming no tools is refused",
                   any("inherits every tool" in reason for reason in plant(None)))
        check_that("a definition naming an empty list is refused",
                   any("empty" in reason for reason in plant("tools:")))
        plant("tools: Read, Grep, Glob, Bash, Skill")
        planner = os.path.join(agents, "planner.md")
        planner_text = _read_text(planner)
        for tool in ("Edit", "Write", "NotebookEdit"):
            _replace(planner, re.sub(r"(?m)^tools:.*$", f"tools: Read, Bash, Agent, {tool}",
                                     planner_text))
            check_that(f"⛔ a planner definition naming {tool} is refused",
                       any(f"`{tool}`" in reason
                           for reason in check_definitions(agents, hooks_file)))
        _replace(planner, planner_text)
        check_that("the shipped planner definition holds over the shipped hooks",
                   check_definitions(agents, hooks_file) == [],
                   "; ".join(check_definitions(agents, hooks_file)))
        loaded_hooks: object = json.loads(_read_text(hooks_file))
        shell_only = dict(_block(loaded_hooks))
        events = dict(_block(shell_only.get("hooks")))
        events["PreToolUse"] = [entry for entry in _items(events.get("PreToolUse"))
                                if "Agent" not in str(_block(entry).get("matcher"))]
        shell_only["hooks"] = events
        _replace(hooks_file, json.dumps(shell_only))
        check_that("⛔ a definition holding Agent is refused where no hook routes Agent to the "
                   "guard", any("routes no agent call" in reason
                                for reason in check_definitions(agents, hooks_file)))
        events["PreToolUse"] = [*_items(events.get("PreToolUse")), {
            "matcher": "Agent",
            "hooks": [{"type": "command", "command": "python3",
                       "args": ["${CLAUDE_PLUGIN_ROOT}/scripts/research.py", "guard"]}]}]
        shell_only["hooks"] = events
        _replace(hooks_file, json.dumps(shell_only))
        check_that("⛔ and where the hooks route the agent tool's current name but not its older "
                   "one", any("`Task`" in reason
                              for reason in check_definitions(agents, hooks_file)))
        unrouted: dict[str, object] = {"hooks": {"PreToolUse": []}}
        _replace(hooks_file, json.dumps(unrouted))
        check_that("a definition holding Bash is refused where no hook routes Bash to the guard",
                   any("routes no shell call" in reason
                       for reason in check_definitions(agents, hooks_file)))

    # --- whether workers run ---
    ladder: reader.Block = {"work_item": {"estimate": {"carrier": "field", "unit": "points",
                                                       "values": [1, 2, 5, 8, 13]}}}

    def decided(mode: str | None, estimate: str | None, data: reader.Block | None = None,
                undeclared: list[str] | None = None, web: bool = False) -> reader.Block:
        base: reader.Block = dict(data if data is not None else ladder)
        if mode is not None:
            base["orchestration"] = {"research": mode}
        return decide(base, undeclared or [], "implement", estimate, web)

    check_that("a project stating nothing runs no worker",
               decided(None, "13").get("runs") is False
               and decided(None, "13").get("mode") == "none")
    check_that("`none` runs no worker", decided("none", "13").get("runs") is False)
    check_that("an undeclared key resolves nothing and runs no worker",
               decided("always", "13", undeclared=["orchestration.research"]).get("runs")
               is False)
    check_that("auto runs no worker on a small item", decided("auto", "2").get("runs") is False)
    check_that("auto runs no worker on an item with no estimate",
               decided("auto", None).get("runs") is False)
    check_that("auto runs no worker where the project carries no estimate ladder",
               decided("auto", "13", data={}).get("runs") is False)

    def code_of(answer: reader.Block) -> object:
        workers = answer.get("workers")
        first = workers[0] if isinstance(workers, list) and workers else None
        return reader.as_block(first).get("count") if isinstance(first, dict) else None

    check_that("auto scales code readers with the estimate",
               [code_of(decided("auto", value)) for value in ("5", "8", "13", "40")]
               == [1, 2, 3, 3])
    check_that("always runs on an item with no estimate, with one code reader",
               decided("always", None).get("runs") is True
               and code_of(decided("always", None)) == 1)
    check_that("a web reader runs only where the invocation asks for one",
               "web" not in json.dumps(decided("always", None).get("workers"))
               and "web" in json.dumps(decided("always", None, web=True).get("workers")))
    check_that("a spec reader runs only where the project configures a corpus",
               "spec" not in json.dumps(decided("always", None).get("workers"))
               and "spec" in json.dumps(decided(
                   "always", None, data={"spec_corpus": {"carrier": "repository"}})
                   .get("workers")))
    check_that("⛔ no worker drafts the built check, which comes before the research",
               "built" not in json.dumps(decided("always", None, data={
                   "built_check": {"points": ["implement"]}}).get("workers")))
    check_that("the practice lookup is one slice of the research unless the project looks "
               "nothing up",
               "practices" in json.dumps(decided("always", None).get("workers"))
               and "practices" not in json.dumps(decided("always", None, data={
                   "practices": {"lookup": "never"}}).get("workers")))
    check_that("a project running no worker is told the documents are kept all the same",
               "kept all the same" in str(decided("none", "13").get("reason")))
    check_that("an undeclared sibling under orchestration does not hold the stated mode back",
               decided("always", None, undeclared=["orchestration.typo"]).get("runs") is True)
    ok, detail = refused(lambda: decided("sometimes", None), "none of")
    check_that("a mode outside the alternation is refused", ok, detail)
    check_that("decide names the loaded plugin's scripts directory in every mode",
               all(answer.get("scripts") == HERE for answer in (
                   decided("none", "13"), decided("auto", "2"), decided("always", None))))

    # --- the documents ---
    with tempfile.TemporaryDirectory() as where:
        root = _scratch_repository(where)
        directory = os.path.join(where, "store", "7")
        kept_plan: dict[str, object] = {**_plan("7"), "tree": root}
        plan = json.dumps(kept_plan)
        ok, detail = refused(lambda: write(directory, root, "7", "research", "w1 found"),
                             "no plan is kept")
        check_that("the research is refused before a plan is kept", ok, detail)
        copy = os.path.join(where, "copy", "plugins", "mjolnir", "scripts")
        os.makedirs(copy)
        open(os.path.join(copy, "research.py"), "w", encoding="utf-8").close()
        for name, bad, fragment in (
                ("a plan naming a scripts directory other than the loaded plugin's",
                 {**_plan("7"), "scripts": copy}, "loaded plugin"),
                ("a plan for another item", _plan("8"), "not 7"),
                ("a plan with no worker", _plan("7", []), "no worker"),
                ("a plan whose brief states no boundaries",
                 _plan("7", [{"id": "w1", "slice": "code", "objective": "x", "boundaries": " ",
                              "output": "y"}]), "boundaries"),
                ("a plan past the code-reader cap",
                 _plan("7", [{"id": f"w{n}", "slice": "code", "objective": "x",
                              "boundaries": "y", "output": "z"} for n in range(1, 5)]), "cap"),
                ("a plan running a slice twice",
                 _plan("7", [{"id": f"w{n}", "slice": "tracker", "objective": "x",
                              "boundaries": "y", "output": "z"} for n in (1, 2)]), "twice"),
                ("a plan whose brief carries an extra key",
                 _plan("7", [{"id": "w1", "slice": "code", "objective": "x", "boundaries": "y",
                              "output": "z", "write": "a.txt"}]), "carries"),
                ("a plan with a relative scripts path",
                 {**_plan("7"), "scripts": "plugins/mjolnir/scripts"}, "absolute"),
                ("a plan with a relative skills root",
                 {**_plan("7"), "skills_root": "."}, "skills_root"),
                ("a plan naming no tree", _plan("7"), "lacks ['tree']"),
                ("a plan with a relative tree", {**_plan("7"), "tree": "."}, "tree is not"),
                ("a plan naming a tree other than the one it is kept against",
                 {**_plan("7"), "tree": os.path.dirname(root)}, "not the tree it is kept")):
            shaped: dict[str, object] = dict(_block(bad))
            if name != "a plan naming no tree":
                shaped.setdefault("tree", root)
            ok, detail = refused(_writer(directory, root, json.dumps(shaped)), fragment)
            check_that(f"{name} is refused", ok, detail)
        try:
            validate_plan({**_plan("7"), "scripts": copy, "tree": root}, "7", root)
            held_on_read = True
        except ResearchError:
            held_on_read = False
        check_that("a kept plan naming an earlier plugin location is still read", held_on_read)
        # ⛔ § 7's route to the person: the implementing leg's first write is refused on an
        # item the person writes by hand, and on one whose route went unread.
        ok, detail = refused(lambda: write(directory, root, "7", "plan", plan, person=True),
                             "routed to the person")
        check_that("⛔ a plan for an item routed to the person is refused", ok, detail)
        ok, detail = refused(lambda: write(directory, root, "7", "plan", plan, person=None),
                             "went unread")
        check_that("⛔ and so is one whose route went unread", ok, detail)
        write(directory, root, "7", "plan", plan)
        ok, detail = refused(lambda: write(directory, root, "7", "implementation", "step 1"),
                             "no research is kept")
        check_that("the implementation plan is refused before the research", ok, detail)
        ok, detail = refused(lambda: write(directory, root, "7", "research", "nothing named"),
                             "w1")
        check_that("research that names no findings for a worker is refused", ok, detail)
        with open(os.path.join(root, "a.txt"), "a", encoding="utf-8") as handle:
            handle.write("written while the workers ran\n")
        ok, detail = refused(lambda: write(directory, root, "7", "research", "w1 found it"),
                             "changed between the plan and the research")
        check_that("research over a tree that changed since the plan is refused", ok, detail)
        _git(root, "checkout", "--", "a.txt")
        import handback  # noqa: PLC0415 -- the hook that keeps a worker's findings

        handbacks = os.path.join(where, "handbacks")
        os.makedirs(handbacks)
        ok, detail = refused(lambda: write(directory, root, "7", "research",
                                           "## w1\nfound it at a.txt:1", handbacks=handbacks),
                             "w1: no kept hand-back")
        check_that("⛔ research from a worker whose findings the hand-back hook never kept is "
                   "refused", ok, detail)
        one_finding: dict[str, reader.Value] = {"what": "it", "where": "a.txt:1"}
        findings: dict[str, reader.Value] = {"worker": "w1", "findings": [one_finding],
                                             "unestablished": [], "outside": []}
        elsewhere, _digest = handback.keep(os.path.join(where, "hb"), "repo", "agent-other",
                                           "mjolnir:researcher", findings, "/another/tree")
        ok, detail = refused(lambda: write(directory, root, "7", "research",
                                           "## w1\nfound it at a.txt:1",
                                           handbacks=os.path.dirname(elsewhere)),
                             "w1: no kept hand-back")
        check_that("⛔ and so is research leaning on a w1 another item's tree kept", ok, detail)
        os.remove(elsewhere)
        kept, _digest = handback.keep(os.path.join(where, "hb"), "repo", "agent-w1",
                                      "mjolnir:researcher", findings, root)
        handbacks = os.path.dirname(kept)
        edited: dict[str, reader.Value] = dict(findings)
        edited["findings"] = []
        with open(kept, "w", encoding="utf-8") as handle:
            json.dump(edited, handle)
        ok, detail = refused(lambda: write(directory, root, "7", "research",
                                           "## w1\nfound it at a.txt:1", handbacks=handbacks),
                             "digest")
        check_that("⛔ and so is research from kept findings edited since their hand-back", ok,
                   detail)
        handback.keep(os.path.join(where, "hb"), "repo", "agent-w1", "mjolnir:researcher",
                      findings, root)
        write(directory, root, "7", "research", "## w1\nfound it at a.txt:1", handbacks=handbacks)
        check_that("the read is open before the implementation plan",
                   read(directory, root, "7").get("holds") is False)
        write(directory, root, "7", "implementation", ONE_STEP)
        early = read(directory, root, "7")
        check_that("⛔ the three documents without a test plan do not hold, what is missing named",
                   early.get("holds") is False
                   and early.get("missing") == ["condition", "tests"], str(early))
        _with_tests(directory, root)
        check_that("all four documents kept read as holding",
                   read(directory, root, "7").get("holds") is True)
        with open(os.path.join(root, "a.txt"), "a", encoding="utf-8") as handle:
            handle.write("the tree moved after the research\n")
        moved = read(directory, root, "7")
        check_that("documents over a tree the work moved forward still hold, the move reported",
                   moved.get("holds") is True and moved.get("moved") == ["worktree"]
                   and moved.get("stale") is False, str(moved))
        _git(root, "commit", "-q", "-am", "the work")
        committed = read(directory, root, "7")
        check_that("a commit on top of the plan's head is the work, and the documents hold",
                   committed.get("holds") is True and committed.get("stale") is False,
                   str(committed))
        bound: object = json.loads(_read_text(os.path.join(directory, FILES["binding"])))
        recut = dict(_block(bound))
        recut["head"] = "0" * 40
        _replace(os.path.join(directory, FILES["binding"]), json.dumps(recut))
        unrelated = read(directory, root, "7")
        check_that("⛔ documents over a head that does not descend from the plan's read as stale, "
                   "not holding", unrelated.get("holds") is False and unrelated.get("stale") is True,
                   str(unrelated))
        _git(root, "reset", "-q", "--hard", "HEAD~1")
        write(directory, root, "7", "plan", plan)
        cleared = read(directory, root, "7")
        check_that("a new plan clears what an earlier pass assembled, and keeps the condition",
                   cleared.get("research") is None and cleared.get("tests") is None
                   and cleared.get("condition") is not None, str(cleared))
        with open(os.path.join(root, "new.txt"), "w", encoding="utf-8") as handle:
            handle.write("untracked\n")
        ok, detail = refused(lambda: write(directory, root, "7", "research", "w1 found"),
                             "worktree")
        check_that("an untracked file written while the workers ran is refused", ok, detail)
        os.remove(os.path.join(root, "new.txt"))

        # --- the documents in the role's own window, and the practice note ---
        window: dict[str, object] = {**_plan("7", []), "mode": "none", "tree": root}
        crewed: dict[str, object] = dict(window)
        crewed["workers"] = _plan("7")["workers"]
        ok, detail = refused(_writer(directory, root, json.dumps(crewed)), "still names workers")
        check_that("a window plan naming workers is refused", ok, detail)
        moded: dict[str, object] = dict(window)
        moded["mode"] = "sometimes"
        ok, detail = refused(_writer(directory, root, json.dumps(moded)), "none of")
        check_that("a plan whose mode is outside the alternation is refused", ok, detail)
        write(directory, root, "7", "plan", json.dumps(window))
        write(directory, root, "7", "research", "read a.txt; nothing unestablished")
        note = os.path.join(where, "note.json")
        cites = f"Practices: the item's note\n{ONE_STEP}"
        ok, detail = refused(lambda: write(directory, root, "7", "implementation", cites, note),
                             "no practice note is kept")
        check_that("⛔ an implementation plan kept before the practice note is refused", ok,
                   detail)
        with open(note, "w", encoding="utf-8") as handle:
            handle.write("{}\n")
        ok, detail = refused(lambda: write(directory, root, "7", "implementation",
                                           ONE_STEP, note), "cites no practice note")
        check_that("an implementation plan that cites no practice note is refused", ok, detail)
        for against, where_it_is in (("specification", "docs/spec.md"), ("check", "lint.toml")):
            open_note: reader.Block = {"conflicts": [{
                "entry": "Speak GraphQL", "against": against, "where": where_it_is,
                "says": "only REST"}]}
            with open(note, "w", encoding="utf-8") as handle:
                json.dump(open_note, handle)
            ok, detail = refused(lambda: write(directory, root, "7", "implementation", cites,
                                               note), "waits for the person")
            check_that(f"⛔ a practice that contradicts a {against} stops the plan, both texts "
                       "named", ok and "Speak GraphQL" in detail and "only REST" in detail,
                       detail)
        answered_note: reader.Block = {"conflicts": [{
            "entry": "Speak GraphQL", "against": "check", "where": "lint.toml",
            "says": "only REST", "answer": "the practice holds"}]}
        with open(note, "w", encoding="utf-8") as handle:
            json.dump(answered_note, handle)
        write(directory, root, "7", "implementation", cites, note)
        _with_tests(directory, root)
        check_that("all four documents kept in the role's own window read as holding",
                   read(directory, root, "7").get("holds") is True)
        write(directory, root, "7", "plan", json.dumps(window))
        write(directory, root, "7", "research", "read a.txt")
        write(directory, root, "7", "implementation", ONE_STEP, None)
        _with_tests(directory, root)
        check_that("where § 59's step does not run, no note is asked of the plan",
                   read(directory, root, "7").get("holds") is True)

        # --- the implementation plan's step form ---
        for name, text, fragment in (
            ("a plan naming no step", "edit a.txt somewhere", "names no step"),
            ("a step naming no file", "1. edit a.txt — Check: git show reads it",
             "step 1 names no file"),
            ("a step naming no check", "1. edit a.txt — Files: a.txt", "step 1 names no check"),
            ("a later step naming neither", f"{ONE_STEP}\n2) and then b.txt",
             "step 2 names no file and no check"),
            ("a sub-numbered step", f"{ONE_STEP}\n2.1. rewrite the parser", "step 2.1 names"),
            ("a step behind a list marker", f"{ONE_STEP}\n- 3. add the tests", "step 3 names"),
            ("a step behind a heading", f"{ONE_STEP}\n### 4. wire the hook", "step 4 names"),
            ("a bold step", f"{ONE_STEP}\n**5.** and the docs", "step 5 names"),
        ):
            ok, detail = refused(partial(write, directory, root, "7", "implementation", text,
                                         None), fragment)
            check_that(f"⛔ {name} is refused, the step named", ok, detail)
        whole = (f"{ONE_STEP}\n"
                 "2. add b.txt — Files: b.txt — Check: `git ls-files b.txt` lists it")
        write(directory, root, "7", "implementation", whole, None)
        check_that("a plan whose every step names its files and its check is kept",
                   _read_text(os.path.join(directory, FILES["implementation"])) == whole)

        # --- a planner's draft ---
        drafted = draft(directory, "plan.json", "{'a': '$(x)'}\nline two")
        check_that("a draft is kept under the item's drafts directory, outside the tree",
                   drafted["path"] == os.path.join(directory, DRAFTS, "plan.json")
                   and _read_text(str(drafted["path"])) == "{'a': '$(x)'}\nline two",
                   str(drafted))
        for name, fragment in (("../escape", "one path segment"), ("a/b", "one path segment"),
                               (".hidden", "one path segment")):
            ok, detail = refused(partial(draft, directory, name, "text"), fragment)
            check_that(f"⛔ a draft named {name!r} is refused", ok, detail)
        ok, detail = refused(lambda: draft(directory, "empty.md", "  \n"), "empty")
        check_that("an empty draft is refused", ok, detail)
        short = str(draft(directory, "short.md", "1. edit a.txt")["path"])
        ok, detail = refused(partial(write, directory, root, "7", "implementation",
                                     _read_text(short), None, source=short), "names no file")
        check_that("⛔ a refused document's draft stays, to be fixed",
                   ok and os.path.isfile(short), detail)
        spent = str(draft(directory, "research.md", "what was read")["path"])
        drop_draft(directory, spent)
        check_that("⛔ the draft of a document kept before the last goes, and no other draft does",
                   not os.path.exists(spent) and os.path.isfile(short))
        elsewhere = os.path.join(where, "mine.md")
        _replace(elsewhere, whole)
        drop_draft(directory, elsewhere)
        check_that("⛔ a document handed over from outside the drafts is not removed, and takes no "
                   "draft with it", os.path.isfile(elsewhere) and os.path.isfile(short))
        linked, link = str(draft(directory, "linked.md", "x")["path"]), elsewhere + ".link"
        os.symlink(linked, link)
        drop_draft(directory, link)
        check_that("⛔ a draft handed over through a link is the file removed, never the link",
                   os.path.islink(link) and not os.path.exists(linked))
        waiting = str(draft(directory, "tests.json", "{}")["path"])
        drafted_plan = str(draft(directory, "implementation.md", whole)["path"])
        write(directory, root, "7", "implementation", whole, None,
              source=drafted_plan)
        check_that("⛔ keeping the implementation plan leaves the test plan's draft, which is kept "
                   "after it",
                   not os.path.exists(drafted_plan) and os.path.isfile(waiting))
        _with_tests(directory, root, source=elsewhere)
        check_that("⛔ a test plan handed over from elsewhere clears the drafts too, and stays "
                   "where it stood",
                   os.path.isfile(elsewhere)
                   and not os.path.exists(os.path.join(directory, DRAFTS)))
        draft(directory, "left.md", "x")
        final = str(draft(directory, "tests.json", "{}")["path"])
        _with_tests(directory, root, source=final)
        check_that("⛔ the test plan ends the design stage, so every draft goes with it",
                   not os.path.exists(os.path.join(directory, DRAFTS))
                   and os.path.isfile(os.path.join(directory, FILES["tests"])))
        # --- a deeper round, and the rejected-set record ---
        quiet: reader.Block = {"orchestration": {"research": "none"}}
        deeper = decide(quiet, [], "implement", None, False, deeper=True)
        slices = [_block(one).get("slice") for one in _items(deeper.get("workers"))]
        check_that("a deeper round under `none` runs workers: code readers, the tracker and the web",
                   deeper.get("runs") is True and all(name in slices for name in DEEPER_SLICES),
                   str(deeper))
        unestimated = decide({"orchestration": {"research": "auto"}}, [], "implement", None,
                             False, deeper=True)
        check_that("a deeper round under `auto` for an item with no estimate runs workers",
                   unestimated.get("runs") is True, str(unestimated))
        filing = decide(quiet, [], "file", None, False, deeper=True)
        check_that("a deeper round runs at the filing role's point too", filing.get("runs") is True,
                   str(filing))
        ok, detail = refused(lambda: decide(quiet, [], "file", None, False), "only a deeper round")
        check_that("the filing role's point runs nothing but a deeper round", ok, detail)
        briefs: list[dict[str, object]] = [
            {"id": f"w{index}", "slice": name, "objective": "o", "boundaries": "b", "output": "f"}
            for index, name in enumerate(("code", "tracker", "web"), 1)]
        deep_plan: dict[str, object] = {**_plan("7", briefs), "mode": DEEPER, "tree": root}
        planted_idle: dict[str, object] = {**deep_plan, "workers": []}
        ok, detail = refused(_writer(directory, root, json.dumps(planted_idle)),
                             "names no worker")
        check_that("⛔ planted: a deeper round's plan that runs no worker is refused", ok, detail)
        planted_blind: dict[str, object] = {**deep_plan, "workers": briefs[:2]}
        ok, detail = refused(_writer(directory, root, json.dumps(planted_blind)), "no web")
        check_that("⛔ planted: a deeper round's plan with no web slice is refused", ok, detail)
        record_dir = os.path.join(where, "record")
        os.makedirs(record_dir)
        first_given: dict[str, object] = {
            "question": "Which store?", "options": ["Keep it in the tree", "Keep it in memory"],
            "reason": "both lose it"}
        first = json.dumps(first_given)
        reject(record_dir, first)
        ok, detail = refused(lambda: reject(record_dir, first), "outcome is not kept")
        check_that("a second rejection before the round's outcome is kept is refused", ok, detail)
        write(directory, root, "7", "plan", json.dumps(window))
        with open(os.path.join(directory, FILES[REJECTED]), "w", encoding="utf-8") as handle:
            handle.write(_read_text(os.path.join(record_dir, FILES[REJECTED])))
        ok, detail = refused(lambda: write(directory, root, "7", "plan", json.dumps(deep_plan),
                                           removes=(*PASS_DOCUMENTS, REJECTED)),
                             "rejected-set record")
        check_that("⛔ planted: a plan write that deletes the record with the research is refused",
                   ok, detail)
        write(directory, root, "7", "plan", json.dumps(deep_plan))
        survived = rejected_read(directory)
        check_that("a round-two plan leaves the round-one record whole",
                   survived.get("rejected") == ["Keep it in the tree", "Keep it in memory"]
                   and survived.get("awaits") == "outcome", str(survived))
        research_path = os.path.join(record_dir, "research.md")
        plan_path = os.path.join(record_dir, FILES["plan"])
        found = "w1 found the store under `scripts/config.py:40` and nothing else\n"
        good: dict[str, object] = {"options": [
            {"option": "Keep it in the store",
             "finding": {"what": "the store", "where": "scripts/config.py:40"}}]}
        for name, plan_mode, research_text in (
                ("an outcome with no deeper plan kept since the rejection", "none", found),):
            with open(plan_path, "w", encoding="utf-8") as handle:
                handle.write(json.dumps(_mode(plan_mode)))
            with open(research_path, "w", encoding="utf-8") as handle:
                handle.write(research_text)
            ok, detail = refused(_outcome_of(record_dir, good, research_path), "no `mode: deeper`")
            check_that(f"⛔ planted: {name} is refused", ok, detail)
        with open(plan_path, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(_mode(DEEPER)))
        stale = os.path.getmtime(plan_path) - 60
        os.utime(research_path, (stale, stale))
        ok, detail = refused(_outcome_of(record_dir, good, research_path), "kept before")
        check_that("⛔ planted: research kept before the rejection is refused", ok, detail)
        with open(research_path, "w", encoding="utf-8") as handle:
            handle.write(found)
        outcomes: dict[str, tuple[dict[str, object], str]] = {
            "an outcome with no option and no dead end": ({}, "no option outside"),
            "a rejected option again, case and spacing changed": (
                {"options": [{"option": "keep  it IN the tree",
                              "finding": {"what": "x", "where": "scripts/config.py:40"}}]},
                "rejected"),
            "an option citing no finding": ({"options": [{"option": "Keep it in the store"}]},
                                            "cites no finding"),
            "an option citing a finding this round's research does not name": (
                {"options": [{"option": "Keep it in the store",
                              "finding": {"what": "x", "where": "elsewhere.py:1"}}]},
                "nothing this round kept"),
            "a dead end naming no search": ({"dead_end": {"searched": [], "question": "Which?"}},
                                            "names no search"),
            "a dead end whose question offers a rejected option": (
                {"dead_end": {"searched": ["scripts/"], "question":
                              "Should it Keep it in memory after all?"}}, "offers the rejected"),
        }
        for name, (given, fragment) in outcomes.items():
            ok, detail = refused(_outcome_of(record_dir, given, research_path), fragment)
            check_that(f"⛔ planted: {name} is refused", ok, detail)
        dead: dict[str, object] = {"dead_end": {
            "searched": ["scripts/config.py", "tracker: 'store'"],
            "question": "Should it keep it in memoryless mode, or which direction is missing?"}}
        kept_dead = outcome(record_dir, json.dumps(dead), research_path)
        check_that("a dead end naming its searches, its question carrying a rejected option's "
                   "words only inside others, is admitted", kept_dead.get("ends") == "dead_end",
                   str(kept_dead))
        second_given: dict[str, object] = {"question": "Which?", "options": ["A third way"],
                                           "reason": None}
        reject(record_dir, json.dumps(second_given))
        with open(plan_path, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(_mode(DEEPER)))
        with open(research_path, "w", encoding="utf-8") as handle:
            handle.write(found)
        kept_good = outcome(record_dir, json.dumps(good), research_path)
        check_that("an option outside the rejected set citing this round's finding is admitted",
                   kept_good.get("ends") == "options", str(kept_good))
        session_store = session_dir(where, root, "file", "s-1")
        os.makedirs(session_store)
        reject(session_store, first)
        check_that("a record kept against the role and the session reads back for the next question",
                   rejected_read(session_dir(where, root, "file", "s-1")).get("rejected")
                   == ["Keep it in the tree", "Keep it in memory"])
        reports = os.path.join(where, "round-reports")
        os.makedirs(reports)
        ok, detail = refused(_outcome_of(session_store, good, None, reports),
                             "no worker's report")
        check_that("⛔ planted: a session-scope outcome with no worker's report since the "
                   "rejection is refused", ok, detail)
        with open(os.path.join(reports, "a1.json"), "w", encoding="utf-8") as handle:
            report: dict[str, object] = {"worker": "w1", "findings": [
                {"what": "the store", "where": "scripts/config.py:40"}]}
            handle.write(json.dumps(report))
        sourceless: dict[str, object] = {"options": [
            {"option": "In the store", "finding": {"what": "remembered", "where": "?"}}]}
        ok, detail = refused(_outcome_of(session_store, sourceless, None, reports),
                             "nothing this round kept")
        check_that("⛔ planted: a session-scope option citing a source no report names is refused",
                   ok, detail)
        kept_session = outcome(session_store, json.dumps(good), None, reports)
        check_that("a session-scope option citing a worker's report is admitted",
                   kept_session.get("ends") == "options", str(kept_session))

    import _choices_suite
    import _frozen_suite
    import _test_plan_suite

    _choices_suite.cases(check_that)
    _test_plan_suite.cases(check_that)
    _frozen_suite.cases(check_that)
    import corrections
    import item_sections

    with tempfile.TemporaryDirectory() as one, tempfile.TemporaryDirectory() as two, \
            tempfile.TemporaryDirectory() as three:
        corrections.suite(
            check_that,
            item_sections._a_project(one),
            item_sections._a_project(two, carrier_none=True),
            item_sections._a_project(three, addendum="Added {date}"))
    with tempfile.TemporaryDirectory() as where:
        root = _scratch_repository(where)
        directory = os.path.join(where, "kept")
        handbacks = os.path.join(where, "handbacks")
        os.makedirs(handbacks)

        def implementing() -> Callable[[], object]:
            return lambda: write(directory, root, "7", "implementation", ONE_STEP,
                                 handbacks=handbacks)

        planned = {**_plan("7", []), "mode": "none", "tree": root}
        write(directory, root, "7", "plan", json.dumps(planned))
        write(directory, root, "7", "research", "what was read", handbacks=handbacks)
        path = os.path.join(directory, FILES[CORRECTIONS])
        document = {"item": "7", "condition": {"outcome": "Outcome",
                                               "acceptance": "Acceptance check"},
                    "corrections": [{"old": "`lib/old_test.py`", "new": "`lib/new_test.py`",
                                     "where": "lib/new_test.py:1", "changes": "criterion"}]}
        with tempfile.TemporaryDirectory() as project:
            bare = item_sections._a_project(project, carrier_none=True)
            corrections.add(path, bare, "7", corrections.SAMPLE, document)
            check_that("⛔ the implementation plan is refused while a correction is open",
                       *refused(implementing(), "the person has not answered"))
            write(directory, root, "7", "plan", json.dumps(planned))
            write(directory, root, "7", "research", "what was read", handbacks=handbacks)
            check_that("a new plan leaves the record of corrections in place",
                       len(corrections.open_entries(corrections.load(path))) == 1)
            check_that("⛔ and a plan whose keeping would clear it is refused", *refused(
                lambda: write(directory, root, "7", "plan", json.dumps(planned),
                              removes=(*PASS_DOCUMENTS, CORRECTIONS)), "record of corrections"))
            corrections.answer(path, None, "c1", corrections.DECLINED, "leave it", "a person")
            implementing()()
            _with_tests(directory, root)
            held = read(directory, root, "7", handbacks)
            check_that("one the person declined lets the plan through, and the documents hold",
                       held["holds"] is True and held["corrections"] == [], str(held))
            again = {**document, "corrections": [{
                "old": "`lib/old.py`", "new": "`lib/new.py`", "where": "lib/new.py:1",
                "changes": "fact"}]}
            corrections.add(path, bare, "7", corrections.SAMPLE, again)
            held = read(directory, root, "7", handbacks)
            check_that("⛔ a correction found after the plan was kept stops the documents holding",
                       held["holds"] is False and "not written yet" in str(held["corrections"]),
                       str(held))
            check_that("⛔ and a fact not written yet refuses the plan as well",
                       *refused(implementing(), "not written yet"))
            check_that("⛔ and the test plan with it",
                       *refused(lambda: _with_tests(directory, root), "not written yet"))
            corrections.write(path, corrections.FakeTracker(corrections.SAMPLE), bare, "7",
                              stated={"outcome": "Outcome", "acceptance": "Acceptance check"})
            implementing()()
        import handback

        handed: dict[str, object] = {"worker": "planner", "findings": [], "corrections": [
            {"old": "a line nobody kept", "new": "x", "where": "y", "changes": "fact"}]}
        reported_at = os.path.join(handbacks, "one.json")
        _replace(reported_at, json.dumps(handed))
        from_tree: dict[str, object] = {"tree": root}
        _replace(reported_at[:-len(".json")] + handback.RECORD, json.dumps(from_tree))
        check_that("⛔ a correction a planner reported and nobody kept refuses the plan",
                   *refused(implementing(), "a line nobody kept"))
        _replace(path, "not a record")
        try:
            read(directory, root, "7", handbacks)
            unreadable = "it was read"
        except Unreadable as error:
            unreadable = str(error)
        check_that("⛔ a record of corrections that cannot be read is named, never passed over",
                   "could not be read" in unreadable, unreadable)

    planner_may = f"python3 {os.path.join(HERE, 'research.py')} "
    for operation, who, admitted_to in (
            ("correction --item 7 --file x", PLANNER, True), ("corrections --item 7", PLANNER, True),
            ("corrections --item 7", WORKER, True), ("correction --item 7 --file x", WORKER, False),
            ("answer-correction --item 7 --id c1", PLANNER, False),
            ("choice --item 7 --file x", PLANNER, True), ("choices --item 7", PLANNER, True),
            ("drop-choice --item 7 --id d1", PLANNER, True), ("choices --item 7", WORKER, True),
            ("choice --item 7 --file x", WORKER, False),
            ("read-choice --item 7 --id d1", PLANNER, False),
            ("answer-choice --item 7 --id d1", PLANNER, False),
            ("write-corrections --item 7", PLANNER, False)):
        why = refusal(planner_may + operation, here, agent=who)
        check_that(f"{'' if admitted_to else '⛔ '}`{operation.split()[0]}` is "
                   f"{'admitted to' if admitted_to else 'refused to'} {who}",
                   (why is None) is admitted_to, str(why))

    print(f"{'FAILED' if failures else 'passed'}: {failures} failure(s)")
    return 1 if failures else 0


def _with_tests(directory: str, root: str, source: str | None = None) -> None:
    keep_condition(directory, root, "7", "acceptance", ["a.txt is edited"], "none", None, None)
    planned: dict[str, object] = {
        "format": 1, "item": "7", "no_suite": "planted", "criteria": [
            {"id": "c1", "text": "a.txt is edited", "units": [{"checks": "the edit is there"}]}]}
    write(directory, root, "7", "tests", json.dumps(planned),
          suite={"stated": False, "reason": "planted"}, source=source)


def _mode(mode: str) -> dict[str, object]:
    """A plan document carrying only its mode, which is all `outcome` reads of it."""
    return {"mode": mode}


def _outcome_of(directory: str, given: dict[str, object], research: str | None,
                handbacks: str | None = None) -> Callable[[], object]:
    """An outcome for the suite to hand `refused`, bound now rather than when it runs."""
    return lambda: outcome(directory, json.dumps(given), research, handbacks)


# An implementation plan of one step in the form: the file it writes and the check.
ONE_STEP = "1. edit a.txt — Files: a.txt — Check: `git show HEAD:a.txt` reads the edit"


def _writer(directory: str, root: str, text: str) -> Callable[[], object]:
    """A plan write for the suite to hand `refused`, bound now rather than when it runs."""
    return lambda: write(directory, root, "7", "plan", text)


class _Sink:
    """A stream the guard writes its answer to, kept for the suite to read."""

    def __init__(self) -> None:
        self.text = ""

    def write(self, text: str) -> int:
        self.text += text
        return len(text)


class _Source:
    """A stream holding one payload, for the suite to hand the guard."""

    def __init__(self, text: str) -> None:
        self.text = text

    def read(self) -> str:
        return self.text


def _answer_text(text: str) -> str:
    out = _Sink()
    hook(_Source(text), out)
    return out.text


def _crashing(payload: dict[str, object]) -> object:
    """The guard's answer where reading the call raised, standing in for any failure in it."""
    def explode(payload: dict[str, object], scripts: str) -> dict[str, object]:
        raise RuntimeError("planted")

    out = _Sink()
    hook(_Source(json.dumps(payload)), out, answer=explode)
    if not out.text:
        return {}
    loaded: object = json.loads(out.text)
    return loaded


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, self_test))
