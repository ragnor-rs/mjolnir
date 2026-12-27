#!/usr/bin/env python3
"""Refuse a command that spends where nobody is answering for it.

The surface states which calls a project has decided cost money, what a refusal
names, and the one price the harness states before a turn runs -- see
`schema.md § 19 -> A command that spends, and the supervision it is refused
without`, the subsection beside it that resolves the command position, and the
one after that which states what an approval is per. This script is the carrier
for each:

    guard   a `PreToolUse` answer: put a call that spends to the person on every
            invocation, or refuse it outright -- and nothing at all where the
            project denies no command, or states no configuration
    price   a `SessionStart` answer: the price a resume states, before the first
            turn runs, and *no figure* where the harness gave none

⛔ **Nothing here judges the work, and nothing here knows what spends.** The
denied commands, their costs and every budget are the project's
(`schema.md § 19`); what this file carries is the command position, the match,
the decision and the report. ⛔ **No interpreter and no project's tooling is
named below**, by `schema.md § What the procedure models`: a list of runners or
stacks here would be the first project writing one in another language getting a
guard that holds nothing. ⚠️ **The wrappers that are named are POSIX's own** and
stand between any call and its command whatever the stack, which is the one
thing a parse has to know to find where a command is.

⚠️ **What this cannot hold is the spend it never sees.** A paid command reached
through a launcher the project did not list stands in no command position of its
own (`schema.md § 19 -> The launchers a project lists`) -- the residue is stated
in `docs/single-source-of-truth.md` § The spend half rather than restated here.

Usage:
    spend.py guard             a hook payload on stdin
    spend.py price             a hook payload on stdin
    spend.py --self-test
"""

from __future__ import annotations

import io
import json
import os
import re
import shlex
import sys
import tempfile
from pathlib import Path
from typing import IO, TYPE_CHECKING, Callable, Protocol, Sequence, TypedDict

if TYPE_CHECKING:
    from config import Block, Config, Value


class Reads(Protocol):
    """What an arm asks of a configuration: the shared reader's dotted-path accessor.

    ⚠️ A protocol and not the reader's own class, because a fixture standing in
    for the reader answers the same question and is not one.
    """

    def get(self, path: str, default: Value = None) -> Value: ...


class Match(TypedDict):
    """One (entry, segment) pair a call matches, as `matches` reports it."""

    entry: Block
    segment: int
    called: str
    shown: str

# What this carrier is, read from this file and declared nowhere else, by schema.md
# § Whether a project can adopt this procedure at all. ⛔ The class is the hook's own and not
# the role's: a role's carrier declares itself in its own file, and one script can be both.
CARRIER_CLASS = "guard"

# --- where the rules live --------------------------------------------------

SURFACE = Path(__file__).resolve().parent.parent / "config" / "schema.md"


