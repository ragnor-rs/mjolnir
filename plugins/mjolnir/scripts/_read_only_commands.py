from __future__ import annotations

INTERPRETERS = ("python3", "python")

# The plugin's own scripts a worker may run, and the subcommands of each that
# write nothing. `None` admits the script with any arguments but the refused
# flags below; a tuple admits only those first arguments.
SCRIPTS: dict[str, tuple[str, ...] | None] = {
    "config.py": None,
    "port.py": None,
    "spec_corpus.py": None,
    "close_out.py": None,
    "built.py": ("decide", "form", "check"),
    "boundary.py": ("read", "env"),
    "claim.py": ("status", "name"),
    "load.py": ("where", "session", "replay"),
    "ledger.py": ("read", "path", "form"),
    "critic.py": ("form",),
    "approach.py": ("decide", "form", "read"),
    "research.py": ("decide", "form", "path", "read", "corrections", "choices"),
}

# The planner's scripts: every read a worker may run, and the commands whose writes land in
# the research store or the practice note. ⛔ `practices.py record` is not one: it writes the
# project's record in the tree, which the session does from what the planner reports.
# `boundary.py write` is the outward check § 59's lookup runs on its questions before a web
# reader is sent them: it reads the file and prints a verdict, and writes nothing. It is
# admitted in that one form and no other, which `_outward_check_reason` holds.
PLANNER_SCRIPTS: dict[str, tuple[str, ...] | None] = {
    **SCRIPTS,
    "boundary.py": ("read", "env", "write"),
    "research.py": ("decide", "form", "path", "read", "write", "draft", "corrections",
                    "correction", "choices", "choice", "drop-choice"),
    "practices.py": ("decide", "form", "check", "read", "keep", "questions", "list", "show"),
}

# The one surface a planner's outward check names: § 59's lookup sends its questions to a web
# reader, and a check aimed at any other surface is a write this worker does not make.
OUTWARD_SURFACE = "a web search"

OUTWARD_FORM = ("`boundary.py write` is admitted to a planner only as the lookup's outward "
                f"check, `--file <the questions> --surface '{OUTWARD_SURFACE}' --no-project`")


def _outward_check_reason(args: list[str]) -> str | None:
    """Why a planner's `boundary.py write` with these arguments after `write` is refused, or None
    where it is the lookup's outward check: `--file` with a value, `--surface` naming the web
    search, and a bare `--no-project`, each once and spelled whole. ⛔ An abbreviation is refused
    rather than resolved, though the parser would accept it: only the reviewed form is admitted."""
    seen: dict[str, str | None] = {}
    at = 0
    while at < len(args):
        arg = args[at]
        name, joined, value = arg.partition("=")
        if name not in ("--file", "--surface", "--no-project"):
            return f"{OUTWARD_FORM}, and `{name}` is not one of those"
        if name in seen:
            return f"{OUTWARD_FORM}, and `{name}` is given twice"
        if name == "--no-project":
            if joined:
                return f"{OUTWARD_FORM}, and `--no-project` takes no value"
            seen[name] = None
            at += 1
            continue
        if not joined:
            if at + 1 >= len(args):
                return f"{OUTWARD_FORM}, and `{name}` has no value"
            value = args[at + 1]
            at += 2
        else:
            at += 1
        if not value or value.startswith("-"):
            return f"{OUTWARD_FORM}, and `{name}` has no value"
        seen[name] = value
    missing = [name for name in ("--file", "--surface", "--no-project") if name not in seen]
    if missing:
        return f"{OUTWARD_FORM}, and {', '.join(f'`{name}`' for name in missing)} is missing"
    if seen["--surface"] != OUTWARD_SURFACE:
        return f"{OUTWARD_FORM}, and `--surface` names {seen['--surface']!r}"
    return None


# Flags refused on every script: a suite builds scratch repositories, and the
# rest each write through the tracker, the baseline or the grouping. ⛔ Refused
# in every spelling the script's parser accepts, and argparse accepts any
# unique prefix of a long flag, so an abbreviation of one is refused too.
REFUSED_FLAGS = ("--self-test", "--stamp", "--create", "--advance-to", "--revert-on",
                 "--mark-released", "--intend", "--landing-text", "--as-writer")

# A script's own flag that is also a prefix of a refused one, admitted because a
# parser matches a flag spelled whole before it tries it as an abbreviation.
WHOLE_FLAGS = ("--in",)

