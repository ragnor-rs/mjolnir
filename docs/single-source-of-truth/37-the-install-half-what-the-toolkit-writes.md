## The install half: what the toolkit writes into a project

`plugins/mjolnir/scripts/install.py --self-test` runs in the `Installer` workflow, with no
credential and no network. The rule is
[schema § What the toolkit installs](../../plugins/mjolnir/config/schema/62-what-the-toolkit-installs-into-a-project.md#what-the-toolkit-installs-into-a-project-and-what-takes-it-out)
and the step is **separate from the step that asks**. The interrogation that writes a project's
configuration takes its question set from the surface's own section list, so it is built after every
facet it asks about. The artifacts need none of those answers, so the install step is its own half,
with no dependency on any facet.

**The artifacts are each their own work item, and the registry states which are built.** What each
file says and which configured value it reads belongs on the item that builds it, not on a
placeholder in the registry. A registry holding nothing is reported as an answer, by
[§ 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#2-code-host)'s rule that absence of signal is not one,
and never as a complete install. The arm is an equivalence, not *the report is non-empty*, so it
holds in whichever direction the registry stands.

An entry is composed from the project's own facts, and the title gate's is composed from the very
facet that decides whether the gate is wanted — so a project that stops stating that facet leaves
nothing to compose the entry from. An artifact therefore declares the workflow name it registers
under, and the removal finds its entry by that name — the one key
[§ 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#2-code-host) keys the facet on. An artifact declaring no
such name claims none, which keeps a genuine collision between two artifacts from being read as one
replacing the other, and an artifact's own earlier entry under its own key is replaced rather than
refused as a collision — read as one, a project that edits the facet would be refused for ever over
the step's own output.

What it holds, per artifact: the marker at the head and the body below it unchanged; a shebang
keeping the first line; the mode the artifact's kind states, which a hook has to carry or git does
not call it; a second run leaving the file and its mode alone; a file carrying no marker neither
written over nor removed, in both directions the step runs in; an absent value naming itself with
nothing written; a `host.checks` entry refused before anything is written and put back after it
where the insertion fails; the entry inserted into the project's own configuration without
re-rendering it, and taken back out when the artifact is; and a place that could not be resolved
reported as that rather than as nothing being there. The kinds are the two this document draws:
**computed** throughout — a path, a mode, a byte comparison, a reader's verdict — with no
forbidding arm among them.

**The registry's order is install order, and every removing route walks the reverse of it**, by
[§ What the toolkit installs](../../plugins/mjolnir/config/schema/62-what-the-toolkit-installs-into-a-project.md#what-the-toolkit-installs-into-a-project-and-what-takes-it-out)'s
removable property. A registry may hold an artifact that only works while a sibling is there, and
one order for both directions produces the state the order exists to avoid: the called file gone and
the caller still installed, which is a red check on every change rather than something inert. Two
routes remove — the explicit removal, and a configuration that stops asking — and both arms read the
order off the acts rather than off the report, which stays in registry order. A directory the
toolkit owns does not outlive its last artifact, while a directory the project owns is left standing
empty: the toolkit writes into the host's own workflow directory and does not own it.

**Where a generated gate goes is not this module's**, by
[§ 2](../../plugins/mjolnir/config/schema/05-s2-code-host.md#a-workflow-whose-jobs-mirror-more-than-one-command).
Which directory a host kind keeps its definitions in is the drift check's one host fact, read from
there, and both halves of the arm asserting that are computed from the fact, read off the parse tree
by component rather than by path: the idiom this codebase uses is a `join` of the path's two
components, so a match on the joined path inside a quoted literal finds nothing, and a search for
the sibling module's name is true however the module behaves.

**Several code roots are held through the command itself**, on a project planted from the shipped
example with two roots, where a traceback is a failed arm. Only the arms on how the
configuration file is spelled read the walk by itself. The rest hold
that each root gets its own files and entries and nothing of the other's, that a remove restores
both, and that a root which cannot be looked at leaves the other its answer and the exit a failure.

The configuration is edited textually and never re-rendered, a round trip through a parser taking
out every comment a project wrote about its own facts with nothing reporting the loss. Two fixture
shapes are needed and neither substitutes for the other, as breaking the walk one way at a time
shows:
| the break | which fixture holds it | why that one |
|---|---|---|
| the member indent computed as *the key plus two* rather than read off the list | the **dumped** configuration, alone | its members sit at the key's own column, so a derived indent writes a member the file cannot parse |
| a nested block list read as the end of the list | this repository's **own file**, alone | one of its entries states `triggers` as a block list, so the walk stops inside a member and the entry lands between a key and its own values |
| a parser round trip in place of the textual edit | this repository's **own file**, and the comment arm of the dumped one | only a hand-written file has lines a round trip can lose |

A dumped configuration has its keys sorted, its list at its key's column and no list written on one
line; a hand-written one has the opposite of all three, and each shape is the only one that reddens
for one of the two walk defects. The one hand-written configuration in reach of a test is this
project's own file.

**The step asks nothing**
([schema § What the toolkit installs](../../plugins/mjolnir/config/schema/62-what-the-toolkit-installs-into-a-project.md#what-the-toolkit-installs-into-a-project-and-what-takes-it-out))
— asserted, since a step that asked one question would be waiting on the interrogation it was
separated from. It is read as a parse tree, for the reason the directory arm above is: a lexical
form has to write down the spellings it forbids and then finds its own list.

Every plant reddens when the mechanism it names is broken; the list of breaks is the suite's own
output. The classes of break that would redden nothing, each of which an arm now covers:

- **An arm matched against the thing it forbids finds its own text** — a regex carrying the
  workflow directory, a search for the sibling module's name, a list of the spellings that read from
  whoever ran the step. All three are read off the parse tree, the directory one by **component**,
  because the spelling this codebase uses is a `join` of the two parts.
- **An arm compared against the function that produced the value.** Asserting the marker's head
  equal to what builds it moves both sides together; what is asserted is the two things the marker
  has to say.
- **A refusal asserted by a word every refusal shares.** `no` appears in all four of the walk's
  refusals, two of them through *cannot*; each refusal is named by its own sentence.
- **An arm satisfied by the registry being empty rather than by the branch it names** — *nothing
  was written where a workflow would go*, and *nothing is written* read off the answer's own `path`
  field rather than off the tree.
- **A rollback asserted on the route that never writes.** An unstatable entry the reader refuses
  *before* any write passes because nothing was written; the post-write rollback, and the directory
  it has to remove, are reached by a `host.checks` the reader accepts and the textual walk refuses.
- **A stop asserted where nothing states the thing it stops on.** *A machine-wide hooks path is a
  stop* is asserted with the scope planted, not as *either nothing states one or this answers
  nowhere*.
- **A read-back asserted through the shape it cannot reach.** `register`'s restore and its
  does-not-carry-the-change condition each need a route where the file and the configuration in
  hand disagree.
- **Half a rule asserted.** `needs` is satisfied by an empty collection *and* by an explicit
  absence; the second is unreachable from any loadable configuration, so it is asserted at the
  function with that stated.

The asking break sits inside the step, so it reddens the arm written for it, in both the asking
and the stream-reading form, instead of stopping the run before the assertion.

**One precondition the suite does not check for itself: git on `PATH`.** A hook has to be
installed into a repository, so one arm initialises a tree of its own — and asserts that it did,
and that git answered where that tree's hooks are called from, **before** it asserts anything about
a file in it. Read as a skip, a missing git would turn the whole hook half of the suite green while
holding nothing, which is
[§ 11](../../plugins/mjolnir/config/schema/14-s11-session-context.md#a-report-names-what-it-could-not-establish)'s direction
applied to a suite's own fixture.

**The two facet gates are held as themselves, including in a bare checkout.** Per facet: both files
written where the facet is carried and neither where it is stated absent, the checker carrying the
facet and the workflow none of it, the entry mirroring the command the workflow runs, a second run
byte-identical, no drift against the drift check, and both files and the entry taken out when the
facet is dropped. The checker is then rendered into a repository holding nothing else and run
isolated — `-I`, from another directory, with an environment of `PATH` and `HOME` — and held red
and green on that tree; an import arm alone would pass a copy reaching for a variable the event does
not state. Each copy carries the claim carrier's derivation of the base, taken from that module's
own source when the copy is rendered, so there is one derivation and the two cannot disagree. The
register's copy is also held refusing a run that states no base in a repository with no remote,
where the base found is the change's own head.

**A reason the project wrote is held on every entry the registry registers.** A `not_locally` on each
is still there after an install, the next install answers *unchanged* and leaves the file as it was,
and an entry with another command or other triggers is rewritten with and without a reason.

The ignored-configuration arm is held against both halves of the bound: the facet gates refused
with nothing written, and the body gate keeping the answer it had, so a project stating nothing new
behaves as it did. A documents root above the code root has an arm of its own, the refusal being
reachable by no configuration the ignored-file arm builds.

### What this check deliberately does not hold

- **Whether a generated artifact is the artifact somebody wanted.** What each file *says* is its
  own work item's, asserted there; this suite holds that whatever an artifact states is written
  byte for byte below the marker and nothing else. A gate that enforces the wrong rule correctly
  installed is green here.
- **A generated file under the sweep that names no other project.** That sweep reads this
  repository's own tracked files, and a generated artifact is written into somebody else's — so
  what stands in for it is an arm asserting the **step** carries no literal the configuration
  states, read off its parse tree. That is the narrower claim: every project-specific value in a
  generated file comes from the adopter's own configuration, and nothing here opens that file where
  it lands.
- **Whether the guard on an already-run command would in fact let a local run through.** The title
  gate's entry mirrors no command, which this suite asserts through the shared reader — no mirrored
  record names it. The guard itself is not run here: it needs a host to answer about a change, and
  what it does with the records it is given is its own suite's.
- **The artifacts the split was made for, beyond the one that is registered.** Every property above
  is held against fixtures of each kind; the title gate is additionally held as itself — written,
  parsed as the host has to parse it, its expression equal to the one derivation beside the step,
  its entry mirroring no local command, its own script **run** against titles that must pass and
  titles that must be refused, and both halves of it taken back out when the facet is withdrawn.
  For every artifact the registry does not yet hold, the suite proves the step and that artifact's
  own item proves the artifact; neither is to be
  inferred from a green run.
- **A question the step *delegates*.** The arm asserting it asks nothing reads this module's own
  parse tree for a call or an attribute by name, so a question put through another module, or a
  read of the standard input by a route that does not name it, is invisible to it. The direct forms
  are held; the indirect ones are a reader's.
- **That every arm is load-bearing.** The suite reports its own count and cannot execute nothing
  and exit zero, but the floor it asserts is that it ran at all. What holds each arm is the break
  written for it, not the count.
- **Whether the host then runs the workflow that was installed.** That is the facet against the
  host's own definitions, and the drift gate reads it one claim over — but only for a file already
  in the tree. A workflow written and never pushed is held by neither, and for the register's gate
  neither is the full-history checkout its merge base needs.
- **A project's own workflow already running the same facet check.** A project that wrote a gate
  for its documents by hand gets a second, generated one beside it under a different name, and
  nothing here reads the commands the first one runs. This repository is one: its own `Documents`
  run reads the toolkit's copy in place.
- **A project's own file at a path a future artifact will take.** The stop is per artifact and per
  run, so an adopter finds out at install time.
- **Whether `core.hooksPath` is the route a project ought to take.** The step reads the
  **repository's own** scope and decides neither route; which one a project ought to take is
  [the rail's own section](40-the-rail-under-the-authorship-rule-and-the.md#the-rail-under-the-authorship-rule-and-the-three-halves-it-does-not-reach),
  where it is recorded. A path stated for the whole machine is a stop and not a third route: git
  would call hooks from there, so a copy inside the repository would never run, and that directory
  is not somewhere this step may write. The step reports what a fresh clone has at whichever route
  answered, a per-route answer and not a verdict: neither route survives a clone, so what is
  reported is which gap this repository has.
- **Whatever is not committed**, and **issues and pull requests**: this suite reads trees it creates
  and the configuration in the checkout.