def _surface_text() -> str:
    """The surface's whole text, read through the one reader of its parts (`config.read_surface`)."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import config  # noqa: PLC0415 -- the path is set one line up

    return config.read_surface(str(SURFACE))

# The subsections this script is the carrier for, by the anchors the code host
# would give their headings. Grammar: a heading may be reworded without touching
# this file only if its anchor survives, which is the bargain every citation of
# the surface already makes.
ARM_ANCHORS = {
    "facet": "19-a-command-that-spends-and-the-supervision-it-is-refused-without",
    "position": "the-command-position-and-why-the-whole-call-is-not-one",
    "launchers": "the-launchers-a-project-lists-and-what-each-one-runs",
    "approval": "what-an-approval-is-per-and-the-one-price-stated-before-a-turn-runs",
    # The rules this carrier obeys rather than states: an install is silent in a
    # project that configures nothing, the direction a guard fails in is
    # procedure rather than a setting, and how often a configuration that does
    # not resolve is reported is the reader's -- this arm hands it the stop and
    # sends whatever it answers.
    "unconfigured": "a-hook-in-a-project-that-states-no-configuration",
    "direction": "which-direction-a-guard-fails-in",
    "cadence": "how-often-a-configuration-that-does-not-resolve-is-reported",
}

FACET_CITATION = "schema § 19 → A command that spends, and the supervision it is refused without"
POSITION_CITATION = "schema § 19 → The command position, and why the whole call is not one"
PRICE_CITATION = (
    "schema § 19 → What an approval is per, and the one price stated before a turn runs"
)

# The carrier, and the events the two arms answer. ⛔ Held rather than assumed:
# an arm whose event stopped being registered is dead in every session, and a
# dead guard reports green on every call it was supposed to hold.
CARRIER = Path(__file__).resolve().parent.parent / "hooks" / "hooks.json"
GUARD_EVENT = "PreToolUse"
PRICE_EVENT = "SessionStart"

# The one tool a command arrives through. A spend is reached by running
# something, and that is this tool's calls and no other's.
GUARDED_TOOL = "Bash"

# --- what the configuration states ------------------------------------------

DENY = "spend_guard.deny"
APPROVAL = "spend_guard.approval"
RESUME_BAR = "spend_guard.resume_bar_usd"
LAUNCHERS = "command_position.launchers"

# What a launcher's plain words are, by the surface's own alternation.
OPERANDS_COMMAND = "command"
OPERANDS_STRING = "string"

# How many launchers deep a call is read. ⚠️ A bound rather than a vocabulary: each
# level is strictly shorter than the one holding it, so what this stops is a call
# built to exhaust the parse rather than any call somebody writes.
LAUNCHER_DEPTH = 16

# An expansion escaped for the launcher's shell rather than for the outer one. ⚠️
# The lexer keeps the escape it read inside double quotes, so without this the
# substitution the launcher would run reads as text. A single-quoted escape is
# undone with it: the parse no longer knows which quotes stood there, and what
# that costs is a held call rather than a passed one.
ESCAPED_EXPANSION = re.compile(r"\\([$`])")

# The two decisions an approval resolves to, and the harness's own word for
# each. ⛔ The keys are the surface's alternation and `--self-test` asserts the
# surface still states both: a value this file invented would be a vocabulary
# beside the one the surface publishes, and a project writing the surface's
# spelling would get no decision at all.
DECISIONS = {"per_invocation": "ask", "denied": "deny"}

# --- what the harness states about a resume ---------------------------------
#
# The field names are the harness's own, and the figure is in the harness's own
# units -- which is why the key naming the bar names them too
# (`docs/configuration-surface.md § Why there is no threshold on the surface`).

FIGURE = "estimated_cache_write_usd"
EXPIRED = "prompt_cache_likely_expired"

# The sources the harness states a price for. ⚠️ Read in one direction only: a
# payload carrying a figure is priced whatever its source says, and this set
# decides nothing but whether a *missing* figure is reported as missing. So a
# source the harness starts pricing tomorrow is handled by the arm above rather
# than by an edit here, and the direction this set can be wrong in costs a
# report rather than a price.
PRICED_SOURCES = {"resume", "fork"}

# --- the shape of a call ----------------------------------------------------
#
# ⛔ Positions, never the text. A search of the raw command refuses a text edit
# whose prose happens to contain a denied script's path, and a guard that blocks
# honest work is a guard somebody turns off.

# A token that ends one command and starts another.
SEPARATORS = set(";&|()\n")

# A brace that groups commands, matched as a **whole token** rather than by its
# characters. ⛔ A group runs its contents as commands, so a denied call inside
# one stands in a command position -- while the placeholder some utilities take
# is the same two characters and is an argument. Measured by review: the
# character test refused a copy whose destination was the denied path, which is
# the false-refusal direction this whole parse exists to stay out of.
GROUPING = {"{", "}"}

# A redirection, which is **not** a separator: `<command> > <path>` is one
# command, and splitting there would put the path in a command position. That is
# the false-refusal direction -- a write to a file whose name a project denies as
# a command is honest work.
REDIRECTIONS = set("<>&")

# The file descriptor a redirection names, written against its operator: `2>&1`,
# `2>/dev/null`, `1>>log`. ⛔ The lexer splits it from the operator, so without
# this it survives the dropped redirection as an argument of the command -- a
# merge of `origin/main 2>&1` read as a merge of a branch named `2`. The shell's
# own rule is that a digit word touching `<` or `>` is a descriptor, while one a
# space separates from the operator (`2 >&1`) is an argument, so it is matched on
# the text before lexing rather than on the tokens, which no longer carry the gap.
DESCRIPTOR = re.compile(r"\d+(?=[<>])")
DESCRIPTOR_STARTS = set(" \t\r\n;&|()")

# A here-document, whose body is **text and not commands**. ⛔ Its lines are
# newline-separated like any other, so a parse that did not skip them refused a
# document that merely quoted the denied command -- the same defect as a search
# of the raw text, one construct over, and measured by review. ⚠️ The delimiter
# of the dash form arrives with the dash attached, which is why the comparison
# strips it rather than the token.
HEREDOC = "<<"

# A here-document whole, for the one reading that has no lexer under it: what
# follows the delimiter on its line is kept, and the body is text.
HEREDOC_BODY = re.compile(
    r"<<-?[ \t]*\\?([\"']?)([A-Za-z_]\w*)\1([^\n]*)\n(?:.*?\n)?[ \t]*\2[ \t]*(?=\n|$)", re.DOTALL
)

# A line continuation, which is not a token at all. ⚠️ Left in place, the escaped
# newline became a separator of its own where the next line was indented, which
# cut one command in two -- taking its arguments out of reach of an `args_match`
# and reading the continuation's first word as a command.
CONTINUATION = re.compile(r"\\\r?\n")

# An environment assignment, which stands before a command rather than being
# one.
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")

# A shell word that introduces a command rather than being one. ⛔ The body of a
# condition or a loop is where a paid command is most naturally run once per
# input, and the word in front of it stood in the command position: measured by
# review, the first command of every `if`/`for`/`while` body was invisible.
# ⚠️ `in` is deliberately absent -- the words after it are a list and not
# commands, so skipping it would read a denied path in that list as a call of it.
INTRODUCERS = {"if", "while", "until", "then", "do", "else", "elif", "exec", "command", "coproc",
               "!"}

# A runner runs the command that follows it, so the command is one token further
# right -- and its own flags move it further right again. ⛔ The flags that take
# a **separate** value are named per runner, for the measurement
# `schema.md § 19 -> The command position` states: a flag's value must never be
# read as the command.
#
# ⚠️ These are the shell's own runners rather than any project's tooling, by the
# boundary rule this file's docstring cites. A project whose own paid command is
# spelled like one of them is still guarded, because every command position of a
# call is matched rather than the innermost one.
# ⚠️ **And a second number per runner, because some of them take an argument of
# their own before the command**: a duration, a lock file, a priority. Measured
# by review, each reproduced: the runner's own first argument stood where the
# command should be, and the command behind it was invisible. One record per
# runner — the flags whose value is a separate word, and how many plain words of
# its own stand before the command it runs.
WRAPPERS: dict[str, tuple[set[str], int]] = {
    "sudo": ({"-u", "--user", "-g", "--group", "-p", "--prompt", "-h", "--host",
              "-U", "--other-user", "-r", "--role", "-t", "--type", "-C",
              "--close-from", "-D", "--chdir", "-R", "--chroot", "-T",
              "--command-timeout", "-a", "--auth-type", "-c", "--login-class"}, 0),
    "doas": ({"-u", "-C"}, 0),
    # ⚠️ Zero rather than one for the two that take a user: the user arrives as
    # the value of a flag in the form that then runs a command as its own words,
    # and the form that takes the user as a plain word runs its command as a
    # quoted string instead — which is the interpreter residue § 19 states.
    "runuser": ({"-u", "--user", "-g", "--group", "-G", "--supp-group", "-s",
                 "--shell", "-c", "--command"}, 0),
    "su": ({"-s", "--shell", "-g", "--group", "-G", "--supp-group", "-c", "--command"}, 0),
    "env": ({"-u", "--unset", "-C", "--chdir", "-S", "--split-string"}, 0),
    "time": ({"-f", "--format", "-o", "--output"}, 0),
    "timeout": ({"-k", "--kill-after", "-s", "--signal"}, 1),
    "nice": ({"-n", "--adjustment"}, 0),
    "ionice": ({"-c", "--class", "-n", "--classdata", "-p", "--pid"}, 0),
    "chrt": ({"-p", "--pid"}, 1),
    "stdbuf": ({"-i", "--input", "-o", "--output", "-e", "--error"}, 0),
    "flock": ({"-w", "--wait", "--timeout", "-E", "--conflict-exit-code",
               "-c", "--command"}, 1),
    "xargs": ({"-I", "-i", "--replace", "-L", "-l", "--max-lines", "-n", "--max-args",
               "-P", "--max-procs", "-s", "--max-chars", "-E", "-e", "--eof",
               "-d", "--delimiter", "-a", "--arg-file"}, 0),
    "setsid": (set(), 0),
    "nohup": (set(), 0),
}

# A flag whose **value** is a command, wherever it stands in a call. ⛔ The
# utilities that run a command once per input take it this way rather than as
# their own argument, so the command behind one is reached by reading the flag
# and not by reading the utility's name — which is also why no utility name is
# needed here. Measured by review: a search running the paid command per match
# was invisible.
COMMAND_FLAGS = {"-exec", "-execdir", "-ok", "-okdir", "-c", "--command"}

# How much of a segment a report quotes.
SHOWN = 160


def _lexer(command: str) -> shlex.shlex:
    """The lexer `words` reads a call with, built in one place.

    ⛔ One construction, because every setting on it is a measurement -- each is
    stated beside `words` below -- and a second copy of them would be a second
    reading of the shell, free to disagree with the first about where a command
    is. `readable` asks the same lexer whether it could read a call at all.
    """
    lexer = shlex.shlex(command, posix=True, punctuation_chars="();<>|&\n")
    lexer.whitespace_split = True
    lexer.whitespace = " \t\r"
    lexer.commenters = ""
    return lexer


def launchers_of(config: Reads) -> list[Block]:
    """The launchers this project lists. Absent is none, and changes no reading."""
    stated = config.get(LAUNCHERS)
    return [entry for entry in stated if isinstance(entry, dict)] if isinstance(stated, list) else []


def _lexes(text: str) -> bool:
    """Whether the lexer can read this one text, whatever it launches."""
    try:
        list(_lexer(text))
    except ValueError:
        return False
    return True


def readable(command: str, launchers: Sequence[Block] = ()) -> bool:
    """Whether this call is one the lexer could read, rather than fall back on.

    ⛔ Answered here rather than inferred from `words`, whose fallback returns
    tokens either way: a caller comparing the two lists would be reimplementing
    this question, and the fallback is deliberately not distinguishable by its
    output. What reads it is the sibling guard whose verdict turns on it -- a call
    nothing can parse has no reliable command positions in it, which
    `schema.md § 21 -> The four ways it fails closed` makes one of the four.

    ⚠️ It says nothing about whether the *shell* would run the call. A quote
    nobody closed is unreadable to both; a construct this lexer reads and the
    shell rejects, or the reverse, is a difference neither this nor `words` can
    report, and the fallback is what keeps such a call guarded rather than
    waved through.
    """
    return _lexes(command) and all(
        _lexes(text) for text in launched_texts(command, launchers))


def words(command: str) -> list[str]:
    """Every token of a call, with the separators kept as tokens of their own.

    ⛔ The shell's own quoting, so a separator inside a quoted argument is part
    of that argument and not a separator: `<command> "a; b"` is one command, and
    a reader splitting on the text would have found two.

    ⚠️ A newline is a separator here and whitespace to this lexer by default, so
    it is moved into the punctuation set -- two commands on two lines read as one
    command with an argument otherwise, which hides the second one's position.

    ⚠️ And `#` is not a comment marker: the shell starts a comment at the start
    of a word, while this lexer would truncate a word at one -- so an address
    carrying a fragment would take the rest of the call with it. Left as an
    ordinary character, a real comment's `#` stands in the command position and
    matches nothing, which is the same answer by a cheaper route.
    """
    command = _without_descriptors(command)
    try:
        return list(_lexer(command))
    except ValueError:
        # A call this lexer cannot read is a call the shell cannot read either,
        # and the fallback reads the words between the separators rather than
        # answering nothing at all: a quote nobody closed must not be the way
        # past a guard.
        return re.sub(r"([;&|()\n{}])", r" \1 ", command).split()


def _without_descriptors(command: str) -> str:
    """The call with every redirection's descriptor taken off its operator.

    ⚠️ Only a digit word standing at the start of a word and outside quotes is a
    descriptor: `"2>&1"` is text, `a2>f` is the word `a2` redirected, and
    `\\2>f` escapes the digit -- each of them the shell's own reading.
    """
    out: list[str] = []
    quote = ""
    index = 0
    while index < len(command):
        char = command[index]
        if quote:
            if char == "\\" and quote == '"' and index + 1 < len(command):
                out.append(command[index:index + 2])
                index += 2
                continue
            if char == quote:
                quote = ""
        elif char == "\\" and index + 1 < len(command):
            out.append(command[index:index + 2])
            index += 2
            continue
        elif char in "'\"":
            quote = char
        elif char.isdigit() and (index == 0 or command[index - 1] in DESCRIPTOR_STARTS):
            found = DESCRIPTOR.match(command, index)
            if found:
                # A space and not nothing: `;2>f` with the digit dropped would
                # fuse the separator and the operator into one punctuation token.
                out.append(" ")
                index = found.end()
                continue
        out.append(char)
        index += 1
    return "".join(out)


def nested(command: str) -> tuple[str, list[str]]:
    """The call with every substitution taken out, and each one's own text.

    ⛔ A substitution runs a command, so its body is a command text of its own —
    and the lexer cannot see into one, because inside double quotes the whole
    substitution is a single token. Measured by review: `OUT="$(<the paid
    command>)"` reached the shell unasked, which is the ordinary way to capture
    output, and a backtick pair was invisible quoted or not.

    ⚠️ Single quotes are tracked and nothing inside them is a substitution, which
    is the shell's own rule: a path mentioned inside `'…'` is text.

    ⚠️ Double quotes are tracked too, because the shell's rule differs inside
    them: a substitution still expands there, while an apostrophe is a literal
    character and opens nothing. Read as a single quote, the apostrophe in
    `"it's $(…)"` hid the substitution after it.

    ⛔ **A here-document's body is read by its delimiter's rule**, which is the
    shell's: under a quoted delimiter (`'EOF'`, `"EOF"`, `\\EOF`) the body is
    literal and nothing in it is a substitution, and under an unquoted one every
    substitution in it expands while neither quote character quotes anything.
    Measured: a backtick span in a quoted body was refused as a call the shell
    never makes, and an apostrophe in an unquoted body hid the substitution after
    it. ⚠️ A body begins on the line after its operator, so the rest of that line
    is still read as commands.

    ⚠️ The body is **replaced by a space** in the text that comes back, so each
    command text is segmented exactly once and one spend is reported once.
    """
    return _substitutions(command, quotes=True)


# A here-document operator and its delimiter word, read where `nested` stands on
# `<<`. ⚠️ `<<<` is a here-string and opens no body, so it is excluded. The word
# is the shell's: runs of quoted spans, escapes and plain characters up to a
# metacharacter, and any quoting anywhere in it makes the body literal.
HEREDOC_OPERATOR = re.compile(
    r"<<(?!<)(-?)[ \t]*((?:'[^']*'|\"[^\"]*\"|\\.|[^\s;&|()<>'\"\\])+)")


def _heredoc_body(text: str, start: int, delimiter: str, dash: bool) -> tuple[str, int]:
    """The body from `start` through its terminating line, and where it ends.

    ⚠️ A body nothing terminates runs to the end of the text, which is what the
    shell does with it too. The terminating line is part of what comes back.
    """
    index = start
    while index < len(text):
        stop = text.find("\n", index)
        line_end = len(text) if stop == -1 else stop
        line = text[index:line_end]
        if (line.lstrip("\t") if dash else line) == delimiter:
            return text[start:line_end], line_end
        if stop == -1:
            break
        index = stop + 1
    return text[start:], len(text)


def _substitutions(command: str, *, quotes: bool) -> tuple[str, list[str]]:
    """`nested`'s scan, with the quote characters live or, in a body, literal.

    `quotes` false is the reading of an unquoted here-document's body: both
    quote characters are ordinary there, and no further body opens inside it.
    """
    out: list[str] = []
    bodies: list[str] = []
    pending: list[tuple[str, bool, bool]] = []
    index, end, quoted, doubled = 0, len(command), False, False
    while index < end:
        char = command[index]
        if quotes and char == "'" and not doubled:
            quoted = not quoted
            out.append(char)
            index += 1
            continue
        if quoted:
            out.append(char)
            index += 1
            continue
        if quotes and char == '"':
            doubled = not doubled
            out.append(char)
            index += 1
            continue
        if char == "\\" and index + 1 < end:
            out.append(command[index:index + 2])
            index += 2
            continue
        # ⚠️ The look behind is the here-string's other half: at the second `<`
        # of `<<<` the next two characters read as an operator, and taking them
        # for one hid the substitution in the here-string's word.
        if (quotes and not doubled and char == "<" and command.startswith("<<", index)
                and command[index - 1:index] != "<"):
            operator = HEREDOC_OPERATOR.match(command, index)
            if operator:
                word: str = operator.group(2)
                dash_mark: str = operator.group(1)
                pending.append((re.sub(r"\\(.)|['\"]", r"\1", word),
                                bool(set(word) & set("'\"\\")), dash_mark == "-"))
                out.append(operator.group(0))
                index = operator.end()
                continue
        if char == "\n" and pending:
            out.append(char)
            index += 1
            for delimiter, literal, dash in pending:
                body, index = _heredoc_body(command, index, delimiter, dash)
                if literal:
                    out.append(body)
                else:
                    text, found = _substitutions(body, quotes=False)
                    out.append(text)
                    bodies.extend(found)
                if index < end:
                    out.append("\n")
                    index += 1
            pending = []
            continue
        # `$(…)` and the process-substitution forms, which differ only in what
        # the shell does with the body's output.
        if char in "$<>" and command[index + 1:index + 2] == "(":
            depth, scan = 0, index + 1
            while scan < end:
                if command[scan] == "(":
                    depth += 1
                elif command[scan] == ")":
                    depth -= 1
                    if depth == 0:
                        break
                scan += 1
            bodies.append(command[index + 2:scan])
            out.append(" ")
            index = scan + 1
            continue
        if char == "`":
            scan = command.find("`", index + 1)
            if scan == -1:
                out.append(char)
                index += 1
                continue
            bodies.append(command[index + 1:scan])
            out.append(" ")
            index = scan + 1
            continue
        out.append(char)
        index += 1
    return "".join(out), bodies


def calls(command: str) -> list[str]:
    """Every command text this call runs: itself, and each one nested in it."""
    outer, bodies = nested(CONTINUATION.sub(" ", command))
    found = [outer]
    for body in bodies:
        found.extend(calls(body))
    return found


def marked_calls(command: str) -> list[str]:
    outer = CONTINUATION.sub(" ", command)
    found: list[str] = []
    for body in nested(outer)[1]:
        word = f"substituted-{body.encode('utf-8').hex()}"
        for opened, closed in (("$(", ")"), ("<(", ")"), (">(", ")"), ("`", "`")):
            outer = outer.replace(f"{opened}{body}{closed}", word)
        found.extend(marked_calls(body))
    return [outer, *found]


def _segments_of(call: str) -> list[list[str]]:
    """One command text's own commands, each as its own list of words.

    Separators end a segment; a redirection and its target are dropped, for the
    reason stated beside `REDIRECTIONS`; a here-document's whole body is dropped,
    for the reason stated beside `HEREDOC`.
    """
    out: list[list[str]] = [[]]
    # ⚠️ An apostrophe in a here-document is the ordinary way a call the shell
    # reads is one this lexer cannot, so its body is taken out before the words
    # are read. ⛔ Here and not in `words`: a guard that holds an unparseable call
    # on its tokens reads them there, a body's among them.
    tokens = words(call if _lexes(call) else HEREDOC_BODY.sub(r"\3", call))
    index = 0
    pending: list[str | None] = []
    while index < len(tokens):
        token = tokens[index]
        index += 1
        # ⚠️ `<<<` is a here-string, whose word is a redirection's target and
        # opens no body: read as an operator, it hid every line after it.
        if token.startswith(HEREDOC) and set(token) <= set("<-") and token != "<<<":
            # The delimiter is taken now and the body skipped at the end of the
            # line. ⛔ Not at once: the rest of the operator's line is commands,
            # and skipping straight to the delimiter's repeat hid a command piped
            # to after it.
            pending.append(tokens[index].lstrip("-") if index < len(tokens) else None)
            index += 1
            continue
        if pending and "\n" in token and set(token) <= set("();<>|&\n"):
            # Each body up to the line that repeats its delimiter. ⚠️ A body
            # nothing terminates runs to the end of the call, which is what the
            # shell does with it too.
            for delimiter in pending:
                while index < len(tokens) and tokens[index] != delimiter:
                    index += 1
                index += 1
            pending = []
            out.append([])
            continue
        if token and set(token) <= REDIRECTIONS and (set(token) & set("<>")):
            index += 1
            continue
        if token in GROUPING or (token and set(token) <= SEPARATORS):
            out.append([])
            continue
        out[-1].append(token)
    return out


def segments(command: str, launchers: Sequence[Block] = ()) -> list[list[str]]:
    """Every command of the call and of everything nested in it.

    An empty segment is kept out, so a trailing separator is not a command that
    spends nothing. ⛔ What a listed launcher runs is segments of its own, beside
    the launcher's: a guard reading this list reads the inner command by the rule
    it reads every other one by, and names it in the refusal.
    """
    return _read_call(command, launchers)[0]


def launched_texts(command: str, launchers: Sequence[Block] = ()) -> list[str]:
    """Every string a listed launcher in this call runs as a command text."""
    return _read_call(command, launchers)[1]


def _read_call(command: str, launchers: Sequence[Block], depth: int = 0,
               seen: set[str | tuple[str, ...]] | None = None,
               ) -> tuple[list[list[str]], list[str]]:
    found: list[list[str]] = []
    texts: list[str] = []
    for call in calls(command):
        for segment in _segments_of(call):
            if segment:
                _expand(segment, launchers, depth, found, texts,
                        set() if seen is None else seen)
    return found, texts


def _expand(segment: list[str], launchers: Sequence[Block], depth: int,
            found: list[list[str]], texts: list[str],
            seen: set[str | tuple[str, ...]]) -> None:
    """Put one segment, and whatever its launchers run, onto the two lists.

    ⛔ What is already read inside one segment of the call is not read again. One
    segment has several command positions and each may be a launcher of the same
    tail, so without it the reading doubles at every one and a guard that never
    answers is a guard the harness proceeds past.
    """
    found.append(segment)
    if not launchers or depth >= LAUNCHER_DEPTH:
        return
    for called, arguments in command_chain(segment, launchers):
        for entry in launchers:
            configured = entry.get("command")
            if not isinstance(configured, str) or not names_the_command(called, configured):
                continue
            text, inner = _launched(arguments, entry)
            if text is not None:
                text = ESCAPED_EXPANSION.sub(r"\1", text)
                if text not in seen:
                    seen.add(text)
                    texts.append(text)
                    more, deeper = _read_call(text, launchers, depth + 1, seen)
                    found.extend(more)
                    texts.extend(deeper)
            elif inner and tuple(inner) not in seen:
                seen.add(tuple(inner))
                _expand(inner, launchers, depth + 1, found, texts, seen)
            # ⛔ One entry answers for one position: a second entry naming the
            # same command would report one inner command twice.
            break


def _flags(entry: Block, key: str) -> set[str]:
    """The flags one launcher entry lists under `key`. Absent is none."""
    stated = entry.get(key)
    return {flag for flag in stated if isinstance(flag, str)} if isinstance(stated, list) else set()


def _launched(arguments: list[str], entry: Block) -> tuple[str | None, list[str]]:
    """What one launcher call runs: a command text, or the words of a command.

    The reading is `schema.md § 19 -> The launchers a project lists`. ⛔ The scan
    stops at the first plain word, so a string flag belonging to the command
    being launched is not read as the launcher's own.
    """
    strings = _flags(entry, "string_flags")
    valued = _flags(entry, "valued_flags")
    index = 0
    while index < len(arguments):
        word = arguments[index]
        if word == "--":
            index += 1
            break
        flag, equals, value = word.partition("=")
        if word in strings:
            # ⚠️ A flag may stand between this one and the string, which is how a
            # shell reads its own options: the string is the next plain word.
            index += 1
            while index < len(arguments) and arguments[index].startswith("-"):
                past = arguments[index]
                index += 1
                if past == "--":
                    break
                if past in valued:
                    index += 1
            return (arguments[index], []) if index < len(arguments) else (None, [])
        if equals and flag in strings:
            return value, []
        if word in valued:
            index += 2
            continue
        if word[:1] in "-+" and len(word) > 1:
            index += 1
            continue
        break
    rest = arguments[index:]
    if not rest:
        return None, []
    if entry.get("operands") == OPERANDS_STRING:
        return " ".join(rest), []
    if entry.get("operands") == OPERANDS_COMMAND:
        return None, rest
    return None, []


def _reads_its_flag(called: str, flag: str, launchers: Sequence[Block]) -> bool:
    """Whether a listed launcher's own reading already covers this flag's value."""
    for entry in launchers:
        configured = entry.get("command")
        if (isinstance(configured, str) and names_the_command(called, configured)
                and flag in _flags(entry, "string_flags")):
            return True
    return False


def command_chain(segment: list[str],
                  launchers: Sequence[Block] = ()) -> list[tuple[str, list[str]]]:
    """Every command position in one segment, as (the token, its arguments).

    A segment with no wrapper has one position. A wrapper contributes its own,
    and the command it runs contributes the next -- so a call behind a stack of
    them is matched at each level, which is what makes a project's paid command
    guarded even where it is spelled like a wrapper.
    """
    out: list[tuple[str, list[str]]] = []
    index = 0
    while index < len(segment):
        token = segment[index]
        if ASSIGNMENT.match(token) or token == "--":
            # An assignment stands before a command, and `--` is never one.
            index += 1
            continue
        # ⛔ The arguments are every word after the position, assignments
        # included: a leading `NAME=value` stands *before* a command and is
        # stripped by the branch above, while one standing after it is an
        # argument like any other. Filtering them here hid exactly the call a
        # project distinguishes by a `KEY=value` argument, which is an
        # `args_match` that silently matches nothing — the direction this facet
        # cannot fail in. Found by reading the diff.
        out.append((token, list(segment[index + 1:])))
        if token in INTRODUCERS:
            # It is a position, so a command spelled like one of these words is
            # still matched — and the scan continues, because what follows it is
            # a command rather than its arguments.
            index += 1
            continue
        runner = WRAPPERS.get(os.path.basename(token))
        if runner is None:
            # ⛔ Not a runner, so this is the command — and the scan stops here
            # rather than reading further words, which is the whole positional
            # rule. What is still read is a flag whose value is a command: the
            # one way a command stands behind something that is not a runner.
            owner = token
            for at in range(index + 1, len(segment) - 1):
                # ⛔ Not where a listed launcher reads it, or one inner command is
                # reported twice: once as a word here and once from its own text.
                if segment[at] in COMMAND_FLAGS and not _reads_its_flag(
                        owner, segment[at], launchers):
                    out.append((segment[at + 1], list(segment[at + 2:])))
                    owner = segment[at + 1]
            return out
        flags, positionals = runner
        index += 1
        while index < len(segment):
            word = segment[index]
            if word == "--":
                index += 1
                break
            if ASSIGNMENT.match(word):
                index += 1
                continue
            if word.startswith("-"):
                flag, equals, value = word.partition("=")
                index += 1
                if flag in COMMAND_FLAGS:
                    # ⛔ Its value is a command rather than a setting, so it is a
                    # position: the runners that take one this way would
                    # otherwise have their command read as a flag's value and
                    # skipped. ⚠️ Where that value is a multi-word string the
                    # shell splits, only its first word stands here, which is the
                    # interpreter residue § 19 states.
                    covered = _reads_its_flag(token, flag, launchers)
                    if equals:
                        if not covered:
                            out.append((value, []))
                    elif index < len(segment):
                        if not covered:
                            out.append((segment[index], list(segment[index + 1:])))
                        index += 1
                    continue
                if not equals and flag in flags and index < len(segment):
                    index += 1
                continue
            break
        # The runner's own words, before the command it runs.
        index += min(positionals, max(0, len(segment) - index))
    return out


def outermost(segment: list[str]) -> list[str]:
    chain = command_chain(segment[1:] if segment[:1] == ["!"] else segment)
    return [chain[0][0], *chain[0][1]] if chain else []


def names_the_command(called: str, configured: str) -> bool:
    """Whether a token in a command position is the command an entry names.

    The comparison is `schema.md § 19`'s `command` bullet and is not restated
    here. ⚠️ What is local to this function is the limit: the comparison is
    lexical, so a path reached through a symlink or spelled in another case is
    not this one -- stated in `docs/single-source-of-truth.md` § The spend half
    rather than resolved, a hook that stats the filesystem on every call of
    every session being the costlier of the two answers.
    """
    if not called.strip() or not configured.strip():
        return False
    here, there = os.path.normpath(called.strip()), os.path.normpath(configured.strip())
    return here == there or here.endswith(f"/{there}") or there.endswith(f"/{here}")


def entries(config: Reads) -> list[Block]:
    """The calls this project has decided spend. `[]` is its stated absence."""
    stated = config.get(DENY)
    return [entry for entry in stated if isinstance(entry, dict)] if isinstance(stated, list) else []


def names_the_call(called: str, arguments: list[str], entry: Block) -> bool:
    """Whether one command position is a call an entry names, its pattern included."""
    configured = entry.get("command")
    if not isinstance(configured, str) or not names_the_command(called, configured):
        return False
    pattern = entry.get("args_match")
    if not isinstance(pattern, str) or not pattern.strip():
        return True
    try:
        return bool(re.search(pattern, " ".join(arguments)))
    except re.error:
        # Refused at load by the shared reader (§ 19), so this is the arm nothing
        # reaches through a validated configuration. It does not match on a
        # pattern it cannot compile: a guard that refused every call of the
        # command instead would be refusing on a configuration defect.
        return False


def matches(command: str, stated: list[Block],
            launchers: Sequence[Block] = ()) -> list[Match]:
    """Every (entry, segment) pair this call matches, in the call's own order.

    ⛔ One record per *segment* rather than one per call, because a refusal has
    to name which segment spends: a person reading *this call spends* against
    four semicolons has no way to tell which of them was meant.
    """
    found: list[Match] = []
    for position, segment in enumerate(segments(command, launchers), start=1):
        for called, arguments in command_chain(segment, launchers):
            for entry in stated:
                if not names_the_call(called, arguments, entry):
                    continue
                found.append({
                    "entry": entry,
                    "segment": position,
                    "called": called,
                    "shown": " ".join(segment)[:SHOWN],
                })
    return found


# --- the decision -----------------------------------------------------------


def approval_of(config: Reads) -> str:
    """The decision this project's approval resolves to, as the harness spells it.

    ⚠️ The default is the surface's own marker and is applied by the shared
    reader, so an unset key arrives here already resolved. A value outside the
    alternation is refused at load; what this falls back to is the stricter of
    the two, which is the direction a reader of a configuration it cannot
    understand has to err in.
    """
    return DECISIONS.get(str(config.get(APPROVAL) or ""), "deny")


def _decision(kind: str, reason: str) -> Block:
    return {
        "hookSpecificOutput": {
            "hookEventName": GUARD_EVENT,
            "permissionDecision": kind,
            "permissionDecisionReason": reason,
        }
    }


MEASURER = "performance.py"


SCENARIO_RUNNER = "scenarios.py"


RELEASE_RUNNER = "release_runs.py"


def _agreed_to(segment: list[str], carrier: str, operation: str,
               flag: str = "--spends") -> list[str]:
    at = next((place for place, word in enumerate(segment)
               if os.path.basename(word) == carrier), None)
    if at is None or operation not in segment[at + 1:]:
        return []
    named: list[str] = []
    after = segment[at + 1:]
    for place, word in enumerate(after):
        if word == flag:
            named.append(after[place + 1] if place + 1 < len(after) else "")
        elif word.startswith(f"{flag}="):
            named.append(word.partition("=")[2])
    return named


def running_scenarios(config: Reads, command: str) -> list[str]:
    lines: list[str] = []
    for position, segment in enumerate(segments(command, launchers_of(config)), start=1):
        scenarios = _agreed_to(segment, SCENARIO_RUNNER, "run", "--scenario")
        radius = _agreed_to(segment, SCENARIO_RUNNER, "run", "--radius")
        for name in _agreed_to(segment, SCENARIO_RUNNER, "run"):
            shown = [f"segment {position} — runs a paid end-to-end suite",
                     f"Suite: {name!r}",
                     f"Cost: {_suite_cost(config, name, 'it costs money')}"]
            shown += [f"What the change can break: {one}" for one in radius]
            shown.append(f"Scenarios: {', '.join(scenarios) or 'none is named'}")
            lines.append("\n    ".join(shown))
    return lines


def _suite_cost(
    config: Reads, name: str,
    otherwise: str = "a command it starts spends, and the release's own question says which",
) -> str:
    runs = re.sub(r" \(in [^()]+\)$", "", name)
    tiers = config.get("test_tiers.tiers")
    for one in tiers if isinstance(tiers, list) else []:
        if not isinstance(one, dict):
            continue
        named = one.get("named")
        if runs not in (one.get("workflow"), one.get("command"),
                        named.get("command") if isinstance(named, dict) else None):
            continue
        needs = one.get("needs")
        if isinstance(needs, list) and "money" in needs:
            return "the suite states that it needs `money`"
        if one.get("started") == "asked":
            return "the suite is started only when asked for"
    found = matches(runs, entries(config), launchers_of(config))
    if found:
        return f"this project states what it costs: {found[0]['entry'].get('reason')}"
    return otherwise


def running_a_release(config: Reads, command: str) -> list[str]:
    return [f"segment {position} — runs the paid suite {name!r} for a release, which costs money: "
            f"{_suite_cost(config, name)}"
            for position, segment in enumerate(segments(command, launchers_of(config)), start=1)
            for name in _agreed_to(segment, RELEASE_RUNNER, "run")]


def measuring(config: Reads, command: str) -> list[str]:
    stated = config.get("performance.targets")
    by_name: dict[str, str] = {}
    for one in stated if isinstance(stated, list) else []:
        if isinstance(one, dict):
            by_name[str(one.get("name"))] = str(one.get("command") or "")
    lines: list[str] = []
    for position, segment in enumerate(segments(command, launchers_of(config)), start=1):
        for name in _agreed_to(segment, MEASURER, "measure"):
            if name not in by_name:
                lines.append(f"segment {position} — measures {name!r} with `--spends`, and no "
                             "performance target has that name, so what it costs is unread")
                continue
            lines.extend(
                f"segment {position} — measures the performance target {name!r}, whose command "
                f"runs {found['entry'].get('command')!r}, and this project states what that "
                f"costs: {found['entry'].get('reason')}"
                for found in matches(by_name[name], entries(config), launchers_of(config)))
    return lines


def spend_guard(config: Reads, command: str) -> Block:
    """Hold a call that this project says spends, or answer nothing at all."""
    stated = entries(config)
    lines = [*running_scenarios(config, command), *running_a_release(config, command)]
    if not stated and not lines:
        return {}
    found = matches(command, stated, launchers_of(config))
    lines.extend(measuring(config, command))
    if not found and not lines:
        return {}
    kind = approval_of(config)
    for match in found:
        entry = match["entry"]
        pattern = entry.get("args_match")
        narrowed = (
            f", whose arguments carry {pattern!r}"
            if isinstance(pattern, str) and pattern.strip()
            else ""
        )
        lines.append(
            f"segment {match['segment']} — `{match['shown']}` — runs "
            f"{entry.get('command')!r}{narrowed}, and this project states what that costs: "
            f"{entry.get('reason')}"
        )
    held = "This command spends:\n  " + "\n  ".join(lines)
    if kind == "ask":
        return _decision("ask", (
            f"{held}\n⛔ The go is per invocation and nothing is remembered between calls "
            f"({PRICE_CITATION}). What unblocks it is an answer here, now: a session nobody is "
            "watching gets none, and then the call does not run."
        ))
    return _decision("deny", (
        f"{held}\n⛔ This project states `approval: denied`, so no answer inside a session "
        f"releases it ({PRICE_CITATION}). What unblocks it is a person running the command "
        "themselves, outside every loop — or the project's own configuration saying otherwise."
    ))


def guard_answer(payload: Block, *, config: Reads | None = None) -> Block:
    """The `PreToolUse` answer for one call."""
    if payload.get("tool_name") != GUARDED_TOOL:
        return {}
    tool_input = payload.get("tool_input")
    command = str(tool_input.get("command") or "") if isinstance(tool_input, dict) else ""
    if not command.strip():
        return {}
    cwd = _cwd(payload)
    if config is None and not states_a_configuration(cwd):
        # ⛔ Silence, and not a report: this arm fires on every command in every
        # project the install reaches, and a project that states no configuration
        # has agreed to no rule this guard could hold (§ 7). Separate from the
        # branch below, which is a configuration that *is* stated and does not
        # resolve.
        return {}
    loaded: Reads | None
    loaded, stop = (config, "") if config is not None else _read(cwd)
    if loaded is None:
        # ⛔ Reported, and the call proceeds. § 7's table settles this by whether
        # the act can be undone, and the act here is not known to be a spend at
        # all: what a broken configuration cannot say is whether this call is one
        # of the denied ones, so the refusing arm would refuse every call in the
        # project — the edit that repairs the configuration included (§ 19).
        # ⛔ And the answer is the reader's own, sent once for the session
        # rather than once per guard per call: the sentence names every guard
        # the configuration makes inert, so this arm composes none of it and
        # carries no prefix of its own (§ 19 -> How often).
        return _inert(str(payload.get("session_id") or ""), stop)
    return spend_guard(loaded, command)


def _cwd(payload: Block) -> str | None:
    """The directory an event names, where it names one as text."""
    cwd = payload.get("cwd")
    return cwd if isinstance(cwd, str) else None


# --- the price a resume states ----------------------------------------------


def price_answer(payload: Block, *, config: Reads | None = None) -> Block:
    """The `SessionStart` answer: what this resume states it costs.

    ⚠️ It goes to the person and never into the session's context. The channel
    that reaches a person is `systemMessage`; spending is their call, and a
    figure handed to the session would be carried into every reply it writes.
    """
    if str(payload.get("hook_event_name") or PRICE_EVENT) != PRICE_EVENT:
        return {}
    if config is None and not states_a_configuration(_cwd(payload)):
        return {}
    loaded: Reads | None = config if config is not None else _config(_cwd(payload))
    if loaded is None:
        return {}
    bar = loaded.get(RESUME_BAR)
    if not isinstance(bar, (int, float)) or isinstance(bar, bool):
        # An unset bar prices no resume, and then this arm says nothing (§ 19).
        return {}
    stated = payload.get(FIGURE)
    source = str(payload.get("source") or "")
    if isinstance(stated, bool) or not isinstance(stated, (int, float)):
        if source not in PRICED_SOURCES:
            return {}
        return {"systemMessage": (
            f"Spend guard: this session ({source}) carries **no figure** for what rewriting its "
            f"prompt cache costs. ⛔ Not free: an unstated cost and a cost of zero read "
            f"identically, and the bar of {bar} could not be applied to either. "
            f"({PRICE_CITATION})"
        )}
    if stated <= bar:
        return {}
    cache = ""
    if isinstance(payload.get(EXPIRED), bool):
        cache = (
            " The prompt cache had likely expired."
            if payload[EXPIRED]
            else " The prompt cache had likely not expired."
        )
    return {"systemMessage": (
        f"Spend guard: this session ({source or 'opened'}) states a cache-write price of "
        f"{stated}, above the bar of {bar} this project set.{cache} ⚠️ It prices this one event "
        f"and says nothing about what any command here costs. ({PRICE_CITATION})"
    )}


# --- the shared reader ------------------------------------------------------


def states_a_configuration(cwd: str | None) -> bool:
    """Whether the project this event names states a configuration at all.

    ⛔ Asked through the shared reader rather than by testing a path here: where
    a project's configuration lives is one statement, and a second copy of that
    path drifts the first time either moves.

    ⛔ False where the reader cannot be reached at all, which is the silent
    direction deliberately: an install whose own reader is missing cannot hold a
    project to a file it has no way to find.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import config as reader  # noqa: PLC0415 -- the path is set one line up
        return bool(reader.configured(reader.hook_root(cwd)))
    except Exception:  # noqa: BLE001 -- an unreachable reader answers no, per above
        return False