# The one flag a script takes before its subcommand. Its value is skipped when
# the subcommand is read, or the value would be read as the subcommand.
GLOBAL_FLAG = "--skills-root"

# The port operations that read. ⛔ Every other operation writes, or reports a
# write it would make, and is refused.
READ_OPERATIONS = ("read_item", "read_comments", "read_blockers", "read_relations",
                   "read_closing_change", "read_closing_list", "read_current_grouping",
                   "read_vocabulary", "search_items", "grouping_items", "open_groupings",
                   "read_grouping_released", "checklist_read", "item_number")

# The git subcommands that read and never write the index. `status`, `diff` and
# `describe --dirty` are none of them: each refreshes the index and writes it
# back where an entry's cached stat is out of date. A worker reads a commit's
# change through `show` or `log -p` instead.
GIT_READS = ("log", "show", "blame", "ls-files", "ls-tree", "rev-parse", "grep",
             "cat-file", "merge-base", "shortlog", "rev-list")

# Long flags that write a file or run a program, refused whole and abbreviated,
# since git accepts any unique prefix of a long option. `grep`'s `-O` takes the
# program attached, so it is refused in any short spelling that carries the letter.
GIT_REFUSED = ("--output", "--open-files-in-pager", "--ext-diff", "--textconv", "--filters")


def _flag(arg: str) -> str:
    """A flag's name, without a value joined to it by `=`."""
    return arg.split("=", 1)[0]


def _spells(arg: str, flag: str) -> bool:
    """Whether `arg` is `flag` as a parser reads it: whole, or a prefix of it, with or without `=`."""
    name = _flag(arg)
    return name.startswith("--") and len(name) > 2 and flag.startswith(name)


def script_reason(script: str, args: list[str],
                   table: dict[str, tuple[str, ...] | None] | None = None) -> str | None:
    """Why a plugin script with these arguments is refused, or None where the table admits it."""
    table = SCRIPTS if table is None else table
    if script not in table:
        return f"`{script}` is not one of the scripts a worker may run"
    for arg in args:
        if _flag(arg) in WHOLE_FLAGS:
            continue
        hit = next((flag for flag in REFUSED_FLAGS if _spells(arg, flag)), None)
        if hit is not None:
            return f"`{_flag(arg)}` is `{hit}`, which writes or builds a scratch repository"
    allowed = table[script]
    if allowed is not None:
        at = 0
        while at < len(args) and (args[at] == GLOBAL_FLAG
                                  or args[at].startswith(GLOBAL_FLAG + "=")):
            at += 1 if "=" in args[at] else 2
        first = args[at] if at < len(args) else None
        if first not in allowed:
            return (f"`{script}` is admitted only as {', '.join(allowed)}, named first after "
                    f"`{GLOBAL_FLAG}` and its value")
        if table is PLANNER_SCRIPTS and script == "boundary.py" and first == "write":
            return _outward_check_reason(args[at + 1:])
    if script == "port.py":
        for at, arg in enumerate(args):
            if not _spells(arg, "--invoke"):
                continue
            operation = arg.split("=", 1)[1] if "=" in arg else (
                args[at + 1] if at + 1 < len(args) else None)
            if operation not in READ_OPERATIONS:
                return f"the port operation `{operation}` is not one that only reads"
    return None


def git_reason(args: list[str], reads: tuple[str, ...] = GIT_READS) -> str | None:
    """Why a git call is refused, or None where it reads only. `reads` is the subcommands
    admitted, for a caller whose question the index refresh does not change."""
    rest = list(args)
    while rest and rest[0] in ("--no-pager", "-C"):
        if rest[0] == "-C":
            if len(rest) < 2:
                return "`-C` names no directory"
            rest = rest[2:]
        else:
            rest = rest[1:]
    if not rest:
        return "git with no subcommand"
    if rest[0] not in reads:
        return f"`git {rest[0]}` is not a subcommand that only reads"
    for arg in rest[1:]:
        hit = next((flag for flag in GIT_REFUSED if _spells(arg, flag)
                    or _flag(arg).startswith(flag)), None)
        if hit is not None:
            return f"`{_flag(arg)}` is `{hit}`, which writes a file or runs a program"
        if rest[0] == "grep" and arg.startswith("-") and not arg.startswith("--") \
                and "O" in arg:
            return f"`{arg}` carries `-O`, which runs a program on the matching files"
    return None
