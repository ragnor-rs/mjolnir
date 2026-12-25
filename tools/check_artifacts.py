#!/usr/bin/env python3
"""Hold the table of what the roles write to the scripts that write it.

`docs/artifacts.md` lists every artifact with who writes it, who reads it, when, and what was
decided where nobody reads it. This holds four things about it:

  * a script that reaches one of the clone's stores is named in one of the document's two tables;
  * a store directory a script names in a `SUBDIR` constant stands in the `Where` column;
  * a row states its writer and its time, and a reader or a decision;
  * a script the tables name exists.

What it cannot hold is stated in docs/single-source-of-truth.md, under *The artifacts, against the
scripts that write them*, and is not repeated here.

⛔ A document that is missing, or whose tables cannot be found, is red and never an empty table that
holds: with nothing read, every other rule here would pass.

Usage:
    check_artifacts.py              hold the tree
    check_artifacts.py --self-test  assert every rule reddens on its planted violation, then hold
                                    the tree
"""

from __future__ import annotations

import ast
import re
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
DOCUMENT = "docs/artifacts.md"
SCRIPTS = re.compile(r"^plugins/mjolnir/(?:scripts/|skills/[^/]+/scripts/).*\.py$")

ARTIFACTS = "## The artifacts"
NO_ARTIFACT = "## Scripts that reach a store and write no artifact"
COLUMNS = ("Artifact", "Where", "Written by", "Read by", "When", "Decision")
DECISIONS = ("Dropped", "Made smaller", "Kept")
NOBODY = ("", "-", "–", "nobody")

# What a script calls or names to find a store. A reader is caught with a writer, and is meant to
# be: the table names both.
REACHES = frozenset({
    "record_store", "save_store", "run_record_store", "RECORDS", "SAVE_STORE_DEFAULT", "PLAN_DIR",
    "plan_path", "path_for", "common_dir", "_common_dir", "common_directory",
    # The path of one item's file, which another carrier hands out ready made.
    "store_path", "item_dir",
})
# A module that asks git for the shared directory and names the toolkit's folder resolves a store
# by itself. The first alone is how two trees are told to be one repository.
OWN_RESOLVER = frozenset({"--git-common-dir", "mjolnir"})
STORE_PATH = re.compile(r"^mjolnir/(?:records|artifacts|plans|loads)(?:/|$)")
SCRIPT_NAME = re.compile(r"`([A-Za-z_][A-Za-z0-9_]*\.py)(?: [^`]*)?`")
CODE = re.compile(r"`([^`]+)`")


class Table(NamedTuple):
    """The document as read: the artifact rows, every script it names, and what is wrong."""

    rows: list[dict[str, str]]
    scripts: set[str]
    problems: list[str]


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _section(text: str, heading: str) -> list[str] | None:
    """The table lines under one heading, header and rule first, or None where it is not there."""
    lines = text.splitlines()
    if heading not in lines:
        return None
    found: list[str] = []
    for line in lines[lines.index(heading) + 1:]:
        if line.startswith("## "):
            break
        if line.startswith("|"):
            found.append(line)
    return found if len(found) > 2 else None


def read_table(text: str) -> Table:
    """The document's two tables, or the problem that keeps them from being read."""
    listed, others = _section(text, ARTIFACTS), _section(text, NO_ARTIFACT)
    problems = [
        f"{DOCUMENT}: no table with rows under `{heading}`"
        for heading, found in ((ARTIFACTS, listed), (NO_ARTIFACT, others)) if found is None
    ]
    if listed is None or others is None:
        return Table([], set(), problems)
    if tuple(_cells(listed[0])) != COLUMNS:
        return Table([], set(), [f"{DOCUMENT}: the artifact table's columns are not "
                                 f"{', '.join(COLUMNS)}"])
    rows: list[dict[str, str]] = []
    for line in listed[2:]:
        cells = _cells(line)
        if len(cells) != len(COLUMNS):
            problems.append(f"{DOCUMENT}: a row of {len(cells)} cells, not {len(COLUMNS)}: "
                            f"{line[:60]}")
            continue
        rows.append(dict(zip(COLUMNS, cells)))
    scripts = {line[found.start(1):found.end(1)] for line in [*listed[2:], *others[2:]]
               for found in SCRIPT_NAME.finditer(line)}
    return Table(rows, scripts, problems)


def reaches_a_store(tree: ast.Module) -> bool:
    """Whether a module names a store's resolver, spells a store's path, or resolves one itself."""
    spelled = {node.value for node in ast.walk(tree)
               if isinstance(node, ast.Constant) and isinstance(node.value, str)}
    if spelled >= OWN_RESOLVER:
        return True
    for node in ast.walk(tree):
        if isinstance(node, ast.alias) and node.name in REACHES:
            return True
        if isinstance(node, ast.Name) and node.id in REACHES:
            return True
        if isinstance(node, ast.Attribute) and node.attr in REACHES:
            return True
        if isinstance(node, ast.FunctionDef) and node.name in REACHES:
            return True
        if isinstance(node, ast.Constant) and isinstance(node.value, str) \
                and STORE_PATH.match(node.value):
            return True
    return False


