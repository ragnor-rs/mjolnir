from __future__ import annotations

import os
import re
import shlex
from typing import TYPE_CHECKING, Iterator, Sequence

if TYPE_CHECKING:
    from _values import Block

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
ENDS = re.compile(r"&&|\|\||\|&|[;&|()\n]")
FUSED = re.compile(r"([;&|()\n]*[;|()\n][;&|()\n]*)([<>][<>&|]*)")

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
# boundary rule `spend.py`'s docstring cites. A project whose own paid command is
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


def _lexes(text: str) -> bool:
    """Whether the lexer can read this one text, whatever it launches."""
    try:
        list(_lexer(text))
    except ValueError:
        return False
    return True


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


def _segments_of(call: str, groups: bool = False) -> list[list[str]]:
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
    tokens = _unfused(words(call if _lexes(call) else HEREDOC_BODY.sub(r"\3", call)))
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
            out.extend([str(one.group(0))] for one in ENDS.finditer(token) if groups)
            out.append([])
            continue
        out[-1].append(token)
    return out


def _unfused(tokens: list[str]) -> list[str]:
    out: list[str] = []
    for token in tokens:
        fused = FUSED.fullmatch(token)
        out.extend([token] if fused is None else [str(fused.group(1)), str(fused.group(2))])
    return out


def grouped(call: str) -> list[list[str]]:
    return [segment for segment in _segments_of(call, groups=True) if segment]


def segments(command: str, launchers: Sequence[Block] = ()) -> list[list[str]]:
    """Every command of the call and of everything nested in it.

    An empty segment is kept out, so a trailing separator is not a command that
    spends nothing. ⛔ What a listed launcher runs is segments of its own, beside
    the launcher's: a guard reading this list reads the inner command by the rule
    it reads every other one by, and names it in the refusal.
    """
    return _read_call(command, launchers)[0]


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
    for text, inner in launches(segment, launchers):
        if text is not None:
            if text not in seen:
                seen.add(text)
                texts.append(text)
                more, deeper = _read_call(text, launchers, depth + 1, seen)
                found.extend(more)
                texts.extend(deeper)
        elif inner and tuple(inner) not in seen:
            seen.add(tuple(inner))
            _expand(inner, launchers, depth + 1, found, texts, seen)


def launches(segment: list[str], launchers: Sequence[Block],
             ) -> Iterator[tuple[str | None, list[str]]]:
    for called, arguments in command_chain(segment, launchers):
        for entry in launchers:
            configured = entry.get("command")
            if not isinstance(configured, str) or not names_the_command(called, configured):
                continue
            text, inner = _launched(arguments, entry)
            yield (None if text is None else ESCAPED_EXPANSION.sub(r"\1", text)), inner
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