def _config(cwd: str | None) -> Config | None:
    """The project's configuration, or None where it could not be read.

    ⛔ Read through the shared reader, never parsed here: a second reader is a
    second set of defaults, and two sets drift apart with nothing noticing.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import config as reader  # noqa: PLC0415 -- the path is set one line up
        return reader.load(reader.hook_root(cwd), check_paths=False)
    except Exception:  # noqa: BLE001 -- any failure is reported by the caller
        return None


def _read(cwd: str | None) -> tuple[Config | None, str]:
    """The configuration, and what the answer adds where it refused (§ 19).

    ⛔ One load for both, which is why the message arm calls this rather than
    `_config` and then a second question: resolving asks the whole surface, and
    a hook that asked twice would pay for it in every process a command starts.

    ⛔ Asked through the shared reader, for `_config`'s own reason: the sentence
    and the stop inside it are both the reader's, so a guard holding a copy of
    either would drift from the three beside it.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import config as reader  # noqa: PLC0415 -- the path is set one line up
        loaded, stop = reader.read_or_why(reader.hook_root(cwd))
        return loaded, (f" {reader.REFUSAL_PREFACE} {stop}" if stop else "")
    except Exception:  # noqa: BLE001 -- an unreachable reader explains nothing
        return None, ""


def _inert(session: str, stop: str) -> Block:
    """The reader's own answer where the configuration did not resolve (§ 19).

    ⛔ Asked through the shared reader for `_read`'s reason, the cadence
    included: the sentence, the set of guards it names and the key it is said
    once per are one statement, so an arm composing any of them would drift from
    the three beside it -- which is what four prefixes and three citations were.

    ⛔ Nothing where the reader cannot be reached, which is a direction this arm
    cannot actually take: `states_a_configuration` has already answered through
    the same import and answers no where it fails, so the branch above is
    unreachable without it.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import config as reader  # noqa: PLC0415 -- the path is set one line up
        return reader.inert_report(session, stop)
    except Exception:  # noqa: BLE001 -- an unreachable reader answers nothing
        return {}


# --- holding this file to the surface and to its carrier --------------------


def _anchor(heading: str) -> str:
    text = heading.strip().lower().replace("`", "")
    text = re.sub(r"[^\w\s-]", "", text)
    return text.replace(" ", "-")


def check_the_surface_still_states_this(text: str) -> list[str]:
    """Every subsection this script is the carrier for is still there, by anchor."""
    anchors = {
        _anchor(line.lstrip("#").strip())
        for line in text.splitlines()
        if line.startswith("#")
    }
    problems: list[str] = []
    for arm, slug in sorted(ARM_ANCHORS.items()):
        if slug not in anchors:
            problems.append(
                f"the `{arm}` rule cites `{slug}`, which is not a heading of the surface. "
                "Either the subsection was reworded or the rule it holds is gone."
            )
    return problems


def check_the_decisions_are_the_surfaces(text: str) -> list[str]:
    """Each approval this file decides for is one the surface states.

    ⛔ The vocabulary is read out of the surface's own alternation rather than
    carried here: a project writing the surface's spelling and getting no
    decision is a guard that reports installed and holds nothing, and a value
    this file invented would be a second vocabulary beside a published one.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import config as reader  # noqa: PLC0415 -- the path is set one line up
        stated = list(reader.surface_facts(text)["enums"].get(APPROVAL) or [])
    except Exception as error:  # noqa: BLE001 -- any failure is a named absence
        return [f"the surface's own alternation for `{APPROVAL}` could not be read ({error})."]
    if not stated:
        return [
            f"the surface states no alternation at `{APPROVAL}`, so which approvals exist is "
            "this file's claim rather than the surface's."
        ]
    problems = [
        f"the surface states `{value}` at `{APPROVAL}` and this carrier decides nothing for it, "
        "so a project writing it gets no decision at all."
        for value in stated if value not in DECISIONS
    ]
    problems += [
        f"this carrier decides for `{value}`, which the surface does not state at `{APPROVAL}`."
        for value in DECISIONS if value not in stated
    ]
    return problems