def store_directories(tree: ast.Module) -> list[str]:
    """Each store directory a module names in a top-level `SUBDIR` or `..._SUBDIR` constant."""
    found: list[str] = []
    for node in tree.body:
        targets = node.targets if isinstance(node, ast.Assign) else \
            [node.target] if isinstance(node, ast.AnnAssign) else []
        value = node.value if isinstance(node, (ast.Assign, ast.AnnAssign)) else None
        if not isinstance(value, ast.Constant) or not isinstance(value.value, str):
            continue
        if any(isinstance(one, ast.Name) and (one.id == "SUBDIR" or one.id.endswith("_SUBDIR"))
               for one in targets):
            found.append(value.value)
    return found


def check(document: str | None, modules: dict[str, str], known: set[str]) -> list[str]:
    """Every way the document and the scripts disagree; empty where they hold."""
    if document is None:
        return [f"{DOCUMENT}: not found, so what the roles write is listed nowhere"]
    table = read_table(document)
    problems = list(table.problems)
    if not table.rows:
        return problems
    for row in table.rows:
        name = row["Artifact"] or "(a row with no name)"
        for column in ("Artifact", "Where", "Written by", "When"):
            if row[column].lower() in NOBODY:
                problems.append(f"{DOCUMENT}: `{name}` states nothing under {column}")
        decided = row["Decision"].startswith(DECISIONS)
        if row["Read by"].lower() in NOBODY and not decided:
            problems.append(f"{DOCUMENT}: `{name}` has no reader and no decision opening on "
                            f"{', '.join(DECISIONS)}")
        if row["Decision"] and not decided:
            problems.append(f"{DOCUMENT}: the decision on `{name}` opens on none of "
                            f"{', '.join(DECISIONS)}")
    placed = {part for row in table.rows for found in CODE.finditer(row["Where"])
              for part in row["Where"][found.start(1):found.end(1)].split("/")}
    for path, source in sorted(modules.items()):
        try:
            tree = ast.parse(source)
        except SyntaxError as error:
            problems.append(f"{path}: does not parse ({error.msg}), so what it writes is unread")
            continue
        if not reaches_a_store(tree):
            continue
        name = path.rsplit("/", 1)[-1]
        if name not in table.scripts:
            problems.append(f"{path}: reaches a store and is named in neither table of {DOCUMENT}: "
                            "add the row of what it writes, with who reads it and when")
        problems.extend(
            f"{path}: keeps files under `{directory}`, which no `Where` cell of {DOCUMENT} names"
            for directory in store_directories(tree) if directory not in placed
        )
    problems.extend(f"{DOCUMENT}: names `{name}`, which is no script here"
                    for name in sorted(table.scripts - known))
    return problems


def tree_inputs(root: Path) -> tuple[str | None, dict[str, str], set[str]]:
    """The document, the scripts held to it, and the name of every script tracked here."""
    listed = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "*.py"],
        check=True, capture_output=True, text=True,
    ).stdout.split("\0")
    tracked = [path for path in listed if path and (root / path).is_file()]
    modules = {path: (root / path).read_text(encoding="utf-8")
               for path in tracked if SCRIPTS.match(path)}
    document = root / DOCUMENT
    text = document.read_text(encoding="utf-8") if document.is_file() else None
    return text, modules, {path.rsplit("/", 1)[-1] for path in tracked}


def hold(root: Path) -> list[str]:
    """Hold one tree, a tree with no script to hold being a red and never a pass."""
    document, modules, known = tree_inputs(root)
    if not modules:
        return ["no script is tracked under plugins/mjolnir, so nothing was held"]
    return check(document, modules, known)


# --- the self-test ---------------------------------------------------------

HEAD = "| " + " | ".join(COLUMNS) + " |\n|---|---|---|---|---|---|\n"
GOOD_ROW = "| Note | `records/notes` | `writer.py` | `reader.py show` | each save | |\n"
OTHERS = (f"\n{NO_ARTIFACT}\n\n| Script | What it does there |\n|---|---|\n"
          "| `finder.py` | finds it |\n")
WRITER = 'SUBDIR = "notes"\n\n\ndef keep(ledger):\n    return ledger.record_store()\n'


def _planted(rows: str, others: str = OTHERS) -> str:
    return f"# Planted\n\n{ARTIFACTS}\n\n{HEAD}{rows}{others}"


