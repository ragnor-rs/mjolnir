## 54. The static type check the code mjolnir runs is held to

```yaml
type_check:
  carrier: checker | none  # absent_reason
  checkers:                # when carrier is checker; one entry per language
    - language: "<the language the code is written in>"
      command: "<the checker, whose exit status is the verdict, and which changes nothing>"
      paths: ["<a path the command covers, relative to the code root>"]
  baseline:                # optional, under carrier checker; never empty
    - "<a file the checkers fail on today, relative to the code root>"
  absent_reason: "…"       # required when carrier is none
  revisit_when: "…"
```

A role runs a project's own code at many points: the commands a configuration names (its checks,
its deploy targets, `resource_up`, `resource_stop`, `resource_left` and `resource_remove`, its
ordering), its own skills and its hooks.
A type error in any of them fails inside the role's own leg, where the role reads the failure as the
step's answer. This facet states the static check that code is held to before a change carrying it
reads as done.

Mjolnir works with any stack, so it forbids no language. A dynamically typed language with no
checker is the case it discourages. So the absence of a static check is a stated decision, never a
default.

**The scope is the code mjolnir runs, and never the product's own code.** Which checker the
application is held to stays the project's business, and a `checks_local` entry
([§ 17](20-s17-the-local-verdict-and-the-conditions.md#17-the-local-verdict-and-the-conditions-under-which-it-counts)) already carries it where
the project wants one. Listing every script mjolnir runs in a project, each with its verdict, is
[the inventory's](#the-inventory-of-what-a-project-runs) work.

### The keys, and when the facet must be stated

| key | what it states |
|---|---|
| `carrier` | `checker` holds the code to the entries under `checkers`. `none` is the opt-out, and carries `absent_reason` and, where one exists, `revisit_when` |
| `checkers` | one entry per language: the `language`, the `command` that checks it, and the `paths` it covers. A language appears once |
| `command` | one command, stated whole, run at the code root. Its exit status is the verdict, and it changes nothing, by § 17's rule for a local verdict |
| `paths` | what the command covers, one path or glob per entry, relative to the code root. ⛔ Never empty: a checker covering nothing is a pass that proved nothing |
| `baseline` | the files the checkers fail on today, each relative to the code root and named once. Read only under `checker`. ⛔ Never empty: once its last file passes, the key is removed. [The baseline](#the-baseline-and-the-ratchet-that-holds-it) states what it changes |

⛔ **The facet must be stated wherever the configuration calls Python**, and a configuration that
calls Python and states neither a checker nor the opt-out is refused with the key named. Every
string in the configuration is split at `&&`, `||`, `;` and `|`, and each command counts where it
opens with one of these:

- a Python interpreter (`python`, `python3`, `python3.N`) handed something to run;
- a `.py` script, under a key whose value is a command, or followed by arguments anywhere else.

Variable assignments, the prefixes `env`, `sudo`, `nice`, `nohup`, `time`, `exec` and `command`, and
a project runner's `run` (`uv`, `poetry`, `pipenv`, `pdm`, `hatch`, `rye`) are read past first. A
shell's `-c` argument is read as a command of its own. A lone interpreter name is a word and not a
command: a label reads that way. A lone path, or any glob, outside a command key is a path named,
not a script run.

The toolkit's own scripts do not count, because they are already held to the toolkit's own gate.
That covers a script under `$CLAUDE_PLUGIN_ROOT` or `${CLAUDE_PLUGIN_ROOT}`, one the installer
copied into the adopting project's `.mjolnir/`, and one named by an absolute or a `~` path whose
real location, `~` expanded and links followed, is inside the plugin the reader ships in. Whose
code it is turns on where the script is, not on how the path is spelled. A relative path is read as
the project's own. A Python entry point that is not an interpreter,
`pytest` for one, is not counted: what it runs is whatever its package names.

**The condition also reads the project's own hooks and skills**, under the skills root, where the
harness keeps both. A project counts as calling Python where it has either of these:

- a hook command in `.claude/settings.json` that calls Python by the test above, with
  `$CLAUDE_PROJECT_DIR` read as the skills root, and whose script, where it names one, is inside the
  project;
- a script under `.claude/skills/` whose language reads as Python.

⛔ `.claude/settings.local.json` is not read here. It is one person's file and is not committed, so
counting it would let one committed configuration load for one person and be refused for the next.
A hook script outside the project is not the project's code either.

The person ruled on 2026-12-11 that the inventory's tree reading feeds the condition. The reader and
[the inventory](#the-inventory-of-what-a-project-runs) share the same helpers, and the inventory
lists the personal file's hooks as well, each naming the file it came from. ⚠️ Only a load that
reads the tree applies this half: a configuration handed in as text describes no tree, and the
shipped examples are shapes.

The condition stays in prose rather than a `# required_when` marker, because it turns on what the
configuration's commands and the project's tree run, not on one key's value. **Leaving the key
unwritten is never the opt-out.** Without that rule, a project that decided to run no check and one
that never thought about it would read the same.

A project calling no Python may still state the facet, and a project in another language states it
the same way. Python is the only language a condition reaches today. The key is per language, so
the next language needs no change to this shape.

### The `done:` check that reads it

The facet is read through [§ 13](16-s13-what-counts-as-done--an-ordered-check.md#13-what-counts-as-done--an-ordered-check-list-and-who-answers-each-check)'s
`type_check` check, which the procedure answers, and the two are refused apart:

- ⛔ `carrier: checker` with no `type_check` entry in `done:` is refused. A checker nothing reads
  would read as a check the project runs.
- ⛔ A `type_check` entry beside `carrier: none`, or beside no facet at all, is refused. A check
  with nothing to run would be answered by nothing.

The finishing role answers the check out of each entry's verdict, in the tree the change is in:

- **A command a `host.checks` entry mirrors** ([§ 2](05-s2-code-host.md#2-code-host)) is answered by that run, read
  under § 2's preconditions like every other host verdict, and is never run a second time locally,
  by [§ 18](21-s18-the-guard-on-a-command-the-host-has.md#18-the-guard-on-a-command-the-host-has-already-run)'s rule.
  The run that section makes [before a push](21-s18-the-guard-on-a-command-the-host-has.md#the-checks-a-push-starts-run-here-before-it) is the
  first one and not the second, and it does not answer this check.
- **Any other command is run**, at the tree's code root. An exit of zero answers it.
- ⛔ **A red checker leaves the check unanswered, and so does one that could not run.** Either
  way the change does not read as done. A type error is never reported as a passing change, and a
  checker that is not installed is never reported as a checker that found nothing.

The reviewing role reads a mirrored entry's run among the host runs it reads, and a red one is a
finding of its own pass. An entry no host run mirrors belongs to the `done:` list, so the finishing
role runs it, and the reviewing role does not run it a second time.

Where a baseline is stated, [the ratchet](#the-baseline-and-the-ratchet-that-holds-it) answers the
check in place of these three rules.

### The baseline, and the ratchet that holds it

A project whose scripts fail its checker today would otherwise have two choices: opt out, or fix
every script before the first change lands. `baseline` is a third. It names the files that fail
today, and the check is turned on with them still failing. This repository moved onto its own gate
the same way: a shrink-only list seeded with exactly the modules that failed (#490), burned down per
group (#491–#496), and removed once empty (#497).

**Under a baseline, a checker's exit is not its verdict.** The run stays red while any file is
baselined. So every entry is run at the tree the change is in, and its error lines are read file by
file, in the inventory's `path:line` reading below. ⛔ A baseline beside a checker a `host.checks`
entry mirrors is refused, with the key named: that run's one exit would stay red, and § 13's
`gate_green` would read it red on every change. While the baseline stands, the checker is the
ratchet's to run and not a host check.

A path an error line names is placed in the tree before it is compared. It is the file it names
where that file exists, else the one file whose path it ends, since a checker that changes directory
first prints paths relative to where it went. ⛔ A path ending several files is placed on none of
them and read as an unbaselined failure. Matching it to the baselined one would read a failure as a
pass. A bare name with no `/` and no extension counts only where it is a file.

⛔ **The check is unanswered, and the change does not read as done, where any of these holds:**

| the change | read as |
|---|---|
| fails a file the baseline does not name, a new script included | a file named by an error line that is not on the baseline |
| leaves a file on the baseline after it passes | a baselined file no error line names. A file outside every entry's paths reads this way too, since nothing checks it |
| adds a file to the baseline | an entry the baseline at the base does not carry, or, for a seed, an entry the change adds or edits |
| could not be read | a checker that could not start, a red run naming no file, no base named, or a base that could not be read |

**The base is the configuration at the ref the change merges into.** Where it states no baseline
(no configuration, the opt-out, or a checker with no `baseline`), the change's baseline is the seed
rather than an addition. ⛔ A seed may name only files that are at the base and that the change
leaves unchanged. A file the change adds or edits could be failing because of the change, and
seeding it would let a regression in under the baseline. What an unchanged file imports is not
followed, the same limit the inventory states. Once a baseline is stated, the list only shrinks. A
base that could not be read is never read as one stating no baseline.

**The seed comes from the checker's own run.** `type_check.py seed --root <tree>` runs every entry
and proposes, as the baseline, every file its red runs name. Where a run's reading could not be
taken, or a named path ends several files, it proposes nothing and exits 1: a seed missing a file
its checker could not attribute would fail the first change after it. A project stating no checker
gets no seed, and exit 3.

**The burn-down is offered, and never filed unasked.** `type_check.py burn-down` groups the
stated baseline by directory and proposes one item per group, each with the files it covers and its
acceptance check. The setup role offers it once the baseline is written, and the adoption role
offers it for a project that already carries one. Each files through the filing role only on the
person's go — their own request, typed or picked on the port's question, where the session holds an
item or has landed one ([§ Nothing is deferred](03-the-loop.md#what-holds-found-work-to-its-item)).

⛔ **The end state is the key removed.** A change taking the last file off the baseline removes
`baseline` itself, and the ratchet goes with it. An empty list is refused rather than kept, so it
does not remain as a mechanism one line away from reuse. The project is then held to the check
alone.

What was measured: the carrier's and the reader's own suites, against a planted checker and planted
bases in a scratch repository. No adopter has seeded a baseline yet.

### What setup proposes

Where the tree holds Python that the configuration calls, setup
([§ What a project is asked](63-what-a-project-is-asked-and-the-one-file.md#what-a-project-is-asked-and-the-one-file-the-answers-are-written-into))
proposes `carrier: checker` with one entry for Python, and the `done:` entry that reads it:

- **The command** comes from what the tree already carries: a mypy configuration (`mypy.ini`,
  `.mypy.ini`, a `[mypy]` section of `setup.cfg`, `tool.mypy` in `pyproject.toml`) proposes
  `mypy`, and a pyright one (`pyrightconfig.json`, `tool.pyright` in `pyproject.toml`) proposes
  `pyright`, each reading its own configuration. Where the tree carries neither, the proposal is
  the default, mypy `--strict` over the paths.
- **The paths** are the `.py` scripts the configuration's commands name.
- **The opt-out is proposed only where the person asks for it**, with the reason they give.
- **A baseline is proposed where the checker is red once written**, from `type_check.py seed`, and
  is written only on the person's yes. The burn-down offer follows it.

A language with no default is asked about, never guessed.

### The type-check carrier, and what it holds

`plugins/mjolnir/scripts/type_check.py` is the one carrier. `decide` says whether the project holds
its code to a check, and lists each entry with the host run that answers it, or `local`. `run
--root` runs every local entry at that tree and prints each verdict. It answers the check only
where every entry ran there and passed. ⛔ Where an entry is a host run's, it names that run under
`host` and leaves the check unanswered until the run is read, because the carrier reads no run. A
red checker, or one that could not run, leaves the check unanswered whatever the host says. The
carrier never judges a type error: the checker is the judge, and the carrier holds its exit to the
check's answer.

Under a baseline, `run --root <tree> --base <ref>` answers the check by the ratchet instead, with
the base the ref the change merges into. `seed --root` proposes a baseline and `burn-down` groups
one, both stated above.

What was measured: the carrier's and the reader's own suites, and this repository's own gate, which
the `Strict typing` run answers.

### The inventory of what a project runs

The facet states the checker. Which scripts it is meant to cover is a reading of its own, because
the code mjolnir runs is spread across the configuration and the tree. One command lists it:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/inventory.py" --skills-root <skills-root> [--root <code-root>] [--no-check]
```

It reads three places, and each entry names where it came from:

| source | what is read | what an entry names |
|---|---|---|
| the configuration | every string, split into commands the way § 54's condition splits them, and the script file each one opens | the key, such as `host.checks[3].mirrors` or `ordering.command` |
| the project's own skills | every script file under the skills root's `.claude/skills/`, by extension, or an executable by its `#!` line | the skills directory |
| the project's own hooks | every `command` under `hooks` in the skills root's `.claude/settings.json` and `.claude/settings.local.json`, resolved at the skills root, with `$CLAUDE_PROJECT_DIR` read as that root | the settings file and the hook's place in it |

A script's language is read off its extension, else its `#!` line, else the interpreter that runs
it. One script named by several keys is one entry naming every key.

Each entry carries one verdict:

| verdict | what it means |
|---|---|
| `passes` | covered by its language's entry, whose command exited zero, or was red with every error line naming another script |
| `fails` | covered, and the checker's error lines name it. The entry carries how many |
| `uncovered` | no entry for its language, outside the paths its entry covers, or the project opted out or states no facet. The detail says which |
| `unattributed` | covered, and the checker was red with no error line naming any file |
| `not run` | covered, and the checker could not start |
| `not checked` | covered, and `--no-check` ran nothing |
| `missing` / `unresolved` | the command names a file that is not in the tree, or a path through a variable other than the project directory |
| `not a script` | a command opening a program on the path or a builtin, or an interpreter handed an inline program. Listed only where the string sits under a command key or a hook, since elsewhere it is prose |
| `toolkit` / `outside the code root` | the toolkit's own script, held to the toolkit's gate, or a file outside the code root. Listed and not counted |

⛔ **Only `passes` is a pass.** A command that runs no script is never a script that passed, a
script in a language with no entry is never covered, and a red run whose output names no file leaves
every covered script unread rather than failing or passing. Each entry's command runs once, at the
code root. A line names a file where it opens with `path:line` (mypy and pyright) or
`path: line N` (this repository's gate), and a `note:` or `warning:` line is not an error. A named
path matches a script where it equals the script's path or ends it, since a checker that changes
directory first prints paths relative to where it went. An extensionless script can be named, but
a bare word with no `/` and no extension is never read as the run naming some other file. A checker
printing another form leaves its red run unattributed.

An interpreter's options are read in order up to the script: an inline program (`-c`, `-e`) or a
`-m` module counts only before the script, an option that takes a value skips that value, and every
word after the script is the script's own argument. A project runner's own options before the
program it runs (`uv run --with mypy python …`) are read past the same way, for § 54's condition
too.

The command runs a host-mirrored checker again, unlike the `done:` check. The host's verdict is one
exit for the whole entry, and the listing's subject is the script. What a script calls in turn, and
the application code it imports, are not followed: the checker's own configuration answers for
those.

Exit status: 0 every script passes; 1 a script fails or is uncovered; 4 nothing fails and some
verdict is unread; 2 the configuration could not be read. Setup reads it once the configuration is
written, and the adoption role reads it per target. Neither fixes anything from it, and the listing
baselines nothing: a baseline is proposed by [the seed](#the-baseline-and-the-ratchet-that-holds-it).

Every path in an entry is relative to the code root, so a skill or hook script under a skills root
above the code root reads with a leading `../`. No checker entry's paths cover it unless one names
`..` itself: the checker runs at the code root, so `.` or a glob there never reads it.

What was measured: the carrier's and the reader's own suites, and this repository's configuration
with mypy installed. All 62 scripts passed, and one planted type error read as `fails` on the one
script carrying it. Two adopters' trees were listed with `--no-check`, and no checker ran there: 4
and 8 shell scripts, all `uncovered` since neither states a shell entry.
