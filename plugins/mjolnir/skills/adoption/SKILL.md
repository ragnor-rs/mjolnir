---
name: adoption
description: Says whether this toolkit can replace a project's loop today, and what is missing where it cannot. Use when asked if a project is ready to adopt the toolkit, which projects can be migrated, what a given project is still waiting on, or before starting a migration item.
argument-hint: "[<each target's checkout, and its tracker kind after a colon>]"
---

# Whether a project can adopt this procedure

Four facts per project, never averaged into one: whether the plugin **resolves** there, whether a
**configuration** exists that the shared reader accepts, what the **tracker port** answers for its
kind, and which of the loop's **roles** it carries against which this toolkit ships. The first is
read for the optional second plugin as well, by
[`§ Whether a project can adopt → Four facts`](../../config/schema/64-whether-a-project-can-adopt-this.md#four-facts-and-the-third-value-of-the-answer).

Which projects, and every value about them, arrive on the invocation. Nothing in this directory
names a project, a directory, a tracker or a path, by
[`§ Whether a project can adopt → Every per-project value arrives on the invocation`](../../config/schema/64-whether-a-project-can-adopt-this.md#every-per-project-value-arrives-on-the-invocation).
A target left off the list is not reported as missing, because nothing here knows it exists.

The shared opening and reply rules are
[`§ 7`](../../config/schema/10-s7-carrier.md#what-every-role-does-before-it-acts-and-how-it-reports)'s
subsection *What every role does before it acts, and how it reports*.

## 1. One read

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/skills/adoption/scripts/adoption.py" <path>[:<kind>] ... \
  --carriers <file> [--adapter-item <kind>=<n>] [--migration-items <n>,<n>] \
  [--candidate <name>=<file>]
```

About five seconds, most of it the host. Each target is a checkout path; a project's name is its
directory's own basename, so nothing is declared twice.

| argument | what it is for, and what happens without it |
|---|---|
| `<path>:<kind>` | the tracker kind to probe the port with, for a project that has written no configuration of its own. Omitted, the port is **not** probed and the run says so — it never guesses a kind |
| `--carriers` | the map saying what a carrier on a target's disk is, keyed by basename. ⛔ Omitted, **every** target's role axis is unestablished and the counts are floors — never a project carrying no roles |
| `--adapter-item` | the work item that builds that kind's adapter. Omitted, the line reads `none passed` rather than vanishing |
| `--migration-items` | the roots whose blocker closure is the critical path. Omitted, the section says no closure was walked |
| `--candidate` | a configuration drafted for a target, validated against **that project's** skills root and written nowhere |
| `--no-host` | drops the only network read — the closure and each adapter work item |
| `--self-test` | holds this check to the properties it claims and to the surface, standing its own trees up |

Run with no target at all, it reports exactly that, exits `2`, and measures nothing. An empty list
is a missing argument, never a backlog of zero projects that are all ready.

The work items are read out of the project this check is invoked in, which is § 1's skills root —
not out of the plugin's own tree, and not out of any target. A run from a project whose
configuration states a different code host reads that host.

Exit status is three-valued:

| | |
|---|---|
| `0` | every target is ready |
| `1` | at least one is not, and the report says what each is missing |
| `2` | something **could not be established** — which is not "not ready", and is never folded into it |

Each target's `always-loaded` line is its total, a `CLAUDE.md` above the tree reported beside it;
a project whose own file states no ceiling is not ready, naming the key —
[`§ 38 → The rules files every session is handed whole`](../../config/schema/41-s38-the-documents-a-project-holds-to-a.md#the-rules-files-every-session-is-handed-whole).

A target with several code roots gets a `code roots` line, and its `always-loaded`, `checks before a
push` and `local tests` lines each open on the root they are about. One reading *not established* is
unread for that root alone, and the reply names the root. A target whose reading fails is *could not
establish*, with the reason, and the others are still measured.

The `window threshold` line of a target with its own configuration is the number it states, the
reason it declined one, or that it states neither —
[`§ 11`](../../config/schema/14-s11-session-context.md#the-window-a-session-spends-read-while-it-fills).
It changes no verdict. ⛔ The reply names each target reading *not stated*, with what is not read
there.

The `checks before a push` line of such a target says whether its sessions run a push's checks on
their own machine first, and names each check it can already tell will not run there, with the
reason —
[`§ 18`](../../config/schema/21-s18-the-guard-on-a-command-the-host-has.md#the-checks-a-push-starts-run-here-before-it).
It changes no verdict. A tool is looked for on this machine, so one missing here may be on theirs.

Its `performance` line counts the figures the project holds a change to, or says that none is stated,
by [`§ 60`](../../config/schema/67-s60-the-performance-a-project-holds-a-change-to.md#what-setup-and-the-adoption-check-say-about-it).
It changes no verdict.

Its `product documents` line names the documents the project lists, or says that none is listed and
what each change does then, by
[`§ 62`](../../config/schema/69-s62-the-documents-that-describe-what-a-project-does.md#what-setup-and-the-adoption-check-say-about-it).
It changes no verdict.

Its `release tests` line, printed only where the project cuts releases and states neither its full
suite nor that it has no tests, says that every release there is refused until it does, by
[`§ 56`](../../config/schema/59-s56-the-runs-a-release-takes-at-the-head-it.md#what-a-project-states).
It changes no verdict. ⛔ The reply names each target it is printed for, with the two keys.

The `local tests` lines say what each unit suite of a target can run on a session's own machine,
by [`§ 31`](../../config/schema/34-s31-test-tiers--what-each-one-needs-before.md#the-tests-a-session-runs-on-its-own-machine). They change no verdict. ⛔ The reply names each suite that has no way to run
locally, with the key the line names. A line on what holds a change's opening says which unit
suite would hold every change of the target, by [`§ 7`](../../config/schema/10-s7-carrier.md#what-a-changes-tests-have-shown-before-it-is-opened), and that a suite has to print its
count. ⛔ The reply names each such suite with what it wants.

An `end-to-end suite` line names a suite that is a host workflow alone while
`test_tiers.remote_end_to_end` is off, by
[`§ 31`](../../config/schema/34-s31-test-tiers--what-each-one-needs-before.md#the-end-to-end-scenarios-a-change-runs-before-it-is-opened):
there, a change that owes one of the suite's scenarios is not opened. ⛔ The reply names the suite
and both ways on. It changes no verdict, and a project with no such suite gets no line.

Each target's `session start` lines name the plugins and servers no stored transcript of it shows
called, or read `unread` —
[`§ What a session starts with`](../../config/schema/63-what-a-project-is-asked-and-the-one-file.md#what-a-session-starts-with-shown-beside-the-configuration).
They move no verdict, and this role writes no setting: setup, run in that project, asks and writes.
⛔ The names are the person's own, so they go in the reply and never on the tracker or the host.

Read the report before concluding anything, and do not re-derive its figures by hand. Every number
comes from the trees, the reader, the port or the host.

Then, for each target that has a configuration, how much of what mjolnir would run there is
untyped — [`§ 54 → The inventory`](../../config/schema/57-s54-the-static-type-check-the-code-mjolnir.md#the-inventory-of-what-a-project-runs):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/inventory.py" --skills-root <target path>
```

Its first `report` line is the figure, and it runs the target's own checker at the target's tree.
That writes nothing, but a checker that is not installed reads `not run`, and that is reported as
unread rather than as a target with no untyped code. A target with no configuration has nothing
for the listing to read, and the reply says the figure is unread for it.

A target whose configuration states a baseline
([`§ 54 → The baseline`](../../config/schema/57-s54-the-static-type-check-the-code-mjolnir.md#the-baseline-and-the-ratchet-that-holds-it)) is
offered its burn-down:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/type_check.py" burn-down --skills-root <target path>
```

Its `items`, one per directory of baselined files, are shown and put as one question per target:
file them or not, alone and with the header "Filing: go?" by
[`§ The loop`](../../config/schema/03-the-loop.md#a-question-that-can-end-the-work-is-put-alone-and-before-the-rest).
⛔ Nothing is filed without the person's yes — and where this session holds an item
or has landed one, without their own request, typed or picked on the port's question, by
[`§ Nothing is deferred`](../../config/schema/03-the-loop.md#what-holds-found-work-to-its-item). On it, each item is filed in that
target's tracker through the filing role, [`skills/file-work-item/`](../file-work-item/).

## 2. Where each classification lives, and why that is two different places

A carrier this toolkit ships declares its own class in its own file — a skill in its `SKILL.md`, a
hook in its script — and nothing in this directory lists them, so a change that ships a carrier
cannot ship it unclassified. When the check reports one, the remedy is a line in the carrier's own
file, stated at
[`§ Whether a project can adopt → Which carriers are classified, and where`](../../config/schema/64-whether-a-project-can-adopt-this.md#which-carriers-are-classified-and-where-each-classification-lives).

A carrier a *target* carries is classified by `--carriers`, which is that project's fact. A
project's own `carriers:` block is not this and cannot become it:
[`§ 7`](../../config/schema/10-s7-carrier.md#7-carrier) states which roles a project carries and by which kind,
which says nothing about a basename on its disk, and a target that has written no configuration
would have no answer at all.

The two words a declaration may use are the loop's role keys and the classes, both closed and both
in `vocabulary.yaml` beside this file. That file names no project and no carrier, and the check
asserts the two sets are disjoint.

## 3. What the check will not tell you

- **Whether a role's *behaviour* survives.** It matches a role to a shipped carrier by name. Two
  carriers for one role mean the role is covered; they do not mean the shipped one does what the
  local one did. Only a migration item's own acceptance answers that, per project.
- **Whether the tracker kind you passed is right.** It prints what each project's own carriers
  name beside the kind the invocation gave — read the two together. A kind nobody tests is a kind
  nobody can be wrong about, and here it is typed by hand. Where the project has written its own
  configuration, the reader's kind wins and the argument is ignored.
- **What a project keeps local.** A carrier the map classifies outside the role set —
  project-local tooling, a guard, or something travelling beside the loop — is out of the loop's
  scope by declaration, not by measurement.

## 4. When it says `CANNOT ESTABLISH`

Each cause is a finding, not a run to retry:

- **No carrier map was passed.** The one cause whose remedy is the invocation rather than any
  tree, and the one the report must not name a project for: a target measured with no map has
  nothing wrong with it.
- **A carrier the map does not name.** The role counts become floors — an uncounted role reads as
  a role that does not exist. Name it in the map and run again.
- **A carrier whose name covers several roles.** The remedy is the opposite of the one above: the
  name is known and is more than one role, so naming it in the map can never answer it — the map
  says so with an `ambiguous:` entry and refuses to pick. What answers it is that project's own
  statement. Running again changes nothing, and a role it may be is neither covered nor unshipped
  until something says which.
- **A carrier this toolkit ships that declares nothing.** This refuses the check's own answer
  rather than any target's: every target's counts become floors while no target's verdict
  moves. The remedy is in the carrier's own file, per § 2 above.
- **The loop's size disagrees.** `schema.md`'s heading counts the roles in a word and the paragraph
  under it lists them; `vocabulary.yaml` declares a key per role. All three must agree, so a role
  added to the surface reddens this instead of being silently uncounted. Add the key.
- **A checkout or the host is missing.** Say so in the reply; do not report a project as not ready
  because its directory moved.

## 5. Narrowing a project's own gap

A target with no configuration is reported against a **probe** — the shipped example for the kind
the invocation passed — which answers the port's question and carries nobody's values. To get the
stronger answer, draft that project's configuration and name it on the invocation:

```bash
--candidate <target name>=<path to the draft>
```

The draft belongs outside this repository, for the reason the target list does: it carries a
project's own values. The check validates it with `config.load_text` against that project's skills
root, so the project's own tree is never written to and the reader's refusals arrive exactly as they
would after migration. Only a candidate or the project's own file counts as its facts; never read a
project fact off a probe.

## 6. The reply

The reply opens with the position statement, by
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#where-the-item-stands-said-before-anything-else). What this section
lists takes the form and the place
[`§ 8`](../../config/schema/11-s8-language-register-audience--per-artifact.md#what-a-reply-says-below-the-opening-and-where-the-rest-goes) states
for it.
A go this role needs is asked for in the pass and a wait is waited out, by
[`§ The loop`](../../config/schema/03-the-loop.md#a-go-is-asked-for-in-the-pass-and-a-wait-is-waited-out).

The shape of the reply here:

- The verdict per project, in the order they were passed, in a table.
- Which targets were passed, so a verdict is never read as covering a project nobody named.
- For each, the shortest honest statement of what is missing — unshipped roles by name, the
  adapter's work item, the configuration's absence, and the second plugin where the project states
  the value that needs it.
- Each target's `session start` lines, beside the verdict and never as a gap in it.
- The critical path's open items, as numbers with their titles.
- Anything the run could not establish, stated as such and not as a gap in the toolkit, including
  which of the causes in § 4 it was, since one of them is the invocation's and the rest are a
  tree's.
- No audit trail, by
  [`schema § The loop → An artifact states what is true now`](../../config/schema/03-the-loop.md#an-artifact-states-what-is-true-now):
  a run's own account of what moved belongs nowhere.

## What this carrier is

```yaml
# carrier: beside
```

Read from this file and declared nowhere else, by
[`§ Whether a project can adopt`](../../config/schema/64-whether-a-project-can-adopt-this.md#whether-a-project-can-adopt-this-procedure-at-all-and-the-check-that-answers-it)
— which is also what admits a carrier here that is no leg of the loop.