def self_test() -> int:
    """Every rule against its planted violation, each beside the green plant it departs from."""
    failures = 0
    at = "plugins/mjolnir/scripts/"
    modules = {f"{at}writer.py": WRITER, f"{at}reader.py": "import writer\nprint(writer.SUBDIR)\n",
               f"{at}finder.py": "def common_directory():\n    return None\n"}
    known = {"writer.py", "reader.py", "finder.py"}

    def plant(name: str, document: str | None, extra: dict[str, str], wanted: str | None) -> None:
        nonlocal failures
        found = check(document, {**modules, **extra},
                      known | {path.rsplit("/", 1)[-1] for path in extra})
        ok = not found if wanted is None else any(wanted in one for one in found)
        print(f"  {'ok  ' if ok else 'FAIL'}  {name}" + ("" if ok else f": {found}"))
        failures += 0 if ok else 1

    good = _planted(GOOD_ROW)
    plant("a whole table holds", good, {}, None)
    plant("a script that reaches no store needs no row", good,
          {f"{at}plain.py": 'print("mjolnir and records")\n'}, None)
    for how, source in (
        ("the record store", "import ledger\nledger.record_store()\n"),
        ("the save store", "import config\nconfig.save_store()\n"),
        ("a run's own store", "from config import run_record_store\nrun_record_store()\n"),
        ("a path spelled out", 'WHERE = "mjolnir/records/quiet"\n'),
        ("a resolver under another name", "from ledger import record_store as kept\nkept()\n"),
        ("another carrier's path", "import practices\npractices.store_path()\n"),
        ("its own question to git", 'ASKED = "--git-common-dir"\nINTO = ("mjolnir", "records")\n'),
    ):
        plant(f"⛔ a script writing through {how} and missing from the table is red", good,
              {f"{at}quiet.py": source}, "quiet.py: reaches a store")
    plant("⛔ and so is one a skill carries", good,
          {"plugins/mjolnir/skills/x/scripts/quiet.py": "import ledger\nledger.record_store()\n"},
          "quiet.py: reaches a store")
    plant("⛔ a store directory no row names is red, though its script is named", good,
          {f"{at}finder.py": 'NEW_SUBDIR = "extra"\n\n\ndef common_directory():\n    return 1\n'},
          "keeps files under `extra`")
    plant("a script that only asks which repository a tree is of needs no row", good,
          {f"{at}same.py": 'ASKED = "--git-common-dir"\n'}, None)
    plant("⛔ a script that does not parse is unread, never passed", good,
          {f"{at}broken.py": "def (:\n"}, "does not parse")
    for reader in ("nobody", "", "-"):
        plant(f"⛔ a row whose reader reads {reader!r} and with no decision is red",
              _planted(GOOD_ROW
                       + f"| Lost | `records/notes` | `writer.py` | {reader} | daily | |\n"),
              {}, "`Lost` has no reader")
    plant("a row nobody reads holds once its decision is stated",
          _planted(GOOD_ROW + "| Lost | `records/notes` | `writer.py` | nobody | daily | "
                   "Kept: a person may ask |\n"), {}, None)
    plant("⛔ a decision in other words is red",
          _planted(GOOD_ROW
                   + "| Lost | `records/notes` | `writer.py` | nobody | daily | maybe |\n"),
          {}, "opens on none of")
    plant("⛔ a row with no writer is red",
          _planted(GOOD_ROW + "| Lost | `records/notes` | | `reader.py` | daily | |\n"),
          {}, "`Lost` states nothing under Written by")
    plant("⛔ a row with no time is red",
          _planted(GOOD_ROW + "| Lost | `records/notes` | `writer.py` | `reader.py` | | |\n"),
          {}, "`Lost` states nothing under When")
    plant("⛔ a row naming a script that is not here is red",
          _planted(GOOD_ROW + "| Lost | `records/notes` | `gone.py` | `reader.py` | daily | |\n"),
          {}, "names `gone.py`")
    plant("⛔ a row short of a cell is red",
          _planted(GOOD_ROW + "| Lost | `records/notes` | `writer.py` | daily |\n"), {},
          "a row of 4 cells")
    plant("⛔ a document that is not there is red", None, {}, "not found")
    plant("⛔ a document with no table is red", "# Planted\n", {}, "no table with rows")
    plant("⛔ a table with no row is red", _planted(""), {}, "no table with rows")
    plant("⛔ a table with other columns is red", good.replace("| When |", "| Then |"), {},
          "columns are not")
    return failures


def main(argv: list[str]) -> int:
    if argv not in ([], ["--self-test"]):
        print(__doc__, file=sys.stderr)
        return 2
    failures = self_test() if argv else 0
    problems = hold(ROOT)
    for problem in problems:
        print(f"  {problem}")
    if not problems:
        print(f"{DOCUMENT} names every script that reaches a store, and every row is whole.")
    return 1 if failures or problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