def check_the_carrier_still_calls_this(text: str) -> list[str]:
    """`hooks.json` still registers this file on both events an arm answers.

    ⛔ Both rather than one: the guard and the price are independent arms, and an
    event that stopped being registered leaves its arm dead in every session
    while the other goes on answering — which reads as an install that works.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from config import as_block, as_blocks, as_list, as_text, as_value  # noqa: PLC0415

    try:
        parsed: object = json.loads(text)
    except json.JSONDecodeError as error:
        return [f"{CARRIER.name} is not readable as JSON ({error}), so nothing calls this."]
    hooks = as_block(as_block(as_value(parsed)).get("hooks"))
    mine = Path(__file__).name
    problems: list[str] = []
    # ⛔ The arm each event has to call, and not merely this file's name: the two
    # arms answer different events, so a carrier naming the script with the other
    # arm's argument — or with none, which prints usage and answers nothing —
    # leaves both events wired and both dead. Measured by review, where swapping
    # them left this check green.
    for event, arm in ((GUARD_EVENT, "guard"), (PRICE_EVENT, "price")):
        called: tuple[Block, str] | None = None
        for group in as_blocks(hooks.get(event)):
            for item in as_blocks(group.get("hooks")):
                named = " ".join([str(item.get("command") or "")]
                                 + [str(a) for a in as_list(item.get("args"))])
                if mine in named:
                    called = (group, named)
        if called is None:
            problems.append(
                f"{CARRIER.name} registers no {event} hook calling {mine}, so whatever that "
                "event covers is covered by nothing."
            )
            continue
        group, named = called
        if arm not in named.split():
            problems.append(
                f"{CARRIER.name} calls {mine} on {event} without the `{arm}` arm, so that "
                f"event is wired to an answer it is not the event for."
            )
        if "${CLAUDE_PLUGIN_ROOT}" not in named:
            problems.append(
                f"{CARRIER.name} names {mine} on {event} by a path the plugin root does not "
                "expand — the handler must address it through `${CLAUDE_PLUGIN_ROOT}`."
            )
        if event == GUARD_EVENT and GUARDED_TOOL not in as_text(group.get("matcher")):
            problems.append(
                f"{CARRIER.name} calls {mine} on {event} with matcher "
                f"{group.get('matcher')!r}, which does not select the one tool a command "
                "arrives through."
            )
    return problems


# --- the plants ------------------------------------------------------------
#
# ⛔ Both directions, per rule. A denial that must be refused and a call that
# must not be is one pair, and a lone green proves nothing: a dead matcher
# refuses nothing and is green on every call there is.


class _Loaded:
    """The stand-in `_a_config` builds; see there."""

    def __init__(self, denied: list[Block], approval: str, bar: Value) -> None:
        guard: Block = {"deny": [*denied], "approval": approval}
        if bar is not None:
            guard["resume_bar_usd"] = bar
        self.data: Block = {"spend_guard": guard}

    def get(self, path: str, default: Value = None) -> Value:
        node: Value = self.data
        for part in path.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node


def _a_config(denied: list[Block], approval: str = "per_invocation",
              bar: Value = None) -> _Loaded:
    """A stand-in for the shared reader's answer, carrying what an arm reads.

    ⛔ A fake and not a mock: it answers as the reader does for the three keys an
    arm asks it, so a rename of any of them reddens here rather than passing.
    ⚠️ Its shape is the production one -- the dotted-path accessor -- because a
    fixture thinner than that tests the fixture.
    """
    return _Loaded(denied, approval, bar)


def _a_denial(command: str, args_match: str | None = None,
              reason: str = "what one call of it costs") -> Block:
    entry: Block = {"command": command, "reason": reason}
    if args_match is not None:
        entry["args_match"] = args_match
    return entry


def _call(command: str) -> Block:
    return {
        "tool_name": GUARDED_TOOL,
        "cwd": ".",
        "tool_input": {"command": command},
    }


def _resume(figure: Value = None, source: str = "resume", expired: Value = None) -> Block:
    payload: Block = {"hook_event_name": PRICE_EVENT, "cwd": ".", "source": source}
    if figure is not None:
        payload[FIGURE] = figure
    if expired is not None:
        payload[EXPIRED] = expired
    return payload


def _a_root(where: Path, states: str | None) -> str:
    """A project root stating this configuration, or stating none at all.

    ⛔ Written at the reader's own `CONFIG_PATH` rather than at a path spelled
    out here: a fixture built against a literal would stay green after that path
    moved, while every live hook went silent in every project.
    """
    where.mkdir(parents=True, exist_ok=True)
    if states is not None:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import config as reader  # noqa: PLC0415 -- the path is set one line up

        stated = where / reader.CONFIG_PATH
        stated.parent.mkdir(parents=True, exist_ok=True)
        stated.write_text(states, encoding="utf-8")
    return str(where)


def _plant_in_alternation(text: str, added: str, drop: str | None = None) -> str:
    """The surface's own approval line, widened by a value or missing one.

    ⛔ Found by the key the reader walks rather than by the words beside it, so a
    reworded comment moves the plant instead of silencing it. Raises where the
    line is gone, which is the no-op this file's other plants are held to.
    """
    for line in text.splitlines():
        head, _, rest = line.partition(":")
        if head.strip() != APPROVAL.rpartition(".")[2] or "|" not in rest:
            continue
        value, _, comment = rest.partition("#")
        values = [v.strip() for v in value.split("|")]
        if drop is not None:
            values = [v for v in values if v != drop]
        replaced = f"{head}: {' | '.join(values)}{added}"
        if comment:
            replaced += f"   # {comment.strip()}"
        return text.replace(line, replaced, 1)
    raise AssertionError(f"no line of the surface declares `{APPROVAL}` as an alternation")


def _reword_heading(text: str, slug: str) -> str:
    out: list[str] = []
    planted = False
    for line in text.splitlines():
        if line.startswith("#") and _anchor(line.lstrip("#").strip()) == slug:
            out.append("#" * (len(line) - len(line.lstrip("#"))) + " Reworded")
            planted = True
            continue
        out.append(line)
    if not planted:
        raise AssertionError(f"no heading of the surface is anchored {slug!r} to reword")
    return "\n".join(out)


CARRIER_PLANTS: list[tuple[str, Callable[[str], str]]] = [
    ("a carrier that is not valid JSON", lambda text: text.rstrip()[:-1]),
    ("a carrier registering nothing for the guard's event",
     lambda text: text.replace(f'"{GUARD_EVENT}"', '"Notification"')),
    ("a carrier registering nothing for the price's event",
     lambda text: text.replace(f'"{PRICE_EVENT}"', '"Notification"')),
    ("a carrier calling a script that is not this one",
     lambda text: text.replace("spend.py", "spend_something_else.py")),
    ("a carrier whose expansion of the plugin root is mistyped",
     lambda text: text.replace("CLAUDE_PLUGIN_ROOT", "CLAUDE_PLUGIN_ROOTS")),
    # ⛔ The two arms swapped, and the arm dropped: a carrier in either state
    # names this script on both events and answers nothing on either.
    ("a carrier calling each arm on the other's event",
     lambda text: text.replace('"guard"', '"a-placeholder"').replace(
         '"price"', '"guard"').replace('"a-placeholder"', '"price"')),
    ("a carrier naming no arm at all",
     lambda text: text.replace(', "guard"', "").replace(', "price"', "")),
]

# The call shapes a denied command actually arrives in, enumerated by hand: a
# guard asserted only against the shape its author imagined is a guard that
# holds that shape. ⛔ `<deny>` is substituted with the entry's own command, so
# no literal here is the thing under test.
MUST_REFUSE = [
    ("the command itself", "<deny> --the-paid-tier"),
    ("the same command spelled relatively", "./<deny> --the-paid-tier"),
    ("behind an environment assignment", "A_VARIABLE=a-value <deny> --the-paid-tier"),
    ("behind an elevation wrapper's own valued flag", "sudo -u a-user <deny> --the-paid-tier"),
    ("behind an inline-valued flag", "sudo --user=a-user <deny> --the-paid-tier"),
    ("after a wrapper's end-of-flags marker", "sudo -- <deny> --the-paid-tier"),
    ("behind a wrapper that sets a variable for it", "env A_VARIABLE=a-value <deny> --the-paid"),
    ("behind a stack of every wrapper at once",
     " ".join(sorted(WRAPPERS)) + " <deny> --the-paid-tier"),
    ("as the second command of a chain", "a-free-command && <deny> --the-paid-tier"),
    ("after a semicolon", "a-free-command; <deny> --the-paid-tier"),
    ("at the end of a pipe", "a-free-command | <deny> --the-paid-tier"),
    ("on the second line of one call", "a-free-command\n<deny> --the-paid-tier"),
    ("inside a substitution", "a-free-command $(<deny> --the-paid-tier)"),
    ("inside a substitution the shell expands in quotes",
     'a-free-command "$(<deny> --the-paid-tier)"'),
    ("as the value of an assignment, substituted", 'AN_OUTPUT=$(<deny> --the-paid-tier)'),
    ("as the value of an assignment, substituted and quoted",
     'AN_OUTPUT="$(<deny> --the-paid-tier)"'),
    ("inside the older substitution spelling", "a-free-command `<deny> --the-paid-tier`"),
    ("inside a process substitution", "a-diffing-command <(<deny> --the-paid-tier) a-file"),
    ("inside a brace group", "{ <deny> --the-paid-tier; }"),
    ("as the body of a condition", "if a-free-command; then <deny> --the-paid-tier; fi"),
    ("as a condition", "if <deny> --the-paid-tier; then a-free-command; fi"),
    ("as a loop's condition", "while ! <deny> --the-paid-tier; do a-free-command; done"),
    ("as the condition a loop ends on", "until <deny> --the-paid-tier; do a-free-command; done"),
    ("on the line after a here-document carrying an apostrophe",
     "a-free-command <<'EOF'\nit's text\nEOF\n<deny> --the-paid-tier"),
    # ⛔ A here-document under an unquoted delimiter expands every substitution
    # in its body, and neither quote character quotes anything there — the arm
    # the quoted-delimiter shapes in `MUST_ALLOW` are the other half of.
    ("in a backtick span in a body under an unquoted delimiter",
     "a-free-command <<EOF\nsee `<deny> --the-paid-tier` here\nEOF"),
    ("in a substitution in a body under an unquoted delimiter",
     "a-free-command <<EOF\nsee $(<deny> --the-paid-tier) here\nEOF"),
    ("after an apostrophe in a body under an unquoted delimiter",
     "a-free-command <<EOF\nit's `<deny> --the-paid-tier`\nEOF"),
    ("on the operator's own line, after a quoted delimiter",
     "a-free-command <<'EOF' | <deny> --the-paid-tier\ntext\nEOF"),
    ("in a substitution after an apostrophe inside double quotes",
     'a-free-command "it\'s $(<deny> --the-paid-tier)"'),
    ("in a substitution in a here-string's word",
     'a-free-command <<< "$(<deny> --the-paid-tier)"'),
    ("in a backtick span in a here-string's word", "a-free-command <<<`<deny> --the-paid-tier`"),
    ("on the line after a here-string", "a-free-command <<< a-word\n<deny> --the-paid-tier"),
    ("as the body of a loop", "for i in a b; do <deny> --the-paid-tier; done"),
    ("as the alternative of a condition",
     "if a-free-command; then a-free-command; else <deny>; fi"),
    ("behind the word that replaces the shell", "exec <deny> --the-paid-tier"),
    ("behind a negation", "! <deny> --the-paid-tier"),
    ("as the command a search runs per match",
     "a-searching-command . -name a-file -exec <deny> --the-paid-tier {} ;"),
    ("across a line continuation, which is not a separator",
     "<deny> \\\n  --the-paid-tier"),
    ("after a word carrying a fragment, which is not a comment",
     "a-free-command --url=https://a-host/a-path#a-fragment ; <deny> --the-paid-tier"),
    ("with its output redirected", "<deny> --the-paid-tier > a-file"),
    ("with an argument quoted", "<deny> --the-paid-tier \"a value; with a separator\""),
]

# One real call shape per runner the table names, written out rather than
# generated from it — see the loop that reads this for why that is the point.
# Each shape is the way that runner is actually invoked, its own arguments
# included.
RUNNER_SHAPES = [
    ("sudo", "sudo -u a-user <deny> --the-paid-tier"),
    ("doas", "doas -u a-user <deny> --the-paid-tier"),
    ("runuser", "runuser -u a-user <deny> --the-paid-tier"),
    ("su", "su -s a-shell -c <deny>"),
    ("env", "env A_VARIABLE=a-value <deny> --the-paid-tier"),
    ("time", "time -p <deny> --the-paid-tier"),
    ("timeout", "timeout -k 5 30 <deny> --the-paid-tier"),
    ("nice", "nice -n 10 <deny> --the-paid-tier"),
    ("ionice", "ionice -c 3 <deny> --the-paid-tier"),
    ("chrt", "chrt -f 10 <deny> --the-paid-tier"),
    ("stdbuf", "stdbuf -o L <deny> --the-paid-tier"),
    ("flock", "flock -w 5 a-lock-file <deny> --the-paid-tier"),
    ("xargs", "xargs -I a-token <deny> --the-paid-tier"),
    ("setsid", "setsid <deny> --the-paid-tier"),
    ("nohup", "nohup <deny> --the-paid-tier"),
]

MUST_ALLOW = [
    ("the denied path inside the prose of another command",
     "a-text-editing-command 'the note mentions <deny> in passing'"),
    ("the denied path as the argument of a reading command", "a-reading-command <deny>"),
    ("the denied path as a redirection's target", "a-free-command > <deny>"),
    ("the denied path as the value of a flag", "a-free-command --input <deny>"),
    ("a command whose name merely ends in the denied one", "a-prefix-<deny> --the-paid-tier"),
    ("a command of the same base name in another place", "another-place/<base> --the-paid-tier"),
    # ⚠️ The denied path is in this one on purpose, in an argument position of
    # each segment: a chain of commands that merely *could* not match asserts
    # nothing about the position rule, which is what the chain is read for here.
    ("a chain of free commands reading the denied path",
     "a-free-command --input <deny> && another-free-command <deny>"),
    # ⛔ The false-refusal shapes found by review, each reproduced before it was
    # fixed: a document that quotes the command, a placeholder that is not a
    # group, a continuation that is not a separator, and a path inside single
    # quotes, where the shell itself expands nothing.
    ("a here-document whose body quotes the command",
     "a-writing-command <<'A_DELIMITER' > a-file\n<deny> --the-paid-tier is the paid step\n"
     "A_DELIMITER"),
    ("the same body under the dash form of the delimiter",
     "a-writing-command <<-A_DELIMITER\n<deny> --the-paid-tier\nA_DELIMITER"),
    # ⛔ Under a quoted delimiter the body is literal, so a substitution's
    # spelling in it runs nothing — one shape per way of quoting the delimiter.
    # Measured: each was refused as a call the shell never makes.
    ("a backtick span in a body under a single-quoted delimiter",
     "a-writing-command <<'EOF'\nsee `<deny> --the-paid-tier` here\nEOF"),
    ("a backtick span in a body under a double-quoted delimiter",
     'a-writing-command <<"EOF"\nsee `<deny> --the-paid-tier` here\nEOF'),
    ("a backtick span in a body under an escaped delimiter",
     "a-writing-command <<\\EOF\nsee `<deny> --the-paid-tier` here\nEOF"),
    ("a substitution in a body under a quoted delimiter",
     "a-writing-command <<'EOF'\nsee $(<deny> --the-paid-tier) here\nEOF"),
    ("a backtick span with an apostrophe in a quoted body",
     "a-writing-command <<'EOF'\nit's `<deny> --the-paid-tier`\nEOF"),
    ("a backtick span in a body under the dash form, quoted",
     "a-writing-command <<-'EOF'\n\tsee `<deny> --the-paid-tier`\n\tEOF"),
    ("a placeholder standing before the denied path",
     "a-searching-command . -name a-file -exec a-copying-command {} <deny> ;"),
    ("the denied path as an argument across a line continuation",
     "a-reading-command \\\n    <deny>"),
    ("the denied path inside single quotes", "a-printing-command '<deny> --the-paid-tier'"),
    ("the denied path as a word of a loop's own list", "for f in <deny>; do a-free-command; done"),
]


# The spellings a listed launcher runs the denied command in, and the ones that
# only carry its text. The launchers are the fixture's own names.
LAUNCHED = [
    "a-shell -c '<deny> x'",
    "a-shell -c <deny>",
    "a-shell -lc '<deny> x'",
    "a-shell -l -c '<deny> x'",
    "a-shell -c -x '<deny> x'",
    "a-shell -o an-option -c '<deny> x'",
    "/a-root/a-shell -c '<deny> x'",
    "sudo a-shell -c '<deny> x'",
    "a-shell -x <deny> x",
    "a-shell +x <deny> x",
    "an-evaluator '<deny> x'",
    "an-evaluator <deny> x",
    "su -c '<deny> x' a-user",
    "a-shell -c 'cd a-directory && <deny> x'",
    "a-shell -c 'a-shell -c \"<deny> x\"'",
    "a-shell -c 'an-evaluator \"<deny> x\"'",
    'a-shell -c "OUT=\\"\\$(<deny> x)\\""',
    'a-shell -c "OUT=\\`<deny> x\\`"',
    "OUT=\"$(a-shell -c '<deny> x')\"",
]
NOT_LAUNCHED = [
    "a-shell -c 'a-printing-command <deny>'",
    "a-shell -c \"a-search '<deny> x' a-file\"",
    "a-printing-command \"a-shell -c '<deny> x'\"",
    "a-shell a-free-script -x '<deny> x'",
    "a-shell -o <deny> a-free-script",
    "an-evaluator 'a-printing-command <deny>'",
    "another-shell -x <deny>",
]


def self_test() -> int:  # noqa: PLR0915 -- one assertion per rule, read top to bottom
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from config import as_block, as_value  # noqa: PLC0415 -- the path is set one line up

    out: list[str] = []
    failures: list[str] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        out.append(f"  {'ok  ' if ok else 'FAIL'}  {name}"
                   + (f" — {detail}" if detail and not ok else ""))
        if not ok:
            failures.append(name)

    def decision(answer: Block) -> str:
        return str(as_block(answer.get("hookSpecificOutput")).get("permissionDecision", ""))

    def decided(line: str) -> str:
        loaded: object = json.loads(line)
        return decision(as_block(as_value(loaded)))

    def reason(answer: Block) -> str:
        return str(as_block(answer.get("hookSpecificOutput")).get("permissionDecisionReason",
                                                                  ""))

    # The command a project denies, and the one it does not. Written here as the
    # fixture's own values rather than read from a configuration: what is under
    # test is the matcher, and a plant whose selection is only *where the value
    # came from* is one configuration edit away from vacuous.
    paid = "a-directory/a-command-that-spends"
    base = os.path.basename(paid)
    one = _a_config([_a_denial(paid)])

    out.append("A project that denies no command gets no spend hook:")
    nothing = _a_config([])
    for command in (paid, f"sudo {paid} --the-paid-tier", "any-command-at-all"):
        answered = guard_answer(_call(command), config=nothing)
        check(f"no answer for: {command[:56]}", answered == {}, repr(answered)[:120])
    check("and no resume is priced either",
          price_answer(_resume(figure=99.0), config=nothing) == {})

    out.append("A measuring call that names a spending target is held as the spend it is (§ 60):")
    measuring_config = _a_config([_a_denial(paid)])
    targets: list[Value] = [{"name": "the paid one", "command": f"{paid} --once"},
                            {"name": "the free one", "command": "a-free-command"}]
    measuring_config.data["performance"] = {"targets": targets}
    carrier = "python3 /a/toolkit/scripts/performance.py"
    for flag in ("--spends 'the paid one'", "--spends='the paid one'"):
        answered = guard_answer(_call(f"{carrier} measure --root . --base b {flag}"),
                                config=measuring_config)
        check(f"asked, naming the target and what it costs: {flag}",
              decision(answered) == "ask" and "the paid one" in reason(answered)
              and "what one call of it costs" in reason(answered), repr(answered)[:200])
    for pair in ("--spends 'the free one' --spends 'the paid one'",
                 "--spends 'the paid one' --spends='the free one'"):
        check(f"a flag given twice is held on either target: {pair}",
              decision(guard_answer(_call(f"{carrier} measure --base b {pair}"),
                                    config=measuring_config)) == "ask")
    measuring_denied = _a_config([_a_denial(paid)], approval="denied")
    measuring_denied.data["performance"] = {"targets": targets}
    check("under `approval: denied` it is refused",
          decision(guard_answer(_call(f"{carrier} measure --base b --spends 'the paid one'"),
                                config=measuring_denied)) == "deny")
    check("a name no target carries is held, never let through as free",
          decision(guard_answer(_call(f'{carrier} measure --base b --spends "$NAME"'),
                                config=measuring_config)) == "ask")
    for free in (f"{carrier} measure --base b", f"{carrier} read --base b",
                 f"{carrier} measure --base b --spends 'the free one'"):
        check(f"nothing is asked for: {free[-34:]}",
              guard_answer(_call(free), config=measuring_config) == {})
    check("and a project that denies nothing is asked nothing",
          guard_answer(_call(f"{carrier} measure --base b --spends 'the paid one'"),
                       config=nothing) == {})

    out.append("A call that runs a paid end-to-end suite is asked about once (§ 31):")
    runner = "python3 /a/toolkit/scripts/scenarios.py --skills-root ."
    paid_run = (f"{runner} run --item 7 --spends 'a paid suite' --scenario e2e/a.py "
                "--scenario=e2e/b.py")
    for label, project, answers in (
        ("where the project lists no spending command", nothing, "ask"),
        ("where it lists one", one, "ask"),
        ("under `approval: denied`", _a_config([], approval="denied"), "deny"),
    ):
        answered = guard_answer(_call(paid_run), config=project)
        check(f"{label}: {answers}, naming the suite and each scenario",
              decision(answered) == answers and all(
                  reason(answered).count(named) == 1
                  for named in ("a paid suite", "e2e/a.py", "e2e/b.py")), repr(answered)[:300])
    priced_suite = guard_answer(_call(
        f"{runner} run --item 7 --spends a-paid-suite --scenario e2e/a.py "
        "--radius 'large, app/core.py matches guarded'"),
        config=_a_config([{"command": "a-paid-suite", "reason": "a dollar a run"}]))
    check("the question carries what the suite costs and the radius that asks for it, each once",
          all(reason(priced_suite).count(one) == 1 for one in (
              "a dollar a run", "large, app/core.py matches guarded", "e2e/a.py")),
          repr(priced_suite)[:400])
    for free in (f"{runner} run --item 7", f"{runner} read --item 7",
                 f"{runner} run --item 7 --refused 'a paid suite'",
                 "python3 another.py run --spends 'a paid suite'"):
        check(f"nothing is asked for: {free[-34:]}",
              guard_answer(_call(free), config=nothing) == {})

    out.append("A release that runs its paid suites is asked about once, for all of them (§ 56):")
    releasing = "python3 /a/toolkit/scripts/release_runs.py --skills-root ."
    paid_release = f"{releasing} run --version 1.0.0 --spends 'a paid suite' --spends=another"
    for approval, answers in (("per_invocation", "ask"), ("denied", "deny")):
        answered = guard_answer(_call(paid_release), config=_a_config([], approval=approval))
        check(f"under `approval: {approval}`: {answers}, naming each suite once",
              decision(answered) == answers and all(
                  reason(answered).count(named) == 1 for named in ("a paid suite", "another")),
              repr(answered)[:300])
    priced = _a_config([{"command": "a-paid-suite", "reason": "two dollars a run"}])
    answered = guard_answer(_call(f"{releasing} run --version 1.0.0 --spends a-paid-suite"),
                            config=priced)
    check("and the question carries what the suite costs, as the project states it",
          "two dollars a run" in reason(answered), repr(answered)[:300])
    for free in (f"{releasing} run --version 1.0.0", f"{releasing} read --version 1.0.0",
                 f"{releasing} run --version 1.0.0 --refused"):
        check(f"nothing is asked for: {free[-34:]}",
              guard_answer(_call(free), config=nothing) == {})

    # ⛔ The tables themselves, which are a surface nothing else holds: a
    # mistyped runner, a flag written without its dash or a shape whose first
    # word is not the runner it names matches nothing the parse ever produces,
    # and every assertion below it stays green — the other shapes do not contain
    # the broken entry. A plant on the mechanism says nothing about whether each
    # row of its data is live.
    out.append("The tables this parse reads are well-formed, row by row:")
    bad = [name for name in WRAPPERS
           if not name or name != os.path.basename(name) or not name.isalpha()
           or name != name.lower()]
    check("every runner is a bare lowercase name", not bad, f"{bad}")
    bad = [f"{name}:{flag}" for name, (flags, _n) in WRAPPERS.items() for flag in flags
           if not flag.startswith("-") or len(flag.split()) != 1]
    check("every valued flag is one dashed word", not bad, f"{bad}")
    bad = [name for name, (_f, count) in WRAPPERS.items()
           if isinstance(count, bool) or not isinstance(count, int) or count < 0]
    check("every runner states how many words of its own stand first", not bad, f"{bad}")
    bad = [word for word in INTRODUCERS if not word or len(word.split()) != 1]
    check("every introducing word is one word", not bad, f"{bad}")
    bad = [flag for flag in COMMAND_FLAGS
           if not flag.startswith("-") or len(flag.split()) != 1]
    check("every command-valued flag is one dashed word", not bad, f"{bad}")
    bad = [shape for runner, shape in RUNNER_SHAPES
           if shape.split()[0] != runner or shape.count("<deny>") != 1]
    check("every runner's shape opens with that runner and names the denied command once",
          not bad, f"{bad}")
    # ⛔ And carries no *other* runner's name, which is what catches the one
    # malformation the rules above let through: two entries written with the
    # comma between them missing are joined into one string by the language
    # itself, and the pair then asserts about one runner while the other's row
    # is gone. Measured on a sibling carrier's own word list.
    bad = [f"{runner}:{word}" for runner, shape in RUNNER_SHAPES for word in shape.split()
           if word in WRAPPERS and word != runner]
    check("and names no second runner, so no two rows were joined by a missing comma",
          not bad, f"{bad}")
    bad = [shape for _label, shape in MUST_REFUSE + MUST_ALLOW
           if "<deny>" not in shape and "<base>" not in shape]
    check("every planted shape carries the denied command", not bad, f"{bad}")

    out.append("")
    out.append("Every call shape a denied command arrives in is refused:")
    for label, shape in MUST_REFUSE:
        command = shape.replace("<deny>", paid)
        answered = guard_answer(_call(command), config=one)
        check(label, decision(answered) == "ask", f"{command[:60]!r} → {answered!r}"[:140])
    # ⛔ One plant per runner, written out rather than derived from the table.
    # ⚠️ This is a **deliberate** second statement of the table's own membership,
    # for the reason the reader's marker inventories are: a plant generated from
    # `WRAPPERS` asserts whatever `WRAPPERS` happens to say, so a runner missing
    # from the table is missing from its own plant too and the suite certifies
    # itself. Measured by review, which is how the runners below were found
    # absent. ⛔ And each shape carries the runner's own arguments, because a
    # runner that takes a duration or a lock file before its command is one a
    # bare `<runner> <command>` plant would pass without ever reaching it.
    for runner, shape in RUNNER_SHAPES:
        check(f"behind `{runner}`: {shape.replace('<deny>', '…')}",
              decision(guard_answer(_call(shape.replace("<deny>", paid)),
                                    config=one)) == "ask",
              repr(guard_answer(_call(shape.replace("<deny>", paid)), config=one))[:120])
    named = {runner for runner, _shape in RUNNER_SHAPES}
    check("every runner the table names has a shape of its own above",
          named >= set(WRAPPERS), f"missing: {sorted(set(WRAPPERS) - named)}")
    check("and every shape above names a runner the table carries",
          named <= set(WRAPPERS), f"unknown: {sorted(named - set(WRAPPERS))}")

    out.append("")
    out.append("And the shapes that are not a call of it are allowed — the defect paid for once:")
    for label, shape in MUST_ALLOW:
        command = shape.replace("<deny>", paid).replace("<base>", base)
        answered = guard_answer(_call(command), config=one)
        check(label, answered == {}, f"{command[:60]!r} → {answered!r}"[:140])

    out.append("")
    out.append("What a listed launcher runs is read, and an unlisted one's is not:")
    listing = _a_config([_a_denial(paid)])
    listing.data["command_position"] = {"launchers": [
        {"command": "a-shell", "string_flags": ["-c", "-lc"], "valued_flags": ["-o"],
         "operands": OPERANDS_COMMAND},
        {"command": "an-evaluator", "operands": OPERANDS_STRING},
        {"command": "su", "string_flags": ["-c"]},
    ]}
    for shape in LAUNCHED:
        command = shape.replace("<deny>", paid)
        answered = guard_answer(_call(command), config=listing)
        check(f"listed: {shape}", decision(answered) == "ask", repr(answered)[:140])
        check(f"and reported once: {shape}",
              reason(answered).count("\n  segment ") == 1, reason(answered)[:300])
    for shape in NOT_LAUNCHED:
        answered = guard_answer(_call(shape.replace("<deny>", paid)), config=listing)
        check(f"no call of it: {shape}", answered == {}, repr(answered)[:140])
    for shape in ("a-shell -c '<deny> x'", "a-shell -lc '<deny> x'",
                  "an-evaluator '<deny> x'", "a-shell -x <deny>"):
        check(f"unlisted, read as it always was: {shape}",
              guard_answer(_call(shape.replace("<deny>", paid)), config=one) == {})
    check("the refusal names the inner command",
          f"`{paid} x`" in reason(guard_answer(
              _call(f"a-shell -c 'a-free-command && {paid} x'"), config=listing)))
    inner = _a_config([_a_denial(base, args_match=r"^--the-paid-tier$")])
    inner.data["command_position"] = listing.data["command_position"]
    check("and the inner command's own arguments decide",
          decision(guard_answer(_call(f"a-shell -c '{base} --the-paid-tier'"),
                                config=inner)) == "ask"
          and guard_answer(_call(f"a-shell -c '{base} --the-free-tier'"),
                           config=inner) == {})
    unclosed = 'a-shell -c "a \'b"'
    check("an inner text nothing closes is unreadable, and the outer one alone is not",
          not readable(unclosed, launchers_of(listing)) and readable(unclosed))
    once = reason(guard_answer(_call(f"a-search -exec a-shell -c {paid} ;"), config=listing))
    check("a launcher behind a command-valued flag is reported once",
          once.count("\n  segment ") == 1, once[:300])
    wide = [segment for segment in segments(
        "a-search" + " -exec a-shell" * 12 + f" {paid}", launchers_of(listing))]
    check("a tail several positions launch is read once each, not once per route",
          len(wide) <= 40, f"{len(wide)} segments")
    deep = "a-shell " * (LAUNCHER_DEPTH + 3000) + paid
    check("a call built past the stated depth ends rather than raising",
          guard_answer(_call(deep), config=listing) == {})
    within = "a-shell " * LAUNCHER_DEPTH + paid
    check("and one at the stated depth is read",
          decision(guard_answer(_call(within), config=listing)) == "ask")
    check("the surface states that depth",
          LAUNCHER_DEPTH == 16 and "to sixteen deep" in _surface_text())

    out.append("")
    out.append("The command is matched as a path and not as a word:")
    absolute = _a_config([_a_denial(f"/a-root/{paid}")])
    check("a configured absolute path matches the call that spells it relatively",
          decision(guard_answer(_call(f"./{paid}"), config=absolute)) == "ask")
    check("a configured bare name matches the call that spells it absolutely",
          decision(guard_answer(_call(f"/a-root/{paid}"), config=_a_config(
              [_a_denial(base)]))) == "ask")
    check("and a longer name ending in it is a different command",
          guard_answer(_call(f"/a-root/a-prefix-{base}"), config=_a_config(
              [_a_denial(base)])) == {})

    out.append("")
    out.append("Where the command alone does not decide, the arguments do:")
    narrowed = _a_config([_a_denial(base, args_match=r"--the-paid-tier\b")])
    check("the paid invocation of a shared runner is refused",
          decision(guard_answer(_call(f"{base} --the-paid-tier"), config=narrowed)) == "ask")
    check("and the cheap one beside it is not",
          guard_answer(_call(f"{base} --the-free-tier"), config=narrowed) == {})
    check("a pattern that would match the command itself is not matched against it",
          guard_answer(_call(f"a-directory/--the-paid-tier-runner"), config=_a_config(
              [_a_denial("--the-paid-tier-runner", args_match="the-paid-tier")])) == {})
    check("a flag and its value together are one string to the pattern",
          decision(guard_answer(_call(f"{base} --tier the-paid-one"), config=_a_config(
              [_a_denial(base, args_match="--tier the-paid-one")]))) == "ask")
    # ⚠️ Anchored at both ends on purpose: an unanchored pattern matches the
    # quoted token as a substring whether the quotes were removed or not, so the
    # assertion would pass against a lexer that kept them. Measured by review.
    check("and an argument's quotes are gone before the pattern reads it",
          decision(guard_answer(_call(f"{base} '--tier the-paid-one'"), config=_a_config(
              [_a_denial(base, args_match="^--tier the-paid-one$")]))) == "ask")
    # ⛔ The plant that reaches the redirection arm, and the only one that can:
    # a redirection is not a separator, so its target never stands in a command
    # position and the allow-direction shapes above pass with that arm dead. What
    # the arm decides is whether `> <path>` is read as an *argument* of the
    # command, and an anchored pattern is what tells the two apart.
    # ⛔ An argument that looks like an environment assignment is still an
    # argument. A leading `NAME=value` stands before a command and is stripped;
    # one standing after it is what some runners take their settings as, and
    # filtering it out of the arguments made an `args_match` naming one match
    # nothing at all — a denial that reads as configured and refuses no call.
    assigned = _a_config([_a_denial(base, args_match="A_SETTING=the-paid-one")])
    check("an argument spelled like an assignment is matched as an argument",
          decision(guard_answer(_call(f"{base} A_SETTING=the-paid-one"),
                                config=assigned)) == "ask",
          repr(guard_answer(_call(f"{base} A_SETTING=the-paid-one"), config=assigned))[:140])
    check("and the same spelling before the command is still stripped, not matched",
          guard_answer(_call(f"A_SETTING=the-paid-one {base}"), config=assigned) == {},
          repr(guard_answer(_call(f"A_SETTING=the-paid-one {base}"), config=assigned))[:140])

    anchored = _a_config([_a_denial(base, args_match="--the-paid-tier$")])
    check("a redirection is not an argument of the command it redirects",
          decision(guard_answer(_call(f"{base} --the-paid-tier > a-file"),
                                config=anchored)) == "ask",
          repr(guard_answer(_call(f"{base} --the-paid-tier > a-file"), config=anchored))[:140])
    # ⛔ Read off the words directly as well as through the anchored denial: the
    # denial alone passes whenever the descriptor is dropped some other way, and
    # the spaced arm is what makes this the shell's rule rather than a digit strip.
    for written, wanted in (
        (f"{base} --the-paid-tier 2>&1 | a-pager", [base, "--the-paid-tier"]),
        (f"{base} --the-paid-tier 2>/dev/null 1>>a-log", [base, "--the-paid-tier"]),
        (f"a-free-command;2>a-file {base}", [base]),
        (f"{base} --the-paid-tier 2 >&1", [base, "--the-paid-tier", "2"]),
        (f'{base} "2>&1"', [base, "2>&1"]),
    ):
        check(f"a redirection's descriptor is read by the shell's rule: {written}",
              wanted in segments(written), repr(segments(written)))
    check("and a descriptor written against its operator leaves the anchored denial matching",
          decision(guard_answer(_call(f"{base} --the-paid-tier 2>&1"),
                                config=anchored)) == "ask",
          repr(guard_answer(_call(f"{base} --the-paid-tier 2>&1"), config=anchored))[:140])

    out.append("")
    out.append("What an entry's command and arguments have to tell apart:")
    # ⛔ An interpreter matched by glob refuses a *longer* name beginning with
    # the denied one too — a linter, whenever the file it is linting carries the
    # denied script's name. A rail that blocks a lint it cannot possibly spend
    # money on is a rail somebody turns off.
    interpreted = _a_config([_a_denial("a-shell", args_match="a-paid-script")])
    check("an interpreter asked to run the paid script is refused",
          decision(guard_answer(_call("a-shell a-paid-script"), config=interpreted)) == "ask")
    check("and a longer name beginning with the interpreter's is not",
          guard_answer(_call("a-shell-linter a-paid-script"), config=interpreted) == {},
          repr(guard_answer(_call("a-shell-linter a-paid-script"), config=interpreted))[:140])
    # ⚠️ One subcommand of a command may spend while its others are free reads,
    # which is the shape the arguments have to carry because the command is the
    # same either way.
    subcommanded = _a_config(
        [_a_denial("a-stack-command", args_match=r"^a-subcommand (up|start)\b")])
    check("the subcommand that spends is refused",
          decision(guard_answer(_call("a-stack-command a-subcommand up"),
                                config=subcommanded)) == "ask")
    check("and the free reads of the same command are not",
          all(guard_answer(_call(f"a-stack-command a-subcommand {verb}"),
                           config=subcommanded) == {}
              for verb in ("logs", "status", "stop")))

    out.append("")
    out.append("A compound call is refused on the segment that spends, and on no other:")
    compound = f"a-free-command && {paid} --the-paid-tier && another-free-command"
    found = matches(compound, entries(one))
    check("one segment matched, not the call", len(found) == 1, repr(found)[:140])
    check("and it is the segment the denied command stands in",
          bool(found) and found[0]["segment"] == 2 and paid in found[0]["shown"],
          repr(found)[:140])
    answered = guard_answer(_call(compound), config=one)
    check("the refusal quotes that segment", bool(found) and found[0]["shown"] in reason(answered),
          reason(answered)[:160])
    check("and names neither of the free commands",
          "another-free-command" not in reason(answered),
          reason(answered)[:160])
    check("a compound of free commands is answered with nothing",
          guard_answer(_call("a-free-command && another-free-command"), config=one) == {})
    check("and two denied segments are both named",
          len(matches(f"{paid} --one; {paid} --two", entries(one))) == 2)
    # ⛔ A redirection's target stands in no command position at all, read off
    # the positions rather than off a verdict: every allow-side shape above
    # passes with the redirection arm dead, so the direct reading is the only
    # thing that holds it. Measured by review.
    check("a redirection's target is in no command position",
          [token for token, _args in command_chain(segments("a-free-command > a-file")[0])]
          == ["a-free-command"],
          repr(segments("a-free-command > a-file"))[:120])
    check("and a here-document's body is in no segment at all",
          segments("a-writing-command <<'A_DELIMITER'\na-command-in-the-body\nA_DELIMITER")
          == [["a-writing-command"]],
          repr(segments("a-writing-command <<'A_DELIMITER'\na-command-in-the-body\n"
                        "A_DELIMITER"))[:160])

    out.append("")
    out.append("What the refusal says, which no verdict asserts by itself:")
    costly = _a_config([_a_denial(base, args_match="--the-paid-tier",
                                  reason="a-stated-cost-per-run")])
    asked = guard_answer(_call(f"a-free-command && {base} --the-paid-tier"), config=costly)
    check("the project's own cost reaches the person", "a-stated-cost-per-run" in reason(asked),
          reason(asked)[:200])
    check("the rule it is refused under is cited", PRICE_CITATION in reason(asked),
          reason(asked)[:200])
    check("and the ask says what unblocks it", "unblocks" in reason(asked),
          reason(asked)[:200])
    # ⛔ Every other fact the refusal is supposed to carry, read out of the
    # message rather than out of the record behind it: a report branch produces
    # no verdict, so a red/green suite is blind to it unless a phrase is
    # asserted. § 19 states that the refusal names the segment that matched —
    # which, before this, was asserted only against the internal record.
    check("the segment that spends is named by number", "segment 2" in reason(asked),
          reason(asked)[:200])
    check("the entry's own command is named", base in reason(asked), reason(asked)[:200])
    check("and the argument pattern that narrowed it", "--the-paid-tier" in reason(asked),
          reason(asked)[:200])
    check("the answer is keyed to the event the harness asked on",
          as_block(asked.get("hookSpecificOutput")).get("hookEventName") == GUARD_EVENT,
          repr(asked)[:160])
    bare_entry = guard_answer(_call(base), config=_a_config([_a_denial(base)]))
    check("and an entry with no pattern says nothing about one",
          "whose arguments carry" not in reason(bare_entry), reason(bare_entry)[:200])
    refused = guard_answer(_call(base), config=_a_config(
        [_a_denial(base, reason="a-stated-cost-per-run")], approval="denied"))
    check("the stricter approval refuses rather than asks", decision(refused) == "deny",
          repr(refused)[:140])
    check("and its remedy is a person outside the loop, not an answer inside it",
          "themselves" in reason(refused), reason(refused)[:160])
    check("an approval this carrier cannot read refuses rather than asking",
          decision(guard_answer(_call(base), config=_a_config(
              [_a_denial(base)], approval="something-else"))) == "deny")
    # ⛔ A pattern that cannot be compiled matches no call, and this is the arm
    # that decides what it does instead. The shared reader refuses such an entry
    # at load, so nothing reaches this through a validated configuration — but a
    # guard that refused every call of the command would be refusing on a
    # configuration defect, which is the answer this asserts.
    check("a pattern that does not compile refuses nothing rather than everything",
          guard_answer(_call(f"{base} --the-paid-tier"), config=_a_config(
              [_a_denial(base, args_match="--the-paid-tier(")])) == {})

    out.append("")
    out.append("The price a resume states, read before the first turn runs:")
    priced = _a_config([], bar=1.0)
    above = price_answer(_resume(figure=2.5), config=priced)
    check("a figure above the bar is reported", bool(above.get("systemMessage")))
    check("and the figure itself is in it", "2.5" in str(above.get("systemMessage")),
          str(above.get("systemMessage"))[:160])
    check("and the bar it was compared against", "1.0" in str(above.get("systemMessage")),
          str(above.get("systemMessage"))[:160])
    check("and the rule is cited", PRICE_CITATION in str(above.get("systemMessage")))
    check("a figure at the bar is not reported",
          price_answer(_resume(figure=1.0), config=priced) == {})
    check("a figure below it is not reported either",
          price_answer(_resume(figure=0.1), config=priced) == {})
    missing = price_answer(_resume(figure=None), config=priced)
    check("a resume the harness priced nowhere is reported", bool(missing.get("systemMessage")))
    check("as no figure, and never as free",
          "no figure" in str(missing.get("systemMessage")).lower()
          and "not free" in str(missing.get("systemMessage")).lower(),
          str(missing.get("systemMessage"))[:160])
    check("a session the harness states no price for says nothing",
          price_answer(_resume(figure=None, source="startup"), config=priced) == {})
    check("but a figure is read whatever the source says, so a new one needs no edit here",
          bool(price_answer(_resume(figure=2.5, source="compact"),
                            config=priced).get("systemMessage")))
    check("an unset bar prices no resume",
          price_answer(_resume(figure=99.0), config=_a_config([])) == {})
    check("a bar written as a flag prices none either, `true` comparing equal to one",
          price_answer(_resume(figure=99.0), config=_a_config([], bar=True)) == {})
    check("a figure the harness states for a forked session is priced too",
          bool(price_answer(_resume(figure=2.5, source="fork"),
                            config=priced).get("systemMessage")))
    check("and a forked session it priced nowhere is reported as no figure",
          "no figure" in str(price_answer(_resume(figure=None, source="fork"),
                                          config=priced).get("systemMessage")).lower())
    # ⚠️ Both arms of the cache clause, because one phrase contains the other:
    # *not expired* carries *expired*, so an assertion reading the shorter word
    # cannot tell the two reports apart. Measured by review.
    expired = str(price_answer(_resume(figure=2.5, expired=True),
                               config=priced).get("systemMessage"))
    fresh = str(price_answer(_resume(figure=2.5, expired=False),
                             config=priced).get("systemMessage"))
    check("the cache's own state is reported where the harness states it",
          "likely expired" in expired and "likely not expired" not in expired,
          expired[:160])
    check("and the other way where it states the opposite",
          "likely not expired" in fresh, fresh[:160])
    check("a resume the harness said nothing about the cache for says nothing about it",
          "prompt cache had" not in str(price_answer(_resume(figure=2.5),
                                                     config=priced).get("systemMessage")))
    # ⛔ The payload that reaches the event gate: one the arm would otherwise
    # answer. A payload carrying no figure and no priced source exits at a later
    # gate, so it passes with this one dead. Measured by review.
    check("and the price arm answers nothing on another event",
          price_answer({"hook_event_name": "Stop", "cwd": ".", "source": "resume",
                        FIGURE: 99.0}, config=priced) == {})
    check("the guard arm answers nothing on another tool",
          guard_answer({"tool_name": "Edit", "cwd": ".",
                        "tool_input": {"command": paid}}, config=one) == {})
    check("and nothing on an empty command",
          guard_answer(_call("   "), config=one) == {})

    out.append("")
    out.append("An unparseable call is still read for its positions:")
    unbalanced = f"a-free-command 'an unclosed quote; {paid} --the-paid-tier"
    check("a quote nobody closed is not the way past this guard",
          decision(guard_answer(_call(unbalanced), config=one)) == "ask",
          repr(guard_answer(_call(unbalanced), config=one))[:140])

    with tempfile.TemporaryDirectory() as directory:
        # ⛔ The per-session store under this directory rather than the machine's
        # own, because the answer below is said once per session (§ 19): a suite
        # claiming on the real store asserts the message on its first run and
        # the silence on every run after it. ⚠️ Measured rather than foreseen --
        # the second run of a sibling suite reddened its two § 7 checks.
        os.environ["CLAUDE_PLUGIN_DATA"] = str(Path(directory) / "a-plugin-store")

        out.append("")
        out.append("A project that states no configuration gets nothing at all:")
        bare = _a_root(Path(directory) / "states-nothing", None)
        # ⛔ The predicate first, because both silences below are reachable by
        # another route: a project that states nothing also fails to *load*, so
        # an arm whose configuration gate was gone would still answer nothing.
        # What makes these two assertions about § 7's rule is that the question
        # was asked and answered no. Measured by review.
        check("the shared reader says this project states none",
              states_a_configuration(bare) is False)
        check("no answer on a command",
              guard_answer({**_call(paid), "cwd": bare}) == {})
        check("and none on a resume",
              price_answer(_resume(figure=99.0) | {"cwd": bare}) == {})

        out.append("")
        out.append("A configuration that is there and does not resolve is reported, not refused:")
        broken = _a_root(Path(directory) / "states-nonsense", "roots: [this is not a mapping]\n")
        answered = guard_answer({**_call(paid), "cwd": broken})
        check("the call is held to nothing rather than denied",
              "hookSpecificOutput" not in answered and bool(answered.get("systemMessage")),
              repr(answered)[:160])
        check("and the person is told the call was held to nothing",
              "held to nothing" in str(answered.get("systemMessage")),
              str(answered.get("systemMessage"))[:160])
        # ⛔ Held against the reader's own answer and never a substring of it
        # (§ 19). Measured: a first pass asserted that the message carried the
        # word `required`, which the required-key wording keeps with the key's
        # name stripped out -- so a stop that had stopped naming the key passed.
        import config as reader  # noqa: PLC0415 -- the path is set at import time

        stop = reader.why_refused(broken)
        check("and it carries the reader's own stop, whole, so the key is in the message",
              bool(stop) and stop in str(answered.get("systemMessage")),
              f"stop={stop[:70]!r} said={str(answered.get('systemMessage'))[:130]!r}")
        check("the price arm stays silent there, having no bar it could read",
              price_answer(_resume(figure=99.0) | {"cwd": broken}) == {})

        # ⛔ The cadence, which is what makes that one answer rather than one per
        # guard per call. ⚠️ Asserted here as well as in the reader because an
        # arm that composed its own sentence again would pass every check above
        # it: the ones above read the message, and only these read how often it
        # comes and whose it is (§ 19 -> How often).
        out.append("")
        out.append("And it is said once for the session rather than on every call:")
        mine = {**_call(paid), "cwd": broken, "session_id": "a-session-of-this-suite"}
        first, again = guard_answer(mine), guard_answer(mine)
        check("the first guarded call of a session is answered",
              bool(first.get("systemMessage")), repr(first)[:160])
        check("and the next one is not, the fact having been said",
              again == {}, repr(again)[:160])
        check("the answer names every guard the configuration makes inert, not this one",
              "every guard" in str(first.get("systemMessage")),
              str(first.get("systemMessage"))[:160])
        check("and carries no prefix of this guard's own",
              not str(first.get("systemMessage")).startswith("Spend guard"),
              str(first.get("systemMessage"))[:70])
        # ⛔ A second configuration whose stop is a different one, because the
        # claim is keyed on the fact: a key repaired and the reader stopping on
        # the next one is news rather than a repeat.
        other = _a_root(Path(directory) / "states-something-else", "- not a configuration\n")
        check("the second fixture's stop is a different one, or this asserts nothing",
              reader.why_refused(other) not in ("", stop), reader.why_refused(other)[:80])
        check("a different stop in the same session is said too",
              bool(guard_answer({**mine, "cwd": other}).get("systemMessage")))
        check("an event naming no session is never silenced",
              all(bool(guard_answer({**mine, "session_id": ""}).get("systemMessage"))
                  for _ in range(2)))

    # ⛔ The one thing the fake above cannot assert: that the keys this carrier
    # reads are the keys a shipped configuration actually resolves to. The fake
    # answers as the reader does by construction, so a rename of `deny`,
    # `approval` or the facet itself would leave every assertion above green —
    # and the project would get a guard that reads nothing.
    #
    # ⚠️ The denied command comes out of the configuration rather than being
    # written here, and the assertion is that the guard *acts* on it: a fixture
    # whose only property is where its value came from asserts nothing.
    out.append("")
    out.append("A configuration the shared reader resolved is read through the same keys:")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import config as shipped  # noqa: PLC0415 -- the path is set one line up

    carried = []
    for name in sorted(os.listdir(shipped.EXAMPLES)):
        if not name.endswith((".yaml", ".yml")):
            continue
        path = os.path.join(shipped.EXAMPLES, name)
        with open(path, encoding="utf-8") as handle:
            loaded = shipped.load_text(handle.read(), ".")
        if entries(loaded):
            carried.append((name, loaded))
    if not carried:
        check("an example configuration denies a command", False,
              "no shipped example carries an entry, so this arm reads nothing")
    for name, loaded in carried:
        first = entries(loaded)[0]
        # ⚠️ Quoted, because a command position is **one token**: an example's
        # command is a placeholder in prose, and a call that spelled it bare
        # would put its first word in the position and match nothing. A real
        # command carrying a space has the same shape and the same answer.
        called = shlex.quote(str(first.get("command")))
        pattern = first.get("args_match")
        arguments = "" if not isinstance(pattern, str) else f" {shlex.quote(pattern)}"
        answered = guard_answer(_call(f"{called}{arguments}"), config=loaded)
        # ⛔ The decision this example's own `approval` resolves to, and not
        # merely *a* decision: an arm accepting either would pass a project that
        # wrote the stricter value and got the ask.
        wanted_decision = DECISIONS.get(str(loaded.get(APPROVAL)))
        check(f"{name}: its own denied call is held, as `{loaded.get(APPROVAL)}` states",
              wanted_decision is not None and decision(answered) == wanted_decision,
              f"{called!r} → {answered!r}"[:140])
        check(f"{name}: and the cost it states reaches the person",
              str(first.get("reason")) in reason(answered), reason(answered)[:160])
        check(f"{name}: a command it says nothing about is not held",
              guard_answer(_call("a-command-no-example-denies"), config=loaded) == {})

    out.append("")
    out.append("The surface still states every rule this carrier performs:")
    text = _surface_text()
    problems = check_the_surface_still_states_this(text)
    check("every subsection cited is a heading of the surface", not problems,
          "; ".join(problems)[:200])
    for arm, slug in sorted(ARM_ANCHORS.items()):
        planted = _reword_heading(text, slug)
        check(f"and reddens when the `{arm}` subsection is reanchored",
              bool(check_the_surface_still_states_this(planted)))
    problems = check_the_decisions_are_the_surfaces(text)
    check("every approval the surface states has a decision here", not problems,
          "; ".join(problems)[:200])
    stripped = "\n".join(
        line for line in text.splitlines()
        if not line.strip().startswith("approval:")
    )
    check("and reddens when the surface states no approval at all",
          bool(check_the_decisions_are_the_surfaces(stripped)))
    # ⛔ Each comparison arm separately, because the plant above reddens only the
    # unreadable-surface arm: a surface that grew a third value and a surface
    # that dropped one are the two drifts this check exists for, and neither was
    # asserted. Measured by review. ⚠️ The surface's own line is mutated rather
    # than a copy of it being written here, so a reworded line moves the plant.
    widened = _plant_in_alternation(text, " | a-third-value")
    check("and reddens on a value the surface states and this carrier decides nothing for",
          widened != text and bool(check_the_decisions_are_the_surfaces(widened)))
    dropped = _plant_in_alternation(text, "", drop="denied")
    check("and reddens on a value this carrier decides for and the surface stopped stating",
          dropped != text and bool(check_the_decisions_are_the_surfaces(dropped)))

    out.append("")
    out.append("The carrier still calls this script on both events:")
    carrier = CARRIER.read_text(encoding="utf-8")
    problems = check_the_carrier_still_calls_this(carrier)
    check("the carrier as it stands registers both arms", not problems,
          "; ".join(problems)[:200])
    for label, plant in CARRIER_PLANTS:
        planted = plant(carrier)
        if planted == carrier:
            check(label, False, "the plant was a no-op")
            continue
        check(label, bool(check_the_carrier_still_calls_this(planted)))
    without_bash = carrier.replace(f'"matcher": "{GUARDED_TOOL}"', '"matcher": "Edit"')
    check("a guard matcher that selects another tool",
          without_bash != carrier and bool(check_the_carrier_still_calls_this(without_bash)))

    out.append("")
    out.append("Both arms fail open and interrupt nothing:")
    for arm, answer in (("guard", guard_answer), ("price", price_answer)):
        stream, printed = io.StringIO("not json at all"), io.StringIO()
        check(f"the {arm} arm answers a payload it cannot read with silence",
              hook(stream, answer, printed) == 0 and not printed.getvalue(),
              printed.getvalue()[:120])
    # ⛔ And an answer it *can* read reaches the harness, which the two
    # assertions above cannot say: they assert silence, so both hooks could be
    # answering nothing at all with the suite green. Measured by review.
    printed = io.StringIO()
    sent: Block = {**_call(f"{paid} --the-paid-tier"), "cwd": "."}
    hook(io.StringIO(json.dumps(sent)),
         lambda payload: guard_answer(payload, config=one), printed)
    written = printed.getvalue()
    check("and an answer it can read is written to the harness as one line of JSON",
          written.count("\n") == 1
          and decided(written) == "ask",
          written[:160])

    print("\n".join(out))
    print()
    if failures:
        print(f"{len(failures)} assertion(s) failed:")
        for name in failures:
            print(f"  - {name}")
        return 1
    print(
        "Every call shape a denied command arrives in is refused, every shape that merely names "
        "one is allowed, a compound call is held on the segment that spends, and a resume states "
        "its price or states none. Nothing here knows what spends: the commands, their costs and "
        "the bar are the project's."
    )
    return 0


# --- entry point -----------------------------------------------------------


def hook(stream: IO[str], answer: Callable[[Block], Block],
         out: IO[str] | None = None) -> int:
    """Answer one payload. ⛔ Fails open and says nothing, per the module docstring."""
    out = out if out is not None else sys.stdout
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from config import as_value  # noqa: PLC0415 -- the path is set one line up

        loaded: object = json.load(stream)
        payload = as_value(loaded)
        answered = answer(payload if isinstance(payload, dict) else {})
    except Exception:  # noqa: BLE001 — a session must not be interrupted by this
        return 0
    if answered:
        print(json.dumps(answered), file=out)
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return self_test()
    arms: dict[str, Callable[[Block], Block]] = {"guard": guard_answer, "price": price_answer}
    if len(argv) == 1 and argv[0] in arms:
        return hook(sys.stdin, arms[argv[0]])
    print(f"unrecognised argument(s): {' '.join(argv)}\n\n{__doc__}")
    return 2


if __name__ == "__main__":
    import run_log  # noqa: PLC0415 -- the call is recorded, its answer unchanged

    sys.exit(run_log.run(__file__, lambda: main(sys.argv[1:])))
